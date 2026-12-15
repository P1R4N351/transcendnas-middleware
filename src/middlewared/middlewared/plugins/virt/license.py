# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
from middlewared.service import private, Service


class VirtLicenseGlobalService(Service):

    class Config:
        namespace = 'virt.global'

    @private
    async def license_active(self, instance_type=None):
        """Instance support is determined by runtime capability checks."""
        return True
