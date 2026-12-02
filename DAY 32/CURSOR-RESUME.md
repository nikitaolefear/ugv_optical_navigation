# CURSOR | DAY 32 — RESUME

| Поле | Значення |
|---|---|
| WD | `C:\Users\user\UGV-Day30\wt` |
| Гілка | `feature/ugv-day32-fc-reboot-safety` |
| Secure | `C:\Users\user\Documents\UGV-Day32-secure-20261202` |
| HMI package | `DAY 32/patches/hmi-failure/` |
| BootGuard package | `DAY 32/patches/fc-reboot-safety/` (не чіпати без дефекту) |

## Не повторювати

- Повний BootGuard review  
- Optical 2 m readiness аналіз  

## Наступні дії (оператор / Codex)

1. Апаратна стабілізація USB / окреме живлення Pixhawk.  
2. Codex: інтеграція HMI failure patch за INTEGRATION.md (без live POST з Cursor).  
3. Після live: фізичне підтвердження STOP/APPLY зі списку UNKNOWN у acceptance.

## Обмеження Cursor

Pi read-only; без serial, recorder, Owner restart, nginx/TLS, Pixhawk params, RELEASE/ARM/тяга, ExternalNav TX.

КІНЕЦЬ RESUME
