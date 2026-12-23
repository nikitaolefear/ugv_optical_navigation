# Інженерний Web HMI гальм UGV №1 Beta 1.0

Гілка: `feature/ugv-beta1-brake-engineering-hmi`  
База: `feature/ugv-beta1-brake-engineering` · `41ddf2b90c0a8d7850f94391ff8a42468b5c709b`  
Worktree: `C:\Users\user\UGV-Day30\ugv-beta1-brake-engineering-hmi`  
Запуск: `Demo.ps1 Start` з цього worktree. LIVE, RPi і фізичний UGV не використовувались.

## Обсяг

- Операторський SERVICE MODE збережено: ON/OFF, спільні APPLY/RELEASE, постійний STOP, індикація моторної тяги.
- Інженерне PWM оператору не відкривається.
- Окрема сторінка **Налаштування → Інженерні → Гальмівна система**.
- Інженерний токен лишається в середовищі проксі. Операторський токен інженерних прав не дає.
- Використано лише чинні маршрути `/api/beta1/engineering/brakes/*` і операторський `POST /api/beta1/commands` для STOP.

## Цільова перевірка DEMO

| Перевірка | Результат |
| --- | --- |
| Вхід інженера | Успішний окремий вхід, роль ІНЖЕНЕР |
| Відмова оператору | Невірний код і запит без сесії: відмова, HTTP 401 |
| BOTH / L / R | APPLY, RELEASE, незалежні PWM каналів |
| POSITION / NUDGE | POSITION після явного підтвердження; NUDGE +5 |
| Повзунок | Змінює лише локальне запропоноване PWM |
| Калібрування і збереження | Ревізія 1 → 2, незалежні APPLY 950/980 |
| Немає автопереміщення при save | PWM лишились 999/999 до окремого BOTH/APPLY |
| ACK | ACK OK для APPLY, NUDGE, POSITION, RELEASE, BOTH |
| Pending block | Під час команди кнопки й збереження вимкнені, STOP доступний |
| Конфлікт ревізії | PUT зі старою ревізією → 409 `revision` |
| STOP | Інженерний режим скинуто, APPLY, STOP лишається видимим |
| Втрата зв’язку з екраном | Після виходу зі сторінки lease минув, Backend виконав STOP і APPLY |
| Завершення режиму | BOTH/APPLY, ACK OK, `active=false` |
| Landscape / portrait | 1280×800 і 800×1280, горизонтального скролу немає |
| Темна / світла тема | Обидві теми читабельні |

Після перевірки DEMO: **DISARMED, APPLY, IDLE**, тяга вимкнена, pending немає, інженерний режим вимкнений.

## Скриншоти

- `operator-landscape-service.png`
- `operator-landscape-brakes-denied.png`
- `engineer-landscape-brakes.png`
- `engineer-landscape-independent.png`
- `engineer-portrait-brakes.png`
- `operator-portrait-service.png`
- `operator-portrait-service-light.png`

Фізичний планшет Sigma A1035 у цьому прогоні не використовувався. Лише емуляція браузера.

## Відомі обмеження

- Лише DEMO через чинний Backend і Simulator Owner.
- `mechanical_state` завжди UNKNOWN / НЕВІДОМО. PWM не є доказом фізичного затиску.
- Після STOP інженерний екран показує блок `активний STOP`. Зняття STOP лишається чинною операторською процедурою DISARM → ARM → DISARM.
- Якщо APPLY лівого і правого каналів різні, операторський спільний PWM показує НЕВІДОМО. Це не розбіжність каналу з його заданою позицією.
- Секрети не зберігаються в репозиторії. Для входу інженера потрібен `BETA_ENGINEER` того самого процесу DEMO.
