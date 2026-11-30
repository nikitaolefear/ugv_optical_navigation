# HMI GO/СТАРТ у панелі гальм

**Статус:** live **встановлено** (`WEB-HMI-GO-BANNER-INSTALL.md`).  
Фізичний RELEASE / ARM / тяга — заборонені до окремого допуску.

## Мета
Оператор з планшетом біля ровера бачить GO/СТАРТ без повідомлень Cursor.

## Стани банера (серверні)
1. **ОЧІКУЙТЕ СТАРТУ** (`WAIT_START`) + `go_remaining_s` — RELEASE заблокований (`BRAKE_TEST_GO_CLOSED`)
2. **СТАРТ** (`GO_OPEN`) — великий зелений; RELEASE лише якщо інші гейти OK
3. **RELEASE АКТИВНИЙ** (`RELEASE_ACTIVE`) + `release_remaining_s`
4. **APPLY · запис** (`RECORDING`) + `record_remaining_s` (10 с)
5. **ТЕСТ ЗАВЕРШЕНО / ПЕРЕРВАНО** (`DONE` / `ABORTED`) + причина

Дозвіл RELEASE — лише сервер (Owner + status `release_blocker`). Браузерний таймер не є джерелом дозволу.  
APPLY/STOP **не** залежать від GO.  
PWM підписується як телеметрія команди, не як підтверджена фізика.

## Артефакти
- Патч: `patches/web-hmi-go-banner/`
- Інсталер: `install-web-hmi-go-banner.sh` (`node --check`)
- Тести: `test_hmi_go_banner.py`, `browser-states.html`
