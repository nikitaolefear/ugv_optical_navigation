CODEX | DAY 31

# Підсумок 1 грудня 2026

## Фінальний read-only знімок · 16:53:37 UTC

| Показник | Результат |
| --- | --- |
| Pi | Boot ID 1ac72003-e75a-413b-8dfe-065d6ddb1abd, wlan0 192.168.110.60/24 |
| Owner і serial | active, PID 11354, єдиний знайдений власник ttyACM1. ttyACM0 вільний |
| Pixhawk | MANUAL (0), DISARMED, heartbeat віком 0.757 с |
| FC uptime | 4400656 мс, приблизно 73 хв 21 с, вік зразка 0.787 с |
| SERVO5/6 | свіжий PWM 999/999, команда APPLY |
| Захисти | STOP latched, inhibit root:root 0444 у каталозі root:root 0755. WEB INACTIVE, BRAKE_SERVICE_REQUIRED, brake_release=HOLD, активного дозволу RELEASE немає |
| Рух і ExternalNav | movement_allowed=false, tx_enabled=false, sent=0 |
| Nginx | failed, PID 0 |
| Остання USB подія | over-current і disconnect 15:40:10, bootloader 15:40:11.959, application/ttyACM1 15:40:17.130 |

UGVB_APPLY_ONLY=1 та UGVB_SERVICE=0 — історичний передстартовий readback
15:30:23, відсутній у фінальній публікації Owner. Фізичний APPLY L/R
оператор підтвердив після recovery. Нового фізичного підтвердження після
огляду немає. Оператор вирішив залишити живлення Pixhawk через USB.
Стан живлення FC та джерело over-current залишаються непідтвердженими.
Дозволи DAY 31 на новий HOLD та 35-хвилинний прогін завершені.

## Результати

| Блок | Статус |
| --- | --- |
| HOLD-only recovery | Встановлено, 11/11 PASS і ready=true о 15:30, фізичний APPLY L/R підтвердив оператор, незалежний PASS Cursor. 7 офлайн-тестів |
| Етап А зараз | BLOCKED для повторного приймання через MANUAL після reboot FC. Owner зберігає захисти |
| Перехід MANUAL → HOLD | Один дозволений перехід PASS о 11:42. Свіжий HOLD/DISARMED, канал звільнено |
| Повернення MANUAL | Reboot FC підтверджено появою bootloader і лічильником uptime. INITIAL_MODE=0 після reconnect узгоджується зі стартом MANUAL. Джерело USB over-current невідоме. DataFlash MODE reason недоступний |
| STOP | Startup latch о 15:30:24 до reboot FC. FRONT_RELEASED залишив latch активним |
| WEB MANUAL SERVICE | Офлайн-інтеграція Cursor та Codex, один Lua-власник 94/95, lease 350 мс, окремий діагностичний ліміт 15 с. 28 регресій і 4 тести HMI bridge PASS. Етап Б BLOCKED, не встановлено |
| Nginx/NM/TLS/DHCP | Cursor 47160a8, 17 SHA і 19 тестів PASS. BLOCKED до reservation .60, живого SAN, доступу до чинного CA та допуску |
| RC/ELRS | Офлайн-код, стендовий патч і тести збережено. Незалежний RC BLOCKED до локального STOP/inhibit і блокування тяги в MANUAL |
| Оптика | Pose-tap, install/rollback, 2-м записувач та аналізатор, 18 офлайн-тестів PASS. Фізичного проходу і TX не було |
| Recorder HOLD | Read-only з Windows, 4 офлайн-тести PASS. Тривалий прогін не запускався |

## Live-зміни й артефакти

На Pi встановлено лише HOLD-only launcher і drop-in, виконано daemon-reload
та старт лише Owner. Backup оригінального drop-in збережено в
/var/backups/ugv-hold-only.g9WVYk, SHA перевірено, відкат не знадобився.
На FC виконано один попередньо дозволений перехід у HOLD. Після reboot
FC повернувся в MANUAL. Параметри, INITIAL_MODE, TLS, DHCP, nginx,
WEB MANUAL і оптику не змінювали. ARM, RELEASE, тягу і TX не подавали.

На завершення штатний Owner лишився активним. Діагностичний serial,
recorder, активний RELEASE або lease і незавершені live-транзакції
Codex відсутні.

- [Recovery, верифікатор і rollback](hold-only-recovery/README.md), [журнал та 11/11](integration/STAGE-A-DIAGNOSTICS.md)
- [WEB HMI, збірка, SHA і rollback](integration/README.md), [приймальні критерії](INSTALL-ACCEPTANCE-GATES.md), [картка оператора](OPERATOR-ACCEPTANCE-CHECKLIST.md)
- [RC/ELRS](rc-integration/README.md), [pose-tap](pose-tap/README.md)
- [USB/POWER і recorder](integration/USB-POWER-DIAGNOSTICS.md), [докази reboot](integration/HOLD-MODE-ROOT-CAUSE.md)
- [Nginx/NM/TLS/DHCP](integration/NGINX-PREFLIGHT.md), [етап Б](integration/STAGE-B-PREFLIGHT.md)
- [Checkpoint](CODEX-CHECKPOINT.md), [передача DAY 32](CODEX-DAY32-HANDOVER.md)

У Git збережено 85 файлів DAY 31. Нових приватних або великих
артефактів для перенесення до Windows немає. Сирі журнали й ключі не
публікували. Чинний rollback на Pi збережено. Майбутні сирі файли
зберігати в захищеній директорії Windows з MANIFEST/SHA256.
Фінальний SHA — коміт із цим звітом. Lunch backup лишається окремим.

КІНЕЦЬ ФІНАЛЬНОГО ЗВІТУ CODEX | DAY 31.
