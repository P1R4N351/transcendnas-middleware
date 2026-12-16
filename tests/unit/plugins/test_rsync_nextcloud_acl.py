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
