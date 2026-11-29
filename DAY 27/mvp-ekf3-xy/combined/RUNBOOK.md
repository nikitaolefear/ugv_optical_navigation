# Комбінований статичний профіль EKF3 XY

Офлайн-кандидат для закріпленої версії B2-LOG. До запуску виконати передумови [операторського протоколу](../OPERATOR.md) та погодити наведені пороги. Активний B3 не застосовується.

Вікно закрите за замовчуванням. Один root-owned дозвіл на boot і випадковий токен покоління Owner. Втрата guard, відмова допуску і reconnect завершують покоління. Передумови включають Rover 4.7.2, підтверджений SRC2, новий TIMESYNC, HOLD/DISARMED, inhibit, production STOP, поточний PWM 999/999 мкс, атестовану ізоляцію та перевірене вирівнювання. Legacy sender залишається observe-only. Статус окремого вікна доступний через GET /api/ekf-xy-static. Профіль відхиляє місії та сторонні TX-профілі. DISARM обробляється перед TX, а діагностичний транспорт блокується на активному вікні та його хвості.

LOG_DISARMED має бути незалежно перечитаний у поточній сесії. Вихідне 1–3 дозволяє пропустити транзакцію, якщо потрібні записи доступні. Для вихідного 0 використовувати штатний B2-LOG з незалежним readback і durable phase enabled. Підготувати restore перед enable. Частковий або невизначений запис закриває вікно й блокує наступні обміни B2-LOG/DataFlash у цій сесії.

## Пропоновані пороги

| Перевірка | Межа |
|---|---|
| Поза | До 200 мс перед write, не більше 10 Гц. Ціль щонайменше 4 Гц за записами приймача на стабільному відрізку. |
| Час | TIMESYNC до 3 с, RTT до 50 мс, refresh близько 1 с. SRC Observer до 1 с. |
| Аiding/XY | Щонайменше 8 корельованих VISP. Валідні XY щонайменше 1 с, 8 вибірок, жодної прогалини понад 0,5 с. |
| Статика та зміщення | До 5 см від незалежного репера і до 5 см залишку для кожного окремого зміщення на площині. Це залишає частину бюджету ±10 см для похибки зупинки. |
| Завершення | Вікно до 8 с, хвіст 1 с. Запропонована перевірка до 100 мс від виявленої втрати guard до припинення host writes за незалежною часовою міткою. При втраті кадрів окремо врахувати до 200 мс на застарівання останньої пози. |

Номінальний цикл Owner 20 мс не гарантує затримку під навантаженням. Для оцінки межі використати наявний незалежний пасивний B3-SW збір за окремим дозволом. Хвіст стосується host-level спостереження. Якщо aiding не підтвердився в межах 8 с, результат INCONCLUSIVE. Строк не подовжувати на місці.

## Майбутні команди після окремого дозволу

Поточний observe-only Owner у MANUAL спочатку має пройти погоджену процедуру підготовки B2-LOG. Профіль самостійно не встановлює origin, не обирає SRC і не ARM-ить. Після підготовки B2-LOG з кореня перевіреної копії GitHub:

    bundle="$PWD/DAY 27/mvp-ekf3-xy/combined"
    base=$(cat /run/ugv-stage3-operator/log-profile/payload)
    stage=$(mktemp -d /tmp/ugv-ekf-xy.XXXXXX)
    bash "$bundle/stage.sh" "$base" "$stage"
    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$stage/owner:$stage/optical:$stage" \
      /opt/ugv-disarm/venv-owner/bin/python -m unittest discover -s "$bundle"

Підготувати root-owned копію кандидата в /opt і тимчасовий systemd drop-in на основі перевіреного B2-LOG unit. Замінити лише WorkingDirectory і шляхи PYTHONPATH, додати до того самого ExecStart аргумент --ekf-xy-marker /run/ugv-stage3-ekf-xy/authorization. Зберегти вихідний drop-in та звірити реальний parser від UID Owner. Встановлювати лише за погодженою штатною процедурою зупинки, перевірки 0 Owner і запуску. Автоматичного інсталятора служб у пакеті немає.

    sudo /usr/local/libexec/ugv-pixhawk-owners
    curl -fsS http://127.0.0.1:8084/api/production-stop
    curl -fsS http://127.0.0.1:8084/api/owner-diagnostics
    curl -fsS http://127.0.0.1:8084/api/ekf-xy-static

Зафіксувати каталог, провести paced discovery та підготувати restore, якщо потрібен enable. Повторно використати [команди B2-LOG](../../06-operator/b2-log-overlay/OPERATOR.md) та B2 TIMESYNC до і після вікна. Визначити тестову позу, фізичний репер і плановану втрату оптики до відкриття дозволу. Завершити очікування узгодженого часу до фінального TIMESYNC. Далі підтвердити свіжий SRC2 та захисти і подати маркер одразу, без очікування. Перед поданням вік TIMESYNC за монотонним годинником Pi має бути меншим за 3 с. Якщо перевірка не проходить, завершити спробу штатним відкатом. Після явного сигналу оператора:

    boot=$(cat /proc/sys/kernel/random/boot_id)
    token=$(curl -fsS http://127.0.0.1:8084/api/ekf-xy-static |
      python3 -c 'import json,re,sys; s=json.load(sys.stdin); assert s["state"]=="CLOSED" and s["active_src"]==2; t=s["token"]; assert re.fullmatch("[a-f0-9]{32}",t); print(t)')
    test -n "$token" || exit 1
    sudo install -d -o root -g root -m 0755 /run/ugv-stage3-ekf-xy
    sudo bash -eu -s -- "$boot" "$token" <<'SH'
    d=/run/ugv-stage3-ekf-xy
    [[ ! -e "$d/authorization" && ! -L "$d/authorization" ]]
    t=$(mktemp "$d/.grant.XXXXXX")
    trap 'rm -f -- "$t"' EXIT
    printf 'EKF-XY %s %s\n' "$1" "$2" > "$t"
    chmod 0644 "$t"
    mv -T -- "$t" "$d/authorization"
    SH

Відкликати дозвіл негайно при відхиленні. Для штатного тесту втрати оптики зафіксувати зникнення пози та terminal із причиною POSE_OR_ALIGNMENT_LOST, потім теж видалити marker.

    sudo rm -f -- /run/ugv-stage3-ekf-xy/authorization
    curl -fsS http://127.0.0.1:8084/api/ekf-xy-static

Після хвоста отримати TIMESYNC через B2, виконати підготовлений B2-LOG restore, якщо був enable, та незалежно перечитати baseline. Зберегти статус і лише потрібний обмежений фрагмент DataFlash поза Git, зіставити ID лога за каталогами. Відсутність у фрагменті потрібного вікна дає INCONCLUSIVE.

    umask 077
    curl -fsS http://127.0.0.1:8084/api/ekf-xy-static > "$evidence/status.json"
    /opt/ugv-disarm/venv-owner/bin/python "$bundle/review.py" \
      "$evidence/status.json" "$evidence/window.BIN" \
      --north "$surveyed_north_m" --east "$surveyed_east_m" --core 0 --core 1

Список ядер звірити з конфігурацією. Окремо підтвердити цілісність журналу, якість VISP, відсутність reset або перемикання головного ядра, фактичну причину втрати пози та докази STOP і rollback. Рішення скрипта стосується лише зібраних EKF-доказів.

## Rollback

Після відкликання дозволу підтвердити завершення хвоста, завершення DataFlash, незалежний readback і durable restored, якщо була транзакція. Повернутися до перевіреного B2-LOG drop-in окремо погодженою процедурою. Залишити ізоляцію, inhibit і журнали. За WRITE_FAULT або незакритого intent зберегти докази, виконати контрольоване повернення до відомого профілю та штатне явне B2-LOG recovery в новій сесії. Незалежний readback обов'язковий для висновку про відновлення.

## Офлайн-результат

На свіжій копії закріпленої бази пройшли 9 комбінованих перевірок. Вони запускають реальний parser і wiring Owner з підставними GPIO, портом та службами, а також перевіряють вікно з кодеками MAVLink, TimeSync/SRC Observer та наявним planar encoder. На тому самому кандидатові пройшли 34 regression-тести B2-LOG із синтетичним unit-файлом і тестовим Unix-сокетом. Жоден результат не вимірює фізичну затримку STOP, якість реального aiding чи прийом пакета.
