"""Filesystem transaction tests with mocked systemd, nginx and network."""
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent


class FinalUpgrade(unittest.TestCase):
    def exercise(self, fail):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("etc", "backup", "data"):
                (root / name).mkdir()
            journal = root / "data" / "events.sqlite"
            journal.write_bytes(b"keep")
            running = set()

            def system(action, *units):
                if action == "start":
                    running.update(units)
                elif action == "stop":
                    running.difference_update(units)

            def health():
                if fail:
                    raise RuntimeError("INJECTED_HEALTH_FAILURE")

            ns = dict(globals(), __name__="isolated_test", ETC=root / "etc", UNITS=("demo",))
            exec(compile((HERE / "final-upgrade-runtime.py").read_text(),
                         "final-upgrade-runtime.py", "exec"), ns)
            ns.update(PREFIX=root / "prefix", UNIT_DIR=root / "etc", SITE=root / "site",
                      DATA=root / "data", system=system, run=lambda *a: None, health=health,
                      extract=lambda entries, path: path.mkdir(),
                      active=lambda u: u == "demo" or u in running, protected=lambda: "42")
            entries = {"BETA1-LIVE-READONLY/systemd/" + name: b"unit"
                       for name in (*ns["SERVICES"], ns["TARGET"])}
            with patch("pwd.getpwnam", return_value=SimpleNamespace(pw_uid=os.getuid())), \
                 patch("grp.getgrnam", return_value=SimpleNamespace(gr_gid=os.getgid())):
                if fail:
                    with self.assertRaisesRegex(RuntimeError, "INJECTED_HEALTH_FAILURE"):
                        ns["deploy"](entries, "site", root / "backup", "42")
                else:
                    ns["deploy"](entries, "site", root / "backup", "42")
                    self.assertTrue((root / "prefix/backup").is_file())
                    self.assertTrue((root / "site").is_file())
                    ns["remove_deployment"](root / "backup")
            self.assertFalse(running)
            self.assertFalse((root / "prefix").exists())
            self.assertFalse((root / "site").exists())
            self.assertEqual(list((root / "etc").iterdir()), [])
            self.assertTrue((root / "backup/retired").is_dir())
            self.assertEqual(journal.read_bytes(), b"keep")

    def test_upgrade_and_explicit_rollback(self):
        self.exercise(False)

    def test_automatic_rollback_on_health_failure(self):
        self.exercise(True)


if __name__ == "__main__":
    unittest.main()
