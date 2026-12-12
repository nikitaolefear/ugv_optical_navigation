# DAY 41 — COMMIT INDEX

Documentary index only. Feature branches are preserved. No merge to `main`. No force push. No branch deletion. Unverified software is not combined into one production candidate.

Repository: `nikitaolefear/ugv_optical_navigation`.

Final documentary backup: `backup/ugv-day41-20261212-final` at `df78d09410eb3bf1f3fddd8632b0b59a6c9813ac`.

## DAY41 feature refs

| Work | Branch | SHA | Verdict |
|---|---|---|---|
| Startup / HOLD restore | `feature/ugv-day41-startup-brake-service-readiness` | `c25b93194e8415af1bb4259a31dd6d42a09aa5d5` | Startup FAIL then HOLD restored. Report `STARTUP-STATE-CHECK.md`, `RESTORE-HOLD-AND-FC-READBACK.md`. Boot-recovery commit `81b2a0b79b2338b1391ab7cabe2e2372d581a4f0`. |
| 5MIN USB | Windows evidence, cited by HOLD retry and live readback | evidence `15d60c33a0ad49836912a717909e9fa0c51c7ed477bd8083072e7165ce052b52` | 212/212 PASS on boot `bb644826-93ac-4107-9403-bb0d58db7583`. No separate DAY41 git report. |
| 35MIN HOLD initial FAIL | Windows evidence, preserved in retry report | evidence `71f1dfadb7ab056d0f9d76ec1f6c976e3a8b400582196a0d1020181a8af7809a` | FAIL at 1341.474 s, gap 9.121 s, `HEARTBEAT_STALE`. Unchanged. |
| 35MIN HOLD retry PASS | `feature/ugv-day41-hold-35min-retry` | `c74ce9764eeaab118b5ddcb5c383d9c29386d0b4` | 1051/1051, 2100.230 s, max gap 2.239 s, USB errors 0. Evidence `c7e4ed7e188f61a96f755e53dae6893a2fe75c493e30d1d26c446b9abaa91b2d`. |
| Stage B current state | installed DAY40, observed DAY41 | IPC `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf` | Transaction ACCEPTED. Not reinstalled. |
| D6.12 independent acceptance | `feature/ugv-day41-d612-independent-acceptance` | `ec5fccda2db02851d5e3beb0693c66c4d85bd962` | FAIL. Candidate `a18bb6037dfaa5da47cf3d584898c4f507de5b70`. |
| D6.13 corrections | `feature/ugv-day41-stage-d613-targeted-fixes` | `4adff5ee5730c003fe5684342976be0fb820caa0` | Offline corrections published. Independent D6.13 acceptance not recorded. Not installed. |
| WEB MANUAL preparation | `feature/ugv-day41-web-manual-preparation` | `1413b46624555397b176dabe61e3127e416cee4e` | Offline package. Not installed. |
| WEB MANUAL independent acceptance | `feature/ugv-day41-web-manual-independent-acceptance` | `e6fcc53ee0496f170a9d39b1b2ba16086a7a000e` | FAIL. Historical report unchanged. |
| Freshness fix | `feature/ugv-day41-web-manual-freshness-fix` | `a4ee0bb6dfa93bda04d7d80e618804271a50efd6` | Freshness defects closed offline. |
| Remaining blockers fix | `feature/ugv-day41-web-manual-freshness-fix` tip | `9296d5c4e549d38a2e95c3f61057d94131df2d57` | Firmware, extra Lua, PARAM_SET echo, session floor. Frozen pin `9325251d…` remains FAIL by design. |
| WEB MANUAL final re-acceptance | `feature/ugv-day41-web-manual-final-reacceptance` | `bf769b40f7f5362bc01b0d35456e4f3f8c410493` | Offline package PASS. Live activation NO. |
| Full live FC readback | `feature/ugv-day41-full-live-fc-readback` | `60e88ed7d49bff4e2398bcccc54764f6efe575ec` | FAIL-CLOSED on MAVFTP listing. Seven parameters confirmed. Lua unread. HOLD restored. |
| MAVFTP parser fix | `feature/ugv-day41-mavftp-parser-fix` | `bb701521a7c4989c50b54909b98efa3a0cb54a08` | Parser candidate. |
| MAVFTP independent acceptance | `feature/ugv-day41-mavftp-parser-independent-acceptance` | `eef1e736ce7c092831bb8474301e1b7eadfb0ec2` | Parser PASS. Full FC readback BLOCKED. Retry admission NO. |
| Lua directory completeness | `feature/ugv-day41-lua-directory-completeness` | `e01561e3c77fb4b99977661b43f8eb65b473c9bc` | Listed identity separated from unprovable MAVFTP executable inventory. |
| SD inventory acceptance | `feature/ugv-day41-sd-inventory-independent-acceptance` | `242ebc9b909c450a4aa8e88df7bd4c5faac44059` | Method PASS. Live inventory not run. |
| SD inventory execution | this closeout | BLOCKED | No card reader and no confirmed hardware write-block. Pixhawk not powered down. |
| Real traction implementation | `feature/ugv-day41-real-traction-implementation` | impl `7c791d5c2a30956444c79960e7342495b9243518`; pin `f5d121c68c2d2165e08b7757b3ae36bfc3824e0d` | Offline transport. 21/21. |
| Production traction integration | same branch, candidate pin | `b01f16f7a75bbd23e43f7efee1465a471fa70ced` | Offline integration. Developer 43/43 PASS. Not installed. |
| Traction independent acceptance | none published | none | NOT RUN. No independent SHA. CURSOR №2 handover lists it as DAY42 item 1. |
| CURSOR №2 closeout | `backup/ugv-day41-20261212-cursor2` and traction branch tip | `96164f74be12c864a1a490d2c07b646319862adf` | Closeout `c08add255f54ec3053084e223f0bc7cba9486861`. Reports `CURSOR2-FINAL-REPORT.md`, `CURSOR2-DAY42-HANDOVER.md`. |

## Other preserved refs

| Ref | SHA | Role |
|---|---|---|
| `backup/ugv-day40-20261211-local-codex` | `158d45cd7fa420a4f6519ea38c9f47464570e3a1` | Last published CODEX LOCAL closeout. No DAY41 CODEX LOCAL branch found. |
| CODEX CLOUD DAY41 | none | No DAY41 CODEX CLOUD branch found on `origin`. |
| `main` | `da29dd7d69333b7055c2aa26d1040a291973d80e` | Unchanged. Not merged. |
| `feature/ugv-day38-stage-d612-startup-completion` | `21e273120d89585a742c094e0e1cf136b79a21f6` | D6.12 startup completion branch. Independent D6.12 acceptance remains FAIL. |

## Manifests and reports

- `DAY 41/WEB-MANUAL-INSTALL-MANIFEST.json` on the WEB MANUAL / readback / completeness trees. `"installed": false`.
- `DAY 41/SHA256SUMS` on those trees. Completeness package SHA256 `b5378fc3201e0a98680ed5258ba9b412eb7bc94e857d73556be6ea95d2230515`.
- D6.13 zip SHA256 `31449ffd2e058ba223bf57680d6a4311ad3c50117864acaa6e02d07766e30c2a`.
- D6.12 zip SHA256 `9f96fdff0fa766a8e8274e176b82cc49929f429a907904ad875187d63d010e2b`.
- Traction reports: `DAY 41/REAL-TRACTION-IMPLEMENTATION.md`, `DAY 41/REAL-TRACTION-INTEGRATION.md` on `b01f16f` / `96164f7`.

## Windows evidence

`C:\Users\user\Documents\UGV-Day41-secure-20261212\`

Private evidence stays on Windows. It is not copied to the Pi and is not committed.
