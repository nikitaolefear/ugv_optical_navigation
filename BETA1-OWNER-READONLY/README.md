# Physical Owner Read-Only Adapter · Beta 1.0

Локальний пакет з'єднує чинний фізичний Owner DAY30–44 з Backend Beta 1.0 у профілі
`LIVE_READONLY`. Адаптер читає вже наявні loopback HTTP-знімки Owner і публікує
кадри `/api/beta1/owner/frame`. Serial, CAN, GPIO, Pixhawk і VESC не відкриваються.
Другий serial owner не створюється.

Промпт №7 як окремий файл у worktree не знайдено. Реалізацію виконано за
поточним завданням: read-only адаптер, LIVE_READONLY, локальна перевірка,
пакет, rollback, контракт CURSOR №1.

## Джерела Owner

| Джерело | URL | Призначення |
|---|---|---|
| HMI telemetry | `GET http://127.0.0.1:8082/api/telemetry` | armed, heartbeat, АКБ, yaw, `vesc_rtdata` |
| production-stop | `GET http://127.0.0.1:8084/api/production-stop` | STOP, Inhibit, HOLD-only, `movement_allowed` |
| owner-diagnostics | `GET http://127.0.0.1:8084/api/owner-diagnostics` | SERVO5/6, RC, firmware |
| externalnav | `GET http://127.0.0.1:8084/api/externalnav` | observe-only pose, TX |

Власник раніше читав `8082/api/telemetry` без cookie. Знімок HMI вимагає сесію.
Адаптер робить GET як є і не обходить 401. Якщо cookie немає, адаптер не вигадує
телеметрію Pixhawk/АКБ. Без підтвердженого armed/heartbeat кадр не публікується.
Cookie передається лише через `UGV_BETA1_HMI_COOKIE`, не через репозиторій.

Відповідність VESC: left / ID 2 → `vesc_c`, right / ID 1 → `vesc_d`.
Напруга VESC не підставляється замість АКБ. PWM не є доказом механічного затиску.

## Межі

- Транспорт кадрів лише `LIVE_READONLY`.
- `LIVE` лишається зарезервованим і дає 503.
- Усі операторські команди, включно зі STOP, блокуються `409 readonly`.
- STOP у UI є лише індикатором фізичного стану Owner і не пише в фізичний Owner.
- Pending ARM/START/RELEASE отримують ACK `ok=false`, `reason=readonly`.
- DEMO one-file installer не змінюється і не приймає цей профіль.
- Встановлення на Pi заборонене до окремого допуску.

## Локальна перевірка

```powershell
$env:PYTHONPATH = "C:\Users\user\UGV-Day30\beta1-owner-readonly\BETA1-OWNER-READONLY;C:\Users\user\UGV-Day30\beta1-owner-readonly\deploy_snapshot_20261116\hmi\web_hmi"
python BETA1-OWNER-READONLY\owner_readonly\check_integration.py
```

Перевірка піднімає fixture Owner з формою DAY44 HOLD-only, Backend LIVE_READONLY
і адаптер на вільних локальних портах. Фізична Pi не використовується.
