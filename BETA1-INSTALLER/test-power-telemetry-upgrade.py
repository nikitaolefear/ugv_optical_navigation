import os
from pathlib import Path
import tempfile
import unittest


@unittest.skipUnless(hasattr(os, "fchown"), "Linux filesystem")
class Overlay(unittest.TestCase):
    def test_apply_manual_rollback_and_failure_recovery(self):
        source = Path(__file__).with_name("power-upgrade-runtime.py")
        ctx = {"__name__": "isolated"}
        exec(source.read_text().split("def restart(command):")[0], ctx)
        exec(source.with_name("power-telemetry-upgrade-runtime.py").read_text(), ctx)
        with tempfile.TemporaryDirectory() as directory:
            paths = tuple(Path(directory) / str(i) for i in range(4))
            old = (b"a", b"b", b"c", b"d")
            new = (b"e", b"f", b"g", b"h")
            for path, data in zip(paths, old):
                path.write_bytes(data)
            ctx.update(PATHS=paths, show=lambda *args: "195961")
            baseline = (195961, "unchanged")
            ctx["refresh"] = lambda identity: self.assertEqual(identity, baseline)
            ctx["swap"](new, old, baseline)
            self.assertEqual(tuple(p.read_bytes() for p in paths), new)
            ctx["swap"](old, new, baseline)
            calls = iter((False, True))

            def refresh(identity):
                self.assertEqual(identity, baseline)
                if not next(calls):
                    raise RuntimeError("injected health failure")

            ctx["refresh"] = refresh
            with self.assertRaisesRegex(RuntimeError, "injected"):
                ctx["swap"](new, old, baseline)
            self.assertEqual(tuple(p.read_bytes() for p in paths), old)


if __name__ == "__main__":
    unittest.main()
