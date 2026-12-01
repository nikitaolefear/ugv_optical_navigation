# CURSOR | DAY 31

# Сценарій приймання WEB HMI на планшеті Sigma (після nginx)

**Коли:** після встановлення пакета `hmi-nginx-bind` (`47160a8…`), DHCP `.60`, TLS SAN `.60`, і **PASS етапу А**.  
**Ще не встановлено:** новий HMI WEB MANUAL SERVICE (етап Б) — **не вимагати** його функцій тут.  
**Заборонено:** RELEASE / ARM / тяга / зміни гальм чи оптики.

## Короткий сценарій оператора

1. Відкрити `https://192.168.110.60/`.
2. HTTPS довірений (UGV Local CA уже на Sigma) — **без** попереджень сертифіката / insecure.
3. Авторизуватися (логін/пароль штатні).
4. Підтвердити доступність HMI (UI завантажується після входу).
5. Перевірити актуальність телеметрії (свіжість лише за реальним heartbeat/PWM; порожній PWM ≠ «свіжа»).
6. Статус Owner / Pixhawk: Owner доступний; Pixhawk чесний за heartbeat (HOLD очікуваний).
7. HOLD / DISARMED відображаються коректно (без вимоги нового WEB MANUAL UI).
8. RELEASE заблокований / недоступний (немає активного permit).

## PASS / FAIL (базовий HMI, до етапу Б)

| # | PASS | FAIL |
|---|---|---|
| 1–2 | Сторінка відкривається по HTTPS без TLS-попереджень | Connection refused, wrong host, cert warning |
| 3–4 | Вхід OK, HMI видимий | Host not trusted / CSRF / blank |
| 5–7 | Телеметрія/Owner/Pixhawk/HOLD узгоджені з етапом А | Хибна «свіжість», Owner недоступний після А |
| 8 | RELEASE недоступний | Авто-RELEASE або активний дозвіл |
| Мережа | `:443` лише на wlan0 `.60` (за звітом Codex/`ss`) | Listen `0.0.0.0` / wg0 |

Повний чекліст після bind: `patches/hmi-nginx-bind/HMI-POST-RESTORE-ACCEPTANCE.md`.

**Готовність документів приймання nginx/HMI:** READY (очікує фактичного install Codex + прогін Sigma).

КІНЕЦЬ ЗВІТУ CURSOR
