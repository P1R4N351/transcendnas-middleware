# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Report uncorrected ECC errors exposed by the Linux EDAC service."""

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource
from middlewared.alert.schedule import CrontabSchedule


class MemoryErrorsAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.CRITICAL
    title = 'Uncorrected memory errors detected'
    text = '%(count)d uncorrected memory errors were reported at %(loc)s.'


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


class MemoryErrorsAlertSource(AlertSource):
    schedule = CrontabSchedule(hour=1)

    async def check(self):
        return evaluate_memory_errors(await self.middleware.call('hardware.memory.error_info'))
