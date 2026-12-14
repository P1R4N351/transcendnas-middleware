# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Warn when an HA controller has no critical network interface.

The 25.04 HA setup guide requires an interface marked Critical. The public
interface API exposes that setting as ``failover_critical``.
"""

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource
from middlewared.utils import ProductType


class NoCriticalFailoverInterfaceFoundAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'HA network has no critical interface'
    text = 'Mark at least one network interface as Critical to monitor HA failover.'
    products = (ProductType.ENTERPRISE,)


class FailoverCriticalAlertSource(AlertSource):
    products = (ProductType.ENTERPRISE,)
    failover_related = True
    run_on_backup_node = False

    async def check(self):
        interfaces = await self.middleware.call('interface.query')
        if any(interface.get('failover_critical') for interface in interfaces):
            return []
        return [Alert(NoCriticalFailoverInterfaceFoundAlertClass)]
