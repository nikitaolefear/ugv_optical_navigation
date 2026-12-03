# DAY 33 · Офлайн-приймання read-only nginx

**PASS на loopback-стенді, 59/59.** nginx 1.26.3. Початковий стан відтворено з `codex/day33-network-recovery` на `44abc9a36446bcee3f4974a85c9a236ec5b7a9b3`. Обидві конфігурації пройшли `nginx -t`.

Початковий renderer дав 27/59 PASS. Загальний `location /` передавав до upstream керуючі й невідомі маршрути. Наприклад, запит RELEASE з тестовою cookie адміністратора та CSRF заголовком отримав 200 від dummy upstream і зʼявився в його журналі. У виправленій конфігурації той самий запит отримав 404, журнал upstream не додав жодного запису.

Мінімальна зміна в renderer замінила catch-all proxy на 404 і додала точні location з перевіркою методу та початкового написання URI. Proxy передає канонічний маршрут. Три заголовки перевизначення методу і query-параметр `_method` повертають 400 для перевірених запитів. GET/HEAD передають читання й ресурси. POST дозволено для login/logout. Rate limit на login, TLS та loopback upstream збережені. Після mock boot і NM DHCP event renderer і dispatcher використовують ту саму policy. Регресії renderer/dispatcher **19/19**, контрольні суми мережевого пакета **17/17**.

[Матриця обох прогонів](NGINX-OFFLINE-MATRIX.md) фіксує очікування, фактичний HTTP-код і відповідний запис upstream. У фінальному прогоні 26 дозволених запитів дійшли з очікуваними методом і шляхом. Для всіх 33 заблокованих запитів отримано очікуваний 400, 404 або 405 і нуль відповідних записів upstream. Dummy upstream не виконував автентифікацію. Cookie і CSRF були синтетичні, записувався лише метод і шлях.

## Відтворення

Потрібні Python 3, nginx з HTTP SSL, OpenSSL і дозвіл на loopback TCP для поточного процесу. Harness створює два локальні порти, тимчасовий каталог для конфігу, PID, логів і nginx temp paths, а також окремий одноденний тестовий сертифікат із SAN `IP:127.0.0.1`. Встановлений системний конфіг не читається. Renderer спочатку формує звичайний конфіг для wlan0, потім harness замінює listen і server_name на loopback, upstream-порт — на локальний dummy, а шляхи TLS і логів — на тимчасові. TLS-клієнт перевіряє сертифікат стенда. Матриця зафіксована в коді до запуску nginx.

```sh
nginx -v
export PYTHONDONTWRITEBYTECODE=1
baseline=$(mktemp -d)
git archive 44abc9a36446bcee3f4974a85c9a236ec5b7a9b3 'DAY 31/patches/hmi-nginx-bind' |
  tar -x -C "$baseline"
# Очікуваний exit 1 та 27/59 PASS для початкового renderer.
python3 'DAY 33/test_nginx_readonly.py' --source "$baseline/DAY 31/patches/hmi-nginx-bind"
rm -rf -- "$baseline"
# Очікуваний exit 0 та 59/59 PASS для виправленого renderer.
python3 'DAY 33/test_nginx_readonly.py'
python3 -m unittest discover -s 'DAY 31/patches/hmi-nginx-bind'
(cd 'DAY 31/patches/hmi-nginx-bind' && sha256sum -c --strict SHA256SUMS)
```

PASS охоплює лише маршрутизацію nginx на стенді. Поведінка реальних auth, HMI і Pixhawk, актуальний TLS та DHCP reservation є окремими пунктами приймання. Звернень до Pi, змін Owner і встановлення Stage B не було.
