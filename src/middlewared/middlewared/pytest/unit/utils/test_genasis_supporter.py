# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=GPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import base64
import json

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from middlewared.utils.genasis_supporter import (
    InvalidSupporterReceipt, merge_verified_receipts, merge_verified_revocations, verified_badges,
    verify_supporter_receipt, verify_supporter_revocation,
)


NOW = 1797280000


def encoded(value):
    return base64.urlsafe_b64encode(json.dumps(value, separators=(',', ':')).encode()).rstrip(b'=').decode()


def signed(private_key, *, receipt_id='receipt_1234567890123456', payment_ref='payment_1234567890123456',
           product='genasis-supporter', issuer='transcendspectrum.com', issued_at=NOW, key_id='test-key',
           expires_at=None, typ='genasis-supporter+jws', extra_claims=None):
    header = encoded({'alg': 'EdDSA', 'kid': key_id, 'typ': typ})
    claims = {'iss': issuer, 'product': product, 'receipt_id': receipt_id,
              'payment_ref': payment_ref, 'iat': issued_at}
    if expires_at is not None:
        claims['exp'] = expires_at
    if extra_claims:
        claims.update(extra_claims)
    payload = encoded(claims)
    message = f'{header}.{payload}'
    signature = base64.urlsafe_b64encode(private_key.sign(message.encode())).rstrip(b'=').decode()
    return f'{message}.{signature}'


def signed_revocation(private_key, *, receipt_id='receipt_1234567890123456',
                      payment_ref='payment_1234567890123456', issued_at=NOW,
                      revoked_at=NOW - 60, key_id='test-key', product='genasis-supporter',
                      issuer='transcendspectrum.com', typ='genasis-supporter-revocation+jws'):
    header = encoded({'alg': 'EdDSA', 'kid': key_id, 'typ': typ})
    payload = encoded({'iss': issuer, 'product': product, 'receipt_id': receipt_id,
                       'payment_ref': payment_ref, 'iat': issued_at, 'revoked_at': revoked_at})
    message = f'{header}.{payload}'
    signature = base64.urlsafe_b64encode(private_key.sign(message.encode())).rstrip(b'=').decode()
    return f'{message}.{signature}'


@pytest.fixture
def signer():
    private_key = Ed25519PrivateKey.generate()
    return private_key, {'test-key': private_key.public_key().public_bytes_raw()}


def test_valid_receipt_returns_only_public_badge_identity(signer):
    private_key, keys = signer
    assert verify_supporter_receipt(signed(private_key), keys, NOW) == {
        'receipt_id': 'receipt_1234567890123456', 'payment_ref': 'payment_1234567890123456',
        'kind': 'supporter',
    }


@pytest.mark.parametrize('product,typ', [
    ('genasis-supporter', 'genasis-supporter+jws'),
    ('genasis-planet-forbidden', 'genasis-planet-forbidden+jws'),
])
def test_personal_or_unknown_claims_cannot_be_stored(signer, product, typ):
    private_key, keys = signer
    with pytest.raises(InvalidSupporterReceipt, match='unsupported receipt claims'):
        verify_supporter_receipt(signed(private_key, product=product, typ=typ,
            extra_claims={'buyer_email': 'example@example.com'}), keys, NOW)


def test_distinct_purchases_stack_but_replays_do_not(signer):
    private_key, keys = signer
    first = signed(private_key)
    second = signed(private_key, receipt_id='receipt_9876543210987654',
                    payment_ref='payment_9876543210987654')
    duplicate_payment = signed(private_key, receipt_id='receipt_3333333333333333')
    assert verified_badges([first, first, duplicate_payment, second], keys, NOW) == [
        {'kind': 'supporter'}, {'kind': 'supporter'},
    ]
    assert merge_verified_receipts([first], [first, second], keys, NOW) == [first, second]
    with pytest.raises(InvalidSupporterReceipt, match='already represents this payment'):
        merge_verified_receipts([first], [duplicate_payment], keys, NOW)
    with pytest.raises(InvalidSupporterReceipt, match='associated with another payment'):
        merge_verified_receipts([first], [signed(private_key,
            payment_ref='payment_9876543210987654')], keys, NOW)


@pytest.mark.parametrize('product,typ', [
    ('genasis-supporter', 'genasis-supporter+jws'),
    ('genasis-planet-forbidden', 'genasis-planet-forbidden+jws'),
])
def test_signed_receipt_survives_clock_correction_and_renewal(signer, product, typ):
    private_key, keys = signer
    old = signed(private_key, product=product, typ=typ, issued_at=NOW - 100,
                 expires_at=NOW + 2)
    renewal = signed(private_key, product=product, typ=typ, issued_at=NOW,
                     expires_at=NOW + 200)
    assert merge_verified_receipts([old], [], keys, NOW - 3600) == [old]
    assert merge_verified_receipts([old], [], keys, NOW + 3) == [old]
    assert verified_badges([old], keys, NOW + 3) == []
    assert merge_verified_receipts([old], [renewal], keys, NOW + 3) == [renewal]


def test_planet_forbidden_is_distinct_from_ordinary_supporter(signer):
    private_key, keys = signer
    supporter = signed(private_key)
    contributor = signed(private_key, receipt_id='planet_receipt_1234567890123456',
                         payment_ref='planet_payment_1234567890123456',
                         product='genasis-planet-forbidden', typ='genasis-planet-forbidden+jws')
    assert verify_supporter_receipt(contributor, keys, NOW)['kind'] == 'contributor'
    assert verified_badges([supporter, contributor, contributor], keys, NOW) == [
        {'kind': 'supporter'}, {'kind': 'contributor'},
    ]
    with pytest.raises(InvalidSupporterReceipt, match='wrong issuer or product'):
        verify_supporter_receipt(signed(private_key, product='genasis-planet-forbidden'), keys, NOW)
    with pytest.raises(InvalidSupporterReceipt, match='wrong issuer or product'):
        verify_supporter_receipt(signed(private_key, typ='genasis-planet-forbidden+jws'), keys, NOW)


def test_planet_revocation_suppresses_only_its_signed_entitlement(signer):
    private_key, keys = signer
    supporter = signed(private_key)
    contributor = signed(private_key, receipt_id='planet_receipt_1234567890123456',
                         payment_ref='planet_payment_1234567890123456',
                         product='genasis-planet-forbidden', typ='genasis-planet-forbidden+jws')
    revoked = signed_revocation(private_key, receipt_id='planet_receipt_1234567890123456',
                                payment_ref='planet_payment_1234567890123456',
                                product='genasis-planet-forbidden',
                                typ='genasis-planet-forbidden-revocation+jws')
    assert verified_badges([supporter, contributor], keys, NOW, [revoked]) == [{'kind': 'supporter'}]
    with pytest.raises(InvalidSupporterReceipt, match='revoked'):
        merge_verified_receipts([supporter], [contributor], keys, NOW, [revoked])
    with pytest.raises(InvalidSupporterReceipt, match='wrong issuer or product'):
        verify_supporter_revocation(signed_revocation(private_key,
            product='genasis-supporter', typ='genasis-planet-forbidden-revocation+jws'), keys, NOW)


@pytest.mark.parametrize('change', [
    {'product': 'genasis-paid-edition'},
    {'issuer': 'elsewhere.example'},
    {'key_id': 'unknown-key'},
    {'issued_at': NOW + 301},
    {'issued_at': -1},
    {'expires_at': NOW},
    {'issued_at': NOW, 'expires_at': NOW - 1},
    {'receipt_id': 'short'},
])
def test_wrong_claims_do_not_create_badges(signer, change):
    private_key, keys = signer
    with pytest.raises(InvalidSupporterReceipt):
        verify_supporter_receipt(signed(private_key, **change), keys, NOW)


def test_tamper_and_wrong_key_do_not_create_badges(signer):
    private_key, keys = signer
    receipt = signed(private_key)
    different_key = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
    with pytest.raises(InvalidSupporterReceipt, match='signature'):
        verify_supporter_receipt(receipt, {'test-key': different_key}, NOW)
    parts = receipt.split('.')
    parts[1] = encoded({'iss': 'transcendspectrum.com', 'product': 'genasis-supporter',
                        'receipt_id': 'receipt_9999999999999999',
                        'payment_ref': 'payment_1234567890123456', 'iat': NOW})
    with pytest.raises(InvalidSupporterReceipt, match='signature'):
        verify_supporter_receipt('.'.join(parts), keys, NOW)


def test_malformed_receipt_does_not_create_badge(signer):
    _, keys = signer
    for receipt in ['', 'not.a.receipt', 'x' * 8193, 'a.b.c.d', '\ud800']:
        with pytest.raises(InvalidSupporterReceipt):
            verify_supporter_receipt(receipt, keys, NOW)


def test_malformed_persisted_receipt_does_not_break_badge_readback(signer):
    private_key, keys = signer
    good = signed(private_key)
    assert verified_badges(['\ud800', {'bad': 'value'}, good], keys, NOW) == [{'kind': 'supporter'}]


def test_signed_revocation_suppresses_badge_and_blocks_reimport(signer):
    private_key, keys = signer
    receipt = signed(private_key)
    revocation = signed_revocation(private_key)
    assert verify_supporter_revocation(revocation, keys, NOW) == {
        'receipt_id': 'receipt_1234567890123456', 'payment_ref': 'payment_1234567890123456',
    }
    assert verified_badges([receipt], keys, NOW, [revocation]) == []
    assert merge_verified_revocations([], [revocation, revocation], keys, NOW) == [revocation]
    with pytest.raises(InvalidSupporterReceipt, match='revoked'):
        merge_verified_receipts([receipt], [receipt], keys, NOW, [revocation])


def test_revocation_survives_import_order_and_reissue(signer):
    private_key, keys = signer
    revocation = signed_revocation(private_key)
    assert verified_badges([], keys, NOW, [revocation]) == []
    reissued = signed(private_key, issued_at=NOW - 100)
    with pytest.raises(InvalidSupporterReceipt, match='revoked'):
        merge_verified_receipts([], [reissued], keys, NOW, [revocation])
    other_id_same_payment = signed(private_key, receipt_id='receipt_9876543210987654')
    assert verified_badges([other_id_same_payment], keys, NOW, [revocation]) == []


def test_accepted_revocation_survives_clock_rollback_and_merge(signer):
    private_key, keys = signer
    receipt = signed(private_key, issued_at=NOW - 7200)
    revocation = signed_revocation(private_key)
    rolled_back = NOW - 3600
    assert verify_supporter_revocation(revocation, keys, rolled_back)
    assert verified_badges([receipt], keys, rolled_back, [revocation]) == []
    assert merge_verified_revocations([revocation], [revocation], keys, rolled_back) == [revocation]
    with pytest.raises(InvalidSupporterReceipt, match='revoked'):
        merge_verified_receipts([], [receipt], keys, rolled_back, [revocation])


@pytest.mark.parametrize('change', [
    {'typ': 'genasis-supporter+jws'},
    {'product': 'other-product'},
    {'issuer': 'other.example'},
    {'key_id': 'unknown-key'},
    {'revoked_at': NOW + 301},
    {'revoked_at': -1},
])
def test_invalid_revocations_do_not_suppress_badges(signer, change):
    private_key, keys = signer
    receipt = signed(private_key)
    revocation = signed_revocation(private_key, **change)
    with pytest.raises(InvalidSupporterReceipt):
        verify_supporter_revocation(revocation, keys, NOW)
    assert verified_badges([receipt], keys, NOW, [revocation]) == [{'kind': 'supporter'}]


def test_tampered_revocation_and_conflicting_identity_rejected(signer):
    private_key, keys = signer
    revocation = signed_revocation(private_key)
    parts = revocation.split('.')
    parts[1] = encoded({'iss': 'transcendspectrum.com', 'product': 'genasis-supporter',
                        'receipt_id': 'receipt_9999999999999999',
                        'payment_ref': 'payment_1234567890123456',
                        'iat': NOW, 'revoked_at': NOW - 60})
    with pytest.raises(InvalidSupporterReceipt, match='signature'):
        verify_supporter_revocation('.'.join(parts), keys, NOW)
    with pytest.raises(InvalidSupporterReceipt, match='another payment'):
        merge_verified_revocations([revocation], [signed_revocation(private_key,
            payment_ref='payment_9876543210987654')], keys, NOW)
