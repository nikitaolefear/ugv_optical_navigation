# CURSOR | DAY 31

# Картка оператора — послідовність після обіду

Короткий маршрут. Повні тексти — у посиланнях. Без термінала на фізиці (етапи 8–9). Codex = єдиний install на Pi.

| # | Етап | Допуск | PASS → далі | Документ |
|---|---|---|---|---|
| 1 | Фізичні умови: VESC C/D ізольовані, фіксація, APPLY L/R, STOP, живлення | Оператор підтверджує факт | Усі пункти так | `OPERATOR-ACCEPTANCE-CHECKLIST.md` §0 |
| 2 | Допуск на HOLD-only recovery | Окремий допуск **лише А** | Записаний дозвіл | `INSTALL-ACCEPTANCE-GATES.md` А; Codex `PRACTICAL-START.md` |
| 3 | PASS етапу А | Codex виконує; оператор підтверджує фізичний APPLY після | `check_hold_only` → `ready=true` | gates А; baseline |
| 4 | DHCP reservation `.60` | Оператор на Ruijie | MAC→`.60` діє | `patches/hmi-nginx-bind/DHCP-RUIJIE.md` |
| 5 | TLS SAN `.60` тим самим CA | Codex/оператор з CA key (не в git) | SAN містить `.60`; verify OK | `patches/hmi-nginx-bind/TLS-STATUS.md` |
| 6 | Відновлення nginx (hmi-nginx-bind) | Окремий допуск install WEB infra | HTTPS `https://192.168.110.60/`, auth OK, 443 лише wlan0 | `INSTALL-ROLLBACK.md`; `HMI-POST-RESTORE-ACCEPTANCE.md` |
| 7 | WEB MANUAL SERVICE (етап Б, APPLY-only) | Допуск після А + nginx; SHA `39075bad` READY | Bundle install, APPLY-only, без профілю 3/RELEASE | gates Б; integration README |
| 8 | Фізичні випробування гальм (етап В) | Окремий допуск; картка без термінала | Усі блоки PASS, L/R стабільні | `OPERATOR-ACCEPTANCE-CHECKLIST.md` |
| 9 | Ручне переміщення (етап Г) | Письмовий допуск; тяга лишається ізольованою | Процедура погоджена; без ARM | gates Г |
| 10 | Оптичний тест 2 м | Окремий допуск після Г; observe-only | Запис/аналіз за pose-tap README | Codex `pose-tap/README.md` |

**Стоп:** будь-який FAIL/ABORT → APPLY, STOP під рукою, не переходити далі без нового допуску.

КІНЕЦЬ ЗВІТУ CURSOR
