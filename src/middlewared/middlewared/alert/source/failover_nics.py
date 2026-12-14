# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Alert when the two controllers report different network interfaces."""

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource
from middlewared.utils import ProductType


class NetworkCardsMismatchOnStandbyNodeAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'Missing Network Interface On Standby Storage Controller'
    text = 'Network interfaces %(interfaces)s are absent from the standby controller.'
    products = (ProductType.ENTERPRISE,)


class NetworkCardsMismatchOnActiveNodeAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'Missing Network Interface On Active Storage Controller'
    text = 'Network interfaces %(interfaces)s are absent from the active controller.'
    products = (ProductType.ENTERPRISE,)


class FailoverNetworkCardsAlertSource(AlertSource):
    products = (ProductType.ENTERPRISE,)
    failover_related = True
    run_on_backup_node = False

    async def check(self):
        difference = await self.middleware.call('failover.mismatch_nics') or {}
        alerts = []
        for field, alert_class in (
            ('missing_remote', NetworkCardsMismatchOnStandbyNodeAlertClass),
            ('missing_local', NetworkCardsMismatchOnActiveNodeAlertClass),
        ):
            interfaces = difference.get(field) or ()
            if interfaces:
                alerts.append(Alert(alert_class, {'interfaces': ', '.join(sorted(map(str, interfaces)))}))
        return alerts
