# DAY44 — FIRST MOTION install (UGVTRACTN1)

Базовий коміт: `ac0664a`

## Рішення

- Dual Motor Test / `patch_service_dual_mt.py` — **не встановлювати**
- Штатне одночасне керування: **UGVTRACTN1** → `set_steering_and_throttle(0, duty≤0.02)`
- Автономний duty **0.02** і VESC — без змін

## Узгодження з чинним стеком

| Шар | Статус після install |
| --- | --- |
| Owner `hold_runner` | `--first-motion-traction` + існуючий пакет `/var/lib/ugv-day42-first-motion` |
| STOP cutoff | лишається попереду тяги; `auto_resume=false` |
| inhibit | обов’язковий |
| `--brake-hold-only` | збережено → milliduty **0** |
| `VESC_ISOLATED_WEB_MANUAL` | збережено |
| ExternalNav TX | збережено (`--externalnav-tx`) |
| SERVICE MODE | enter/exit / MT соло без змін |
| Lua duty | **0.02** |

Модулі пакета на live вже були (SHA збігаються з `DAY 42/first-motion/`). Новий крок — лише unit drop-in + restart.

## Встановлення

Скрипт: `evidence/install_first_motion_live.py`

```bash
# без руху
python3 install_first_motion_live.py --prepare-only

# після фізичної ізоляції + операторського допуску
python3 install_first_motion_live.py \
  --physical-isolation-confirmed --operator-admit --install-admit
```

Drop-in: `/etc/systemd/system/ugv-hmi.service.d/zzzzzz-day44-first-motion.conf`

## Захищений стан після install

Очікування (і критерій PASS):

- `ugv-hmi` active
- ExecStart містить `--first-motion-traction`, `--externalnav-tx`, `--brake-hold-only`
- STOP latch, SERVICE off, MT inactive, inhibit
- APPLY 999/999 (якщо телеметрія свіжа)
- motion **BLOCKED_HOLD_ONLY**, milliduty 0, без auto-resume

Журнал: `evidence/day44-first-motion-install.json`, `evidence/day44-fm-protected-acceptance.json`

## Далі (окремі допуски)

1. Підключення двигунів / hung skid simultaneous (`run_skid_hung_acceptance.py`)
2. Динамічний STOP під час обертання
3. Короткий прямолінійний виїзд без вантажу (duty≤0.02, RPM mismatch лише фіксувати)
