# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
"""Single-controller compatibility surface; no peer or failover implementation."""

from middlewared.schema import accepts, Bool, Str, returns
from middlewared.service import CallError, Service, no_authz_required, private
import middlewared.sqlalchemy as sa


class FailoverSettingsModel(sa.Model):
    """Retain installed failover settings across an appliance upgrade."""

    __tablename__ = 'system_failover'

    id = sa.Column(sa.Integer(), primary_key=True)
    disabled = sa.Column(sa.Boolean(), default=False)
    master_node = sa.Column(sa.String(1))
    timeout = sa.Column(sa.Integer(), default=0)


class FailoverService(Service):
    class Config:
        cli_private = True
        role_prefix = 'FAILOVER'

    @no_authz_required
    @accepts()
    @returns(Bool())
    def licensed(self):
        return False

    @accepts(roles=['FAILOVER_READ'])
    @returns(Str())
    def hardware(self):
        return 'MANUAL'

    @accepts(roles=['FAILOVER_READ'])
    @returns(Str())
    def node(self):
        return 'MANUAL'

    @accepts(roles=['FAILOVER_READ'])
    @returns(Str())
    def status(self):
        return 'SINGLE'

    @accepts(roles=['FAILOVER_READ'])
    def config(self):
        return {'id': 1, 'disabled': True, 'timeout': 0, 'master': False}

    @accepts(roles=['FAILOVER_READ'])
    @returns(Bool())
    def in_progress(self):
        return False

    @private
    def remote_connected(self):
        return False

    @private
    def is_single_master_node(self):
        return True

    @private
    def remote_ip(self):
        return None

    @private
    def call_remote(self, *args, **kwargs):
        raise CallError('No peer controller is available in this build')

    @private
    def sync_to_peer(self, *args, **kwargs):
        return None

    @private
    def status_refresh(self):
        return 'SINGLE'

    @private
    def internal_interfaces(self):
        return []

    @private
    def get_ips(self, *args, **kwargs):
        return []

    @private
    def upgrade_version(self):
        return None

    @private
    def ha_mode(self):
        return 'MANUAL', 'MANUAL'

    @private
    def remote_on_connect(self, callback):
        return None


async def setup(middleware):
    """No peer startup is required for a single-controller appliance."""
