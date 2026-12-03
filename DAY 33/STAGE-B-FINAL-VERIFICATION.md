# CODEX · DAY 33 · Фінальна верифікація Stage B

03.12.2026. **READY для незалежного офлайн-приймання. Live ABORT.**

## Причина розбіжності

Git fetch підтвердив, що локальний та віддалений tip перед перевіркою збігалися на `249511d88b150af8650e20d0f2d43be730adb648`. Його прямий батько — `25f20d6b584f0d3b8a2220098b3c14baa4cefea2`. Дочірній коміт додав звіт, маніфест і еталон DAY 33 без змін у функціональному payload.

Звіт Cursor `d1f7bc071a19a519d7dc9b5a10da90b64fe1d586` документує статичне порівняння у дереві `25f20d6`: `DAY 31/patches/web-manual-service/payload/frontend/brakes.js` із рядком `candidate/frontend/auth/web_hmi/static/brakes.js` у `DAY 32/STAGE-B-SHA256SUMS`. Cursor також звірив вихідну копію у `DAY 32/patches/hmi-failure/payload/frontend`. Звіт Cursor не містить результату побайтової перевірки фінального staged каталогу з `249511d`.

| Шар | SHA256 brakes.js |
|---|---|
| Вхідний payload Cursor DAY 32 | `677542eb1c6ca4bba2e133a8aca4416f9864c1579e7242880616132cea5eeb6e` |
| Історичний staged кандидат DAY 32 | `7f7bd724b4b6a9705fbdc315512d9fa3193323f90c36c265052f2a06ab868675` |
| Інтегроване джерело DAY 33 і обидва фінальні staged кандидати | `454ce5964ebf399c2042b38a440dab6acd7184eb7ad066cded840f476a4d9d99` |

Підтвердився дефект посилання на еталон. Перевірка з чистого detached worktree точного `249511d` підтвердила працездатний payload та коректний еталон DAY 33. Чинний еталон перейменовано на [DAY 33/STAGE-B-SHA256SUMS](STAGE-B-SHA256SUMS), виправлено посилання з послідовності відновлення. Його 33 рядки побайтово збережено. Додано перевірку складу і розширено офлайн-тести. Архітектура, функціональні файли та інсталятор збережені побайтово.

## Склад і відтворюваність

Дві незалежні чисті збірки дали однакові файли, контрольні суми та [install/rollback manifest](FILE-MANIFEST.json). Перевірено 33 хешовані файли плюс сам файл SHA256SUMS. Пропущених, зайвих, символьних або повторно перелічених файлів не виявлено.

- **Pi, 9 цілей.** `brakes.js`, `telemetry_bridge.py`, `templates/index.html`, `hold_runner.py`, `fc_boot_guard.py`, `pixhawk_telemetry.py`, `control_authority.py`, `owner_bridge.py`, `web_manual_link.py`.
- **FC, 3 файли.** Єдиний кандидат `ugv_brake.lua` і модулі `web_manual_command.lua`, `rc_arbiter.lua`. Історичний Lua зберігається у `reference/pixhawk` для звірки.
- **Решта артефактів.** Шість оригіналів для rollback, чотири файли приймання, сім файлів HOLD-only recovery, один історичний Lua, інсталятор, процедура та manifest. `hmi_web_manual.py` у acceptance побайтово відповідає канонічному офлайн-контракту. В установленому HMI шлях виконання проходить через staged JS і telemetry bridge.

## Функціональні результати

20/20 FC reboot safety, 17/17 brake/arbiter, 23/23 HMI regression, з них 14 mock failure, та 4/4 staged bridge. Офлайн Lua сценарії штатної арбітрації, isolated service, WEB і WEB MANUAL пройшли. Початковий APPLY-only і RC isolation перевірено в Lua mock. Перший запуск за процедурою потребує окремого підтвердження `UGVB_APPLY_ONLY=1` та `UGVB_SERVICE=0`.

Наскрізна перевірка з незмінним процесом Owner пройшла. Unit-набір прямо перевіряє `ControlSession.invalidate`. Робочий шлях staged Owner використовує BootGuard, збільшення `heartbeat_safety_serial` і `owner_lost` для інвалідації дозволу та lease. Перевірено обидва порядки надходження запізнілої відповіді відносно reconnect і пріоритет STOP/APPLY. Після reboot змодельований brake link передав тільки повідомлення HOLD, а HMI потребував нового явного RELEASE. ARM і команди місії відсутні в цьому виході, тяга нульова, ExternalNav observe-only з TX off і sent=0. Окремий навігаційний процес у цьому сценарії не запускався.

## Install/rollback

Фактичні `stage` та `apply` перевірено на копіях. PASS для повного install/rollback, помилки запису з відновленням, змішаного стану після перерваного install, пошкодженої SHA256, невідомого хешу встановленого файла та перерваного rollback із втратою сервісного вікна. Після перерваного rollback звичайний install блокується до запису. Явний rollback із відомими хешами відновив усі оригінали.

Невдалий запуск Owner перевірено на staged HOLD-only launcher з помилкою `execv`: статус помилки 1, інсталятор не запускає служби. Після такого збою сервісна процедура зупиняється до запуску gateway/HMI і продовжується лише за явним рішенням оператора. CLI не має механізму автоматичного відновлення транзакції після reconnect/reboot. 9/9 interruption tests Cursor повторно пройшли на його MiniBundle mock; цей набір не зараховано як додаткові унікальні тести фактичного інсталятора.

## Відтворення і передача

Функціональний pin, еталон, маніфест і перевірки опубліковані та звірені на `6fe84cccbd582456b7b09756993b72cdca502f77`. Фінальний коміт передачі містить цей звіт, точний GitHub SHA передано Cursor у підсумку. Під час незалежного приймання комплект зафіксовано.

З чистого checkout, на перевіреній базі з `bundle.py`, з Python, PyMAVLink, Lua та Node:

```bash
export PYTHONDONTWRITEBYTECODE=1
python3 'DAY 33/verify_stage_b.py'
python3 'DAY 31/integration/test_bundle.py'
python3 'DAY 33/test_stage_b_hmi_reboot.py'
python3 -m unittest discover -s 'DAY 32/patches/fc-reboot-safety' -p 'test*.py'
PYTHONPATH='DAY 31' python3 -m unittest test_day31_offline test_web_manual_codex
python3 -m unittest 'DAY 31/test_hmi_web_manual.py' 'DAY 32/patches/hmi-failure/test_hmi_failure_scenarios.py'
bash 'DAY 31/integration/test_lua.sh'
```

Для brake/arbiter вказати шлях до контрольованої копії Owner через `DAY31_OWNER_FIXTURE`. Для тесту bridge передати `python3 'DAY 31/integration/test_hmi_bridge.py' "$bundle/candidate/frontend/auth/web_hmi/telemetry_bridge.py"`, де `bundle` створено через `python3 'DAY 31/integration/bundle.py' stage "$bundle"`.

Апаратна несправність USB лишається. Актуальне фізичне підтвердження ізоляції тяги й обох гальм і readback Lua та параметрів очікують окремого сервісного вікна. Незалежне приймання Cursor очікується. Встановлення або будь-які live-зміни на Pi/FC не виконувалися. Приватні матеріали повторно не переносилися.
