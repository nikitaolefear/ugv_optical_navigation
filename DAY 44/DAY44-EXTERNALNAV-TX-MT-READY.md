# DAY44 — ExternalNav TX + готовність до фізичного Motor Test

Alignment база: `25cdbf1ab76d5ca1e067ee73a02f16b6b6d31cd4` (live VERIFIED).  
Фази двигунів: **залишаються фізично від’єднаними** в цьому вікні.  
Motor Test **не виконувався**.

## 1. ExternalNav TX

Активовано профіль:

- `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL`
- `--externalnav-tx`
- `--functional-brake-boot-id 70186241-…`
- без observe-only

Owner PID **85670**. Backup drop-in: `/var/lib/ugv-day44-extnav-tx.fehnlo7z`.

| Поле | Значення |
| --- | --- |
| tx_enabled | true |
| sent зростає | так (Δ≈9–10 / с) |
| tx_fresh | true |
| marker | 24 |
| reason | VALID_POSE |
| alignment | VERIFIED |

## 2. VisOdom / RC

| Перевірка | Результат |
| --- | --- |
| VisOdom healthy | **PASS** |
| RC link | **PASS** (age ≈ 0.33 с, CH3≈1502, RSSI=255) |
| HOLD/DISARMED | FRESH |
| STOP / inhibit / movement | true / true / false |

## 3. SERVICE MODE / Motor Test дозвіл (програмний)

| Поле | Значення |
| --- | --- |
| service_mode зараз | false (очікувано до enter) |
| throttle max | 15% |
| duration max | 5 s |
| duty abort | 0.02 |
| WEB MANUAL + TX drop-in | так |
| MT pending | немає |

Шлях стенду після підключення фаз (окремий допуск):
enter → RELEASE → MT C/D окремо (5%/1с → 10%/2с → 15%/5с) → APPLY/exit → HOLD-only.  
Лог: COMMAND_ACK, ARM/DISARM, SERVO_OUTPUT_RAW, RPM, duty, струми, fault.

Скрипти: `activate_web_manual_externalnav_tx.py`, `check_visodom_rc_service_mt.py`,
`run_graduated_motor_test.py`.

## 4. Допуск оператору — підключення двигунів

**ДОПУСКАЄТЬСЯ** підключення силових фаз C і D лише після:

1. Знеструмлення силової частини.
2. Фіксації платформи / безпечного стенду, STOP у руці.
3. Підтвердження, що ExternalNav TX / SERVICE enter / MT ще не крутять колеса
   до явного стендового допуску.

Після підключення і подачі живлення — **окремий** операторський допуск на
стендовий Motor Test (цей крок тут не відкритий).

## 5. Заборонено зараз

- Motor Test / ARM / виїзд
- Зміна VESC config
- Обхід STOP / inhibit / duty abort 0.02
- Розширення alignment / HMI / навігації

## GitHub SHA

4d3483eacaefbd484aff3794237899891924af04

