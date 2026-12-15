# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import ctypes.util
import sqlite3

from datetime import UTC, datetime, timedelta

import pytest

from middlewared.utils.account.wtmpdb import WtmpDb, _microseconds


@pytest.mark.skipif(ctypes.util.find_library('wtmpdb') is None, reason='libwtmpdb is not installed')
@pytest.mark.parametrize('instant', [
    datetime(2038, 1, 19, 3, 14, 8, tzinfo=UTC),
    datetime(2040, 1, 1, 0, 0, 0, 123457, tzinfo=UTC),
])
def test_login_logout_preserve_future_timestamps(tmp_path, instant):
    database = tmp_path / 'wtmp.db'
    ledger = WtmpDb(str(database))
    row = ledger.login('probe', instant, 'ws/1', '127.0.0.1', 'genasis')
    later = instant + timedelta(minutes=1)
    ledger.logout(row, later)

    with sqlite3.connect(database) as connection:
        stored = connection.execute('SELECT Login, Logout FROM wtmp WHERE ID = ?', (row,)).fetchone()
    assert stored == (_microseconds(instant), _microseconds(later))
    history = next(record for record in ledger.read_all() if record['ID'] == str(row))
    assert (int(history['Login']), int(history['Logout'])) == stored
