# DAY41 — PHYSICAL BRAKE EXECUTION PLAN

**План на 12.12.2026. DAY40 залишився в HOLD-only. Live активацію чи фізичні операції за цим документом ще не допущено.**

## 1. Read-only startup та readback

У власному Windows PowerShell відкрити штатний SSH із pinned known_hosts:

```powershell
ssh -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -i "$env:USERPROFILE\.ssh\id_ed25519" ugvs2@192.168.110.60
```

У Pi SSH-терміналі виконати лише читання. Endpoint залишити на loopback.

```bash
set -o pipefail
cat /proc/sys/kernel/random/boot_id
systemctl show ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service \
  -p Id -p ActiveState -p SubState -p MainPID -p NRestarts
sudo -n /usr/local/libexec/ugv-pixhawk-owners
df -B1 /
for route in state owner-diagnostics production-stop externalnav; do
  curl --fail --silent --show-error --max-time 3 "http://127.0.0.1:8084/api/$route" |
    python3 -m json.tool || break
done
```

HTTPS виконати точним Windows TLS-блоком розділу C погодженого [Stage B report](STAGE-B-LIVE-INSTALLATION.md), pinned Root CA v2 і перевірка IP. Для FC-параметрів скористатися наявним Owner read-only endpoint:

```bash
set -o pipefail
curl --fail --silent --show-error --max-time 3 http://127.0.0.1:8084/api/owner-diagnostics |
python3 -c 'import json,sys; d=json.load(sys.stdin); p=d.get("parameters") or {}; n=("UGVB_SERVICE","UGVB_APPLY_ONLY","UGVB_CH_APPLY","UGVB_CH_RELEASE","RC_OPTIONS","SERVO5_FUNCTION","SERVO6_FUNCTION"); print(json.dumps({k:p.get(k) for k in n},indent=2))'
```

Зберегти фактичні значення, їхню свіжість і provenance. null, застаріле значення або відсутнє джерело — gate не пройдено. У DAY40 Owner API не мав свіжих APPLY_ONLY/SERVICE. Історичний readback 1/0 підтверджує HOLD-only на попередньому вікні, а не готовність WEB MANUAL. DAY39 exclusive_readback.py очікує MANUAL/DISARMED і рівно APPLY_ONLY=1 та SERVICE=0. Не запускати його, не змінювати режим FC лише заради нього та не відкривати друге serial під працюючим Owner. Якщо штатний read-only інтерфейс неповний, потрібна окрема погоджена процедура читання з FC. Точний наявний executable шлях для повного комплекту readback на поточному HOLD та readback активних Lua через Pi ще не підтверджений.

## 2. Lua та вибір профілю

Еталони із sealed Stage B ZIP 147639 bytes, SHA256 cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf:

| Файл FC | Очікуваний SHA256 |
|---|---|
| APM/scripts/ugv_brake.lua, кандидат WEB MANUAL | e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7 |
| APM/scripts/modules/rc_arbiter.lua | 21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946 |
| APM/scripts/modules/web_manual_command.lua | 727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d |

За штатною окремо погодженою процедурою зчитати активні файли FC без запису у приватний каталог Windows. Для вже отриманої копії виконати:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath @(
  '.\APM\scripts\ugv_brake.lua',
  '.\APM\scripts\modules\rc_arbiter.lua',
  '.\APM\scripts\modules\web_manual_command.lua'
)
```

Перевірити один активний ugv_brake.lua і відсутність невідомих замін у модульному дереві. b28b96418fbd8fd42ea688d2047123a1053da149b60b5f7e11144cb60c2787bf — інший еталон DAY30, який не підтверджує WEB MANUAL. Встановлення Stage B на Pi не записувало FC Lua. За невідповідності SHA відкласти фізичний тест до окремого рішення.

Для WEB MANUAL затверджений код очікує UGVB_SERVICE=3, UGVB_APPLY_ONLY=0, UGVB_CH_APPLY=999, UGVB_CH_RELEASE=2000, SERVO5_FUNCTION=94, SERVO6_FUNCTION=95, RC_OPTIONS з установленим бітом 1, HOLD/disarmed, актуальний boot ID, trusted inhibit, здоровий committed STOP, свіжий GPIO17 і HOLD lease, нерозпочатий diagnostic cycle. Owner selector з коду — --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL з чинним --functional-brake-boot-id і ExternalNav observe-only. HOLD-only використовує відновлений boot-aware launcher та --brake-hold-only. Вибір профілю 3, зняття APPLY-only і перехід Owner на isolated service винесені в окреме сервісне вікно. Поточний стан відрізняється від цих передумов. Не підміняти recovery drop-in або не запускати другий Owner вручну. Для активації потрібна погоджена виконувана процедура, яка охоплює активний FC Lua, спосіб читання всіх параметрів, дозволені зміни профілю та штатний запуск і повернення. Документовані прапорці є критерієм звірки, а не допуском до запуску.

Повернення після прийнятого тесту: APPLY, підтвердження L/R, зняття активного дозволу, ізоляція C/D та inhibit лишаються. За окремо погодженим переходом відновити штатні FC APPLY-only/SERVICE=0 і boot-aware HOLD-only launcher. Потім повторити startup check. Очікуються HOLD/DISARMED, sole serial owner, PWM999/999, STOP/inhibit, movement false, BRAKE_SERVICE_REQUIRED, STOP RESET unavailable, ExternalNav OFF/0 і фізичний затиск обох гальм. За збоєм переходу зупинитися, застосувати незалежний STOP за потреби, зберегти фіксацію, журнали і звернутися до штатного HOLD-only recovery. Stage B rollback та ручне зняття inhibit сюди не входять.

## 3. Послідовність і докази

| Gate | PASS і докази | FAIL або ABORT |
|---|---|---|
| Fresh startup | Дані команд вище, HTTPS 200, HOLD/DISARMED, sole serial, fresh heartbeat/PWM, STOP/inhibit і ExternalNav OFF/0 | Невідомий boot/state, регрес uptime, USB fault, зміна Owner без підтвердження |
| Операторський допуск | Підпис, дата, присутність, фіксація, два механізми видно, незалежний STOP досяжний, зона вільна | Будь-яка умова відсутня |
| Lua і профіль | Файли з FC, точні хеші та свіжі параметри із встановленим джерелом | Невідомий SHA, дубль Lua, відсутнє поле, незатверджений метод |
| C/D ізоляція | Оператор фізично підтвердив обидва від’єднані канали, VESC ±2% без змін | Підключений або сумнівний канал, слабка фіксація |
| Допуск brake service | Затверджений штатний перехід, WEB_MANUAL / BENCH_READY, штатний статус без RELEASE blocker, свіжий HOLD lease | Профіль не прийнятий, trusted inhibit або STOP не підтверджені |
| Ліве гальмо | L окремо підтверджене в кожній фазі APPLY/RELEASE/APPLY, два цикли, фізичний час затиску | L не відповідає команді або має затримку без підтвердження |
| Праве гальмо | R окремо підтверджене в кожній фазі, час і відсутність непостійної відмови | R не відповідає або L/R асиметричні |
| STOP | APPLY з планшета, обидва затиснуті. Незалежний STOP доступний і є аварійним шляхом; підтвердження окремо за допуском | Втрата контролю, STOP недоступний або один механізм не затиснутий |
| Втрата зв'язку | За карткою Wi-Fi, браузер і reconnect: фізичний APPLY і відсутність авто-RELEASE | Авто-RELEASE, рух або гальмо лишилося відпущеним |
| HOLD-only після тесту | Окремий свіжий snapshot, L/R фізично затиснуті, нуль активних дозволів, STOP/inhibit та ізоляція збережені | Неповний або небезпечний кінцевий стан |
| Final report | Підпис, час, L/R результати, команди vs фізика, fault/recovery і фінальний snapshot збережені на Windows | Неповні докази або будь-який FAIL/ABORT |

Аварійне припинення: рух, втрата ізоляції, фіксації або STOP, невідповідність гальм, ARM, stale heartbeat чи некерованість. Негайно APPLY і незалежний STOP за потреби, залишити платформу зафіксованою, підтвердити фізичний затиск обох механізмів, зафіксувати факти. Без нового допуску тест не відновлювати.

Джерела: [DAY31 integration](../DAY%2031/integration/README.md), [HOLD-only recovery](../DAY%2031/hold-only-recovery/README.md), [DAY31 фізична картка](../DAY%2031/OPERATOR-ACCEPTANCE-CHECKLIST.md), [DAY36 runbook](../DAY%2036/POST-POWER1-EXECUTION-RUNBOOK.md), [DAY40 допуск](PHYSICAL-BRAKE-ACCEPTANCE-ADMISSION.md).
