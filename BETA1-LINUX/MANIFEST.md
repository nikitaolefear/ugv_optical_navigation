# Маніфест Linux-пакета Web HMI Beta 1.0

Транспорт пакета: **DEMO**. LIVE не підключався. На фізичний UGV і реальний RPi5 встановлення не виконувалось. Merge у `main` не виконувався.

## База

| Поле | Значення |
|---|---|
| Репозиторій | `nikitaolefear/ugv_optical_navigation` |
| Базова гілка | `feature/ugv-beta1-brake-engineering-hmi` |
| Базовий SHA | `a6af0b2f8b3257260d18c4de28d3a4ef769480af` |
| Робоча гілка | `integration/ugv-beta1-brakes-demo` |
| API.md | чинний інженерний контракт, SHA256 `8c54df79196efa39b110ad9353a766ea57281da7707a256614ef9357f934e681` |

## Компоненти інтегрованої версії

| Компонент | Джерело | SHA / примітка |
|---|---|---|
| Гальмівна логіка | `feature/ugv-beta1-brake-control` | `d61407acf1521354b50633e708a92e5cee1f6d5f` |
| Інженерний Backend | `feature/ugv-beta1-brake-engineering` | `41ddf2b90c0a8d7850f94391ff8a42468b5c709b` |
| Інженерний Frontend | `feature/ugv-beta1-brake-engineering-hmi` | `a6af0b2f8b3257260d18c4de28d3a4ef769480af` |
| Simulator Owner | інтегрований DEMO | окремі PWM SERVO5/SERVO6 |
| Linux-обгортка | `BETA1-LINUX/` | цей пакет |

Контрольні суми файлів пакета: `SHA256SUMS`.

Калібрування гальм зберігається у `brakes.sqlite` каталогу `BETA1_DATA`.

## Служби

- `ugv-beta1-backend.service`
- `ugv-beta1-frontend.service`
- `ugv-beta1-simulator-owner.service`
- `ugv-beta1-demo.target`

Існуючі `ugv-hmi.service`, nginx site чинного HMI і серійний Owner не входять до цього target і цим пакетом не замінюються.
