# WEB BENCH_READY — статус після встановлення 33b6a05 (30.11.2026)

## Живий стан після встановлення
- Патч `web-ready-fix` на payload: `ready_blocker` / `wait_reason` / `service_rc` / `BRAKE_RC_INTERVAL` підтверджено SHA.
- Після `install-web-ready-fix.sh` Owner спочатку впав: `OSError: Address already in use` на `/run/ugv-pixhawk-control/backend.sock` (OwnerServer без unlink-on-start). Стейл-сокет знято, `ugv-hmi` знову **active** HOLD-only (pid з 14:56:25 UTC).
- Установник оновлено: очищає стейл-сокет і перевіряє `is-active` після старту.

## RC_CHANNELS / інтервал
У HOLD-only і в WEB_ONLY зонді медіанний інтервал RC ≈ **0,100 с (~10 Гц)**.  
Під час ізольованого циклу `brake_rc_interval` пройшов `GET → VERIFIED` (автоматичне підтвердження інтервалу працює).

## `web_brake.ready_blocker`
У HOLD-only (`mode=INACTIVE`) поле відсутнє — очікувано.  
У `VESC_ISOLATED_WEB_ONLY` поле з’являється і називає блокер.

## Зонд BENCH_READY без RELEASE
Скрипт: `/home/ugvs2/day30-web-ready-fix/bench_ready_only.py ready`  
Журнал: `DAY 30/bench-ready-only-probe.jsonl` (413 зразків).

Послідовність блокерів (після примусового `prepare` UGVB_SERVICE=2):
1. `BENCH_WAITING_FIRST_HEARTBEAT` (коротко)
2. `BRAKE_RC_PROFILE_UNVERIFIED` (поки читаються параметри)
3. **`BRAKE_RC_LINK_UNAVAILABLE`** (залишок вікна) — при свіжому RC ~10 Гц і `interval=VERIFIED`

### Конкретна причина
`SYS_STATUS` має біт `MAV_SYS_STATUS_SENSOR_RC_RECEIVER` у **present** і **enabled**, але **не** в **health** (стійко, 40/40 зразків у HOLD).  
`_operator_request` вимагає всі три біти → READY неможливий, хоча `RC_CHANNELS` свіжий (CH3=1488, CH8=999, SERVO 999/999).

Історично DAY 30 фіксував усі три біти встановленими; зараз health-біт постійно скинутий на живому Pixhawk. Це не послаблювалось у коді Owner.

## Мінімальне виправлення (діагностика)
`rc-receiver-blocker.patch` розкладає старий `BRAKE_RC_LINK_UNAVAILABLE` на:
- `BRAKE_RC_SNAPSHOT_UNAVAILABLE`
- `BRAKE_RC_SYS_STATUS_UNAVAILABLE`
- `BRAKE_RC_RECEIVER_PRESENT` / `_ENABLED` / `_HEALTH` (або комбінації)

Гейти ті самі. Очікуваний живий блокер після встановлення: **`BRAKE_RC_RECEIVER_HEALTH`**.

Відновлення самого health-біта на Pixhawk/ELRS — окреме погодження (не змінювати калібрування / не знімати захист health у коді без допуску).

## HOLD після зондів
Відновлено: HOLD-only, inhibit, APPLY-only (через `restore`), SERVO 999/999, тяга закрита. RELEASE не було.

## Фізичний WEB-тест (чекає READY + окремий дозвіл)
Див. `WEB-PHYSICAL-CHECKLIST.md`. Час задає оператор. CH8 лишається в APPLY.

## Локалізація health (оновлення)
Див. `BRAKE-RC-RECEIVER-HEALTH.md`. Коренева причина: `in_rc_failsafe()` на Pixhawk; `RC_OPTIONS=34` без біта 2.

## Зміна вимог власника (WEB/AUTO без обов’язкового ELRS)
Див. `CONTROL-SOURCE-SAFETY.md`. `RC_RECEIVER_HEALTH` **більше не** обов’язковий блокер для `WEB_ONLY`.  
Кандидат (офлайн, **не встановлено** без погодження): `control-source-web-without-elrs.patch` + `install-control-source-web.sh`.  
`RC_OPTIONS` залишається 34 у цьому пакеті.
## Встановлення control-source-web (погодження, 30.11.2026 ~17:33 Київ)
Встановлено install-control-source-web.sh з c9784a. Резерв: /var/lib/ugv-day30-4e59f5a/control-source-web-backup/. Відкат: той самий скрипт --rollback.
READY-зонд без RELEASE: **PASS** (BENCH_READY, mode=WEB, eady_blocker=null) при health_rc=False. Живі unit-тести на payload: 14 OK (WEB без ELRS-гейтів; RC зберігає health/interval).
RC_OPTIONS лишився 34. Фізичний WEB без ELRS: WEB-NO-ELRS-TEST.md. Відключення RX: ELRS-DISCONNECT-GUIDANCE.md (SERIAL2=RCIN).

