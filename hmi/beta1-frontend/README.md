# UGV №1 — Web HMI Beta 1.0 · DEMO, LIVE_READONLY і LIVE_CONTROL

Сенсорний інтерфейс оператора зі збереженими розділами Beta 1.0, профілем
перегляду фізичної телеметрії та окремим профілем LIVE Control.

База цієї гілки: `integration/ugv-beta1-power-telemetry` @ `1c12e2f`.
У main не зливалось. Raspberry Pi не змінювався.

## Профілі

| Профіль | Роль | Джерело даних | Команди |
|---|---|---|---|
| DEMO | ОПЕРАТОР | локальний Backend `/api/beta1` | як у чинному DEMO; після STOP SERVICE дає `stop_latched`, скидання лише підтвердженим RESET |
| LIVE_READONLY | СПОСТЕРІГАЧ | фізичне live-джерело · Owner через Backend `/api/beta1` | усі фізичні команди, включно зі STOP, заблоковано |
| LIVE_CONTROL | observer після входу з планшета; operator після окремого логіну | Backend і Owner через `/api/beta1` | рух лише при `motion_ready`; STOP/DISARM лише при підтвердженому захисному каналі; бібліотека місій доступна оператору |

Fixtures у `fixtures/` лишаються лише для локальних перевірок: `serve.py --fixtures`.
Вони не є LIVE-підключенням і не підтверджують фізичну готовність.

## LIVE_READONLY

Показуються Pixhawk CONNECTED окремо від режиму FC, EKF, АКБ, VESC, ESC Telemetry, гальма, STOP, Inhibit, оптична навігація.
`telemetry.speed_mps=null` відображається як «Невідомо»; достовірний нуль — як `0.00 м/с`.
Канали `telemetry.data.esc.channels` не ототожнюються з VESC C/D або АКБ.
ESC №2 і ESC №3 показуються як окремі канали, без призначення лівому чи правому VESC.
Свіжі ESC показують напругу, температуру, джерело і свіжість; відсутні струм, RPM, duty і fault — «Невідомо».
АКБ читається лише з `power.battery`. Напруга ESC не підставляється як напруга АКБ.
Блок BMS підготовлено для майбутніх джерел CAN і Bluetooth: напруга, струм, SOC, потужність, температура, залишок ємності, стан BMS.
Контракт Backend: `fix/ugv-beta1-physical-power-diagnostics` @ `afd664c` / `TELEMETRY-CONTRACT.md`.
Статуси `UNKNOWN`, `UNAVAILABLE`, `STALE`, `FAULT` підписані явно.
Симуляційні значення DEMO не підставляються.

STOP лишається видимим як фізичний статус і на ровер не надсилається.

## LIVE_CONTROL

Окремий профіль. Не плутати з DEMO і LIVE_READONLY.

Підготовлено інтерфейс:
- ARM / DISARM
- START / PAUSE / RESUME
- STOP / RESET STOP
- Service Mode
- місії за координатами прямолінійного коридору
- готовність до руху
- причини блокування
- підтвердження небезпечних команд
- фактичний ACK від Backend

Рух лише прямолінійний, уперед або назад. Зміна напрямку лише після повної зупинки.

Контракт Cursor №2: `LIVE-CONTROL.md` у Backend worktree.
`motion_ready` керує ARM/START та іншими командами руху.
STOP і DISARM керуються `protective_command_available` і
`command_permissions.STOP|DISARM`, а не готовністю до руху.
Поки захисний канал недоступний, UI пише, що фізичне виконання не підтверджено,
і вимагає незалежної аварійної зупинки.
ACK показується лише після підтвердження Backend. HTTP-квитанція не є ACK.
Симуляційна готовність не підставляється.
Поля: `fixtures/LIVE-CONTROL-ASSUMPTIONS.md`.

## Запуск LIVE_READONLY проти локального Backend

Спочатку Backend LIVE_READONLY і адаптер, потім:

```powershell
python serve.py --host 127.0.0.1 --port 8765 --profile LIVE_READONLY
```

Локальна перевірка UI без Backend:

```powershell
python serve.py --host 127.0.0.1 --port 8766 --profile LIVE_READONLY --fixtures --fixture unknown
```

## Запуск LIVE_CONTROL

Профіль вмикається окремо. Чинні DEMO і LIVE_READONLY не змінюються.

```powershell
python serve.py --host 127.0.0.1 --port 8767 --profile LIVE_CONTROL
```

Або в UI: Налаштування → Система → профіль `LIVE_CONTROL`.

Локальна перевірка без Backend LIVE Control:

```powershell
python serve.py --host 127.0.0.1 --port 8768 --profile LIVE_CONTROL --fixtures --fixture blocked
```

Якщо локальний Backend ще в DEMO або LIVE_READONLY, LIVE_CONTROL показує
блокування і не надсилає фізичні команди.

## Перевірки

```powershell
node --test hmi/beta1-frontend/tests/power-status.test.cjs
node --test hmi/beta1-frontend/tests/live-readonly.test.cjs
node --test hmi/beta1-frontend/tests/adapter-readonly.test.cjs
node --test hmi/beta1-frontend/tests/power-telemetry.test.cjs
node --test hmi/beta1-frontend/tests/live-control.test.cjs
```

## Межі

- Frontend не викликає `/api/beta1/owner/*`.
- Автентифікацію Backend не обходити.
- Fixtures не є LIVE-підключенням і не є handshake.
- Симуляція не підтверджує фізичний стан.
- На Raspberry Pi у цьому вікні не встановлювати.
