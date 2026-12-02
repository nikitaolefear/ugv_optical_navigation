# CURSOR | DAY 32

# Незалежне приймання контрольного прогону HOLD (Codex recorder)

**Live-recorder:** лише Codex. Cursor **не** запускає власний довгий recorder.  
**Статус результатів Codex на момент підготовки:** **WAITING** (публікованого 35-хв PASS/FAIL ще немає; tip `2282ded` лише handover/підготовка).

## Вікно

**35 хвилин** безперервного спостереження після апаратної стабілізації + окремого допуску + підтвердженого HOLD/DISARMED.

## Обов’язкові критерії PASS

| # | Критерій | FAIL якщо |
|---|---|---|
| 1 | HOLD (`custom_mode=4`) увесь час | Будь-який інший mode |
| 2 | DISARMED | ARMED |
| 3 | Свіжий heartbeat на валідних знімках | Тривалий stale / втрата без ABORT-запису |
| 4 | Немає reboot FC | `time_boot_ms` регрес / BL reconnect |
| 5 | Немає reboot Pi | зміна boot_id |
| 6 | Немає USB over-current | нові kernel over-current |
| 7 | Немає USB disconnect/reconnect Pixhawk | tty/ACM topology change |
| 8 | Owner стабільний | неочікувана зміна PID / NRestarts / профіль |
| 9 | Захисти | втрата STOP latch політики*, inhibit, поява RELEASE permit, `movement_allowed=true`, `tx_enabled=true` |

\*Початковий STOP latch зафіксувати; неочікуваний **clear** = FAIL. Не вимагати зняття latch.

## Вердикти

- **PASS** — усі критерії протягом ≥35 хв на повних даних.  
- **FAIL** — порушення будь-якого рядка 1–9.  
- **ABORT** — загроза безпеці / потреба STOP / втрата ізоляції.  
- **WAITING** — прогін ще не опубліковано.  
- **INCONCLUSIVE** — прогалини даних без доказу стабільності.

## Правила даних (анти-PASS за мовчанням)

1. **Відсутність знімків ≠ PASS.** Дірка в JSONL / SSH loss → щонайменше INCONCLUSIVE; якщо накриває критерій безпеки → FAIL/ABORT.  
2. **Короткі USB-події між знімками:** при інтервалі ≥1 с recorder **може пропустити** transient over-current/disconnect. Незалежне приймання вимагає також **кінцевий** kernel/journal USB grep (Codex) або інтервал ≤0,25–0,5 с + events file. Якщо лише рідкі samples і немає post-run kernel evidence → **не PASS**.  
3. Cursor оцінює **опублікований** артефакт Codex; не дублює live USB capture.

## Після публікації Codex

Оновити цей файл або `CURSOR-CHECKPOINT.md` незалежним PASS/FAIL/INCONCLUSIVE з посиланням на Codex SHA.

КІНЕЦЬ ЗВІТУ CURSOR
