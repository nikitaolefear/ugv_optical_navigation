# Результати інтеграційних сценаріїв DEMO

Дата: 2026-12-22. Транспорт: DEMO. Фізичний ровер не використовувався.

Backend: `feature/ugv-beta1-hmi-backend` @ `0846a153059889773b31cd35abc7e8f058725842`.
Frontend CURSOR №1: `feature/ugv-beta1-hmi-frontend` @ `a255213ed4e83ed31ead5b30a1a12574d04f2ebf`.
Симулятор: `feature/ugv-beta1-local-simulator`.

Команда автотестів:

```text
python -m unittest tests.test_plant tests.test_integration_scenarios -v
```

Результат автотестів після інтеграції трьох компонентів і зміни `camera.markers` на список ID: 16 тестів, OK, 124 с.

Інтерактивний стек: Backend `http://127.0.0.1:5051/api/beta1`, Frontend `http://127.0.0.1:8765/`, DEMO-консоль `http://127.0.0.1:5062/`. Карта `ugv1-demo-corridor-25m`, коридор 0…25 м.

| Сценарій | Автотест | Frontend CURSOR №1 |
|---|---|---|
| HOME → M4 | PASS, ≈ 10,0 м | PASS, COMPLETE, 9,956 м, APPLY, PWM 999 |
| M4 → M2 | PASS, ≈ 5,0 м | PASS, реверс −0,3 м/с, COMPLETE 5,046 м |
| M2 → 12,7 м | PASS | PASS, GO_TO_DISTANCE COMPLETE 12,655 м |
| 12,7 м → HOME | PASS | PASS, RETURN_HOME COMPLETE 0,047 м |
| PAUSE і явний RESUME | PASS | PASS, позиція 7,489 м утримувалась, швидкість 0, APPLY |
| Скасування місії | PASS | PASS, CANCELLED на 3,905 м, зупинка, APPLY |
| STOP без автопоновлення | PASS, START → 409 | PASS, STOPPED на 6,411 м, START 409, після повторного ARM місія не відновилась |
| SERVICE MODE без тяги | PASS | PASS, SERVICE_ON, traction_allowed=false, START 409, ARM 409 |
| APPLY/RELEASE у SERVICE MODE | PASS | PASS, APPLY PWM 999, RELEASE PWM 2000 |
| Операторський журнал | PASS | PASS, 162 записи на Frontend, є ARM/PAUSE/STOP/SERVICE/APPLY/RELEASE |
| Engineering Log | PASS | операторський Frontend: forbidden 403; DEMO-консоль роллю engineer: записи з `source: DEMO` |
| Експорт ZIP | PASS | операторський Frontend: ZIP відхилено; DEMO-консоль і engineer API: HTTP 200, `application/zip`, файли `events.jsonl`, `pixhawk.jsonl`, `config.json` |
| Втрата позиціонування | PASS | кнопки несправностей у DEMO-консолі |
| LAN `192.168.66.117` і `172.24.176.1` порти 5051/8765/5062 | — | PASS, HTTP 200 |

Після вивантаження повного Engineering Log у поточному процесі DEMO Backend зафіксував системний STOP через `stale` кадр. Позиція лишилась 6,411 м, тяга вимкнена. Відновлення: SERVICE_OFF, явний ARM (STOP знято, START 409), DISARM. Для наступного запуску JSON журналу DEMO-консолі обмежено останніми 200 записами; ZIP лишається повним експортом.

Після підключення опублікованого Backend `http://127.0.0.1:5051/api/beta1` ноутбучний Web HMI читає DEMO-кадр Owner. Вкладки Навігація і Система показують `externalnav.position_m`, `wifi.rssi` і `mavlink.command_ack`. Після рестарту стека Backend фіксує STOP; явний ARM знімає STOP, DISARM повертає IDLE, DISARMED, APPLY, PWM 999. Операторський Frontend лишається на ролі operator: `/owner/*` і Engineering Log дають 403, токени в HTML/JS відсутні.

Симулятор не є доказом фізичного приймання ровера.
