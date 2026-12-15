# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

from sqlalchemy import Column, Integer, MetaData, String, Table

from middlewared.plugins.audit.backend import AuditBackendService


def test_serialize_results_accepts_tuple_rows_and_preserves_column_positions():
    table = Table('audit', MetaData(), Column('id', Integer), Column('username', String))
    rows = [(42, 'admin')]

    assert AuditBackendService.serialize_results(None, rows, table, None) == [
        {'id': 42, 'username': 'admin'},
    ]
    assert AuditBackendService.serialize_results(None, rows, table, ['username']) == [
        {'username': 'admin'},
    ]
