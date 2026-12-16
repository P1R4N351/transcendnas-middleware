# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import pytest

from middlewared.pytest.unit.helpers import load_compound_service
from middlewared.pytest.unit.middleware import Middleware


DockerService = load_compound_service('docker')


@pytest.mark.parametrize('ha_capable,license_present,expected', [
    (False, False, True),
    (True, False, True),
    (True, True, True),
])
@pytest.mark.asyncio
async def test_docker_license_active(ha_capable, license_present, expected):
    middleware = Middleware()
    middleware['system.is_ha_capable'] = lambda *args: ha_capable
    middleware['system.license'] = lambda *args: {'features': []} if license_present else None

    assert await DockerService(middleware).license_active() is expected
