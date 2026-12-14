# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Report persistent unhealthy enclosure elements from the enclosure API."""

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource


UNHEALTHY_STATES = frozenset({'critical', 'noncritical', 'unknown', 'unrecoverable'})
CONFIRMATION_CHECKS = 5


class EnclosureUnhealthyAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.CRITICAL
    title = 'Enclosure Status Is Not Healthy'
    text = 'Enclosure %s: %s reports %s (value %s, raw %s).'


class EnclosureHealthyAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.INFO
    title = 'Enclosure Status Is Healthy'
    text = 'Enclosure %s is healthy.'


class EnclosureStatusAlertSource(AlertSource):
    failover_related = True
    run_on_backup_node = False

    def __init__(self, middleware):
        super().__init__(middleware)
        self._consecutive = {}

    async def check(self):
        current = {}
        alerts = []
        for enclosure in await self.middleware.call('enclosure2.query'):
            name = enclosure.get('name') or str(enclosure.get('id', 'unknown'))
            unhealthy = False
            for kind, elements in enclosure.get('elements', {}).items():
                if kind == 'Array Device Slot' or not isinstance(elements, dict):
                    continue
                for element in elements.values():
                    if not isinstance(element, dict) or not element.get('value'):
                        continue
                    status = str(element.get('status', '')).lower()
                    if status not in UNHEALTHY_STATES:
                        continue
                    identity = (name, str(element.get('descriptor', '')), status,
                                str(element.get('value')), str(element.get('value_raw', '')))
                    count = self._consecutive.get(identity, 0) + 1
                    current[identity] = count
                    if count >= CONFIRMATION_CHECKS:
                        unhealthy = True
                        alerts.append(Alert(EnclosureUnhealthyAlertClass, args=list(identity)))
            if not unhealthy:
                alerts.append(Alert(EnclosureHealthyAlertClass, args=[name]))
        self._consecutive = current
        return alerts
