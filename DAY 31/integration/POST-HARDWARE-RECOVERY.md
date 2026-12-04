# CURSOR | DAY 31

# Відновлення після апаратного огляду USB/живлення

**Не виконувати автоматично** HOLD, recovery reinstall або зміну params після повернення SSH.  
Після будь-якого знеструмлення — **нове** фізичне підтвердження гальм.

## Порядок

1. **Фізика:** оператор знову підтверджує ізоляцію VESC C/D, механічну фіксацію, доступний фронтальний STOP, фізичний APPLY лівого й правого (обов’язково після power cycle).
2. **Живлення:** Pi і Pixhawk під напругою; кабель/порт задокументовані (що змінено / що лишилось).
3. **Pi boot ID:** зчитати `/proc/sys/kernel/random/boot_id`.  
   - Той самий `1ac72003-…` → Pi не перезавантажувався.  
   - Новий → Owner HOLD-only потребує **окремого** розгляду boot-bound drop-in / launcher (не авто-старт «як було»).
4. **USB enumeration:** `lsusb`, `lsusb -t`, `/dev/serial/by-id/*Pixhawk*`. Очікування: один Holybro на відомому порту; немає повторних over-current у свіжому `dmesg`.
5. **Owner / serial:** `systemctl show ugv-hmi` Active + MainPID; єдиний власник `ttyACM1` (if02). Не відкривати другий serial.
6. **Heartbeat:** свіжий через Owner API; DISARMED.
7. **APPLY-only:** свіжий readback `UGVB_APPLY_ONLY=1` / `SERVICE=0` погодженим шляхом (Owner може не публікувати params).
8. **Режим:** якщо MANUAL і потрібен HOLD — **лише після окремого допуску**, один штатний SET_MODE HOLD; без петлі. Якщо вже HOLD — не дублювати.
9. **Стабільність:** `hold_stability_recorder.py` ≥30 хв на Windows JSONL після допуску (`CURSOR-DAY31-HOLD-STABILITY-ACCEPTANCE.md`).
10. **Повторне приймання етапу А:** `check_hold_only` → `ready=true` + фізичний APPLY + відсутність USB over-current у вікні. Інакше сукупний А лишається BLOCKED; етап Б не відкривати.

## ABORT

Втрата ізоляції, повторний over-current/disconnect, ARM, активний RELEASE, `movement_allowed=true`, `tx_enabled=true`, необхідність фронтального STOP.

КІНЕЦЬ ЗВІТУ CURSOR
