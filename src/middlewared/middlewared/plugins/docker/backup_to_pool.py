# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Copy Apps data to another pool without changing the active pool."""

from middlewared.api import api_method
from middlewared.api.current import DockerBackupToPoolArgs, DockerBackupToPoolResult
from middlewared.service import CallError, job, Service, ValidationErrors

from .state_utils import Status
from .utils import applications_ds_name

BACKUP_SOURCE_PROPERTY = 'org.genasis:apps-backup-source'


class DockerService(Service):
    class Config:
        cli_namespace = 'app.docker'

    @api_method(
        DockerBackupToPoolArgs, DockerBackupToPoolResult,
        audit='Docker: Backup to pool',
        audit_extended=lambda target_pool: target_pool,
        roles=['DOCKER_WRITE'],
    )
    @job(lock='docker_update')
    async def backup_to_pool(self, job, target_pool):
        """Copy Apps to another pool, incrementally refreshing a prior copy."""
        config = await self.middleware.call('docker.config')
        source_pool = config['pool']
        errors = ValidationErrors()
        if not source_pool:
            errors.add('target_pool', 'Apps has no configured source pool')
        elif target_pool == source_pool:
            errors.add('target_pool', 'Target pool must differ from the active Apps pool')
        if '/' in target_pool:
            errors.add('target_pool', 'Target must be a pool, not a dataset')

        target_roots = await self.middleware.call('pool.dataset.query', [['id', '=', target_pool]], {
            'extra': {'retrieve_children': False, 'retrieve_properties': False},
        })
        if not target_roots:
            errors.add('target_pool', 'Target pool is not imported')
        elif target_roots[0]['encrypted']:
            errors.add('target_pool', 'Encrypted target pools are not supported by this copy operation')

        target_dataset = applications_ds_name(target_pool)
        existing_target = await self.middleware.call('zfs.dataset.query', [['id', '=', target_dataset]], {
            'extra': {'retrieve_children': False, 'properties': [], 'user_properties': True},
        })
        if existing_target and existing_target[0]['properties'].get(BACKUP_SOURCE_PROPERTY, {}).get('value') != source_pool:
            errors.add('target_pool', f'{target_dataset!r} is not an Apps backup from {source_pool!r}')
        errors.check()

        source_dataset = applications_ds_name(source_pool)
        schema = f'genasis-apps-copy-{target_pool}-%Y-%m-%d_%H-%M-%S'
        service = await self.middleware.call('service.query', [['service', '=', 'docker']], {'get': True})
        was_running = service['state'] == 'RUNNING'
        job.set_progress(10, 'Taking a consistent Apps snapshot')
        if was_running:
            if not await self.middleware.call('service.stop', 'docker'):
                running = await self.middleware.call('service.started', 'docker')
                await self.middleware.call('docker.state.set_status',
                                           Status.RUNNING.value if running else Status.FAILED.value)
                raise CallError('Could not stop Docker for a consistent Apps snapshot')
        snapshot_error = None
        try:
            snapshot = await self.middleware.call('zfs.snapshot.create', {
                'dataset': source_dataset,
                'naming_schema': schema,
                'recursive': True,
            })
        except Exception as error:
            snapshot_error = error
            raise
        finally:
            if was_running:
                if not await self.middleware.call('service.start', 'docker'):
                    if snapshot_error is not None:
                        raise CallError(
                            f'Apps snapshot failed: {snapshot_error}; Docker also failed to restart'
                        ) from snapshot_error
                    raise CallError('Apps snapshot completed, but Docker failed to restart')

        job.set_progress(45, 'Copying Apps dataset to target pool')
        replication = await self.middleware.call('replication.run_onetime', {
            'direction': 'PUSH',
            'transport': 'LOCAL',
            'source_datasets': [source_dataset],
            'target_dataset': target_dataset,
            'recursive': True,
            'also_include_naming_schema': [schema],
            'retention_policy': 'SOURCE',
            'replicate': True,
            'readonly': 'IGNORE',
            'exclude_mountpoint_property': False,
            'only_from_scratch': not bool(existing_target),
            'mount': False,
        })
        try:
            await replication.wait()
            if replication.error:
                raise CallError(
                    f'Apps pool copy failed; source remains active and snapshot {snapshot["id"]!r} is retained: '
                    f'{replication.error}'
                )
            await self.middleware.call('zfs.dataset.update', target_dataset, {
                'properties': {BACKUP_SOURCE_PROPERTY: {'value': source_pool}},
            })
        except Exception as error:
            # Replication creates the target itself. A different replication may
            # have won the race after our initial query, so ownership is unknown.
            # Leave that dataset intact for inspection rather than delete data
            # this job did not prove it created.
            raise CallError(
                f'Apps copy failed: {error}. Source and snapshot remain; inspect '
                f'{target_dataset!r} before retrying.'
            ) from error
        job.set_progress(100, 'Apps dataset copied; active pool unchanged')
