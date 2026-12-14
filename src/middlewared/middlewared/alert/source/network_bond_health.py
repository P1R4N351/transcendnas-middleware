# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Report unhealthy configured link aggregations on a single controller."""

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource


class NetworkBondMissingMembersAlertClass(AlertClass):
    category = AlertCategory.NETWORK
    level = AlertLevel.CRITICAL
    title = 'Link aggregation has missing members'
    text = 'Link aggregation %(name)s refers to unavailable interfaces: %(members)s.'


class NetworkBondNoUsableMembersAlertClass(AlertClass):
    category = AlertCategory.NETWORK
    level = AlertLevel.CRITICAL
    title = 'Link aggregation has no usable member'
    text = 'No configured member of link aggregation %(name)s has an active link.'


class NetworkBondDegradedAlertClass(AlertClass):
    category = AlertCategory.NETWORK
    level = AlertLevel.WARNING
    title = 'Link aggregation has inactive members'
    text = 'Link aggregation %(name)s has inactive interfaces: %(members)s.'


def evaluate_bonds(interfaces):
    """Evaluate the documented interface.query link state and lag member fields."""
    by_name = {interface['id']: interface for interface in interfaces}
    alerts = []

    for bond in interfaces:
        if bond.get('type') != 'LINK_AGGREGATION':
            continue

        members = bond.get('lag_ports') or []
        absent = sorted(name for name in members if name not in by_name)
        inactive = sorted(
            name for name in members
            if name in by_name and by_name[name].get('state', {}).get('link_state') != 'LINK_STATE_UP'
        )
        active_count = len(members) - len(absent) - len(inactive)
        name = bond['id']

        if absent:
            alerts.append(Alert(NetworkBondMissingMembersAlertClass, {
                'name': name, 'members': ', '.join(absent),
            }))
        if not active_count:
            alerts.append(Alert(NetworkBondNoUsableMembersAlertClass, {'name': name}))
        elif inactive and bond.get('lag_protocol') != 'FAILOVER':
            alerts.append(Alert(NetworkBondDegradedAlertClass, {
                'name': name, 'members': ', '.join(inactive),
            }))

    return alerts


class NetworkBondHealthAlertSource(AlertSource):
    async def check(self):
        return evaluate_bonds(await self.middleware.call('interface.query'))
