# DAY 42 — COMMIT INDEX

Дата: 13.12.2026.
Документальний індекс. Feature-гілки збережені. Merge у `main` не виконувався. Force push не виконувався. Гілки і worktrees не видалялись.
Неперевірене ПЗ не зводилось в один production candidate.

Репозиторій: `nikitaolefear/ugv_optical_navigation`.

Прийнятий стан до closeout: `feature/ugv-day42-stop-traction-cutoff` = `2f78ba1fcab440b07badbc3978402e3439bad6c3`.
Документальний closeout: `017cf7e90f08ae1c1f4b483d891d66e7a789cced`.
Pin verified SHA: `fe48408bb06413473bc9980d0c523b17c1b7c7a5`.
Фінальний documentary backup: `backup/ugv-day42-20261213-final` = `fe48408bb06413473bc9980d0c523b17c1b7c7a5` після fast-forward.

## DAY42 feature refs

Local і remote SHA звірені 13.12.2026 після `git fetch` і `git ls-remote`.

| Робота | Потік | Гілка | Local SHA | Remote SHA | Вердикт |
| --- | --- | --- | --- | --- | --- |
| Startup | CODEX LOCAL | `feature/ugv-day42-startup` | `d704f94c9b2607e8f238ebcfd45359d420312761` | `d704f94c9b2607e8f238ebcfd45359d420312761` | Новий boot. HOLD preflight FAIL. Захисти активні. |
| HOLD restore / 5MIN USB | CODEX LOCAL | `feature/ugv-day42-hold-acceptance` | `844831b7b87dc059e921367eabab2935bc55ec7d` | `844831b7b87dc059e921367eabab2935bc55ec7d` | HOLD відновлено. 5MIN USB PASS. Перший post-restore guard FAIL збережений. |
| ELRS connection | CODEX LOCAL | `feature/ugv-day42-elrs-connection-check` | `d0e58f5b2ff6ecdfc178db81be97e268e79bd227` | `d0e58f5b2ff6ecdfc178db81be97e268e79bd227` | Live ELRS PASS. RC MANUAL BLOCKED. |
| RC practical configuration | CURSOR №1 | `feature/ugv-day42-rc-practical-configuration` | `63ebc9fc38681d9d52bacb6fd51a5fef76907ae8` | `63ebc9fc38681d9d52bacb6fd51a5fef76907ae8` | Readback 92/92 PASS. PARAM_SET PASS. Карта SA/SB/SC/SD PASS. ELRS failsafe PASS. |
| First-motion completion | CURSOR №2 | `feature/ugv-day42-first-motion-completion` | `287013399e0c12130be8ea161fa63f791f87d2a1` | `287013399e0c12130be8ea161fa63f791f87d2a1` | Офлайн пакет. Live install не допущений. |
| Existing-hardware commissioning | CURSOR №2 | `feature/ugv-day42-existing-hardware-commissioning` | `7c62f2f8b279c7f67ce135e1e97ad8fda2b2536d` | `7c62f2f8b279c7f67ce135e1e97ad8fda2b2536d` | `TRACTION.lock`, traction flag off. Live install не виконувався. |
| Practical architecture | CODEX CLOUD | `feature/ugv-day42-practical-architecture` | `bb627f390c45446b3e7b0eb9893d94c46ac47da2` | `bb627f390c45446b3e7b0eb9893d94c46ac47da2` | Архітектурне рішення. Рух не допущений. Локальний tracking ref створено без checkout. |
| Native MANUAL commissioning | CODEX CLOUD | `feature/ugv-day42-native-manual-commissioning` | `20fe2e01b1ae6c4a20826dd7a675a5c9cfbcd9cd` | `20fe2e01b1ae6c4a20826dd7a675a5c9cfbcd9cd` | Cloud preflight без live RC. RC MANUAL BLOCKED. Локальний tracking ref створено без checkout. |
| STOP traction-cutoff до closeout | CURSOR №1 | `feature/ugv-day42-stop-traction-cutoff` | `2f78ba1fcab440b07badbc3978402e3439bad6c3` | `2f78ba1fcab440b07badbc3978402e3439bad6c3` | Cutoff встановлений. Persist після reboot підтверджений. Фізичний STOP прийнятий. VESC телеметрія відсутня. LIVE MOTION BLOCKED. |
| Final closeout | CURSOR №1 | `feature/ugv-day42-stop-traction-cutoff` | `017cf7e90f08ae1c1f4b483d891d66e7a789cced` | `017cf7e90f08ae1c1f4b483d891d66e7a789cced` | Документальне закриття DAY42. Нових live-дій не було. |
| Pin verified SHA | CURSOR №1 | `feature/ugv-day42-stop-traction-cutoff` | `fe48408bb06413473bc9980d0c523b17c1b7c7a5` | `fe48408bb06413473bc9980d0c523b17c1b7c7a5` | Зафіксовано verified backup SHA. Backup fast-forward без force. |

Прийняті попередні SHA не переписуються. Наступний документальний запис не підставляє власний tip SHA.

## Backup refs

| Ref | Local SHA | Remote SHA | Роль |
| --- | --- | --- | --- |
| `backup/ugv-day42-20261213-midday` | `63ebc9fc38681d9d52bacb6fd51a5fef76907ae8` | `63ebc9fc38681d9d52bacb6fd51a5fef76907ae8` | Обіднє збереження. Локальний ref був `03ecd7404776f577d949512ec8d97129d43495d3` і fast-forward до remote. |
| `backup/ugv-day42-20261213-final` | `fe48408bb06413473bc9980d0c523b17c1b7c7a5` | `fe48408bb06413473bc9980d0c523b17c1b7c7a5` | Фінальний documentary backup DAY42 після pin fast-forward. |
| `backup/ugv-day41-20261212-final` | `46b398ce58e84b7849f9e2c7094f912755018603` | той самий на момент DAY41 closeout | База DAY42. |
| `backup/ugv-day41-20261212-cursor2` | `96164f74be12c864a1a490d2c07b646319862adf` | той самий на момент DAY41 | CURSOR №2 DAY41 closeout. База first-motion. |
| `main` | `da29dd7d69333b7055c2aa26d1040a291973d80e` | `da29dd7d69333b7055c2aa26d1040a291973d80e` | Не змінювався. Не зливався. |

Окремої DAY42 CODEX LOCAL backup-гілки немає. CODEX LOCAL робота збережена на startup / HOLD / ELRS feature refs.
Окремої DAY42 CURSOR №2 backup-гілки немає. CURSOR №2 робота збережена на first-motion і existing-hardware feature refs.
Окремої DAY42 CODEX CLOUD backup-гілки немає. CODEX CLOUD робота збережена на practical-architecture і native-manual feature refs.

## Документи за компонентами

| Компонент | Документ | Гілка |
| --- | --- | --- |
| Startup | `DAY 42/STARTUP-READINESS.md` | startup / hold / rc / stop |
| HOLD restore і 5MIN USB | `DAY 42/HOLD-RESTORATION-AND-ACCEPTANCE.md` | hold / rc / stop |
| RC readback 92/92 | `DAY 42/RC-PRACTICAL-CONFIGURATION.md` | rc / stop |
| PARAM_SET і rollback | `DAY 42/RC-PARAM-WRITE.md`, `DAY 42/RC-PARAM-ROLLBACK.json` | rc / stop |
| Карта пульта | `DAY 42/TX-CONTROL-MAP.md` | rc / stop |
| ELRS connection | `DAY 42/ELRS-CONNECTION-CHECK.md` | elrs / rc / stop |
| ELRS practical / failsafe | `DAY 42/ELRS-PRACTICAL-CONTROL-CHECK.md` | rc / stop |
| Midday save | `DAY 42/DAY42-MIDDAY-REPORT.md`, `DAY 42/DAY42-AFTER-LUNCH-HANDOVER.md` | rc / stop |
| First-motion | `DAY 42/FIRST-MOTION-IMPLEMENTATION-COMPLETION.md` | first-motion / commissioning / cloud |
| Existing hardware | `DAY 42/EXISTING-HARDWARE-COMMISSIONING.md` | commissioning / cloud |
| Architecture | `DAY 42/PRACTICAL-ARCHITECTURE-DECISION.md` | practical-architecture / native-manual |
| Native MANUAL | `DAY 42/NATIVE-MANUAL-COMMISSIONING.md` | native-manual |
| STOP cutoff | `DAY 42/STOP-TRACTION-CUTOFF.md` | stop |
| Persist | `DAY 42/PERSIST-CUTOFF-PROCEDURE.md` | stop |
| VESC power-on | `DAY 42/VESC-POWER-ON-PROCEDURE.md` | stop |
| VESC telemetry absence | `DAY 42/VESC-TELEMETRY-INTERFACE.md` | stop |
| Drive acceptance | `DAY 42/DRIVE-ACCEPTANCE-PROCEDURE.md`, `DAY 42/DRIVE-ACCEPTANCE-ACTIONS.md` | stop |
| Final closeout | `DAY 42/DAY42-FINAL-REPORT.md`, цей індекс, `DAY 42/DAY43-HANDOVER.md`, `DAY 42/DAY43-VESC-COMMISSIONING-PLAN.md` | stop після closeout |

`DAY 42/RC-SHA256SUMS` фіксує RC/midday файли на момент обіднього збереження. Фінальні closeout-документи в той список не входять.

## Локальні worktrees DAY42

| Worktree | Гілка | HEAD до closeout | Стан |
| --- | --- | --- | --- |
| `C:/Users/user/UGV-Day30/day42-rc-practical-configuration` | `feature/ugv-day42-stop-traction-cutoff` | `2f78ba1fcab440b07badbc3978402e3439bad6c3` | CLEAN |
| `C:/Users/user/UGV-Day30/day42-startup` | `feature/ugv-day42-elrs-connection-check` | `d0e58f5b2ff6ecdfc178db81be97e268e79bd227` | CLEAN |
| `C:/Users/user/UGV-Day30/day42-first-motion-completion` | `feature/ugv-day42-existing-hardware-commissioning` | `7c62f2f8b279c7f67ce135e1e97ad8fda2b2536d` | CLEAN |

Інші worktrees не видалялись.

## Незакомічені локальні файли

DAY42 worktrees незакомічених файлів не мали. Окремий save-branch для DAY42 WIP не створювався, бо WIP уже був у прийнятих комітах або в документах.

Історичні untracked файли не комітились у прийняті кандидати і не видалялись. Побайтові копії:

`C:\Users\user\Documents\UGV-Day42-secure-20261213\final-closeout\uncommitted-preserved\`

| Файл | SHA256 |
| --- | --- |
| `stage-b-install-day40/DAY 41/FULL-FC-READBACK-AND-BRAKE-PREPARATION.md` | `78349548a6bf818da4786c11fbb4cbe5be3100a9e2c7666ae97be005c6f26516` |
| `stage-b-install-day40/DAY 41/full_fc_readback.py` | `8da6c15d4e794a2fd2ab4694c4989320c311e0027657f59ae29ad125a5571962` |
| `integration-d67/DAY 40/hold_local_stream.py` | `73e322b5f574802a7c0bb6297100beb653eb4bc7bfc425e38b1bce29cf1de23b` |
| `wt/DAY 30/_tmp_analyze_1956.py` | `8053a590f84321d9af19f9627873090b9c64aa8a263680e3ebf78d61379e3e23` |
| `wt/DAY 30/_tmp_audit_1956.py` | `d59614d9eada8cc86503ef31317b2b0a87ac633968c8fbb76e0d434b09edf1d0` |
| `wt/DAY 30/_tmp_run_cycle_1956.sh` | `f4e32fc297fb5ed46bd3d0ea2ccd3d6bed5fa3d12be69c79ae554ed5d502bbf1` |
| `wt/DAY 30/_tmp_safe_status.py` | `4c9987e10503f6c3f3b5b7f9a454918eb9d7abc93b292b25a1206b37740188fb` |
| `wt/DAY 30/cycle.out` | `95a819839c68d01fe5bc976bf11fc183bd195ead54e1635d024ade2f8fea03b3` |
| `wt/DAY 30/postflight.json` | `84652a847bb0a8fd7fc86a6686f594586a06de11dd4cf094fcf1a098557fff09` |
| `wt/DAY 30/preflight.json` | `c930a61964eff6a494325c7804fb0f66b28203bedbd55cd7d9cff7c55eb9b3bd` |
| `wt/DAY 30/ugv-day30-web-no-elrs-pwm-1796061360.jsonl` | `4a15811e8b4cbaef062dfaf1bf90bc524a5c655204925b4fbba5751602377393` |

Ці копії лишаються на Windows. У Git вони не входять.

## Windows evidence

`C:\Users\user\Documents\UGV-Day42-secure-20261213\`

Фінальний read-only зріз:

- `final-closeout\final-readonly-snapshot.txt`
- SHA256 `eebbfd04fb0370e11d66c1c6f41dd3d32ccb08730ad16da5d6647630ab60cbb2`

Приватні журнали, credentials і Windows evidence в Git не завантажувались.
