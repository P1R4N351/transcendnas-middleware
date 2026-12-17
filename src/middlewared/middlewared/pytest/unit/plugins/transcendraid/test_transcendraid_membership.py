# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=MPL-2.0
# AI-NOTICE:Project=TranscendNAS
# AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
# SPDX-License-Identifier: MPL-2.0
# Copyright (c) 2026 PiSCES - The Piranesi-Satraj Composite Expert System.
import os

import pytest

from middlewared.plugins.transcendraid_ import membership


@pytest.fixture
def block(tmp_path):
    """Fake udev link directories and sysfs: disks sdb, sdc, nvme0n1 with partitions."""
    by_partlabel = tmp_path / 'by-partlabel'
    md_dir = tmp_path / 'md'
    sys_class_block = tmp_path / 'sys' / 'class' / 'block'
    devices = tmp_path / 'sys' / 'devices'
    for directory in (by_partlabel, md_dir, sys_class_block):
        directory.mkdir(parents=True)

    def partition(disk, part):
        node = devices / 'block' / disk / part
        node.mkdir(parents=True)
        (node / 'partition').write_text('1\n')
        (sys_class_block / part).symlink_to(node)

    for disk, part in (('sdb', 'sdb1'), ('sdb', 'sdb2'), ('sdc', 'sdc1'), ('nvme0n1', 'nvme0n1p1'),
                       ('sdd', 'sdd1'), ('sde', 'sde1')):
        partition(disk, part)
    # A whole disk has no 'partition' attribute.
    (devices / 'block' / 'sdf').mkdir(parents=True)
    (sys_class_block / 'sdf').symlink_to(devices / 'block' / 'sdf')

    links = {
        'tank_d0_p1': '/dev/sdb1', 'tank_d0_p2': '/dev/sdb2', 'tank_d1_p1': '/dev/sdc1', 'tank_d2_p1': '/dev/nvme0n1p1',
        # These belong to other pools or are not TranscendRAID labels.
        'tank_d0_d1_p2': '/dev/sdd1', 'tankx_d0_p1': '/dev/sde1', 'tank_data': '/dev/sdf', 'tank_d0_p1x': '/dev/sdf',
    }
    for label, target in links.items():
        (by_partlabel / label).symlink_to(target)
    for link, target in (('tank_z0', '/dev/md127'), ('tank_z11', '/dev/md126'), ('tank_zz', '/dev/md125'),
                         ('tank2_z0', '/dev/md124')):
        (md_dir / link).symlink_to(target)
    return {'by_partlabel': str(by_partlabel), 'sys_class_block': str(sys_class_block), 'md_dir': str(md_dir),
            'sys_block': str(tmp_path / 'sys' / 'block')}


def test_pool_partitions_match_only_this_pools_labels(block):
    assert membership.pool_partitions('tank', block['by_partlabel']) == {
        'tank_d0_p1': 'sdb1', 'tank_d0_p2': 'sdb2', 'tank_d1_p1': 'sdc1', 'tank_d2_p1': 'nvme0n1p1',
    }
    assert membership.pool_partitions('tank_d0', block['by_partlabel']) == {'tank_d0_d1_p2': 'sdd1'}


def test_parent_disk(block):
    assert membership.parent_disk('sdb2', block['sys_class_block']) == 'sdb'
    assert membership.parent_disk('nvme0n1p1', block['sys_class_block']) == 'nvme0n1'
    assert membership.parent_disk('sdf', block['sys_class_block']) is None
    assert membership.parent_disk('sdz9', block['sys_class_block']) is None


def test_pool_disks(block):
    assert membership.pool_disks('tank', by_partlabel=block['by_partlabel'],
                                 sys_class_block=block['sys_class_block']) == {'sdb', 'sdc', 'nvme0n1'}
    assert membership.pool_disks('absent', by_partlabel=block['by_partlabel'],
                                 sys_class_block=block['sys_class_block']) == set()


def test_pool_disks_skips_excluded_drives(block):
    disks = membership.pool_disks('tank', frozenset({'d0'}), by_partlabel=block['by_partlabel'],
                                  sys_class_block=block['sys_class_block'])
    assert disks == {'sdc', 'nvme0n1'}


def test_label_drive_id():
    assert membership.label_drive_id('tank', 'tank_d12_p3') == 'd12'
    assert membership.label_drive_id('tank_d0', 'tank_d0_d1_p2') == 'd1'


def test_disks_by_pool(block):
    owners = membership.disks_by_pool(['tank', 'tankx'], by_partlabel=block['by_partlabel'],
                                      sys_class_block=block['sys_class_block'])
    assert owners == {'sdb': 'tank', 'sdc': 'tank', 'nvme0n1': 'tank', 'sde': 'tankx'}
    owners = membership.disks_by_pool(['tank', 'tankx'], {'tank': frozenset({'d1'})},
                                      by_partlabel=block['by_partlabel'], sys_class_block=block['sys_class_block'])
    assert owners == {'sdb': 'tank', 'nvme0n1': 'tank', 'sde': 'tankx'}


def test_missing_udev_directory_means_no_members(tmp_path):
    assert membership.pool_partitions('tank', str(tmp_path / 'absent')) == {}


def test_zone_arrays(block):
    assert membership.zone_arrays('tank', block['md_dir']) == ['md127', 'md126']
    assert membership.zone_arrays('tank2', block['md_dir']) == ['md124']


def write_md(sys_block, md, action, completed):
    md_sysfs = os.path.join(sys_block, md, 'md')
    os.makedirs(md_sysfs)
    with open(os.path.join(md_sysfs, 'sync_action'), 'w') as f:
        f.write(action + '\n')
    with open(os.path.join(md_sysfs, 'sync_completed'), 'w') as f:
        f.write(completed + '\n')


def test_sync_percent(block):
    write_md(block['sys_block'], 'md127', 'recover', '100 / 400')
    write_md(block['sys_block'], 'md126', 'idle', 'none')
    write_md(block['sys_block'], 'md125', 'resync', 'delayed')
    assert membership.sync_percent('md127', block['sys_block']) == 25.0
    assert membership.sync_percent('md126', block['sys_block']) is None
    assert membership.sync_percent('md125', block['sys_block']) == 0.0
    assert membership.sync_percent('md1', block['sys_block']) is None


def test_pool_sync_percent_reports_the_slowest_zone(block):
    write_md(block['sys_block'], 'md127', 'recover', '300 / 400')
    write_md(block['sys_block'], 'md126', 'reshape', '100 / 1000')
    assert membership.pool_sync_percent('tank', block['md_dir'], block['sys_block']) == 10.0


def test_pool_sync_percent_is_none_when_idle(block):
    write_md(block['sys_block'], 'md127', 'idle', 'none')
    write_md(block['sys_block'], 'md126', 'idle', 'none')
    assert membership.pool_sync_percent('tank', block['md_dir'], block['sys_block']) is None


def test_bounded_listing(block, monkeypatch):
    monkeypatch.setattr(membership, 'MAX_LINKS', 3)
    with pytest.raises(RuntimeError):
        membership.pool_partitions('tank', block['by_partlabel'])
