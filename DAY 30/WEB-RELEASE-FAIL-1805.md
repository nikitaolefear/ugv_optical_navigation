# Діагностика FAIL фізичного WEB RELEASE (18:05) + офлайн-фікс

**Статус:** діагностика + офлайн-патч готові; **встановлено** на Pi; див. WEB-RELEASE-FAIL-1805-INSTALL.md.  
**Фізичний RELEASE / ARM / тяга:** не виконувались у цьому кроці.

## 1. Що сталося о 18:05

| Шар | Факт |
|---|---|
| HMI | Оператор бачив `confirm`, кнопки змінювались; KEEP мав стартувати після API |
| Owner | З **18:05:05** фаза `BENCH_RELEASE`, `release_blocker=ALREADY_REQUESTED` |
| SERVO5/6 | Лише **999/999** увесь запис — фізичного відпускання не було |
| APPLY | Оператор натискав; у логу немає — рекордер обрізав на **start+12 с** |
| Фізика | Ліве й праве лишились затиснутими (підтвердження оператора) |

## 2. Кореневі причини

### A. Lua ≠ Owner контракт WEB без ELRS (головне)
Owner для `web_direct` **не** вимагає RC.  
Lua до фіксу:

- `manual_release = direct and rc_valid`
- у `service` ще CH3/throttle gate, який при відсутності/деградації RC обнуляє `manual_*`

Наслідок: Owner шле RELEASE/KEEP і показує `BENCH_RELEASE`, а Lua **не авторизує** `RESET_RELEASE` / `released=false` → PWM лишається APPLY (999).

### B. Спливаюче `window.confirm` на WEB
Блокує UI до OK → відкладає `send('release')` і старт KEEP; абсолютний таймер 15 с стартує лише після API (після діалогу). Для вже авторизованого WEB_ONLY — зайве й шкідливе.

### C. Рекордер `start+12`
Вікно RELEASE = 15 с, а запис активної фази обрізався на 12 с після GO → APPLY після ~18:05:12 не потрапляв у лог.

## 3. Офлайн-виправлення (без послаблення захистів)

| Компонент | Зміна |
|---|---|
| Lua | WEB direct: authority = wire; **без** `rc_valid`/CH3; **armed** досі clamp; lease 350 / window 15 с / no re-RELEASE |
| HMI `brakes.js` | WEB: **без** `confirm`; CH8 лишає confirm; APPLY негайно (`grant=null`) |
| `web_no_elrs_physical_cycle.py` | Повний цикл до кінця вікна/терміналу + **10 с** після; розпізнавання `BENCH_STOP` → `WEB_APPLY` |

**Не змінювалось:** lease 350 мс, абсолютне 15 с, STOP/APPLY пріоритет, inhibit, заборона auto re-RELEASE, серверні permission checks.

## 4. Офлайн-тести
- Lua `run_lua_test.py`: **OK** (у т.ч. WEB без RC)
- Python: **19 OK** (`test_web_command_chain` + window/invariants/control-source)

## 5. Встановлення
Лише після окремого OK: Lua FTP + HMI `brakes.js` + скрипт циклу. Owner bench без обов’язкової зміни для цього FAIL.
