# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Move an Apps dataset between pools while retaining the source for recovery."""

from datetime import datetime
import logging

from middlewared.service import CallError, private, Service
from middlewared.utils import run

from .state_utils import DatasetDefaults, Status, datasets_to_skip_for_snapshot_on_backup
from .utils import applications_ds_name, BACKUP_NAME_PREFIX


logger = logging.getLogger(__name__)


class DockerService(Service):
    @private
    async def migrate_ix_apps_dataset(self, job, config, old_config):
        source_dataset = applications_ds_name(old_config['pool'])
        target_dataset = applications_ds_name(config['pool'])
        stamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        backup_name = f'pool-migrate-{config["pool"]}-{stamp}'
        backup_schema = f'{BACKUP_NAME_PREFIX}pool-migrate-{config["pool"]}-%Y-%m-%d_%H-%M-%S'
        migration_schema = f'genasis-apps-migrate-{config["pool"]}-%Y-%m-%d_%H-%M-%S'

        job.set_progress(25, 'Recording current Apps state')
        backup = await self.middleware.call('docker.backup', backup_name)
        await backup.wait()
        if backup.error:
            raise CallError(f'Could not record Apps state: {backup.error}')

        switched = False
        stopped = False
        destination_created = False
        try:
            job.set_progress(35, 'Stopping Apps for a consistent move')
            if not await self.middleware.call('service.stop', 'docker'):
                running = await self.middleware.call('service.started', 'docker')
                await self.middleware.call('docker.state.set_status',
                                           Status.RUNNING.value if running else Status.FAILED.value)
                raise CallError('Could not stop Docker for a consistent Apps move')
            stopped = True
            await self.middleware.call('docker.state.set_status', Status.MIGRATING.value)
            old_mount_job = await self.middleware.call('docker.fs_manage.umount')
            if old_mount_job:
                await old_mount_job.wait()
                if old_mount_job.error:
                    raise CallError(f'Could not unmount source Apps dataset: {old_mount_job.error}')

            # The initial backup records which apps were running, but its
            # snapshot may precede writes made before Docker stopped. Refresh
            # that same backup name while Apps are quiesced so restore_backup
            # rolls back to the consistent final data, not the early snapshot.
            backup_snapshot = f'{source_dataset}@{BACKUP_NAME_PREFIX}{backup_name}'
            preserved_snapshot = f'{backup_snapshot}-pre-stop'
            await run(['zfs', 'rename', '-r', backup_snapshot, preserved_snapshot])
            try:
                await self.middleware.call(
                    'zettarepl.create_recursive_snapshot_with_exclude', source_dataset,
                    f'{BACKUP_NAME_PREFIX}{backup_name}', datasets_to_skip_for_snapshot_on_backup(source_dataset),
                )
            except Exception as snapshot_error:
                try:
                    await run(['zfs', 'rename', '-r', preserved_snapshot, backup_snapshot])
                except Exception as recovery_error:
                    raise CallError(
                        f'Final Apps snapshot failed: {snapshot_error}; prior backup is retained at '
                        f'{preserved_snapshot!r} but could not be renamed: {recovery_error}'
                    ) from snapshot_error
                raise
            try:
                await self.middleware.call('zfs.snapshot.delete', preserved_snapshot, {'recursive': True})
            except Exception:
                logger.warning('Could not prune preserved Apps snapshot %r', preserved_snapshot, exc_info=True)

            job.set_progress(45, 'Copying Apps data to the selected pool')
            await self.middleware.call('zfs.dataset.create', {
                'name': target_dataset,
                'type': 'FILESYSTEM',
                'properties': DatasetDefaults.create_time_props('ix-apps'),
            })
            destination_created = True
            snapshot = await self.middleware.call('zfs.snapshot.create', {
                'dataset': source_dataset,
                'naming_schema': migration_schema,
                'recursive': True,
            })
            replication = await self.middleware.call('replication.run_onetime', {
                'direction': 'PUSH',
                'transport': 'LOCAL',
                'source_datasets': [source_dataset],
                'target_dataset': target_dataset,
                'recursive': True,
                'also_include_naming_schema': [backup_schema, migration_schema],
                'retention_policy': 'SOURCE',
                'replicate': True,
                'readonly': 'IGNORE',
                'exclude_mountpoint_property': False,
            })
            await replication.wait()
            if replication.error:
                raise CallError(f'Apps copy failed at snapshot {snapshot["id"]}: {replication.error}')

            job.set_progress(70, 'Restoring Apps on the selected pool')
            await self.middleware.call('datastore.update', 'services.docker', old_config['id'], config)
            switched = True
            restore = await self.middleware.call('docker.restore_backup', backup_name)
            await restore.wait()
            if restore.error:
                raise CallError(f'Apps restore failed: {restore.error}')
        except Exception as error:
            if switched:
                # Restore may have started Docker or mounted the destination before
                # failing. Stop it and release that mount while the destination is
                # still the configured pool, then return to the original pool.
                try:
                    if not await self.middleware.call('service.stop', 'docker'):
                        raise CallError('Could not stop Docker to release the destination')
                    target_mount_job = await self.middleware.call('docker.fs_manage.umount')
                    if target_mount_job:
                        await target_mount_job.wait()
                        if target_mount_job.error:
                            raise CallError(f'Could not unmount destination Apps dataset: {target_mount_job.error}')
                except Exception as recovery_error:
                    await self.middleware.call('docker.state.set_status', Status.MIGRATION_FAILED.value)
                    raise CallError(
                        f'Apps move failed: {error}; destination could not be released: {recovery_error}. '
                        f'The original pool {old_config["pool"]!r} and backup {backup_name!r} remain.'
                    ) from error
                await self.middleware.call('datastore.update', 'services.docker', old_config['id'], old_config)
            recovery_error = None
            if stopped:
                try:
                    await self.middleware.call('docker.setup.status_change')
                except Exception as failure:
                    recovery_error = failure
                    await self.middleware.call('docker.state.set_status', Status.MIGRATION_FAILED.value)
            cleanup_error = None
            if destination_created and not switched:
                # This operation created the destination. Cleanup must still run
                # when restarting the source fails, so retry can use this pool.
                try:
                    await self.middleware.call('zfs.dataset.delete', target_dataset, {'recursive': True})
                except Exception as failure:
                    cleanup_error = failure
            if recovery_error or cleanup_error:
                raise CallError(
                    f'Apps move failed: {error}; source recovery: {recovery_error}; '
                    f'destination cleanup: {cleanup_error}. The original pool '
                    f'{old_config["pool"]!r} and backup {backup_name!r} remain.'
                ) from error
            raise

        job.set_progress(95, 'Apps data moved; original pool and backup retained for recovery')
