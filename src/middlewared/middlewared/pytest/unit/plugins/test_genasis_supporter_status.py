# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=GPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import base64
import hashlib
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock

import pytest

from middlewared.plugins import supporter
from middlewared.plugins.system.info import SystemService


def test_issuer_public_key_matches_published_jwk_thumbprint():
    kid = 'uzzkcWu1knslMSREX4f-1YD4vY0z3cOu5y7W_ZLdecM'
    key = supporter.ISSUER_PUBLIC_KEYS[kid]
    x = base64.urlsafe_b64encode(key).rstrip(b'=').decode('ascii')
    assert x == 'HGnvejdA6AxjlC5Ws7zxu1wq45KaIXebaec84w19eK0'
    canonical_jwk = json.dumps({'crv': 'Ed25519', 'kty': 'OKP', 'x': x}, sort_keys=True, separators=(',', ':'))
    thumbprint = base64.urlsafe_b64encode(hashlib.sha256(canonical_jwk.encode()).digest()).rstrip(b'=').decode()
    assert thumbprint == kid


@pytest.mark.asyncio
async def test_corrupt_collection_and_failed_read_show_no_badge_without_overwriting(monkeypatch):
    monkeypatch.setattr(supporter, 'ISSUER_PUBLIC_KEYS', {'test': b'\0' * 32})
    service = object.__new__(supporter.SupporterService)
    service.logger = Mock()
    service.middleware = Mock()
    service.middleware.call = AsyncMock(return_value={'corrupt': 'collection'})
    assert await service.status() == {'badges': []}
    with pytest.raises(Exception, match='Invalid supporter receipt collection'):
        await service.import_receipts(['receipt'])
    service.middleware.call.assert_awaited()
    assert all(call.args[0] != 'keyvalue.set' for call in service.middleware.call.await_args_list)

    service.middleware.call = AsyncMock(side_effect=OSError('database unavailable'))
    assert await service.status() == {'badges': []}
    with pytest.raises(OSError, match='database unavailable'):
        await service.import_receipts(['receipt'])
    assert all(call.args[0] != 'keyvalue.set' for call in service.middleware.call.await_args_list)


@pytest.mark.asyncio
async def test_optional_status_failure_does_not_break_system_info():
    service = object.__new__(SystemService)
    service.logger = Mock()
    service.time_info = AsyncMock(return_value={
        'uptime': '1:00:00', 'uptime_seconds': 3600.0,
        'boot_time': datetime(2026, 12, 14, tzinfo=timezone.utc),
        'datetime': datetime(2026, 12, 14, 1, tzinfo=timezone.utc),
    })
    service.cpu_info = AsyncMock(return_value={
        'cpu_model': 'Test CPU', 'core_count': 2, 'physical_core_count': 2,
    })
    service.mem_info = Mock(return_value={'physmem_size': 1024})
    service.build_time = AsyncMock(return_value=datetime(2026, 12, 14, tzinfo=timezone.utc))
    service.hostname = AsyncMock(return_value='test-host')

    async def call(name, *args):
        if name == 'system.dmidecode_info':
            return {'system-serial-number': '', 'system-product-name': '', 'system-version': '',
                    'system-manufacturer': '', 'ecc-memory': False}
        if name == 'datastore.config':
            return {'stg_timezone': 'UTC'}
        if name == 'system.version_short':
            return '26.2.0'
        if name == 'system.license':
            return None
        if name == 'supporter.status':
            raise OSError('database unavailable')
        raise AssertionError(name)

    async def run_in_thread(fn):
        return fn()

    service.middleware = Mock(call=call, run_in_thread=run_in_thread)
    result = await service.info()
    assert result['hostname'] == 'test-host'
    assert result['supporter_status'] == {'badges': []}
