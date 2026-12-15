# DAY44 — live WEB MANUAL / SERVICE enter-exit

Виконано сценарій 55be5e3ff15abc25a8e7886e6cd8569651db0c32. sudo -n PASS. Boot 70186241-b128-4f9c-8ef1-1a6e9358c987. Початковий Owner PID40152. Оригінальний drop-in збережено в /var/lib/ugv-day44-web-manual.deawtuv2.

WEB MANUAL запустився, PID58616, єдиний serial owner, HOLD/DISARMED, APPLY 999/999, STOP та inhibit, черга порожня. POST /api/service/enter отримав HTTP 500. Журнал PID58616 зафіксував NameError: name 'auto_hold' is not defined. Змінна локальна для parse_args і недоступна обробнику в main. SERVICE enter та exit не прийнято, timed permit не відкривали.

Сценарій відновив current-hold-only, Owner PID58789, єдиний serial owner, свіжі HOLD/DISARMED та APPLY 999/999, STOP і inhibit активні, черга порожня, SERVICE MODE inactive. Повернення drop-in підтверджено. Нового підтвердження ідентичності запущеного Lua немає.

Підготовлено офлайн виправлення лише guard маршруту: enter дозволяється за явного boot-bound профілю VESC_ISOLATED_WEB_MANUAL, а current-hold-only зберігає відмову. Python синтаксис пройшов. Для оновлення одного файла Owner і повтору вікна потрібен окремий допуск; live payload не змінено. ARM, RELEASE, Motor Test, ExternalNav і VESC не чіпали.

Приватні докази Windows: service-enter-exit-live.log, service-enter-exit-journal.txt, service-enter-exit-window-journal.txt.
