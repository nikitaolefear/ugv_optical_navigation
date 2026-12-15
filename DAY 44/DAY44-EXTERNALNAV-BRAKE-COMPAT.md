# DAY44 — ExternalNav TX ↔ functional brake compatibility

Offline only. База: `76a12eb` (`feature/ugv-day43-vesc-commissioning` tip).  
Гілка: `feature/ugv-day44-externalnav-brake-compat`. CODEX LOCAL / installer-rollback WIP не чіпались.

## 1. Конкретна причина несумісності

Чинний Owner **жорстко відхиляє** одночасний запуск `--externalnav-tx` і функціонального brake-профілю на рівні `parse_args`, ще до runtime.

Ланцюг:

1. Штатний HOLD / SERVICE / WEB MANUAL launcher завжди ставить  
   `--functional-brake-boot-id` + `--brake-hold-only` + `--externalnav-observe-only`  
   (`DAY 42/owner_candidate/start_hold_only.py`, `DAY 41/start_web_manual.py`, DAY43 drop-in).
2. `--brake-hold-only` **вимагав** саме `--externalnav-observe-only` (не TX).
3. `--externalnav-observe-only` і `--externalnav-tx` — `argparse` mutually exclusive group.
4. Окремий гейт:  
   `if functional_brake_boot_id and (web_arm_boot_id or externalnav_tx): parser.error('Functional brake bench excludes Web ARM and ExternalNav TX')`.
5. `--isolated-brake-cycle` (у т.ч. `VESC_ISOLATED_WEB_MANUAL`) додатково забороняє `externalnav_tx`.

Наслідок для штатної згоди оптики + приводів + гальм:

- механічні гальма / SERVICE MODE потребують functional brake HOLD-only;
- VisOdom на FC потребує потік ExternalNav (`tx_enabled=true`);
- у старому профілі TX вимкнений → `VisOdom not healthy` при активних гальмах (див. `DAY 44/RC-VISODOM-READINESS.md` на `feature/ugv-day44-startup`).

Це **не** обхід failsafe і **не** відсутність VisOdom pre-arm у коді — це cmdline mutual exclusion у Owner.

## 2. Докази з коду (до fix)

| Місце | Умова |
|-------|--------|
| `DAY 43/drive_setup/candidate/live_hold_runner.py` `parse_args` | `functional_brake_boot_id` ∧ `externalnav_tx` → error |
| той самий | `brake_hold_only` ⇒ `externalnav_observe_only` |
| `DAY 43/.../owner/stop_latch_test/hold_runner.py` | ті самі гейти |
| `DAY 42/owner_candidate/start_hold_only.py` | hardcode observe-only + functional brake |
| `DAY 41/start_web_manual.py` / DAY43 WEB MANUAL drop-in | observe-only + isolated cycle (TX заборонено) |

Isolated WEB MANUAL **залишається** TX-off навмисно (стенд без navigation writes).

## 3. Мінімальне виправлення (зроблено offline)

Без нової архітектури. Змінено лише гейти сумісності в чинному Owner:

1. Web ARM і далі виключений із functional brake.
2. `--externalnav-tx` дозволений **лише** з `--brake-hold-only` + `--functional-brake-boot-id` і **без** `--isolated-brake-cycle`.
3. `--brake-hold-only` приймає ExternalNav **observe-only або TX**.
4. Isolated brake cycle / WEB MANUAL bench — без змін (TX як і раніше відхиляється).
5. VisOdom pre-arm checks, failsafe heartbeat / apply-restore — **не змінювались**.
6. Default launcher `start_hold_only.py` лишається observe-only (безпечний baseline). Координований профіль — явна заміна прапорця:

```text
... --brake-hold-only --observe-brake-pwm --functional-brake-boot-id <boot> --externalnav-tx
```

(замість `--externalnav-observe-only`; без `--isolated-brake-cycle`).

Файли:

- `DAY 43/drive_setup/candidate/live_hold_runner.py`
- `DAY 43/drive_setup/candidate/owner/stop_latch_test/hold_runner.py`

## 4. Тести

```text
python -m unittest "DAY 44.test_externalnav_brake_compat" -v
```

Покриває: observe baseline OK; HOLD-only+TX OK; Web ARM reject; isolated+TX reject; TX без HOLD-only reject.

## 5. Підтвердження меж

| Обмеження | Статус |
|-----------|--------|
| VisOdom pre-arm не ослаблено | так (код checks не чіпався; TX лише дозволяє потік) |
| Failsafe не обійдено | так |
| Нової архітектури немає | так (лише parse_args gates) |
| Live / install / CODEX WIP | ні |
| Isolated WEB MANUAL лишається TX-off | так |

## 6. Git

- Branch: `feature/ugv-day44-externalnav-brake-compat`
- Base: `76a12eb64145a4a88e864a11823c060c2fdc10e5`
- Content (fix + docs body): `f03e78c0b12e7ace5a24f097f827f0febc52fd64`
- Verified tip before this confirmation: `6727293e769a737c6f54331b3262a657e170a834`
