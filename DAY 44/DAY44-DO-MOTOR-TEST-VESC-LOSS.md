# DAY44 — Втрата тяги DO_MOTOR_TEST → DroneCAN/UAVCAN → VESC

Базовий SHA: `32049915395f11a64a7d96fc95d0ce53a1e94e2e`  
Докази: `DAY 44/evidence/graduated-mt-log.json`, `DAY 44/evidence/mt-chain-diagnosis.json`,  
живий `motor-test-journal.jsonl` (64502 рядки).

Новий фізичний Motor Test **не запускався**.

## 1. Факти з журналів під час Motor Test

| Сигнал | Факт |
| --- | --- |
| `MOTOR_TEST_TX` | 6 кроків C/D 5–15%, `ok=true` (запис у Owner FD) |
| `COMMAND_ACK` | **0** у deltas / after_tail / повному journal.jsonl (13 TX історично) |
| `ARM_STATE` | **3830** у deltas фізичного прогону; **64489** у повному журналі — усі `armed=false`, `custom_mode=4` (HOLD) |
| `SERVO_OUTPUT_RAW` | **0** записів у MT-журналі |
| VESC duty/RPM | ≪0.02 / 0 (фізичного оберту немає) |

`MOTOR_TEST_TX ok` ≠ виконання на Pixhawk/VESC.

Ймовірна причина відсутності `COMMAND_ACK` у журналі: кеш `reader.messages['COMMAND_ACK']` перезаписується ACK від Diagnostics (`SET_MESSAGE_INTERVAL` тощо), а журнал фільтрує лише cmd ∈ {209,400,401}. Це інструментальний пробіл, але **не** пояснює `armed=false`.

## 2. Mapping C/D ↔ виходи ↔ UAVCAN ESC index

Штатне призначення **узгоджене** з Rover `AP_MotorsUGV::motor_test_order` і параметрами:

| Стенд | DO_MOTOR_TEST instance | SRV function | SERVO | RawCommand slot / ESC index | VESC ID |
| --- | --- | --- | --- | --- | --- |
| C | 3 = `THROTTLE_LEFT` | 73 ThrottleLeft | SERVO2 | cmd[1] / index 1 | 2 |
| D | 4 = `THROTTLE_RIGHT` | 74 ThrottleRight | SERVO3 | cmd[2] / index 2 | 1 |

Параметри: `CAN_D1_UC_ESC_BM=15`, `ESC_RV=15`, `ESC_OF=0` — індекси 1 і 2 в масці.  
Втрата **не** через помилковий instance 3/4 замість esc_index.

## 3. Чи формує Pixhawk DroneCAN ESC-команду під час Motor Test?

Rover `mavlink_motor_test_start` при успіху:

1. ставить `motor_test=true`;
2. викликає `arming.arm(Method::MOTORTEST)` → `soft_armed=true`;
3. циклічно `output_test_pct` → `SRV_Channels::output_ch_all()`.

`AP_DroneCAN::SRV_send_esc` (Rover 4.x / поточна гілка ArduPilot):

```text
if (armed && channel in ESC_armed_mask)
    cmd[k] = scale_esc_output(i);
else
    cmd[k] = 0;
```

За HEARTBEAT під час усіх MT-вікон **`soft_armed` ніколи не був true**.  
Отже штатна ненульова `uavcan.equipment.esc.RawCommand` **не доведена і за логікою прошивки не могла бути ненульовою**.

## 4. Місце втрати команди тяги

```text
Owner DO_MOTOR_TEST (TX ok)
        ↓
Pixhawk: MOTORTEST arm / soft_armed   ← ТУТ ОБРИВ (завжди DISARMED)
        ↓
AP_DroneCAN: cmd[] := 0 при !armed
        ↓
VESC UAVCAN: idle (duty/RPM ≈ 0)
```

Mapping SERVO/ESC і Lua RELEASE skip cutoff — поза цим обривом.  
Без `soft_armed` жоден штатний шлях через RawCommand (включно з `UGVTRACTN1` / `set_steering_and_throttle`) не розкрутить колеса.

Ймовірні причини обриву arm (потребують ACK/STATUSTEXT на наступному допущеному вікні):

- `mavlink_motor_test_check` FAILED (Safety / RC calib при throttle_type=percent / invalid…);
- `arming.arm(MOTORTEST)` FAILED (prearm);
- кадр не оброблено FC (тоді ACK 209 відсутній взагалі).

## 5. Мінімальне штатне виправлення (підготовлено, без живого MT)

1. **Інструментація (обов’язково перед наступним допуском)**  
   - Latch `COMMAND_ACK` для cmd=209 (не покладатися на останній ACK у кеші).  
   - Журналювати `STATUSTEXT` з «Motor Test» / «Arm» / «Throttle armed».  
   - `ARM_STATE` і `SERVO2/3` — лише на зміну (без flood).  
   - Критерій виконання MT: `ACK result=ACCEPTED` **і** `armed=true` хоча б на одному HEARTBEAT у вікні; інакше `TX ok` не вважати успіхом.

2. **Підтримувана альтернатива стендового керування**  
   - Той самий `DO_MOTOR_TEST`, але `throttle_type=1` (PWM): Rover **пропускає** RC calibration check у `mavlink_motor_test_check`.  
   - PWM = `1500 + pct/100 * 500` (стеля стенду ≤15% → ≤1575).  
   - Не обходить Safety / prearm / DroneCAN `armed`-gate.  
   - `UGVTRACTN1` milliduty **не** є самостійним обходом: теж потребує `soft_armed`.

3. **Що не робити**  
   - Не змінювати конфіг VESC.  
   - Не знімати ARMING_CHECK / failsafe / inhibit.  
   - Не відкривати довільний CAN TX.  
   - Не запускати фізичний MT без окремого допуску.

## 6. Критерій готовності до наступного фізичного допуску

| Гейт | Очікування |
| --- | --- |
| `COMMAND_ACK` 209 | `MAV_RESULT_ACCEPTED` |
| `ARM_STATE` | `armed=true` під час вікна |
| `SERVO2` (C) / `SERVO3` (D) | відхід від trim |
| VESC RTData | \|duty\| або \|RPM\| вище шуму **або** підтвердження оператора |

Поки гейт arm/ACK не зелений — фізичного оберту очікувати не можна.
