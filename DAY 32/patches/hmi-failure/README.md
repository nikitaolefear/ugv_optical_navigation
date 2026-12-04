# DAY 32 — HMI failure resilience (offline)

Мінімальний патч відображення та safety UX для WEB HMI під апаратні відмови.  
**Не** змінює FC BootGuard, nginx, TLS, Owner install на Pi.

## Вміст

| Шлях | Призначення |
|---|---|
| `payload/frontend/brakes.js` | Патчений JS (день 32) |
| `payload/hmi_web_manual.py` | Діагностичні labels + grant/poll helpers |
| `payload/frontend/tablet-a1035.html` | Локальний mock без CDN |
| `mock/tablet-failure.html` | Сценарії відмов для Chromium/Edge |
| `test_hmi_failure_scenarios.py` | 14 сценаріїв + offline/CDN |
| `capture_screenshots.ps1` | Скриншоти Sigma/portrait/desktop |
| `INTEGRATION.md` | Інструкція для Codex |
| `SHA256SUMS` | Контрольні суми пакета |

Джерело істини в дереві Cursor також оновлено в  
`DAY 31/patches/web-manual-service/` (ті самі файли для Stage B).

## Тести

```text
python -m unittest "DAY 31\test_hmi_web_manual.py" "DAY 32\patches\hmi-failure\test_hmi_failure_scenarios.py"
```

## Скриншоти

```text
powershell -NoProfile -ExecutionPolicy Bypass -File "DAY 32\patches\hmi-failure\capture_screenshots.ps1"
```

Вивід: `Documents\UGV-Day32-secure-20261202\hmi-failure\screenshots\` (не в git).
