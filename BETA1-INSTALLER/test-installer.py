#!/usr/bin/env python3
"""Unprivileged one-file installer tests; no actual system installation."""
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "BETA1-INSTALLER"


def command(*args, expected=0, env=None):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=45, env=env)
    assert result.returncode == expected, result.stdout + result.stderr
    return result.stdout + result.stderr


def main():
    with tempfile.TemporaryDirectory(prefix="ugv-installer-test-") as tmp:
        t = Path(tmp)
        one = t / "one.sh"
        two = t / "two.sh"
        for filename in (one, two):
            command(sys.executable, str(HERE / "build-installer.py"), "--output", str(filename))
        assert one.read_bytes() == two.read_bytes()
        artifact = hashlib.sha256(one.read_bytes()).hexdigest()
        print("PASS deterministic installer", artifact, flush=True)
        command("bash", "-n", str(one))
        assert "VERIFY_ONLY" in command("bash", str(one))
        assert "PAYLOAD_OK 71 files" in command("bash", str(one), "--verify")
        print("PASS default and explicit verify-only", flush=True)
        blob = one.read_text(encoding="ascii")
        marker = "# UGV_PAYLOAD_BEGIN\n# "
        pos = blob.index(marker) + len(marker)
        broken = t / "broken.sh"
        broken.write_text(blob[:pos] + ("A" if blob[pos] != "A" else "B") + blob[pos+1:], encoding="ascii")
        assert "REFUSE_PAYLOAD_SHA256" in command("bash", str(broken), "--verify", expected=1)
        print("PASS corrupt payload refused", flush=True)
        stage = t / "stage"
        assert "STAGING_OK" in command("bash", str(one), "--staging", str(stage))
        installed = stage / "opt/ugv-beta1"
        assert "PACKAGE_VERIFIED 71 files" in command(sys.executable, str(installed / "BETA1-LINUX/bin/build-package.py"), "--verify")
        assert "REFUSE_STAGING" in command("bash", str(one), "--staging", str(stage), expected=1)
        assert "unrecognized arguments" in command("bash", str(one), "--enable-units", expected=2)
        print("PASS clean staging, installed checksum, occupied destination and auto-enable refused", flush=True)
        if platform.machine() != "aarch64":
            assert "REFUSE_TARGET" in command("bash", str(one), "--install-demo", expected=1)
            print("PASS real installation refused on non-ARM64 laboratory host", flush=True)
        # Reuse the checksum-locked Linux smoke test from the installed copy.
        env = dict(os.environ)
        if env.get("PYTHONPATH"):
            env["PYTHONPATH"] = os.pathsep.join(str(Path(p).resolve()) for p in env["PYTHONPATH"].split(os.pathsep) if p)
        out = command(sys.executable, str(installed / "BETA1-LINUX/bin/verify-package.py"), env=env)
        assert "PASS graceful restart" in out and "PASS all temporary DEMO processes stopped" in out
        print(out, end="")
        print("PASS one-file installer staged DEMO smoke test", flush=True)


if __name__ == "__main__":
    main()
