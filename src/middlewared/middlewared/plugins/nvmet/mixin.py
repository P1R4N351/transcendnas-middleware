# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import contextlib

from .constants import NVMET_SERVICE_NAME


class NVMetStandbyMixin:

    @contextlib.asynccontextmanager
    async def _handle_standby_service_state(self, check=False, reconcile=False):
        if check:
            old_state = await self.middleware.call('nvmet.global.ana_active')
        yield
        # If no exception was thrown, then do the post check if requested
        if check:
            new_state = await self.middleware.call('nvmet.global.ana_active')
            if old_state != new_state or reconcile:
                if new_state:
                    # Start on STANDBY node
                    await self.middleware.call('failover.call_remote',
                                               'service.start', [NVMET_SERVICE_NAME, {'ha_propagate': False, 'silent': False}])
                else:
                    # Stop on STANDBY node
                    await self.middleware.call('failover.call_remote',
                                               'service.stop', [NVMET_SERVICE_NAME, {'ha_propagate': False, 'silent': False}])
