# DAY 34 — Windows staged E2E results

## Tools found

| Tool | Location | Notes |
|---|---|---|
| `bundle.py` | `DAY 31/integration/bundle.py` @ `origin/codex/day33-stage-b-integration` / pin tree | `stage`/`apply` require live ROOTS `/var/lib/ugv-day30-…` and `/opt/ugv-disarm/…` |
| `test_bundle.py` | same | Copies from live ROOTS into tempfile, then stages |
| `verify_stage_b.py` | `DAY 33/` @ `58236aa` | Calls `bundle.stage` twice |
| `test_install_interruption.py` | current tree `DAY 33/` | MiniBundle mock; temp dirs only |

## Compatibility

Windows Python 3 can import `bundle.py`. Staging **cannot** succeed without Pi baseline file digests at `bundle.ROOTS`. Attempt:

```
STAGE_BLOCKED ValueError Baseline mismatch: owner/owner/web_hmi/pixhawk_telemetry.py
LIVE_PATH … exists= False
```

Paths resolve under `\var\lib\…` on Windows and do **not** touch the real Raspberry Pi (passive; no SSH install).

## Results

| Suite | Result | Detail |
|---|---|---|
| Full `bundle.stage` / `verify_stage_b` / `test_bundle` round-trip | **BLOCKED** | No Pi baseline copies on this Windows host |
| Installer sandbox (real Stage B apply) | **BLOCKED** | Depends on successful stage + patched ROOTS |
| Rollback sandbox (real Stage B apply) | **BLOCKED** | Same |
| MiniBundle interruption tests (`test_install_interruption`) | **PASS** 9/9 | Isolated temp dirs; no devices |
| Negative: corrupt SHA256 | **PASS** | blocks before writes; originals intact |
| Negative: missing candidate file | **PASS** | apply raises |
| Negative: bad manifest | **PASS** | apply raises |
| No real-device paths in MiniBundle | **PASS** | roots confined to tempfile; no `/dev`, `ttyACM`, or live LAN targets in bundle tree |

## Device access

Staged E2E attempts used **local filesystem only**. No Stage B install on Pi, no serial, no Pixhawk, no ExternalNav TX, no motion/brake commands.
