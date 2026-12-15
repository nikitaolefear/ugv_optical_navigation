# DAY44 — результат встановлення з атестованим observer

Встановлено пакет 5f16d3c540e80c92285aff160ee2f08cde0d5d3a, ZIP SHA256 01a61cf8eea84ec492e18d31b805eb006ef6185eebb919f638b3b1567532af36. Усі силові фази обох моторів підтверджено від'єднаними. SSH і sudo пройшли.

Перша спроба завершилася OWNER_NOT_READY: staging umask 077 надав Python-файлам режим 0600, який installer переніс до Owner payload. Wait timeout підняв SystemExit, тому виконано допущений явний rollback. Rollback exit 0, захищений Owner відновлено. У staging змінено тільки режим п'яти Python-файлів на 0644. SHA256 файлів 7/7 повторно пройшли. Повторний install exit 0, live Owner hashes 5/5.

Успішний каталог backup: /var/lib/ugv-day43-service-mode/upgrade-76d076be705540638cb705316bad0062. Резерв перенесено на Windows, SHA256 9/9. MAVFTP readback ugv_brake.lua: dc0d0df4e06067e160b45698a5c4c5ebed5e38c8f564910cdf0040f818fe9b05. Атестований observer збережено, inventory і його SHA пройшли перед та після swap. FC прийняв restart, Owner записав Scripting: restarted і наступні S3SRC1. S3SRC1 засвідчує роботу observer. Незалежного runtime fingerprint нового ugv_brake.lua немає.

Owner PID40152, NRestarts0, active, єдиний власник ttyACM1. Свіжі HOLD/DISARMED, APPLY 999/999, STOP true, trusted inhibit, movement false. SERVICE MODE inactive, release keep та timed MT неактивні. Автоматичний HOLD-only профіль вимагає окремого WEB MANUAL допуску для SERVICE MODE. Реальний reboot не перевіряли.

Windows private final JSON SHA256 0f2916d807f6019e535341740b8ea3daeebee89bc07b411de6d12559c474b24b. У журналі FC також зафіксовано Radio failsafe і VisOdom not healthy. ARM, RELEASE і Motor Test не виконувалися. VESC не змінювалися.
