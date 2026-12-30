# OWNER-MISSION-IPC · CURSOR №1 / №29.2

Контракт фізичного Owner / Mission Controller для інтеграції LIVE Control агентом Cursor №2.

Агент Cursor №1 Pi не змінює. Owner не перезапускає. Codex зараз виконує №28.3. Фізичний apply інсталятора 29.2 виконує Codex окремим допуском, не цей агент.

Пакет реалізації: `BETA1-OWNER-MISSION-IPC-29.2/`. Heartbeat gate `< 1.5 с` збережено.

Нову архітектуру не створювати. LIVE Control має викликати наявний Unix IPC і наявні HTTP GET Owner. Frontend Beta 1.0 не звертається до `/owner/*` і не відкриває serial.

## 1. Канонічні джерела

Фізичний процес: `ugv-hmi.service`, модуль `stop_latch_test.hold_runner`.

| Роль | Runtime на Pi | Локальна копія в цьому каталозі |
|---|---|---|
| Owner runner | `/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py` | `BETA1-ID24-DETECT-FIX/installed-hold_runner.py` (дамп живого baseline) |
| IPC сервер | `payload/.../disarm_control/ipc.py` або `owner_ipc/ipc.py` | `DAY 31/patches/stale-socket/ipc.py`; новіший знімок: git `4adff5e:DAY 41/stage-d613/runtime/owner_ipc/ipc.py` |
| DISARM | `disarm_control/engine.py` `DisarmEngine` | git `4adff5e:DAY 41/stage-d613/runtime/owner_ipc/engine.py` |
| ARM | `production_stop/web_arm.py` `WebArm` | git `0783e1f:hold_only_reconnect/package/production_stop/web_arm.py` |
| STOP / гальма | `production_stop/owner_bridge.py` `OwnerProductionStop` | `DAY 30/src/production_stop/owner_bridge.py` |
| Гальмівний лінк | `production_stop/brake_link.py` `BrakeLink` | знімки DAY 30 / DAY 37 |
| STOP cutoff | `production_stop/owner_hook.py` `OwnerCutoffHook` | `DAY 42/owner_candidate/production_stop/owner_hook.py`, `DAY 42/stop_traction_cutoff/` |
| MissionOwner | `payload/.../navigation/mission_owner.py` | git `0783e1f:navigation/mission_owner.py` |
| Маршрут / HOME | `navigation/dynamic_mission.py` | git `0783e1f:navigation/dynamic_mission.py` |
| Прямолінійна тяга | `/var/lib/ugv-day42-first-motion/` | `DAY 42/first-motion/` |
| 1-D контролер | `linear_controller.py` | `DAY 34/patches/linear-motion/linear_controller.py` |
| Офлайн-місія DAY 36 | `MissionBackend` / `OwnerMission` | `DAY 36/stage-c1/mission_backend.py`, `DAY 36/stage-d3/owner_mission.py` |
| Швидкість / спокій | `velocity_stationary.py` | `DAY 36/stage-d1/velocity_stationary.py` |
| LIVE_READONLY читання | адаптер | `BETA1-OWNER-READONLY/owner_readonly/adapter.py`, `mapper.py` |
| HMI-команди Beta 1.0 | Backend `/api/beta1` | `deploy_snapshot_20261116/hmi/web_hmi/beta1/API.md`, `controller.py` |

Поточний захищений профіль Owner: `current-hold-only`. У ньому немає `--web-arm-boot-id`, `--first-motion-traction`, `--dynamic-mission-profile`. ARM, місія і тяга в цьому профілі не зареєстровані.

`hold_runner` передає в `MissionOwner.from_profile(..., first_run=...)`. Checkpoint `0783e1f` цього аргументу не має. Живий `mission_owner.py` треба брати з payload Pi, не з архіву Stage2.

## 2. Транспорт IPC

Єдиний командний канал: Unix stream `/run/ugv-pixhawk-control/backend.sock`.

Параметри Owner (`installed-hold_runner.py:1164-1176`):

- `SocketPolicy(os.getuid(), args.web_disarm_client_gid, 0o710, 0o660)`
- `allowed_uid=args.web_disarm_client_uid` (gateway)
- один запит на з’єднання, JSON + `\n`
- ліміт запиту 4096 байт, timeout 0.7 с
- `MISSION_STATUS` відповідь до 8192 байт
- клієнт: `OwnerClient.call()` у тому ж `ipc.py`

Запит без payload:

```json
{"op":"DISARM","actor_id":1,"actor":"operator","request_id":"<uuid>","nonce":"<32 hex>"}
```

Запит із payload лише для `MISSION_*` і stage3/log:

```json
{"op":"MISSION_PREVIEW","actor_id":1,"actor":"operator","request_id":"<uuid>","nonce":"<32 hex>","payload":{}}
```

Відповідь завжди ехо `op`, `request_id`, `nonce`:

```json
{"ok":true,"command":{...},"op":"DISARM","request_id":"<uuid>","nonce":"<32 hex>"}
```

або

```json
{"ok":false,"error":"UNKNOWN_OPERATION","op":"...","request_id":"...","nonce":"..."}
```

Втрачену відповідь не повторювати. Намір DISARM/ARM уже записаний у SQLite.

Невідома операція: `UNKNOWN_OPERATION`. Невалідний кадр: `INVALID_REQUEST`. Будь-яка інша помилка сервера: `OWNER_UNAVAILABLE`.

## 3. Операції IPC

Реєстрація в `hold_runner.py:1161-1176`. Склад залежить від прапорців запуску.

| `op` | Хто виконує | Коли зареєстровано | Поточний `current-hold-only` |
|---|---|---|---|
| `DISARM` | `priority_disarm` → `guarded.request` | завжди при `--web-disarm-socket` | так |
| `STATUS` | `DisarmEngine.status` | завжди | так |
| `STOP_STATUS` | `OwnerProductionStop.status` | завжди при DISARM owner | так |
| `STOP_RESET` | `OwnerProductionStop.reset` | лише без `--brake-hold-only` | ні |
| `ARM` / `ARM_READY` / `ARM_STATUS` | `WebArm.request/ready/status` | лише `--web-arm-boot-id` = поточний boot | ні |
| `BRAKE_APPLY` | `OwnerProductionStop.web_brake` | функціональні гальма | так |
| `BRAKE_RELEASE` | те саме | крім planar TX / local EKF | так, але HOLD-only блокує |
| `BRAKE_RESET` | те саме | крім isolated cycle | так |
| `BRAKE_WEB_KEEP` | те саме | лише `--isolated-brake-cycle` | ні |
| `MISSION_PREVIEW` / `MISSION_REQUEST` / `MISSION_STATUS` | `MissionOwner.command` | лише `--dynamic-mission-profile` | ні |
| `MOTION_START` / `MOTION_PAUSE` / `MOTION_RESUME` / `MOTION_STOP` / `MOTION_STATUS` | `MotionIpc.command` | лише якщо запущено first-motion або dynamic mission | ні → `UNKNOWN_OPERATION` |
| `S3_BENCH_*` | `BenchOperator.dispatch` | `--stage3-operator-mode` | ні |
| `S3_LOG_*` | `LogQueue.dispatch` | B2-LOG | ні |

`MOTION_*` мають той самий кадр, що `MISSION_*`: обов’язковий `payload` object. Порожній `{}` допустимий для PAUSE/RESUME/STOP/STATUS. START first-motion: `{"profile":"linear_home_2m_home"}`. START MissionOwner: після окремого `MISSION_REQUEST` / `VERIFIED`.

`STOP` latch як і раніше виконується GPIO17 / `StopController`. `BRAKE_APPLY` також викликає `OwnerProductionStop._latch()`. Додатково `MOTION_STOP` робить production latch, milliduty 0, APPLY і cutoff-шлях first-motion. `MOTION_STOP` лишається доступним, коли START заблокований, якщо motion ops зареєстровані. У `current-hold-only` HMI STOP як і раніше йде через GPIO / `BRAKE_APPLY`.

HTTP Owner `:8084` — лише читання стану для адаптера, плюс стендові SERVICE/MT маршрути. LIVE Control їх не використовує як командний канал місії.

Читання для кадру LIVE:

- `GET http://127.0.0.1:8082/api/telemetry`
- `GET http://127.0.0.1:8084/api/production-stop`
- `GET http://127.0.0.1:8084/api/owner-diagnostics`
- `GET http://127.0.0.1:8084/api/externalnav`
- за потреби `GET /api/state`, `/api/alignment-status`, `/api/mission-admission`

Це вже робить `BETA1-OWNER-READONLY/owner_readonly/adapter.py` у профілі LIVE_READONLY.

## 4. Наявні ARM, DISARM, START, STOP, PAUSE, RESUME

### ARM

Робочий код: `WebArm.request` / `ready` / `status` / `tick`.

Умови `WebArm._eligible`:

- DISARM owner живий, немає активного DISARM, немає storage/clock fault
- STOP latch знятий, STOP storage живий
- `brake.traction_ready()` інакше `BRAKE_RELEASE_REQUEST_UNAVAILABLE`
- native ELRS interlock verified, свіже `arm_gate_verified_at` < 0.5 с
- свіжий HEARTBEAT < 1.5 с, DISARMED, `MAV_STATE_STANDBY`, HOLD (`custom_mode == 4`)
- свіжий SYS_STATUS, prearm і RC receiver healthy

ARM сам не дає тягу. Успіх: `ARMED_OBSERVED` після свіжого post-write HEARTBEAT з бітом armed. Таймаут 5 с → `UNKNOWN` або `REJECTED`. DISARM має пріоритет: `WebArm.preempt()`.

Поточний HOLD-профіль ARM не реєструє. `--functional-brake-boot-id` і `--web-arm-boot-id` взаємовиключні (`hold_runner.py:236-237`).

### DISARM

Робочий код: `DisarmEngine.request`, у runner обгортка `priority_disarm` (`hold_runner.py:562-570`): спочатку `arm.preempt()`, потім DISARM, потім `brake.on_disarm`.

Прийом: `QUEUED` / `ACCEPTED_FOR_DELIVERY`. Доставка пише `MAV_CMD_COMPONENT_ARM_DISARM` param1=0. Спостереження `DISARMED_OBSERVED` означає лише свіжий HEARTBEAT після запису. Поле `command_outcome` лишається `UNKNOWN`. ACK 400 — некорельована діагностика, не доказ виконання саме цього запиту.

Повтор того самого `request_id` того самого actor повертає збережений статус. Інший actor: `REQUEST_NOT_OWNED`. Паралельний DISARM: `DISARM_BUSY`.

### START

Фізичний IPC: `MOTION_START`. Це тонка обгортка, не новий контролер.

1. First-motion: `ProductionTractionLoop.start()` після ARM окремою командою `ARM`. START сам не ARM і не RELEASE.
2. MissionOwner: `admit_execution()` після `MISSION_REQUEST` і стану `VERIFIED`, DISARMED. Далі FC має перейти в AUTO+ARMED. Storage-only / HOLD-only як і раніше не проходить `_execution_safe`.
3. Контури AUTO і `UGVTRACTN1` в одному START не змішуються: `MIXED_CONTOUR`.
4. Файл `/run/ugv-day44/motion-admit.json` більше не є прихованим START. Admissions з файлу можуть лишатися для gate snapshot, але `loop.start()` викликає лише IPC.
5. Beta 1.0 DEMO `START` не є фізичним шляхом. LIVE_READONLY як і раніше `409 readonly`.

`--first-motion-traction` за замовчуванням вимкнений і «Does not ARM».

### STOP

Робочий код:

- GPIO17 `stop_latch_test.stop_latch.monitor` → `OwnerProductionStop.gpio_observed`
- `BRAKE_APPLY` → `_latch()` + запит APPLY
- `production.latch_for_brake` з місії
- cutoff `UGVSTOPC1`: відсутній/застарілий пакет = CUTOFF
- first-motion `LinearTractionMission.stop()` / `ProductionTractionLoop.stop()` фіксують STOP без auto-resume
- HTTP `/api/service/stop` лише для SERVICE MODE, не для LIVE місії

Після STOP немає автоматичного продовження. First-motion `reset()` завжди `STOP_RESET_FORBIDDEN`.

`STOP_RESET` на HOLD-only не зареєстрований. Навіть коли зареєстрований, `reset_available` вимагає DISARMED, спокою, HOLD, native interlock, незалежного гальмівного feedback.

### PAUSE / RESUME

Фізичний IPC: `MOTION_PAUSE` / `MOTION_RESUME`.

- First-motion: milliduty 0, APPLY, стан `PAUSED`, без STOP latch і без auto-resume. RESUME лише з `PAUSED` після підтвердженого спокою і повторної перевірки START-gates.
- MissionOwner: операторська пауза ставить HOLD без STOP latch, після спокою стан `PAUSED`, не `COMPLETED`/`ABORTED`. RESUME повертає `VERIFIED` і знову викликає `admit_execution()` при HOLD+DISARMED.
- Fail-safe HOLD при втраті навігації лишається окремим шляхом і як і раніше може завершити місію.
- Після STOP RESUME заборонений.

Beta 1.0 DEMO `PAUSE`/`RESUME` не є фізичним Owner.

## 5. Умови допуску

### Загальні для будь-якої команди руху

Мають лишатися обов’язковими:

- один serial Owner
- свіжий HEARTBEAT `< 1.5 с`, Rover 3/10
- STOP latch, якщо активний, блокує ARM/START/RESUME/RELEASE
- trusted inhibit `/run/ugv-disarm-policy/inhibit`
- `movement_allowed` зараз у production snapshot завжди false; `traction_readiness.ready` false при HOLD-only
- PWM 999 і COMMAND_ACK не є доказом механічного гальма
- втрата Owner/FC/пози/RC → нуль тяги, без auto-resume

`current-hold-only` додатково забороняє TX, ARM, first-motion, місію, isolated cycle (`hold_runner.py:209-223`).

### MISSION_PREVIEW / MISSION_REQUEST

`MissionOwner.command` (`0783e1f:navigation/mission_owner.py:170-212`):

- HOLD + DISARMED + `safety_ready` (`brake.hold_only`, inhibit, STOP latch) — так, upload місії зараз вимагає HOLD-only і STOP latch
- alignment + свіжа поза + ExternalNav
- свіже перечитування HOME і origin при `static_upload`
- `check_stopped`: свіжі HOLD і stationary
- немає незавершеної місії / HOLD / admitted execution
- `FAILED` вимагає окремого приймання

Payload preview/request (`dynamic_mission.preview_route`):

```json
{"start":"home","target_type":"marker","marker":25,"round_trip":true,"via_markers":[23,24]}
```

або

```json
{"start":"home","target_type":"distance","distance_from":"home","distance_m":0.5}
```

`start=current` дозволений. `round_trip=true` лише зі старту HOME і цілі-мітки. Повернення в HOME планується як третя точка `0`.

Допуск виконання: root-маркер `/run/ugv-first-run/admission` з рядком `FIRST-RUN <boot> <request_id>`, одноразовий claim `mission-admission-<request_id>`. Через IPC допуск не відкривається (`hold_runner.py:49-77`).

Відомий блокер DAY 29 лишається: профіль місії вимагає HOLD-only, а `traction_readiness()` при HOLD-only завжди `BRAKE_HOLD_ONLY`. Перезапуск Owner валить місію в FAILED. Це не обходити.

### First-motion START

`evaluate_gates` / `ControlledMissionState`:

- STOP і cutoff зняті
- GUIDED `custom_mode == 15`; MANUAL 0 заборонений
- inhibit знятий окремим допуском, не відсутністю STOP
- ARM сам недостатній
- незалежні `operator_admission`, `deployment_accepted`, `mission_admission`, `movement_permission`
- фізичне гальмо `RELEASED`/`READY` лише з `OPERATOR_PHYSICAL`; датчика положення гальм немає (`BRAKE_POSITION_SENSOR_ABSENT`)
- свіжа оптична поза
- HOLD-only тримає milliduty 0

DUTY у `linear_controller.py` зашитий `0.02`. Транспорт має experimental ceiling `0.15`, Lua first-motion пакета — `0.02`. Для LIVE Control брати чинний стельовий ліміт уже прийнятого пакета, не піднімати його з цього контракту.

## 6. Семантика ACK

Розрізняти три рівні.

1. **IPC ACK** — `ok:true` означає, що Owner прийняв кадр і повернув `command`. Це не фізичне завершення.
2. **Командний стан** — DISARM/ARM/BRAKE мають власні `state`.
3. **Спостережений стан ровера** — HEARTBEAT, поза, PWM, STOP snapshot.

| Дія | IPC `ok:true` | Успіх, який можна показати | Що не є доказом |
|---|---|---|---|
| DISARM | запис QUEUED/статус | пізніше `DISARMED_OBSERVED` | COMMAND_ACK 400, сам IPC ok |
| ARM | `QUEUED` або одразу `REJECTED` | `ARMED_OBSERVED` | ARM не відкриває тягу |
| BRAKE_APPLY | `state=REQUESTED` | пізніше PWM/команда APPLY; механіка UNKNOWN | PWM 999 |
| BRAKE_RELEASE | `REQUESTED` або `BLOCKED` | механіка UNKNOWN без датчика | ACK, PWM |
| MISSION_PREVIEW | `state=DRAFT` або `BLOCKED` | план маршруту | дозвіл на рух |
| MISSION_REQUEST | `DRAFT`, далі upload у tick | `VERIFIED` після readback | виконання AUTO |
| STOP_STATUS | snapshot | `stop_latch`, `blocking_reasons` | `movement_allowed` зараз false |
| Втрачена відповідь | немає | читати STATUS / повторно не слати новий рух | повтор DISARM з новим id допустимий лише як новий запит після читання статусу |

Beta 1.0 DEMO ACK (`controller.py:246-274`) вимагає кадр Owner з `stopped`, `brake`, `armed`. LIVE Control має зберегти цю семантику на Backend, але брати факти лише з фізичних GET/IPC, не з DEMO plant.

Таймаут або `ok:false` для руху → безпечний STOP/HOLD, без повторної відправки тієї самої спроби.

## 7. Швидкість і підтвердження зупинки

Фактична виробнича швидкість **не підтверджена**.

- `DAY 36/stage-d1/velocity_stationary.py`: `production_velocity` лишається `UNCONFIRMED`, доки немає фізичного вимірювання latency.
- LIVE_READONLY: `telemetry.speed_mps` — число або `null`. `null` = невідомо, не нуль (`TELEMETRY-CONTRACT.md`, `mapper.py:165-171`).
- `stopped=true` у mapper ставиться лише коли швидкість є числом і дорівнює 0. Невідома швидкість не дає `stopped=true`.
- First-motion більше не підставляє відсутню `speed_m_s` як `0.0`. Невідома швидкість лишається невідомою: START блокується `SPEED_UNCONFIRMED`, спокій не підтверджується, реверс чекає.
- ExternalNav snapshot дає `pose_fresh` при віці пози ≤ 0.2 с (`installed-externalnav.py:244-271`). Поза ≠ швидкість.
- VESC RPM не є шляховою швидкістю ровера.

Підтвердження зупинки:

- MissionOwner: `check_stopped` — свіжі `hold_at` і `stationary_at` у межах `max_stop_age_s`, плюс нова поза після зупинки.
- Лінійний контролер: `|speed_m_s| <= 0.02` і `|залишок| <= 0.05 м` (`linear_controller.py:19-20, 196`).
- DAY 36 HOME gate додатково чекає `stop_confirmed` і фізичний APPLY; без датчика гальма стан `UNKNOWN`.
- `WAIT_STOP_BEFORE_REVERSAL`: зміна FORWARD/REVERSE лише після підтвердженого спокою.

Поки production velocity `UNCONFIRMED`, LIVE Control показує швидкість як невідому, якщо Owner не віддав свіже число. Нуль команди тяги не є підтвердженням зупинки.

## 8. Прямолінійний рух уперед і назад

Робочий планувальник: `LinearMotionController.choose_direction` / `tick`.

- Координата `s` уздовж осі маршруту, yaw корпусу не розвертається.
- `delta * heading_sign > 0` → FORWARD, інакше REVERSE.
- Duty знак: FORWARD додатний, REVERSE від’ємний, стеля пакета.
- Реверс лише після `|speed| <= STOP_SPEED_M_S`.
- First-motion маршрут: `[0.0, 2.0, 0.0]` (`linear_traction_mission.py`, `mission_package.json`).
- Транспорт: `NAMED_VALUE_INT` name `UGVTRACTN1`, sys 255, comp 190, milliduty = duty * 10000, lease 350 мс.
- Lua: `vehicle:set_steering_and_throttle(0, duty)`, steering завжди 0.

DAY 36 `MissionBackend` фізичний reverse блокує: `REVERSE_BLOCKED_PENDING_ACCEPTANCE`. Це офлайн-контур із mock sinks.

MissionOwner reverse планує в `preview_route` (`reverse` flag), виконує через ArduPilot AUTO waypoints, не через `UGVTRACTN1`.

Два шляхи не змішувати в одному START.

## 9. Автоматичні гальма

Робочий код: `BrakeLink.tick` у серійному tick Owner, команди SERVO5/6 functions 94/95.

Правила, які вже є:

- HOLD-only: лише APPLY, RELEASE заборонений `BRAKE_HOLD_ONLY`
- `BRAKE_APPLY` завжди latch STOP і запит APPLY
- ізольований SERVICE/WEB MANUAL може RELEASE лише в своєму циклі
- first-motion `BrakeTractionCoordinator.request_apply` на STOP/fault; RELEASE сам не робить
- Lua first-motion тримає throttle 0, якщо PWM APPLY 999
- PWM лишається командою; `pwm_is_proof=false`

Автоматичний APPLY на завершенні місії:

- MissionOwner: після останнього waypoint → HOLD, потім спостережений HOLD + stationary
- LinearTractionMission: `MISSION_COMPLETE` → duty 0; APPLY має виконати Owner/BrakeLink, окремого HOME APPLY у цьому класі немає
- DAY 36 `_home_gate`: спочатку APPLY, потім чекає фізичний APPLIED; без датчика не завершує COMPLETE

Для LIVE Control COMPLETE підтверджувати лише після duty 0, спокою і APPLY. Механічний затиск лишати UNKNOWN, доки немає датчика.

## 10. Завершення місії в HOME

Три різні HOME не змішувати.

1. **Локальна EKF HOME Pixhawk** — `--local-ekf-bench-action home`, стан `HOME_CONFIRMED`. Це запис/перевірка `HOME_POSITION`, не місія.
2. **Маршрутна HOME** — `HOME_FRONT_DATUM`, `s=0`. `round_trip` додає повернення в 0. Завершення: останній waypoint, `MISSION_CURRENT.mission_state==5`, потім HOLD + `check_stopped` + допуск `home_tolerance_m` / lateral (`dynamic_mission.owner_progress`). Інакше `ABORTED`.
3. **First-motion HOME** — остання точка маршруту `0.0`. `MISSION_COMPLETE` після прибуття і спокою. Реверс додому лише після підтвердженої зупинки на 2.0 м.

`via_markers=[23,24]` для цілі 25 будує `HOME→ID23→ID24→ID25→ID24→ID23→HOME`.

Після COMPLETE auto-resume немає. Наступна місія — новий явний цикл.

## 11. Повторний запуск без restart Owner

| Контур | Повтор без restart Owner | Обмеження |
|---|---|---|
| DISARM / BRAKE_APPLY / STATUS | так | новий `request_id` |
| ARM | так, якщо знову eligible | boot-bound `--web-arm-boot-id` |
| MissionOwner після `COMPLETED` | можливо: `mission_upload_ready` блокує лише `RUNNING/HOLD/FAILED` | новий preview/request; новий admission marker/claim на новий `request_id` |
| MissionOwner після `FAILED` | ні, до окремого приймання | `Потрібне окреме приймання після помилки` |
| MissionOwner після restart Owner | виконання не переживає restart | admission/session губляться |
| First-motion після COMPLETE | так, через `MOTION_START` | `rearm_after_complete()` лише після COMPLETE + спокій + APPLY; STOP latch не скидається |
| First-motion після STOP | ні без нового допуску | `terminal` + `NO_AUTOMATIC_RESUME`; `reset()` як і раніше `STOP_RESET_FORBIDDEN` |
| First-motion через `motion-admit.json` | ні | файл не стартує тягу; START лише `MOTION_START` |
| Admission first-run | новий `request_id` дає новий claim | старий claim не повторюється |

Висновок: повтор місії без restart Owner для MissionOwner після успішного COMPLETE закладений. Для first-motion зараз потрібен новий життєвий цикл loop; безпечний мінімум — метод `rearm_after_complete()` лише після COMPLETE + HOLD + DISARMED + APPLY + спокій, без зняття STOP reset-ом тяги. Після STOP/FAULT повтор лише після явного нового допуску, не автоматично.

## 12. Що вже можна інтегрувати Cursor №2

Робочий код, який LIVE Control має використати без переписування:

- IPC кадр, nonce, peer cred, `OwnerClient`
- DISARM / STATUS
- STOP_STATUS і HTTP production-stop
- BRAKE_APPLY
- читання ARM_STATUS лише якщо ARM зареєстрований
- MISSION_PREVIEW / REQUEST / STATUS лише в місійному профілі
- GET телеметрії адаптера LIVE_READONLY як джерело кадру
- відображення невідомої швидкості як `null`
- відмова повторювати команду після втрати відповіді

Поточний LIVE_READONLY Backend/Frontend лишається read-only. Новий профіль LIVE не повинен ламати `409 readonly` у LIVE_READONLY.

HMI → фізичний Owner, цільове відображення:

| HMI | Фізичний виклик зараз | Стан |
|---|---|---|
| DISARM | IPC `DISARM` | готово |
| ARM | IPC `ARM` | код є, у HOLD-профілі вимкнено |
| APPLY | IPC `BRAKE_APPLY` | готово |
| RELEASE | IPC `BRAKE_RELEASE` | код є, HOLD-only блокує |
| STOP | GPIO / latch; найближчий IPC: `BRAKE_APPLY` + читання STOP_STATUS | окремого STOP op немає |
| RESET | IPC `STOP_RESET` | на HOLD-only вимкнено |
| START | IPC `MOTION_START` | код є; у HOLD-профілі `UNKNOWN_OPERATION` |
| PAUSE | IPC `MOTION_PAUSE` | код є; у HOLD-профілі `UNKNOWN_OPERATION` |
| RESUME | IPC `MOTION_RESUME` | код є; у HOLD-профілі `UNKNOWN_OPERATION` |
| STOP | GPIO / `BRAKE_APPLY`; у motion-профілі також `MOTION_STOP` | HOLD-профіль без `MOTION_STOP` |
| статус місії | IPC `MISSION_STATUS` / `MOTION_STATUS` або GET admission | лише місійний / first-motion профіль |

Cursor №2 на Backend:

1. У LIVE читати ті самі Owner GET, що адаптер.
2. Команди слати лише через gateway → `backend.sock`.
3. Не відкривати serial, не слати MAVLink з HMI.
4. Не мапити DEMO plant на LIVE.
5. Поки Owner не в місійному/first-motion профілі з окремим допуском і пакет 29.2 не встановлений окремим apply, START/PAUSE/RESUME відповідати `blocked` / `no_permit`, не імітувати успіх.
6. Не повторювати `MOTION_*` після втраченої відповіді. Читати `MOTION_STATUS` / GET.
7. ARM лишається окремим `ARM`. Upload маршруту лишається `MISSION_PREVIEW` / `MISSION_REQUEST`.

## 13. Реалізація 29.2

Зберегти всі чинні захисти. Не додавати другий Owner, другий serial, обхід HOLD-only, PWM-як-доказ, auto-resume, ARM-як-допуск тяги.

Код: `BETA1-OWNER-MISSION-IPC-29.2/payload/`. Інсталятор і rollback підготовлені, на Pi не застосовувались.

### 13.1 IPC операції

Окремий allowlist `MOTION_OPERATIONS` у наявному `OwnerServer`:

- `MOTION_START`
- `MOTION_PAUSE`
- `MOTION_RESUME`
- `MOTION_STOP`
- `MOTION_STATUS`

Це тонкі обгортки `MotionIpc` над уже існуючими `MissionOwner` і `ProductionTractionLoop`. Новий контролер не писався.

Реєструвати їх лише коли запущено first-motion або dynamic mission. У `current-hold-only` операції відсутні → `UNKNOWN_OPERATION`.

Payload:

```json
{"profile":"linear_home_2m_home"}
```

або для маршруту MissionOwner той самий payload, що `MISSION_REQUEST`.

### 13.2 START

`MOTION_START` приймається лише якщо одночасно:

- STOP latch знятий штатним шляхом, не first-motion reset
- ARM окремою командою `ARM`; first-motion START вимагає вже спостережений ARMED; MissionOwner `admit_execution` як і раніше вимагає DISARMED
- DISARMED на момент admission / upload
- підтверджений спокій
- APPLY
- свіжа поза
- inhibit/cutoff відповідають уже допущеному motion profile
- немає активного STOP/FAULT/terminal без нового допуску
- reverse ще не починається

Далі викликати наявний `ProductionTractionLoop.start()` **або** наявний `admit_execution()` для MissionOwner, не обидва.

IPC ACK START = `QUEUED`/`REQUESTED`. Успіх кадру = GUIDED або AUTO за профілем, свіжа поза, далі спостережений рух. Нуль швидкості одразу після START ще не COMPLETE.

Файл `motion-admit.json` як прихований START для LIVE Control не використовувати.

### 13.3 PAUSE

`MOTION_PAUSE` з RUNNING:

- milliduty 0 через наявний transport
- HOLD / APPLY через наявний BrakeLink
- швидкість має стати підтвердженим спокоєм
- стан `PAUSED`, не `COMPLETED`
- auto-resume немає

Це той самий шлях, що MissionOwner уже використовує для `HOLD_REQUIRED`, але зі збереженням можливості RESUME. Поточний `owner_progress` після HOLD ставить `COMPLETED/ABORTED` — для операторської паузи цей перехід треба не викликати.

### 13.4 RESUME

`MOTION_RESUME` лише з `PAUSED`, не з STOP/FAULT/COMPLETE:

- знову перевірити START-gates
- новий явний допуск оператора
- спокій підтверджений
- після STOP RESUME заборонений; потрібен новий START після штатного зняття STOP

### 13.5 STOP з HMI

Мінімум без нового MAVLink:

1. Owner latch STOP (наявний production latch)
2. milliduty 0
3. `BRAKE_APPLY`
4. cutoff `UGVSTOPC1=1`

HMI STOP у LIVE має лишатися доступним навіть коли START заблокований. LIVE_READONLY як і раніше не шле STOP на ровер.

### 13.6 Повтор після COMPLETE

Після COMPLETE + HOLD + DISARMED + APPLY + спокій дозволити новий `MISSION_PREVIEW` / `MOTION_START` у тому ж процесі Owner. First-motion: скинути лише mission/controller phase, не `stop_latched` тягового STOP. Після STOP повтор без нового допуску заборонити.

### 13.7 Швидкість

Поки `production_velocity=UNCONFIRMED`:

- публікувати `speed_mps=null`, якщо немає свіжого підтвердженого виміру
- не брати default `0.0` з first-motion snapshot
- `stopped` підтверджувати окремим stationary evidence, не нулем команди

## 14. Заборони для Cursor №2

- не змінювати Pi в межах підготовки Frontend/Backend, доки немає окремого допуску
- не викликати SERVICE/MT/HTTP brake routes як LIVE місію
- не знімати `BRAKE_HOLD_ONLY` з HMI
- не вважати ARM, RELEASE, START успішними за одним IPC `ok:true`
- не підставляти DEMO швидкість, PWM або кадри
- не обходити `FAILED` місії і first-motion `NO_AUTOMATIC_RESUME`
- не змішувати MissionOwner AUTO і `UGVTRACTN1` в одному START

## 15. Короткий висновок

Фізичний Owner зберігає єдиний MAVLink serial і наявний Unix IPC. Додані операції `MOTION_START`, `MOTION_PAUSE`, `MOTION_RESUME`, `MOTION_STOP`, `MOTION_STATUS` поверх існуючих First-motion і MissionOwner. ARM і mission upload лишаються окремими наявними командами. Реверс чекає підтвердженої зупинки. Невідома швидкість не стає нулем. Heartbeat gate `< 1.5 с` збережено.

Поки пакет 29.2 не встановлений на Pi окремим допуском Codex, Cursor №2 має відхиляти LIVE START/PAUSE/RESUME. Після apply і окремого Owner restart у місійному або first-motion профілі Backend викликає ці op через gateway → `backend.sock`. `current-hold-only` як і раніше не реєструє motion ops.
