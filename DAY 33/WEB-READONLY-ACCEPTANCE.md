# DAY 33 · Локальний read-only HTTPS HMI

**BLOCKED для публікації.** Потрібні підтверджені DHCP reservation та TLS, серверна policy з негативними тестами і окремий дозвіл на встановлення. Stage B лишається зафіксованим.

## Фактичні межі захисту

Штатний nginx renderer проксіює загальний `location /` до auth. Auth застосовує рольові дозволи й CSRF, але привілейовані сесії мають керуючі POST, зокрема RELEASE, KEEP, APPLY та DISARM. Gateway перевіряє дозволені операції, але підготовлена мережна конфігурація не відключає ці шляхи для всіх ролей. На конфігурацію auth drop-in із назвою `no-control-socket` не покладаємося як на гарантію. Штатні backend sockets активні. Отже відкриття HTTPS зі штатним catch-all саме по собі не забезпечує read-only.

Штатний GET Owner підтвердив `tx_enabled=false`, `sent=0`. Auth bridge має UNKNOWN/STALE fallback, але робота HMI під час втрати FC ще потребує приймання з mock і подальшим дозволеним пасивним спостереженням. Доступність HTTPS, auth або свіжого HTTP-відгуку не є доказом здорового Pixhawk.

## Варіант для погодження

1. Взяти готовий пакет nginx/NM. У захищеній тестовій копії замінити catch-all proxy на default deny й точний allowlist **у джерелі, яке використовує renderer** або у включеному ним root-owned policy. Ручна правка generated conf може зникнути при NM renewal. Зберегти Host/TLS-forwarding guards, rate limit для login, binding лише wlan0 .60 і loopback upstream. Заборонити запуск nginx, якщо policy відсутня або тест конфігурації не пройшов.
2. Проксіювати GET/HEAD тільки для точних маршрутів читання: `/`, `/login`, `/account` за потреби для входу, `/api/session`, `/api/status`, `/api/telemetry`, `/api/pixhawk/brakes/status` і штатних `/static/style.css`, `/static/account.js`, `/static/brakes.js`, `/static/disarm.js`, `/static/app.js`. Список звірити з реальною сторінкою та redirect спостерігача. POST дозволити тільки для точних login/logout маршрутів, якщо потрібні для UI. Жоден загальний prefix proxy під /api. Заборонити GET до actor RPC, зокрема `/api/pixhawk/disarm/<request_id>`. Використовувати точні location, передавати канонічний дозволений шлях, не приймати method override. Відсутній endpoint лишається закритим до звірки. Авторизація і CSRF залишаються в auth.
3. Видати або використати viewer з дозволами читання status/telemetry. Негативні тести на proxy мають пройти навіть для mock-сесії адміністратора та з чинним CSRF. Observer policy перекриває керуючі HTTP маршрути. Локальні STOP, inhibit, Owner і його захисні транзакції продовжують працювати. Без DISARM/STOP через цей observer endpoint оператор використовує штатні захисні засоби поза observer HMI.
4. До підключення справжнього auth прогнати конфіг nginx на ізольованому dummy upstream, який записує **метод і маршрут** без cookies або body. Підтвердити, що ARM, RELEASE, KEEP, APPLY, DISARM, тяга, місії, зміни ролей, невідомі маршрути, method override і варіанти URL з кодуванням, подвійним слешем та різними методами не доходять до upstream. Повторити після mock boot render і NM DHCP event. Mock Pixhawk unavailable/stale має давати UNKNOWN/STALE, а reconnect не повинен породжувати керуючих запитів. Якщо старий frontend не відображає потрібний стан, відкласти публікацію цієї поверхні до окремого погодження.
5. Після PASS і окремого дозволу на nginx/TLS/auth розгорнути тільки мережеву частину за [preflight](NETWORK-RECOVERY-PREFLIGHT.md). Перевірити незмінний PID Owner, довірений HTTPS і дозволені GET з LAN. Керуючі URL перевіряти на dummy upstream. Перевірити, що telemetry не видає кеш за свіже значення, REQUEST/lease не відновлюються і ExternalNav TX off. За будь-якої невизначеності закрити nginx, повернути погоджену конфігурацію та лишити Observer BLOCKED.

## Межі фактичної перевірки

На Pi отримано лише неавторизовані GET до auth та read-only GET ExternalNav. `/login` повернув 200 і створив штатну короткоживу анонімну auth-сесію. Токен не зберігався. `/` повернув 303, API telemetry і brakes status — 401. Після виявлення побічного ефекту HTTP-пробу auth припинено. Налаштування, служби, гальмовий пакет, Owner і FC не змінювалися. План policy та приймання підготовлено. Інсталяції або керуючих проб не виконано.
