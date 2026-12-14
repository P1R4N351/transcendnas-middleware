# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=GPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Optional offline supporter recognition, separate from appliance licensing."""

import asyncio

from middlewared.schema import accepts, Dict, List, returns, Str
from middlewared.service import Service
from middlewared.service_exception import CallError
from middlewared.utils.genasis_supporter import (
    InvalidSupporterReceipt, merge_verified_receipts, verified_badges,
)


# Add issuer public keys only after the purchase and receipt issuer are qualified.
# Private signing keys must never be installed on the appliance.
ISSUER_PUBLIC_KEYS = {}
RECEIPTS_KEY = 'genasis:supporter_receipts'


class SupporterService(Service):
    _import_lock = asyncio.Lock()

    async def _stored_receipts(self):
        stored = await self.middleware.call('keyvalue.get', RECEIPTS_KEY, [])
        if not isinstance(stored, list):
            raise CallError('Invalid supporter receipt collection in local settings')
        return stored

    @accepts(roles=['READONLY_ADMIN'])
    @returns(Dict('supporter_status', List('badges', items=[Dict('badge',
        Str('kind', required=True, enum=['supporter']),
    )], required=True)))
    async def status(self):
        """Read badges from locally verified receipts without a network request."""
        try:
            receipts = await self._stored_receipts()
        except Exception:
            self.logger.warning('Unable to read local supporter receipts')
            return {'badges': []}
        return {'badges': verified_badges(receipts, ISSUER_PUBLIC_KEYS)}

    @accepts(List('receipts', items=[Str('receipt', empty=False)], empty=False, private=True),
             roles=['FULL_ADMIN'])
    @returns(Dict('supporter_status', List('badges', items=[Dict('badge',
        Str('kind', required=True, enum=['supporter']),
    )], required=True)))
    async def import_receipts(self, receipts):
        """Import issuer-signed receipts; replays and reissues keep one badge."""
        if not ISSUER_PUBLIC_KEYS:
            raise CallError('Supporter receipt issuer has not been configured')
        async with self._import_lock:
            stored = await self._stored_receipts()
            try:
                result = merge_verified_receipts(stored, receipts, ISSUER_PUBLIC_KEYS)
            except InvalidSupporterReceipt as exc:
                raise CallError(f'Invalid supporter receipt: {exc}') from exc
            await self.middleware.call('keyvalue.set', RECEIPTS_KEY, result)
            return {'badges': verified_badges(result, ISSUER_PUBLIC_KEYS)}
