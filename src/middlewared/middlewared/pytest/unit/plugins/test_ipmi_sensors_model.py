# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import pytest

from middlewared.plugins.ipmi_.sensors import IpmiSensorsService
from middlewared.pytest.unit.middleware import Middleware


@pytest.mark.parametrize('product,expects_reread', [
    ('TRUENAS-MINI-R', False),
    ('TRUENAS-MINI-3.0-XL+', False),
    ('TRUENAS-M60-HA', True),
    ('TRUENAS-X20-HA', False),
])
def test_psu_sensor_reread_is_only_for_m_series_ha(monkeypatch, product, expects_reread):
    middleware = Middleware()
    middleware['ipmi.is_loaded'] = lambda: True
    middleware['system.dmidecode_info'] = lambda: {'system-product-name': product}
    sensor = '1,PSU,Power Supply,Nominal,100,W,0,0,0,0,0,0,no presence detected'
    monkeypatch.setattr('middlewared.plugins.ipmi_.sensors.get_sensors_data', lambda: [sensor])

    sensors, reread = IpmiSensorsService(middleware).query_impl()

    assert len(sensors) == 1
    assert (reread is not None) is expects_reread
