# DAY44 — RC і підготовка SERVICE MODE

База 3672e3e37e5506a11476a3447d6ff9237f036c38. Два короткі SYS_STATUS read-only зрізи підтвердили RC receiver present, enabled та healthy. Вік RC/SYS_STATUS до 0.625 с, свіжого Radio failsafe у доступному буфері немає. Канали пульта окремо не тестували. HOLD/DISARMED, APPLY 999/999, STOP true, movement false. SERVICE MODE та KEEP/MT неактивні. Boot 70186241-b128-4f9c-8ef1-1a6e9358c987.

Поточний автоматичний HOLD-only навмисно відхиляє SERVICE enter. Для окремого допущеного вікна WEB MANUAL потрібен boot-bound профіль Owner: --brake-hold-only, --observe-brake-pwm, --externalnav-observe-only, --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL і --functional-brake-boot-id з повторно звіреним поточним boot. Trusted inhibit і STOP мають лишитися активними. Підтвердити фізичне від'єднання обох двигунів, захищений стан, єдиного serial owner і пусту чергу. Зберегти чинний drop-in та мати шлях повернення до current-hold-only. Переходу профілю або restart не було.

Окреме приймання SERVICE MODE без ARM/RELEASE/MT: після допущеного переходу звірити startup inactive, API enter з нульовим MT permit і KEEP, API exit з APPLY 999/999 та пустою чергою, незалежний STOP і відсутність відновлення сеансу. Повернути current-hold-only. Сеанс SERVICE MODE має бути неактивним після рестарту навіть за наявності встановленої функціональності. Motor Test потребує окремого допуску після усунення решти його gate-ів. Оптичний напрям лишився в роботі Cursor.

Приватний зріз rc-service-readiness.json збережено на Windows. ARM, RELEASE, Motor Test і зміни VESC не виконували.
