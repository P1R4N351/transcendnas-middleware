# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

from middlewared.service import private, Service


class VirtLicenseGlobalService(Service):

    class Config:
        namespace = 'virt.global'

    @private
    async def license_active(self, instance_type=None):
        """
        Single-controller workloads are available regardless of chassis brand.
        Preserve feature restrictions when licensed HA is active.
        """
        if not await self.middleware.call('failover.licensed'):
            return True

        license_ = await self.middleware.call('system.license')
        if license_ is None:
            return False

        if instance_type is None:
            # licensed JAILS (containers) and/or VMs
            return any(k in license_['features'] for k in ('JAILS', 'VM'))
        else:
            # license could only have JAILS (containers) licensed or VM
            feature = 'JAILS' if instance_type == 'CONTAINER' else 'VM'
            return feature in license_['features']
