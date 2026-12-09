# DAY 37 — main integration preparation

Date: 08.12.2026.

This branch is prepared from main `da29dd7d69333b7055c2aa26d1040a291973d80e`. It is not merged into main. `backup/ugv-day37-20261208-cursor` is not created. That branch waits for independent acceptance and a separate operator command.

## Branch

`feature/ugv-day37-main-integration`

Worktree: `C:\Users\user\UGV-Day30\integration-d67`. Codex's worktree and WSL test environment were not used.

No new mission, installer, or hardware code was written. The merges bring the existing commits.

## What is included

Development chain, already one history from main through D6.5:

- C1 `3096d1d` through D6 `d5463420554e67d9ffc7ec5dde0f83f2cff60320`
- D6.3 `e41fd4dde54f91c424b0ec83dff46853faa4ce92`
- D6.4 `da432e214cf11f5774224c3184b9c49671c0e4c1`
- D6.5 `6c6f6f2730ade32692b6f1ab9c39c21d1f234b9b`

Merge: `901901877a64cb12299b8d79eb7ef8528d18252c`.

Separate DAY 36 runbooks, merged with their own commits so they are not dropped:

| Material | Source | Merge |
| --- | --- | --- |
| Startup | `6dd411dcd78992a6cef11d10a37d2889e64f43b0` | `f4557cf13a08640d323b3bf45de3998028779077` |
| Optical 2 m | `7ce14e1b16e7685e6420d5863c13a7327ee5d53f` | `ddecae3cb129f7fb158a0698a6128f2a8005b9ce` |
| Post-POWER1 and Stage B staging | `c14850738c335dda2f524455f383e18b403ceb18` | `6907d5d8b979076fd36dab415a7f585d96fc59e2` |
| Pi baseline record | `cb2a01426c8f398074955944d871beb89073fca8` | `3f4ec4e4f016381d864c1ad5c31200265a64c922` |
| First autonomous mission readiness | `5f9fe02586a69c63dde78ba9bb168c3bb943f0a2` | `a797f5db60dfefd3dd94c5dbd506e904bcd66ed3` |

Accepted Stage B `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` is already in main and remains an ancestor. Existing feature and backup branches were not moved or deleted.

## Conflicts

None. The runbooks only add files. Production logic from the D6.5 tip was not edited.

## Package pins

These pins are the package identity. They are not the integration branch SHA.

- Stage B zip `DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1.zip`: 147639 bytes, SHA256 `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`. Git blob `3a8d7c65c4be74ea747e1ecb9a1661dd316c774e`, same as main.
- C/D zip `DAY 37/stage-d64/ugv-stage-cd-d64.zip`: 120569 bytes, SHA256 `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`. Git blob `b614e4ab6c2b7f2bb0810c7cf328d202406ebccc`, same as `6c6f6f2730ade32692b6f1ab9c39c21d1f234b9b`.

The diff from `6c6f6f2` to the integration merges is only the seven DAY 36 runbook files.

## Targeted check

Ancestor check passed for main, Stage B, D6, D6.3, D6.4, D6.5, and the five runbook commits. The 95-test suite and the seven WSL acceptance scenarios were not repeated. Offline WSL acceptance remains the D6.5 result. Independent D6.6 acceptance is still pending.

## Later merge, not run

Only after Codex acceptance and a separate operator command:

```powershell
git checkout main
git merge --no-ff feature/ugv-day37-main-integration
git branch backup/ugv-day37-20261208-cursor
git push origin main
git push origin backup/ugv-day37-20261208-cursor
```

`backup/ugv-day37-pre-main-integration` points at main `da29dd7d69333b7055c2aa26d1040a291973d80e` and is the checkpoint taken before that future merge.

## Status

- Offline software acceptance: PASS per Cursor D6.5.
- Independent acceptance: PENDING.
- Post-reboot recovery: BLOCKED.
- POWER1: PENDING.
- Hardware acceptance: PENDING.
- Stage B live installation: BLOCKED.
- Stage C/D live installation: BLOCKED.
- Production motion output: NOT IMPLEMENTED / NOT ENABLED.
- Live mission: BLOCKED.

A passing mock runtime is not clearance to move the rover.
