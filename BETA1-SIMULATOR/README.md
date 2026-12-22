# UGV №1 — локальний DEMO-симулятор Beta 1.0

CURSOR №2. Модель обладнання для Web HMI Beta 1.0.

Симулятор **не є** доказом фізичного приймання ровера. Транспорт лише `DEMO`. Автоматичного переходу на `LIVE` немає. Serial, CAN і MAVLink не використовуються.

Логіка місій належить CODEX LOCAL Backend (`/api/beta1`). Цей пакет надає умовний ровер, телеметрію та Owner-цикл.

DAY34 `linear_controller.py` / `linear_simulator.py` лишаються джерелом правил прямолінійного руху: вісь `s`, реверс лише після повної зупинки, STOP без автопоновлення. Дублікат Mission Controller не створювався.

Контракт звірено з опублікованими `API.md` і `README.md` Backend на SHA `0846a153059889773b31cd35abc7e8f058725842` та з Frontend CURSOR №1 на SHA `a255213ed4e83ed31ead5b30a1a12574d04f2ebf`.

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

- Backend API інтегрованого DEMO: `http://127.0.0.1:5051/api/beta1/...`
- Frontend CURSOR №1: `http://127.0.0.1:8765/`
- DEMO-консоль симулятора: `http://127.0.0.1:5062/`
- З ноутбука, смартфона чи планшета в тій самій мережі: адреси LAN, які друкує скрипт.

Опублікований `serve.py` CURSOR №1 проксує лише `127.0.0.1:5051` і забороняє `/owner/*`. Запускач піднімає Backend через `create_app` з профілем 25 м на порту `5051`, не змінюючи файли CODEX LOCAL чи CURSOR №1. Якщо `5051` уже зайнятий офіційним `python -m beta1`, спочатку зупиніть той процес.

Офіційний запуск CODEX LOCAL лишається `python -m beta1 beta1\demo.json` на `127.0.0.1:5051` з картою `synthetic-test-only` 15 м. Інтегрований DEMO використовує `profile_corridor_25m.json`.

Токени створюються локально в `runtime/tokens.json` і в URL не передаються. Frontend отримує лише операторський токен. Інженерний токен лишається на боці DEMO-консолі для Engineering Log і ZIP.

Backend слухає `0.0.0.0`, щоб смартфон і планшет бачили той самий DEMO. Офіційний `__main__.py` CODEX LOCAL лишається loopback і цим пакетом не змінюється.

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
