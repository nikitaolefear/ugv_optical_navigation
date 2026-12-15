# DAY44 — пакет захищеного оновлення Owner + Lua

База af17dbba745a5fc2cc58cf6699477731a5fa72b7. Архів owner-lua-protected-update.zip, SHA256 d5f55693d65ff7d7cd61e6a87c78a10cbda9f992f5ac3a4a30ac2c389cb6282b. Сім файлів та SHA256SUMS.

Installer переводить drop-in у current-hold-only, читає boot ID з ядра і вимагає trusted inhibit. Автоматичний шлях відхиляє WEB MANUAL та інші активні профілі. WEB MANUAL зберігає окремий допуск до поточного boot. SERVICE MODE лишається inactive на автоматичному старті.

Після MAVFTP readback активація встановленого та відновленого Lua використовує спільний шлях: HOLD/DISARMED, ACK прийнятого restart від 1/1, свіжий HOLD/DISARMED і APPLY 999/999. ACK і PWM не встановлюють ідентичність виконуваного скрипту. Окремий runtime attestation лишається потрібним. Rollback того самого boot використовує раніше збережені файли та drop-in.

Виконання дозволене тільки після підтвердження незалежного апаратного блокування тяги та окремого допуску. До цього пакет залишається офлайн. Для майбутньої допущеної операції розпакувати перевірений архів у root-controlled /var/lib/ugv-day43-service-mode/staging, звірити SHA256SUMS та використовувати Owner venv. Installer і явний --restore вимагають підтвердження hardware block. Прапорець підтверджує допуск і не є доказом фізичного стану.

Офлайн PASS: Python AST, трансформація захищеного drop-in і відмова застарілого boot ID, прийнятий і відхилений ACK, відхилення PWM поза APPLY, цілісність ZIP. Live-активацію, rollback та запуск Owner на новому boot не виконували. Pi, Pixhawk і VESC не змінювалися.
