# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=MPL-2.0
# AI-NOTICE:Project=TranscendNAS
# AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
# SPDX-License-Identifier: MPL-2.0
# Copyright (c) 2026 PiSCES - The Piranesi-Satraj Composite Expert System.
import pydantic
import pytest

from middlewared.api.v25_04_2 import transcendraid as api
from middlewared.plugins.transcendraid_ import cli


def test_create_defaults():
    args = api.TranscendRAIDPoolCreateArgs(data={'name': 'tank', 'disks': ['sdb', 'nvme0n1']})
    assert args.data.redundancy == 'SDR'
    assert args.data.force_wipe is False


@pytest.mark.parametrize('data', [
    {'name': 'Tank', 'disks': ['sdb', 'sdc']},
    {'name': 't', 'disks': ['sdb', 'sdc']},
    {'name': 'tank', 'disks': ['sdb']},
    {'name': 'tank', 'disks': ['sdb', '../sdc']},
    {'name': 'tank', 'disks': ['sdb', 'sdc'], 'redundancy': 'raid5'},
    {'name': 'tank', 'disks': ['sdb', 'sdc'], 'extra': 1},
])
def test_create_refuses_invalid_requests(data):
    with pytest.raises(pydantic.ValidationError):
        api.TranscendRAIDPoolCreateArgs(data=data)


def test_api_pool_name_pattern_matches_the_engine():
    for name in ('tank', 'media-2', 'a_b', 'z' * 32):
        assert cli.POOL_NAME_RE.fullmatch(name)
        api.TranscendRAIDPoolAssembleArgs(name=name)
    for name in ('z' * 33, '2tank', 'ta nk', 'tank;rm'):
        assert not cli.POOL_NAME_RE.fullmatch(name)
        with pytest.raises(pydantic.ValidationError):
            api.TranscendRAIDPoolAssembleArgs(name=name)


def test_remove_accepts_drive_id_or_disk_name():
    assert api.TranscendRAIDPoolRemoveDiskArgs(name='tank', data={'drive': 'd3'}).data.drive == 'd3'
    assert api.TranscendRAIDPoolRemoveDiskArgs(name='tank', data={'drive': 'sdc'}).data.drive == 'sdc'
    with pytest.raises(pydantic.ValidationError):
        api.TranscendRAIDPoolRemoveDiskArgs(name='tank', data={'drive': '/dev/sdc'})


def test_entry_accepts_what_pool_entry_builds():
    entry = cli.pool_entry('tank', None, None, {'sdb'}, 'pool state not found')
    assert api.TranscendRAIDPoolEntry(**entry).state == 'UNKNOWN'


def test_plan_sizes_must_be_positive():
    with pytest.raises(pydantic.ValidationError):
        api.TranscendRAIDPoolPlanArgs(data={'sizes': [0, 10]})


def test_assemble_without_missing_and_relayout_args():
    assert api.TranscendRAIDPoolAssembleArgs(name='tank').options.without_missing is False
    assert api.TranscendRAIDPoolAssembleArgs(name='tank', options={'without_missing': True}).options.without_missing is True
    assert api.TranscendRAIDPoolRelayoutArgs(name='tank').name == 'tank'
    assert api.TranscendRAIDPoolDestroyArgs(name='tank', data={'confirm': True}).data.confirm is True
