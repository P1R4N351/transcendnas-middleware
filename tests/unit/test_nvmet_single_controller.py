# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import asyncio
from importlib import import_module
from types import SimpleNamespace

NVMetGlobalService = import_module('middlewared.plugins.nvmet.global').NVMetGlobalService


class Middleware:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    async def call(self, method, *args):
        self.calls.append((method, args))
        return self.responses.get(method)


def test_single_controller_ready_starts_enabled_target():
    for enabled, state, should_start in (
        (False, 'STOPPED', False),
        (True, 'RUNNING', False),
        (True, 'STOPPED', True),
    ):
        middleware = Middleware({
            'service.query': {'enable': enabled, 'state': state},
            'failover.licensed': False,
        })

        async def ana_active():
            return False

        service = SimpleNamespace(middleware=middleware, ana_active=ana_active)
        asyncio.run(NVMetGlobalService.system_ready(service))
        assert any(method == 'nvmet.global.start' for method, _ in middleware.calls) == should_start


def test_rdma_setting_is_not_hidden_by_product_edition():
    for enabled in (False, True):
        middleware = Middleware({'nvmet.global.config': {'rdma': enabled}})
        service = SimpleNamespace(middleware=middleware)
        assert asyncio.run(NVMetGlobalService.rdma_enabled(service)) is enabled
        assert [method for method, _ in middleware.calls] == ['nvmet.global.config']
