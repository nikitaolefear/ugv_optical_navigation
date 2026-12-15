# DAY44 — перевірка штатного джерела дозволу тяги

База 5cd0012392f07beb89fc5d8d43f47c3c045fb738. Read-only: Owner PID208648 active, STOP latch true, trusted inhibit присутній, SERVICE MODE inactive. API /api/production-stop: native_elrs_interlock UNVERIFIED, physical_drive_interlocked false, movement_allowed false, motion_permitted false, traction_readiness BRAKE_HOLD_ONLY. Також відсутні підтверджена фізична ізоляція для переходу та trusted stationary HOLD evidence.

Чинний Owner не має позитивного підтвердження штатного дозволу. START не може заміняти цей доказ або обнуляти STOP. Lua у чернетці не відрізняє START від поновлення дозволу: свіжим часом приймання можна повторно відкрити latch після втрати зв'язку. Такий пакет не створювався і не встановлювався.

Необхідне рішення перед інтеграцією: встановити, який чинний Owner-профіль і штатне джерело підтверджують незалежне блокування та допускають операторський START після штатного переходу з HOLD-only. Для Lua потрібне прив'язування renewal до окремого запуску, який після watchdog не може бути відкритий самим renewal. Старі дозволи не використовувати. Live-файли, VESC і налаштування не змінювали. Приватний доказ traction-authority-readonly.json збережено на Windows.
