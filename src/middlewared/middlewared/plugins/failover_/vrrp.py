# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis

"""Choose a VRRP election priority from local HA ownership state."""

from middlewared.service import Service


PRIMARY_PRIORITY = 254
STANDBY_PRIORITY = 200


class FailoverVrrpService(Service):
    class Config:
        private = True
        cli_private = True
        namespace = 'failover.vrrp'

    def get_priority(self):
        if self.middleware.call_sync('failover.status') == 'MASTER':
            return PRIMARY_PRIORITY

        promotion_jobs = self.middleware.call_sync('core.get_jobs', [
            ('method', '=', 'failover.events.vrrp_master'),
            ('state', '=', 'RUNNING'),
        ])
        if not promotion_jobs:
            return STANDBY_PRIORITY

        fencing = self.middleware.call_sync('failover.fenced.run_info')
        return PRIMARY_PRIORITY if fencing.get('running') else STANDBY_PRIORITY
