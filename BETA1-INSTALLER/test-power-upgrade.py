import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


class PowerUpgrade(unittest.TestCase):
    def test_execstart_identity_ignores_only_runtime_metadata(self):
        runtime = Path(__file__).with_name("power-upgrade-runtime.py")
        ctx = {"__name__": "isolated"}
        exec(compile(runtime.read_bytes(), str(runtime), "exec"), ctx)
        parse = ctx["configured_command"]
        prefix = "{ path=/opt/python ; argv[]=/opt/python --brake-hold-only ; ignore_errors=no"
        before = prefix + " ; start_time=[old] ; stop_time=[n/a] ; pid=976 ; code=(null) ; status=0/0 }"
        after = prefix + " ; start_time=[new] ; stop_time=[n/a] ; pid=170162 ; code=(null) ; status=0/0 }"
        self.assertNotEqual(before, after)
        self.assertEqual(parse(before), parse(after))
        self.assertNotEqual(parse(before), parse(after.replace("--brake-hold-only", "--different")))

    def test_restart_waits_for_protected_owner_and_fresh_readonly(self):
        runtime = Path(__file__).with_name("power-upgrade-runtime.py")
        ctx = {"__name__": "isolated"}
        exec(compile(runtime.read_bytes(), str(runtime), "exec"), ctx)
        with tempfile.TemporaryDirectory() as tmp:
            commands = []
            guards = iter(("changed", "protected", "protected"))
            states = iter((False, True))
            ctx.update(TRIGGER=Path(tmp) / "trigger", run=lambda *a: commands.append(a),
                       guard=lambda: (1, next(guards)),
                       get=lambda *a: dict(transport="LIVE_READONLY", fresh=next(states), stop=True,
                                           deployment={"commands_blocked": True}))
            with patch("time.sleep") as wait:
                ctx["restart"]("protected")
            self.assertEqual(wait.call_count, 2)
            self.assertEqual(commands, [
                ("systemctl", "restart", ctx["OWNER_UNIT"]),
                ("systemctl", "restart", ctx["ADAPTER_UNIT"]),
            ])

    def test_apply_and_rollback(self):
        self.exercise(False)

    def test_health_failure_restores_old_files(self):
        self.exercise(True)

    @unittest.skipUnless(hasattr(os, "fchown"), "Linux filesystem semantics")
    def exercise(self, fail):
        runtime = Path(__file__).with_name("power-upgrade-runtime.py")
        ctx = {"__name__": "isolated"}
        exec(compile(runtime.read_bytes(), str(runtime), "exec"), ctx)
        with tempfile.TemporaryDirectory() as tmp:
            paths = tuple(Path(tmp) / str(i) for i in range(4))
            ctx["PATHS"] = paths
            old = (b"x", b"y", b"z", None)
            new = (b"a", b"b", b"c", b"d")
            for path, data in zip(paths, old[:3]):
                path.write_bytes(data)
                path.chmod(0o640)
            calls = []

            def restart(command):
                calls.append(command)
                if fail and len(calls) == 1:
                    raise RuntimeError("injected post-restart safety failure")

            ctx["restart"] = restart
            if fail:
                with self.assertRaisesRegex(RuntimeError, "injected"):
                    ctx["swap"](new, old, "protected-owner")
            else:
                ctx["swap"](new, old, "protected-owner")
                self.assertEqual(tuple(p.read_bytes() for p in paths), new)
                ctx["swap"](old, new, "protected-owner")
            self.assertEqual(calls, ["protected-owner"] * 2)
            self.assertEqual(tuple(p.read_bytes() if p.exists() else None for p in paths), old)
            self.assertEqual(paths[0].stat().st_mode & 0o777, 0o640)


if __name__ == "__main__":
    unittest.main()
