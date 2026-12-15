# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import pytest

from middlewared.plugins.docker.update import DockerService
from middlewared.pytest.unit.middleware import Middleware


@pytest.mark.parametrize('ha_licensed,license_features,expected', [
    (False, [], True),
    (True, [], False),
    (True, ['JAILS'], True),
])
@pytest.mark.asyncio
async def test_docker_workload_policy(ha_licensed, license_features, expected):
    middleware = Middleware()
    middleware['failover.licensed'] = lambda *args: ha_licensed
    middleware['system.license'] = lambda *args: {'features': license_features}

    assert await DockerService(middleware).license_active() is expected
