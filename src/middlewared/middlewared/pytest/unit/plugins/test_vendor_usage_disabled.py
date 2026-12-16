# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

from unittest.mock import Mock

import pytest

from middlewared.plugins.usage import UsageService, setup
from middlewared.plugins.usage_.firstboot import UsageService as FirstbootUsageService
from middlewared.service_exception import CallError


@pytest.mark.asyncio
async def test_vendor_usage_has_no_scheduled_or_firstboot_submission():
    middleware = Mock()
    assert await setup(middleware) is None
    assert await UsageService.start(None) is False
    assert await FirstbootUsageService.firstboot(None) is False
    middleware.call.assert_not_called()
    middleware.create_task.assert_not_called()


@pytest.mark.asyncio
async def test_legacy_submission_api_fails_closed():
    with pytest.raises(CallError, match='Vendor usage submission is disabled'):
        await UsageService.submit_stats(None, {'system_hash': 'test'})
