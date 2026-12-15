# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Year-2038-safe middleware login history using Debian's libwtmpdb.

Active sessions and PAM login limits use the bounded legacy utmp marker in
utmp.py. This database retains the actual login and logout timestamps.
"""

import ctypes

from datetime import datetime, UTC


DEFAULT_DATABASE = '/var/lib/wtmpdb/wtmp.db'
USER_PROCESS = 3  # libwtmpdb's USER_PROCESS; not glibc's utmp value.


def _microseconds(when: datetime) -> int:
    if when.tzinfo is None:
        raise ValueError('Login timestamp must have a timezone')
    elapsed = when.astimezone(UTC) - datetime(1970, 1, 1, tzinfo=UTC)
    value = (elapsed.days * 86_400 + elapsed.seconds) * 1_000_000 + elapsed.microseconds
    if value < 0 or value > (2 ** 64 - 1):
        raise ValueError('Login timestamp is outside libwtmpdb range')
    return value


class WtmpDb:
    def __init__(self, database: str = DEFAULT_DATABASE, library: str = 'libwtmpdb.so.0'):
        self.database = database.encode()
        self.lib = ctypes.CDLL(library)
        self.lib.wtmpdb_login.argtypes = [
            ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint64,
            ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_char_p),
        ]
        self.lib.wtmpdb_login.restype = ctypes.c_int64
        self.lib.wtmpdb_logout.argtypes = [
            ctypes.c_char_p, ctypes.c_int64, ctypes.c_uint64, ctypes.POINTER(ctypes.c_char_p),
        ]
        self.lib.wtmpdb_logout.restype = ctypes.c_int
        self._read_callback = ctypes.CFUNCTYPE(
            ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
            ctypes.POINTER(ctypes.c_char_p), ctypes.POINTER(ctypes.c_char_p),
        )
        self.lib.wtmpdb_read_all.argtypes = [
            ctypes.c_char_p, self._read_callback, ctypes.POINTER(ctypes.c_char_p),
        ]
        self.lib.wtmpdb_read_all.restype = ctypes.c_int

    def login(self, user: str, when: datetime, tty: str, remote_host: str, service: str) -> int:
        row = self.lib.wtmpdb_login(
            self.database, USER_PROCESS, user.encode(), _microseconds(when),
            tty.encode(), remote_host.encode(), service.encode(), None,
        )
        if row < 1:
            raise OSError('libwtmpdb failed to record login')
        return row

    def logout(self, row: int, when: datetime) -> None:
        if self.lib.wtmpdb_logout(self.database, row, _microseconds(when), None) != 0:
            raise OSError('libwtmpdb failed to record logout')

    def read_all(self) -> list[dict[str, str | None]]:
        rows = []
        callback_errors = []

        @self._read_callback
        def collect(_context, count, values, columns):
            try:
                rows.append({
                    columns[i].decode(): values[i].decode() if values[i] is not None else None
                    for i in range(count)
                })
            except Exception as exc:
                callback_errors.append(exc)
                return 1
            return 0

        result = self.lib.wtmpdb_read_all(self.database, collect, None)
        if callback_errors:
            raise callback_errors[0]
        if result != 0:
            raise OSError('libwtmpdb failed to read login history')
        return rows
