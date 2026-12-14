# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Report controller-link, version, VRRP, and local failover health."""

import errno

from middlewared.alert.base import Alert, AlertCategory, AlertClass, AlertLevel, AlertSource, UnavailableException
from middlewared.service_exception import CallError
from middlewared.utils import ProductType


class FailoverInterfaceNotFoundAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'HA controller link is missing'
    text = 'No internal interface connecting the storage controllers was found.'
    products = (ProductType.ENTERPRISE,)


class TrueNASVersionsMismatchAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'Controller software versions differ'
    text = 'Both storage controllers must run the same software version.'
    products = (ProductType.ENTERPRISE,)


class FailoverStatusCheckFailedAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'HA peer status check failed'
    text = 'Could not check the other controller: %s.'
    products = (ProductType.ENTERPRISE,)


class FailoverFailedAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'HA failover failed'
    text = 'Failover did not complete. Inspect the failover logs on both controllers.'
    products = (ProductType.ENTERPRISE,)


class VRRPStatesDoNotAgreeAlertClass(AlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'Controller virtual-IP states disagree'
    text = 'The controllers disagree about virtual-IP ownership: %(error)s.'
    products = (ProductType.ENTERPRISE,)


class FailoverAlertSource(AlertSource):
    products = (ProductType.ENTERPRISE,)
    failover_related = True
    run_on_backup_node = False

    async def check(self):
        if not await self.middleware.call('failover.internal_interfaces'):
            return [Alert(FailoverInterfaceNotFoundAlertClass)]

        try:
            peer_ready = await self.middleware.call('failover.call_remote', 'system.ready')
            if not peer_ready:
                raise UnavailableException()

            local_version = await self.middleware.call('system.version')
            peer_version = await self.middleware.call('failover.call_remote', 'system.version')
            if local_version != peer_version:
                return [Alert(TrueNASVersionsMismatchAlertClass)]

            local_vips = await self.middleware.call('failover.vip.get_states')
            peer_vips = await self.middleware.call('failover.call_remote', 'failover.vip.get_states')
            disagreements = await self.middleware.call('failover.vip.check_states', local_vips, peer_vips)
            if disagreements:
                return [Alert(VRRPStatesDoNotAgreeAlertClass, {'error': str(issue)}) for issue in disagreements]
        except CallError as error:
            if error.errno != errno.ECONNREFUSED:
                return [Alert(FailoverStatusCheckFailedAlertClass, [str(error)])]

        if await self.middleware.call('failover.status') in ('ERROR', 'UNKNOWN'):
            return [Alert(FailoverFailedAlertClass)]
        return []
