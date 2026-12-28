# UGV №1 Beta 1.0 · пакет LIVE_READONLY

Окремий пакет інтеграції Frontend, Backend і Physical Owner Adapter.
DEMO one-file installer не входить і не змінюється.

## Склад

- `hmi/beta1-frontend` — HMI. LIVE_READONLY читає Backend `/api/beta1`.
- `deploy_snapshot_20261116/hmi/web_hmi/beta1` — Backend LIVE_READONLY.
- `BETA1-OWNER-READONLY` — read-only адаптер фізичного Owner.
- `bin/install.sh`, `bin/rollback.sh`, `bin/check-local.sh`
- `bin/check_e2e.py` — локальна наскрізна перевірка.

## Межі

- Усі операторські POST, включно зі STOP і RESET, повертають `409 readonly`.
- STOP у UI є лише індикатором фізичного стану Owner.
- DEMO у тому ж Backend після STOP відхиляє SERVICE_ON кодом `409 stop_latched`.
  Штатне скидання DEMO STOP — лише підтверджений RESET без ARM, RELEASE і START.
  Автоматичного скидання STOP немає. У LIVE_READONLY RESET лишається заблокованим.
- `/api/beta1/owner/*` з Frontend закрито `403`. Кадри адаптера приймає лише simulator.
- Інженерні маршрути `503 readonly`.
- LIVE лишається `503 transport_unavailable`.
- Автентифікацію Backend і HMI cookie не обходити.
- Адаптер не відкриває serial, CAN, GPIO.
- На Raspberry Pi у цьому вікні не встановлювати.
- У main не зливати.

## Cookie 8082

Історичний запис власника: на Pi `curl -sS --max-time 5 http://127.0.0.1:8082/api/telemetry`
без cookie завершувався успішно. Знімок HMI `app.py` вимагає сесію і без неї дає 401.
Поточне живе читання Pi у цьому вікні не виконувалось.

Адаптер робить GET як є. Cookie передається лише через `UGV_BETA1_HMI_COOKIE`,
якщо сесію надано окремо. 401 закриває читання телеметрії. Підміна DEMO чи
вигадування сесії заборонені.

## Локальна перевірка

```powershell
python BETA1-LIVE-READONLY\bin\check_e2e.py
```

Перевірка піднімає fixture Owner, Backend, адаптер і Frontend на loopback.
Фізична Pi не використовується.
