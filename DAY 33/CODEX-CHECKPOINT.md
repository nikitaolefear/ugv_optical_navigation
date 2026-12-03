# CODEX · DAY 33 · 03.12.2026

GitHub підтвердив базу і backup DAY 32 на `10b73abcbdfce683c5c2a7ccb8be336aa1d73d34` та джерело Cursor на `f0d0e53e8a4390a0509159df9980f4e53e8b1bb8`. Робоча гілка `codex/day33-stage-b-integration` створена в окремій копії.

О 11:09 UTC локальний короткий знімок recorder/preflight DAY 32 підтвердив активний wlan0, uptime Pi близько 492 с, активний SSH daemon, активний Owner у фіксованому профілі HOLD-only поточного boot і єдиного serial-власника. SSH endpoint відповів і локально закріплений ключ сервера підтверджено. Неінтерактивна автентифікація відхилена (publickey,password). Ідентифікатори, адреса, PID і курсор залишилися поза Git. Pixhawk6C у USB application, FC uptime близько 495 с, HEARTBEAT age 0,10 с, MANUAL/DISARMED. Свіжі PWM SERVO5/6 999/999 мкс. STOP latched, inhibit active, RELEASE blocked (BRAKE_SERVICE_REQUIRED), дозволу немає, movement_allowed=false, tx_enabled=false, ExternalNav sent=0. APPLY-only і SERVICE за актуальним readback UNKNOWN.

В доступному kernel journal поточного boot є одна початкова application enumeration приблизно на 2,37 с. USB over-current, disconnect, bootloader і повторна application enumeration не спостерігалися. Апаратна причина шести інцидентів DAY 32 лишається. Live-випробування **ABORT**. Ізоляція тяги та фізичний APPLY обох гальм за DAY 33 очікують підтвердження.

За повідомленням оператора, Cursor завершив приватне резервування DAY 32 на Windows. Повторне перенесення не запускалося. Live-змін і тривалих прогонів не було.

Діагностичний checkpoint опубліковано, remote SHA `55a479925b6d7063a9a28bf4c70160f2b7089281`. Вхідні SHA256 Cursor і дві канонічні копії у вихідному коміті збіглися. HMI інтегровано у наявний Stage B. Owner публікує епоху FC та ідентичність екземпляра через status, bridge передає їх HMI. Запізнілий RELEASE 202 не відновлює локальний grant, якщо Owner відхиляє первинне підтвердження lease або браузер уже зафіксував зміну епохи. STOP/APPLY використовують чинний шлях Owner.

Офлайн пройшли 20 FC reboot safety, 17 brake/arbiter, 23 HMI regression та окремий сценарій зі staged Owner, telemetry bridge і JS. 14 mock failure scenarios входять до 23 HMI. Встановлення, звичайний відкат, автоматичне відновлення після помилки запису й відкат зі змішаного стану підтверджено на копіях.

Інтеграційний коміт опубліковано та звірено з remote `25f20d6b584f0d3b8a2220098b3c14baa4cefea2`. Фінальна збірка пройшла повторну офлайн-перевірку та 33 SHA256. [Фінальний пакет](STAGE-B-FINAL-PACKAGE.md) готовий до незалежного приймання Cursor на HEAD коміту зі звітом. До завершення приймання кандидат має статус **очікує незалежного приймання**. Live-випробування **ABORT**.

Повторна верифікація після Cursor `d1f7bc071a19a519d7dc9b5a10da90b64fe1d586`. Дві чисті збірки `249511d88b150af8650e20d0f2d43be730adb648` дали однакові 33 SHA256 і manifest. Cursor порівняв інтегроване джерело `454ce596…` на `25f20d6` з історичним DAY 32 еталоном `7f7bd724…`. Чинний еталон явно названо `DAY 33/STAGE-B-SHA256SUMS`. Вихідні та зібрані байти комплекту збігаються з попередньою верифікованою збіркою. Додаткові тести реального інсталятора пройшли на копіях.

GitHub підтвердив pin `6fe84cccbd582456b7b09756993b72cdca502f77`. [Фінальна верифікація](STAGE-B-FINAL-VERIFICATION.md) готова до незалежного офлайн-приймання Cursor. Live **ABORT**. Функціональний комплект зафіксовано.

## Network recovery

Окрема гілка від прийнятого Stage B `58236aa3f0f9617b8a7638d08e29a661df0b56cf`. [SSH](SSH-RECOVERY.md). BatchMode пропонував інший ключ, ніж той, який сервер успішно прийняв для ugvs2. Windows fingerprint очікує приватної звірки.

[Network preflight](NETWORK-RECOVERY-PREFLIGHT.md). .60 під NetworkManager, nginx failed через bind .59, auth і gateway active. Reservation UNKNOWN. Поточні systemd-залежності дозволяють мережевий ремонт без рестарту Owner після окремого допуску.

[TLS](TLS-RECOVERY.md). Фактичний leaf root-only, sudo потребує автентифікації. Свідок проходить chain, SAN лише .59. CSR і перевірки підготовлено, доступ до signing host очікується.

[READ-ONLY WEB HMI](WEB-READONLY-ACCEPTANCE.md) **BLOCKED**. Штатний catch-all і RBAC не гарантують observer-only для привілейованої сесії. Підготовлено default-deny і процедуру приймання на dummy upstream. GET /login створив штатну анонімну сесію, подальші auth-проби припинено. Owner/FC і конфігурації не змінено, ExternalNav TX off/sent 0. Live-випробування **ABORT**.

Окрема гілка `codex/day33-nginx-offline-acceptance` від `44abc9a`. Loopback nginx 1.26.3: початковий catch-all FAIL 27/59, виправлений серверний allowlist PASS 59/59. RELEASE з тестовою admin cookie і CSRF отримав 404, upstream його не бачив. [Відтворення і звіт](NGINX-OFFLINE-ACCEPTANCE.md). Live-статус без змін.
