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


# Public verification key for the dedicated TSI supporter issuer. The private
# signing key remains outside the appliance. This keyring does not activate any
# badge without a valid signed receipt imported by an administrator.
# JWK x: HGnvejdA6AxjlC5Ws7zxu1wq45KaIXebaec84w19eK0
ISSUER_PUBLIC_KEYS = {
    'uzzkcWu1knslMSREX4f-1YD4vY0z3cOu5y7W_ZLdecM': bytes.fromhex(
        '1c69ef7a3740e80c63942e56b3bcf1bb5c2ae3929a21779b69e73ce30d7d78ad'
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
            try:
                receipts = await self._stored_receipts()
            except Exception:
                self.logger.warning('Unable to read local supporter receipts after revocation')
                receipts = []
            await self.middleware.call('keyvalue.set', REVOCATIONS_KEY, result)
            return {'badges': verified_badges(receipts, ISSUER_PUBLIC_KEYS, revocations=result)}
