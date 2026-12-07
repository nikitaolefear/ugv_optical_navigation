# DAY 36 — Stage C/D installation file list

This is the file list for a later package. It is not an install bundle. Nothing here is copied to the rover.

Authority for live paths is `DAY 31/integration/bundle.py` and `DAY 33/FILE-MANIFEST.json` / `DAY 33/STAGE-B-SHA256SUMS`. The historical `deploy_snapshot_20261116` tree is the only in-repo copy of the session HMI, and its hashes do not match the Stage B pins below.

## Production files added

| Candidate | Live path at a future install |
|---|---|
| `DAY 36/stage-d6/owner_runtime.py` | Beside the Owner process, imported by the existing `owner_tick` |
| `DAY 36/stage-d6/integrated_app.py` | Factory used to produce the candidate `app.py`; not a second service |
| `DAY 36/stage-d4/hmi_mission.py` | Imported by the candidate factory |
| `DAY 36/stage-d4/candidate/templates/mission_section.html` | `/opt/ugv-disarm/package/auth/web_hmi/templates/mission_section.html` |
| `DAY 36/stage-d4/candidate/static/mission_hmi.js` | `/opt/ugv-disarm/package/auth/web_hmi/static/mission_hmi.js` |
| `DAY 36/stage-d3/owner_mission.py` | Imported by `owner_runtime.py` |
| `DAY 36/stage-d1/velocity_stationary.py` | Imported by `owner_mission.py` |
| `DAY 36/stage-c1/mission_backend.py` | Imported by `owner_mission.py` |

## Production files replaced

| Live path | Stage B pin | What must be saved first |
|---|---|---|
| `/opt/ugv-disarm/package/auth/web_hmi/app.py` | dependency `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b` | The live file. It is not in this workspace. The in-repo HMI is `93f2185d…` and is not that pin. |
| `/opt/ugv-disarm/package/auth/web_hmi/templates/index.html` | Stage B candidate `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`; original `d024e30a6d986e41dc0184e1be9f526a9e5f85383654e39905f3fb202c53c4d3` | The live file. The in-repo page is `fa08b84d…`, which matches neither pin. |
| `/var/lib/ugv-day30-4e59f5a/payload/owner/owner/stop_latch_test/hold_runner.py` | original `554a77f4eb28eea20862460b8e9354bdc33c55573f6de9117f59b35f3f1f3b3`; Stage B candidate `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488` | Not edited. A future install must call `build_owner_runtime` once and `OwnerRuntime.cycle` from the existing `owner_tick`. |

## Dependencies that stay as they are

| Key | Pin |
|---|---|
| `frontend/disarm_control/gateway.py` | `acda624468bc5f3f72362f2e7fa3f818a849e5097a66940842cb080310de13fc` |
| `frontend/disarm_control/ipc.py` | `3512fd0a81a2952396f60433737c4cdc3eb4d74a9ffa9f039d58106bcfad3e25` |
| `owner/production_stop/brake_link.py` | `19dc0a538a50dccbf2c6b00dfc36f967fcb983efa0e41d0ae51c42636af2a1ae` |
| `owner/production_stop/bench_brake_link.py` | `1b84d71e4766c57aa8ca95534930199001e7db1674ff0ab5f199ebe8047600af` |
| `owner/disarm_control/ipc.py` | Stage B candidate `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf` |
| Stage B zip | `CFA7B0C66730C1FBBEA82BF9AF1A8268A2CA721E209DF56DDFA7243ED876AFAF` |

No new Python package is required on the rover. The candidate uses the existing Flask app, `account.js` `hmiFetch`, and the existing Owner objects.

## Configuration

- No nginx, TLS, certificate, IP, or network change.
- No new systemd unit. Existing units stay `ugv-hmi.service`, `ugv-command-gateway.service`, `ugv-hmi-auth.service`.
- No new permission name. `mission_status` requires `status.view`. Mission POST routes require `demo.control`.
- `PUBLIC_ORIGIN` stays the existing HMI origin.
- ExternalNav TX stays off. `real_output_enabled` stays false.

## Rollback copies

Before any later install, keep byte-for-byte copies of:

- live `auth/web_hmi/app.py`
- live `auth/web_hmi/templates/index.html`
- live `hold_runner.py`
- the Stage B zip named above

Rollback deletes the added mission template, script, and runtime module and restores those three live files. Do not restore them from `deploy_snapshot_20261116`.

## Access

- The HMI process stays an unprivileged user. Root is still refused where `geteuid` exists.
- Observer (`status.view`, no `demo.control`) can read mission status and cannot prepare, start, or stop.
- Operator (`demo.control`) can prepare and stop. That is the existing operator command permission.
- The mission does not grant `users.manage` or `roles.manage`.
- State directory rules of the existing auth store are unchanged.

## Package status

**STAGE D6.3 PACKAGE PREPARATION: BLOCKED.** The candidate factory is not a diff of pin `7eb621d2…`, and the candidate page is not a diff of pin `84a60aca…`.
