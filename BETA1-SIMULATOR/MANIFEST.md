# Manifest локальної DEMO-збірки Beta 1.0

Транспорт: DEMO. LIVE не підключався. Raspberry Pi не використовувався. Merge в `main` не виконувався.

| Компонент | Гілка | SHA | Стан |
|---|---|---|---|
| Backend CODEX LOCAL | `feature/ugv-beta1-hmi-backend` | `0846a153059889773b31cd35abc7e8f058725842` | опубліковано |
| Frontend CURSOR №1 | `feature/ugv-beta1-hmi-frontend` | `a255213ed4e83ed31ead5b30a1a12574d04f2ebf` | опубліковано |
| Симулятор CURSOR №2 | `feature/ugv-beta1-local-simulator` | SHA гілки після push | цей пакет |

База worktree симулятора: `5fd57146e9ae58eacbe640b807a0be5de800cc5c`.

Контрольні суми файлів пакета: `SHA256SUMS`.

Запуск інтегрованого DEMO:

```powershell
cd C:\Users\user\UGV-Day30\beta1-local-simulator\BETA1-SIMULATOR
.\run_beta1_demo.ps1
```

Порти DEMO: Backend `5051`, Frontend `8765`, консоль `5062`.
