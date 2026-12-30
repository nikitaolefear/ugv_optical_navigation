# REPORT · CURSOR №1 / №29.6

LIVE Backend/HMI інтеграція на базі Cursor №2 hotfix SHA `bf8fdee6094eeb5d609c7ab193e563b44b19c6a5`, завершена в каталозі на гілці `fix/ugv-beta1-ekf-heartbeat-gate`.

Фізичний Pi не змінювався. Owner 29.5 і Gateway 29.4 не перероблялись.

## Реалізація

| Компонент | Зміни |
|---|---|
| `BETA1-LIVE-CONTROL/start_backend.py` | `create_control_app()`: LIVE_READONLY merge, `nav_boot_reader`, `install_mission_api`, observe wrapper |
| `mission_api.py` | Production `LiveBridge` на `/api/beta1/commands`, `/state`, `/plan`; library gate operator-only |
| `gateway_live.py` | `OwnerClient` + `SocketPolicy` → `/run/ugv-command/live.sock` |
| `live_admission.py` | Env flags; `motion_ready` лише з nav READY або явним сигналом |
| `hmi/beta1-frontend` | Operator cookie login; library writes без `motion_ready` |
| `deploy_snapshot … beta1/__init__.py` | Observer proof + `live_bridge` fallback |

## Тести (локально)

- `python -m unittest discover -s BETA1-LIVE-CONTROL -p 'test_*.py'`
- `python -m unittest discover -s BETA1-LIVE-CONTROL-29.6/tests`
- `node hmi/beta1-frontend/tests/live-control.test.cjs` (якщо доступний Node)
- `deploy_snapshot … test_live_control.py` — fail-closed без bridge

## Git / артефакти

Після commit/push заповнити:

| Поле | Значення |
|---|---|
| Git SHA | *(див. `git rev-parse HEAD` після публікації)* |
| Installer SHA256 | `f60e58184c3737b530677eaa75eaa408aa6aaeae1dbf87fb4d86769f4e9a6433` |
| RAW installer | `https://raw.githubusercontent.com/nikitaolefear/ugv_optical_navigation/fix/ugv-beta1-ekf-heartbeat-gate/BETA1-LIVE-CONTROL-29.6/ugv-beta1-live-control-29.6-install.sh` |
| RAW REPORT | `https://raw.githubusercontent.com/nikitaolefear/ugv_optical_navigation/fix/ugv-beta1-ekf-heartbeat-gate/BETA1-LIVE-CONTROL-29.6/REPORT-29.6.md` |

## Сумісність

Rollback 29.6 → попередній tree LIVE Control + без drop-in gateway env.
Не виконувати rollback Owner 29.5 / Gateway 29.4 разом із rollback 29.6 без окремого плану.