# DAY 37 — Cursor final report

Date: 08.12.2026.

This checkpoint records the development day. It is not a production acceptance and it is not a merge to main.

## Coordinates

| Point | SHA |
| --- | --- |
| Main | `da29dd7d69333b7055c2aa26d1040a291973d80e` |
| Prepared integration, not merged | `b58c025f89b5b7453a05a734441d6294cd6058d4` |
| D6.5 offline acceptance | `6c6f6f2730ade32692b6f1ab9c39c21d1f234b9b` |
| D6.6 independent report | `0d1c412ec097e1a83ae2f999e6658515bb80e96e` |
| D6.8 candidate, rejected by D6.9 | `886910f4fbf532d1d872f678575effe25be4257b` |
| D6.9 independent FAIL | `42a388957d6b4de6b8676f6f405207011de0f5ab` |
| D6.10 development candidate | `579595160013dd949bf25b52571f5873ee9bacd6` |

Backup branch: `backup/ugv-day37-20261208-cursor`.

It starts at the D6.10 candidate and adds this closeout. It is a development checkpoint, not an accepted production candidate.

## Packages

| Archive | Size | SHA256 |
| --- | --- | --- |
| `DAY 37/stage-d64/ugv-stage-cd-d64.zip` | 120569 | `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc` |
| `DAY 37/stage-d68/ugv-stage-cd-d68.zip` | 122522 | `6c1ea25c3f83ef23863aaa8af8f27aca02a6434c20f167ea7e2d058af477dc0a` |
| `DAY 37/stage-d610/ugv-stage-cd-d610.zip` | 147982 | `8f682d08237654423fed5e46efa5b15c723aabc0ec28ff416026efa6672ee446` |

The D6.4 and D6.8 archives were not rewritten. Stage B archive pin remains `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`, 147639 bytes.

## What the day closed

Backup migration phase 1 copied two archives off the Pi, 1068213855 bytes, without writing to the Pi. Phase 2 copied the packed tree and five directory streams. Combined transfer recorded as 12154820191 bytes. Deletion on the Pi was not eligible.

D6.5 offline install and rollback on isolated WSL2 passed. D6.7 prepared the integration branch and did not merge it. D6.6 and D6.9 independent reviews failed. D6.8 was the rejected response to D6.6. D6.10 is Cursor's targeted response to D6.9.

D6.10 removed the inline HMI script, fixed brake-panel setup, added the missing `disarm.js` as a post of `{request_id}` to the existing disarm route, and moved installer cleanup into a root-owned workspace. Cursor's targeted acceptance was PASS. Overall acceptance stays PARTIAL until an independent review.

## Acceptance that is still partial

- `after_open_before_token` keeps an unconfirmed workspace file and stops.
- `mkdir_before_token` leaves the empty directory `/opt/ugv-disarm/package/DAY 34` and stops.
- The HMI stand returned HTTP 404 for mission status because no mission desk was attached.
- `disarm_control/engine.py` is not in the private baseline dump. The stand supplied `UUID` and `finite` only. That file is not in the package.
- The new `disarm.js` still needs an independent check against the existing protocol and the Stage A artifact.
- Independent D6.10 acceptance is PENDING.
- Main integration is PENDING.

## Hardware, as last reported by Codex

Not remeasured in this closeout.

- Owner PID 963, NRestarts 0.
- Pixhawk MANUAL, DISARMED.
- STOP latch active.
- Brake PWM 999/999.
- Physical brakes UNKNOWN.
- ExternalNav TX OFF.
- Optical VALID_POSE.
- New USB over-current and Pixhawk bootloader incident.
- POWER1 installation PENDING.
- Disk available 2.67 GiB, usage 91%.
- The cause of the disk filling again is not confirmed.
- Post-reboot recovery BLOCKED.
- The previous 35-minute HOLD failed.
- READY FOR OPERATOR SHUTDOWN is UNKNOWN until the operator confirms it physically.

## Private Windows material

Present under `C:\Users\user\Documents\UGV-Day37-secure-20261208\`:

- `pi-backup-migration`
- `offline-acceptance`
- `independent-acceptance`
- `targeted-fixes`
- `independent-reacceptance`
- `final-fixes-d610`

Private Stage B baseline: `C:\Users\user\Documents\UGV-Day36-secure-20261207\pi-baseline`.

These were not copied again and were not pushed.

## Limits

Raspberry Pi modified: NO. Pixhawk modified: NO. VESC modified: NO. Live installation was not run. The rover was not shut down. Main was not changed.

LIVE INSTALLATION BLOCKED. LIVE MISSION BLOCKED.
