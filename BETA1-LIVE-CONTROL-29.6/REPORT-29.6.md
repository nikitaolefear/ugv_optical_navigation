# REPORT · CURSOR №1 / №29.6

LIVE Backend/HMI інтеграція на базі Cursor №2 hotfix SHA `bf8fdee6094eeb5d609c7ab193e563b44b19c6a5`.

Фізичний Pi не змінювався. Owner 29.5 і Gateway 29.4 не перероблялись.

## Реалізація

| Компонент | Зміни |
|---|---|
| `BETA1-LIVE-CONTROL/start_backend.py` | стандартний `create_control_app()`, LIVE_READONLY merge, nav-boot reader, `install_mission_api` |
| `mission_api.py` | Production `LiveBridge` на `/api/beta1`; ACK/IPC не є фізичним виконанням |
| `gateway_live.py` | Gateway LIVE 29.4, без прямого Owner socket |
| `live_admission.py` | fail-closed env flags; observer без команд |
| `hmi/beta1-frontend` | observer лишається observer; окремий operator login; бібліотека місій без `motion_ready` |
| `beta1/__init__.py` | observer GET, operator library writes, bridge fallback fail-closed |

## Тести

- `python -m unittest discover -s BETA1-LIVE-CONTROL` — 14/14
- `python BETA1-LIVE-CONTROL-29.6/tests/test_live_control_29_6.py` — 5/5
- `python -m unittest deploy_snapshot_20261116.hmi.web_hmi.beta1.test_live_control` — 2/2
- `node --test hmi/beta1-frontend/tests/live-control.test.cjs` — 9/9

Локальна перевірка HMI: operator login підтвердив роль; місію `HOME-2M-29.6` збережено; START лишився заблокованим.

## Артефакти

| Поле | Значення |
|---|---|
| Installer | `BETA1-LIVE-CONTROL-29.6/ugv-beta1-live-control-29.6-install.sh` |
| Installer SHA256 | `278571540257f70b9fafd80bd2f38984e618443ddfa5d43f46479ce62c64db55` |
| Rollback | `--rollback` відновлює backup і знімає drop-in; autostart links зберігаються |
| Commands default | `BETA1_LIVE_COMMANDS` / `BETA1_LIVE_PROTECTIVE` вимкнені |

Git SHA і RAW фіксуються після commit/push цього пакета.

## Обмеження

Цей агент не виконував apply на Pi, TX, ARM, RELEASE, START і рух. Фізичний apply — Codex.
