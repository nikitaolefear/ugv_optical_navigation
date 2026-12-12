# DAY41 — BRAKE SERVICE READINESS

**READY FOR BRAKE SERVICE ADMISSION — NO.** Новий boot у MANUAL/DISARMED, Owner працює з --brake-hold-only і --externalnav-observe-only. RELEASE повертає BRAKE_SERVICE_REQUIRED за штатною гілкою non-isolated brake service. Свіжий FC readback не опублікований через Owner. Жоден endpoint у перевіреному read-only доступі не показав SHA активних Lua.

## FC еталони та gate профілю

SHA256 із sealed source Stage B. Це hashes кандидатів, фактичні live файли залишаються UNCONFIRMED.

| Шлях FC | SHA256 |
|---|---|
| APM/scripts/ugv_brake.lua | e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7 |
| APM/scripts/modules/rc_arbiter.lua | 21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946 |
| APM/scripts/modules/web_manual_command.lua | 727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d |

Для WEB MANUAL необхідні свіжі UGVB_SERVICE=3, UGVB_APPLY_ONLY=0, UGVB_CH_APPLY=999, UGVB_CH_RELEASE=2000, SERVO5_FUNCTION=94, SERVO6_FUNCTION=95, RC_OPTIONS bit 1 set. Усі сім полів у DAY41 Owner diagnostics повернули null. DAY40 1/0 є історичним. Stage B Pi installer не записував FC Lua.

Окремо погоджений Owner selector з реалізації — --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL, з актуальним --functional-brake-boot-id і ExternalNav observe-only. Потрібні HOLD/DISARMED, trusted inhibit, committed STOP, свіжі GPIO17/heartbeat/HOLD lease, відсутній diagnostic cycle, BENCH_READY та фізична ізоляція обох VESC C/D. Ровер зафіксований, обидва механізми видно, незалежний STOP доступний, оператор присутній, зона вільна. Поточний профіль не відповідає цим передумовам. Погоджений executable перехід для цього boot із підтвердженням FC Lua та повним readback наразі відсутній. Прапорець Owner є умовою звірки, самостійно його не застосовувати.

## Точна наступна операторська дія

1. У власному pinned SSH-терміналі прочитати фазу та передати рядок результату. Команда не змінює Pi.

```bash
sudo /usr/bin/cat /var/tmp/ugv-stage-b-root.9dHdTRM6/phase
```

Якщо файл відсутній, зберегти помилку та використовувати Windows readback DAY40 як історичний доказ. Нову фазу не створювати.

2. Для відновлення базового HOLD оператор підтверджує фізичну фіксацію, VESC C/D від’єднані, обидва гальма фізично затиснуті, незалежний STOP доступний, оператор присутній, і надає окремий допуск на **DAY41 exclusive readback 1/0**. Після допуску використати погоджений DAY39 tool 2031f346a7df1b26d75a3e3dbe48c5a824d859aa та DAY40 staging/runbook, з новими boot bb644826-93ac-4107-9403-bb0d58db7583, поточним Owner PID 972 і новим WORK. Штатний інструмент у MANUAL/DISARMED перевіряє лише UGVB_APPLY_ONLY=1 та UGVB_SERVICE=0 і відновлює Owner. Вікно не відкривалося. Окремий MANUAL → HOLD допуск можливий після PASS readback і перевірки штатного transition preflight. Довірений inhibit залишається активним. [DAY40 readback](../DAY%2040/EXCLUSIVE-READBACK.md) · [прийнятий HOLD transition](../DAY%2040/EXCLUSIVE-HOLD-TRANSITION.md)

3. Перш ніж погоджувати WEB MANUAL, окремо узгодити штатний FC read-only метод отримання активних Lua та всіх семи параметрів. Наявний exclusive tool 1/0 цього переліку не покриває. Для безпечного повторного читання доступних значень у штатному Owner API:

```bash
set -o pipefail
curl --fail --silent --show-error --max-time 3 http://127.0.0.1:8084/api/owner-diagnostics |
python3 -c 'import json,sys; p=json.load(sys.stdin).get("parameters") or {}; n=("UGVB_SERVICE","UGVB_APPLY_ONLY","UGVB_CH_APPLY","UGVB_CH_RELEASE","RC_OPTIONS","SERVO5_FUNCTION","SERVO6_FUNCTION"); print(json.dumps({k:p.get(k) for k in n},indent=2))'
```

Майбутнє повернення після фізичного тесту йде через окремо погоджений FC APPLY-only/SERVICE=0 та boot-aware Owner HOLD-only профіль. Потім свіжий check_hold_only.py та пряме підтвердження затиску L/R. Operator override приймається лише після свіжого FC readback 1. За відмови зберегти ізоляцію, STOP, inhibit, зупинити прогін і використовувати погоджений HOLD-only recovery. Активувати WEB MANUAL або відкривати другий serial в цьому вікні заборонено. [DAY41 план](../DAY%2040/DAY41-PHYSICAL-BRAKE-EXECUTION-PLAN.md) · [Штатний HOLD-only recovery](../DAY%2031/hold-only-recovery/README.md) · [Картка фізичного тесту](../DAY%2040/PHYSICAL-BRAKE-ACCEPTANCE-ADMISSION.md)

**PHYSICAL BRAKE ACCEPTANCE — NOT RUN. LIVE MOTION — BLOCKED.**
