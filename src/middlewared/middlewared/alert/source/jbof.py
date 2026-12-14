# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""JBOF health alerts from configured shelves and mapped enclosure readings."""

from datetime import timedelta

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource, SimpleOneShotAlertClass
from middlewared.alert.schedule import IntervalSchedule
from middlewared.plugins.enclosure_.enums import ElementStatus, ElementType
from middlewared.utils import ProductType


class JBOFTearDownFailureAlertClass(AlertClass, SimpleOneShotAlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.WARNING
    title = 'JBOF removal may require reboot'
    text = 'Incomplete removal of JBOF requires a reboot to cleanup.'

    async def delete(self, alerts, query):
        return []


class JBOFRedfishCommAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.CRITICAL
    title = 'Failed to Communicate with JBOF'
    text = 'JBOF: "%(desc)s" (%(ip1)s/%(ip2)s) Failed to communicate with redfish interface.'
    products = (ProductType.ENTERPRISE,)


class JBOFInvalidDataAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.CRITICAL
    title = 'JBOF has invalid data'
    text = 'JBOF: "%(desc)s" (%(ip1)s/%(ip2)s) does not provide valid data for: %(keys)s'
    products = (ProductType.ENTERPRISE,)


class JBOFElementWarningAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.WARNING
    title = 'JBOF element non-critical'
    text = 'JBOF: "%(desc)s" (%(ip1)s/%(ip2)s) %(etype)s %(key)s is noncritical: %(value)s'
    products = (ProductType.ENTERPRISE,)


class JBOFElementCriticalAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.CRITICAL
    title = 'JBOF element critical'
    text = 'JBOF: "%(desc)s" (%(ip1)s/%(ip2)s) %(etype)s %(key)s is critical: %(value)s'
    products = (ProductType.ENTERPRISE,)


class JBOFAlertSource(AlertSource):
    products = (ProductType.ENTERPRISE,)
    run_on_backup_node = False
    schedule = IntervalSchedule(timedelta(minutes=5))

    def produce_alerts(self, configured_shelves, mapped_shelves, alerts):
        by_id = {shelf['id']: shelf for shelf in mapped_shelves}
        for config in configured_shelves:
            identity = {
                'desc': config['description'],
                'ip1': config['mgmt_ip1'],
                'ip2': config['mgmt_ip2'],
            }
            shelf = by_id.get(config['uuid'])
            if shelf is None:
                alerts.append(Alert(JBOFRedfishCommAlertClass, identity))
                continue

            elements = shelf.get('elements')
            if not isinstance(elements, dict) or not elements:
                alerts.append(Alert(JBOFInvalidDataAlertClass, {**identity, 'keys': 'elements'}))
                continue

            malformed = []
            for kind in ElementType:
                readings = elements.get(kind.value)
                if readings is None:
                    continue
                if not isinstance(readings, dict):
                    malformed.append(kind.value)
                    continue
                for key, reading in readings.items():
                    status = reading.get('status') if isinstance(reading, dict) else None
                    alert_class = {
                        ElementStatus.NONCRITICAL.value: JBOFElementWarningAlertClass,
                        ElementStatus.CRITICAL.value: JBOFElementCriticalAlertClass,
                    }.get(status)
                    if alert_class:
                        alerts.append(Alert(alert_class, {
                            **identity, 'etype': kind.value, 'key': key, 'value': reading.get('value') or '',
                        }))
            if malformed:
                alerts.append(Alert(JBOFInvalidDataAlertClass, {**identity, 'keys': ','.join(malformed)}))

    async def check(self):
        configured_shelves = await self.middleware.call('jbof.query')
        if not configured_shelves:
            return []
        mapped_shelves = await self.middleware.call('enclosure2.map_jbof')
        alerts = []
        self.produce_alerts(configured_shelves, mapped_shelves, alerts)
        return alerts
