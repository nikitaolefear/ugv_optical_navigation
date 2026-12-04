# Контракт безпеки джерел керування (WEB / AUTO / RC)

Дата: 30.11.2026. Вимога власника: **ELRS не обов’язковий** для штатної експлуатації.

## Джерела (взаємовиключні)

| Джерело | Призначення | ELRS |
|---|---|---|
| **WEB** | Планшетний сервіс гальм / майбутнє керування | Не потрібен |
| **AUTO** | Автономні місії | Не потрібен |
| **RC** | Сервісний ручний перегін / обслуговування | Обов’язковий |

Перемикання джерела — **лише в безпечному стані**: DISARMED (або еквівалентний безпечний режим), гальма APPLY/HOLD, немає активного RELEASE/lease, немає руху під тягою. **Автоматичний failover** між джерелами заборонений.

`RC_OPTIONS` наразі залишається **34** (без змін у цьому пакеті).

---

## WEB (UGVB_SERVICE=2 / `VESC_ISOLATED_WEB_ONLY`)

**Готовність (BENCH_READY) вимагає:**
- Owner живий, свіжий heartbeat Pixhawk, HOLD/DISARMED як у чинному профілі
- Inhibit + STOP latch + GPIO17 front свіжий RELEASED
- `UGVB_SERVICE=2`, `UGVB_APPLY_ONLY=0`, кінцеві точки UGVB CH APPLY/RELEASE
- `RC_OPTIONS` з бітом ignore MAVLink RC overrides (біт 1) — захист від підміни RC по MAVLink
- Авторизований WEB-актор (HMI / IPC)

**Не вимагає:** присутності ELRS, `SYS_STATUS` RC_RECEIVER health/present, свіжості `RC_CHANNELS`, нейтралі CH3 з пульта, CH8, інтервалу RC 10 Гц.

**Failsafe / відкликання дозволу:**
- STOP (GPIO17)
- WEB APPLY / кінець сесії / втрата авторизації
- Втрата Owner / heartbeat / lease (350 мс) / сплив вікна RELEASE
- **Немає** автоматичного повторного RELEASE після відновлення зв’язку (один явне RELEASE на цикл)

---

## RC (UGVB_SERVICE=1 / CH8 або WEB+CH8 confirm)

**Готовність вимагає (збережено):**
- Усе з сервісного bench-профілю плюс
- Свіжий `RC_CHANNELS`, `SYS_STATUS` RC present/enabled/**health**
- Профіль RC (trim/DZ/map/CH8), нейтраль CH3, валідний CH8
- Верифікований інтервал RC (~10 Гц) у ізольованому циклі

**Failsafe:** втрата RC / receiver failsafe / CH8 leave RELEASE / STOP / Owner / lease → APPLY.

---

## AUTO (місії)

**Готовність (контракт; окремий патч місій — не цей brake-only diff):**
- Джерело = AUTO явно обране в безпечному стані (не fallback з WEB/RC)
- Owner зв’язок і policy inhibit за чинними правилами місії
- Актуальна / допущена місія (`mission_gate` / admission)
- Навігаційна цілісність (heartbeat ExternalNav / watchdog за чинним Stage-3 контрактом)
- Гальма не в сервісному RELEASE без окремого місійного протоколу

**Failsafe:** втрата Owner/навігації/допуску → безпечна зупинка (HOLD/DISARM/APPLY за чинними місійними правилами), **без** переходу на RC чи WEB.

**ArduPilot Rover 4.7.2:** відсутність ELRS залишає `in_rc_failsafe()` часто true (health RC=0). Це **не** повинно блокувати WEB/AUTO на рівні Owner після цього контракту. У ручному RC-режимі failsafe приймача лишається обов’язковим гейтом Owner. Параметри FC (`FS_*`, `RC_OPTIONS`) для штатного AUTO без пульта — окреме погодження; **зараз `RC_OPTIONS=34` не змінюємо**.

---

## Мінімальний код цього пакета

Лише гілка **WEB_ONLY** (`web_direct=True`): не вимагати RC snapshot / SYS RC bits / CH3 / RC interval.  
Гілки RC (`web_direct=False`) — без послаблення.  
AUTO — задокументовано; код місій не змінюється тут (оптика — Codex).
