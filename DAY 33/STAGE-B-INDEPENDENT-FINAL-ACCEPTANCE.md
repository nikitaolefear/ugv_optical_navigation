# CURSOR | DAY 33 — ОСТАТОЧНЕ НЕЗАЛЕЖНЕ ПРИЙМАННЯ STAGE B

**Дата:** 2026-12-03  
**Спостерігач:** Cursor  
**Worktree:** `C:\Users\user\UGV-Day30\wt-day33-stageb-249511d` (detached)  
**Перевірений SHA Codex (зафіксовано):** `249511d88b150af8650e20d0f2d43be730adb648`  
**Гілка Codex:** `codex/day33-stage-b-integration` (не змінювалась)  
**База Cursor feature:** `d1f7bc071a19a519d7dc9b5a10da90b64fe1d586`

---

## 1. Звірка версій

| Питання | Відповідь |
|---|---|
| Зв’язок `25f20d6` → `249511d` | `249511d` = прямий нащадок (`Publish final Stage B candidate manifest…`); ancestor OK |
| Що перевірялось раніше | `25f20d6` — логіка HMI+BootGuard; **BLOCKED** через `DAY 32/STAGE-B-SHA256SUMS` |
| Фінальний payload на `249511d` | Так: `DAY 33/SHA256SUMS` (33) + `FILE-MANIFEST.json` + `STAGE-B-FINAL-PACKAGE.md` |
| Причина попереднього mismatch | **Застарілий шлях:** `DAY 32/STAGE-B-SHA256SUMS` лишає candidate `brakes.js=7f7bd724…`. Авторитетний еталон фіналу — **`DAY 33/SHA256SUMS`** з `brakes.js=454ce596…` |
| Рухомий tip | Ні; прийнято лише зафіксований `249511d` |

**Блок версій:** **PASS**

---

## 2. Цілісність (незалежно)

| # | Перевірка | Статус |
|---|---|---|
| 1 | SHA256 payload sources ↔ `DAY 33/SHA256SUMS` (brakes, BootGuard, owner_bridge, control_authority, web_manual_link, Lua, recovery, acceptance) | **PASS** (0 mismatches) |
| 2 | `DAY 33/SHA256SUMS` | **PASS** · **33** записи |
| 3 | `FILE-MANIFEST.json` candidate hashes = SUMS | **PASS** · 9 original + 9 candidate |
| 4 | Пропуски/зайві в звірених source keys | **PASS** |
| 5 | source → published candidate (payload paths) | **PASS** |
| 6 | Старий HMI `7f7bd724` не в фінальному DAY 33 SUMS | **PASS**; legacy DAY 32 SUMS **stale** (не використовувати) |
| 7 | FC BootGuard `f6630fcb…` | **PASS** |
| 8 | Owner integration files (bridge/link/authority) | **PASS** (хеші) |
| 9 | Lua (`ugv_brake`, `web_manual_command`, `rc_arbiter`) | **PASS** (хеші) |
| 10 | Відтворюваність `bundle.py stage` на цій машині | **UNKNOWN** — немає Pi baseline tree (`Baseline mismatch: pixhawk_telemetry.py`); Codex staging заявлене, Cursor повний stage не повторив |

Кількість незалежно звірених source↔SUMS файлів: **11** (+ `rc_arbiter.lua` окремо = match `21aec458…`).  
Cursor archive copy `DAY 32/patches/hmi-failure/.../brakes.js` = `677542eb…` (вхідний пакет; інтегрований JS = `454ce596…` — очікувано).

**Блок цілісності:** **PASS** (з обмеженням UNKNOWN на повний `stage` без baseline)

---

## 3. Функціональна верифікація

| Тема | Доказ | Статус |
|---|---|---|
| FC reboot safety | `test_fc_boot_guard` + `test_permission_invalidation` **20 OK** @ 249511d | **PASS** |
| HMI failure safety | markers `day32-hmi-failure`/pollSeq/STOP/physical UNKNOWN; HMI tests **23 OK** | **PASS** |
| ControlSession.invalidate / serial | permission invalidation **6/6** (входять у 20) | **PASS** |
| Same-PID reboot ≠ reuse RELEASE | `test_fc_reboot_invalidates_release_lease…`, `test_stale_permit_cannot_survive_serial_bump` | **PASS** |
| WEB lease / no auto after reboot | `test_after_reboot_no_auto_release_traction_mission_tx` | **PASS** |
| HMI stale / reconnect / pageshow / online | у JS + prior DAY 32 scenarios у 23 OK | **PASS** |
| STOP/APPLY priority | invalidate → brake_command APPLY; HMI APPLY path | **PASS** |
| APPLY-only / RC / ExternalNav observe | успадковано комплектом; повний staged Owner mock | **UNKNOWN** на цій машині (`test_stage_b_hmi_reboot` / `test_stage_b_reboot` потребують baseline stage) |

Критичні regression на фінальному SHA (виконано Cursor): **20 + 23 = 43 OK** (+ install interrupt **9 OK** нижче).

**Блок функцій:** **PASS** (E2E staged Owner/JS Node — UNKNOWN тут)

---

## 4. Install/rollback

| Перевірка | Статус |
|---|---|
| Аварійні 9/9 (`DAY 33/test_install_interruption.py`) не порушені | **PASS** |
| Fail-closed SHA / no auto-resume / no auto control / BLOCKED\|RECOVERY REQUIRED | **PASS** (mock) |
| Цілісність install/rollback manifest у фінальному SUMS/FILE-MANIFEST | **PASS** |
| Повний `test_bundle.py` round-trip на Pi copies | **UNKNOWN** (немає live baseline на Windows) |

**Обмеження mock:** не доводить фізичні гальма, live Owner start, чи atomic FS на Pi.

**Блок install/rollback:** **PASS** (offline interrupt model) / **UNKNOWN** (live bundle copies)

---

## 5. Два статуси

### SOFTWARE PACKAGE: **READY**

Зафіксована версія для pin: **`249511d88b150af8650e20d0f2d43be730adb648`**.  
Оператор/Codex install pin: звіряти **`DAY 33/SHA256SUMS`** + **`FILE-MANIFEST.json`**, не `DAY 32/STAGE-B-SHA256SUMS`.

### LIVE INSTALLATION: **BLOCKED**

- Апаратний USB over-current OPEN; схема живлення Pixhawk через USB Pi.  
- Немає актуальних допусків / фізичних readback / 5-хв / HOLD / nginx за послідовністю.  
- Програмний READY **не** є дозволом на встановлення.

---

## 6. Рекомендація фіксації версії

1. Фіксувати remote `codex/day33-stage-b-integration` @ **`249511d`**.  
2. Перед live: `sha256sum -c --strict` у staged комплекту проти `DAY 33/SHA256SUMS`.  
3. Codex: позначити `DAY 32/STAGE-B-SHA256SUMS` як superseded (щоб уникнути повтору mismatch).  
4. Повний `bundle stage` + `test_stage_b_hmi_reboot.py` — на машині з baseline copies перед install.

КІНЕЦЬ
