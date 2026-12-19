# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=MPL-2.0
# AI-NOTICE:Project=TranscendNAS
# AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
# SPDX-License-Identifier: MPL-2.0
# Copyright (c) 2026 PiSCES - The Piranesi-Satraj Composite Expert System.
import asyncio
import json

import pytest

from middlewared.alert.source import transcendraid as source


def pool(name='tank', state='PROTECTED', mounted=True, degraded=0, missing=0, unprotected=0, error=None):
    return {'name': name, 'state': state, 'mountpoint': f'/mnt/{name}', 'mounted': mounted,
            'degraded_zones': degraded, 'missing_zones': missing, 'unprotected': unprotected, 'status_error': error}


class FakeMiddleware:
    def __init__(self, pools):
        self.pools = pools

    async def call(self, method, *args):
        assert method == 'transcendraid.pool.query'
        return self.pools


def check(pools):
    return asyncio.run(source.TranscendRAIDPoolAlertSource(FakeMiddleware(pools)).check())


def classes(alerts):
    return [(a.klass, json.loads(a.key)) for a in alerts]


def test_healthy_pool_raises_nothing():
    assert check([pool()]) == []


def test_degraded_pool():
    alerts = check([pool(state='DEGRADED', degraded=2)])
    assert classes(alerts) == [(source.TranscendRAIDPoolDegradedAlertClass, 'tank')]
    assert 'tank' in alerts[0].formatted and '2 degraded' in alerts[0].formatted


def test_missing_zones_are_critical_not_degraded():
    alerts = check([pool(state='CRITICAL', degraded=1, missing=1)])
    assert classes(alerts) == [(source.TranscendRAIDPoolCriticalAlertClass, 'tank')]


def test_recovering_or_degraded_with_emptied_zone_does_not_raise_critical():
    assert check([pool(state='RECOVERING', degraded=0, missing=1)]) == []
    alerts = check([pool(state='DEGRADED', degraded=0, missing=1)])
    assert classes(alerts) == [(source.TranscendRAIDPoolDegradedAlertClass, 'tank')]


def test_unmounted_or_unknown_pool_reports_reason_only():
    alerts = check([pool(state='UNKNOWN', mounted=False, degraded=3, error='pool state not found')])
    assert classes(alerts) == [(source.TranscendRAIDPoolUnavailableAlertClass, 'tank')]
    assert 'pool state not found' in alerts[0].formatted


def test_assembled_but_unmounted_pool_is_unavailable():
    # Arrays assembled and healthy, filesystem not mounted: shares would expose the empty mount point.
    alerts = check([pool(state='PROTECTED', mounted=False)])
    assert classes(alerts) == [(source.TranscendRAIDPoolUnavailableAlertClass, 'tank')]
    assert 'the filesystem is not mounted' in alerts[0].formatted


def test_unprotected_capacity_is_informational():
    alerts = check([pool(unprotected=4096), pool(name='media', state='DEGRADED', degraded=1, unprotected=8)])
    assert classes(alerts) == [
        (source.TranscendRAIDPoolUnprotectedCapacityAlertClass, 'tank'),
        (source.TranscendRAIDPoolDegradedAlertClass, 'media'),
        (source.TranscendRAIDPoolUnprotectedCapacityAlertClass, 'media'),
    ]


@pytest.mark.parametrize('klass', [
    source.TranscendRAIDPoolDegradedAlertClass, source.TranscendRAIDPoolCriticalAlertClass,
    source.TranscendRAIDPoolUnavailableAlertClass, source.TranscendRAIDPoolUnprotectedCapacityAlertClass,
])
def test_alert_text_formats_with_the_arguments_check_supplies(klass):
    args = {'pool': 'tank', 'state': 'DEGRADED', 'mountpoint': '/mnt/tank', 'degraded': 1, 'missing': 1,
            'unprotected': 10, 'reason': 'r'}
    assert 'tank' in klass.text % args
