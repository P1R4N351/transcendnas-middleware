# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
import typing

from cryptography import x509
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes, serialization

from .generate_utils import generate_builder, normalize_san
from .default_certificate import DEFAULT_ORGANIZATION
from .key_utils import generate_private_key
from .utils import DEFAULT_LIFETIME_DAYS


def generate_self_signed_certificate() -> typing.Tuple[str, str]:
    cert = generate_builder({
        'crypto_subject_name': {
            'organization_name': DEFAULT_ORGANIZATION,
            'common_name': 'localhost',
        },
        'lifetime': DEFAULT_LIFETIME_DAYS,
        'san': normalize_san(['localhost'])
    })
    key = generate_private_key({
        'serialize': False,
        'key_length': 2048,
        'type': 'RSA'
    })

    cert = cert.public_key(
        key.public_key()
    ).add_extension(
        x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), False
    ).sign(
        key, hashes.SHA256(), default_backend()
    )

    return (
        cert.public_bytes(serialization.Encoding.PEM).decode(),
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        ).decode()
    )
