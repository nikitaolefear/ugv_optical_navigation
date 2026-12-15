# DAY44 — підтверджений Stage 3 Lua observer

Read-only MAVFTP з /APM/scripts/stage3_src_observer.lua: 341 байт, SHA256 960f125c87258957cf07c2c13c5c83c4395f478fa0758fbffbd0263b98e49499. Повний збіг з DAY 27/06-operator/stage3_src_observer.lua. Owner відновлено PID38137, active, NRestarts0. Короткий post-check підтвердив sole owner, HOLD/DISARMED, APPLY 999/999, STOP, inhibit та SERVICE MODE inactive. На FC нічого не записано.

Observer викликає read-only ahrs:get_posvelyaw_source_set() і надсилає S3SRC1 через STATUSTEXT кожні 500 мс. Він не керує гальмами, режимом чи тягою. Поточний HOLD-only його не потребує. Він входить до прийнятого Stage 3 B2 навігаційного діагностичного шляху разом з окремою boot-bound Lua attestation, тому зберігаємо на FC. Архівування або видалення не виконано.

Installer приймає ugv_brake.lua окремо або разом із єдиним DAY27 observer, в останньому випадку перевіряє точний розмір і SHA256 через MAVFTP. Точний inventory зберігається перед swap і звіряється після встановлення та rollback. Запис як і раніше обмежено ugv_brake.lua, будь-який інший autoload або змінений observer блокує запис. Новий ZIP містить сім файлів та SHA256SUMS. SHA256 ZIP 01a61cf8eea84ec492e18d31b805eb006ef6185eebb919f638b3b1567532af36.

Наступний допуск стосується саме цього кандидата: розрив усіх фаз обох моторів протягом вікна, окремий дозвіл на root staging, backup, заміну лише ugv_brake.lua та Owner payload, захищену активацію і rollback. Не використовувати staging дерева попередньої спроби як новий пакет. ARM, RELEASE, Motor Test і VESC writes заборонені. Новий пакет live не запускали. Докази stage3_src_observer.lua і observer-readback.log збережено приватно на Windows.
