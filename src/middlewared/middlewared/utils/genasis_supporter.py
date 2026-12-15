# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=GPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Offline verification of optional geNASis supporter receipts.

The issuer signs a compact JWS with Ed25519. The NAS has only public keys.
No payment service is contacted when a receipt is checked or displayed.
"""

import base64
import json
import re
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


ISSUER = 'transcendspectrum.com'
PRODUCT = 'genasis-supporter'
TYPE = 'genasis-supporter+jws'
REVOCATION_TYPE = 'genasis-supporter-revocation+jws'
PLANET_PRODUCT = 'genasis-planet-forbidden'
PLANET_TYPE = 'genasis-planet-forbidden+jws'
PLANET_REVOCATION_TYPE = 'genasis-planet-forbidden-revocation+jws'
RECEIPT_TYPES = {TYPE: (PRODUCT, 'supporter'), PLANET_TYPE: (PLANET_PRODUCT, 'contributor')}
REVOCATION_TYPES = {REVOCATION_TYPE: PRODUCT, PLANET_REVOCATION_TYPE: PLANET_PRODUCT}
IDENTIFIER = re.compile(r'^[A-Za-z0-9_-]{16,128}$')
MAX_RECEIPT_BYTES = 8192
MAX_CLOCK_SKEW = 300


class InvalidSupporterReceipt(ValueError):
    pass


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidSupporterReceipt(f'duplicate JSON field: {key}')
        result[key] = value
    return result


def _decode(segment):
    if not segment or not re.fullmatch(r'[A-Za-z0-9_-]+', segment):
        raise InvalidSupporterReceipt('invalid base64url segment')
    try:
        raw = base64.b64decode(segment + '=' * (-len(segment) % 4), altchars=b'-_', validate=True)
        return json.loads(raw, object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise InvalidSupporterReceipt('invalid JSON segment') from exc


def _signature(segment):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', segment):
        raise InvalidSupporterReceipt('invalid signature encoding')
    try:
        signature = base64.b64decode(segment + '=' * (-len(segment) % 4), altchars=b'-_', validate=True)
    except ValueError as exc:
        raise InvalidSupporterReceipt('invalid signature encoding') from exc
    if len(signature) != 64:
        raise InvalidSupporterReceipt('invalid signature length')
    return signature


def _verified_payload(receipt, public_keys, allowed_types):
    """Verify the compact JWS before interpreting any issuer claims."""
    if not isinstance(receipt, str) or not receipt.isascii() or len(receipt) > MAX_RECEIPT_BYTES:
        raise InvalidSupporterReceipt('invalid receipt size')
    parts = receipt.split('.')
    if len(parts) != 3:
        raise InvalidSupporterReceipt('expected compact JWS')
    header, payload = _decode(parts[0]), _decode(parts[1])
    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise InvalidSupporterReceipt('header and payload must be objects')
    if (set(header) != {'alg', 'kid', 'typ'} or header['alg'] != 'EdDSA' or
            not isinstance(header['typ'], str) or header['typ'] not in allowed_types):
        raise InvalidSupporterReceipt('unsupported receipt header')
    key = public_keys.get(header['kid']) if isinstance(header['kid'], str) else None
    if key is None:
        raise InvalidSupporterReceipt('unknown issuer key')
    try:
        Ed25519PublicKey.from_public_bytes(key).verify(
            _signature(parts[2]), f'{parts[0]}.{parts[1]}'.encode('ascii')
        )
    except (InvalidSignature, ValueError) as exc:
        raise InvalidSupporterReceipt('invalid receipt signature') from exc
    return payload, allowed_types[header['typ']]


def _verified_identity(payload, expected_product):
    """Return only identifiers needed for local recognition and revocation."""

    if payload.get('iss') != ISSUER or payload.get('product') != expected_product:
        raise InvalidSupporterReceipt('wrong issuer or product')
    if not isinstance(payload.get('receipt_id'), str) or not IDENTIFIER.fullmatch(payload['receipt_id']):
        raise InvalidSupporterReceipt('invalid receipt ID')
    if not isinstance(payload.get('payment_ref'), str) or not IDENTIFIER.fullmatch(payload['payment_ref']):
        raise InvalidSupporterReceipt('invalid payment reference')
    return {'receipt_id': payload['receipt_id'], 'payment_ref': payload['payment_ref']}


def _signed_receipt_identity(receipt, public_keys):
    """Validate signed claims without trusting the appliance's current clock."""
    payload, (product, kind) = _verified_payload(receipt, public_keys, RECEIPT_TYPES)
    allowed = {'iss', 'product', 'receipt_id', 'payment_ref', 'iat'}
    if set(payload) not in (allowed, allowed | {'exp'}):
        raise InvalidSupporterReceipt('unsupported receipt claims')
    identity = _verified_identity(payload, product)
    issued_at = payload.get('iat')
    if type(issued_at) is not int or issued_at < 0:
        raise InvalidSupporterReceipt('invalid issuance time')
    expires_at = payload.get('exp')
    if expires_at is not None and (type(expires_at) is not int or expires_at <= issued_at):
        raise InvalidSupporterReceipt('expired receipt')
    return {**identity, 'kind': kind}, issued_at, expires_at


def verify_supporter_receipt(receipt, public_keys, now=None):
    """Return a minimal verified identity; never return payment or buyer details.

    ``public_keys`` maps issuer-controlled key IDs to 32-byte Ed25519 public
    keys. The signature covers the exact transmitted header and payload bytes.
    """
    identity, issued_at, expires_at = _signed_receipt_identity(receipt, public_keys)
    current_time = int(time.time()) if now is None else now
    if issued_at > current_time + MAX_CLOCK_SKEW:
        raise InvalidSupporterReceipt('invalid issuance time')
    if expires_at is not None and expires_at <= current_time:
        raise InvalidSupporterReceipt('expired receipt')
    return identity


def verify_supporter_revocation(revocation, public_keys, now=None):
    """Verify an issuer-signed offline tombstone for one settled payment."""
    payload, product = _verified_payload(revocation, public_keys, REVOCATION_TYPES)
    if set(payload) != {'iss', 'product', 'receipt_id', 'payment_ref', 'iat', 'revoked_at'}:
        raise InvalidSupporterReceipt('unsupported revocation claims')
    identity = _verified_identity(payload, product)
    issued_at, revoked_at = payload['iat'], payload['revoked_at']
    # A signed tombstone is permanent. A later clock rollback must not hide it.
    if type(issued_at) is not int or issued_at < 0:
        raise InvalidSupporterReceipt('invalid revocation issuance time')
    if type(revoked_at) is not int or revoked_at < 0 or revoked_at > issued_at + MAX_CLOCK_SKEW:
        raise InvalidSupporterReceipt('invalid revocation time')
    return identity


def _revoked_identities(revocations, public_keys, now):
    revoked_ids, revoked_payments = set(), set()
    for revocation in revocations:
        try:
            identity = verify_supporter_revocation(revocation, public_keys, now)
        except InvalidSupporterReceipt:
            continue
        revoked_ids.add(identity['receipt_id'])
        revoked_payments.add(identity['payment_ref'])
    return revoked_ids, revoked_payments


def verified_badges(receipts, public_keys, now=None, revocations=()):
    """Return public badge entries for distinct valid purchases only.

    Stored receipts are rechecked on every status read. A corrupt or now
    expired entry is ignored rather than making System Information fail.
    """
    badges, receipt_ids, payments = [], set(), set()
    revoked_ids, revoked_payments = _revoked_identities(revocations, public_keys, now)
    for receipt in receipts:
        try:
            identity = verify_supporter_receipt(receipt, public_keys, now)
        except InvalidSupporterReceipt:
            continue
        if (identity['receipt_id'] in receipt_ids or identity['payment_ref'] in payments or
                identity['receipt_id'] in revoked_ids or identity['payment_ref'] in revoked_payments):
            continue
        receipt_ids.add(identity['receipt_id'])
        payments.add(identity['payment_ref'])
        badges.append({'kind': identity['kind']})
    return badges


def merge_verified_receipts(stored, incoming, public_keys, now=None, revocations=()):
    """Merge valid imports while keeping one receipt per ID and payment.

    Existing entries with invalid signatures or claims are discarded. Signed
    stored receipts survive clock corrections. An exact reimport is idempotent;
    a valid reissue can replace the stored token for the same purchase.
    """
    by_id, by_payment, by_identity = {}, {}, {}
    revoked_ids, revoked_payments = _revoked_identities(revocations, public_keys, now)
    for old in stored:
        try:
            identity, _, _ = _signed_receipt_identity(old, public_keys)
        except InvalidSupporterReceipt:
            continue
        if identity['receipt_id'] in by_id or identity['payment_ref'] in by_payment:
            continue
        by_id[identity['receipt_id']] = old
        by_payment[identity['payment_ref']] = identity['receipt_id']
        by_identity[identity['receipt_id']] = identity

    for receipt in incoming:
        identity = verify_supporter_receipt(receipt, public_keys, now)
        receipt_id, payment_ref = identity['receipt_id'], identity['payment_ref']
        if receipt_id in revoked_ids or payment_ref in revoked_payments:
            raise InvalidSupporterReceipt('this purchase has been revoked')
        if payment_ref in by_payment and by_payment[payment_ref] != receipt_id:
            raise InvalidSupporterReceipt('a different receipt already represents this payment')
        if receipt_id in by_identity:
            if by_identity[receipt_id]['payment_ref'] != payment_ref:
                raise InvalidSupporterReceipt('receipt ID is already associated with another payment')
        by_id[receipt_id] = receipt
        by_payment[payment_ref] = receipt_id
        by_identity[receipt_id] = identity
    return list(by_id.values())


def merge_verified_revocations(stored, incoming, public_keys, now=None):
    """Keep signed tombstones, deduplicated by receipt ID and payment reference."""
    by_id, by_payment = {}, {}
    for collection, strict in ((stored, False), (incoming, True)):
        for revocation in collection:
            try:
                identity = verify_supporter_revocation(revocation, public_keys, now)
            except InvalidSupporterReceipt:
                if strict:
                    raise
                continue
            receipt_id, payment_ref = identity['receipt_id'], identity['payment_ref']
            if receipt_id in by_id and by_id[receipt_id][0] != payment_ref:
                raise InvalidSupporterReceipt('revocation ID is associated with another payment')
            if payment_ref in by_payment and by_payment[payment_ref] != receipt_id:
                raise InvalidSupporterReceipt('another revocation represents this payment')
            by_id[receipt_id] = (payment_ref, revocation)
            by_payment[payment_ref] = receipt_id
    return [item[1] for item in by_id.values()]
