# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=GPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

from unittest.mock import Mock

from middlewared.api.v25_04_2.webui_main_dashboard import SysInfoEntry
from middlewared.plugins.webui import main_dashboard


def dashboard_service(monkeypatch, supporter_status):
    monkeypatch.setattr(main_dashboard, 'sw_info', lambda: {'version': '26.2.0', 'codename': 'Golden Gate'})
    responses = {
        'system.dmidecode_info': {'system-product-name': 'Generic', 'system-serial-number': 'TEST'},
        'datastore.query': [{'gc_hostname': 'test', 'gc_hostname_b': 'test-b'}],
        'failover.node': 'MANUAL',
        'system.license': None,
        'supporter.status': supporter_status,
    }
    middleware = Mock()

    def call_sync(name, *args):
        value = responses[name]
        if isinstance(value, Exception):
            raise value
        return value

    middleware.call_sync.side_effect = call_sync
    service = object.__new__(main_dashboard.WebUIMainDashboardService)
    service.middleware = middleware
    service.logger = Mock()
    return service


def test_dashboard_includes_verified_supporter_status(monkeypatch):
    service = dashboard_service(monkeypatch, {'badges': [{'kind': 'supporter'}, {'kind': 'contributor'}]})

    info = service.sys_info_impl()

    assert info['supporter_status'] == {'badges': [{'kind': 'supporter'}, {'kind': 'contributor'}]}
    assert SysInfoEntry.model_validate(info).supporter_status.badges[0].kind == 'supporter'
    assert SysInfoEntry.model_validate(info).supporter_status.badges[1].kind == 'contributor'


def test_dashboard_survives_unavailable_supporter_status(monkeypatch):
    service = dashboard_service(monkeypatch, RuntimeError('supporter state unavailable'))

    info = service.sys_info_impl()

    assert info['supporter_status'] == {'badges': []}
    assert SysInfoEntry.model_validate(info).supporter_status.badges == []
    service.logger.warning.assert_called_once()
