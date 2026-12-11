# ЗВІТ CODEX LOCAL | DAY 40 — 35MIN HOLD ACCEPTANCE RETRY

**35MIN HOLD ACCEPTANCE RETRY — PASS. CURRENT BOOT HOLD GATE — PASS. LIVE INSTALLATION — NOT RUN. LIVE MOTION — BLOCKED.**

Виконано один окремо допущений 2100-секундний read-only прогін. Попередній FAIL збережено окремо. Дублів recorder на Windows не виявлено. Windows launch lock утримувався під час прогону. Коротка діагностика, exclusive readback і HOLD transition не повторювалися.

| Перевірка | Результат |
| --- | --- |
| Підготовка | SHA-256 [Windows streaming adapter](hold_local_stream.py) — `73e322b5f574802a7c0bb6297100beb653eb4bc7bfc425e38b1bce29cf1de23b`. Pinned recorder і RELEASE checker звірено з worktree `e2d9613e80c2dcbd5abb3cdb35c469610ab6ff06`. Початок прив’язано до перевіреного попереднього знімка. |
| Архітектура | Одна strict-host-key SSH-сесія. Монотонний цикл 2 с на Pi, ліміт проміжку 5 с, JSONL стрімиться на Windows. |
| Start / end / post UTC | 2026-12-11 11:04:09.320Z → 11:39:09.575Z, фінальний snapshot 11:39:09.824Z. |
| Duration / total / valid / failed | **2100,251 с / 1051 / 1051 / 0**, додатковий post snapshot PASS, exit 0. |
| Maximum sample gap | **2,216 с** за ліміту 5 с. |
| Owner / FC | PID 19508, NRestarts 0, sole serial ownership, HOLD custom_mode=4, DISARMED. Pi boot `405333c7-30c0-45ee-aedb-6fcb3f08fd68` незмінний. FC uptime 7255158 → 9355158 мс без регресу. |
| HEARTBEAT | Min/mean/max **0,069783 / 0,284477 / 0,405084 с**. |
| Захисти | Fresh PWM999/999, STOP true, inhibit active, movement false, brake HOLD, web INACTIVE, BRAKE_SERVICE_REQUIRED, traction readiness false / BRAKE_HOLD_ONLY, reset false, активні RELEASE timers відсутні. ExternalNav TX false / sent 0. |
| USB / reboots / voltage | Kernel journal безперервний від baseline до post snapshot. Over-current, disconnect, reset, FC reboot, Pi reboot та undervoltage — 0 у покритому вікні. |
| Температура / диск | Min/max 70,8–75,2 °C, start/post 71,4 → 73,6 °C. Throttled flags 0x0. Диск 3684352000 → 3687608320 bytes. |

Контрольні точки 5, 10, 15, 20, 25, 30 і 35 хв пройдено на вибірках **151, 301, 451, 601, 751, 901, 1051**.

Приватний Windows JSONL — `C:\Users\user\Documents\UGV-Day40-secure-20261211\hold-acceptance\hold-local-2100-20261211-130408.jsonl`, SHA-256 `34db313cf040ba656fb9722cdecbbfcf073c5dfeab7b803fe15995b12a251071`. Evidence manifest SHA-256 `288c82286b868379f5d66e9d3ec43856b58afbd93a5d9009c600261b3ca25e08`. У GitHub лише звіт та точний код адаптера.

**READY FOR OPERATOR INSTALLATION ADMISSION — YES, для окремого розгляду допуску.** Потрібні fresh installation preflight, погоджений консистентний mutable state backup і окремий install-допуск. PHYSICAL BRAKE ACCEPTANCE — NOT RUN. Pi і Pixhawk у цьому прогоні не змінювалися, Owner не перезапускався.
