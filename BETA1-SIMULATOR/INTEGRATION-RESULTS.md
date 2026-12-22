# Результати інтеграційних сценаріїв DEMO

Дата: 2026-12-22. Транспорт: DEMO. Фізичний ровер не використовувався.

Backend: `feature/ugv-beta1-hmi-backend` @ `0846a153059889773b31cd35abc7e8f058725842`.
Симулятор: `feature/ugv-beta1-local-simulator`.
Frontend CURSOR №1: локальний каталог є, гілка ще не опублікована.

Команда автотестів:

```text
python -m unittest tests.test_plant tests.test_integration_scenarios -v
```

Результат автотестів: 16 тестів, OK, 127 с.
Повтор plant-тестів після запуску на портах 5061/5062: 6 тестів, OK.

Інтерактивна DEMO-консоль: `http://127.0.0.1:5062/` разом із Backend `http://127.0.0.1:5061/api/beta1`.
Офіційний процес CODEX LOCAL на `127.0.0.1:5051` не зупинявся.

| Сценарій | Автотест | DEMO-консоль 5062 |
|---|---|---|
| HOME → M4 | PASS, ≈ 10,0 м | PASS, COMPLETE, 9,9571 м |
| M4 → M2 | PASS, ≈ 5,0 м | PASS, реверс −0,3 м/с, COMPLETE 5,0462 м |
| M2 → 12,7 м | PASS | PASS, COMPLETE 12,6567 м |
| 12,7 м → HOME | PASS | PASS, COMPLETE 0,0463 м |
| PAUSE і явний RESUME | PASS | PASS, позиція 3,5246 м утримувалась |
| Скасування місії | PASS | PASS, phase CANCELLED |
| STOP без автопоновлення | PASS, START → 409 | PASS, STOPPED, START 409 |
| SERVICE MODE без тяги | PASS | PASS, START 409, позиція 7,8136 м |
| APPLY/RELEASE у SERVICE MODE | PASS | PASS, APPLY потім RELEASE |
| Операторський журнал | PASS | PASS, 85 записів DEMO |
| Engineering Log | PASS | PASS, кадри Owner з `source: DEMO` |
| Експорт ZIP | PASS | PASS, HTTP 200, `application/zip` |
| Втрата позиціонування | PASS | кнопки несправностей у консолі |
| LAN `192.168.66.117:5061/5062` | — | PASS, HTTP 200 |

Симулятор не є доказом фізичного приймання ровера.
