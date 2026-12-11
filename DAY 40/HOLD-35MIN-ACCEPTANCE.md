# ЗВІТ CODEX LOCAL | DAY 40 — 35MIN HOLD ACCEPTANCE

**35MIN HOLD ACCEPTANCE DAY40 — FAIL. CURRENT BOOT INSTALLATION GATE — FAIL. READY FOR OPERATOR INSTALLATION ADMISSION — NO.** Recorder зупинився за обов'язковим лімітом проміжку між вибірками. Автоматичного повтору не було.

| Показник | Результат |
| --- | --- |
| Start / end UTC | 2026-12-11 09:37:18.172422Z → 10:07:02.004420Z |
| Monotonic duration | **1783,766 с** з потрібних 2100 |
| Preflight | PASS. Strict Windows SSH identity, pinned tools SHA256 2/2, стороннього Windows recorder не виявлено. Journal cursor та FC uptime зв'язані з останнім DAY40 post-restore. |
| Samples total / valid / failed | **642 / 641 / 1**, recorder exit **1** |
| Maximum sample gap | **5,078 с** між 1778,688 і 1783,766. Gate ≤5 с, подія `sample_gap_over_5s`. |
| HOLD / DISARMED | У всіх записаних знімках HOLD=4, DISARMED. Повний 2100-секундний інтервал не підтверджено. |
| Owner / boot | PID 19508, NRestarts 0, sole serial owner у вибірках і follow-up. Pi boot `405333c7-30c0-45ee-aedb-6fcb3f08fd68` незмінний. |
| FC uptime / HEARTBEAT | 2043158 мс у preflight → 3825158 мс на момент зупинки. На валідних вибірках HEARTBEAT min/mean/max **0,000741 / 0,502693 / 1,001266 с**. |
| Захисти | Fresh PWM999/999, STOP true, inhibit active, movement false, RELEASE contract true, ExternalNav TX false / sent 0 на записаних знімках. Фізичне brake acceptance не виконувалося. |
| USB / reboots / undervoltage | USB events 0, FC/Pi reboot evidence 0, flags 0x0 до, на момент зупинки та у follow-up. |
| Temperature | **70,3–75,2 °C** серед валідних вибірок. Preflight 71,9 °C, остання вибірка 73,6 °C, окремий follow-up 72,5 °C. |
| Disk | 3687870464 bytes preflight, 3686416384 на момент зупинки, 3684896768 у follow-up. |
| Kernel journal coverage | Підтверджено через recorder до останньої вибірки. Початковий post-test snapshot не отримано через SSH timeout. Окремий read-only follow-up о 10:51:35.622 UTC прочитав журнал з останнього курсора без USB events. Він не заповнює пропуск вимірювань. |

| Контрольна точка | Валідна вибірка | Монотонний час |
| --- | ---: | ---: |
| 5 хв | 109 | 301,031 с |
| 10 хв | 217 | 600,563 с |
| 15 хв | 326 | 901,906 с |
| 20 хв | 433 | 1200,359 с |
| 25 хв | 541 | 1501,047 с |
| 30 хв | Не досягнуто | — |
| 35 хв | Не досягнуто | — |

Recorder і adapter залишилися за прийнятими SHA. Використано observer-side обгортку для unit state, sole ownership, температури, диска та fail-closed 5-секундного gate. Причина збільшення проміжку не встановлена. Пізніший стан Pi підтвердив HOLD/DISARMED, PID 19508, NRestarts 0, sole serial ownership і всі основні захисти. Він не змінює FAIL.

Stage B ZIP, staged manifest і SHA256SUMS мають попередні pinned digests. Restaging та install не виконувалися. Перед новим 35MIN прогоном необхідний окремий допуск і розбір надійності інтервалу вибірок. **MUTABLE STATE BACKUP — PENDING. LIVE INSTALLATION — NOT RUN. PHYSICAL BRAKE ACCEPTANCE — NOT RUN. LIVE MOTION — BLOCKED.**

Приватні докази — `C:\Users\user\Documents\UGV-Day40-secure-20261211\hold-acceptance\`, включно з JSONL, preflight, post-test error, follow-up snapshot, journal/summary та checkpoint statistics. JSONL SHA-256 `75d451ba1763595343989fa94a7cc8e0e5ada93eda20532a37da7893bf84b778`; evidence manifest SHA-256 `158db51995ef4b1a71ef15712a4ef4904cd3d693c96e8bf2333a22bf8a6853b7`.

Raspberry Pi та Pixhawk використовувалися лише для read-only спостереження. Owner не перезапускався. Команди керування, записи на Pi й повторний прогін не виконувались.
