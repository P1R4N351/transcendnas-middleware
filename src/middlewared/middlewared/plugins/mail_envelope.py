# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

from email.utils import getaddresses


def envelope_recipients(message):
    """Return unique To and Cc addresses for SMTP envelope delivery."""
    recipients = []
    for _, address in getaddresses(message.get_all('To', []) + message.get_all('Cc', [])):
        if address and address not in recipients:
            recipients.append(address)
    return recipients
