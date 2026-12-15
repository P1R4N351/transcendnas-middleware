# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Exercise the actual download method without loading the appliance runtime."""

import ast
import hashlib
import itertools
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest


SOURCE = Path(__file__).resolve().parents[4] / 'plugins/update_/download.py'


def download_method(requests):
    source = ast.parse(SOURCE.read_text())
    service = next(node for node in source.body if isinstance(node, ast.ClassDef) and node.name == 'UpdateService')
    method = next(node for node in service.body if isinstance(node, ast.FunctionDef) and node.name == 'download_impl_scale')
    method.decorator_list = []
    filesystem = SimpleNamespace(**{name: getattr(os, name) for name in ('path', 'unlink')})
    filesystem.statvfs = lambda path: SimpleNamespace(f_bavail=1000000, f_frsize=4096)
    namespace = {
        'errno': __import__('errno'), 'hashlib': hashlib, 'itertools': itertools,
        'os': filesystem, 're': re, 'time': time, 'requests': requests,
        'CallError': RuntimeError, 'DOWNLOAD_UPDATE_FILE': 'update.sqsh',
        'scale_update_server': lambda: 'https://feed.example', 'format_size': str,
    }
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(SOURCE), 'exec'), namespace)
    return namespace['download_impl_scale']


class Response:
    def __init__(self, data, status=200, content_range=None):
        self.data = data
        self.status_code = status
        self.headers = {'Content-Length': str(len(data))}
        if content_range is not None:
            self.headers['Content-Range'] = content_range

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield self.data


class DownloadIntegrityTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.location = Path(self.temp.name)
        self.image = b'complete update image'
        self.info = {
            'status': 'AVAILABLE', 'filename': 'genasis-26.2.0.update',
            'filesize': len(self.image), 'checksum': hashlib.sha256(self.image).hexdigest(),
        }

    def run_download(self, response):
        def get(*args, **kwargs):
            self.request_headers = kwargs['headers']
            return response

        requests = SimpleNamespace(get=get)
        method = download_method(requests)
        logger = SimpleNamespace(warning=lambda *args: None, info=lambda *args: None)
        middleware = SimpleNamespace(call_sync=lambda *args: self.info, logger=logger)
        service = SimpleNamespace(middleware=middleware, logger=logger)
        job = SimpleNamespace(set_progress=lambda *args: None)
        return method(service, job, 'genasis-26.2-STABLE', str(self.location), 100)

    def test_fresh_download_requires_checksum(self):
        self.assertTrue(self.run_download(Response(self.image)))
        self.assertEqual((self.location / 'update.sqsh').read_bytes(), self.image)

    def test_valid_partial_response_resumes(self):
        partial = self.image[:8]
        (self.location / 'update.sqsh').write_bytes(partial)
        (self.location / 'update.sqsh.sha256').write_text(self.info['checksum'] + '\n')
        self.assertTrue(self.run_download(Response(
            self.image[8:], status=206,
            content_range=f'bytes 8-{len(self.image) - 1}/{len(self.image)}',
        )))
        self.assertEqual((self.location / 'update.sqsh').read_bytes(), self.image)
        self.assertEqual(self.request_headers['Range'], 'bytes=8-')

    def test_server_ignoring_range_replaces_partial_file(self):
        (self.location / 'update.sqsh').write_bytes(self.image[:8])
        (self.location / 'update.sqsh.sha256').write_text(self.info['checksum'] + '\n')
        self.assertTrue(self.run_download(Response(self.image)))
        self.assertEqual((self.location / 'update.sqsh').read_bytes(), self.image)
        self.assertEqual(self.request_headers['Range'], 'bytes=8-')

    def test_other_release_prefix_is_discarded(self):
        (self.location / 'update.sqsh').write_bytes(b'other-rele')
        (self.location / 'update.sqsh.sha256').write_text('old-checksum\n')
        self.assertTrue(self.run_download(Response(self.image)))
        self.assertEqual(self.request_headers['Range'], 'bytes=0-')
        self.assertEqual((self.location / 'update.sqsh').read_bytes(), self.image)

    def test_same_size_corruption_is_removed(self):
        with self.assertRaisesRegex(RuntimeError, 'checksum mismatch'):
            self.run_download(Response(b'X' * len(self.image)))
        self.assertFalse((self.location / 'update.sqsh').exists())


if __name__ == '__main__':
    unittest.main()
