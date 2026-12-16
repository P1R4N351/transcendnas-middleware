# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""The old Apps pool must survive copy and restore failures."""

import asyncio
import inspect
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from middlewared.plugins.docker.migrate import DockerService
from middlewared.service import CallError


OLD = {'id': 1, 'pool': 'oldpool'}
NEW = {'id': 1, 'pool': 'newpool'}


class Job:
    def __init__(self, error=None):
        self.error = error
        self.progress = []

    async def wait(self):
        return None

    def set_progress(self, *progress):
        self.progress.append(progress)


class Middleware:
    def __init__(self, *, replication_error=None, restore_error=None, recovery_error=None, snapshot_error=None):
        self.replication_error = replication_error
        self.restore_error = restore_error
        self.recovery_error = recovery_error
        self.snapshot_error = snapshot_error
        self.commands = []
        self.pool = 'oldpool'
        self.calls = []

    async def call(self, name, *args):
        self.calls.append((name, args))
        if name == 'docker.backup':
            return Job()
        if name == 'service.stop':
            return True
        if name == 'zettarepl.create_recursive_snapshot_with_exclude' and self.snapshot_error:
            raise RuntimeError(self.snapshot_error)
        if name == 'zfs.snapshot.create':
            return {'id': 'oldpool/ix-apps@migration'}
        if name == 'replication.run_onetime':
            return Job(self.replication_error)
        if name == 'datastore.update':
            self.pool = args[2]['pool']
        if name == 'docker.restore_backup':
            return Job(self.restore_error)
        if name == 'docker.setup.status_change' and self.recovery_error:
            raise RuntimeError(self.recovery_error)
        return None


def migrate(middleware):
    job = Job()
    method = inspect.unwrap(DockerService.migrate_ix_apps_dataset)
    async def record_run(command):
        middleware.commands.append(command)
    with patch('middlewared.plugins.docker.migrate.run', record_run):
        asyncio.run(method(SimpleNamespace(middleware=middleware), job, NEW, OLD))
    return job


def test_move_preserves_original_pool_and_backup():
    middleware = Middleware()
    job = migrate(middleware)
    calls = [name for name, _ in middleware.calls]
    replication = next(args[0] for name, args in middleware.calls if name == 'replication.run_onetime')
    assert middleware.pool == 'newpool'
    assert calls.index('service.stop') < calls.index('zettarepl.create_recursive_snapshot_with_exclude')
    assert calls.index('zettarepl.create_recursive_snapshot_with_exclude') < calls.index('zfs.snapshot.delete')
    assert calls.index('zfs.snapshot.delete') < calls.index('zfs.snapshot.create')
    assert len(middleware.commands) == 1
    assert middleware.commands[0][:3] == ['zfs', 'rename', '-r']
    assert calls.index('zfs.snapshot.create') < calls.index('datastore.update')
    assert len(replication['also_include_naming_schema']) == 2
    assert 'mount' not in replication  # Default mounts the destination for backup restore.
    assert 'docker.delete_backup' not in calls
    assert calls.count('zfs.snapshot.delete') == 1
    assert job.progress[-1][0] == 95


def test_copy_failure_restarts_original_pool_without_switch():
    middleware = Middleware(replication_error='copy failed')
    with pytest.raises(CallError, match='copy failed'):
        migrate(middleware)
    calls = [name for name, _ in middleware.calls]
    assert middleware.pool == 'oldpool'
    assert 'docker.restore_backup' not in calls
    assert 'docker.setup.status_change' in calls
    assert 'docker.delete_backup' not in calls
    assert calls.count('zfs.dataset.delete') == 1


def test_restore_failure_releases_destination_and_returns_to_original_pool():
    middleware = Middleware(restore_error='restore failed')
    with pytest.raises(CallError, match='restore failed'):
        migrate(middleware)
    calls = [name for name, _ in middleware.calls]
    assert middleware.pool == 'oldpool'
    assert calls.count('service.stop') == 2
    unmounts = [i for i, name in enumerate(calls) if name == 'docker.fs_manage.umount']
    assert len(unmounts) == 2
    assert calls.index('docker.restore_backup') < unmounts[1]
    assert 'docker.setup.status_change' in calls
    assert 'docker.delete_backup' not in calls


def test_recovery_failure_is_reported_and_keeps_original_pool():
    middleware = Middleware(replication_error='copy failed', recovery_error='source start failed')
    with pytest.raises(CallError, match='source recovery: source start failed'):
        migrate(middleware)
    assert middleware.pool == 'oldpool'
    assert any(
        name == 'docker.state.set_status' and args[0] == 'MIGRATION_FAILED'
        for name, args in middleware.calls
    )


def test_final_snapshot_failure_restores_previous_backup_name():
    middleware = Middleware(snapshot_error='new snapshot failed')
    with pytest.raises(RuntimeError, match='new snapshot failed'):
        migrate(middleware)
    assert len(middleware.commands) == 2
    assert middleware.commands[1][3:] == middleware.commands[0][3:][::-1]
    assert 'zfs.snapshot.delete' not in [name for name, _ in middleware.calls]


def test_source_recovery_failure_still_cleans_new_destination():
    middleware = Middleware(replication_error='copy failed', recovery_error='source start failed')
    with pytest.raises(CallError, match='source recovery: source start failed'):
        migrate(middleware)
    assert 'zfs.dataset.delete' in [name for name, _ in middleware.calls]
