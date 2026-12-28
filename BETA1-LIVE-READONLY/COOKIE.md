# HMI cookie · 8082 `/api/telemetry`

Власник раніше успішно виконав на Pi:

```
curl -sS --max-time 5 http://127.0.0.1:8082/api/telemetry
```

без cookie. Це історичний факт loopback-читання, не дозвіл обходити автентифікацію.

Знімок чинного HMI `app.py` вимагає сесію. DAY43 фіксує unauthenticated `/api/telemetry` = 401.
Живе повторне читання Pi у цьому інтеграційному вікні не виконувалось: UNVERIFIED.

Правила адаптера:

1. GET без cookie за замовчуванням, бо так історично читали loopback.
2. Cookie лише з `UGV_BETA1_HMI_COOKIE`, якщо сесію надано окремо.
3. 401 не обходиться, сесія не вигадується, DEMO не підставляється.
4. Frontend `/api/beta1` як і раніше вимагає Bearer. Проксі не знімає цю вимогу з Backend.
