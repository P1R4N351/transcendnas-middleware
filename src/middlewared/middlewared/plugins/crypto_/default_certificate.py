# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
"""Identity of appliance-generated localhost certificates, including upgrades."""

DEFAULT_ORGANIZATION = 'TranscendNAS'
LEGACY_DEFAULT_ORGANIZATION = 'iXsystems'


def is_default_certificate(cert):
    return bool(cert and (
        cert.get('organization') in (DEFAULT_ORGANIZATION, LEGACY_DEFAULT_ORGANIZATION)
        and cert.get('san') == ['DNS:localhost']
        and cert.get('signedby') is None
        and cert.get('cert_type_existing') is True
    ))
