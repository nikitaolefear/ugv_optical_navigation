# UGV №1 — Web HMI Beta 1.0 · інженерні гальма

Сенсорний інтерфейс оператора і окрема інженерна сторінка гальмівної системи.
Гілка `feature/ugv-beta1-brake-engineering-hmi`. База `41ddf2b`. У main не зливалось, live install не виконувався.

Frontend читає і керує лише через існуючий Backend:
`http://127.0.0.1:5051/api/beta1`.
Альтернативний API і власний симулятор не створювались.

## Запуск на Windows

Потрібні два процеси: один Backend і один Frontend. PowerShell, без `&&`.

### 1. Backend (лише якщо 5051 ще вільний)

Не запускайте другий Backend, якщо `127.0.0.1:5051` уже слухає.
Інакше з worktree CODEX LOCAL:

```powershell
cd C:\Users\user\UGV-Day30\beta1-hmi-backend
$python = (Resolve-Path .venv\Scripts\python.exe).Path
Set-Location deploy_snapshot_20261116\hmi\web_hmi
$env:BETA_OPERATOR = [guid]::NewGuid().ToString('N')
$env:BETA_ENGINEER = [guid]::NewGuid().ToString('N')
$env:BETA_SIMULATOR = [guid]::NewGuid().ToString('N')
& $python -m beta1 beta1\demo.json
```

Симулятор кадрів Owner запускає CURSOR №2. Без кадрів HMI показує НЕВІДОМО / ЗАСТАРІЛО.

### 2. Frontend

Передайте Frontend лише операторський токен того самого Backend:

```powershell
cd C:\Users\user\UGV-Day30\ugv-beta1-hmi-frontend\hmi\beta1-frontend
$env:BETA_OPERATOR = '<операторський токен Backend>'
python serve.py --host 127.0.0.1 --port 8765
```

Або:

```powershell
cd C:\Users\user\UGV-Day30\ugv-beta1-hmi-frontend\hmi\beta1-frontend
.\start-local.ps1
```

`start-local.ps1` не піднімає другий Backend, якщо 5051 уже зайнятий.
Якщо Backend стартує цей скрипт, операторський токен зберігається локально в
`%LOCALAPPDATA%\UGV-Beta1-Frontend\operator.token` і не комітиться.

Відкрийте: [http://127.0.0.1:8765/](http://127.0.0.1:8765/)

Браузер ходить на той самий origin `/api/beta1`. `serve.py` проксує запити на
`http://127.0.0.1:5051/api/beta1` і підставляє операторський Bearer для операторських маршрутів.
Інженерні маршрути `/api/beta1/engineering/*` отримують інженерний Bearer лише після
окремого входу на `/hmi/engineering/login`. Інженерний токен лишається в середовищі
проксі (`BETA_ENGINEER`) і не потрапляє в JavaScript, URL чи localStorage.
Операторський токен інженерних прав не дає. Токен не передається в URL.

Інтегрований DEMO: з кореня worktree `.\Demo.ps1 Start` після створення `.venv`.
Якщо задати `BETA_ENGINEER` перед стартом, цей самий код вводиться на сторінці
«Гальмівна система». Секрет у репозиторій не записується.

Якщо Backend у DEMO, на панелі видно мітку **DEMO · Backend**.

## Межі

- Немає live install на Raspberry Pi.
- Backend, Lua, Owner і VESC не змінювались.
- `/api/beta1/owner/*` з Frontend заборонено.
- На живому ровері ARM / RELEASE / START / STOP не виконувались.
- Engineering Log і діагностичний ZIP вимагають ролі engineer; операторський клієнт отримує відмову API.

## Розділи UI

1. **Головна** — стан з `GET /state`, ARM/DISARM за підтвердженим `armed`, START/PAUSE/RESUME/CANCEL, постійний STOP.
2. **Місії** — конструктор і бібліотека через `/plan` і `/missions`.
3. **Service Mode** — SERVICE_ON/OFF, APPLY/RELEASE, PWM, журнал.
4. **Телеметрія** — вкладки з `telemetry.data`, свіжість і невідомі поля.
5. **Налаштування** — `PUT /defaults`, карта профілю, тема. Вкладка **Інженерні** відкриває сторінку **Гальмівна система**.
6. **Журнал** — `GET /logs/operator`, фільтри, CSV і JSONL.
7. **Гальмівна система** — DEMO, SERVO5/SERVO6, BOTH, калібрування, лише чинні `/engineering/brakes/*`.

## Скриншоти

Файли `.png` ігноруються `.gitignore`. Знімки після підключення API лежать локально в
`C:\Users\user\UGV-Day30\ugv-beta1-hmi-frontend\docs\hmi-beta1\`:

- landscape 1280×800: `api-landscape-home.png`, `api-landscape-missions.png`,
  `api-landscape-service.png`, `api-landscape-telemetry.png`,
  `api-landscape-settings.png`, `api-landscape-journal.png`
- portrait 800×1280: `api-portrait-home.png`, `api-portrait-home-full.png`,
  `api-portrait-missions.png`, `api-portrait-service.png`,
  `api-portrait-telemetry.png`, `api-portrait-settings.png`,
  `api-portrait-journal.png`
