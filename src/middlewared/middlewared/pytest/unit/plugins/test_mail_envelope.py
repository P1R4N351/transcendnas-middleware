# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

from email.mime.text import MIMEText
import unittest

from middlewared.plugins.mail_envelope import envelope_recipients


class TestEnvelopeRecipients(unittest.TestCase):
    def test_to_and_cc_are_delivered_once_in_order(self):
        message = MIMEText('Test')
        message['To'] = 'Owner <owner@example.net>, shared@example.net'
        message['Cc'] = 'Reviewer <reviewer@example.net>, shared@example.net'

        self.assertEqual(
            envelope_recipients(message),
            ['owner@example.net', 'shared@example.net', 'reviewer@example.net'],
        )

    def test_missing_cc_and_bcc_header(self):
        message = MIMEText('Test')
        message['To'] = 'owner@example.net'
        message['Bcc'] = 'private@example.net'

        self.assertEqual(envelope_recipients(message), ['owner@example.net'])


if __name__ == '__main__':
    unittest.main()
