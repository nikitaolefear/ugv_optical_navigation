# DAY 34 — Baseline verification

**Дата:** 2026-12-03  
**Accepted Stage B SHA:** `58236aa3f0f9617b8a7638d08e29a661df0b56cf` (object available locally)  
**Worktree check:** detached `C:\Users\user\UGV-Day30\wt-day34-58236aa` (read-only verify; not used to change pin)

## Pin status (from DAY 33 acceptance, not re-litigated)

| Поле | Значення |
|---|---|
| Payload equivalence `249511d`↔`58236aa` | PASS (prior) |
| Software package | READY |
| Live installation | BLOCKED |
| Windows staged E2E (prior) | UNKNOWN |

## SHA256 re-check (no package modification)

| Check | Result | Evidence |
|---|---|---|
| `DAY 33/STAGE-B-SHA256SUMS` @ `58236aa` line count | **PASS** 33/33 unique | worktree extract |
| Hash format `[0-9a-f]{64}` | **PASS** | parser |
| Direct source digests ↔ SUMS (9 candidate/source paths) | **PASS** 9/9 | brakes.js, BootGuard, Lua, owner_bridge, control_authority, web_manual_link, hmi_web_manual, ugv_brake, web_manual_command, rc_arbiter |
| `FILE-MANIFEST.json` present; 9 original + 9 candidate keys | **PASS** | JSON load |
| Manifest `null` originals for new files | expected | `fc_boot_guard`, `control_authority`, `web_manual_link` not in SUMS as `original/` |
| Full staged package tree `sha256sum -c` of all 33 artifacts | **BLOCKED** | no staged bundle directory / no Pi baseline ROOTS on Windows |
| Pin file SHA256 | `5cece8c0f74d04ca9f4b36b27053b1783de81ff8c169da621437e163656b0765` | of `STAGE-B-SHA256SUMS` bytes @ `58236aa` |

## Verdict

**SHA256 (pin + available sources): PASS (33-line pin + 9/9 sources).**  
**Full staged inventory verify: BLOCKED** until baseline copies exist for `bundle.py stage`.
