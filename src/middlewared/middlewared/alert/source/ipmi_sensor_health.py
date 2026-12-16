# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Turn FreeIPMI interpreted sensor states into local hardware alerts."""

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource


class SensorAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.CRITICAL
    title = 'Hardware sensor reports a problem'
    text = 'Sensor %(name)s reports %(value)s: %(event)s.'


class PowerSupplyAlertClass(AlertClass):
    category = AlertCategory.HARDWARE
    level = AlertLevel.CRITICAL
    title = 'Power supply reports a problem'
    text = '%(psu)s reports %(state)s: %(errors)s.'


def sensor_alerts(sensors, power_supply):
    alerts = []
    for sensor in sensors:
        if (sensor.get('type') == 'Power Supply') != power_supply:
            continue
        state = (sensor.get('state') or '').casefold()
        if state not in {'warning', 'critical'}:
            continue

        events = sensor.get('event') or []
        if isinstance(events, str):
            events = [events]
        event_text = ', '.join(event for event in events if event and event.lower() != 'n/a')
        if power_supply:
            alerts.append(Alert(PowerSupplyAlertClass, {
                'psu': sensor.get('name') or sensor.get('id') or 'Power supply',
                'state': sensor.get('state') or 'Unknown',
                'errors': event_text or 'BMC state is not nominal',
                'id': str(sensor.get('id') or ''),
            }))
        else:
            alerts.append(Alert(SensorAlertClass, {
                'name': sensor.get('name') or sensor.get('id') or 'Sensor',
                'relative': 'outside',
                'level': state,
                'value': sensor.get('reading') or 'N/A',
                'event': event_text or 'BMC state is not nominal',
            }))
    return alerts


class PsuAlertSource(AlertSource):
    async def check(self):
        return sensor_alerts(await self.middleware.call('ipmi.sensors.query'), True)


class SensorsAlertSource(AlertSource):
    async def check(self):
        return sensor_alerts(await self.middleware.call('ipmi.sensors.query'), False)
