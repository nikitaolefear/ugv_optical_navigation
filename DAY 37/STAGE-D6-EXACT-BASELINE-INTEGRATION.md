# DAY 37 — D6.3 exact Stage B baseline integration

Date: 08.12.2026.

Base: `d5463420554e67d9ffc7ec5dde0f83f2cff60320`.
Branch: `feature/ugv-day37-stage-d6-exact-baseline`.
Accepted Stage B: `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`.
Stage B archive: `ugv-stage-b-final-source-9f84da1.zip`, 147639 bytes, `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`.

The archive, the installer, and the private baseline directory were not modified. The Raspberry Pi and the Pixhawk were not contacted.

## Three layers

| Layer | Identity |
| --- | --- |
| Original baseline | `app.py` `7eb621d2…`, `index.html` `d024e30a…`, `hold_runner.py` `554a77f4…` |
| Stage B staged payload | `DAY 33/STAGE-B-SHA256SUMS`, including `index.html` `84a60aca…` and `hold_runner.py` `ed9f67fd…` |
| Stage C/D candidate | files under `DAY 37/stage-d63/`, listed in `stage-d63/SHA256SUMS` |

## Offline staging

The accepted `bundle.py` ran against the saved Windows baseline. The digest gate passed. Git for Windows wrote CR bytes into the three patched files; those inputs and patches are LF, and removing only those CR bytes reproduced the pinned hashes. The index rewrite was applied as UTF-8 with LF newlines because the Windows default encoding cannot read the page. After the remaining byte copies, all 35 digests in `DAY 33/STAGE-B-SHA256SUMS` matched. The installer was not edited to skip the gate.

## Integration

`candidate/web_hmi/app.py` is the baseline factory plus the mission permissions and `hmi_mission.register`. `authorize()` still checks the session, `X-CSRF-Token`, Origin, and `Sec-Fetch-Site` before the mission guard. Brake and DISARM routes stay.

`candidate/web_hmi/templates/index.html` is the staged page plus `mission_section.html` and `mission_hmi.js`. The staged `brakes.js?v=day31-454ce5964ebf` link, the brake panel, the existing STOP, and the existing HMI stay. The mission section does not show X/Y/YAW.

`candidate/owner/stop_latch_test/hold_runner.py` is the staged runner. `owner_tick` calls `mission_runtime.cycle(reader.clock())` on the one runtime built from the Owner, telemetry cache, and optical object the process already holds. No second reader and no second optical pipeline are constructed. Startup does not prepare or start a mission. Shutdown calls `close()`. Mock sinks stay the only mission outputs.

Removing those three insertions restores `7eb621d2…`, `84a60aca…`, and `ed9f67fd…`.

## Package

`stage-d63/manifest.json` records the Stage B pins and the C/D hashes. `stage-d63/SHA256SUMS` covers the six C/D files. `bundle.apply()` was not run: it requires root, the inhibit marker, and inactive units. The package is not accepted.

## Targeted tests

`python "DAY 37/stage-d63/test_exact_baseline.py"` — 5 tests, OK.

Covered: Stage B byte restore, route permissions, authentication and CSRF, index integration, one Owner, one MissionBackend, the existing telemetry and optical objects, STOP, inhibit, reconnect without resume, mock-only output, and runtime shutdown.

POWER1 remains PENDING. Hardware acceptance remains PENDING. LIVE INSTALLATION remains BLOCKED. LIVE MISSION remains BLOCKED.
