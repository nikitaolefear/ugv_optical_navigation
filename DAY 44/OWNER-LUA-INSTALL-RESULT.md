# DAY44 — спроба встановлення Owner + Lua

Пакет 2531cfd5b6cadea4f279b1a611bc061472bbbba8. Оператор підтвердив фізичний розрив усіх фаз обох моторів. Pinned SSH і sudo -n PASS. Owner PID3099 був єдиним holder /dev/ttyACM1. Root staging перевірив усі 7 SHA256.

Installer зупинив Owner, зберіг поточний Lua та перед записом отримав фактичний inventory /APM/scripts: stage3_src_observer.lua і ugv_brake.lua. Перевірка єдиного autoload спрацювала. Installer exit 1, swap-pending відсутній, Lua і Owner payload не замінювалися. Активацію і rollback не виконували. Сторонній autoload залишився на місці. Потрібно встановити призначення та provenance цього файла перед окремим рішенням щодо inventory.

Резерв /var/lib/ugv-day43-service-mode/upgrade-40bf24a89e134ab7939a7ce7371f99a4 перенесено на Windows, SHA256 збіглися 8/8. SHA256 оригінального Lua f996ec061a299cd383101b662ed2be03738bb4a22e8e17e23ce39ab987f86791. Приватний post-check SHA256 53089780acabf7d5d6560fc64a44fbe13d3d2409d38aec374334c944b17416a1.

Owner відновлено PID36479, active, NRestarts0, єдиний serial holder. Свіжі HOLD/DISARMED і APPLY 999/999, STOP true, inhibit присутній, movement false, SERVICE MODE inactive, permit неактивний. VESC, ARM, RELEASE та Motor Test не змінювалися й не виконувалися. Статус: BLOCKED BEFORE SWAP.
