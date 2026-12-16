# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import asyncio

from middlewared.alert.source.memory_ecc_health import (
    MemorySizeMismatchAlertClass,
    MemorySizeMismatchAlertSource,
    evaluate_peer_memory,
)


GIB = 1024 ** 3


def test_peer_memory_tolerates_small_firmware_reservations():
    assert evaluate_peer_memory(100 * GIB, 98 * GIB) == []
    assert evaluate_peer_memory(None, 100 * GIB) == []


def test_peer_memory_alerts_when_controller_sizes_differ():
    alerts = evaluate_peer_memory(100 * GIB, 97 * GIB)
    assert len(alerts) == 1
    assert alerts[0].klass is MemorySizeMismatchAlertClass


def test_peer_memory_check_uses_ha_hardware_and_active_node_only():
    class Middleware:
        def __init__(self, licensed=True, remote_failure=False):
            self.licensed = licensed
            self.remote_failure = remote_failure
            self.calls = []

        async def call(self, method, *args):
            self.calls.append(method)
            if method == 'failover.licensed':
                return self.licensed
            if method == 'system.mem_info':
                return {'physmem_size': 100 * GIB}
            if method == 'failover.call_remote':
                if self.remote_failure:
                    raise ConnectionError('peer unavailable')
                return {'physmem_size': 97 * GIB}
            raise AssertionError(method)

    assert MemorySizeMismatchAlertSource.run_on_backup_node is False
    unavailable = Middleware(licensed=False)
    assert asyncio.run(MemorySizeMismatchAlertSource(unavailable).check()) == []
    assert unavailable.calls == ['failover.licensed']

    available = Middleware()
    assert len(asyncio.run(MemorySizeMismatchAlertSource(available).check())) == 1

    disconnected = Middleware(remote_failure=True)
    assert asyncio.run(MemorySizeMismatchAlertSource(disconnected).check()) == []
