# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Monitor boot devices that report a SATA DOM endurance estimate."""

from datetime import timedelta
from math import isfinite

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource, IntervalSchedule


class SATADOMWearWarningAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.WARNING
    title = 'Boot SATA DOM endurance is low'
    text = 'Boot device %(disk)s reports %(lifetime)d%% endurance remaining.'


class SATADOMWearCriticalAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.CRITICAL
    title = 'Boot SATA DOM endurance is critical'
    text = 'Boot device %(disk)s reports %(lifetime)d%% endurance remaining.'


def endurance_alert(device, fraction):
    """Ignore devices without a usable estimate; alert at 20 and 10 percent."""
    if fraction is None or not isfinite(fraction):
        return None

    if fraction > 0.20:
        return None
    percent = round(max(0.0, fraction) * 100)
    alert_class = SATADOMWearCriticalAlertClass if fraction <= 0.10 else SATADOMWearWarningAlertClass
    return Alert(alert_class, {'disk': device, 'lifetime': percent})


class SATADOMWearAlertSource(AlertSource):
    schedule = IntervalSchedule(timedelta(hours=1))

    async def check(self):
        alerts = []
        for device in await self.middleware.call('boot.get_disks'):
            estimate = await self.middleware.call('disk.sata_dom_lifetime_left', device)
            if alert := endurance_alert(device, estimate):
                alerts.append(alert)
        return alerts
