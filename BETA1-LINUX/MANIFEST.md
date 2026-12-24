# Маніфест Linux-пакета Web HMI Beta 1.0

Транспорт пакета: **DEMO**. LIVE не підключався. На фізичний UGV і реальний RPi5 встановлення не виконувалось. Merge у `main` не виконувався.

## База

| Поле | Значення |
|---|---|
| Репозиторій | `nikitaolefear/ugv_optical_navigation` |
| Базова гілка | `feature/ugv-beta1-brake-engineering-hmi` |
| Базовий SHA | `a6af0b2f8b3257260d18c4de28d3a4ef769480af` |
| Робоча гілка | `integration/ugv-beta1-telemetry-demo` |
| API.md | інтегрований контракт телеметрії, SHA256 `fa7435da59fea047197863851b60eaabdde4fbc8a1722e191521a9f8621f6689` |

## Компоненти інтегрованої версії

| Компонент | Джерело | SHA / примітка |
|---|---|---|
| Гальмівна логіка | `feature/ugv-beta1-brake-control` | `d61407acf1521354b50633e708a92e5cee1f6d5f` |
| Інженерний Backend | `feature/ugv-beta1-brake-engineering` | `41ddf2b90c0a8d7850f94391ff8a42468b5c709b` |
| Інженерний Frontend | `feature/ugv-beta1-brake-engineering-hmi` | `a6af0b2f8b3257260d18c4de28d3a4ef769480af` |
| Backend Telemetry | `feature/ugv-beta1-hmi-backend-telemetry-status` | `42c3c36201bf6f2a3bf945385dd7ff1747c3ea10` |
| Frontend Telemetry | `feature/ugv-beta1-hmi-frontend-telemetry-status` | `ede973d2eba1e0d55149472e6c4608ce26df35f1` + регресійне виправлення у цій гілці |
| Інтеграційна база телеметрії | DEMO merge | `01bc970a56e019483e3088d8806c51d92fdb3db1` |
| Simulator Owner | інтегрований DEMO | `13614343f7c2d4f5a8bb9bfc215aabb96393b118` (предок інтеграційної бази; окремі PWM SERVO5/SERVO6) |
| Linux-обгортка | `BETA1-LINUX/` | цей пакет |

Контрольні суми файлів пакета: `SHA256SUMS`.

Калібрування гальм зберігається у `brakes.sqlite` каталогу `BETA1_DATA`.

## Служби

- `ugv-beta1-backend.service`
- `ugv-beta1-frontend.service`
- `ugv-beta1-simulator-owner.service`
- `ugv-beta1-demo.target`

Існуючі `ugv-hmi.service`, nginx site чинного HMI і серійний Owner не входять до цього target і цим пакетом не замінюються.
