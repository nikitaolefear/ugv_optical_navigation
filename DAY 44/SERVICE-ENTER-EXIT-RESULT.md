# DAY44 — live WEB MANUAL / SERVICE enter-exit

## Попереднє вікно (заблоковано)

Виконано сценарій 55be5e3ff15abc25a8e7886e6cd8569651db0c32. sudo -n PASS. Boot 70186241-b128-4f9c-8ef1-1a6e9358c987. Початковий Owner PID40152. Оригінальний drop-in збережено в /var/lib/ugv-day44-web-manual.deawtuv2.

WEB MANUAL запустився, PID58616, єдиний serial owner, HOLD/DISARMED, APPLY 999/999, STOP та inhibit, черга порожня. POST /api/service/enter отримав HTTP 500. Журнал PID58616 зафіксував NameError: name 'auto_hold' is not defined. Змінна локальна для parse_args і недоступна обробнику в main. SERVICE enter та exit не прийнято, timed permit не відкривали.

Сценарій відновив current-hold-only, Owner PID58789, єдиний serial owner, свіжі HOLD/DISARMED та APPLY 999/999, STOP і inhibit активні, черга порожня, SERVICE MODE inactive. Повернення drop-in підтверджено.

Підготовлено офлайн виправлення лише guard маршруту: enter дозволяється за явного boot-bound профілю VESC_ISOLATED_WEB_MANUAL, а current-hold-only зберігає відмову. Коміт виправлення: a6da0b62bb7994684249d52df0562ca688880793.

## Повторне приймання (PASS)

Оператор підтвердив фізичний розрив фаз і допустив оновлення лише hold_runner.py з коміту a6da0b62.

- Backup: /var/lib/ugv-day44-hold-runner.ussv_diq
- Live SHA256 після install: 1ad54b612871e25517fee81312b88a3315f7724b637a7de724daf056cc1e41f7
- Owner після install: PID62466, HOLD-only захищений
- Enter → service_mode=true (Owner PID62640)
- Exit → service_mode=false, last_stop_reason=SERVICE_EXIT
- Motor Test / ARM / RELEASE не виконувались
- Повернення current-hold-only: Owner PID62833, APPLY 999/999, STOP, inhibit, SERVICE inactive

Повний звіт: DAY 44/SERVICE-ENTER-EXIT-ACCEPTANCE.md
