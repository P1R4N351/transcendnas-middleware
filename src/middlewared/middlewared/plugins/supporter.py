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
    MAX_RECEIPT_BYTES, InvalidSupporterReceipt, merge_verified_receipts, merge_verified_revocations, verified_badges,
)


# Only public verification keys are installed on the appliance. The signing
# material remains in the issuer's custody, whether used locally or via KMS.
# A key alone does not activate a badge; an administrator imports signed receipts.
ISSUER_PUBLIC_KEYS = {
    'uzzkcWu1knslMSREX4f-1YD4vY0z3cOu5y7W_ZLdecM': bytes.fromhex(
        '1c69ef7a3740e80c63942e56b3bcf1bb5c2ae3929a21779b69e73ce30d7d78ad'
    ),
    'giWuvSz9qERnLImjNXniTJ7KlKWcCNjw50S7bgsMXnI': bytes.fromhex(
        'f9fa3b8bb1235a683f05f923d86af2ed67def7368db3c66360367104e21f6082'
    ),
}
RECEIPTS_KEY = 'genasis:supporter_receipts'
REVOCATIONS_KEY = 'genasis:supporter_revocations'


class SupporterService(Service):
    class Config:
        cli_private = True

    _import_lock = asyncio.Lock()

    async def _stored_receipts(self):
        stored = await self.middleware.call('keyvalue.get', RECEIPTS_KEY, [])
        if not isinstance(stored, list):
            raise CallError('Invalid supporter receipt collection in local settings')
        return stored

    async def _stored_revocations(self):
        stored = await self.middleware.call('keyvalue.get', REVOCATIONS_KEY, [])
        if not isinstance(stored, list):
            raise CallError('Invalid supporter revocation collection in local settings')
        return stored

    @accepts(roles=['READONLY_ADMIN'])
    @returns(Dict('supporter_status', List('badges', items=[Dict('badge',
        Str('kind', required=True, enum=['supporter']),
    )], required=True)))
    async def status(self):
        """Read badges from locally verified receipts without a network request."""
        try:
            receipts = await self._stored_receipts()
            revocations = await self._stored_revocations()
        except Exception:
            self.logger.warning('Unable to read local supporter records')
            return {'badges': []}
        return {'badges': verified_badges(receipts, ISSUER_PUBLIC_KEYS, revocations=revocations)}

    @accepts(List('receipts', items=[Str('receipt', empty=False, max_length=MAX_RECEIPT_BYTES)], empty=False, private=True),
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
            revocations = await self._stored_revocations()
            try:
                result = merge_verified_receipts(stored, receipts, ISSUER_PUBLIC_KEYS, revocations=revocations)
            except InvalidSupporterReceipt as exc:
                raise CallError(f'Invalid supporter receipt: {exc}') from exc
            await self.middleware.call('keyvalue.set', RECEIPTS_KEY, result)
            return {'badges': verified_badges(result, ISSUER_PUBLIC_KEYS, revocations=revocations)}

    @accepts(List('revocations', items=[Str('revocation', empty=False, max_length=MAX_RECEIPT_BYTES)], empty=False, private=True),
             roles=['FULL_ADMIN'])
    @returns(Dict('supporter_status', List('badges', items=[Dict('badge',
        Str('kind', required=True, enum=['supporter']),
    )], required=True)))
    async def import_revocations(self, revocations):
        """Import issuer-signed local tombstones; later receipt imports cannot restore badges."""
        if not ISSUER_PUBLIC_KEYS:
            raise CallError('Supporter receipt issuer has not been configured')
        async with self._import_lock:
            stored = await self._stored_revocations()
            try:
                result = merge_verified_revocations(stored, revocations, ISSUER_PUBLIC_KEYS)
            except InvalidSupporterReceipt as exc:
                raise CallError(f'Invalid supporter revocation: {exc}') from exc
            receipts = await self._stored_receipts()
            await self.middleware.call('keyvalue.set', REVOCATIONS_KEY, result)
            return {'badges': verified_badges(receipts, ISSUER_PUBLIC_KEYS, revocations=result)}
