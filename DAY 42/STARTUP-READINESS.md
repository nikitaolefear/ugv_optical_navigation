# ЗВІТ CODEX LOCAL | DAY42 STARTUP

13.12.2026. **STARTUP PREFLIGHT — FAIL для HOLD readiness. LIVE MOTION — BLOCKED.** Базові захисти активні, але після нового boot Pixhawk відповідає MANUAL/DISARMED. Проведено один короткий read-only snapshot.

## Live snapshot — 11:08:35 UTC

| Перевірка | Результат |
|---|---|
| SSH | PASS. Ed25519, BatchMode, StrictHostKeyChecking, IdentitiesOnly |
| Pi | Новий boot a4172e74-6f6b-43ab-b707-b104b6d91696; kernel 6.18.34+rpt-rpi-2712; uptime 101,72 с |
| FC | ATTITUDE і RC_CHANNELS 113925 мс проти 13812923 мс DAY41: uptime reset підтверджує новий FC session. HEARTBEAT 0,072 с; MANUAL (0)/DISARMED |
| UGV services | Owner 962, gateway 964, auth 1678; три active/running, NRestarts 0/0/0 |
| Serial / backend | Єдиний serial Owner 962; той самий PID слухає backend socket, ugvs2:ugv-rpc-owner 0660 |
| Stage B | Live 10/10, dependencies 5/5, recovery 2/2. IPC SHA256 c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf. Останній доказ фази — ACCEPTED на DAY41. Свіже читання root phase повернуло sudo password required |
| Safety | PWM 999/999 fresh, STOP active, trusted inhibit active, movement false, RELEASE BRAKE_SERVICE_REQUIRED, STOP RESET unavailable. ExternalNav observe-only, TX OFF/0. Механічний затиск потребує прямого підтвердження |
| USB / ресурси | 0 USB faults у доступному журналі нового boot, throttled flags 0, 35,1 °C, вільно 4 380 307 456 байтів |
| HTTPS HMI | /login HTTP 200 через pinned Root CA v2 |

Private JSON і HTTPS evidence: C:/Users/user/Documents/UGV-Day42-secure-20261213/startup/.

## Локальні напрацювання

Звірено DAY41 backup remote 46b398ce58e84b7849f9e2c7094f912755018603 і backup Cursor №2 96164f74be12c864a1a490d2c07b646319862adf. Прочитано DAY41 final і DAY42 handover. Знайдено рівно два незатрекані drafts в stage-b-install-day40. Вихідні файли залишено на місці, окремі побайтові копії та локальні SHA звірено в C:/Users/user/Documents/UGV-Day42-secure-20261213/day41-local-drafts/. Вони не входять до опублікованих кандидатів або цієї гілки.

| Draft | SHA256 |
|---|---|
| FULL-FC-READBACK-AND-BRAKE-PREPARATION.md | 78349548a6bf818da4786c11fbb4cbe5be3100a9e2c7666ae97be005c6f26516 |
| full_fc_readback.py | 8da6c15d4e794a2fd2ab4694c4989320c311e0027657f59ae29ad125a5571962 |

## Практичний порядок

1. Підтвердити фізичну фіксацію, ізоляцію C/D, фактичний затиск L/R, доступність незалежного STOP і присутність оператора. За потреби перечитати наявний phase у власному Pi SSH: **sudo /usr/bin/cat /var/tmp/ugv-stage-b-root.9dHdTRM6/phase**. За відсутності файла зберегти результат і підняти Windows evidence. Stage B повторно не встановлювати.
2. Окремо допустити штатний exclusive FC readback 1/0, після PASS окремо допустити відновлення HOLD та перевірку Owner. Current-boot допуски й докази DAY41 (readback, HOLD transition, 5MIN USB і 35MIN HOLD) не переносяться через підтверджений Pi/FC restart і MANUAL. Провести нові 5MIN USB та 35MIN HOLD лише в їхніх окремих вікнах за чинним DAY36 §§2–4. Приймання Stage B, SD method і parser залишаються чинними в отриманих межах.
3. Забезпечити SD reader та підтверджений hardware write-block, потім виконати погоджений read-only SD inventory. Live Lua identity і механічний L/R залишаються непідтвердженими. Після виконання умов WEB MANUAL потрібен окремий фізичний brake admission. BRAKE_POSITION_SENSOR_ABSENT лишається hardware blocker.
4. Закрити цільове незалежне traction acceptance та штатну Owner інтеграцію і погодити потрібні установки. Перед першим контрольованим проїздом потрібні окремі optical 2 m calibration і motion admission. Наступний крок зараз — фізичне підтвердження та допуск до readback, без команди руху.

[DAY41 final](../DAY%2041/DAY41-FINAL-REPORT.md) · [DAY42 handover](../DAY%2041/DAY42-HANDOVER.md) · [Critical path](../DAY%2041/DAY42-FIRST-MOTION-CRITICAL-PATH.md)

Тривалий recorder і фізичні операції не виконувалися. Live стан не змінювався.
