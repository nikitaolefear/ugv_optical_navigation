# UGV №1 — Web HMI Beta 1.0 · статуси телеметрії

Сенсорний інтерфейс оператора, інженерна сторінка гальм і відображення статусів АКБ / VESC.
Гілка `feature/ugv-beta1-hmi-frontend-telemetry-status`. База `a6af0b2`. У main не зливалось, live install не виконувався.

Frontend читає і керує лише через існуючий Backend:
`http://127.0.0.1:5051/api/beta1`.
Альтернативний API і власний симулятор не створювались.

Статуси беруться з `GET /api/beta1/state` і `GET /api/beta1/telemetry`:
`power.battery.status`, `power.vesc_c.status`, `power.vesc_d.status`.
АКБ, VESC C і VESC D незалежні. Напруга VESC не підставляється замість невідомої АКБ.

| Статус API | Показ |
|---|---|
| UNKNOWN | Невідомо |
| STALE | Дані застаріли |
| OK | OK |
| IDLE | IDLE |
| ACTIVE | ACTIVE |
| FAULT | FAULT і помітне попередження |

## Запуск на Windows

Потрібні процеси Backend DEMO і Frontend. PowerShell, без `&&`.
Не запускайте другий Backend, якщо `127.0.0.1:5051` уже слухає.

### 1. Backend статусів телеметрії (лише якщо 5051 вільний)

Використовуйте існуючий worktree Backend, без його редагування:

```powershell
cd C:\Users\user\UGV-Day30\beta1-hmi-backend-telemetry
```

Якщо порт зайнятий іншим DEMO-стеком, спочатку зупиніть той стек, потім підніміть Backend цієї гілки.
Не LIVE, не ARM, не фізичний рух.

### 2. Frontend

```powershell
cd C:\Users\user\UGV-Day30\ugv-beta1-hmi-frontend-telemetry-status\hmi\beta1-frontend
$env:BETA_OPERATOR = '<операторський токен Backend>'
python serve.py --host 127.0.0.1 --port 8765
```

`serve.py` проксує `/api/beta1` на `http://127.0.0.1:5051/api/beta1`.
Інженерний токен лишається в середовищі проксі і не потрапляє в JavaScript, URL чи localStorage.

Відкрийте: [http://127.0.0.1:8765/](http://127.0.0.1:8765/)

## Межі

- Немає live install на Raspberry Pi.
- Backend, Lua, Owner, керування приводами і гальмами не змінювались.
- `/api/beta1/owner/*` з Frontend заборонено.
- Шість розділів, ролі оператора і постійний STOP збережено.

## Розділи UI

1. **Головна** — стан з `GET /state`, статуси АКБ / VESC C / VESC D, ARM/DISARM, START/PAUSE/RESUME/CANCEL, постійний STOP.
2. **Місії** — конструктор і бібліотека через `/plan` і `/missions`.
3. **Service Mode** — SERVICE_ON/OFF, APPLY/RELEASE, PWM, журнал.
4. **Телеметрія** — вкладки з `telemetry.data` і статусами `power.*`.
5. **Налаштування** — `PUT /defaults`, карта профілю, тема. Вкладка **Інженерні** відкриває сторінку **Гальмівна система**.
6. **Журнал** — `GET /logs/operator`, фільтри, CSV і JSONL.
7. **Гальмівна система** — DEMO, SERVO5/SERVO6, BOTH, калібрування, лише чинні `/engineering/brakes/*`.


## Регресійна перевірка статусів (OFFLINE)

```bash
node --test hmi/beta1-frontend/tests/power-status.test.cjs
```

Команда з кореня репозиторію, Node.js із вбудованим модулем `node:test`.
Перевіряються UNKNOWN без підміни АКБ напругою VESC, FAULT, STALE,
втрата зв'язку після успішного опитування та відновлення. При помилці
оновлення раніше відомі статуси живлення показуються як STALE, а UNKNOWN
не змінюється. Це тест логіки DOM із підставними відповідями API, не фізичне
приймання планшета.
