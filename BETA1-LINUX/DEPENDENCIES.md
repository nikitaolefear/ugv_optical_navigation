# Залежності Linux-пакета Web HMI Beta 1.0

Ціль: Raspberry Pi 5, ARM64, Debian 13. LIVE не входить до залежностей цього пакета.

## Обов’язкові для DEMO

| Компонент | Призначення | Стан перевірки |
|---|---|---|
| Python 3.12 | Backend, Frontend, Simulator Owner | перевіряється офлайн там, де є Linux |
| стандартна бібліотека Python `sqlite3` | `brakes.sqlite` калібрування гальм | входить до CPython, окремий пакет не потрібен |
| Flask==3.1.3 | опублікований Backend | pin у `requirements.txt` |
| bash | скрипти запуску | офлайн |
| systemd | служби DEMO | шаблони підготовлені; запуск на Pi не виконувався |
| nginx | наявна HTTPS-архітектура | конфіг-чернетка; на Pi не встановлювався |

Зовнішніх Python-залежностей для калібрування немає. Pin Flask не змінювався.

## Навмисно відсутні

- pymavlink
- CAN utilities
- GPIO / lgpio / RPi.GPIO
- VESC tools
- доступ до `/dev/tty*` і групи `dialout`

Існуючий production HMI на Pi зберігає власні залежності (`gunicorn`, nginx, TLS). Цей пакет їх не замінює.

## Python-пакет

```bash
python3 -m venv /opt/ugv-beta1/BETA1-LINUX/.venv
/opt/ugv-beta1/BETA1-LINUX/.venv/bin/pip install -r /opt/ugv-beta1/BETA1-LINUX/requirements.txt
```
