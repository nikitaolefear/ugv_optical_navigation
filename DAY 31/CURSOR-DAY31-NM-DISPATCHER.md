# CURSOR | DAY 31

# Цільова перевірка NetworkManager dispatcher

**Дата:** 2026-12-01 (після обіду)  
**Обмеження:** Pi read-only; служби не перезапускались; попередні 8 тестів renderer **не** зараховані як доказ NM.

## Що змінено

| Файл | Роль |
|---|---|
| `nm_bind_event.py` | decide/apply для NM-подій; ignore non-wlan0; noop down; fail-closed; skip restart якщо conf/origin незмінні |
| `ugv-hmi-bind-nm-dispatcher.sh` | тонкий wrapper: `flock -w 60 /run/ugv-hmi-bind.lock` → `nm_bind_event.py` |
| `test_nm_dispatcher.py` | цільові офлайн-сценарії NM |
| `INSTALL-ROLLBACK.md` | install/remove `nm_bind_event.py` + lock |

## Матриця сценаріїв

| # | Сценарій | Результат тесту |
|---|---|---|
| 1 | Звичайний запуск після reboot (`up`/`reapply`) | `apply` + restart |
| 2 | Поява IP wlan0 після Wi-Fi | `apply` на `192.168.110.60` |
| 3 | Зміна DHCP-адреси | `apply` на нову IP / origin |
| 4 | Втрата IP wlan0 (`down`/`pre-down`/`post-down`) | `noop`, без restart |
| 5 | Повторне підключення Wi-Fi | знову `apply` |
| 6 | Події `wg0` / eth0 / lo | `ignore`, HMI не розширюється |
| 7 | Відсутність TLS SAN | `fail-closed`, без запису conf, без restart |
| 8 | Синхронізація nginx bind і PUBLIC_ORIGIN | listen IP = origin host |
| 9 | Помилка renderer | виняток, reload не викликається |
| 10 | Повторні мережеві події | друга подія з тією ж IP → `unchanged`, один reload |
| 11 | Rollback | документи згадують NM dispatcher + `nm_bind_event.py` + lock |
| — | Concurrent instances | dispatcher використовує `flock` на `/run/ugv-hmi-bind.lock` |

## Офлайн-прогін

```
python -m unittest test_nm_dispatcher.py test_render_ugv_hmi_bind.py
Ran 19 tests … OK
```

## Недоліки, виправлені в цьому блоці

1. Тонкий shell раніше викликав renderer напряму без серіалізації / debounce unchanged → додано `nm_bind_event.py` + flock + `unchanged`.
2. Lifecycle-тест очікував `render_ugv_hmi_bind.py` у NM-скрипті → оновлено під event helper.
3. Install/rollback не згадував `nm_bind_event.py` → додано.

КІНЕЦЬ ЗВІТУ CURSOR
