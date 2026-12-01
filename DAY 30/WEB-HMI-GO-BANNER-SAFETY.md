# HMI GO banner — додаткові захисні перевірки (перед live)

Commit hardening: `127c45b`

| Вимога | Результат | Механізм |
|---|---|---|
| Відсутній / пошкоджений / застарілий JSON під час запланованого тесту блокує RELEASE | **PASS** | armed marker + `BRAKE_TEST_PHASE_INVALID` |
| Ідентифікатор поточного тесту перевіряється | **PASS** | `test_id` у `.armed` і JSON; mismatch → INVALID |
| Аварійне завершення рекордера не відкриває RELEASE | **PASS** | heartbeat `updated_unix`; stale > 2 с → INVALID навіть на `GO_OPEN` |
| Повторне завантаження HMI не створює нового дозволу | **PASS** | `brakes.js` лише GET status; не пише phase/armed |

Offline: `python -m unittest test_hmi_go_banner -v` → **17 PASS**.

Пакет синхронізовано на Pi: `/home/ugvs2/day30-web-hmi-go-banner/`.
Live install: `install-web-hmi-go-banner.sh --apply` (потрібен чинний `sudo` timestamp).
