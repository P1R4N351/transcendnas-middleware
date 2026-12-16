# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import asyncio
import inspect
from types import SimpleNamespace

import pytest

from middlewared.plugins.docker.backup_to_pool import BACKUP_SOURCE_PROPERTY, DockerService
from middlewared.service import CallError, ValidationErrors


class FakeJob:
    def __init__(self):
        self.progress = []

    def set_progress(self, percent, description):
        self.progress.append((percent, description))


class FakeReplication:
    def __init__(self, error=None):
        self.error = error
        self.waited = False

    async def wait(self):
        self.waited = True


class FakeMiddleware:
    def __init__(self, *, running=False, snapshot_error=None, replication_error=None, target_exists=False,
                 target_source=None):
        self.running = running
        self.snapshot_error = snapshot_error
        self.replication = FakeReplication(replication_error)
        self.target_exists = target_exists
        self.target_source = target_source
        self.calls = []

    async def call(self, name, *args):
        self.calls.append((name, args))
        if name == 'docker.config':
            return {'pool': 'oldpool'}
        if name == 'pool.dataset.query':
            return [{'id': 'newpool', 'encrypted': False}]
        if name == 'zfs.dataset.query':
            return [{'id': 'newpool/ix-apps', 'properties': {
                BACKUP_SOURCE_PROPERTY: {'value': self.target_source}
            } if self.target_source else {}}] if self.target_exists else []
        if name == 'service.query':
            return {'state': 'RUNNING' if self.running else 'STOPPED'}
        if name == 'zfs.snapshot.create':
            if self.snapshot_error:
                raise self.snapshot_error
            return {'id': 'oldpool/ix-apps@copy'}
        if name == 'replication.run_onetime':
            return self.replication
        return None


def backup(middleware):
    service = SimpleNamespace(middleware=middleware)
    job = FakeJob()
    method = inspect.unwrap(DockerService.backup_to_pool)
    asyncio.run(method(service, job, 'newpool'))
    return job


def test_copy_keeps_active_pool_and_stopped_service_state():
    middleware = FakeMiddleware()
    job = backup(middleware)
    calls = [name for name, _ in middleware.calls]
    assert 'service.stop' not in calls
    assert 'service.start' not in calls
    assert 'datastore.update' not in calls
    assert middleware.replication.waited
    copy_args = next(args[0] for name, args in middleware.calls if name == 'replication.run_onetime')
    assert copy_args['only_from_scratch'] is True
    assert copy_args['also_include_naming_schema'] == [
        'genasis-apps-copy-newpool-%Y-%m-%d_%H-%M-%S'
    ]
    assert ('zfs.dataset.update', ('newpool/ix-apps', {
        'properties': {BACKUP_SOURCE_PROPERTY: {'value': 'oldpool'}}
    })) in middleware.calls
    assert job.progress[-1][0] == 100


def test_running_docker_is_restarted_after_snapshot_failure():
    middleware = FakeMiddleware(running=True, snapshot_error=RuntimeError('snapshot failed'))
    with pytest.raises(RuntimeError, match='snapshot failed'):
        backup(middleware)
    calls = [name for name, _ in middleware.calls]
    assert calls.index('service.stop') < calls.index('zfs.snapshot.create') < calls.index('service.start')
    assert 'replication.run_onetime' not in calls


def test_replication_failure_keeps_source_snapshot_and_pool():
    middleware = FakeMiddleware(running=True, replication_error='copy failed')
    with pytest.raises(CallError, match='source remains active'):
        backup(middleware)
    calls = [name for name, _ in middleware.calls]
    assert middleware.replication.waited
    assert 'zfs.snapshot.delete' not in calls
    assert 'datastore.update' not in calls
    assert calls.index('service.start') < calls.index('replication.run_onetime')


def test_existing_target_is_rejected_before_stopping_docker():
    middleware = FakeMiddleware(running=True, target_exists=True)
    with pytest.raises(ValidationErrors):
        backup(middleware)
    calls = [name for name, _ in middleware.calls]
    assert 'service.stop' not in calls
    assert 'zfs.snapshot.create' not in calls


def test_previous_backup_from_same_source_is_refreshed_incrementally():
    middleware = FakeMiddleware(target_exists=True, target_source='oldpool')
    backup(middleware)
    copy_args = next(args[0] for name, args in middleware.calls if name == 'replication.run_onetime')
    assert copy_args['only_from_scratch'] is False
    assert copy_args['mount'] is False


def test_existing_backup_from_different_source_is_rejected():
    middleware = FakeMiddleware(running=True, target_exists=True, target_source='anotherpool')
    with pytest.raises(ValidationErrors):
        backup(middleware)
    assert not any(name == 'service.stop' for name, _ in middleware.calls)
