# DAY42 — запис цільових параметрів Pixhawk

Базовий SHA: `f60ddea6f96cf69e2a95a7ee681c11429001d2bc`.
Прийнятий readback 92/92 не повторювався.

Оператор підтвердив фізичні захисти, окремий допуск до `PARAM_SET`, ізоляцію тяги C/D і `sudo -v`. Для `MOT_THR_MAX` оператор допустив значення `5`, бо Rover 4.7.2 не підтримує `2`.

ARM, RELEASE, рух і STOP RESET не виконувались. `MODE2` не записувався.

## Перевірка до запису

Прошивка: Rover 4.7.2. Owner diagnostics показали `version=4.7.2`.

| Parameter | Ціль завдання | Підтримка Rover 4.7.2 | Записане значення |
| --- | --- | --- | --- |
| `MODE1` | 4 | Так, Hold | 4 |
| `MODE6` | 4 | Так, Hold | 4 |
| `INITIAL_MODE` | 4 | Так, Hold на boot | 4 |
| `FS_ACTION` | 2 | Так, Hold | 2 |
| `MOT_THR_MIN` | 0 | Так, Range 0..20 | 0 |
| `MOT_THR_MAX` | 2 | Ні. Range 5..100. `sanity_check_parameters()` піднімає значення нижче 5 до 5 | 5 за допуском оператора |
| `MODE2` | лишити Hold | Без запису | 4 |

Native MANUAL у Rover 4.7.2 передає газ у `g2.motors.set_throttle()`. Поки FC DISARMED, `set_throttle()` виходить і газ не застосовує. Після ARM газ обмежується до `±MOT_THR_MAX`. Тому стеля 5% діє в native MANUAL лише після окремого ARM-допуску. Поточний живий блок руху лишається DISARMED, STOP latch, inhibit, `movement_allowed=false` та фізична ізоляція C/D.

Порядок запису: `MOT_THR_MIN=0`, потім `MOT_THR_MAX=5`, далі `MODE1`, `MODE6`, `INITIAL_MODE`, `FS_ACTION`.

Rollback збережено в `DAY 42/RC-PARAM-ROLLBACK.json`:

| Parameter | Початкове | Поточне |
| --- | --- | --- |
| `MODE1` | 0 | 4 |
| `MODE6` | 10 | 4 |
| `INITIAL_MODE` | 0 | 4 |
| `FS_ACTION` | 0 | 2 |
| `MOT_THR_MIN` | 6 | 0 |
| `MOT_THR_MAX` | 100 | 5 |
| `MODE2` | 4 | 4 |

## Вікна

Перше виключне вікно о 12:44:42 UTC завершилось до будь-якого `PARAM_SET`. Інструмент не повертав керування після валідного HEARTBEAT. Owner відновлено як 77744. `POST_RESTORE_60S_PASS`. Параметри лишились початковими.

Друге вікно о 12:46:23 UTC виконало запис. Перед записом live-значення збіглися з rollback. Кожен `PARAM_SET` підтверджено двома наступними `PARAM_REQUEST_READ` джерела 1/1:

- `MOT_THR_MIN=0`
- `MOT_THR_MAX=5`
- `MODE1=4`
- `MODE6=4`
- `INITIAL_MODE=4`
- `FS_ACTION=2`
- `MODE2=4` без змін

Owner відновлено як 79462. Перша 60-секундна перевірка одразу після restore не пройшла `guarded_sample`. Параметри вже були підтверджені. Повторного запису не було.

Окрема 60-секундна перевірка без нового `PARAM_SET` о 12:47:12–12:48:13 UTC: `POST_RESTORE_60S_PASS`, exit 0, 51/51 вибірок. Усі вибірки MANUAL/DISARMED, Owner 79462, inhibit true, STOP latch, movement false, PWM 999/999.

## Чому режим лишився MANUAL

Після `MODE1=4` CH6 лишився 999 µs. Rover 4.7.2 `RC_Channel::debounce_completed()` змінює режим лише коли позиція перемикача змінюється і тримається 200 мс. Поки CH6 не рухався, FC лишився MANUAL. `SET_MODE` не надсилався. Наступна зміна CH6 у смугу MODE1 має вибрати Hold, бо `MODE1=4`.

## Захищений стан після restore

- Boot `a4172e74-6f6b-43ab-b707-b104b6d91696`
- Owner 79462, NRestarts 0, єдиний serial owner 79462
- MANUAL / DISARMED
- STOP latched
- inhibit true
- movement blocked
- RESET unavailable
- PWM 999/999, brake HOLD
- ExternalNav TX off, sent 0
- RC healthy, CH3=1495, CH5=999, CH6=999

Приватні Windows-докази: `C:\Users\user\Documents\UGV-Day42-secure-20261213\rc-config\`

| Файл | SHA256 |
| --- | --- |
| `rc-parameter-write.txt` | `60f336e8886df792729a51e14ad08328f9c4c7abe6fba5853d4be705df0366a9` |
| `rc-parameter-write-retry.txt` | `8d35d97b3a69bf66696e44beb90355ce2664254aa0484e4f86a2115a678e0fec` |
| `rc-parameter-write-observe.txt` | `9c34ca6b585794132f3f96ade113829163a4e5680a8353ba4bc52d8b43d487a6` |
| `preflight-write-owner-get.json` | `7af34bc40c52b65c0a241d7ee0d260a60972ec107b70789ec954b2ff98d138f2` |
| `preflight-write-retry-owner-get.json` | `8903d4418a11a691a65b0bf6560b9ea29650f86c6baa7d92c4917bf83071d1ab` |
| `post-write-owner-get.json` | `5e93925d3bdf4a4ead8b91b2f6732124ed0d370e3144ceb995c8e43d18fe8d2c` |
| `post-observe-owner-get.json` | `af60294ff3cbda715620a3d767dea050a1a4fa15d23b995f83920b80356d6f9f` |

## Не виконано

- `MOT_THR_MAX=2` не записувався.
- `MODE2` не змінювався.
- HOLD не вмикався окремою командою.
- ARM, RELEASE, рух, STOP RESET не виконувались.
- 5MIN USB, 35MIN HOLD і загальні аудити не повторювались.

PARAM_SET: PASS для допущеного набору з `MOT_THR_MAX=5`.

LIVE MOTION: BLOCKED.
