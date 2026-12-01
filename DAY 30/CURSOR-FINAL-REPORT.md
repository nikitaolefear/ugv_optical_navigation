# CURSOR | DAY 30 — фінальний звіт

**Дата:** 2026-11-30  
**Гілка роботи:** `feature/ugv-day30-web-ready-fix`  
**Підтверджений фізичний PASS:** 19:56 Київ · коміт `91766b5`  
**Closeout пакет:** `e060d7c` (звіт/handoff/safe-state; автор Mykyta Olefir)  
**Tip гілок** `feature/ugv-day30-web-ready-fix` і `backup/ugv-day30-20261130-cursor`: див. GitHub HEAD (після closeout — коміти pin SHA)

Один фізичний PASS **не** є доказом загальної надійності гальм.

## Що реалізовано

- Ізольований сервіс гальм DAY 30 (`4e59f5a`): HOLD-only Owner, CH8/WEB арбітрація, lease **350 мс**.
- HTTPS HMI кнопки гальм (`e592452`) + RBAC `pixhawk.brakes`.
- Незалежний WEB-профіль (`web-direct` / `VESC_ISOLATED_WEB_ONLY`), без обов’язкового ELRS-health (`control-source-web`, `b3ac534`).
- Абсолютне вікно WEB RELEASE **15 с** (було 3 с) + запис **10 с** після APPLY.
- HMI disable-reasons / timing після 18:27; `brakes.js` strict-mode fix + `node --check` у інсталері.
- **HMI GO/СТАРТ banner** + серверний `BRAKE_TEST_GO_CLOSED` / `PHASE_INVALID` до GO; APPLY/STOP незалежні від GO (`67cd0e9`→`127c45b`→`5bda325`).
- Рекордер `web_no_elrs_physical_cycle.py`: phase file, PROFILE_LEAD 16 с, MIN_SETUP_REMAIN 20 с; не інжектує RELEASE.
- Інсталятори з backup/rollback для ключових патчів (web-ready, web-direct, 15s, fail-1805, timing-1827, brakes-js, go-banner).

## Проблеми виявлено та виправлено

| Проблема | Виправлення |
|---|---|
| Немає BENCH_READY / RC health без ELRS | `ready_blocker`, control-source-web, RC interval ~10 Гц |
| WEB RELEASE 3 с закоротке | вікно 15 с (Owner/HMI/Lua) |
| 18:05 RELEASE без PWM 2000 | fail-1805 Lua/HMI/recorder |
| 18:27 кнопки неактивні / setup згорає | HMI reasons + PROFILE_LEAD timing |
| Планшет SyntaxError у `brakes.js` | strict-fix + cache-bust + node --check |
| 19:21 RELEASE до GO | GO banner + Owner reject до СТАРТ |
| Stale `backend.sock` Address-in-use після restart | ручне clear sock + restart (автофікс — DAY 31) |

## Важливі коміти (хронологія DAY 30 WEB)

| SHA | Зміст |
|---|---|
| `4e59f5a` | isolate brake service / CH8↔WEB |
| `e592452` | HMI brake controls |
| `f7aa0f6` | RC interval restore |
| `52f9c1d` / `2153e95` | web-direct isolated WEB |
| `e6a2e04` / `33b6a05` | WEB BENCH_READY ready_blocker |
| `b3ac534` | control-source-web без ELRS health |
| `8cfc46e`→`acebeca` | WEB RELEASE 3→15 с |
| `9996bfa`→`ca747f4` | fail-1805 |
| `e4b6b28`→`bec38fb` | HMI/timing 1827 |
| `d2067b6`→`f48b428` | brakes.js strict-fix |
| `70454e4` / `767fb05` | фізичні 19:12 / 19:21 INCONCLUSIVE |
| `67cd0e9`→`127c45b`→`5bda325` | GO banner + harden + install |
| **`91766b5`** | **фізичний 19:56 PWM_PASS** |

Повний tip: див. `git log` на гілці; backup tip = той самий closeout SHA.

## Фізичні випробування (сьогодні)

| Час Київ | Результат | Примітка |
|---|---|---|
| ~13:10 | відкритий інцидент | непостійна відмова **правого** гальма — не закрито |
| 18:05 | INCONCLUSIVE | RELEASE без 2000 |
| 18:27 | INCONCLUSIVE | немає HMI RELEASE; setup expired |
| 19:12 | INCONCLUSIVE | оператор не тиснув RELEASE |
| 19:21 | INCONCLUSIVE | RELEASE до GO; abort рекордера |
| **19:56** | **PWM_PASS** | GO_CLOSED→СТАРТ→RELEASE→APPLY; SERVO 999→2000→999; оператор **підтвердив обидва гальма**; `91766b5` |

Параметри циклу 19:56: lease 350 мс · RELEASE ≤15 с · запис 10 с · setup_remaining на СТАРТ ≈20.9 с.

## Поточна робоча конфігурація

- Payload: `/var/lib/ugv-day30-4e59f5a/payload`
- Drop-in: `ugv-hmi.service.d/zzzz-day30-4e59f5a.conf` → `--brake-hold-only` (без isolated)
- HMI static: `/opt/ugv-disarm/package/auth/web_hmi/` · bust `day30-hmi-go-banner`
- Стан closeout: `working-safe-state-20261130.json` · drop-in копія `working-ugv-hmi-dropin-zzzz-day30-4e59f5a.conf`
- Pixhawk: DISARMED · custom_mode 4 · SERVO5/6 **999/999** · `UGVB_APPLY_ONLY` у HOLD
- RC_CHANNELS interval: runtime 100 ms після reconnect Owner (після reboot Pixhawk — перевірити знову)
- ELRS: фізично відключений (оператор)
- Великі journal логи: Windows `UGV-Day30/private-or-large/day30-20261130/` (не GitHub)

## Відомі невирішені проблеми

1. Непостійна відмова **правого гальма** (інцидент ~13:10) — PASS 19:56 не закриває.
2. Немає окремого доказу auto-APPLY на межі 15 с і failsafe втрати WEB/lease в цьому PASS.
3. Повторюваний stale `backend.sock` після restart Owner.
4. Допуск тяги / ARM / рух — **закриті**; умови — у handoff DAY 31.
5. Один PASS ≠ надійність обох механізмів і HMI-шляху.

## Порядок відновлення системи

1. Git: clone/`git fetch` → `backup/ugv-day30-20261130-cursor` або `feature/ugv-day30-web-ready-fix` @ closeout SHA.
2. На Pi: переконатись у HOLD-only drop-in, inhibit, DISARMED, 999/999, STOP.
3. За потреби re-install з відповідного `install-*.sh` (go-banner / brakes-js / …) з `--rollback` як safety.
4. Після restart Owner: якщо `Address already in use` — stop service, `rm` stale `backend.sock`, start (до автофіксу DAY 31).
5. Фізичний WEB лише після окремого часу/OK; скрипт `web_no_elrs_physical_cycle.py` prepare→cycle→restore.
6. Не публікувати паролі/токени; великі логи — лише Windows private + MANIFEST.

## Продовження

Див. `CURSOR-DAY31-HANDOVER.md`. Сьогодні більше фізичних тестів і нових функцій — **немає**.
