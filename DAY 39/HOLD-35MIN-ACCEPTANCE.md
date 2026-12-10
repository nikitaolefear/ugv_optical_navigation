# ЗВІТ CODEX LOCAL | DAY 39 — 35MIN HOLD ACCEPTANCE

**35MIN HOLD ACCEPTANCE — PASS.** На підставі операторського допуску проведено один read-only прогін із Windows Mykyta. Recorder і HOLD-адаптер пройшли звірку з погодженими SHA-256. Використано штатний OpenSSH identity, strict host-key і loopback GET на Pi. Локальна обгортка додала до кожної вибірки unit state, sole serial ownership, температуру й диск, застосувала межу 5 с та прив’язала першу вибірку до курсора preflight. Підписані вихідні файли recorder та адаптера залишилися незмінними.

| Показник | Результат |
| --- | --- |
| Start / end UTC | 2026-12-10 15:46:49.189631Z → 16:21:51.078736Z |
| Monotonic duration | **2102,063 с** |
| Preflight / post-test | **PASS / PASS** |
| Samples total / valid / failed | **743 / 743 / 0** |
| Maximum sample gap | **3,937 с**, заданий interval 2 с |
| HOLD / DISARMED | 743/743, custom_mode=4, DISARMED |
| Owner PID / NRestarts / serial ownership | 199312 → 199312, NRestarts 0 у всіх знімках, sole owner до, упродовж та після |
| Pi boot / FC uptime | Pi boot ID незмінний, FC uptime 10197644 → 12300644 мс за ATTITUDE у preflight/post, спільні джерела без регресу |
| HEARTBEAT min / mean / max | **0,000678 / 0,498326 / 0,997898 с** |
| USB over-current / disconnect / reset | **0 / 0 / 0**. FC reboots 0, Pi reboots 0 |
| PWM / STOP / movement / inhibit | Fresh PWM 999/999, STOP true, movement false, trusted inhibit active у кожній вибірці |
| RELEASE | Brake HOLD, web mode INACTIVE, BRAKE_SERVICE_REQUIRED, traction readiness false, BRAKE_HOLD_ONLY, reset false й відсутні активні таймери у кожній вибірці. Відсутній permit не використовувався як доказ |
| ExternalNav | TX false, sent 0 у всіх вибірках |
| Temperature | 68,1–71,9 °C, pre/post 71,4 → 69,2 °C |
| Throttled / undervoltage | 0x0 → 0x0, undervoltage 0 |
| Available disk | 5332156416 → 5332979712 bytes |
| Kernel journal | Безперервне покриття від preflight cursor через усі вибірки до post-test; USB events 0 |

Контрольні точки — перша валідна вибірка після відповідної межі.

| Хвилина | № вибірки | Monotonic seconds |
| --- | ---: | ---: |
| 5 | 107 | 301,313 |
| 10 | 213 | 601,781 |
| 15 | 319 | 900,141 |
| 20 | 426 | 1202,344 |
| 25 | 532 | 1501,984 |
| 30 | 637 | 1800,016 |
| 35 | 743 | 2102,063 |

Приватні докази збережено під `C:\Users\user\Documents\UGV-Day39-secure-20261210\hold-preparation\`: `hold-2100-20261210-174647.jsonl`, preflight/post snapshots, kernel journal summary і statistics summary. SHA-256 JSONL перевірено повторним читанням — `408b0b4c6f38a406c681c0c453656a99dd4693be68b78bcfb6adc360d6866a0b`. Сирі дані залишилися на Windows.

- **FULL POWER1 ACCEPTANCE — UNKNOWN** як підсумок усієї процедури DAY32. Цей повний прогін закрив попередню прогалину ExternalNav і підтвердив read-only post-POWER1 HOLD stability. Окремого запису фактичної POWER1 топології та фінального фізичного підтвердження в матеріалах цього прогону немає.
- **READY FOR STAGE B INSTALLATION PREFLIGHT — YES**, для окремої read-only перевірки baseline і допусків. Stage B installation цим PASS не дозволено.
- **PHYSICAL BRAKE ACCEPTANCE — NOT RUN. LIVE MOTION — BLOCKED.** PWM підтверджує команду. Під час тесту не повторювався readback або HOLD transition, Owner не перезапускався, файли Pi і Pixhawk parameters не змінювалися.

КІНЕЦЬ ЗВІТУ CODEX LOCAL
