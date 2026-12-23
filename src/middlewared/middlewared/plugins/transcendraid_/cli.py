# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=MPL-2.0
# AI-NOTICE:Project=TranscendNAS
# AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
# SPDX-License-Identifier: MPL-2.0
# Copyright (c) 2026 PiSCES - The Piranesi-Satraj Composite Expert System.
"""Build TranscendRAID command lines and decode their JSON results.

This module imports nothing from middlewared, so the unit tests load it
directly. The service in ``pool.py`` is the only caller in the middleware.
"""
import json
import os
import re
from dataclasses import dataclass

TRANSCENDRAID_BIN = '/usr/sbin/transcendraid'
# /data is carried forward by every appliance upgrade; /var/lib is not.
STATE_DIR = '/data/subsystems/transcendraid'
MOUNT_ROOT = '/mnt'
STATE_SCHEMA = 'transcendraid.pool/v1'
ERROR_PREFIX = 'transcendraid error: '
# Mirrors POOL_NAME_RE in TranscendRAID's transcend_sys.py.
POOL_NAME_RE = re.compile(r'^[a-z][a-z0-9_-]{1,31}$')
DRIVE_ID_RE = re.compile(r'^d[0-9]{1,4}$')
DISK_NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$')
# Mirrors min_drives_for_mode() in TranscendRAID's transcend_math.py.
MIN_DRIVES = {'SDR': 2, 'DDR': 3}
POOL_STATES = ('PROTECTED', 'DEGRADED', 'CRITICAL', 'RECOVERING')
# Drive states after which TranscendRAID holds no pool data on the drive.
RETIRED_STATUSES = ('replaced', 'removed')
# Journal keys during which retired drive labels must stay reserved until completion.
PENDING_KEYS = (
    'pending_remove', 'pending_reclaim', 'pending_replace',
    'pending_reprotect', 'pending_add', 'pending_relayout', 'pending_conversion',
)
# Upper bound on directory entries read from the state directory. TranscendRAID
# writes at most a pool file, a lock file and per-zone grow backups per pool.
MAX_STATE_ENTRIES = 4096
# Properties read with `systemctl show` to learn how an operation's transient unit ended.
UNIT_PROPERTIES = 'LoadState,ActiveState,SubState,ExecMainCode,ExecMainStatus'
# systemd's ExecMainCode values: the main process exited, or a signal killed it (with or without a core).
CLD_EXITED = '1'
CLD_KILLED = ('2', '3')


class TranscendRAIDCliError(Exception):
    """A TranscendRAID command failed; the message is the tool's own report."""

    def __init__(self, message, returncode, stderr=''):
        super().__init__(message)
        self.returncode = returncode
        self.stderr = stderr


@dataclass(frozen=True, slots=True)
class CliResult:
    returncode: int
    stdout: str
    stderr: str


def redundancy_arg(redundancy):
    """Map the API's SDR/DDR to the command line's sdr/ddr."""
    assert redundancy in MIN_DRIVES, f'unknown redundancy {redundancy!r}'
    return redundancy.lower()


def build_argv(command, *, pool=None, options=(), binary=TRANSCENDRAID_BIN, state_dir=STATE_DIR):
    """Return the argument vector for one TranscendRAID command.

    Global options precede the subcommand, as TranscendRAID's parser requires.
    ``options`` must already be split into separate arguments; nothing here
    passes through a shell.
    """
    assert command and not command.startswith('-'), f'invalid command {command!r}'
    argv = [binary, '--state-dir', state_dir, '--json', command]
    if pool is not None:
        assert POOL_NAME_RE.fullmatch(pool), f'invalid pool name {pool!r}'
        argv += ['--pool', pool]
    for option in options:
        assert isinstance(option, str), f'option {option!r} is not a string'
        argv.append(option)
    return argv


def error_message(result):
    """Return the most specific error line TranscendRAID wrote."""
    lines = [line.strip() for line in result.stderr.splitlines() if line.strip()]
    for line in reversed(lines):
        if line.startswith(ERROR_PREFIX):
            return line[len(ERROR_PREFIX):]
    if lines:
        return lines[-1]
    return f'TranscendRAID exited with status {result.returncode} and no message'


def decode(result, *, alert_ok=False):
    """Return the JSON document a command printed, or raise TranscendRAIDCliError.

    ``monitor`` exits 1 when an alert needs attention and still prints its JSON
    report; pass ``alert_ok=True`` to accept that exit status.
    """
    accepted = result.returncode == 0 or (alert_ok and result.returncode == 1)
    if not accepted:
        raise TranscendRAIDCliError(error_message(result), result.returncode, result.stderr)
    try:
        document = json.loads(result.stdout)
    except ValueError as e:
        raise TranscendRAIDCliError(
            f'TranscendRAID printed output that is not JSON: {e}', result.returncode, result.stderr,
        ) from e
    if not isinstance(document, dict):
        raise TranscendRAIDCliError(
            f'TranscendRAID printed {type(document).__name__}, expected an object', result.returncode,
            result.stderr,
        )
    return document


def parse_unit_properties(text):
    """Return the ``key=value`` lines that ``systemctl show`` printed, as a dict."""
    return dict(line.split('=', 1) for line in (text or '').splitlines() if '=' in line)


def unit_outcome(props):
    """Return ``(finished, returncode)`` for a transient unit's ``systemctl show`` properties.

    ``returncode`` is the exit status, minus the signal number when a signal
    killed the process (as subprocess reports it), or None when the unit
    finished without a known status. An unloaded unit is the unknown case:
    ``systemctl show`` then prints systemd's defaults, ``ExecMainStatus=0``,
    which must not be read as success.
    """
    if props.get('LoadState') == 'not-found':
        return True, None
    active, sub = props.get('ActiveState'), props.get('SubState')
    if sub not in ('exited', 'dead', 'failed') and active not in ('inactive', 'failed'):
        return False, None
    status = props.get('ExecMainStatus', '')
    if not status.isdigit():
        return True, None
    code = props.get('ExecMainCode')
    if code == CLD_EXITED:
        return True, int(status)
    if code in CLD_KILLED:
        return True, -int(status)
    return True, None


def pool_names(state_dir=STATE_DIR):
    """Return the names of pools that have a state file, sorted."""
    try:
        entries = os.listdir(state_dir)
    except FileNotFoundError:
        return []
    if len(entries) > MAX_STATE_ENTRIES:
        raise TranscendRAIDCliError(
            f'{state_dir} holds {len(entries)} entries, more than the {MAX_STATE_ENTRIES} expected', -1,
        )
    names = []
    for entry in entries:
        if entry.startswith('.') or not entry.endswith('.json'):
            continue
        name = entry[:-len('.json')]
        if POOL_NAME_RE.fullmatch(name):
            names.append(name)
    return sorted(names)


def read_state(name, state_dir=STATE_DIR):
    """Return a pool's saved state, or None if it is absent or not a pool state."""
    assert POOL_NAME_RE.fullmatch(name), f'invalid pool name {name!r}'
    try:
        with open(os.path.join(state_dir, f'{name}.json'), encoding='utf-8') as f:
            document = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(document, dict):
        return None
    if document.get('schema') != STATE_SCHEMA or document.get('pool') != name:
        return None
    return document


def mountpoint_for(name):
    """Every TranscendNAS pool mounts at /mnt/<name>, like a ZFS pool."""
    assert POOL_NAME_RE.fullmatch(name), f'invalid pool name {name!r}'
    return os.path.join(MOUNT_ROOT, name)


def _int(value):
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return value


def _str_or_none(value):
    return value if isinstance(value, str) and value else None


def retired_drive_ids(state):
    """Return the ids of drives the pool no longer uses, or none while a removal or reclaim is pending.

    A replaced or removed drive keeps its labelled partitions; they hold no pool
    data, so the drive should not stay reserved. During a pending removal or
    reclaim TranscendRAID may still use released slices, so every labelled
    drive stays reserved until that finishes.
    """
    if not state or any(state.get(key) for key in PENDING_KEYS):
        return frozenset()
    return frozenset(
        str(d.get('drive_id')) for d in state.get('drives', [])
        if isinstance(d, dict) and d.get('status') in RETIRED_STATUSES
    )


def _drive_view(drive):
    path = _str_or_none(drive.get('path'))
    # TranscendRAID marks a detached drive's path, e.g. /dev/sdc#detached-d1.
    attached = bool(path) and path.startswith('/dev/') and '#' not in path
    return {
        'drive_id': str(drive.get('drive_id', '')),
        'path': path,
        'disk': os.path.basename(path) if attached else None,
        'size': _int(drive.get('size_bytes')),
        'status': str(drive.get('status', 'unknown')),
    }


def _zone_view(zone):
    return {
        'zone': _int(zone.get('zone_idx')),
        'raid_level': str(zone.get('raid_level', '')),
        'raid_devices': _int(zone.get('raid_devices')),
        'device': _str_or_none(zone.get('real_dev')),
        'degraded': bool(zone.get('degraded')),
        'sync_action': _str_or_none(zone.get('sync_action')),
    }


def pool_entry(name, status, state, disks, status_error=None):
    """Return the API entry for one pool.

    ``status`` is the decoded ``status`` report, or None when it failed with
    ``status_error``. ``state`` is the saved state file, used for the
    mountpoint and redundancy when no report is available. ``disks`` lists
    the kernel disk names that carry this pool's partitions.
    """
    saved = state or {}
    report = status or {}
    redundancy = str(report.get('redundancy') or saved.get('redundancy') or 'sdr').upper()
    if redundancy not in MIN_DRIVES:
        redundancy = 'SDR'
    pool_state = report.get('state')
    if status is None or pool_state not in POOL_STATES:
        pool_state = 'UNKNOWN'
    return {
        'name': name,
        'mountpoint': str(report.get('mountpoint') or saved.get('mountpoint') or mountpoint_for(name)),
        'redundancy': redundancy,
        'state': pool_state,
        'mounted': bool(report.get('mounted')),
        'raw': _int(report.get('raw_bytes')),
        'protected_usable': _int(report.get('protected_usable_bytes')),
        'used': _int(report.get('used_bytes')),
        'free_estimate': _int(report.get('free_est_bytes')),
        'unprotected': _int(report.get('unprotected_tail_bytes')),
        'degraded_zones': _int(report.get('degraded_zones')),
        'missing_zones': _int(report.get('missing_zones')),
        'pending_remove': report.get('pending_remove') is not None,
        'pending_reclaim': report.get('pending_reclaim') is not None,
        'scrub_due': [x for x in (report.get('scrub_due') or []) if isinstance(x, int) and not isinstance(x, bool)],
        'relayout_gain': _int((report.get('relayout') or {}).get('gain_bytes')) if isinstance(report.get('relayout'), dict) else 0,
        'disks': sorted(disks),
        'drives': [_drive_view(d) for d in report.get('drives', []) if isinstance(d, dict)],
        'zones': [_zone_view(z) for z in report.get('zones', []) if isinstance(z, dict)],
        'status_error': status_error,
        'details': report,
    }
