# DAY44 — фізичне стендове приймання приводів

Базовий SHA: `3363664ee533312b78b262941a485819f8167c1e`

## Умови стенду (оператор)

- Обидва двигуни підключені після знеструмлення силової.
- Ровер зафіксовано, колеса вивішені, STOP у руці.
- VESC config не змінювався.

## 1. Готовність після живлення

| Перевірка | Результат |
| --- | --- |
| Owner / WEB MANUAL + TX (до MT) | PASS, boot `70186241-…` |
| VisOdom | PASS (marker 24, VALID_POSE) |
| RC link | PASS (age ≈ 0.3 с, RSSI 255) |
| VESC RTData | PASS після маркера CAN-forward (`≈63.4 В`, fault=0) |
| STOP / inhibit / movement | true / true / false |
| Ліміти MT | 15% / 5 с / duty abort 0.02 |

## 2. RELEASE гальм

Штатний SERVICE enter → RELEASE:

| Поле | Значення |
| --- | --- |
| PWM SERVO5/6 | **2000 / 2000** |
| `brake_command` | RELEASE |
| STATUSTEXT | `UGVB_REL_RX WEB_MANUAL` |
| `mechanical_brake_state` | UNCONFIRMED (без окремих датчиків) |

Інструментальне підтвердження відпускання обох каналів гальм — **PASS**.  
Фізичне підтвердження оператором на стенді — очікується за PWM 2000/2000.

## 3. Motor Test C і D

Виконано повну шкалу окремо для C і D: **5%/1с → 10%/2с → 15%/5с**.

| Крок | MOTOR_TEST_TX | RPM peak | \|duty\| peak | fault | Оберт |
| --- | --- | --- | --- | --- | --- |
| C 5/1 | ok | 0 | ≪0.02 | 0 | НІ |
| C 10/2 | ok | 0 | ≪0.02 | 0 | НІ |
| C 15/5 | ok | 0 | ≪0.02 | 0 | НІ |
| D 5/1 | ok | 0 | ≪0.02 | 0 | НІ |
| D 10/2 | ok | 0 | ≪0.02 | 0 | НІ |
| D 15/5 | ok | 0 | ≪0.02 | 0 | НІ |

- Захист duty ±0.02 **не спрацьовував** (фактичний duty лишався шумовим ~10⁻⁴).
- Повна зупинка за телеметрією: RPM≈0 після кожного кроку.
- Фізичного обертання коліс за RPM/duty **не підтверджено**.

Відомий блокер (DAY43): `DO_MOTOR_TEST` TX проходить, але VESC UAVCAN duty/RPM лишаються ~0  
(`TRACTION_PERMISSION_BLOCKER`). Lua під RELEASE оновлено, щоб не бити MT через  
`request_cutoff`/`hold_throttle` (SHA `bcd21b2f…` на Pixhawk); цього недостатньо для  
оберту на поточному шляху команди.

Докази: `DAY 44/evidence/graduated-mt-log.json`, `release-watch.json`,  
`lua-mt-release-install.json`.

## 4. Захищений стан після завершення

| Поле | Значення |
| --- | --- |
| Drop-in | HOLD-only + `--externalnav-observe-only` |
| SERVICE | inactive |
| Armed / mode | DISARMED / HOLD |
| Гальма | APPLY 999/999 |
| STOP / movement | true / false |

## 5. Висновок

- SERVICE / RELEASE / журнал MT / захисти — готові й відпрацьовані.
- **Фізичне обертання коліс ще не досягнуте** на шляху `DO_MOTOR_TEST` → VESC UAVCAN.
- Перший виїзд **заблокований** до появи вимірюваного duty/RPM (або підтвердженого оператором оберту) на стенді.

## GitHub

Див. tip гілки після цього коміту.
