# CURSOR | DAY 32 — HMI failure patch SHA (Codex)

**Пакет:** `DAY 32/patches/hmi-failure/`  
**Автор git:** Mykyta Olefir `<nikita.olefear@gmail.com>`  
**Pi install:** ні (лише офлайн handoff)

## Ключові SHA256

| Файл | SHA256 |
|---|---|
| `payload/frontend/brakes.js` | `677542eb1c6ca4bba2e133a8aca4416f9864c1579e7242880616132cea5eeb6e` |
| `payload/hmi_web_manual.py` | `f8f15b8d2d49ca092d1b606a3d47da3c6e347b3066cfbb7957df269dae77b4e2` |

Повний список: `DAY 32/patches/hmi-failure/SHA256SUMS`.

## Інтеграція

Див. `DAY 32/patches/hmi-failure/INTEGRATION.md`.

## Регресії

```text
python -m unittest "DAY 31\test_hmi_web_manual.py" "DAY 32\patches\hmi-failure\test_hmi_failure_scenarios.py"
```

**23 OK** (локально, 2026-12-02).

КІНЕЦЬ
