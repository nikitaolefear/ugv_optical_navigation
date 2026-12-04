# CURSOR | DAY 32

# Оцінка recorder Codex (`record_hold_stability.py`) щодо коротких USB-подій

**Джерело:** `origin/codex/day31-brakes-integration` · `DAY 31/integration/record_hold_stability.py`  
Cursor **не** створює другий recorder і **не** запускає live-прогін.

## Як зараз покривається журнал

| Механізм | Поведінка |
|---|---|
| Вибірка | SSH → remote `--sample`; default `--interval` 2.0 s (допуск 0.5–5) |
| Kernel USB | Кожен sample: `journalctl -k -b --since '20 seconds ago' -o json` |
| Дедуп | `__CURSOR` у `seen` — повтор тієї ж події не двічі FAIL |
| Провал журналу | `usb_events is None` → `usb_journal_unavailable` → **FAIL** (добре) |
| Велика дірка samples | `gap > 10` → `sample_gap` → **FAIL** |
| SSH loss | `ssh_or_sample_lost` → exit 1 |
| Pi/FC reboot | `pi_boot_changed` / `fc_uptime_regressed` |
| HOLD/захисти | `hold_or_protection_invalid` / `telemetry_invalid` |

## Чи може короткий USB disconnect/over-current залишитись непоміченим?

**При справному journalctl і interval ≤ 5 s — зазвичай ні:** вікно `--since 20 seconds ago` перекриває інтервал вибірки з запасом; наступний успішний sample повинен побачити подію й новий `__CURSOR`.

**Залишкові діри (повний PASS заборонений, якщо вони не закриті доказами):**

1. **`fc_uptime_ms` береться з `diag.rc.time_boot_ms` лише якщо `pwm.rc_state == FRESH`.** Порожній RC (як у DAY 31 після reboot) → uptime може бути `None` → регрес FC **не** детектиться цим полем; покладання лише на USB journal.  
2. Якщо `journalctl` повернув stderr (неповний журнал) — sample падає; добре. Але якщо MESSAGE не матчить regex (`over-current|USB disconnect|...`) — подія проковтнеться.  
3. **Journal rotation / truncate** у межах boot рідко; `-b` обмежує поточним boot — Pi reboot ловиться `boot_id`, не курсором попереднього boot.  
4. Немає **persistent journal cursor** між samples (лише `--since 20s` + in-memory `seen`): при `interval` 5 s і збої годинника теоретичний край, але 20 s window є основним захистом.  
5. Відсутність рядків у JSONL / SSH loss **вже FAIL**, не PASS — зберегти це правило незалежного приймання.

## Мінімальні рекомендації Codex

1. Для контрольного прогону ставити `--interval 1.0` (або 0.5), не 5.  
2. Додати/зберігати **останній `__CURSOR`** і запитувати `journalctl -k -b --after-cursor ...` (або еквівалент), щоб не залежати лише від wall-clock `20 seconds ago`.  
3. Берегти FC uptime з **HEARTBEAT `time_boot_ms`**, не тільки з RC snapshot (інакше reboot без RC каналів слабко видимий).  
4. Post-run: один повний `journalctl -k -b` grep USB за вікно прогону як доказ без дірок.  
5. Розширити offline тести: synthetic over-current з курсором між двома samples при interval=2; empty RC + uptime regression; journal stderr → unavailable.

## Висновок для приймання

Короткі USB-події **в принципі покриті** 20 s journal window, **але** повний PASS 35-хв прогону вимагає: успішні journal samples без `usb_journal_unavailable`, без `sample_gap`, плюс бажано HEARTBEAT-based FC uptime.  
**Відсутність доказів ≠ PASS.**

КІНЕЦЬ ЗВІТУ CURSOR
