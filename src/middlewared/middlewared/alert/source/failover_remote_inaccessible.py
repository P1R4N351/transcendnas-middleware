# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Report sustained loss of communication with an HA peer controller."""

import secrets
import time

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource, UnavailableException
from middlewared.utils import ProductType


OUTAGE_ALERT_DELAY_SECONDS = 4 * 60 * 60


class FailoverRemoteSystemInaccessibleAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'HA peer controller is unreachable'
    text = 'The other storage controller has been unreachable for several hours. Incident ID: %s.'
    products = (ProductType.ENTERPRISE,)
    proactive_support = True
    proactive_support_notify_gone = True


class FailoverRemoteSystemInaccessibleAlertSource(AlertSource):
    products = (ProductType.ENTERPRISE,)
    failover_related = True
    run_on_backup_node = False

    def __init__(self, middleware):
        super().__init__(middleware)
        self.last_reachable = time.monotonic()
        self.incident_id = None

    async def check(self):
        try:
            await self.middleware.call('failover.call_remote', 'core.ping', [], {'timeout': 2})
        except Exception:
            if time.monotonic() - self.last_reachable < OUTAGE_ALERT_DELAY_SECONDS:
                raise UnavailableException()
            if self.incident_id is None:
                self.incident_id = secrets.token_urlsafe(12)
            return [Alert(FailoverRemoteSystemInaccessibleAlertClass, args=[self.incident_id])]

        self.last_reachable = time.monotonic()
        self.incident_id = None
        return []
