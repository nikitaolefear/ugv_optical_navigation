# DAY44 — інтеграція ExternalNav TX і прийнятого SERVICE MODE

Offline only. Live-оновлення, ExternalNav TX, ARM, RELEASE і Motor Test
**не виконувались**.

## Бази

| Джерело | SHA |
| --- | --- |
| Прийнятий live SERVICE MODE | `88a631f6f4460434dee53af704f424640d96640f` |
| Прийнятий `hold_runner.py` (до інтеграції) | `1ad54b612871e25517fee81312b88a3315f7724b637a7de724daf056cc1e41f7` |
| Offline ExternalNav (CURSOR №1) | `fdfa879b19c7d36810d76a733d1e7b4379c67204` |

Гілка: `feature/ugv-day44-externalnav-brake-compat`

## Що зроблено

1. Кандидат побудовано **від прийнятого** SERVICE `hold_runner`, а не від
   старої ExternalNav-копії (у тій версії не було enter-guard і
   `current-hold-only`).
2. Додано лише гейти parse_args з ExternalNav:
   - TX дозволений з HOLD-only + functional brake;
   - TX дозволений з `VESC_ISOLATED_WEB_MANUAL`;
   - інші isolated лишаються TX-off;
   - Web ARM як і раніше заборонений.
3. Збережено:
   - SERVICE enter guard
     (`isolated_brake_cycle != VESC_ISOLATED_WEB_MANUAL` → 403);
   - автоматичний HOLD-only після reboot (`current-hold-only`, TX
     заборонений);
   - STOP / inhibit / VisOdom pre-arm / failsafe без змін коду.
4. Обидва кандидати ідентичні:
   - `DAY 43/drive_setup/candidate/live_hold_runner.py`
   - `DAY 43/drive_setup/candidate/owner/stop_latch_test/hold_runner.py`
5. Інтегрований SHA256:
   `fd2a6215b8c037c160b0df024882b18e957b29459a1f97a33826488912b9bc15`

## Тести

```text
python -m unittest "DAY 44.test_externalnav_brake_compat" -v
```

10/10 PASS (HOLD+TX, WEB MANUAL+TX, інші isolated reject, auto HOLD-only
відхиляє TX, enter-guard збережений, twins identical).

## Встановлення (підготовлено, live не запускався)

```text
python "DAY 44/install_externalnav_service_integration.py" stage-offline --target-root <offline-root>
```

Після окремого допуску на Pi:

```text
sudo python "DAY 44/install_externalnav_service_integration.py" install --i-have-live-admission
# контрольований restart Owner
# rollback:
sudo python "DAY 44/install_externalnav_service_integration.py" rollback --backup-root <backup> --i-have-live-admission
```

Installer відмовляє без `--i-have-live-admission`. Не змінює Lua / VESC /
ExternalNav modules. Не вмикає TX у drop-in.

## Штатний профіль після live-допуску (ще не застосовано)

Автоматичний reboot профіль лишається HOLD-only observe:

```text
--brake-hold-only --observe-brake-pwm --externalnav-observe-only
--functional-brake-boot-id current-hold-only
```

Окреме WEB MANUAL вікно для здорового VisOdom під SERVICE:

```text
--brake-hold-only --observe-brake-pwm --functional-brake-boot-id <boot>
--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL --externalnav-tx
```

## Запит допуску

Потрібен окремий допуск оператора на:

1. Live-встановлення інтегрованого `hold_runner.py`
   (`fd2a6215…`) з backup/rollback.
2. Контрольований restart Owner і перевірку HOLD-only.
3. Подальше окреме відновлення здорового VisOdom (TX) під
   `VESC_ISOLATED_WEB_MANUAL` — **не** в цьому пакеті без нового допуску.

До отримання допуску: live-оновлення / ExternalNav TX / ARM / RELEASE /
Motor Test — **BLOCKED**.

## GitHub SHA

`7818030bee43f92f7c90130a02b5681746de698a`
