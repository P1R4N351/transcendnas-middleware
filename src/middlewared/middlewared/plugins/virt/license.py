# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
from ixhardware.chassis import TRUENAS_UNKNOWN

from middlewared.service import private, Service


class VirtLicenseGlobalService(Service):

    class Config:
        namespace = 'virt.global'

    @private
    async def license_active(self, instance_type=None):
        """
        Keep unlicensed branded hardware blocked while allowing supported
        virtualization types on a licensed appliance.
        """
        system_chassis = await self.middleware.call('truenas.get_chassis_hardware')
        if system_chassis == TRUENAS_UNKNOWN or 'MINI' in system_chassis:
            # 1. if it's not iX branded hardware
            # 2. OR if it's a MINI, then allow containers/vms
            return True

        license_ = await self.middleware.call('system.license')
        if license_ is None:
            # it's iX branded hardware but has no license
            return False

        return True
