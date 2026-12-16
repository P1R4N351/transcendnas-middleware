# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=BSD-2-Clause
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

from middlewared.plugins.rsync_.nextcloud_acl import nextcloud_rsync_acl_dataset


def dataset(path, *, mode='RESTRICTED', acltype='NFSV4'):
    return {
        'id': path.removeprefix('/mnt/'),
        'mountpoint': {'value': path},
        'acltype': {'value': acltype},
        'aclmode': {'value': mode},
    }


def test_only_exact_local_pull_root_is_selected():
    task = {'direction': 'PULL', 'path': '/mnt/orchid/users/'}
    assert nextcloud_rsync_acl_dataset(task, [dataset('/mnt/orchid/users')]) == 'orchid/users'
    assert nextcloud_rsync_acl_dataset(task, [dataset('/mnt/orchid')]) is None
    assert nextcloud_rsync_acl_dataset({'direction': 'PUSH', 'path': task['path']}, [dataset('/mnt/orchid/users')]) is None


def test_unrelated_acl_modes_are_untouched():
    task = {'direction': 'PULL', 'path': '/mnt/orchid/users'}
    assert nextcloud_rsync_acl_dataset(task, [dataset(task['path'], mode='PASSTHROUGH')]) is None
    assert nextcloud_rsync_acl_dataset(task, [dataset(task['path'], acltype='POSIX')]) is None



def test_live_dataset_mountpoint_string_is_supported():
    task = {'direction': 'PULL', 'path': '/mnt/orchid/users'}
    dataset_record = dataset('/mnt/orchid/users')
    dataset_record['mountpoint'] = '/mnt/orchid/users'
    assert nextcloud_rsync_acl_dataset(task, [dataset_record]) == 'orchid/users'


def test_authorized_task_save_prepares_only_exact_destination():
    import asyncio
    from types import SimpleNamespace

    from middlewared.plugins.rsync import RsyncTaskService

    calls = []

    class Middleware:
        async def call(self, method, *args):
            calls.append((method, args))
            if method == 'keyvalue.get':
                return True
            if method == 'pool.dataset.query':
                return [dataset('/mnt/orchid/users') | {'children': []}]
            if method == 'pool.dataset.update':
                return None
            raise AssertionError(method)

    service = SimpleNamespace(middleware=Middleware())
    app = SimpleNamespace(authenticated_credentials=SimpleNamespace(has_role=lambda role: role == 'DATASET_WRITE'))
    asyncio.run(RsyncTaskService._prepare_nextcloud_acl(service, app, {
        'enabled': True, 'direction': 'PULL', 'path': '/mnt/orchid/users',
    }))
    assert ('pool.dataset.update', ('orchid/users', {'aclmode': 'PASSTHROUGH'})) in calls


def test_task_writer_without_dataset_role_cannot_change_acl():
    import asyncio
    import errno
    from types import SimpleNamespace

    from middlewared.plugins.rsync import RsyncTaskService
    from middlewared.service import CallError

    calls = []

    class Middleware:
        async def call(self, method, *args):
            calls.append(method)
            if method == 'keyvalue.get':
                return True
            if method == 'pool.dataset.query':
                return [dataset('/mnt/orchid/users') | {'children': []}]
            raise AssertionError(method)

    service = SimpleNamespace(middleware=Middleware())
    app = SimpleNamespace(authenticated_credentials=SimpleNamespace(has_role=lambda role: False))
    try:
        asyncio.run(RsyncTaskService._prepare_nextcloud_acl(service, app, {
            'enabled': True, 'direction': 'PULL', 'path': '/mnt/orchid/users',
        }))
    except CallError as error:
        assert error.errno == errno.EACCES
    else:
        raise AssertionError('task writer changed dataset ACL without DATASET_WRITE')
    assert 'pool.dataset.update' not in calls


def test_child_dataset_blocks_automatic_parent_policy_change():
    import asyncio
    import errno
    from types import SimpleNamespace

    from middlewared.plugins.rsync import RsyncTaskService
    from middlewared.service import CallError

    calls = []

    class Middleware:
        async def call(self, method, *args):
            calls.append(method)
            if method == 'keyvalue.get':
                return True
            if method == 'pool.dataset.query':
                return [dataset('/mnt/orchid/users') | {'children': [dataset('/mnt/orchid/users/other')]}]
            raise AssertionError(method)

    service = SimpleNamespace(middleware=Middleware())
    app = SimpleNamespace(authenticated_credentials=SimpleNamespace(has_role=lambda role: True))
    try:
        asyncio.run(RsyncTaskService._prepare_nextcloud_acl(service, app, {
            'enabled': True, 'direction': 'PULL', 'path': '/mnt/orchid/users',
        }))
    except CallError as error:
        assert error.errno == errno.EINVAL
    else:
        raise AssertionError('parent ACL changed despite child datasets')
    assert 'pool.dataset.update' not in calls


def test_acl_preparation_requires_dataset_authority_and_no_child_datasets():
    import asyncio
    import errno
    from types import SimpleNamespace

    from middlewared.plugins.rsync import RsyncTaskService
    from middlewared.service import CallError

    class Middleware:
        def __init__(self):
            self.children = []
            self.calls = []

        async def call(self, method, *args):
            self.calls.append(method)
            if method == 'keyvalue.get':
                return True
            if method == 'pool.dataset.query':
                return [dataset('/mnt/orchid/users') | {'children': self.children}]
            if method == 'pool.dataset.update':
                return None
            raise AssertionError(method)

    backend = Middleware()
    service = SimpleNamespace(middleware=backend)
    task = {'enabled': True, 'direction': 'PULL', 'path': '/mnt/orchid/users'}

    def save(has_role):
        app = SimpleNamespace(authenticated_credentials=SimpleNamespace(has_role=lambda role: has_role))
        asyncio.run(RsyncTaskService._prepare_nextcloud_acl(service, app, task))

    try:
        save(False)
    except CallError as error:
        assert error.errno == errno.EACCES
    else:
        raise AssertionError('task writer changed dataset ACL without DATASET_WRITE')
    assert 'pool.dataset.update' not in backend.calls

    backend.children = [dataset('/mnt/orchid/users/other')]
    try:
        save(True)
    except CallError as error:
        assert error.errno == errno.EINVAL
    else:
        raise AssertionError('parent ACL changed despite child datasets')
    assert 'pool.dataset.update' not in backend.calls

    backend.children = []
    save(True)
    assert backend.calls.count('pool.dataset.update') == 1
