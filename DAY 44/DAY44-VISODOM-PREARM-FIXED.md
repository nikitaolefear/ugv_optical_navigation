# DAY44 — PreArm VisOdom усунуто; TX у SERVICE MODE

Базовий коміт: `4711f26`  
Install: `JOURNAL_PATCH_WEB_MANUAL_TX` (`/var/lib/ugv-day44-mt-arm/install-journal-webmanual.json`)

## VisOdom / ExternalNav TX

| Перевірка | Результат |
| --- | --- |
| ExternalNav TX поза SERVICE | `tx_enabled=true`, `sent` зростає, `VALID_POSE`, marker 24 |
| ExternalNav TX **у SERVICE MODE** | 6/6 інтервалів `sent_delta>0`, `tx_fresh` |
| `PreArm: VisOdom: not healthy` | **відсутній** |
| `PREARM_CHECK` healthy | **true** |
| `VISION_POSITION` healthy | **true** |

Штатне усунення: ExternalNav TX (WEB MANUAL), без послаблення ARMING_CHECK і без PWM-обходу.

Докази: `DAY 44/evidence/visodom-service-tx.json`, `visodom-service-tx-probe.json`.

## Діагностичний MT після VisOdom (не повне фізичне приймання)

| Сигнал | Факт |
| --- | --- |
| STATUSTEXT | `Throttle armed` → `Throttle disarmed` |
| HEARTBEAT `ARMED` | не спіймано (вікно armed ≪ 1 с) |
| `COMMAND_ACK` 209 у журналі | 0 (кеш ACK / латч ще потребує clear STATUSTEXT на новий TX) |
| `SERVO_OUTPUT_RAW` 2/3 | не в журналі |
| RPM / duty / струм | ≈0 / шум / 0; `fault_code=0` |
| Гальма під час проби | PWM SERVO5/6 лишались **999 APPLY** попри `UGVB_REL_RX` |

Висновок: після здорового VisOdom FC **відкриває** MOTORTEST arm (`Throttle armed`). Повне фізичне обертання C/D і тривалий ARMED/SERVO — **окремий операторський допуск**.

## Захищений стан (прийнято)

| Поле | Значення |
| --- | --- |
| SERVICE | inactive |
| Armed | DISARMED |
| stop_latch | true |
| movement_allowed | false |
| ExternalNav TX | увімкнено (збережено за вимогою) |
| Ліміти MT | 15% / 5 с / duty abort 0.02 |

## Підготовка до фізичного Motor Test (очікує допуск)

1. Оператор: двигуни підключені, ровер зафіксовано, колеса вивішені, STOP у руці.  
2. Перед MT: SERVICE enter → підтвердити VisOdom healthy + TX у SERVICE → RELEASE з PWM 2000/2000.  
3. C/D 5→10→15% / ≤5 с; зняти COMMAND_ACK, ARM_STATE, SERVO2/3, RPM, duty, струми, fault.  
4. SERVICE exit → DISARMED / STOP.  
5. За потреби: `sudo cp` оновленого `hold_runner` (clear `statustext_seen` на новий TX) і restart Owner.

VESC не змінювати. PWM-обхід не використовувати.
