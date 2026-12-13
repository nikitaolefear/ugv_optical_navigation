# DAY42 — практична перевірка керування ELRS

Базовий SHA: `4af8c2afbf0e84e761ae94160e9b4b16cabe84ed`.
Гілка: `feature/ugv-day42-rc-practical-configuration`.
Readback 92/92 і USB/HOLD аудити не повторювались.
`PARAM_SET` уже PASS з попереднього кроку; у цьому завданні запису параметрів не було.

ARM, RELEASE, рух, STOP RESET і обхід захистів не виконувались.
Команди оператору після карти пульта формулювались фізичними назвами `SA`, `SB`, `SC`, `SD`, лівий стік і правий стік.
Карта: `DAY 42/TX-CONTROL-MAP.md`.

Приватні Windows-докази: `C:\Users\user\Documents\UGV-Day42-secure-20261213\elrs-practical\`

## Операторські допуски

| Перевірка | Допуск |
| --- | --- |
| Фізичні захисти | Підтверджено: ровер зафіксований, VESC C/D ізольовані, обидва гальма затиснуті, незалежний STOP досяжний, оператор присутній |
| Зміна перемикача режимів | Допущено |
| Рух стіка газу | Допущено |
| Втрата / відновлення ELRS | Допущено |
| Незалежний STOP і відсікання тяги | Не допущено |

## Захищений стан наприкінці

Зріз `post-map-owner.json` о 13:12:17 UTC:

- Boot `a4172e74-6f6b-43ab-b707-b104b6d91696`
- HOLD / DISARMED
- STOP latched, `movement_allowed=false`, `reset_available=false`
- PWM 999/999, `brake_command=APPLY`, `brake_release=HOLD`
- ExternalNav TX off
- RC healthy, CH1=1500, CH2=1500, CH3=1504, CH4=1500, CH5=999, CH6=999, CH8=999
- `native_elrs_interlock=UNVERIFIED`, `physical_drive_interlocked=false`

На початку сесії FC був MANUAL/DISARMED, бо SB стояв угорі, CH6=999, а режим змінюється лише після зміни положення `MODE_CH`.

## Результати по пунктах

| # | Перевірка | Результат |
| --- | --- | --- |
| 1 | Свіжі фізичні захисти | PASS |
| 2 | SB / CH6 → HOLD/DISARMED | PASS після карти пульта |
| 3 | Телеметрія лівого стіка / CH3 | PASS після карти пульта |
| 4 | Втрата / відновлення ELRS | PASS після карти пульта |
| 5 | STOP блокує тягу | NOT RUN, BLOCKER |
| 6 | Наступний крок для приводів | Див. розділ нижче |

Перші вікна без фізичних назв лишаються FAIL як окремі записи: оператор підтверджував дію, а CH6 і CH3 на телеметрії не змінювались. Пізніша ідентифікація показала, що перемикач режимів на корпусі — SB, газ — лівий стік.

### 2. SB і перехід у HOLD

О 13:04:06 UTC після зміни SB режим став HOLD. Далі:

| Положення SB | CH6, µs | Смуга | Режим |
| --- | --- | --- | --- |
| вгору | 999 | MODE1 910–1230, `MODE1=4` | HOLD |
| середина | 1500 | MODE4 1491–1620, `MODE4=4` | HOLD |
| вниз | 2000 | MODE6 1750–2049, `MODE6=4` | HOLD |

Після повернення SB вгору CH6 знову 999, FC лишився HOLD/DISARMED. `SET_MODE` не надсилався.

### 3. Лівий стік і CH3

Під утриманням:

- лівий стік вперед: CH3=2011
- лівий стік назад: CH3=988
- лівий стік нейтраль: CH3=1495–1504

Увесь час HOLD/DISARMED, PWM 999/999, `movement_allowed=false`.
Це реакція RC-телеметрії. Тяга на приводи не подавалась.

### 4. Втрата та відновлення ELRS

Запис `elrs-loss-restore.jsonl`, 120 s, 375 вибірок.

- До обриву: RC health true, HOLD/DISARMED
- О 13:10:20 UTC: RC health false, present/enabled true
- Під час обриву режим лишився HOLD/DISARMED, PWM 999/999
- Кадри RC лишались свіжими; `rc_age_s` не виріс до втрати лінку на рівні Owner
- О 13:10:55 UTC RC health знову true
- Після відновлення HOLD/DISARMED зберігся, автоповернення в MANUAL і ARM не було

`FS_ACTION=2` уже записаний. У Hold `FS_OPTIONS=0` failsafe режиму не змінює. Практично підтверджено: втрата RC health не зняла HOLD і не виконала ARM.

### 5. Незалежний STOP і відсікання тяги

Оператор не допустив перевірку STOP.

На всіх зрізах `physical_drive_interlocked=false`.
GPIO17 лишається шляхом Pi → Owner. Пряме апаратне відсікання тяги C/D не підтверджене.
Brake Lua не перехоплює native MANUAL throttle.

Пункт 5 — NOT RUN. Непідтверджений шлях відсікання тяги лишається BLOCKER.

### Обмеження throttle Pixhawk

`MOT_THR_MAX=5` — це 5 % у native MANUAL після ARM. Це не підтверджений ліміт duty VESC ±0.02.
У цій сесії ARM не виконувався.

### Подія SA

Під час першої проби лівого стіка SA зрушив. CH5 пішов 999 → 2000 → 999.
FC лишився DISARMED. З’явились `Arm: VisOdom: not healthy` і `PreArm: VisOdom: not healthy`.
Повторно SA вниз не переводився.

## Наступний конкретний крок

Наступна безпечна практична перевірка приводів можлива лише після окремого допуску на перевірку незалежного STOP як відсікання команд тяги, а не лише APPLY гальма.

До цього:

1. Лишати тягу C/D фізично ізольованою.
2. Тримати SA вгору, SB вгору, стіки в нейтралі, HOLD/DISARMED.
3. Не трактувати `MOT_THR_MAX=5` як VESC ±0.02.
4. Не відкривати ARM, RELEASE і рух, доки шлях відсікання тяги не підтверджений.

## Windows-докази (не в Git)

| Файл | SHA256 |
| --- | --- |
| `baseline-owner.json` | `c9312a84e0cced21f1999364d805085c5eb330489c6e32771f0db57dc7dcf157` |
| `ch6-poll.jsonl` | `d6243a69461f912b5979e01ee550b567b0170876e0d5b3dfd7f60ed46e4fa541` |
| `ch6-poll-retry.jsonl` | `cc9246324c94bf26f60d4784752239e57202a7fe364e85c8deb783bb81f08fb1` |
| `ch6-hold-new.jsonl` | `3a105b0ac4380d057684afae44bf208ada0453d29a5d23f11479977648a3ccb3` |
| `ch6-all-channels.jsonl` | `467341a22ef736da76db2774cb2fd8c4d10a411ae9093b7b147a25257be00e6c` |
| `ch3-throttle.jsonl` | `4605b873f16bf87f1ecf9dc006ec4d77f18a08b540ad6fe1cb14a5904f8d4ed9` |
| `map-sb.jsonl` | `696635dafe4b1043ec117f4c3a0c105c6b6eca2aafeae4765d31ef6b5106050c` |
| `map-sb-mid.jsonl` | `f17062348a8c6f6d06c17382a0e76c80a5b9b7de6d0621d01d29bf6cc75cd798` |
| `map-sc.jsonl` | `2e4c5559b45628e6e071cd6b932e7d5eea9656617ae4e0a07cc5d980ad9b86a0` |
| `map-sd.jsonl` | `d8cb7425bab320a7887b440cbff6218cfefbbefb65d7d6657151213acf018194` |
| `map-left-stick-retry.jsonl` | `0c674a4a6cd7ea114341907a82b1b0c89dba697a20bbaa077b1a4dfa30955887` |
| `elrs-loss-restore.jsonl` | `60ac2436028384ea3c3d9e96980acd14d9fa6173476a21fe86834e52bebfea1b` |
| `post-map-owner.json` | `6369a4ed490f3ad992e200a912a3e20d510cdf7868e74dc6de0681f30d4dffe9` |

## Підсумок

| Критерій | Статус |
| --- | --- |
| Фізичні захисти | PASS |
| Карта пульта | PASS |
| SB / CH6 → HOLD/DISARMED | PASS |
| Телеметрія лівого стіка / CH3 | PASS |
| Втрата / відновлення ELRS | PASS |
| STOP / відсікання тяги | NOT RUN, BLOCKER |
| LIVE MOTION | BLOCKED |
