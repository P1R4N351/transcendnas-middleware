# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=MPL-2.0
# AI-NOTICE:Project=TranscendNAS
# AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
# SPDX-License-Identifier: MPL-2.0
# Copyright (c) 2026 PiSCES - The Piranesi-Satraj Composite Expert System.
import json

import pytest

from middlewared.plugins.transcendraid_ import cli


STATUS_REPORT = {
    'pool': 'tank', 'state': 'DEGRADED', 'pending_remove': None, 'redundancy': 'sdr', 'pending_reclaim': None,
    'mountpoint': '/mnt/tank', 'mounted': True, 'raw_bytes': 10 * 2 ** 30, 'protected_usable_bytes': 6 * 2 ** 30,
    'btrfs_device_size_bytes': 6 * 2 ** 30, 'used_bytes': 2 ** 30, 'free_est_bytes': 5 * 2 ** 30,
    'unprotected_tail_bytes': 2 * 2 ** 30, 'degraded_zones': 1, 'missing_zones': 0,
    'drives': [
        {'drive_id': 'd0', 'path': '/dev/sdb', 'size_bytes': 2 * 2 ** 30, 'status': 'online'},
        {'drive_id': 'd1', 'path': None, 'size_bytes': 4 * 2 ** 30, 'status': 'missing'},
    ],
    'zones': [
        {'zone_idx': 0, 'md_path': '/dev/md/tank_z0', 'real_dev': '/dev/md127', 'raid_level': 'raid5',
         'raid_devices': 3, 'degraded': True, 'sync_action': 'idle'},
    ],
    'unprotected_tails': [], 'survivability': [], 'quarantined_slices': [], 'quarantined_bytes': 0,
}


def result(rc, stdout='', stderr=''):
    return cli.CliResult(rc, stdout, stderr)


def test_build_argv_puts_global_options_before_the_subcommand():
    argv = cli.build_argv('add', pool='tank', options=['--device', '/dev/sdc'], binary='/bin/tr', state_dir='/s')
    assert argv == ['/bin/tr', '--state-dir', '/s', '--json', 'add', '--pool', 'tank', '--device', '/dev/sdc']


def test_build_argv_without_pool():
    argv = cli.build_argv('plan', options=['--sizes', '1,2'], binary='/bin/tr', state_dir='/s')
    assert argv == ['/bin/tr', '--state-dir', '/s', '--json', 'plan', '--sizes', '1,2']


@pytest.mark.parametrize('pool', ['Tank', 't', '1tank', 'tank/x', 'tank x', 'a' * 33, '-tank'])
def test_build_argv_refuses_invalid_pool_names(pool):
    with pytest.raises(AssertionError):
        cli.build_argv('status', pool=pool)


def test_build_argv_refuses_option_shaped_command():
    with pytest.raises(AssertionError):
        cli.build_argv('--help')


def test_build_argv_refuses_non_string_options():
    with pytest.raises(AssertionError):
        cli.build_argv('status', pool='tank', options=['--margin', 0.25])


def test_decode_returns_report_on_success():
    assert cli.decode(result(0, json.dumps({'pool': 'tank'}))) == {'pool': 'tank'}


def test_decode_reports_the_tools_own_error_line():
    stderr = 'some warning\ntranscendraid error: device does not exist: /dev/sdz\n'
    with pytest.raises(cli.TranscendRAIDCliError) as e:
        cli.decode(result(2, '', stderr))
    assert str(e.value) == 'device does not exist: /dev/sdz'
    assert e.value.returncode == 2


def test_decode_accepts_monitor_alert_only_exit_when_asked():
    report = {'action': 'alert_only'}
    assert cli.decode(result(1, json.dumps(report)), alert_ok=True) == report
    with pytest.raises(cli.TranscendRAIDCliError):
        cli.decode(result(1, json.dumps(report)))


def test_decode_refuses_exit_two_even_when_alerts_are_accepted():
    with pytest.raises(cli.TranscendRAIDCliError):
        cli.decode(result(2, json.dumps({'action': 'alert_only'}), 'transcendraid error: locked'), alert_ok=True)


@pytest.mark.parametrize('stdout', ['', 'not json', '[1, 2]', '"text"'])
def test_decode_refuses_output_that_is_not_a_json_object(stdout):
    with pytest.raises(cli.TranscendRAIDCliError):
        cli.decode(result(0, stdout))


def test_error_message_falls_back_to_last_line_then_status():
    assert cli.error_message(result(2, '', 'usage: transcendraid\ntranscendraid: error: bad arg\n')) == \
        'transcendraid: error: bad arg'
    assert cli.error_message(result(9)) == 'TranscendRAID exited with status 9 and no message'


def test_redundancy_arg():
    assert cli.redundancy_arg('SDR') == 'sdr'
    assert cli.redundancy_arg('DDR') == 'ddr'
    with pytest.raises(AssertionError):
        cli.redundancy_arg('sdr')


def write_state(directory, name, **overrides):
    state = {'schema': cli.STATE_SCHEMA, 'pool': name, 'mountpoint': f'/mnt/{name}', 'redundancy': 'ddr',
             'drives': [], 'zones': []}
    state.update(overrides)
    (directory / f'{name}.json').write_text(json.dumps(state))
    return state


def test_pool_names_lists_only_pool_state_files(tmp_path):
    write_state(tmp_path, 'tank')
    write_state(tmp_path, 'media-2')
    (tmp_path / 'tank.lock').write_text('')
    (tmp_path / 'tank-grow-z3.bak').write_text('')
    (tmp_path / '.tank-abc123').write_text('{}')
    (tmp_path / 'Bad.json').write_text('{}')
    (tmp_path / 'x.json').write_text('{}')
    assert cli.pool_names(str(tmp_path)) == ['media-2', 'tank']


def test_pool_names_of_missing_directory_is_empty(tmp_path):
    assert cli.pool_names(str(tmp_path / 'absent')) == []


def test_pool_names_refuses_an_unbounded_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, 'MAX_STATE_ENTRIES', 2)
    for name in ('aa', 'bb', 'cc'):
        write_state(tmp_path, name)
    with pytest.raises(cli.TranscendRAIDCliError):
        cli.pool_names(str(tmp_path))


def test_read_state_checks_schema_and_pool(tmp_path):
    saved = write_state(tmp_path, 'tank')
    assert cli.read_state('tank', str(tmp_path)) == saved
    write_state(tmp_path, 'wrong', pool='tank')
    assert cli.read_state('wrong', str(tmp_path)) is None
    write_state(tmp_path, 'old', schema='transcendraid.pool/v0')
    assert cli.read_state('old', str(tmp_path)) is None
    (tmp_path / 'corrupt.json').write_text('{truncated')
    assert cli.read_state('corrupt', str(tmp_path)) is None
    assert cli.read_state('absent', str(tmp_path)) is None


def test_pool_entry_from_a_status_report():
    entry = cli.pool_entry('tank', STATUS_REPORT, None, {'sdc', 'sdb'})
    assert entry['state'] == 'DEGRADED'
    assert entry['redundancy'] == 'SDR'
    assert entry['mounted'] is True
    assert entry['protected_usable'] == 6 * 2 ** 30
    assert entry['unprotected'] == 2 * 2 ** 30
    assert entry['degraded_zones'] == 1
    assert entry['disks'] == ['sdb', 'sdc']
    assert entry['drives'][0] == {'drive_id': 'd0', 'path': '/dev/sdb', 'disk': 'sdb', 'size': 2 * 2 ** 30,
                                  'status': 'online'}
    assert entry['drives'][1]['disk'] is None
    assert entry['zones'][0] == {'zone': 0, 'raid_level': 'raid5', 'raid_devices': 3, 'device': '/dev/md127',
                                 'degraded': True, 'sync_action': 'idle'}
    assert entry['pending_remove'] is False
    assert entry['status_error'] is None
    assert entry['details'] is STATUS_REPORT


def test_pool_entry_when_status_failed_uses_saved_state():
    state = {'schema': cli.STATE_SCHEMA, 'pool': 'tank', 'mountpoint': '/mnt/tank', 'redundancy': 'ddr'}
    entry = cli.pool_entry('tank', None, state, set(), 'pool is not assembled')
    assert entry['state'] == 'UNKNOWN'
    assert entry['redundancy'] == 'DDR'
    assert entry['mountpoint'] == '/mnt/tank'
    assert entry['mounted'] is False
    assert entry['status_error'] == 'pool is not assembled'
    assert entry['drives'] == [] and entry['zones'] == [] and entry['details'] == {}


def test_pool_entry_unknown_state_from_tool_is_reported_unknown():
    entry = cli.pool_entry('tank', dict(STATUS_REPORT, state='SOMETHING_NEW'), None, set())
    assert entry['state'] == 'UNKNOWN'


def test_pool_entry_counts_are_integers_even_for_malformed_reports():
    entry = cli.pool_entry('tank', dict(STATUS_REPORT, raw_bytes='12', degraded_zones=True), None, set())
    assert entry['raw'] == 0
    assert entry['degraded_zones'] == 0


def test_pending_remove_flag():
    report = dict(STATUS_REPORT, pending_remove={'drive_id': 'd1'}, scrub_due=[0, 2], relayout={'gain_bytes': 4096})
    entry = cli.pool_entry('tank', report, None, set())
    assert entry['pending_remove'] is True
    assert entry['scrub_due'] == [0, 2]
    assert entry['relayout_gain'] == 4096


def test_detached_drive_has_no_disk():
    report = dict(STATUS_REPORT, drives=[{'drive_id': 'd1', 'path': '/dev/sdc#detached-d1', 'size_bytes': 1,
                                          'status': 'removed'}])
    view = cli.pool_entry('tank', report, None, set())['drives'][0]
    assert view['disk'] is None and view['path'] == '/dev/sdc#detached-d1'


def test_retired_drive_ids():
    drives = [{'drive_id': 'd0', 'status': 'replaced'}, {'drive_id': 'd1', 'status': 'removed'},
              {'drive_id': 'd2', 'status': 'online'}, {'drive_id': 'd3', 'status': 'missing'}]
    assert cli.retired_drive_ids({'drives': drives}) == {'d0', 'd1'}
    assert cli.retired_drive_ids({'drives': drives, 'pending_remove': {'drive_id': 'd2'}}) == set()
    assert cli.retired_drive_ids({'drives': drives, 'pending_reclaim': {'slot': 1}}) == set()
    for key in ('pending_replace', 'pending_reprotect', 'pending_add', 'pending_relayout', 'pending_conversion'):
        assert cli.retired_drive_ids({'drives': drives, key: {'active': True}}) == set()
    assert cli.retired_drive_ids(None) == set()


# `systemctl show -p LoadState,ActiveState,SubState,ExecMainCode,ExecMainStatus` as systemd 257
# (Debian 13) printed it for transient units started with RemainAfterExit=yes.
UNIT_RUNNING = 'LoadState=loaded\nActiveState=active\nSubState=running\nExecMainCode=0\nExecMainStatus=0\n'
UNIT_SUCCEEDED = 'LoadState=loaded\nActiveState=active\nSubState=exited\nExecMainCode=1\nExecMainStatus=0\n'
UNIT_FAILED = 'LoadState=loaded\nActiveState=failed\nSubState=failed\nExecMainCode=1\nExecMainStatus=2\n'
UNIT_KILLED = 'LoadState=loaded\nActiveState=failed\nSubState=failed\nExecMainCode=2\nExecMainStatus=9\n'
# The same unit started with --collect after it failed: systemd had unloaded it and printed its defaults.
UNIT_COLLECTED = 'LoadState=not-found\nActiveState=inactive\nSubState=dead\nExecMainCode=0\nExecMainStatus=0\n'


def test_parse_unit_properties():
    assert cli.parse_unit_properties(UNIT_FAILED)['ExecMainStatus'] == '2'
    assert cli.parse_unit_properties('Description=a=b\nnoise\n') == {'Description': 'a=b'}
    assert cli.parse_unit_properties(None) == {}


@pytest.mark.parametrize('text,outcome', [
    (UNIT_RUNNING, (False, None)),
    (UNIT_SUCCEEDED, (True, 0)),
    (UNIT_FAILED, (True, 2)),
    (UNIT_KILLED, (True, -9)),
    (UNIT_COLLECTED, (True, None)),
    ('', (False, None)),
])
def test_unit_outcome(text, outcome):
    assert cli.unit_outcome(cli.parse_unit_properties(text)) == outcome


def test_mountpoint_for():
    assert cli.mountpoint_for('tank') == '/mnt/tank'
