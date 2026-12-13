# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""
Remove CA plugin

Revision ID: 9a5b103ec2e4
Revises: cf1f98f4c3b1
Create Date: 2025-03-17 16:41:53.749089+00:00

"""
import datetime
import dateutil
import dateutil.parser
import re
from OpenSSL import crypto

from alembic import op
import sqlalchemy as sa


revision = '9a5b103ec2e4'
down_revision = 'cf1f98f4c3b1'
branch_labels = None
depends_on = None

'''
Okay so what we would like to do here is essentially are the following steps:

1. Update certificate attr for both certs/cas to include complete chain
2. While doing (1), make sure we adjust cert types of certs too to existing certs only
3. Copy over CAs to certs table
4. Drop cert_signedby_id from both tables and revoked date column from cert table
5. Update usages of CA foreign key to certs table
6. Drop CA table
'''

CA_TYPE_EXISTING = 0x01
CA_TYPE_INTERNAL = 0x02
CA_TYPE_INTERMEDIATE = 0x04
CERT_TYPE_EXISTING = 0x08
CERT_TYPE_INTERNAL = 0x10
CERT_TYPE_CSR = 0x20
IPA_CA_CERT_NAME = 'IPA_DOMAIN_CACERT'
RE_CERTIFICATE = re.compile(r"(-{5}BEGIN[\s\w]+-{5}[^-]+-{5}END[\s\w]+-{5})+", re.M | re.S)
UPGRADE_CA_PREFIX = 'MIGRATED_CA_'


def get_cert_name(ca_name: str, certs: dict) -> str:
    ca_name = f'{UPGRADE_CA_PREFIX}{ca_name}'
    suffix = 2
    while ca_name in certs:
        ca_name = f'{UPGRADE_CA_PREFIX}{ca_name}_{suffix}'

    return ca_name


def cert_issuer(cert: dict, cas: dict[str, dict]) -> str | dict | None:
    issuer = None
    if cert['cert_type'] in (CA_TYPE_EXISTING, CERT_TYPE_EXISTING):
        issuer = 'external'
    elif cert['cert_type'] == CA_TYPE_INTERNAL:
        issuer = 'self-signed'
    elif cert['cert_type'] in (CERT_TYPE_INTERNAL, CA_TYPE_INTERMEDIATE):
        issuer = cas[cert['cert_signedby_id']]
    elif cert['cert_type'] == CERT_TYPE_CSR:
        issuer = 'external - signature pending'
    return issuer


def parse_cert_date_string(date_value: str) -> str:
    t1 = dateutil.parser.parse(date_value)
    t2 = t1.astimezone(dateutil.tz.tzlocal())
    return t2.ctime()


def load_certificate(certificate: str) -> bool:
    """
    Just load certificate to ensure it is valid and there is nothing amiss when we build
    cert chains
    """
    try:
        cert = crypto.load_certificate(crypto.FILETYPE_PEM, certificate)
        parse_cert_date_string(cert.get_notBefore())
        parse_cert_date_string(cert.get_notAfter())
        datetime.datetime.now() > datetime.datetime.strptime(
            parse_cert_date_string(cert.get_notAfter()), '%a %b %d %H:%M:%S %Y'
        )
    except (crypto.Error, OverflowError):
        # Overflow error is raised when the certificate has a lifetime which will never expire
        # and we don't support such certificates
        return False
    else:
        return True


def get_chain_list(cert: dict, cas: dict[str, dict]) -> list[str]:
    identified_certs = []
    cert['cert_issuer'] = cert_issuer(cert, cas)
    if len(RE_CERTIFICATE.findall(cert['cert_certificate'] or '')) > 1:
        identified_certs = RE_CERTIFICATE.findall(cert['cert_certificate'])
    elif cert['cert_type'] != CERT_TYPE_CSR:
        identified_certs = [cert['cert_certificate']]
        signing_CA = cert['cert_issuer']
        while signing_CA not in ['external', 'self-signed', 'external - signature pending', None]:
            identified_certs.append(signing_CA['cert_certificate'])
            signing_CA['cert_issuer'] = cert_issuer(signing_CA, cas)
            signing_CA = signing_CA['cert_issuer']

    cert_chain = []
    for c in identified_certs:
        if c and load_certificate(c):
            cert_chain.append(c)
        else:
            break

    return cert_chain


def upgrade():
    # Golden Gate retains the pre-25.10 configuration and management surface.
    pass


def downgrade():
    pass
