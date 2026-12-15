# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
"""Generic appliance identity without vendor license or HA features."""

from middlewared.schema import Bool, Str, accepts, returns
from middlewared.service import CallError, Service, no_authz_required, private
from middlewared.utils import ProductType, sw_info


class SystemService(Service):
    @accepts(roles=['READONLY_ADMIN'])
    @returns(Str('product_type'))
    def product_type(self):
        return ProductType.COMMUNITY_EDITION

    @private
    def is_ha_capable(self):
        return False

    @private
    def is_enterprise(self):
        return False

    @no_authz_required
    @accepts()
    @returns(Str('truenas_version_shortname'))
    def version_short(self):
        return sw_info()['version']

    @no_authz_required
    @accepts()
    @returns(Str('truenas_version'))
    def version(self):
        return sw_info()['fullname']

    @accepts(Str('version_str', default=None, required=False))
    @returns(Str('truenas_release_notes_url', null=True))
    def release_notes_url(self, version_str):
        return 'https://github.com/pi0n00r/genasis/releases'

    @private
    def platform(self):
        return 'LINUX'

    @private
    def license(self):
        return None

    @private
    def license_path(self):
        return None

    @accepts(Str('license'))
    @returns()
    def license_update(self, encoded):
        raise CallError('Vendor license installation is unavailable in this build')

    @accepts(Str('feature', enum=['DEDUP', 'FIBRECHANNEL', 'VM']))
    @returns(Bool('feature_enabled'))
    async def feature_enabled(self, name):
        if name == 'DEDUP':
            return True
        if name == 'FIBRECHANNEL':
            return await self.middleware.call('fc.capable')
        if name == 'VM':
            return await self.middleware.call('vm.supports_virtualization')
        return False
