# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=GPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import base64
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from middlewared.plugins import supporter
from middlewared.plugins.system.info import SystemService
from middlewared.utils import genasis_supporter


def _token(key, product, typ, receipt_id, payment_ref, issued_at, **claims):
    def encode(value):
        return base64.urlsafe_b64encode(json.dumps(value, separators=(',', ':')).encode()).rstrip(b'=').decode()

    header = encode({'alg': 'EdDSA', 'kid': 'test', 'typ': typ})
    payload = encode({'iss': 'transcendspectrum.com', 'product': product,
                      'receipt_id': receipt_id, 'payment_ref': payment_ref, 'iat': issued_at, **claims})
    message = f'{header}.{payload}'
    signature = base64.urlsafe_b64encode(key.sign(message.encode())).rstrip(b'=').decode()
    return f'{message}.{signature}'


@pytest.mark.asyncio
async def test_gold_revocation_survives_clock_rollback_restart_and_restore_with_white(monkeypatch):
    assert supporter.SupporterService.Config.cli_private is True
    key = Ed25519PrivateKey.generate()
    monkeypatch.setattr(supporter, 'ISSUER_PUBLIC_KEYS', {'test': key.public_key().public_bytes_raw()})
    at_import = 1797280000
    monkeypatch.setattr(genasis_supporter.time, 'time', lambda: at_import)
    gold_id, gold_payment = 'planet_receipt_1234567890123456', 'planet_payment_1234567890123456'
    white_id, white_payment = 'white_receipt_1234567890123456', 'white_payment_1234567890123456'
    gold = _token(key, 'genasis-planet-forbidden', 'genasis-planet-forbidden+jws',
                  gold_id, gold_payment, at_import - 7200)
    white = _token(key, 'genasis-supporter', 'genasis-supporter+jws',
                   white_id, white_payment, at_import - 7200)
    revoked_gold = _token(key, 'genasis-planet-forbidden', 'genasis-planet-forbidden-revocation+jws',
                          gold_id, gold_payment, at_import, revoked_at=at_import - 60)
    state = {}

    async def call(method, name, value=None):
        if method == 'keyvalue.get':
            return state.get(name, value)
        if method == 'keyvalue.set':
            state[name] = value
            return True
        raise AssertionError(method)

    def new_service():
        service = object.__new__(supporter.SupporterService)
        service.middleware = Mock(call=call)
        service.logger = Mock()
        return service

    service = new_service()
    assert await service.import_receipts([gold, white]) == {
        'badges': [{'kind': 'contributor'}, {'kind': 'supporter'}],
    }
    assert await service.import_revocations([revoked_gold]) == {'badges': [{'kind': 'supporter'}]}
    restored = json.loads(json.dumps(state))
    monkeypatch.setattr(genasis_supporter.time, 'time', lambda: at_import - 3600)
    assert await new_service().status() == {'badges': [{'kind': 'supporter'}]}  # service restart
    state.clear()
    state.update(restored)
    assert await new_service().status() == {'badges': [{'kind': 'supporter'}]}  # restored keyvalue data
    with pytest.raises(Exception, match='revoked'):
        await new_service().import_receipts([gold])


@pytest.mark.asyncio
async def test_revocation_read_failure_does_not_commit(monkeypatch):
    key = Ed25519PrivateKey.generate()
    monkeypatch.setattr(supporter, 'ISSUER_PUBLIC_KEYS', {'test': key.public_key().public_bytes_raw()})
    now = 1797280000
    monkeypatch.setattr(genasis_supporter.time, 'time', lambda: now)
    revocation = _token(key, 'genasis-planet-forbidden', 'genasis-planet-forbidden-revocation+jws',
                        'planet_receipt_1234567890123456', 'planet_payment_1234567890123456',
                        now, revoked_at=now - 60)
    service = object.__new__(supporter.SupporterService)
    service.middleware = Mock(call=AsyncMock(side_effect=[[], OSError('database unavailable')]))

    with pytest.raises(OSError, match='database unavailable'):
        await service.import_revocations([revocation])
    assert all(call.args[0] != 'keyvalue.set' for call in service.middleware.call.await_args_list)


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
