# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Product identity and local license metadata for geNASis."""

import os
import tempfile
from pathlib import Path

from licenselib.license import ContractType, License

from middlewared.schema import Bool, Str, accepts, returns
from middlewared.service import CallError, Service, ValidationError, no_authz_required, private
from middlewared.utils import ProductType, sw_info
from middlewared.utils.license import LICENSE_ADDHW_MAPPING


LICENSE_PATH = Path('/data/license')
RELEASES_URL = 'https://github.com/pi0n00r/genasis/releases'


def read_local_license():
    try:
        encoded = LICENSE_PATH.read_text().strip()
        return License.load(encoded) if encoded else None
    except Exception:
        # An absent or malformed local license must not prevent management
        # services from starting.
        return None


def license_summary(license_data):
    if license_data is None:
        return None

    contract = ContractType(license_data.contract_type)
    legacy = contract is ContractType.legacy
    expansion = list(license_data.addhw)
    return {
        'model': license_data.model,
        'system_serial': license_data.system_serial,
        'system_serial_ha': license_data.system_serial_ha,
        'contract_type': contract.name.upper(),
        'contract_start': license_data.contract_start,
        'contract_end': license_data.contract_end,
        'legacy_contract_hardware': license_data.contract_hardware.name.upper() if legacy else None,
        'legacy_contract_software': license_data.contract_software.name.upper() if legacy else None,
        'customer_name': license_data.customer_name,
        'expired': license_data.expired,
        'features': sorted(feature.name.upper() for feature in license_data.features),
        'addhw': expansion,
        'addhw_detail': [
            f'{count} x {LICENSE_ADDHW_MAPPING.get(code, f"Unknown hardware {code}")} Expansion shelf'
            for count, code in expansion
        ],
    }


def save_local_license(encoded):
    LICENSE_PATH.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.license-', dir=LICENSE_PATH.parent)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, LICENSE_PATH)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class SystemService(Service):
    @accepts(roles=['READONLY_ADMIN'])
    @returns(Str('product_type'))
    async def product_type(self):
        if await self.is_ha_capable():
            return ProductType.ENTERPRISE

        license_data = read_local_license()
        if license_data and not license_data.model.lower().startswith('freenas'):
            return ProductType.ENTERPRISE
        return ProductType.COMMUNITY_EDITION

    @private
    async def is_ha_capable(self):
        return await self.middleware.call('failover.hardware') != 'MANUAL'

    @private
    async def is_enterprise(self):
        return await self.product_type() == ProductType.ENTERPRISE

    @no_authz_required
    @accepts()
    @returns(Str('truenas_version_shortname'))
    def version_short(self):
        return sw_info()['version']

    @accepts(Str('version_str', default=None, required=False))
    @returns(Str('truenas_release_notes_url', null=True))
    def release_notes_url(self, version_str):
        if version_str is not None and not version_str.strip():
            raise CallError('A nonempty version is required')
        return RELEASES_URL

    @no_authz_required
    @accepts()
    @returns(Str('truenas_version'))
    def version(self):
        return sw_info()['fullname']

    @private
    async def platform(self):
        return 'LINUX'

    @private
    def license(self):
        return license_summary(read_local_license())

    @private
    def license_path(self):
        return str(LICENSE_PATH)

    @accepts(Str('license'))
    @returns()
    def license_update(self, encoded):
        try:
            parsed = License.load(encoded)
        except Exception as exc:
            raise ValidationError('system.license', 'Invalid license data') from exc

        if parsed.system_serial_ha and not self.middleware.call_sync('system.is_ha_capable'):
            raise ValidationError('system.license', 'This hardware has no second controller')

        previous = self.middleware.call_sync('system.license')
        save_local_license(encoded)
        self.middleware.call_sync('etc.generate', 'rc')
        self.middleware.call_sync('alert.alert_source_clear_run', 'LicenseStatus')
        self.middleware.run_coroutine(
            self.middleware.call_hook('system.post_license_update', prev_license=previous), wait=False,
        )

    @accepts(Str('feature', enum=['DEDUP', 'FIBRECHANNEL', 'VM']))
    @returns(Bool('feature_enabled'))
    async def feature_enabled(self, name):
        if name == 'DEDUP':
            return True
        if name == 'FIBRECHANNEL':
            return await self.middleware.call('fc.capable')
        return await self.middleware.call('vm.supports_virtualization')


async def _configure_new_appliance(middleware, prev_license, **kwargs):
    if prev_license is None and await middleware.call('system.is_ha_capable'):
        await middleware.call('system.advanced.update', {'autotune': True})


async def setup(middleware):
    middleware.register_hook('system.post_license_update', _configure_new_appliance)
