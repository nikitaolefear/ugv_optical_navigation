# BRAKE_RC_RECEIVER_HEALTH — локалізація (30.11.2026)

## sudo
Погоджено варіант A: після `sudo -v` агент використовує `sudo -n` (кеш активний). Варіант B (sudoers) не встановлювався.

## Симптом
У `VESC_ISOLATED_WEB_ONLY` `ready_blocker=BRAKE_RC_RECEIVER_HEALTH`.  
`RC_CHANNELS` свіжі (~10 Гц), CH3=1488, CH8=999, SERVO 999/999, `brake_rc_interval=VERIFIED`.  
`SYS_STATUS`: present✓ enabled✓ **health✗** для `MAV_SYS_STATUS_SENSOR_RC_RECEIVER`.

## Механізм (ArduPilot ≥4.x / GCS.cpp)
```
present/enabled |= RC_RECEIVER  if has_ever_seen_rc_input()
health   |= RC_RECEIVER  if !rc().in_rc_failsafe()
```
Тобто health=0 означає: **Pixhawk вважає активним RC failsafe**, навіть коли канали оновлюються.

## Read-only forensics (Owner зупинено → serial → HOLD відновлено)
Файл: `/home/ugvs2/day30-web-ready-fix/rc-health-forensics.json`

| Параметр | Значення | Інтерпретація |
|---|---|---|
| `RC_OPTIONS` | **34** = біти **1+5** | 1 = ignore MAVLink overrides (потрібно Lua); 5 = arm throttle idle; **біт 2 відсутній** |
| біт 2 (`+4`) | вимкнено | «Ignore receiver failsafe bit» **не** активний |
| `FS_THR_ENABLE` | 1 | throttle failsafe увімкнено |
| `FS_THR_VALUE` | 910 | CH3=1488 ≫ 910 → не пояснює постійний FS |
| `FS_ACTION` | 0 | |
| `RSSI_TYPE` | 0 | RSSI у RC_CHANNELS = 255 (N/A) |
| `RC_PROTOCOLS` | 1 | |
| Heartbeat | DISARMED, mode HOLD(4), status STANDBY(3) | |

Висновок: найімовірніше **протоколний failsafe-прапор ELRS/CRSF** тримає `in_rc_failsafe()==true` → health bit знятий → Owner блокер.

Історично DAY 30 фіксував усі три біти встановленими; зараз health стабільно 0 (повторювано).

## Шляхи до BENCH_READY (потребують окремого погодження)

### P1 — Pixhawk `RC_OPTIONS` 34 → 38 (рекомендований мінімум конфігурації)
Додати лише біт 2 (`Ignore receiver failsafe bit`): `34 | 4 = 38`.  
Зберігає біт 1 (заборона MAVLink RC override) і біт 5.  
**Не** змінює Owner-код і **не** знімає гейт health — лише прибирає хибний FS від приймача, якщо канали валідні.  
Після SET + Lua/параметр readback → повторити `bench_ready_only.py ready` (без RELEASE).

### P2 — Виправлення ELRS (фізично / на радіо)
Щоб failsafe-прапор знімався при живому лінку (модель FS, «no pulse» vs flag). Без зміни `RC_OPTIONS`.

### P3 — Послаблення гейта Owner (не пропонується за замовчуванням)
Приймати present+enabled+свіжий RC без health. Це зміна захисту — лише за явним допуском.

## Що вже зроблено без RELEASE
- Діагностичний `rc-receiver-blocker` на Pi (точна назва блокера).
- Зонд READY без RELEASE; HOLD/999/999/inhibit відновлено після forensics.
- sudoers не змінювався.

## Заборонено без окремого допуску
Фізичний RELEASE, ARM, тяга, зміна `RC_OPTIONS`/калібрування, послаблення Owner-гейтів.
