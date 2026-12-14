# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""The peer alert needs a full outage window and one stable incident ID."""

import importlib.util
import types
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch


class UnavailableException(Exception):
    pass


class Alert:
    def __init__(self, alert_class, args):
        self.alert_class = alert_class
        self.args = args


class AlertSource:
    def __init__(self, middleware):
        self.middleware = middleware


def load_source():
    alert_base = types.ModuleType('middlewared.alert.base')
    for name, value in {
        'Alert': Alert, 'AlertCategory': types.SimpleNamespace(HA='HA'),
        'AlertClass': type('AlertClass', (), {}), 'AlertLevel': types.SimpleNamespace(CRITICAL='CRITICAL'),
        'AlertSource': AlertSource, 'UnavailableException': UnavailableException,
    }.items():
        setattr(alert_base, name, value)
    utils = types.ModuleType('middlewared.utils')
    utils.ProductType = types.SimpleNamespace(ENTERPRISE='ENTERPRISE')
    source_path = Path(__file__).resolve().parents[4] / 'alert/source/failover_remote_inaccessible.py'
    spec = importlib.util.spec_from_file_location('peer_alert_under_test', source_path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict('sys.modules', {'middlewared.alert.base': alert_base, 'middlewared.utils': utils,
                                    'peer_alert_under_test': module}):
        spec.loader.exec_module(module)
    return module


class TestPeerOutage(IsolatedAsyncioTestCase):
    async def test_alert_waits_for_continuous_failure_and_resets_on_recovery(self):
        module = load_source()
        clock = [0.0]
        reachable = [False]

        class Middleware:
            async def call(self, *args):
                assert args == ('failover.call_remote', 'core.ping', [], {'timeout': 2})
                if not reachable[0]:
                    raise TimeoutError('peer unreachable')

        source = module.FailoverRemoteSystemInaccessibleAlertSource(Middleware())
        with (patch.object(module, 'time', types.SimpleNamespace(monotonic=lambda: clock[0])),
              patch.object(module, 'uuid', types.SimpleNamespace(uuid4=lambda: types.SimpleNamespace(hex='case-id')))):
            with self.assertRaises(UnavailableException):
                await source.check()
            clock[0] = module.PEER_OUTAGE_GRACE_SECONDS - 1
            with self.assertRaises(UnavailableException):
                await source.check()
            clock[0] += 1
            self.assertEqual((await source.check())[0].args, ['case-id'])
            clock[0] += 10
            self.assertEqual((await source.check())[0].args, ['case-id'])

            reachable[0] = True
            self.assertEqual(await source.check(), [])
            reachable[0] = False
            clock[0] += 1
            with self.assertRaises(UnavailableException):
                await source.check()
            clock[0] += module.PEER_OUTAGE_GRACE_SECONDS
            self.assertEqual((await source.check())[0].args, ['case-id'])

