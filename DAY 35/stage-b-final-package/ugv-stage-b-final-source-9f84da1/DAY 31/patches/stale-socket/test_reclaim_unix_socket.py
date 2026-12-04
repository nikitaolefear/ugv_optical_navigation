"""Linux runtime tests for Owner Unix socket reclaim (real AF_UNIX + flock).

Requires a POSIX host with AF_UNIX and fcntl. On non-Linux hosts the runner
exits 2 with BLOCKED — do not treat unittest skips on Windows as PASS.
"""
from __future__ import annotations

import errno
import importlib
import os
import shutil
import signal
import socket
import socketserver
import stat
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def linux_ready():
    try:
        import fcntl  # noqa: F401
    except ImportError:
        return False
    return sys.platform.startswith('linux') and hasattr(socket, 'AF_UNIX')


def load_ipc(package_root: Path):
    """Load fixed ipc.py as disarm_control.ipc with minimal package stubs."""
    pkg = package_root / 'disarm_control'
    pkg.mkdir(parents=True)
    (pkg / '__init__.py').write_text('', encoding='utf-8')
    (pkg / 'engine.py').write_text(
        'class Rejected(Exception):\n    pass\n\ndef finite(value):\n    return True\n',
        encoding='utf-8')
    (pkg / 'stage3.py').write_text('class Refused(Exception):\n    pass\n', encoding='utf-8')
    (pkg / 'stage3_operator.py').write_text('OPS = set()\n', encoding='utf-8')
    (pkg / 'log_queue.py').write_text('OPS = set()\n', encoding='utf-8')
    shutil.copyfile(HERE / 'ipc.py', pkg / 'ipc.py')
    sys.path.insert(0, str(package_root))
    for name in list(sys.modules):
        if name == 'disarm_control' or name.startswith('disarm_control.'):
            del sys.modules[name]
    return importlib.import_module('disarm_control.ipc')


@unittest.skipUnless(linux_ready(), 'Linux AF_UNIX + fcntl required')
class ReclaimUnixSocketTests(unittest.TestCase):
    def setUp(self):
        self._pkg = tempfile.TemporaryDirectory(prefix='ugv-ipc-pkg-')
        self.ipc = load_ipc(Path(self._pkg.name))
        self.tmpdir = tempfile.TemporaryDirectory(prefix='ugv-sock-')
        self.root = Path(self.tmpdir.name)
        os.chmod(self.root, 0o700)
        self.path = self.root / 'backend.sock'
        self.policy = self.ipc.SocketPolicy(os.getuid())

    def tearDown(self):
        self.tmpdir.cleanup()
        self._pkg.cleanup()
        for name in list(sys.modules):
            if name == 'disarm_control' or name.startswith('disarm_control.'):
                del sys.modules[name]

    def _listen(self, path):
        server = socketserver.UnixStreamServer(str(path), socketserver.BaseRequestHandler)
        os.chmod(path, 0o600)
        return server

    def test_01_absent_path(self):
        self.assertEqual(self.ipc.reclaim_stale_unix_socket(self.path), 'absent')

    def test_02_stale_socket_cleared(self):
        server = self._listen(self.path)
        server.server_close()
        self.assertTrue(self.path.exists())
        self.assertEqual(self.ipc.reclaim_stale_unix_socket(self.path), 'cleared')
        self.assertFalse(self.path.exists())

    def test_03_active_socket_refused(self):
        server = self._listen(self.path)
        try:
            with self.assertRaisesRegex(PermissionError, 'still active'):
                self.ipc.reclaim_stale_unix_socket(self.path)
            self.assertTrue(self.path.exists())
        finally:
            server.server_close()
            self.path.unlink(missing_ok=True)

    def test_04_non_socket_fail_closed(self):
        self.path.write_text('not-a-socket\n', encoding='utf-8')
        os.chmod(self.path, 0o600)
        with self.assertRaisesRegex(PermissionError, 'non-socket'):
            self.ipc.reclaim_stale_unix_socket(self.path)

    def test_05_owner_start_stop_unlinks(self):
        engine = type('E', (), {
            'request': staticmethod(lambda *a: {}),
            'status': staticmethod(lambda *a: {}),
        })()
        server = self.ipc.OwnerServer(engine, self.path, policy=self.policy)
        server.start()
        self.assertTrue(stat.S_ISSOCK(self.path.lstat().st_mode))
        server.close()
        self.assertFalse(self.path.exists())

    def test_06_owner_start_reclaims_stale(self):
        leftover = self._listen(self.path)
        leftover.server_close()
        self.assertTrue(self.path.exists())
        engine = type('E', (), {
            'request': staticmethod(lambda *a: {}),
            'status': staticmethod(lambda *a: {}),
        })()
        server = self.ipc.OwnerServer(engine, self.path, policy=self.policy)
        server.start()
        try:
            probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                self.assertEqual(probe.connect_ex(str(self.path)), 0)
            finally:
                probe.close()
        finally:
            server.close()
        self.assertFalse(self.path.exists())

    def test_07_owner_refuses_active_socket(self):
        active = self._listen(self.path)
        engine = type('E', (), {
            'request': staticmethod(lambda *a: {}),
            'status': staticmethod(lambda *a: {}),
        })()
        server = self.ipc.OwnerServer(engine, self.path, policy=self.policy)
        try:
            with self.assertRaisesRegex(PermissionError, 'still active'):
                server.start()
        finally:
            active.server_close()
            self.path.unlink(missing_ok=True)

    def test_08_sigkill_style_stale_then_restart(self):
        """SIGKILL cannot run close(); leftover path must reclaim on next start."""
        engine = type('E', (), {
            'request': staticmethod(lambda *a: {}),
            'status': staticmethod(lambda *a: {}),
        })()
        first = self.ipc.OwnerServer(engine, self.path, policy=self.policy)
        first.start()
        first.server.shutdown()
        first.server.server_close()
        first.thread.join(timeout=2)
        # Crash path: skip inode unlink that close() would perform.
        self.assertTrue(self.path.exists())
        second = self.ipc.OwnerServer(engine, self.path, policy=self.policy)
        second.start()
        second.close()
        self.assertFalse(self.path.exists())

    def test_09_concurrent_second_owner_fail_closed(self):
        engine = type('E', (), {
            'request': staticmethod(lambda *a: {}),
            'status': staticmethod(lambda *a: {}),
        })()
        first = self.ipc.OwnerServer(engine, self.path, policy=self.policy)
        first.start()
        second = self.ipc.OwnerServer(engine, self.path, policy=self.policy)
        try:
            with self.assertRaisesRegex(PermissionError, 'still active'):
                second.start()
        finally:
            first.close()


if __name__ == '__main__':
    if not linux_ready():
        print('BLOCKED: Linux AF_UNIX + fcntl required for real socket lifecycle tests')
        sys.exit(2)
    unittest.main()
