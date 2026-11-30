# Фізичний WEB-цикл 19:56:00 Київ — результат (HMI GO/СТАРТ)

**GO epoch:** `1796061360`  
**test_id:** `4d76bc5d-1e5b-4d81-9bb5-8f38c37a43c1`  
**Дозвіл:** один WEB RELEASE → WEB APPLY після підтвердження ізоляції C/D  
**Підсумок:** **PWM_PASS** · `apply_source=WEB_APPLY` · `cycle_rc=0`  
**Код/параметри:** не змінювались (lease 350 мс, WEB 15 с, запис 10 с)

## Preflight
- C/D / механічна фіксація / STOP / обидва гальма затиснуті: підтверджено допуском оператора  
- HOLD/DISARMED, inhibit, prepare OK  
- До GO: BENCH_READY (WEB), `release_blocker=BRAKE_TEST_GO_CLOSED`, setup≈29.9 с (≥20)

## Зафіксовані часи (Київ)

| Подія | Час | Примітка |
|---|---|---|
| BENCH_READY + GO_CLOSED | 19:55:51.913 | до СТАРТ; HMI RELEASE заблоковано сервером |
| СТАРТ / GO_OPEN | 19:56:00.915 | setup_remaining≈**20.9 с** |
| HMI RELEASE | **19:56:05.285** | audit `pixhawk.brake.release` REQUESTED · GO+5.3 с |
| Owner BENCH_RELEASE / SERVO 2000/2000 | **19:56:05.917** | обидва канали |
| HMI APPLY | **19:56:07.208** | audit `pixhawk.brake.apply` REQUESTED |
| SERVO 999/999 | **19:56:07.914** | тривалість RELEASE≈**2.0 с** (<15 с) |
| Запис після APPLY | +10 с | `RECORDING` → PWM_PASS |
| Restore HOLD/APPLY-only | ~19:56:29 | finally; postflight 999/999 |

## Ланцюг HMI → Owner → Lua → SERVO5/6

| Ланка | Статус |
|---|---|
| HMI banner WAIT→СТАРТ→RELEASE→RECORDING | **так** (`test_phase` у PWM log) |
| HMI RELEASE після GO | **так** (audit) |
| Owner BENCH_RELEASE | **так** |
| SERVO5/6 999→2000→999 | **так** (обидва) |
| HMI APPLY | **так** (audit) |
| +10 с запис | **так** |
| Повний протокол | **PASS** |

## Фізична реакція
| Гальмо | Телеметрія | Підтвердження оператора |
|---|---|---|
| Ліве (SERVO5) | 999→**2000**→999 | **підтверджено** — обидва гальма відреагували |
| Праве (SERVO6) | 999→**2000**→999 | **підтверджено** — обидва гальма відреагували |

Оператор (біля ровера, лише планшет) підтвердив фізичну реакцію **обох** гальм під час циклу 19:56. Один PASS **не** закриває відкритий інцидент правого гальма.

## Після тесту
HOLD-only / APPLY-only **відновлено**; inhibit; 999/999; DISARMED; `movement_allowed=false`.  
Phase-файл очищено restore (банер DONE знято скриптом без змін коду); статус на Pi: `PWM_PASS — 999→2000→999; 10s; source=WEB_APPLY`.  
ARM / тяга / автоповтор — **ні**.

## Артефакти
- `web-no-elrs-pwm-1796061360.jsonl` / Pi `day30-web-physical-1956/`  
- `web-physical-result-1796061360.json`  
- `OPERATOR-BRIEF-WEB-1956.md`
