# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import pytest

from middlewared.plugins.catalog.update import CatalogService
from middlewared.pytest.unit.middleware import Middleware
from middlewared.service_exception import ValidationErrors


@pytest.mark.asyncio
async def test_branded_system_can_select_community_train():
    middleware = Middleware()
    service = CatalogService(middleware)
    await service.common_validation('catalog_update', {'preferred_trains': ['community']})
    await service.update_train_for_enterprise()


@pytest.mark.asyncio
async def test_catalog_still_requires_a_train():
    service = CatalogService(Middleware())
    with pytest.raises(ValidationErrors):
        await service.common_validation('catalog_update', {'preferred_trains': []})
