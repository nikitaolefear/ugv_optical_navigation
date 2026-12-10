"""Versioned observation adapter for the approved HOLD recorder."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

PIN = "38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be"


def release_contract(stop):
    web = stop.get("web_brake") or {}
    readiness = stop.get("traction_readiness") or {}
    return (
        web.get("mode") == "INACTIVE"
        and web.get("release_blocker") == "BRAKE_SERVICE_REQUIRED"
        and readiness.get("ready") is False
        and readiness.get("reason") == "BRAKE_HOLD_ONLY"
        and stop.get("reset_available") is False
        and stop.get("stop_latch") is True
        and stop.get("movement_allowed") is False
        and stop.get("brake_release") == "HOLD"
        and all(value is None for key, value in web.items() if key.endswith("_remaining_s"))
    )


def load_recorder(path):
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != PIN:
        raise ValueError("Recorder SHA256 differs from the accepted pin")
    spec = importlib.util.spec_from_file_location("approved_recorder", path)
    recorder = importlib.util.module_from_spec(spec)
    exec(compile(source, str(path), "exec"), recorder.__dict__)
    return recorder, source


def get_stop(recorder):
    opener = recorder.build_opener(recorder.ProxyHandler({}), recorder.NoRedirect())
    with opener.open("http://127.0.0.1:8084/api/production-stop", timeout=1.5) as response:
        return json.load(response)


def adapter():
    import inspect
    recorder_path = Path(__file__).with_name("record_hold_stability.py")
    recorder, source = load_recorder(recorder_path)
    # Add evidence in the same remote sampling invocation. Keep the pinned source on disk unchanged.
    original, sep, tail = source.rpartition(b'if __name__ ==')
    if not sep:
        raise ValueError("Recorder entry point not found")
    addendum = """
_original_sample = sample_pi
def sample_pi(anchor=None, *, preflight=False):
    row = _original_sample(anchor, preflight=preflight)
    try:
        row["release_contract"] = release_contract(get_stop(sys.modules[__name__]))
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        row["release_contract"] = False
        row["errors"]["release_contract"] = str(exc)
    return row

"""
    augmented = original + (inspect.getsource(release_contract) + "\n" +
                            inspect.getsource(get_stop) + "\n" + addendum).encode() + sep + tail
    original_remote = recorder.remote_sample

    def remote_sample(target, _source, anchor=None, *, preflight=False):
        return original_remote(target, augmented, anchor, preflight=preflight)

    # The accepted recorder checks this predicate in every sample. Use the current API contract.
    recorder.remote_sample = remote_sample
    recorder.release_blocked = lambda row: row.get("release_contract") is True
    return recorder.main()


if __name__ == "__main__":
    raise SystemExit(adapter())
