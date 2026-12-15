# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import logging

from certbot import errors
from certbot.plugins import dns_common
from lexicon.client import Client
from lexicon.config import ConfigResolver
from requests.exceptions import HTTPError, RequestException

from middlewared.api.current import OVHSchemaArgs

from .base import Authenticator


logger = logging.getLogger(__name__)


class OVHAuthenticator(Authenticator):

    NAME = 'OVH'
    PROPAGATION_DELAY = 60
    SCHEMA_MODEL = OVHSchemaArgs

    def initialize_credentials(self):
        self.application_key = self.attributes.get('application_key')
        self.application_secret = self.attributes.get('application_secret')
        self.consumer_key = self.attributes.get('consumer_key')
        self.endpoint = self.attributes.get('endpoint')

    @staticmethod
    async def validate_credentials(middleware, data):
        return data

    def _perform(self, domain, validation_name, validation_content):
        resolved_domain = self._resolve_domain(domain)
        try:
            with Client(self._lexicon_config(resolved_domain)) as client:
                client.create_record(rtype='TXT', name=validation_name, content=validation_content)
        except RequestException as e:
            raise errors.PluginError(f'Error adding TXT record: {e}') from e

    def _lexicon_config(self, domain):
        return ConfigResolver().with_dict({
            'domain': domain,
            'delegated': domain,
            'provider_name': 'ovh',
            'ttl': 600,
            'ovh': {
                'auth_entrypoint': self.endpoint,
                'auth_application_key': self.application_key,
                'auth_application_secret': self.application_secret,
                'auth_consumer_key': self.consumer_key,
            },
        }).with_env()

    def _resolve_domain(self, domain):
        guesses = dns_common.base_domain_name_guesses(domain)
        for candidate in guesses:
            try:
                with Client(self._lexicon_config(candidate)):
                    return candidate
            except HTTPError as e:
                hint = ''
                if str(e).startswith('400 Client Error:'):
                    hint = ' Is your Application Secret value correct?'
                elif str(e).startswith('403 Client Error:'):
                    hint = ' Are your Application Key and Consumer Key values correct?'
                raise errors.PluginError(f'Error determining zone identifier for {candidate}: {e}.{hint}') from e
            except Exception as e:
                if candidate in str(e) and str(e).endswith('not found'):
                    continue
                raise errors.PluginError(f'Unexpected error determining zone identifier for {candidate}: {e}') from e
        raise errors.PluginError(f'Unable to determine zone identifier for {domain} using zone names: {guesses}')

    def _cleanup(self, domain, validation_name, validation_content):
        try:
            resolved_domain = self._resolve_domain(domain)
        except errors.PluginError:
            logger.debug('Unable to determine OVH zone during cleanup for %r', domain, exc_info=True)
            return

        try:
            with Client(self._lexicon_config(resolved_domain)) as client:
                client.delete_record(rtype='TXT', name=validation_name, content=validation_content)
        except RequestException:
            logger.debug('Error deleting OVH TXT record for %r', domain, exc_info=True)
