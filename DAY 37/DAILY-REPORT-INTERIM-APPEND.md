# DAY 37 — interim daily append

Date: 08.12.2026.

Integration branch `feature/ugv-day37-main-integration` is prepared from main `da29dd7d69333b7055c2aa26d1040a291973d80e` and is not merged. The pre-main checkpoint is `backup/ugv-day37-pre-main-integration`. `backup/ugv-day37-20261208-cursor` is not created.

Package pins stay separate from the integration SHA:

- Stage B `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`, zip SHA256 `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`.
- C/D package `da432e214cf11f5774224c3184b9c49671c0e4c1`, zip SHA256 `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`.

## Boundaries

- Offline software acceptance: PASS per Cursor D6.5 on isolated WSL2. This is not ARM64 rover acceptance.
- Independent acceptance: PENDING. Codex D6.6 was left untouched.
- Post-reboot recovery: BLOCKED.
- POWER1: PENDING.
- Hardware acceptance: PENDING.
- Stage B live installation: BLOCKED.
- Stage C/D live installation: BLOCKED.
- Production motion output: NOT IMPLEMENTED / NOT ENABLED.
- Live mission: BLOCKED.

Mock sinks, an inactive mission, and `real_output_enabled=false` are not clearance for physical motion. Reverse stays blocked. Physical brakes remain UNKNOWN. Production velocity remains UNCONFIRMED.

The Raspberry Pi and the Pixhawk were not modified for this preparation. No new functional code was added.
