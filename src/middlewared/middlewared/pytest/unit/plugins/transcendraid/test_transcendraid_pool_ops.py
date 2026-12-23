# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=MPL-2.0
# AI-NOTICE:Project=TranscendNAS
# AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
# SPDX-License-Identifier: MPL-2.0
# Copyright (c) 2026 PiSCES - The Piranesi-Satraj Composite Expert System.
"""run_operation, the unit sweep and destroy, against a scripted systemd.

The scripted `systemctl show` answers are what systemd 257 printed for real
transient units; test_transcendraid_cli.py holds the same texts.
"""
import asyncio
import json
import os
from types import SimpleNamespace

import pytest

from middlewared.plugins.transcendraid_ import pool
from middlewared.service import CallError

from .test_transcendraid_cli import UNIT_COLLECTED, UNIT_FAILED, UNIT_RUNNING, UNIT_SUCCEEDED


class FakeJob:
    def __init__(self):
        self.progress = []

    def set_progress(self, percent, description=None):
        self.progress.append((percent, description))


class FakeMiddleware:
    async def run_in_thread(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)

    async def call(self, method, *args):
        assert method in ('sharing.smb.query', 'sharing.nfs.query'), method
        return []


class FakeSystemd:
    """Stands in for middlewared.utils.run: starts the scripted engine and answers systemctl."""

    def __init__(self, shows, stdout='', stderr=''):
        self.shows = list(shows)
        self.stdout, self.stderr = stdout, stderr
        self.calls = []

    async def __call__(self, argv, **kwargs):
        self.calls.append(list(argv))
        if argv[0] == pool.SYSTEMD_RUN:
            for arg in argv:
                for prop, text in (('StandardOutput', self.stdout), ('StandardError', self.stderr)):
                    if arg.startswith(f'--property={prop}=file:'):
                        with open(arg.split('=file:', 1)[1], 'w') as f:
                            f.write(text)
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        if argv[1] == 'show':
            text = self.shows.pop(0) if len(self.shows) > 1 else self.shows[0]
            return SimpleNamespace(returncode=0, stdout=text, stderr='')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    def verbs(self):
        return [c[1] for c in self.calls if c[0] == pool.SYSTEMCTL and c[1] != 'show']


@pytest.fixture
def service(monkeypatch, tmp_path):
    monkeypatch.setattr(pool, 'UNIT_RUN_DIR', str(tmp_path / 'run'))
    monkeypatch.setattr(pool, 'PROGRESS_POLL_SEC', 0)
    monkeypatch.setattr(pool.membership, 'pool_sync_percent', lambda name: None)
    svc = pool.TranscendRAIDPoolService(FakeMiddleware())
    monkeypatch.setattr(svc, 'require_engine', lambda: None)
    monkeypatch.setattr(svc, '_sweep_finished_units', lambda *args: 0)
    return svc


def run_op(svc, monkeypatch, systemd):
    monkeypatch.setattr(pool, 'run', systemd)
    return asyncio.run(svc.run_operation(FakeJob(), 'reprotect', 'tank', description='Re-protecting tank'))


def test_failed_operation_reports_the_engine_error(service, monkeypatch, tmp_path):
    systemd = FakeSystemd([UNIT_RUNNING, UNIT_FAILED], stderr='transcendraid error: no surviving drive fits\n')
    with pytest.raises(CallError) as e:
        run_op(service, monkeypatch, systemd)
    assert 'no surviving drive fits' in str(e.value)
    assert systemd.verbs() == ['stop', 'reset-failed']
    launch = systemd.calls[0]
    assert launch[0] == pool.SYSTEMD_RUN and '--collect' not in launch and '--property=RemainAfterExit=yes' in launch
    assert os.listdir(tmp_path / 'run') == [] and service._units_in_flight == set()


def test_successful_operation_returns_the_report(service, monkeypatch, tmp_path):
    systemd = FakeSystemd([UNIT_RUNNING, UNIT_SUCCEEDED], stdout=json.dumps({'pool': 'tank', 'state': 'PROTECTED'}))
    assert run_op(service, monkeypatch, systemd) == {'pool': 'tank', 'state': 'PROTECTED'}
    assert systemd.verbs() == ['stop', 'reset-failed']
    assert os.listdir(tmp_path / 'run') == [] and service._units_in_flight == set()


def test_an_unloaded_unit_is_not_read_as_success(service, monkeypatch):
    # systemd prints ExecMainStatus=0 for a unit it has unloaded; that is no exit status at all.
    systemd = FakeSystemd([UNIT_COLLECTED], stdout=json.dumps({'pool': 'tank'}), stderr='transcendraid error: boom\n')
    with pytest.raises(CallError) as e:
        run_op(service, monkeypatch, systemd)
    assert 'boom' in str(e.value)


def test_sweep_unloads_finished_units_only(monkeypatch, tmp_path):
    run_dir = tmp_path / 'run'
    shows = {'u-busy': UNIT_RUNNING, 'u-done': UNIT_SUCCEEDED, 'u-failed': UNIT_FAILED,
             'u-gone': UNIT_COLLECTED, 'u-mine': UNIT_SUCCEEDED}
    for name in shows:
        (run_dir / name).mkdir(parents=True)
    calls = []

    def fake_subprocess_run(argv, **kwargs):
        calls.append(argv[1:])
        return SimpleNamespace(returncode=0, stdout=shows[argv[-1]] if argv[1] == 'show' else '', stderr='')

    monkeypatch.setattr(pool.subprocess, 'run', fake_subprocess_run)
    svc = pool.TranscendRAIDPoolService(FakeMiddleware())
    assert svc._sweep_finished_units(frozenset({'u-mine'}), str(run_dir)) == 3
    assert sorted(os.listdir(run_dir)) == ['u-busy', 'u-mine']
    unloaded = sorted({argv[1] for argv in calls if argv[0] in ('stop', 'reset-failed')})
    assert unloaded == ['u-done', 'u-failed', 'u-gone']
    assert ['show', '-p', pool.cli.UNIT_PROPERTIES, 'u-mine'] not in calls


def destroy(svc, monkeypatch, operation):
    systemd = FakeSystemd([UNIT_SUCCEEDED])
    monkeypatch.setattr(pool, 'run', systemd)
    monkeypatch.setattr(pool.cli, 'read_state', lambda name: None)

    async def require_pool(schema, name):
        return None

    monkeypatch.setattr(svc, 'require_pool', require_pool)
    monkeypatch.setattr(svc, 'run_operation', operation)
    raw = pool.TranscendRAIDPoolService.destroy.__wrapped__
    return systemd, asyncio.run(raw(svc, FakeJob(), 'tank', {'confirm': True}))


def test_destroy_restarts_the_timers_when_the_engine_refuses(service, monkeypatch):
    async def refuse(*args, **kwargs):
        raise CallError("TranscendRAID destroy: argument cmd: invalid choice: 'destroy'")

    with pytest.raises(CallError):
        destroy(service, monkeypatch, refuse)
    systemd = pool.run
    timer_verbs = [c[1] for c in systemd.calls if c[0] == pool.SYSTEMCTL and c[1] in ('disable', 'enable')]
    assert timer_verbs == ['disable', 'enable']


def test_destroy_leaves_the_timers_stopped_when_it_succeeds(service, monkeypatch):
    async def succeed(*args, **kwargs):
        return {}

    systemd, result = destroy(service, monkeypatch, succeed)
    assert result is True
    assert [c[1] for c in systemd.calls if c[0] == pool.SYSTEMCTL] == ['disable']
