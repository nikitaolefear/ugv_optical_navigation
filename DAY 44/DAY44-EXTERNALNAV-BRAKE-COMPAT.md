# DAY44 — ExternalNav TX ↔ functional brake / SERVICE compatibility

Offline only. База: `76a12eb`. Гілка: `feature/ugv-day44-externalnav-brake-compat`.  
CODEX LOCAL / installer-rollback WIP / SERVICE enter|exit guards (CURSOR №2) **не чіпались**.

## 1. Чому WEB MANUAL / isolated блокував TX

`--isolated-brake-cycle` (у т.ч. `VESC_ISOLATED_WEB_MANUAL`) трактував `--externalnav-tx` як «navigation write» і відхиляв профіль:  
`Isolated brake cycle requires HOLD-only without mission or navigation writes`.

Це навмисний стендовий гейт для brake-only ізоляції без місій. Але штатний SERVICE MODE + Motor Test для RELEASE використовує саме `VESC_ISOLATED_WEB_MANUAL` (`WebManualBrakeLink`): звичайний `BrakeLink` під `--brake-hold-only` повертає `BRAKE_HOLD_ONLY` і не дає RELEASE. Тому VisOdom TX і SERVICE/MT історично не зводились в один argv.

## 2. Штатний шлях VisOdom healthy під SERVICE MODE + Motor Test

**Не** окрема архітектура. Той самий Owner, явна заміна observe-only → TX на WEB MANUAL isolated:

```text
--brake-hold-only --observe-brake-pwm --functional-brake-boot-id <boot>
--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL --externalnav-tx
```

Далі чинний SERVICE API (enter → RELEASE/KEEP → Motor Test → APPLY/exit). Enter/exit guards **не змінювались** у цій гілці.

Альтернатива без isolated (`HOLD-only + --externalnav-tx`) дає VisOdom TX, але **не** відкриває WEB MANUAL RELEASE (`BRAKE_HOLD_ONLY`) — для SERVICE/MT не є штатним шляхом гальм.

## 3. Мінімальне виправлення (зроблено)

Лише `parse_args` у чинному Owner:

1. `--externalnav-tx` дозволений з `--brake-hold-only` + functional brake **без** isolated (як раніше в цій гілці).
2. **Нове:** TX також дозволений з `VESC_ISOLATED_WEB_MANUAL` (SERVICE/WEB MANUAL).
3. Інші isolated (`OPERATOR_PRESENT` / `WEB_CONFIRM` / `WEB_ONLY`) лишаються TX-off.
4. Mission / nav-bench / nav-mission / watchdog / Web ARM — як і раніше заборонені на isolated.
5. VisOdom pre-arm, failsafe, VESC, SERVICE enter/exit — не змінювались.

Файли:

- `DAY 43/drive_setup/candidate/live_hold_runner.py`
- `DAY 43/drive_setup/candidate/owner/stop_latch_test/hold_runner.py`

## 4. Що лишається для автономного руху пізніше

- Свіжа optical pose / alignment (фізика маркера; TX лише відкриває канал).
- Traction readiness поза SERVICE/MT (STOP latch, cutoff, ARM admission — окремі допуски).
- Mission / planar nav TX / navigation watchdog — окремі профілі; тут не відкривались.
- Live install і фізичне приймання VisOdom під SERVICE — поза offline.

## 5. Тести

```text
python -m unittest "DAY 44.test_externalnav_brake_compat" -v
```

Покриває: HOLD-only+TX; WEB MANUAL+TX; інші isolated+TX reject; Web ARM reject; observe baselines.

## 6. Підтвердження меж

| Обмеження | Статус |
|-----------|--------|
| VisOdom pre-arm не ослаблено | так |
| Failsafe не послаблено | так |
| Захисти / STOP не обійдені | так |
| VESC не змінювався | так |
| Нової архітектури немає | так |
| SERVICE enter/exit не редагувались | так |
| Live ні | так |

## 7. Git

- Branch: `feature/ugv-day44-externalnav-brake-compat`
- Base: `76a12eb64145a4a88e864a11823c060c2fdc10e5`
- Prior tip: `f00e86aac4f20ab350dd7abdd1acaf007c11e1c6`
- Content (WEB MANUAL TX gates + tests + docs): `85c9a19dac4c64b3a10fe605364d674ebaf01e74`
- Verified tip before this confirmation: `38469c1eba801ea05bcbda5a3fc0481a6051f35d`

## 8. Інтеграція з прийнятим SERVICE MODE

Див. `DAY 44/DAY44-EXTERNALNAV-SERVICE-INTEGRATION.md`. Кандидат перебазовано
на прийнятий live `hold_runner` `1ad54b61…` / SERVICE `88a631f…`, зі
збереженим enter-guard і `current-hold-only`, плюс гейти WEB MANUAL TX.
