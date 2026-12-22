# Маніфест Linux-пакета Web HMI Beta 1.0

Транспорт пакета: **DEMO**. LIVE не підключався. На фізичний UGV і реальний RPi5 встановлення не виконувалось. Merge у `main` не виконувався.

## База

| Поле | Значення |
|---|---|
| Репозиторій | `nikitaolefear/ugv_optical_navigation` |
| Базова гілка | `feature/ugv-beta1-hmi-operator-acceptance` |
| Базовий SHA | `78b241e9b0ce17ffd1c0b699175fb23917e30aa0` |
| Робоча гілка | `feature/ugv-beta1-linux-deployment` |
| API.md | без змін, blob як у CODEX LOCAL `0846a153059889773b31cd35abc7e8f058725842` |

## Компоненти інтегрованої версії

| Компонент | Джерело | SHA / примітка |
|---|---|---|
| Backend CODEX LOCAL | `feature/ugv-beta1-hmi-backend` | `0846a153059889773b31cd35abc7e8f058725842` |
| Frontend CURSOR №1 з виправленнями планшета | база приймання | `78b241e9b0ce17ffd1c0b699175fb23917e30aa0` |
| Simulator Owner CURSOR №2 | `feature/ugv-beta1-local-simulator` | `13614343f7c2d4f5a8bb9bfc215aabb96393b118` |
| Linux-обгортка | `BETA1-LINUX/` | цей пакет |

Контрольні суми файлів пакета: `SHA256SUMS`.

## Служби

- `ugv-beta1-backend.service`
- `ugv-beta1-frontend.service`
- `ugv-beta1-simulator-owner.service`
- `ugv-beta1-demo.target`

Існуючі `ugv-hmi.service`, nginx site чинного HMI і серійний Owner не входять до цього target і цим пакетом не замінюються.
