# DAY44 — вікно приймання enter/exit SERVICE MODE

Оператор підтвердив фізичний розрив усіх фаз та допуск на окремий boot-bound WEB MANUAL. Pinned SSH пройшов. sudo -n true двічі повернув a password is required. Вікно не запускалося.

check-service-enter-exit.py підготовлено для boot 70186241-b128-4f9c-8ef1-1a6e9358c987. Він зберігає чинний drop-in, перевіряє захищений стан та одного serial owner, коротко застосовує WEB MANUAL, виконує лише SERVICE enter/exit, звіряє порожню чергу, STOP, inhibit, APPLY 999/999 та відсутність KEEP і timed permit. Повертає оригінальний current-hold-only навіть після помилки перевірки. Синтаксис Python перевірено. Live-результат, включно з Lua STATUSTEXT, ще відсутній.

Pi, Owner, Lua, ExternalNav і VESC не змінювалися. ARM, RELEASE та Motor Test не виконувалися.
