# Маніфест BETA1-OWNER-READONLY

Пакет не входить до DEMO one-file installer.

- `owner_readonly/http_reader.py` — loopback GET
- `owner_readonly/mapper.py` — DAY30–44 → LIVE_READONLY frame
- `owner_readonly/adapter.py` — publish/ACK без запису в Owner
- `owner_readonly/fixture_owner.py` — локальний Owner fixture
- `owner_readonly/start_backend.py` — Backend LIVE_READONLY
- `owner_readonly/start_adapter.py` — запуск адаптера
- `owner_readonly/check_integration.py` — локальна інтеграційна перевірка
- `config/live-readonly.env.example`
- `config/profile_physical_markers.json`
- `fixtures/day44_hold_only.json`
- `bin/install.sh`, `bin/rollback.sh`, `bin/check-local.sh`
- `README.md`, `INSTALL.md`, `ROLLBACK.md`, `CURSOR1-CONTRACT.md`
