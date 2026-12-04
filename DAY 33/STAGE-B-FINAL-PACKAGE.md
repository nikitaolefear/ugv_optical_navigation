# CODEX · DAY 33 · Фінальний комплект етапу Б

03.12.2026 · Офлайн-комплект готовий до незалежного приймання Cursor. Live-випробування **ABORT**.

## Актуальна діагностика

Короткий локальний знімок recorder/preflight DAY 32 о 11:09 UTC. Pi uptime близько 492 с, wlan0 активний. SSH відповідає, ключ сервера звірено з локальним публічним ключем, автентифікацію відхилено. Owner active, фіксований поточного boot профіль HOLD-only, serial належить єдиному Owner. Boot ID, IP, PID і сирий journal cursor вилучено з публічного звіту.

Pixhawk6C у USB application, FC uptime близько 495 с за ATTITUDE і RC_CHANNELS, HEARTBEAT age 0,10 с. Стан MANUAL/DISARMED. Свіжа команда PWM SERVO5/6 999/999 мкс. STOP latched, inhibit active, RELEASE blocked з `BRAKE_SERVICE_REQUIRED`, активного дозволу немає, `movement_allowed=false`, `tx_enabled=false`, `sent=0`. Актуальні `UGVB_APPLY_ONLY`, `UGVB_SERVICE`, `INITIAL_MODE` та фактична Lua-база не підтверджені.

У доступному журналі поточного boot зафіксовано початкову application enumeration приблизно на 2,37 с. Нових USB over-current, disconnect, bootloader та повторної application enumeration в доступному журналі не виявлено. Для оцінки повторних reboot використано журнал і одноразовий FC uptime. Апаратна причина шести епізодів DAY 32 лишається. Pixhawk надалі живиться через USB Pi за повідомленням оператора. Потрібні нові фізичні підтвердження ізоляції тяги та APPLY обох гальм.

## Склад та походження

База і backup DAY 32 підтверджені на `10b73abcbdfce683c5c2a7ccb8be336aa1d73d34`. Джерело HMI Cursor підтверджене на `f0d0e53e8a4390a0509159df9980f4e53e8b1bb8`. SHA256 вхідних `brakes.js` і `hmi_web_manual.py` та їхні канонічні копії в Cursor збіглися. Інтегрований JS має власну контрольну суму. Вихідний test fixture Cursor адаптовано для перевірки інтегрованого JS. Вхідні payload-байти збережено окремо в [папці патча](../DAY%2032/patches/hmi-failure/).

Інсталятор використовує наявні WEB MANUAL SERVICE, Owner, FC BootGuard і Lua з єдиним активним гальмівним скриптом. HMI отримує епоху FC та ідентичність екземпляра Owner через API. Первинне підтвердження lease перевіряється Owner після RELEASE 202. HMI ігнорує застаріле тіло poll після reconnect до оновлення стану. Для першого запуску передбачено APPLY-only, SERVICE=0, HOLD-only/observe-only та неактивні RC/ELRS. STOP/APPLY, чинний inhibit та правила RELEASE лишаються у наявному шляху Owner.

## Відтворення та відкат

1. Відкрити точний remote HEAD гілки `codex/day33-stage-b-integration` зі звітом або перевірений SHA з передачі Cursor. Застосовувати [процедуру єдиного комплекту](../DAY%2031/integration/README.md) у тестовому середовищі з базовими файлами, зафіксованими в `bundle.py`. Staging перевіряє їхні хеші перед читанням кандидатів.
2. Зібрати приватний комплект командою `python3 'DAY 31/integration/bundle.py' stage /шлях/до/нового-комплекту`. Звірити manifest.json з [FILE-MANIFEST.json](FILE-MANIFEST.json), а SHA256SUMS з [еталоном 33 файлів](STAGE-B-SHA256SUMS). У каталозі комплекту виконати `sha256sum -c --strict SHA256SUMS`. Оригінали стенда зберігаються тільки у приватному staged комплекті.
3. Install і rollback перевірено на копіях з тих самих базових файлів. Install вимагає inactive служб, inhibit, затверджений recovery launcher/drop-in та відповідні SHA залежностей. Після помилки запису спрацьовує автоматичне відновлення. Явний rollback також перевірено на змішаному стані, де частина файлів уже замінена. Він приймає тільки відомі хеші оригіналів та кандидатів.
4. Майбутнє встановлення залежить від [послідовності відновлення етапу Б](../DAY%2032/STAGE-B-RECOVERY-SEQUENCE.md), окремого допуску та живої звірки Lua й параметрів. Відкат FC використовує резервну копію, зняту під час погодженого сервісного вікна.

## Офлайн-приймання

| Набір | Результат |
|---|---|
| FC reboot safety | 20/20 |
| Brake/arbiter | 17/17 |
| HMI regression | 23/23, включно з 14/14 mock failure scenarios |
| Staged bridge | 4/4 |
| Lua | Штатна, isolated service, WEB і WEB MANUAL арбітрація пройшли |
| Install/rollback | PASS. Повний цикл, помилка запису та перерваний install |
| Контрольні суми | 33/33 |

Наскрізний сценарій використав staged Owner, staged telemetry bridge, MAVLink mock і реальний staged JS у Node. Активний тестовий дозвіл WEB MANUAL скасовано BootGuard після регресу FC uptime в тому самому процесі. Старий lease та запізніла відповідь відхилені в обох порядках доставки, до і після reconnect. Затриманий старий poll не відновив доступність RELEASE. STOP/APPLY залишилися чинними, тяга і ExternalNav TX були вимкнені. Новий дозвіл потребував нового явного RELEASE у mock. Сценарій запускається командою `python3 'DAY 33/test_stage_b_hmi_reboot.py'` з PyMAVLink та Node, а перевірка відкату — `python3 'DAY 31/integration/test_bundle.py'`.

## Передача

Підтверджений SHA інтеграції `25f20d6b584f0d3b8a2220098b3c14baa4cefea2`. Фінальний SHA для Cursor — SHA коміту, що містить цей файл і еталони. Статус незалежного приймання очікується.

За повідомленням оператора, приватне резервування DAY 32 виконано Cursor на Windows. Великі матеріали повторно не переносилися. Live-пакети, Lua, параметри, режим, живлення, Owner, nginx/TLS і захисти на Pi не змінювалися. Serial не відкривався. Тривалих прогонів і live-команд ARM, RELEASE чи тяги не було.
