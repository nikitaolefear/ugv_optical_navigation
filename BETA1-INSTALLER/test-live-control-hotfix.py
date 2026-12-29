from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock


class Hotfix(unittest.TestCase):
    def test_transaction(self):
        artifact = Path(__file__).resolve().parents[1] / "ugv-beta1-live-control-hotfix.sh"
        runtime = artifact.read_text(encoding="utf-8").split("\n", 2)[2].rsplit("\nUGV_HOTFIX\n", 1)[0]
        ctx = {"__name__": "hotfix_test"}
        exec(runtime, ctx)
        entries = ctx["load"]()
        self.assertEqual(len(entries), 5)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, (before, _) in entries.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(before)
            commands = Mock()
            ctx.update(ROOT=root, systemctl=commands, health=Mock())
            for target in (1, 0):
                ctx["change"](entries, dict.fromkeys(entries, 1 - target), target)
                self.assertTrue(all((root / name).read_bytes() == pair[target]
                                    for name, pair in entries.items()))
            ctx["health"].side_effect = RuntimeError("health failure")
            with self.assertRaisesRegex(RuntimeError, "health failure"):
                ctx["change"](entries, dict.fromkeys(entries, 0), 1)
            self.assertTrue(all((root / name).read_bytes() == pair[0]
                                for name, pair in entries.items()))
            self.assertEqual(commands.call_count, 4)
            for call in commands.call_args_list:
                self.assertEqual(call.args, ("restart", *ctx["UNITS"]))


if __name__ == "__main__":
    unittest.main()
