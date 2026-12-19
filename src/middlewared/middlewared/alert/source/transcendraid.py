# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=MPL-2.0
# AI-NOTICE:Project=TranscendNAS
# AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
# SPDX-License-Identifier: MPL-2.0
# Copyright (c) 2026 PiSCES - The Piranesi-Satraj Composite Expert System.
from datetime import timedelta

from middlewared.alert.base import AlertClass, AlertCategory, AlertLevel, Alert, AlertSource
from middlewared.alert.schedule import IntervalSchedule


class TranscendRAIDPoolDegradedAlertClass(AlertClass):
    category = AlertCategory.STORAGE
    level = AlertLevel.WARNING
    title = 'TranscendRAID Pool Is Degraded'
    text = (
        'TranscendRAID pool %(pool)s is %(state)s with %(degraded)d degraded zone(s). '
        'Automatic re-protection runs every five minutes while the surviving drives have room; '
        'otherwise replace the failed drive.'
    )


class TranscendRAIDPoolCriticalAlertClass(AlertClass):
    category = AlertCategory.STORAGE
    level = AlertLevel.CRITICAL
    title = 'TranscendRAID Pool Has Missing Zones'
    text = (
        'TranscendRAID pool %(pool)s has %(missing)d missing zone(s) and %(degraded)d degraded zone(s). '
        'Data on the missing zones is unavailable until their drives return.'
    )


class TranscendRAIDPoolUnavailableAlertClass(AlertClass):
    category = AlertCategory.STORAGE
    level = AlertLevel.CRITICAL
    title = 'TranscendRAID Pool Is Not Mounted'
    text = 'TranscendRAID pool %(pool)s is not mounted at %(mountpoint)s: %(reason)s'


class TranscendRAIDPoolUnprotectedCapacityAlertClass(AlertClass):
    category = AlertCategory.STORAGE
    level = AlertLevel.INFO
    title = 'TranscendRAID Pool Has Unprotected Capacity'
    text = (
        'TranscendRAID pool %(pool)s keeps %(unprotected)d bytes out of its filesystem because no other drive '
        'is large enough to protect them. A drive at least as large as the largest member makes them usable.'
    )


class TranscendRAIDPoolAlertSource(AlertSource):
    schedule = IntervalSchedule(timedelta(minutes=5))
    run_on_backup_node = False

    async def check(self):
        alerts = []
        for pool in await self.middleware.call('transcendraid.pool.query'):
            args = {
                'pool': pool['name'], 'state': pool['state'], 'mountpoint': pool['mountpoint'],
                'degraded': pool['degraded_zones'], 'missing': pool['missing_zones'],
                'unprotected': pool['unprotected'],
            }
            if pool['state'] == 'UNKNOWN' or not pool['mounted']:
                args['reason'] = pool['status_error'] or 'the filesystem is not mounted'
                alerts.append(Alert(TranscendRAIDPoolUnavailableAlertClass, args, key=pool['name']))
                continue
            if pool['state'] == 'CRITICAL':
                alerts.append(Alert(TranscendRAIDPoolCriticalAlertClass, args, key=pool['name']))
            elif pool['degraded_zones'] or pool['state'] == 'DEGRADED':
                alerts.append(Alert(TranscendRAIDPoolDegradedAlertClass, args, key=pool['name']))
            if pool['unprotected']:
                alerts.append(Alert(TranscendRAIDPoolUnprotectedCapacityAlertClass, args, key=pool['name']))
        return alerts
