import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


@unittest.skipUnless(hasattr(os, "chown"), "Linux filesystem")
class LocalInstaller(unittest.TestCase):
    def test_apply_and_rollback(self):
        self.exercise(False)

    def test_failed_health_removes_new_site(self):
        self.exercise(True)

    def exercise(self, fail):
        context = {"__name__": "isolated"}
        exec(Path(__file__).with_name("live-control-installer-runtime.py").read_text(), context)
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            unit_dir = root / "units"
            unit_dir.mkdir()
            commands = []

            def health(identity):
                self.assertEqual(identity, (195961, "unchanged"))
                if fail:
                    raise RuntimeError("injected health failure")

            context.update(ROOT=root / "code", DATA=root / "data", UNIT_DIR=unit_dir,
                           SITE=root / "8445.conf", health=health,
                           run=lambda *args: commands.append(args))
            with patch("pwd.getpwnam", return_value=SimpleNamespace(pw_uid=os.getuid())), \
                 patch("grp.getgrnam", return_value=SimpleNamespace(gr_gid=os.getgid())):
                if fail:
                    with self.assertRaisesRegex(RuntimeError, "injected"):
                        context["install_files"]({"file": b"data"}, "site", (195961, "unchanged"))
                else:
                    context["install_files"]({"file": b"data"}, "site", (195961, "unchanged"))
                    self.assertTrue(context["SITE"].is_file())
                    context["remove_files"](context["json"].loads(
                        (context["ROOT"] / "ownership.json").read_text()))
            self.assertFalse(context["SITE"].exists())
            self.assertFalse(context["ROOT"].exists())
            self.assertEqual(list(unit_dir.iterdir()), [])
            self.assertTrue(all("ugv-hmi.service" not in entry for entry in commands))


if __name__ == "__main__":
    unittest.main()
