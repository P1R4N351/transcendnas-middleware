# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Raise a single alert for a continuously unreachable HA peer."""

import time
import uuid
from dataclasses import dataclass

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource, UnavailableException
from middlewared.utils import ProductType


PEER_OUTAGE_GRACE_SECONDS = 4 * 60 * 60


@dataclass
class PeerOutage:
    """Track one observed outage; a successful probe starts a fresh window."""

    since: float | None = None
    incident: str | None = None

    def observe(self, reachable: bool, now: float) -> str | None:
        if reachable:
            self.since = None
            self.incident = None
            return None

        if self.since is None:
            self.since = now
        if now - self.since < PEER_OUTAGE_GRACE_SECONDS:
            return None

        if self.incident is None:
            self.incident = uuid.uuid4().hex
        return self.incident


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
        self.outage = PeerOutage()

    async def check(self):
        try:
            await self.middleware.call('failover.call_remote', 'core.ping', [], {'timeout': 2})
        except Exception:
            reachable = False
        else:
            reachable = True

        incident = self.outage.observe(reachable, time.monotonic())
        if reachable:
            return []
        if incident is None:
            raise UnavailableException()
        return [Alert(FailoverRemoteSystemInaccessibleAlertClass, args=[incident])]
