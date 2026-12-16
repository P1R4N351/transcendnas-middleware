# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=BSD-2-Clause
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Select only the exact local rsync destination dataset for Nextcloud ACL compatibility."""

import os


def nextcloud_rsync_acl_dataset(task, datasets):
    if task['direction'] != 'PULL':
        return None

    destination = os.path.normpath(task['path'])
    if not destination.startswith('/mnt/'):
        return None

    for dataset in datasets:
        mountpoint = dataset.get('mountpoint')
        mountpoint_value = mountpoint.get('value') if isinstance(mountpoint, dict) else mountpoint
        acltype = dataset.get('acltype') or {}
        aclmode = dataset.get('aclmode') or {}
        if (
            mountpoint_value == destination
            and acltype.get('value') == 'NFSV4'
            and aclmode.get('value') == 'RESTRICTED'
        ):
            return dataset['id']

    return None
