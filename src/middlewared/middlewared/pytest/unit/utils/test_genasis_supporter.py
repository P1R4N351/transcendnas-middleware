# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=GPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import base64
import json

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from middlewared.utils.genasis_supporter import (
    InvalidSupporterReceipt, merge_verified_receipts, verified_badges, verify_supporter_receipt,
)


NOW = 1797280000


def encoded(value):
    return base64.urlsafe_b64encode(json.dumps(value, separators=(',', ':')).encode()).rstrip(b'=').decode()


def signed(private_key, *, receipt_id='receipt_1234567890123456', payment_ref='payment_1234567890123456',
           product='genasis-supporter', issuer='transcendspectrum.com', issued_at=NOW, key_id='test-key',
           expires_at=None):
    header = encoded({'alg': 'EdDSA', 'kid': key_id, 'typ': 'genasis-supporter+jws'})
    claims = {'iss': issuer, 'product': product, 'receipt_id': receipt_id,
              'payment_ref': payment_ref, 'iat': issued_at}
    if expires_at is not None:
        claims['exp'] = expires_at
    payload = encoded(claims)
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
