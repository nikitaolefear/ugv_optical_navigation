# WEB-READY-FIX — встановлення (30.11.2026)

Гілка: `feature/ugv-day30-web-ready-fix`  
SHA пакету: `33b6a050c098c24120715288fbfda48a231d0016`  
Операторський допуск на встановлення: так (без фізичного RELEASE).

## 1. Підтвердження перед встановленням (телеметрія, 14:46–14:47 UTC)

| Перевірка | Результат |
|---|---|
| Owner `ugv-hmi` | active, HOLD-only (`--brake-hold-only`), без `--isolated-brake-cycle`, pid 116370 з 11:58:05 UTC |
| Inhibit | `/run/ugv-disarm-policy/inhibit` присутній |
| CH8 | **999 µs** → APPLY (`brake_command=APPLY`, `rc_state=FRESH`) |
| CH3 | **1488 µs** → нейтраль |
| SERVO5/6 | **999/999**, `servo_state=FRESH` |
| STOP / GPIO17 | `contacts.FRONT=RELEASED`, `stop_latch=true`, `installed_inputs.FRONT.bcm_gpio=17` |
| Тяга | `motion_permitted=false`, `movement_allowed=false`, `drive_control_activated=false`, `traction_readiness.reason=BRAKE_HOLD_ONLY` |
| `web_brake` | `mode=INACTIVE`, `apply_available=true`, `release_blocker=BRAKE_SERVICE_REQUIRED` |

Прапорці `PHYSICAL_TRACTION_ISOLATION_UNCONFIRMED` / `NATIVE_ELRS_INTERLOCK_UNVERIFIED` — програмні; фізичну ізоляцію C/D та механічну фіксацію підтверджує оператор допуском на встановлення. UGVB_* у HOLD-only без `--diagnostic-params` у знімку не відображались (очікувано для поточного ExecStart).

## 2. Резерв

Userspace pre-backup (до sudo): `/home/ugvs2/day30-web-ready-fix/pre-backup/`  
SHA-256 до патчу:

- `bench_brake_link.py` `132a4f0d…6e59`
- `owner_bridge.py` `b87f03d2…41d7`
- `diagnostics.py` `f20877ad…87b9`
- `hold_runner.py` `fe83df09…6ba3`

Офіційний резерв установника після sudo: `/var/lib/ugv-day30-4e59f5a/web-ready-fix-backup/`

## 3. Команда встановлення (потрібен пароль sudo)

На Windows-хості (інтерактивний TTY):

```bash
ssh -t raspberrypi "sudo bash /home/ugvs2/day30-web-ready-fix/install-web-ready-fix.sh"
```

Або безпосередньо на Pi:

```bash
sudo bash /home/ugvs2/day30-web-ready-fix/install-web-ready-fix.sh
```

Відкат:

```bash
sudo bash /home/ugvs2/day30-web-ready-fix/install-web-ready-fix.sh --rollback
```

Скрипт і патч уже на Pi: SHA `install` `8eac6e81…3cba`, патч `5e4b8301…fce8` (збігається з git `33b6a05`).

## 4. Після sudo — перевірка (агент, без RELEASE)

```bash
python3 /home/ugvs2/day30-web-ready-fix/08_postinstall_verify.py
```

Очікувано: маркери `ready_blocker` / `service_rc` / `BRAKE_RC_INTERVAL` у payload; HOLD/999/999/inhibit збережені; у `web_brake` з’являється поле `ready_blocker` (у HOLD-only може бути відсутнє значення до сервісного вікна).

## 4b. Після встановлення 33b6a05 (факт)
Файли патчу на payload підтверджено. Перший рестарт Owner упав: `Address already in use` на `backend.sock`. Стейл-сокет знято; HOLD-only знову active. `install-web-ready-fix.sh` оновлено (clear sock + `is-active`).

## 5. Контрольована перевірка BENCH_READY (час оператора; без фізичного RELEASE)

Окремий допуск і час оператора. Порядок:

1. Підтвердити знову C/D ізоляцію, фіксацію, CH8 APPLY, CH3 нейтраль, STOP.
2. Підготувати ізольований WEB-only Owner (`VESC_ISOLATED_WEB_ONLY`, `UGVB_SERVICE=2`) за чинною процедурою Codex/DAY 30 — **без** GO на RELEASE.
3. Поки `permit=BENCH_WAIT_APPLY` — знімати `web_brake.ready_blocker` і `brake_rc_interval` / частоту RC.
4. Фіксувати досягнення `BENCH_READY` + `ready_blocker=null` як PASS готовності.
5. **Не** натискати WEB RELEASE і **не** переводити CH8 у RELEASE без окремого дозволу.
6. Після зняття — повернути HOLD-only / APPLY-only.

## 6. Незалежний WEB-тест без CH8

Готується лише після підтвердженого BENCH_READY. Фізичний RELEASE — лише за окремим дозволом оператора в зазначений ним час. CH8 лишається в APPLY.
