# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Report uncorrected ECC errors exposed by the Linux EDAC service."""

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource
from middlewared.alert.schedule import CrontabSchedule
from middlewared.utils.size import format_size


class MemoryErrorsAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.CRITICAL
    title = 'Uncorrected memory errors detected'
    text = '%(count)d uncorrected memory errors were reported at %(loc)s.'


class MemorySizeMismatchAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.WARNING
    title = 'Controller memory sizes differ'
    text = 'This controller has %(local)s of memory; its peer has %(peer)s.'


def evaluate_memory_errors(controllers):
    alerts = []
    for controller, info in controllers.items():
        affected = sorted(
            name for name, detail in info.items()
            if name.startswith(('dimm', 'rank')) and isinstance(detail, dict)
            and isinstance(detail.get('uncorrected_errors'), int)
            and detail['uncorrected_errors'] > 0
        )
        totals = [info.get('uncorrected_errors'), info.get('uncorrected_errors_with_no_dimm_info')]
        totals.extend(
            detail.get('uncorrected_errors') for name, detail in info.items()
            if name.startswith(('dimm', 'rank')) and isinstance(detail, dict)
        )
        count = max((value for value in totals if isinstance(value, int)), default=0)
        if count <= 0:
            continue

        details = ' (affected: ' + ', '.join(affected) + ')' if affected else ''
        alerts.append(Alert(MemoryErrorsAlertClass, {
            'count': count, 'loc': controller + details,
        }))
    return alerts


def evaluate_peer_memory(local_bytes, peer_bytes):
    """Allow for small firmware reservations while detecting unequal DIMM layouts."""
    if not all(isinstance(size, int) and size > 0 for size in (local_bytes, peer_bytes)):
        return []
    if 100 * abs(local_bytes - peer_bytes) <= 2 * max(local_bytes, peer_bytes):
        return []
    return [Alert(MemorySizeMismatchAlertClass, {
        'local': format_size(local_bytes), 'peer': format_size(peer_bytes),
    })]


class MemoryErrorsAlertSource(AlertSource):
    schedule = CrontabSchedule(hour=1)

    async def check(self):
        return evaluate_memory_errors(await self.middleware.call('hardware.memory.error_info'))


class MemorySizeMismatchAlertSource(AlertSource):
    schedule = CrontabSchedule(hour=1)
    run_on_backup_node = False

    async def check(self):
        if not await self.middleware.call('failover.licensed'):
            return []

        local = (await self.middleware.call('system.mem_info')).get('physmem_size')
        try:
            peer = (await self.middleware.call(
                'failover.call_remote', 'system.mem_info', [], {'raise_connect_error': False}
            )).get('physmem_size')
        except Exception:
            return []
        return evaluate_peer_memory(local, peer)
