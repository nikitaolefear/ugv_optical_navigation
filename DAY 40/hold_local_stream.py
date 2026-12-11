"""Stream the pinned HOLD gates from Pi through one read-only SSH session."""
import argparse
import hashlib
import inspect
import json
from pathlib import Path
import re
import subprocess
import sys
from threading import Timer

RECORDER_SHA = "38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be"
OBSERVER_SHA = "ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12"

REMOTE = '''
import shutil

def collect(anchor):
    started = time.monotonic()
    row = sample_pi(anchor, preflight=True)
    row["release_contract"] = release_contract(get_stop(sys.modules[__name__]))
    info = stdout("systemctl", "show", "ugv-hmi.service", "-p", "MainPID",
                  "-p", "NRestarts", "-p", "ActiveState", "-p", "SubState")
    row["unit"] = dict(line.split("=", 1) for line in info.splitlines())
    row["temperature_c"] = float(stdout("vcgencmd", "measure_temp").split("=",1)[1].split("'")[0])
    row["disk_available_bytes"] = shutil.disk_usage("/").free
    ended = time.monotonic()
    row["acquisition_s"] = ended - started
    return row, ended

def enriched_events(row, prior, seen, gap):
    events = events_for(row, prior, seen, gap)
    expected = {"MainPID": str(EXPECTED_PID), "NRestarts": "0",
                "ActiveState": "active", "SubState": "running"}
    if (row["unit"] != expected or row["owner_pid"] != EXPECTED_PID
        or row["owner_active"] is not True or row["serial_sole_owner"] is not True):
        events.append("owner_or_serial_ownership_invalid")
    if row["pi_boot_id"] != EXPECTED_BOOT:
        events.append("unexpected_pi_boot")
    if row["errors"]:
        events.append("probe_error")
    if row["undervoltage_flags"] is None or row["undervoltage_flags"] & 0x10001:
        events.append("undervoltage_or_unknown")
    if gap > 5 or gap < 0:
        events.append("sample_gap_out_of_bounds")
    return events

def emit(row):
    print(json.dumps(row, allow_nan=False), flush=True)

def observe():
    seen = set()
    prior = BASELINE
    last = started = None
    sample = 0
    checkpoint = 300
    try:
        while True:
            row, completed = collect(prior["journal_cursor"])
            gap = completed - last if last is not None else 0
            events = enriched_events(row, prior, seen, gap)
            if sample == 0 and row["acquisition_s"] > 5:
                events.append("initial_acquisition_over_5s")
            if started is None:
                started = completed
            sample += 1
            row.update(kind="sample", sample=sample, observer_elapsed_s=completed-started,
                       sample_gap_s=gap, events=events)
            if completed-started >= checkpoint and not events:
                row["checkpoint_min"] = checkpoint//60
                checkpoint += 300
            emit(row)
            if events:
                return 1
            if completed-started >= SECONDS:
                final, end = collect(row["journal_cursor"])
                final.update(kind="post", events=enriched_events(final,row,seen,end-completed))
                emit(final)
                return int(bool(final["events"]))
            last, prior = completed, row
            # Sleep only until the next fixed monotonic slot, skipping expired slots.
            slot = int((time.monotonic() - started) / 2) + 1
            time.sleep(max(0, started + slot * 2 - time.monotonic()))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as e:
        emit(dict(kind="error", events=["sample_acquisition_failed"], error=str(e)))
        return 1
'''


def pinned(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA256 mismatch: {path}")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--worktree", required=True, type=Path)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--seconds", required=True, type=int, choices=(60, 90, 120, 2100))
    args = parser.parse_args()
    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    pid, boot = baseline.get("owner_pid"), baseline.get("pi_boot_id")
    cursor = baseline.get("journal_cursor")
    if (type(pid) is not int or pid <= 0 or not isinstance(boot, str)
        or re.fullmatch(r"[0-9a-f-]{36}", boot) is None or not baseline.get("journal_covered")
        or not isinstance(cursor, str) or re.fullmatch(r"[A-Za-z0-9;=:_+./-]{1,1024}", cursor) is None):
        raise ValueError("Trusted PID, boot and kernel cursor required")

    recorder_path = args.worktree / "DAY 31/integration/record_hold_stability.py"
    source = pinned(recorder_path, RECORDER_SHA).rsplit(b"if __name__ ==", 1)[0]
    observer_path = args.worktree / "DAY 39/readback/hold_observer.py"
    namespace = {"__name__": "pinned_observer"}
    exec(compile(pinned(observer_path, OBSERVER_SHA), str(observer_path), "exec"), namespace)
    functions = "\n".join(inspect.getsource(namespace[name]) for name in ("release_contract", "get_stop"))
    config = (f"BASELINE={baseline!r}\nEXPECTED_PID={pid!r}\nEXPECTED_BOOT={boot!r}\n"
              f"SECONDS={args.seconds}\n")
    payload = (source + ("\n"+functions+"\n"+config+REMOTE+
              "\nrelease_blocked = lambda row: row['release_contract'] is True\n"
              "raise SystemExit(observe())\n").encode())
    cmd = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
           "-o", "StrictHostKeyChecking=yes", "-o", "UpdateHostKeys=no",
           "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=10",
           "-o", "ServerAliveCountMax=2", "-i", str(Path.home()/".ssh/id_ed25519"),
           "ugvs2@192.168.110.60", "python3 -B -u -"]
    last = None
    with args.output.open("xb") as out, args.output.with_suffix(".ssh.log").open("xb") as err:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err) as process:
            watchdog = Timer(args.seconds+45, process.kill)
            watchdog.start()
            try:
                process.stdin.write(payload)
                process.stdin.close()
                for line in iter(process.stdout.readline, b""):
                    out.write(line)
                    out.flush()
                    last = json.loads(line)
                    if last.get("checkpoint_min") or last.get("events"):
                        print(json.dumps({k:last[k] for k in (
                              "kind","sample","observer_elapsed_s","checkpoint_min","events") if k in last}),flush=True)
                rc = process.wait()
            finally:
                watchdog.cancel()
    digest = hashlib.sha256(args.output.read_bytes()).hexdigest()
    with args.output.with_suffix(".sha256").open("x",encoding="ascii") as check:
        check.write(f"{digest}  {args.output.name}\n")
    print(f"SSH exit={rc}; SHA256={digest}",flush=True)
    return int(rc != 0 or last is None or last.get("kind") != "post" or bool(last["events"]))


if __name__ == "__main__":
    raise SystemExit(main())
