# DAY 37 — D6.8 targeted fixes

Date: 08.12.2026.

Independent acceptance `0d1c412ec097e1a83ae2f999e6658515bb80e96e` failed on two blockers. This branch fixes those two and seals a new package. It does not change the D6.4 archive, the D6.7 integration branch, main, the Raspberry Pi, or Pixhawk.

## FIX 1 — operator Yaw

`DAY 37/stage-d63/candidate/web_hmi/templates/index.html` no longer contains the Pixhawk `Yaw:` line or `id="yaw"`. The mission panel was already without X/Y/YAW. Login, audit, statistics, and access templates in the HMI snapshot do not contain those labels.

The existing telemetry script still assigns `yaw` when that node exists. It is not a package target, so the page installs a one-line guard before the deferred scripts. A missing `x`, `y`, or `yaw` node receives the assignment outside the document. The synthetic page showed connection `SYNTHETIC`, armed `DISARMED`, mode `HOLD`, and voltage `12.50 V`, with no `17.5` and no Yaw text. JavaScript errors during a telemetry poll: 0. STOP, both brake buttons, and the CSRF token remained.

`_restore_index` puts the Stage B Yaw line back, so the rollback pin stays `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`. The new candidate index is `0d4faf675b9074176868f7c5122d7a5b8341d34b5002bd88e4fa01f54b8a3886`. `app.py` and `hold_runner.py` candidate digests are unchanged.

## FIX 2 — temporary file after SIGKILL

`replace()` writes `.day37-d68-` plus eight installer characters in the target parent, appends that relative path to `.day37-d68-journal`, and fsyncs the journal before `rename`. Install and rollback then delete only journal lines that match that name and a controlled target parent. The scan is a direct listing of those parents, not a tree-wide wildcard. Symlinks are not followed. `..`, an absolute path, a similar name, the inhibit marker, and the 12 dependencies are refused with `Unconfirmed temporary artifact`. Nothing restarts the install after SIGKILL.

The Codex command `strace -f -e inject=rename:signal=KILL:when=3 python3 bundle.py install .` exited 137. The leftover file was `/opt/ugv-disarm/package/DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1/DAY 31/patches/web-manual-service/payload/production_stop/.day37-d68-gezmoon3`, recorded in the journal. Rollback restored the three Stage B pins, removed 23 added files, left the 12 dependencies unchanged, and the hidden-file inventory of both live roots contained no `.day37-` name.

## Package

`DAY 37/stage-d68/ugv-stage-cd-d68.zip` is 122522 bytes, SHA256 `6c1ea25c3f83ef23863aaa8af8f27aca02a6434c20f167ea7e2d058af477dc0a`. D6.4 remains 120569 bytes, `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`.

WSL2 results: TEST 1 through TEST 7 passed on `/var/tmp/ugv-d68`. Private logs are in `C:\Users\user\Documents\UGV-Day37-secure-20261208\targeted-fixes\` and are not in git.

LIVE INSTALLATION BLOCKED. LIVE MISSION BLOCKED. INDEPENDENT RE-ACCEPTANCE PENDING.
