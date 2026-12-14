# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Alert when the two controllers report different disk serials."""

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource
from middlewared.utils import ProductType


class DisksAreNotPresentOnStandbyNodeAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'Disks Missing On Standby Storage Controller'
    text = 'Disk serials %(serials)s are absent from the standby controller.'
    products = (ProductType.ENTERPRISE,)


class DisksAreNotPresentOnActiveNodeAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'Disks Missing On Active Storage Controller'
    text = 'Disk serials %(serials)s are absent from the active controller.'
    products = (ProductType.ENTERPRISE,)


class FailoverDisksAlertSource(AlertSource):
    products = (ProductType.ENTERPRISE,)
    failover_related = True
    run_on_backup_node = False

    async def check(self):
        difference = await self.middleware.call('failover.mismatch_disks') or {}
        alerts = []
        for field, alert_class in (
            ('missing_remote', DisksAreNotPresentOnStandbyNodeAlertClass),
            ('missing_local', DisksAreNotPresentOnActiveNodeAlertClass),
        ):
            serials = difference.get(field) or ()
            if serials:
                alerts.append(Alert(alert_class, {'serials': ', '.join(sorted(map(str, serials)))}))
        return alerts
