# DAY41 | Незалежне офлайн-приймання Stage C/D D6.12

**FAIL. Live installation — NO. Live motion — BLOCKED.** Немає підтвердженого стандартного підключення mission desk і повного проходження обов’язкових тестів. Недоступні перевірки нижче позначено окремо. Результат DAY39 незалежний від рішення щодо D6.12.

Перевірено Git-об’єкт `a18bb6037dfaa5da47cf3d584898c4f507de5b70`. На момент перевірки remote feature/ugv-day38-stage-d612-startup-completion вказував на `21e273120d89585a742c094e0e1cf136b79a21f6`. Цей новіший стан не приймався. Критерії взято з D6.11 `3bcf87dfc9eb06ecec4284e01a0e6cbc97dd3bbc` і runbook у ZIP. Посилання на рядки стосуються розпакованого ZIP, якщо не зазначено інше. Pi, обладнання, запуск місії, зміни кандидата, обхід захистів і merge не виконувалися.

## Пакет і Stage B

- PASS для цілісності `DAY 38/stage-d612/ugv-stage-cd-d612.zip`, 163058 байтів, SHA-256 `9f96fdff0fa766a8e8274e176b82cc49929f429a907904ad875187d63d010e2b`. 47 унікальних записів, ZipFile.testzip() без помилок, 46/46 за `sha256sum --strict -c SHA256SUMS`. Звірено before/after FILE-MANIFEST.json з manifest.json і вмістом original та candidate, 33 цілі, 5 оригіналів і 28 додавань. TARGETS та 11 DEPENDENCIES узгоджені з manifest.
- Stage B source ZIP SHA-256 `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf` збігається. Знайдено точні байти 7/11 залежностей у дереві кандидата. Owner IPC збігається із заданим `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf`. Frontend IPC має інший pin. У доступних однойменних Python-файлах і ZIP не знайдено точних frontend telemetry_bridge.py, gateway.py, ipc.py і owner pixhawk_telemetry.py (bundle.py 62–67). Це прогалина тестового baseline. Стан Pi не перевірявся. Для повтору надати ці чотири файли з прийнятого snapshot та перевірити всі 11 до інсталяції.

## Повторна перевірка D6.11

1. **Engine включено.** Окремо для frontend і owner у чистих процесах Python -IB з відповідним коренем у sys.path імпортовано UUID, finite, DisarmEngine, disarm_sender з disarm_control.engine. Фізична відправка не перевірялась.
2. **Clean startup заблоковано середовищем.** Linux UID 1000, новий тимчасовий каталог, розкладено candidate, доступні точні залежності та допоміжні HMI файли deploy_snapshot_20261116 без заміни candidate. З кореня дерева виконано
   ```sh
   env -i PATH="$PATH" python -IB -c 'import sys;sys.path[:0]=["frontend","frontend/auth/web_hmi"];import app;app.create_app()'
   ```
   frontend/auth/web_hmi/app.py:16 зупиняється на ModuleNotFoundError для flask. Локального Flask або wheel не знайдено. Потрібне готове офлайн-середовище Flask/Werkzeug з production helpers та повним baseline. Не підставляли заглушок.
3. **Mission desk і routes — блокер для окремих процесів.** owner/owner/stop_latch_test/hold_runner.py:787–788 публікує runtime через owner/DAY 37/stage-d63/mission_owner_hook.py:18–37 у глобальній змінній Python. У новому інтерпретаторі з owner та каталогом hook у sys.path імпорт hook дає existing_runtime=None. У frontend/auth/web_hmi/app.py:38–59 пошук читає тільки локальну змінну процесу. Окреме виконання цих двох функцій з AST без Flask дало _bind_existing_mission(None) → None. Рядки 623–634 тоді пропускають register_mission, включно з frontend/DAY 36/stage-d4/hmi_mission.py:286. Очікуваний 404 випливає з коду, HTTP не виміряно. Новий шлях 60–83 передбачає вже приєднаний runtime у тому самому процесі. Потрібно підтвердити такий штатний запуск або забезпечити авторизований зв’язок HMI з єдиним Owner через IPC. Повторити авторизований GET /api/mission/status без передачі desk, перевірити 200 та ідентичність runtime. Не створювати другого Owner.
4. **DISARM — компонентний PASS.** Node vm з DOM і HTTP тестовими відповідями для frontend/auth/web_hmi/static/disarm.js:19–85. Для QUEUED/UNKNOWN отримано один POST і GET з тим самим ID, повідомлення про непідтверджений результат. Винятки окремо на POST і GET дають UNKNOWN. Ручна повторна перевірка в усіх трьох сценаріях дає тільки GET того самого ID. Flask gateway, авторизацію, CSRF, браузерний CSP і fresh/stale/recovered telemetry наскрізно не перевірено.
5. **Journal, installer і rollback — не прийнято.** У розпакованому ZIP кожен виклик python -IB bundle.py з дією install, rollback або recover та аргументом . зупинився на PermissionError (bundle.py:116–127). Ізольований root namespace недоступний, uid_map read-only. Перевірено код контролю baseline 565–584 та обліку dev/inode і повторної звірки digest 624–732. Це не підтверджує аварійне відновлення. Повторити на ізольованій Linux VM з root, штатним inhibit, inactive units, recovery files та xattr. На двох чистих копіях окремо задати UGV_INSTALLER_PROBE=after_open_before_token і mkdir_before_token (517, 493) для install. Після SIGKILL додати сторонній файл, зняти probe, вимагати ненульовий rollback і нульовий recover зі збереженням обох inode та всіх digest цілей. На третій копії перевірити install і rollback до точного baseline. Підстав для зміни перевірок прав немає.

## DAY39 | Перший прямолінійний рух

Окремий експорт `47d09d792ad37b8b408876cb588a0d55b9eb4009`, каталог DAY 39/first-linear. python -B -m unittest -q — 14/14 OK. Додаткові тести нижче виконано лише на mock sink, published_bytes=0. production_motion.py:84–98 блокує реальний transport. Адаптер підтримує тільки 2 м вперед, без команд повороту. Reverse відхиляється, зміни напрямку після підтвердженої зупинки не реалізовано. Перевірки ±0.02 у рядках 56–69, 150–160. Окремі STOP, stale pose, unverified alignment та invalid brake state завершують цикл. На цілі 180–201 обнуляють sink і фіксують terminal. Без окремого доказу фізичний стан UNKNOWN.

Відтворення додаткових перевірок з каталогу тестів у Python
```python
from test_first_linear import owner, ProductionMotionAdapter, admitted_forward
from mission_backend import MissionBackend
for event in [dict(direction="REVERSE", stop=True),
              dict(requested_duty=-0.01, pose_fresh=False),
              dict(movement_permission=False), dict(operator_admission=False)]:
    a = ProductionMotionAdapter(owner())
    print([a.step(admitted_forward(**x))["sink_duty"] for x in [{}, event, {}]])
o = owner()
b = MissionBackend()
b.attach_owner(o)
b.controller.set_waypoints([4.0], cyclic=False)
a = ProductionMotionAdapter(o)
print(a.controller.waypoints, a.step(admitted_forward()))
```

- Кожна послідовність дала 0.02 → 0 → 0.02. Раннє повернення 110–118 пропускає STOP або stale pose. Загальне блокування 135–139 не фіксує втрату дозволу. Перевіряти термінальні умови до відмови за напрямком і вимагати нового явного допуску після втрати дозволу.
- Рядки 70–71 залишають [4.0] при target_m=2.0 та mock duty 0.02. Відхиляти несумісну або циклічну місію до першого кроку.
- Рядки 269–270 довіряють brake_state=VALID. Штатний admitted_forward() дає 0.02 при brake_physical=UNKNOWN. Окремий доказ 285–295 стосується завершення. До будь-якого допуску потрібне підтвердження готовності гальм, за невизначеності вихід має залишатися нульовим. Фізично безпечне завершення не доведено.

**Accepted candidate SHA — немає. HOLD залишається окремою обов’язковою перевіркою.**
