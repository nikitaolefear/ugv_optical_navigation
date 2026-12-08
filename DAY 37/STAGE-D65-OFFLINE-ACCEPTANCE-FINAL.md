# DAY 37 — D6.5 offline acceptance final

Date: 08.12.2026.

Base: `036e743fdd5a8e9f0b60a6e70dd00f7c70a3709f` on `feature/ugv-day37-stage-d65-offline-acceptance`.
Accepted Stage B: `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`.
Sealed package commit: `da432e214cf11f5774224c3184b9c49671c0e4c1`.
`origin/main`: `da29dd7d69333b7055c2aa26d1040a291973d80e`. Not merged.

The sealed archive was not modified.

- File: `DAY 37/stage-d64/ugv-stage-cd-d64.zip`
- Size: 120569 bytes
- SHA256: `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`

Private command log: `C:\Users\user\Documents\UGV-Day37-secure-20261208\offline-acceptance\`. It is not in git.

## Environment

Ubuntu 24.04.5 LTS, WSL version 2, systemd as PID 1, commands as `wsl.exe -d Ubuntu-24.04 -u root`. Before the stand was created, `/opt/ugv-disarm` and `/var/lib/ugv-day30-4e59f5a` were absent and no `ugv-*` units existed. The install tree is on the Linux filesystem under `/var/tmp/ugv-d65`, `/opt/ugv-disarm/package`, and `/var/lib/ugv-day30-4e59f5a/payload`. Inputs were copied off `/mnt/c` before use. No USB, serial, camera, Pixhawk, or rover address was attached. The three units are oneshot stubs with `ExecStart=/bin/true`, left inactive. The inhibit file stayed at `/run/ugv-disarm-policy/inhibit`.

`prep-pins-ok 38`.

The prepared runbook copied five owner files one directory too deep (`payload/owner/disarm_control` and `payload/owner/production_stop`). The installer reads `live()`, so those files belong directly under `payload/`. The runbook paths were corrected. `bundle.py` and the zip were not changed.

## TEST 1 — Installation

`python3 bundle.py install .` from the sealed bundle. 3 replacements and 23 new files. All 26 live hashes match the candidate manifest. Mode `0755` matches the reference files on this stand. All 12 dependencies kept their Stage B hashes.

| SHA256 | Path |
| --- | --- |
| `de0e46dd6a11c6362c62f502fd88b55bb81be3ee877f5ab75fec57b2c2492679` | `frontend/DAY 34/patches/linear-motion/linear_controller.py` |
| `2c7abd6401f6060c1f7682bbd995f3b63c1c20bc5c806315f3ca417fddeea923` | `frontend/DAY 34/prep/along_track.py` |
| `22ab653978888c99bc0286fabec801f4ff3a581bebcb92a775b8e794d03139bb` | `frontend/DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1/DAY 31/patches/web-manual-service/payload/production_stop/control_authority.py` |
| `f6630fcbd5d150acd7b1a38a29ad5634b0fb7d1d2d757933b52861f1b691acf2` | `frontend/DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1/DAY 32/patches/fc-reboot-safety/fc_boot_guard.py` |
| `631091dccdc14cf965047be4f5fd04d7829d2620a84c0eae55ab727c2989c8cf` | `frontend/DAY 36/stage-c1/mission_backend.py` |
| `b491f167855e1307419c79c271cb173ea888d52a969549892b79b4158aa679cc` | `frontend/DAY 36/stage-c2/odometry_twist.py` |
| `1fbdf9225f8d57a1c930d946acd24839073c12013804bd1349b0bec6a9d07cce` | `frontend/DAY 36/stage-d1/velocity_stationary.py` |
| `168239e2db3339dd8f2a7b9a0137e28df3e61dbfa2e809f5ed242d15f49786e3` | `frontend/DAY 36/stage-d3/owner_mission.py` |
| `887fc00ceb4348b4e6a9c7d2c67a909edd6defaae7bef1d4e9d34a2109974f5e` | `frontend/DAY 36/stage-d4/hmi_mission.py` |
| `ab672a31a1d95395c498cb3fa26eac2df953c9779a243c7be8228f2e06fea394` | `frontend/auth/web_hmi/app.py` |
| `182913042db3d74ada6634a5c733522b360ddadc23dded6b3ac43611c0a8a821` | `frontend/auth/web_hmi/static/mission_hmi.js` |
| `104974c8bfbfb073b58596ed5e4d0834998a419c40e76d7ba99e297d1264d29e` | `frontend/auth/web_hmi/templates/index.html` |
| `74e615dcaf628dbe9873c47d7067212fcf83e26133e4c2b0bca7458c6c0b2da6` | `frontend/auth/web_hmi/templates/mission_section.html` |
| `0580d2324699e65b2cc1cfb8f6a7886b8960e0a6c8731e18d6da1ae0a8ee5d4a` | `frontend/pose_transform_2d.py` |
| `136aa8aa40405694d9b8933fc504d652fdbce88395e975096761b8d50e6555df` | `owner/DAY 36/stage-d6/owner_runtime.py` |
| `d8315872e87448ebaecdd02f4d12154940939218271b20f6fcecce359f363425` | `owner/DAY 37/stage-d63/mission_owner_hook.py` |
| `515443228dc8e14a22fe52d01a3e05d5ac84c9dcf4a6c7a50d78e5fe379b6abd` | `owner/owner/stop_latch_test/hold_runner.py` |

Shared modules installed on the owner root have the same hashes as the frontend copies. `targets-ok 26`.

## TEST 2 — Runtime

Imports came from the installed trees, with `PYTHONDONTWRITEBYTECODE=1`. `runtime-ok`.

- `VESC_DUTY_LIMIT` is 0.02.
- One `attach_existing_owner_runtime`. A second attach on the same Owner raises.
- One `MissionBackend`, reached through that Owner.
- HMI `MissionHmi.view()` starts on the installed mission. `auto_resume` is false, `real_launch` is false, and the view says `LIVE MISSION: BLOCKED`.
- Telemetry and optical inputs are in-process test objects. `tx_enabled` is false.
- `real_output_enabled` is false. Sinks are `MockMotionSink` and `MockBrakeSink`. State stays `inactive` before and after one cycle.
- `production_velocity` is `UNCONFIRMED`.
- `desk.stop()` latches Owner stop. `runtime.close()` then rejects another cycle. State is not `running`.
- A missing optical object returns `None` and does not build a runtime.

## TEST 3 — Rollback

`rollback-ok 3 23`.

- `app.py` `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`
- `index.html` `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`
- `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`

The 23 added files were absent. The 12 dependencies were unchanged.

## TEST 4 — Wrong baseline

A reseeded Stage B copy had one extra byte appended to `app.py`. `bundle.py install .` exited 1 before any replacement. The other two pins and the dependencies stayed on the Stage B hashes. All 23 added paths stayed absent.

## TEST 5 — Damaged payload

A separate copy of the bundle had one extra byte appended to `candidate/frontend/auth/web_hmi/app.py`. `sha256sum -c --strict` failed inside `apply()` and the process exited 1. The live Stage B pins were unchanged and the 23 paths stayed absent. The sealed zip and the untouched bundle copy still hash to `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`.

## TEST 6 — Controlled rename failure

On a fresh Stage B reseed, `strace` returned `EIO` for the third `rename`. The installer raised `OSError` from `Path.replace` and its handler restored the tree. `interrupt-ok`. The inhibit inode was the same before and after. The marker was not removed.

## TEST 7 — Killed process

This was not the EIO run. On another fresh Stage B reseed, `strace` sent `SIGKILL` on the third `rename`. Exit code 137. Two targets were already the candidate bytes (`linear_controller.py` and `along_track.py`); the rest were not. The exception handler did not run. `python3 bundle.py rollback .` then restored the three pins and removed the added files: `kill-rollback-ok 3 23`.

## Result

OFFLINE PACKAGE ACCEPTANCE: PASS on this x86-64 WSL2 stand.

ARM64 live acceptance on the Raspberry Pi remains PENDING. LIVE INSTALLATION remains BLOCKED. LIVE MISSION remains BLOCKED. POWER1 remains PENDING. Physical brakes remain UNKNOWN. Production velocity remains UNCONFIRMED.

The Raspberry Pi was not contacted. The Pixhawk was not modified. No service on the rover was restarted.
