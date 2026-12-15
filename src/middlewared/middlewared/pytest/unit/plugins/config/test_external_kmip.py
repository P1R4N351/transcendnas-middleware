# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
"""Config restore must reject external-only keys before replacing the database."""

import ast
import contextlib
from pathlib import Path
import sqlite3
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[4] / 'plugins/config.py'
NODE = next(node for node in ast.parse(SOURCE.read_text()).body
            if isinstance(node, ast.FunctionDef) and node.name == 'ensure_no_external_only_kmip_keys')


class ExternalKmipUploadTests(unittest.TestCase):
    def test_rejects_external_only_dataset_key(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'uploaded.db'
            with contextlib.closing(sqlite3.connect(db)) as conn:
                conn.execute('CREATE TABLE storage_encrypteddataset (kmip_uid TEXT, encryption_key TEXT)')
                conn.execute('INSERT INTO storage_encrypteddataset VALUES (?, ?)', ('external', None))
                conn.commit()
            class CallError(Exception):
                pass
            namespace = dict(contextlib=contextlib, sqlite3=sqlite3, pathlib=__import__('pathlib'),
                             CallError=CallError)
            exec(compile(ast.Module(body=[NODE], type_ignores=[]), str(SOURCE), 'exec'), namespace)
            check = namespace['ensure_no_external_only_kmip_keys']
            with self.assertRaisesRegex(CallError, 'external KMIP'):
                check(db)
            with contextlib.closing(sqlite3.connect(db)) as conn:
                conn.execute('UPDATE storage_encrypteddataset SET encryption_key = ?', ('local',))
                conn.commit()
            check(db)


if __name__ == '__main__':
    unittest.main()
