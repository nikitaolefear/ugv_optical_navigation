# Інтегрована Web HMI Beta 1.0 на Windows

З кореня worktree у PowerShell, Python 3.12. Перші дві команди потрібні для нового середовища.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install Flask==3.1.3
.\Demo.ps1 Start
.\Demo.ps1 Status
.\Demo.ps1 Verify
.\Demo.ps1 Stop
~~~

Якщо політика PowerShell блокує локальний файл, для одного виклику можна виконати
`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Demo.ps1 Start`.

* Відкрити http://127.0.0.1:8765/ для HMI, http://127.0.0.1:5062/ для консолі моделі.
  Backend працює на 127.0.0.1:5051. Усі три служби у спільному процесі.
  Окремі старі запускачі одночасно не запускати. Зайнятий порт блокує старт.
* Використовується [контракт Backend](deploy_snapshot_20261116/hmi/web_hmi/beta1/API.md)
  та профіль BETA1-SIMULATOR/profile_corridor_25m.json. Токени генеруються в пам'яті.
  Дані SQLite, бібліотека та службові файли у BETA1-SIMULATOR/runtime/integrated/.
  Доступ призначено для довіреного локального комп'ютера.
* Verify явно запускає дві місії через HTTP-проксі Frontend. Виконувати один раз з HOME
  на свіжому запуску без паралельних дій оператора. Після повторного Start збережений
  журнал спричиняє захисний STOPPED. Verify перевіряє стан, виконує DISARM для IDLE
  і окремий ARM. Звичайний Start руху не дозволяє. Stop перевіряє безпечний стан
  перед закриттям. При помилці перевірити stack.log і стан процесу.
* Контрольний прогін дав HOME 0 → M1 2,4562 м (COMPLETE, HOLD, APPLY), окремо
  RETURN_HOME назад 0,0466 м (COMPLETE, HOLD, APPLY), потім DISARMED, APPLY, IDLE,
  0 м/с. Допуск 0,05 м. Перевірено HTTP, без автоматизації кліків у браузері.
  Стек призначений тільки для локального DEMO, без підтвердження готовності до LIVE.
