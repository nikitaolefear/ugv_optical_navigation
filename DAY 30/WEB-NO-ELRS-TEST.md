# Фізичний WEB-тест без пульта ELRS

Передумова: встановлено `control-source-web-without-elrs` (коміт `bc9784a`+).  
READY-зонд 30.11.2026: **BENCH_READY** досягнуто при `health_rc=False`, без RELEASE.

## Перед тестом (оператор)
- [ ] C/D ізольовані, ровер зафіксований
- [ ] ELRS відключений за `ELRS-DISCONNECT-GUIDANCE.md` **або** пульт вимкнений / поза зоною (для першого кроку допускається health=0 при ще підключеному RX)
- [ ] HMI: сеанс `pixhawk.brakes`
- [ ] Агент підтвердив `BENCH_READY`, `web_brake.mode=WEB`, `ready_blocker=null`, 999/999, STOP доступний
- [ ] CH8 **не** використовується (може бути відсутній сигнал)

## Процедура (час оператора; окремий дозвіл на RELEASE)
1. Сигнал агента **СТАРТ — WEB без ELRS**.
2. WEB RELEASE + діалог. Спостерігати обидва гальма.
3. WEB APPLY до спливу вікна.
4. 10 с запису з першого свіжого 999/999.
5. Відновлення HOLD-only / APPLY-only.

## Очікувані захисти (без послаблення WEB)
Втрата WEB-сесії / lease / STOP / Owner → APPLY; немає auto-RELEASE після reconnect.
