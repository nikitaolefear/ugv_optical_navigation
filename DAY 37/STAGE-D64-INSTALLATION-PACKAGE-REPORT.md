# DAY 37 — D6.4 installation package

Date: 08.12.2026.

Base: `e41fd4dde54f91c424b0ec83dff46853faa4ce92`.
Branch: `feature/ugv-day37-stage-d64-installation-package`.
Accepted Stage B: `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`.
Archive: `ugv-stage-b-final-source-9f84da1.zip`, 147639 bytes, `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`. The archive was not modified.

## Package

`DAY 37/stage-d64/ugv-stage-cd-d64.zip`

- size: 120569 bytes
- sha256: `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`
- bundle files: 37, listed in `DAY 37/stage-d64/bundle/SHA256SUMS`
- TARGETS: 26
- DEPENDENCIES: 12

The three replaced files restore these Stage B pins from `bundle/original/`:

- `app.py` `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`
- staged `index.html` `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`
- staged `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`

The other 23 targets are the runtime modules, templates, and static file the integrated HMI and owner process import. Each runtime module is placed where the existing path walk resolves it, on the frontend root, the owner root, or both. Mission logic was not rewritten. Tests, screenshots, the C4 demo server, and the private baseline are not in the package. Payload bytes are LF UTF-8. `DAY 37/stage-d64/.gitattributes` keeps that checkout.

`bundle.py` keeps the Stage B gates: root, `/run/ugv-disarm-policy/inhibit`, inactive `ugv-hmi-auth`, `ugv-command-gateway`, and `ugv-hmi`, `sha256sum -c --strict`, manifest equality, and a live-file pin check. A mismatch raises before the first replacement. An exception after a replacement restores the files already changed and removes added files. New directories use mode 0755 and the owner of the existing site file.

## Runbooks

- `DAY 37/stage-d64/INSTALL.md`
- `DAY 37/stage-d64/ROLLBACK.md`

The same texts are inside the sealed bundle.

## What was not run

Windows has no WSL and no Docker. The installer was not executed. Offline installation acceptance stays blocked. The package tests check hashes, the gate source, and imports from the payload tree. They do not replace an installation.

`python "DAY 37/stage-d64/test_package.py"` — 5 tests, OK.

POWER1 remains PENDING. Hardware acceptance remains PENDING. LIVE INSTALLATION remains BLOCKED. LIVE MISSION remains BLOCKED. The Raspberry Pi and the Pixhawk were not contacted.
