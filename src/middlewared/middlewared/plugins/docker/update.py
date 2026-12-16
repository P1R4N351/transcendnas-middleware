# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import errno
import os
import subprocess

import middlewared.sqlalchemy as sa

from middlewared.api import api_method
from middlewared.api.current import (
    DockerEntry, DockerStatusArgs, DockerStatusResult, DockerUpdateArgs, DockerUpdateResult, DockerNvidiaPresentArgs,
    DockerNvidiaPresentResult,
)
from middlewared.schema import ValidationErrors
from middlewared.service import CallError, ConfigService, job, private
from middlewared.utils.gpu import get_gpus
from middlewared.utils.zfs import query_imported_fast_impl

from .state_utils import Status
from .utils import applications_ds_name
from .validation_utils import validate_address_pools


class DockerModel(sa.Model):
    __tablename__ = 'services_docker'

    id = sa.Column(sa.Integer(), primary_key=True)
    pool = sa.Column(sa.String(255), default=None, nullable=True)
    enable_image_updates = sa.Column(sa.Boolean(), default=True)
    nvidia = sa.Column(sa.Boolean(), default=False)
    cidr_v6 = sa.Column(sa.String(), default='fdd0::/64', nullable=False)
    address_pools = sa.Column(sa.JSON(list), default=[
        {'base': '172.17.0.0/12', 'size': 24},
        {'base': 'fdd0::/48', 'size': 64},
    ])
    secure_registry_mirrors = sa.Column(sa.JSON(list), default=[])
    insecure_registry_mirrors = sa.Column(sa.JSON(list), default=[])


class DockerService(ConfigService):

    class Config:
        datastore = 'services.docker'
        datastore_extend = 'docker.config_extend'
        cli_namespace = 'app.docker'
        role_prefix = 'DOCKER'
        entry = DockerEntry

    @private
    async def config_extend(self, data):
        data['dataset'] = applications_ds_name(data['pool']) if data.get('pool') else None
        return data

    @private
    async def license_active(self):
        """Application support is determined by Docker and pool checks."""
        return True

    @api_method(DockerUpdateArgs, DockerUpdateResult, audit='Docker: Updating Configurations')
    @job(lock='docker_update')
    async def do_update(self, job, data):
        """
        Update Docker service configuration.
        """
        old_config = await self.config()
        old_config.pop('dataset')
        migrate_apps = data.pop('migrate_applications', False)
        config = old_config.copy()
        config.update(data)
        config['cidr_v6'] = str(config['cidr_v6'])

        verrors = ValidationErrors()
        if config['pool']:
            if not await self.middleware.run_in_thread(query_imported_fast_impl, [config['pool']]):
                verrors.add('docker_update.pool', 'Pool not found.')

            if not await self.license_active():
                verrors.add(
                    'docker_update.pool',
                    'System is not licensed to use Applications'
                )

        verrors.check()

        if config['address_pools'] != old_config['address_pools']:
            validate_address_pools(
                await self.middleware.call('interface.ip_in_use', {'static': True}), config['address_pools']
            )

        for registry_type in ('secure_registry_mirrors', 'insecure_registry_mirrors'):
            seen = set()
            for index, url in enumerate(config[registry_type]):
                if url in seen:
                    mirror_type = 'secure' if registry_type.startswith('secure_') else 'insecure'
                    verrors.add(f'docker_update.{registry_type}.{index}', f'Duplicate {mirror_type} registry mirror.')
                seen.add(url)

        overlap = set(config['secure_registry_mirrors']) & set(config['insecure_registry_mirrors'])
        if overlap:
            for registry_type in ('secure_registry_mirrors', 'insecure_registry_mirrors'):
                for index, url in enumerate(config[registry_type]):
                    if url in overlap:
                        verrors.add(
                            f'docker_update.{registry_type}.{index}',
                            f'Registry mirror {url} cannot be in both secure and insecure lists.'
                        )

        if migrate_apps:
            if not old_config['pool'] or not config['pool'] or config['pool'] == old_config['pool']:
                verrors.add('docker_update.migrate_applications', 'Select a different destination pool')
            else:
                changed_settings = [
                    key for key in config if key != 'pool' and config[key] != old_config[key]
                ]
                if changed_settings:
                    verrors.add('docker_update.migrate_applications',
                                'Change other Apps settings after moving the Apps pool')
                source_dataset = applications_ds_name(old_config['pool'])
                target_dataset = applications_ds_name(config['pool'])
                for dataset, description, should_exist in (
                    (source_dataset, 'Source Apps dataset', True),
                    (target_dataset, 'Destination Apps dataset', False),
                ):
                    exists = bool(await self.middleware.call('zfs.dataset.query', [['id', '=', dataset]], {
                        'extra': {'retrieve_children': False, 'retrieve_properties': False},
                    }))
                    if exists != should_exist:
                        verrors.add('docker_update.migrate_applications',
                                    f'{description} {dataset!r} must {"exist" if should_exist else "not exist"}')
                target_roots = await self.middleware.call('pool.dataset.query', [['id', '=', config['pool']]], {
                    'extra': {'retrieve_children': False, 'retrieve_properties': False},
                })
                if not target_roots:
                    verrors.add('docker_update.migrate_applications',
                                'Destination pool must be imported')
                else:
                    target_root = await self.middleware.call('pool.dataset.get_instance_quick', config['pool'], {
                        'encryption': True,
                    })
                    if target_root['locked'] or (
                        target_root.get('key_format') or {}
                    ).get('value') == 'PASSPHRASE':
                        verrors.add('docker_update.migrate_applications',
                                    'Destination pool must be unlocked and cannot use passphrase encryption')
                source_roots = await self.middleware.call('pool.dataset.query', [['id', '=', source_dataset]], {
                    'extra': {'retrieve_children': False, 'retrieve_properties': False},
                })
                if source_roots and source_roots[0]['encrypted']:
                    verrors.add('docker_update.migrate_applications',
                                'Encrypted source Apps datasets are not supported')
        verrors.check()

        if migrate_apps:
            await self.middleware.call('docker.migrate_ix_apps_dataset', job, config, old_config)
            job.set_progress(100, 'Application data moved to the selected pool')
            return await self.config()

        if old_config != config:
            address_pools_changed = any(config[k] != old_config[k] for k in ('address_pools', 'cidr_v6'))
            pool_changed = config['pool'] != old_config['pool']
            registry_mirrors_changed = any(
                config[k] != old_config[k] for k in ('secure_registry_mirrors', 'insecure_registry_mirrors')
            )
            if pool_changed:
                # We want to clear upgrade alerts for apps at this point
                await self.middleware.call('app.clear_upgrade_alerts_for_all')
                # We want to stop all apps if pool attr has changed because docker on stopping service
                # does not result in clean umount of ix-apps dataset if we have 20+ running apps
                job.set_progress(15, 'Stopping Apps')
                apps = await self.middleware.call('app.query', [['state', '!=', 'STOPPED']])
                batch_size = 10
                # Let's do this in batches to avoid creating lots of tasks at once
                for i in range(0, len(apps), batch_size):
                    await (await self.middleware.call(
                        'core.bulk', 'app.stop', [[app['name']] for app in apps[i:i + batch_size]]
                    )).wait()

            nvidia_changed = old_config['nvidia'] != config['nvidia']

            if pool_changed or address_pools_changed or nvidia_changed or registry_mirrors_changed:
                job.set_progress(20, 'Stopping Docker service')
                try:
                    await self.middleware.call('service.stop', 'docker')
                except Exception as e:
                    raise CallError(f'Failed to stop docker service: {e}')

                catalog_sync_job = None
                try:
                    catalog_sync_job = await self.middleware.call('docker.fs_manage.umount')
                except CallError as e:
                    # We handle this specially, if for whatever reason ix-apps dataset is not there,
                    # we don't make it fatal to change pools etc - however if some dataset other then
                    # boot pool is mounted at ix-apps dir, then we will error out as it's a problem
                    # and needs to be fixed before we can proceed
                    if e.errno != errno.ENOENT or await self.middleware.call('docker.fs_manage.ix_apps_is_mounted'):
                        raise
                finally:
                    if catalog_sync_job:
                        await catalog_sync_job.wait()

                await self.middleware.call('docker.state.set_status', Status.UNCONFIGURED.value)

            await self.middleware.call('datastore.update', self._config.datastore, old_config['id'], config)

            if nvidia_changed:
                await self.middleware.call('docker.configure_nvidia')

            if pool_changed:
                job.set_progress(60, 'Applying requested configuration')
                await self.middleware.call('docker.setup.status_change')
            elif config['pool'] and (address_pools_changed or nvidia_changed or registry_mirrors_changed):
                job.set_progress(60, 'Starting docker')
                catalog_sync_job = await self.middleware.call('docker.fs_manage.mount')
                if catalog_sync_job:
                    await catalog_sync_job.wait()

                await self.middleware.call('service.start', 'docker')

            if config['pool'] and address_pools_changed:
                job.set_progress(95, 'Initiating redeployment of applications to apply new address pools changes')
                await self.middleware.call(
                    'core.bulk', 'app.redeploy', [
                        [app['name']] for app in await self.middleware.call('app.query', [['state', '!=', 'STOPPED']])
                    ]
                )

        job.set_progress(100, 'Requested configuration applied')
        return await self.config()

    @api_method(DockerStatusArgs, DockerStatusResult, roles=['DOCKER_READ'])
    async def status(self):
        """
        Returns the status of the docker service.
        """
        return await self.middleware.call('docker.state.get_status_dict')

    @api_method(DockerNvidiaPresentArgs, DockerNvidiaPresentResult, roles=['DOCKER_READ'])
    def nvidia_present(self):
        adv_config = self.middleware.call_sync("system.advanced.config")

        for gpu in get_gpus():
            if gpu["addr"]["pci_slot"] in adv_config["isolated_gpu_pci_ids"]:
                continue

            if gpu["vendor"] == "NVIDIA":
                return True

        return False

    @private
    def configure_nvidia(self):
        config = self.middleware.call_sync('docker.config')
        nvidia_sysext_path = '/run/extensions/nvidia.raw'
        if config['nvidia'] and not os.path.exists(nvidia_sysext_path):
            os.makedirs('/run/extensions', exist_ok=True)
            os.symlink('/usr/share/truenas/sysext-extensions/nvidia.raw', nvidia_sysext_path)
            refresh = True
        elif not config['nvidia'] and os.path.exists(nvidia_sysext_path):
            os.unlink(nvidia_sysext_path)
            refresh = True
        else:
            refresh = False

        if refresh:
            subprocess.run(['systemd-sysext', 'refresh'], capture_output=True, check=True, text=True)
            subprocess.run(['ldconfig'], capture_output=True, check=True, text=True)

        if config['nvidia']:
            cp = subprocess.run(
                ['modprobe', '-a', 'nvidia', 'nvidia_drm', 'nvidia_modeset'],
                capture_output=True,
                text=True
            )
            if cp.returncode != 0:
                self.logger.error('Error loading nvidia driver: %s', cp.stderr)


async def setup(middleware):
    try:
        await middleware.call('docker.configure_nvidia')
    except Exception:
        middleware.logger.error('Unhandled exception configuring nvidia', exc_info=True)
