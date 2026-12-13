# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import pytest

from middlewared.plugins.virt.license import VirtLicenseGlobalService
from middlewared.pytest.unit.middleware import Middleware


@pytest.mark.parametrize('instance_type,ha_licensed,license_info,expected_result', [
    (None, False, None, True),
    ('CONTAINER', False, None, True),
    ('VM', False, None, True),
    (None, True, {'features': ['JAILS', 'VM']}, True),
    ('CONTAINER', True, {'features': ['VM']}, False),
    ('VM', True, {'features': ['JAILS']}, False),
    (None, True, None, False),
])
@pytest.mark.asyncio
async def test_virt_license_validation(instance_type, ha_licensed, license_info, expected_result):
    m = Middleware()
    m['failover.licensed'] = lambda *args: ha_licensed
    m['system.license'] = lambda *args: license_info
    assert await VirtLicenseGlobalService(m).license_active(instance_type) == expected_result
