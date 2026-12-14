# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import configparser

from middlewared.plugins.cloud_sync import rclone_config_section


def test_config_value_cannot_add_another_setting():
    section = rclone_config_section('remote', {'token': 'abc\nadmin = true', 'enabled': True})
    parser = configparser.ConfigParser()
    parser.read_string(section)
    assert dict(parser['remote']) == {'token': 'abcadmin = true', 'enabled': 'true'}


def test_config_special_prefix_is_preserved():
    section = rclone_config_section('remote', {'token': ' `abc ', 'padded': ' value '})
    assert 'token = """`abc"""\n' in section
    assert 'padded = value\n' in section
