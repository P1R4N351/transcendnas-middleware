# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import asyncio
from importlib import import_module
from types import SimpleNamespace

from middlewared.plugins.failover_.event import FailoverEventsService
from middlewared.plugins.service_.services.pseudo.misc import NVMETargetService

NVMetGlobalService = import_module('middlewared.plugins.nvmet.global').NVMetGlobalService


class Middleware:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    async def call(self, method, *args):
        self.calls.append((method, args))
        return self.responses.get(method)


def test_promotion_starts_target_if_standby_unloaded_kernel_modules():
    for running, expected in ((False, 'nvmet.global.start'), (True, 'etc.generate')):
        middleware = Middleware({'nvmet.global.running': running})
        service = SimpleNamespace(middleware=middleware, name='nvmet')
        asyncio.run(NVMETargetService.become_active(service))
        assert middleware.calls[-1][0] == expected


def test_ready_starts_ana_standby_but_not_plain_ha_standby():
    for ana, should_start in ((False, False), (True, True)):
        middleware = Middleware({
            'service.query': {'enable': True, 'state': 'STOPPED'},
            'failover.licensed': True,
        })

        async def ana_active():
            return ana

        service = SimpleNamespace(middleware=middleware, ana_active=ana_active)
        asyncio.run(NVMetGlobalService.system_ready(service))
        assert any(method == 'nvmet.global.start' for method, _ in middleware.calls) == should_start


def test_rdma_setting_is_not_hidden_by_product_edition():
    for enabled in (False, True):
        middleware = Middleware({'nvmet.global.config': {'rdma': enabled}})
        service = SimpleNamespace(middleware=middleware)
        assert asyncio.run(NVMetGlobalService.rdma_enabled(service)) is enabled
        assert [method for method, _ in middleware.calls] == ['nvmet.global.config']


def test_backup_quiesces_target_before_pool_export():
    for ana, status, expected in (
        (False, 'BACKUP', 'service.stop'),
        (True, 'BACKUP', 'etc.generate'),
        (True, 'MASTER', 'service.stop'),
    ):
        calls = []

        def run_call(method, *args):
            calls.append((method, args))
            return {
                'nvmet.global.running': True,
                'nvmet.global.ana_active': ana,
                'failover.status': status,
            }.get(method)

        service = SimpleNamespace(run_call=run_call, HA_PROPAGATE={'ha_propagate': False})
        FailoverEventsService.quiesce_nvmet_for_backup(service)
        assert calls[-1][0] == expected


def test_backup_stops_target_if_ana_render_fails():
    calls = []

    def run_call(method, *args):
        calls.append(method)
        if method == 'nvmet.global.running' or method == 'nvmet.global.ana_active':
            return True
        if method == 'failover.status':
            return 'BACKUP'
        if method == 'etc.generate':
            raise RuntimeError('synthetic render failure')

    service = SimpleNamespace(run_call=run_call, HA_PROPAGATE={'ha_propagate': False})
    FailoverEventsService.quiesce_nvmet_for_backup(service)
    assert calls[-2:] == ['etc.generate', 'service.stop']
