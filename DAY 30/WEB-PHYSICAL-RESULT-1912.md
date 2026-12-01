# Фізичний WEB-цикл 19:12:00 Київ — результат

**GO epoch:** `1796058720`  
**Дозвіл:** один WEB RELEASE → WEB APPLY  
**Повтор:** не виконувався  
**Код/параметри:** не змінювались (lease 350 мс, WEB 15 с)

## Preflight
- C/D / фіксація / STOP / обидва гальма затиснуті: підтверджено оператором  
- HOLD/DISARMED, 999/999, inhibit, тяга закрита: **OK**  
- BENCH_READY на СТАРТ: **OK** (`mode=WEB`, `release_blocker=null`, PWM 999/999)  
- `setup_remaining_s` на СТАРТ: **≈22.1 с ≥ 20** (оголошено скриптом)

## Зафіксовані часи (Київ)

| Подія | Час | Примітка |
|---|---|---|
| СТАРТ / BENCH_READY | 19:12:00 | `setup_remaining≈22.1 с`, RELEASE unblocked |
| HMI RELEASE | **не спостерігалось** | немає `pixhawk.brake.release` у audit |
| Owner BENCH_RELEASE / KEEP | **не спостерігалось** | фаза не входила в RELEASE |
| SERVO 2000/2000 | **немає** | лише 999/999 |
| Owner термінал | **19:12:22.602** | `BENCH_FINISHED` / `BENCH_WINDOW_EXPIRED` (setup) |
| HMI APPLY | **19:12:25.055** | `pixhawk.brake.apply` REQUESTED **після** FINISHED |
| Кінець запису (+10 с після WINDOW_END) | ~19:12:26 | post-record |

## Ланцюг HMI → Owner → Lua → SERVO5/6

| Ланка | Статус |
|---|---|
| HMI RELEASE | **немає** запиту |
| HMI APPLY | є, але **після** `BENCH_WINDOW_EXPIRED` (~GO+25 с) |
| Owner BENCH_RELEASE | **ні** |
| Lua / SERVO5/6 | лишились **999/999** (APPLY) |
| PWM 999→2000→999 | **не спостерігалось** |

## Причина завершення
- `WEB_APPLY` у вікні: ні  
- Абсолютне WEB-вікно 15 с після RELEASE: **не стартувало** (не було RELEASE)  
- Факт: **`BENCH_WINDOW_EXPIRED` від `setup_deadline`** (~GO+22.6 с) при фазі `BENCH_READY`  
- Підсумок: **INCONCLUSIVE** — вікно READY було достатнім (≥20 с), але HMI RELEASE у audit відсутній; PWM не знімався

## Фізична реакція
| Гальмо | Телеметрія | Підтвердження оператора |
|---|---|---|
| Ліве | PWM лишився 999 (затиснуто) | очікується |
| Праве | PWM лишився 999 (затиснуто) | очікується |

## Після тесту
HOLD-only / APPLY-only **відновлено**; inhibit; 999/999; DISARMED; тяга закрита; isolated drop-in знято.  
ARM / тяга не виконувались. Автоповтор відсутній. Код не змінювався.

## Артефакти
- `web-no-elrs-pwm-1796058720.jsonl`  
- `web-physical-result-1796058720.json`  
- Pi: `/home/ugvs2/day30-web-physical-1912/`
