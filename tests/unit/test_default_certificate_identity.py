# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[2] / 'src/middlewared/middlewared/plugins/crypto_/default_certificate.py'
spec = importlib.util.spec_from_file_location('default_certificate', path)
identity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(identity)


class DefaultCertificateIdentityTests(unittest.TestCase):
    def setUp(self):
        self.cert = dict(organization='TranscendNAS', san=['DNS:localhost'], signedby=None, cert_type_existing=True)

    def test_new_and_legacy_defaults_renew(self):
        for organization in ('TranscendNAS', 'iXsystems'):
            with self.subTest(organization=organization):
                self.assertTrue(identity.is_default_certificate({**self.cert, 'organization': organization}))

    def test_customer_certificates_are_not_defaults(self):
        for change in ({'organization': 'Customer'}, {'san': ['DNS:nas.example']},
                       {'signedby': 42}, {'cert_type_existing': False}):
            with self.subTest(change=change):
                self.assertFalse(identity.is_default_certificate({**self.cert, **change}))

    def test_absent_certificate_is_not_default(self):
        self.assertFalse(identity.is_default_certificate(None))
        self.assertFalse(identity.is_default_certificate({}))


if __name__ == '__main__':
    unittest.main()
