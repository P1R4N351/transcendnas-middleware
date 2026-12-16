# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import pytest

from middlewared.plugins.virt.license import VirtLicenseGlobalService
from middlewared.pytest.unit.middleware import Middleware


@pytest.mark.parametrize('instance_type,chassis_hardware,license_active,expected_result', [
    (
        None,
        'TRUENAS-UNKNOWN',
        None,
        True
    ),
    (
        None,
        'TRUENAS-MINI-3.0-XL+',
        None,
        True
    ),
    (
        None,
        'TRUENAS-M60-HA',
        {'features': ['JAILS', 'VM']},
        True
    ),
    (
        'CONTAINER',
        'TRUENAS-M60-HA',
        {'features': ['JAILS', 'VM']},
        True
    ),
    (
        'VM',
        'TRUENAS-M60-HA',
        {'features': ['JAILS', 'VM']},
        True
    ),
    (
        'CONTAINER',
        'TRUENAS-M60-HA',
        {'features': ['VM']},
        True
    ),
    (
        'VM',
        'TRUENAS-M60-HA',
        {'features': ['JAILS']},
        True
    ),
    (
        None,
        'TRUENAS-M60-HA',
        None,
        True
    ),
    (
        'VM',
        'TRUENAS-M60-HA',
        None,
        True
    ),
])
@pytest.mark.asyncio
async def test_virt_license_validation(instance_type, chassis_hardware, license_active, expected_result):
    m = Middleware()
    m['truenas.get_chassis_hardware'] = lambda *arg: chassis_hardware
    m['system.license'] = lambda *arg: license_active
    assert await VirtLicenseGlobalService(m).license_active(instance_type) == expected_result
