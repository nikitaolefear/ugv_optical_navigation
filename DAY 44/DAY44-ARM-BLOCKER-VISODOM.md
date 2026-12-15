# DAY44 — Блокер ARM під час Motor Test: VisOdom

Базовий коміт: `7dba7d2`

## Підтверджені умови перед оновленням

| Умова | Факт |
| --- | --- |
| inhibit | true |
| stop_latch | true |
| movement_allowed | false |
| SERVICE MODE | inactive |
| armed | DISARMED |
| drop-in | HOLD-only + `--externalnav-observe-only` |

## Конкретна причина відмови ARM

З `/api/owner-diagnostics` → STATUSTEXT:

```text
PreArm: VisOdom: not healthy
```

`SYS_STATUS`: біт `PREARM_CHECK` **не healthy**; також unhealthy `VISION_POSITION`.

Наслідки:

1. `mavlink_motor_test_start` → `arming.arm(MOTORTEST)` → prearm FAIL  
2. `soft_armed` лишається false  
3. `AP_DroneCAN` тримає RawCommand = 0  
4. фізичного оберту немає  

Це штатний prearm, не mapping і не VESC.

## Штатне усунення (без обходу ARMING_CHECK / soft_armed)

1. Встановити патч журналювання ACK/STATUSTEXT (`install_mt_journal_and_web_manual.py`).  
2. Увімкнути WEB MANUAL + **ExternalNav TX** (щоб VisOdom отримував оцінки).  
3. Дочекатися: немає `PreArm: VisOdom: not healthy`, `PREARM_CHECK` healthy.  
4. Діагностичний MT: `COMMAND_ACK` 209 ACCEPTED + `armed=true` + ненульовий SERVO/RawCommand-шлях.  
5. Фізичний C/D — лише після окремого операторського допуску.

PWM-альтернатива **не** використовується для обходу невідомої причини (причина вже встановлена).

## Блокер виконання зараз

На `ugvs2` немає активного NOPASSWD для `systemctl`/запису в payload (`sudo` вимагає пароль).  
Підготовлені файли: `/tmp/day44-mt-journal/`.

Команда встановлення (root):

```bash
sudo python3 /tmp/day44-mt-journal/install_mt_journal_and_web_manual.py --i-have-live-admission
```
