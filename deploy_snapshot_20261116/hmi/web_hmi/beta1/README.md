# Web HMI Beta 1.0 для Windows

[Контракт для CURSOR №1 та №2](API.md). Окремий Flask Blueprint у web_hmi.
Один процес, один потік watchdog, один записувач SQLite. Запуск без Linux runtime,
CAN, Pixhawk, VESC, Pi та старого симулятора. Лише loopback DEMO.
Цей модуль не встановлювати на ровер як LIVE-керування. LIVE не підключений.
Профіль LIVE_READONLY лише читає кадри фізичного Owner через окремий адаптер
і блокує всі операторські команди, включно зі STOP. STOP лишається індикатором
фізичного стану. Внутрішній прийом `/owner/frame` зберігається окремо.
Статуси АКБ і VESC у /state беруться лише з відповідної телеметрії Owner.
Невідома АКБ лишається UNKNOWN і не заповнюється напругою VESC.
Наявність цього Backend не підтверджує LIVE-розгортання.

## PowerShell з кореня worktree (Python 3.12)

```powershell
if (!(Test-Path .venv\Scripts\python.exe)) { python -m venv .venv }
$python = (Resolve-Path .venv\Scripts\python.exe).Path
& $python -m pip install Flask==3.1.3
Set-Location deploy_snapshot_20261116\hmi\web_hmi
& $python -m unittest beta1.test_api -v
$env:BETA_OPERATOR = [guid]::NewGuid().ToString('N')
$env:BETA_ENGINEER = [guid]::NewGuid().ToString('N')
$env:BETA_SIMULATOR = [guid]::NewGuid().ToString('N')
& $python -m beta1 beta1\demo.json
```

Перед запуском сервера передайте відповідному локальному клієнту лише його токен.
Базова адреса http://127.0.0.1:5051/api/beta1. Для перевірки у процесі з тим самим токеном

```powershell
Invoke-RestMethod http://127.0.0.1:5051/api/beta1/state -Headers @{Authorization="Bearer $env:BETA_OPERATOR"}
```

Зупинка Ctrl+C. Дані у %LOCALAPPDATA%\UGV-Beta1-DEMO. Не відкривати два
процеси з одним каталогом. Для інтеграції в локальний Flask застосунок викликати
beta1.install(app, profile, tokens, directory) один раз, при завершенні
app.extensions["beta1"][2](). Не підключати до виробничого WSGI.
Файли __init__.py та __main__.py відповідають за API і запуск, controller.py за
стани і порт Owner, telemetry_status.py за статуси АКБ і VESC, journal.py за
журнали, test_api.py і test_telemetry_status.py за тести.

demo.json — суто синтетичні ID, межі, параметри та координати. Реальна
marker_map.json має інший крок. Для нової карти змінити map_id, вказати
прийнятий діапазон і координати центрів у метрах від HOME, зі знаком за напрямком руху.
Не конвертувати duty у швидкість без випробувань. Фізичні ліміти не визначені.

## Інтеграція

1. CURSOR №1 читає state, перевіряє fresh, age_ms і data[source].fresh.
   Після натискання звіряти pending.id та ack.id, ok і фактичний стан.
   Не показувати застарілі виміри як поточні. Користувач DEMO ідентифікується
   роллю. Токен інженера й симулятора не вбудовувати в операторський клієнт.
2. CURSOR №2 передає повні знімки, навіть за відсутності руху. Перед обробкою
   pending перевіряти stop, враховувати явний повторний ARM і SERVICE_OFF.
   Після перезапуску перший pending є STOP. Надсилати ACK з кадром, знятим
   після запиту, лише після виконання умов. При відмові передати ok=false.
   Таймаут 2 с, STOP залишається до підтвердження. Місія починається після
   ACK START із нульовою швидкістю. Рух лише за traction_allowed і за
   velocity_mps. При COMPLETE дочекатись повної зупинки та APPLY, потім ACK.
   SERVICE_ON та RELEASE потребують підтвердження RELEASE. При SERVICE_ON
   спочатку блокувати обидва джерела тяги. STOP має пріоритет над RELEASE.
3. Без кадрів показувати невідомий стан. Після STOP підтвердити зупинку,
   за потреби виконати DISARM, вийти із сервісу, відновити допуски.
   Для наступного руху: явний ARM, обрати місію та START.
   Для SERVICE після STOP: явний RESET без ARM, RELEASE і START, потім SERVICE.
   Жодного автоматичного скидання STOP і жодного автоматичного RESUME.
4. Журнал асинхронний. Спільне вікно 50 000 останніх подій, черга 1024.
   log показує втрати, ротацію за процес, чергу та вільний диск. Лічильники
   місій додаються при завершенні, пробіг за різницями позицій протягом місій.
   runtime_ms враховує попередні запуски до останнього запису. Аварійне
   завершення може втратити чергу. ZIP містить обмежену проєкцію подій,
   числові параметри, версію і доступні числові поля Pixhawk. Довільні рядки
   джерел та файли ОС виключені. Повні очищені знімки доступні в JSONL.
