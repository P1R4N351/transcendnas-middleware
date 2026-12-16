# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
from subprocess import run

from middlewared.api import api_method
from middlewared.api.current import (
    SystemSecurityFipsAvailableArgs, SystemSecurityFipsAvailableResult,
    SystemSecurityFipsEnabledArgs, SystemSecurityFipsEnabledResult,
)
from middlewared.service import CallError, Service


class SystemSecurityInfoService(Service):

    class Config:
        namespace = 'system.security.info'
        cli_namespace = 'system.security.info'

    @api_method(
        SystemSecurityFipsAvailableArgs, SystemSecurityFipsAvailableResult,
        roles=['SYSTEM_SECURITY_READ']
    )
    def fips_available(self):
        """Return whether the installed OpenSSL FIPS provider can be loaded."""
        cp = run(['openssl', 'list', '-providers', '-provider', 'fips'], capture_output=True)
        return cp.returncode == 0 and b'OpenSSL FIPS Provider' in cp.stdout

    @api_method(
        SystemSecurityFipsEnabledArgs, SystemSecurityFipsEnabledResult,
        roles=['SYSTEM_SECURITY_READ']
    )
    def fips_enabled(self):
        """Returns a boolean identifying whether FIPS mode has been enabled on this system"""
        cp = run(['openssl', 'list', '-providers'], capture_output=True)
        if cp.returncode:
            raise CallError(f'Failed to determine if fips is enabled: {cp.stderr.decode()}')

        return b'OpenSSL FIPS Provider' in cp.stdout
