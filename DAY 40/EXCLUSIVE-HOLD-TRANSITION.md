# ЗВІТ CODEX LOCAL | DAY 40 — LIVE HOLD TRANSITION

Дата — 11.12.2026. **LIVE HOLD TRANSITION — PASS. READY FOR 35MIN HOLD ACCEPTANCE ADMISSION — YES. LIVE INSTALLATION — NOT RUN. LIVE MOTION — BLOCKED.**

Оператор підтвердив фізичну фіксацію, ізоляцію тяги, APPLY обох гальм, незалежний STOP, присутність та допуск на один перехід. Код інструменту не змінювався. Використано commit `e2d9613e80c2dcbd5abb3cdb35c469610ab6ff06`, Windows SHA-256 **5/5**, Pi inbox **5/5**, новий root staging **5/5**. Pi inbox — `/home/ugvs2/ugv-day40-hold-transition.XFp0rVZE`, root staging — `/var/tmp/ugv-day40-hold-root.22qroP71`. Сьогодні non-interactive sudo був доступний. Налаштування sudo не змінювалися.

| Показник | Результат |
| --- | --- |
| Preflight | PASS о 09:27:54.142 UTC. DAY40 readback перевірено за журналом: APPLY_ONLY=1.0, SERVICE=0.0 від 1/1, READBACK_PASS та 60 с PASS. Readback не повторювався. |
| Pi boot / serial | Boot `405333c7-30c0-45ee-aedb-6fcb3f08fd68` незмінний. Очікуваний Pixhawk if02 і backend socket підтверджено. Єдиний Owner serial до та після. |
| Owner | PID 15130 → 19508. Post-restore PID і профіль стабільні за checker, фінальний стан active/running, NRestarts=0. |
| SET_MODE / confirmation | Один запис target=1, custom_mode=4. `HOLD_HEARTBEAT_CONFIRMED source=1/1 DISARMED`. ARM не зафіксовано. Автоматичного повтору не було. |
| Post-restore | **60,707 с, 51/51 валідних вибірок**, 09:28:22.635–09:29:23.347 UTC. Фінальний read-only знімок 09:29:45.841 UTC також PASS. |
| HEARTBEAT / FC uptime | Максимум 0,975421 с. FC uptime 1480158 мс перед → 1569158 мс у завершальній вибірці → 1591158 мс у фінальному знімку. Без регресу. |
| Захисти | HOLD (4)/DISARMED, fresh PWM999/999, STOP true, trusted inhibit active, movement false, RELEASE BRAKE_SERVICE_REQUIRED, web INACTIVE, ExternalNav TX false / sent 0. |
| Journal / faults | Безперервний kernel journal cursor, 0 нових USB events, 0 FC/Pi reboots, undervoltage 0. |
| Exit | `POST_RESTORE_60S_PASS`, `HOLD_TRANSITION_PASS`, `TRANSITION_EXIT=0`. |

Приватні докази — `C:\Users\user\Documents\UGV-Day40-secure-20261211\hold-transition\`: prior readback journal, preflight, staging SHA pins, execution stdout і повний journal, post-restore JSONL, final Owner snapshot, summary та SHA256SUMS. Execution journal SHA-256 `192dcb4f451e586553639ae1b0ad83c845f6ad2acde671f1c4654ee157ea8f07`. SHA-256 маніфесту доказів `0e00afc65cb40bd4acd1925b41a2dfade210036fea22b3f5e92788a20c40590f`.

60-секундна перевірка завершена. 35MIN HOLD acceptance потребує окремого допуску й не запускалась. Install, restaging, rollback, зміни production files, PARAM_SET, ARM, RELEASE, RESET, тяга і ExternalNav TX не виконувалися. Сирові дані залишилися приватними.

КІНЕЦЬ ЗВІТУ CODEX LOCAL
