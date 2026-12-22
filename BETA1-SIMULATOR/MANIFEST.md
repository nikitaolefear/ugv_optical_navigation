# Manifest локальної DEMO-збірки Beta 1.0

Транспорт: DEMO. LIVE не підключався. Raspberry Pi не використовувався. Merge в `main` не виконувався.

| Компонент | Гілка | SHA | Стан |
|---|---|---|---|
| Backend CODEX LOCAL | `feature/ugv-beta1-hmi-backend` | `0846a153059889773b31cd35abc7e8f058725842` | опубліковано |
| Симулятор CURSOR №2 | `feature/ugv-beta1-local-simulator` | SHA гілки після push | цей пакет |
| Frontend CURSOR №1 | `feature/ugv-beta1-hmi-frontend` | ще немає опублікованого SHA | локальний каталог без публікації |

База worktree симулятора: `5fd57146e9ae58eacbe640b807a0be5de800cc5c`.

Контрольні суми файлів пакета: `SHA256SUMS`.

Запуск інтегрованого DEMO:

```powershell
cd C:\Users\user\UGV-Day30\beta1-local-simulator\BETA1-SIMULATOR
.\run_beta1_demo.ps1
```

Порти DEMO: Backend `5061`, консоль `5062`. Офіційний Backend CODEX LOCAL лишається на `5051`.

Повна звірка трьох SHA виконується після публікації Frontend.
