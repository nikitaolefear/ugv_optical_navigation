# UGV №1 — локальний DEMO-симулятор Beta 1.0

CURSOR №2. Модель обладнання для Web HMI Beta 1.0.

Симулятор **не є** доказом фізичного приймання ровера. Транспорт лише `DEMO`. Автоматичного переходу на `LIVE` немає. Serial, CAN і MAVLink не використовуються.

Логіка місій належить CODEX LOCAL Backend (`/api/beta1`). Цей пакет надає умовний ровер, телеметрію та Owner-цикл.

DAY34 `linear_controller.py` / `linear_simulator.py` лишаються джерелом правил прямолінійного руху: вісь `s`, реверс лише після повної зупинки, STOP без автопоновлення. Дублікат Mission Controller не створювався.

## Запуск на Windows

Одна команда:

```powershell
cd C:\Users\user\UGV-Day30\beta1-local-simulator\BETA1-SIMULATOR
.\run_beta1_demo.ps1
```

Або:

```bat
python run_beta1_demo.py
```

Після старту:

- Backend API інтегрованого DEMO: `http://127.0.0.1:5061/api/beta1/...`
- DEMO-консоль симулятора: `http://127.0.0.1:5062/`
- Офіційний запуск CODEX LOCAL лишається на `127.0.0.1:5051` і цим пакетом не зупиняється.
- З ноутбука, смартфона чи планшета в тій самій мережі: адреси LAN, які друкує скрипт.

Токени створюються локально в `runtime/tokens.json` і в URL не передаються.

CURSOR №1 Frontend підключається окремо до Backend. Поточний `serve.py` Frontend проксує `127.0.0.1:5051`. Інтегрований DEMO цього пакета слухає `5061/5062`, щоб не зупиняти офіційний процес CODEX LOCAL на `5051`. DEMO-консоль дозволяє перевірити сценарії, журнали й ZIP.

## Коридор

- HOME = 0 м
- маркери M1…M10 з кроком 2,5 м
- приклад довжини 25 м, файл `profile_corridor_25m.json`
- рух лише вперед і назад

## Перевірки

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m unittest tests.test_plant tests.test_integration_scenarios -v
```

## Межі

- Не встановлювати на Raspberry Pi.
- Не змінювати файли CODEX LOCAL і CURSOR №1 без узгодження.
- Не робити merge в `main`.
