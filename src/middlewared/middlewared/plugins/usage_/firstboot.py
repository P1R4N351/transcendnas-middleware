# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
from middlewared.service import Service


class UsageService(Service):
    class Config:
        private = True

    async def firstboot(self):
        # Retain the lifecycle API but never send a first-boot identifier.
        return False
