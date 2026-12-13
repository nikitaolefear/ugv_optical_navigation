# DAY42 — HANDOVER ПІСЛЯ ОБІДУ

Дата: 13.12.2026.
Продовжувати з `feature/ugv-day42-rc-practical-configuration`.
Не починати з повторного Stage B, 5MIN USB, 35MIN HOLD, 92-parameter readback чи нового PARAM_SET, доки boot `a4172e74-6f6b-43ab-b707-b104b6d91696` незмінний і немає нової технічної причини.

Raspberry Pi під час обіднього збереження не вимикався.
Якщо після обіду буде новий boot, цей snapshot не переноситься. Тоді спочатку короткий read-only startup check.

## Поточний захищений стан

Останній read-only snapshot: 13.12.2026 13:16:14 UTC.

- HOLD / DISARMED
- STOP latched
- trusted inhibit active
- movement blocked
- PWM 999/999, brake APPLY
- ExternalNav TX OFF, sent 0
- Owner PID 79462, NRestarts 0
- RC healthy, SA вгору CH5=999, SB вгору CH6=999, стіки в нейтралі
- `physical_drive_interlocked=false`
- `native_elrs_interlock=UNVERIFIED`

Перед обідньою перервою оператор підтвердив: ровер фізично нерухомий, обидва гальма затиснуті, тяга C/D ізольована. Свіжий `fuser /dev/ttyACM1` показав єдиного власника PID 79462.
Після обіду фізичні умови треба підтвердити знову. Програмний зріз цього не замінює.

## Що вже зроблено сьогодні

- Startup і HOLD restoration записані. Перший SET_MODE post-restore guard лишається FAIL; restore-only 60 s PASS.
- 5MIN USB PASS. 35MIN HOLD не запускався.
- PARAM_SET PASS: `MODE1=4`, `MODE6=4`, `INITIAL_MODE=4`, `FS_ACTION=2`, `MOT_THR_MIN=0`, `MOT_THR_MAX=5`, `MODE2=4`.
- Карта SA/SB/SC/SD і стіків PASS.
- ELRS connection PASS на поточному healthy RC.
- RC failsafe PASS у HOLD/DISARMED: втрата лінку не зняла HOLD і не виконала ARM.
- Production traction integration лишається офлайн WIP. Live install не виконувався.

`MOT_THR_MAX=5` не є підтвердженим VESC duty ±0.02.

## STOP — WIP, не прийнято

Незалежний STOP як відсікання тяги не перевірявся. Оператор не допустив цю перевірку.

Зараз підтверджено лише:

- STOP latch
- Owner APPLY
- PWM 999/999 як команда
- GPIO17 шлях Pi → Owner

Не підтверджено:

- апаратне відсікання C/D
- перехоплення native MANUAL throttle через STOP
- `native_elrs_interlock`

Це BLOCKER. Не трактувати поточний STOP як прийнятий traction-cutoff.

Окремої незакоміченої реалізації emergency traction-cutoff у DAY42 worktree не знайдено. Незавершений стан збережено як WIP у цьому handover і в `DAY42-MIDDAY-REPORT.md`.

## Що не робити після обіду без нового допуску

- ARM, RELEASE, STOP RESET
- рух і практична перевірка приводів
- PARAM_SET
- 35MIN HOLD
- safety bypass
- live install traction
- вимкнення Pi без фізичного підтвердження
- merge у `main`
- видалення гілок або worktree

## Точний наступний практичний крок

1. Оператор підтверджує: ровер фізично нерухомий, обидва гальма затиснуті, тяга C/D ізольована, незалежний STOP досяжний, оператор присутній.
2. Короткий read-only зріз: той самий boot, HOLD/DISARMED, STOP latched, inhibit, PWM 999/999 APPLY, ExternalNav TX OFF, рух заблокований.
3. Окремий допуск на перевірку незалежного STOP як відсікання команд тяги.
4. Лише після цього допуску перевіряти STOP traction-cutoff. ARM, RELEASE і рух лишаються закритими.

Якщо оператор не підтвердить фізичні умови, зупинитись. Не відкривати наступний live gate.

## Документи

- `DAY 42/DAY42-MIDDAY-REPORT.md`
- `DAY 42/ELRS-PRACTICAL-CONTROL-CHECK.md`
- `DAY 42/TX-CONTROL-MAP.md`
- `DAY 42/RC-PARAM-WRITE.md`
- `DAY 42/HOLD-RESTORATION-AND-ACCEPTANCE.md`
- `DAY 42/ELRS-CONNECTION-CHECK.md`

Приватні докази: `C:\Users\user\Documents\UGV-Day42-secure-20261213\`

LIVE MOTION: BLOCKED.
