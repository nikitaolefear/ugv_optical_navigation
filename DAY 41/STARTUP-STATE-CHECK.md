# DAY41 — STARTUP STATE CHECK

Дата 12.12.2026. Baseline: backup/ugv-day40-20261211-local-codex @ 158d45cd7fa420a4f6519ea38c9f47464570e3a1, підтверджено через git ls-remote. Stage B програмно прийнято у DAY40, а новий startup gate **FAIL**: Pixhawk зараз MANUAL/DISARMED.

| Перевірка | Результат |
|---|---|
| Windows SSH | PASS. Ed25519, BatchMode, IdentitiesOnly, StrictHostKeyChecking |
| Pi boot / kernel / uptime | bb644826-93ac-4107-9403-bb0d58db7583, 6.18.34+rpt-rpi-2712, 306,5 с о 12:32:55 UTC |
| Pi reboot | YES. Попередній boot 405333c7-30c0-45ee-aedb-6fcb3f08fd68 |
| Pixhawk reboot | YES за регресією двох узгоджених FC uptime джерел ATTITUDE і RC_CHANNELS: 20 244 918 → 690 923 мс. Точний час і причина перезапуску невідомі |
| Owner і служби | Owner 972, gateway 974, auth 1386. Усі три active/running, NRestarts=0 |
| Serial / backend | Єдиний serial owner 972, Pixhawk if02. Backend socket ugvs2:ugv-rpc-owner, 0660, active listener PID 972 |
| FC стан | MANUAL (0)/DISARMED, heartbeat age 0,152 с, PWM 999/999 fresh |
| Захисти | STOP active, trusted inhibit active, movement_allowed=false, RELEASE BRAKE_SERVICE_REQUIRED, STOP RESET unavailable |
| ExternalNav | observe-only, tx_enabled=false, sent=0 |
| HTTPS | /login HTTP 200 через pinned Root CA v2 |
| USB | Журнал поточного boot прочитано, 627 рядків; over-current/disconnect/reset і undervoltage повідомлень не знайдено. Старий cursor відсутній після зміни boot, покриття інтервалу між boot не підтверджено |
| Disk free | 3 623 768 064 bytes |
| Stage B live integrity | Candidate 10/10, dependencies 5/5, recovery 2/2. IPC SHA256 c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf |
| Transaction state | Останній перевірений ACCEPTED — DAY40, Windows evidence збережено. Свіжий live readback root-файла заблоковано sudo password requirement |

Подальші допуски: свіжий FC parameter baseline, окремий допуск на штатний MANUAL → HOLD, post-restore перевірка і ready=true на цьому boot. Через виявлені reboot та зміну mode не переносити DAY40 HOLD admission на новий boot. Чинний DAY36 runbook вимагає окремий короткий USB stability gate перед новим HOLD stability window. Питання тривалого HOLD розглядати лише після відновлення HOLD, якщо цього вимагає поточний наступний gate. Stage B повторно не встановлювати. [DAY36 runbook](../DAY%2036/POST-POWER1-EXECUTION-RUNBOOK.md) · [DAY40 checkpoint](../DAY%2040/DAY40-FINAL-REPORT.md)

Приватні startup JSON, journal/ownership і HTTPS evidence: C:/Users/user/Documents/UGV-Day41-secure-20261212/startup/. Поточний startup check був read-only. Фізичний тест, service restart і profile change не виконувалися.
