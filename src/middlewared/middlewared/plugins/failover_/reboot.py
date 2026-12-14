# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis

"""Track peer reboot requirements and coordinate an HA peer reboot."""

import asyncio
from dataclasses import asdict, dataclass
import errno
import time

from middlewared.api import api_method
from middlewared.api.current import (
    FailoverRebootInfoArgs, FailoverRebootInfoResult,
    FailoverRebootOtherNodeArgs, FailoverRebootOtherNodeResult,
)
from middlewared.plugins.update import SYSTEM_UPGRADE_REBOOT_REASON
from middlewared.service import CallError, job, private, Service


@dataclass
class RemoteRebootReason:
    boot_id: str | None
    reason: str


class FailoverRebootService(Service):
    class Config:
        cli_namespace = 'system.failover.reboot'
        namespace = 'failover.reboot'

    remote_reboot_reasons_key: str
    remote_reboot_reasons: dict[str, RemoteRebootReason]

    async def _peer(self, method, args=None, **options):
        return await self.middleware.call(
            'failover.call_remote', method, args or [], options,
        )

    @private
    async def add_remote_reason(self, code: str, reason: str):
        try:
            boot_id = await self._peer(
                'system.boot_id', raise_connect_error=False, timeout=2, connect_timeout=2,
            )
        except Exception:
            self.logger.warning('Unable to bind peer reboot reason to boot ID', exc_info=True)
            boot_id = None
        self.remote_reboot_reasons[code] = RemoteRebootReason(boot_id, reason)
        await self.persist_remote_reboot_reasons()
        await self.send_event()

    @api_method(FailoverRebootInfoArgs, FailoverRebootInfoResult, roles=['FAILOVER_READ'])
    async def info(self):
        try:
            peer = await self._peer(
                'system.reboot.info', raise_connect_error=False, timeout=2, connect_timeout=2,
            )
        except Exception:
            self.logger.warning('Unable to query peer reboot state', exc_info=True)
            peer = None

        changed = False
        if peer is not None:
            peer = dict(peer)
            peer['reboot_required_reasons'] = list(peer['reboot_required_reasons'])
            peer_boot = peer['boot_id']
            for code, entry in list(self.remote_reboot_reasons.items()):
                if entry.boot_id is None:
                    entry.boot_id = peer_boot
                    changed = True
                if entry.boot_id == peer_boot:
                    peer['reboot_required_reasons'].append({'code': code, 'reason': entry.reason})
                else:
                    del self.remote_reboot_reasons[code]
                    changed = True
        result = {
            'this_node': await self.middleware.call('system.reboot.info'),
            'other_node': peer,
        }
        if changed:
            await self.persist_remote_reboot_reasons()
            await self.send_event(result)
        return result

    @api_method(FailoverRebootOtherNodeArgs, FailoverRebootOtherNodeResult, roles=['FULL_ADMIN'])
    @job(lock='reboot_standby')
    async def other_node(self, job):
        if not await self.middleware.call('failover.licensed'):
            return
        job.set_progress(0, 'Checking peer boot environment')
        active_be = (await self.middleware.call(
            'boot.environment.query', [['active', '=', True]], {'get': True},
        ))['id']
        environment_changed = await self._ensure_remote_be(active_be)
        before_boot = await self._peer('system.boot_id')
        job.set_progress(5, 'Rebooting peer controller')
        if environment_changed:
            await self._peer(
                'system.reboot', [SYSTEM_UPGRADE_REBOOT_REASON, {'delay': 5}],
                job=True, job_return=True,
            )
        else:
            await self._peer(
                'failover.become_passive', raise_connect_error=False, timeout=20,
            )

        job.set_progress(30, 'Waiting for peer to disconnect')
        offline = False
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            try:
                await self._peer('core.ping', timeout=5)
            except CallError:
                offline = True
                break
            await asyncio.sleep(5)
        if not offline:
            raise CallError('Peer did not go offline', errno.ETIMEDOUT)

        job.set_progress(60, 'Waiting for peer to return')
        if not await self.middleware.call('failover.upgrade_waitstandby'):
            raise CallError('Peer did not return ready', errno.ETIMEDOUT)
        if await self._peer('system.boot_id') == before_boot:
            raise CallError('Peer boot ID did not change')
        job.set_progress(100, 'Peer rebooted')

    async def _ensure_remote_be(self, id_: str):
        remote = await self._peer(
            'boot.environment.query', [[['active', '=', True]], {'get': True}],
        )
        if remote['id'] == id_:
            return False
        await self._peer('boot.environment.activate', [id_])
        return True

    @private
    async def send_event(self, info=None):
        if info is None:
            info = await self.info()
        self.middleware.send_event('failover.reboot.info', 'CHANGED', id=None, fields=info)

    @private
    async def load_remote_reboot_reasons(self):
        node = await self.middleware.call('failover.node')
        self.remote_reboot_reasons_key = f'remote_reboot_reasons_{node}'
        stored = await self.middleware.call('keyvalue.get', self.remote_reboot_reasons_key, {})
        self.remote_reboot_reasons = {
            code: RemoteRebootReason(**value) for code, value in stored.items()
        }

    @private
    async def persist_remote_reboot_reasons(self):
        await self.middleware.call('keyvalue.set', self.remote_reboot_reasons_key, {
            code: asdict(value) for code, value in self.remote_reboot_reasons.items()
        })

    @private
    async def discard_unbound_remote_reboot_reasons(self):
        for code, value in list(self.remote_reboot_reasons.items()):
            if value.boot_id is None:
                del self.remote_reboot_reasons[code]


async def system_reboot_info_handler(middleware, *args, **kwargs):
    middleware.create_task(middleware.call('failover.reboot.send_event'))


def remote_reboot_info(middleware, *args, **kwargs):
    asyncio.run_coroutine_threadsafe(middleware.call('failover.reboot.send_event'), loop=middleware.loop)


async def setup(middleware):
    await middleware.call('failover.reboot.load_remote_reboot_reasons')
    middleware.event_register('failover.reboot.info', 'Sent when a system reboot is required.', roles=['FAILOVER_READ'])
    middleware.event_subscribe('system.reboot.info', system_reboot_info_handler)
    await middleware.call('failover.remote_on_connect', remote_reboot_info)
    await middleware.call('failover.remote_subscribe', 'system.reboot.info', remote_reboot_info)
