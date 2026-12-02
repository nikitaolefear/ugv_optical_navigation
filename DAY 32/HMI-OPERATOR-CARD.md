# CURSOR | DAY 32 — КАРТКА ОПЕРАТОРА (WEB HMI)

Короткий алгоритм. **Не** обходити захист. **Не** автоматичний RELEASE / SET_MODE.

## Pixhawk disconnected

1. Перевірити HMI: `Pixhawk: DISCONNECTED`, Heartbeat STALE/UNKNOWN.  
2. RELEASE не натискати — очікувано заблокований.  
3. APPLY/STOP лишаються пріоритетними, якщо gateway ONLINE.  
4. Перевірити USB/живлення Pixhawk (окреме живлення — рішення оператора).  
5. Після reconnect дочекатися CONNECTED + FRESH; новий RELEASE лише явним натиском.

## Pi offline

1. Якщо `WEB gateway: OFFLINE` і немає відповіді — HMI **не** доводить Pi OFFLINE vs nginx/Wi-Fi (покаже Raspberry Pi: UNKNOWN).  
2. Перевірити локальну Wi-Fi планшета, потім nginx/Pi окремим каналом (не через вигадане поле HMI).  
3. Не кешувати й не «досилати» RELEASE після відновлення.

## Mode MANUAL замість HOLD

1. На HMI: `FC mode: MANUAL` (якщо поле є).  
2. Не перемикати режим з планшета.  
3. Трактувати як апаратну/FC подію (reboot / INITIAL_MODE) — BootGuard/Codex, не обхід.  
4. Рух і RELEASE лише за окремим допуском після стабільного HOLD.

## STOP latched

1. `STOP latch: ACTIVE` → RELEASE blocked до явного скидання за процедурою.  
2. APPLY доступний.  
3. Не знімати latch «для зручності».

## RELEASE blocked

1. Читати рядок причини на панелі (STOP_LATCH, TELEMETRY_STALE, Owner down, inhibit тощо).  
2. Усунути причину; не форсувати.  
3. Після відновлення — новий яний запит RELEASE, не відновлення старого lease.

## WEB HMI недоступний

1. Вважати керування з планшета відсутнім.  
2. Фізичний STOP / локальні процедури Owner за стендовим регламентом.  
3. Не імпровізувати CDN/інтернет-обхід — HMI має працювати з локальної мережі без зовнішнього інтернету.

## USB over-current повторився

1. Зупинити live-цикли.  
2. Зафіксувати час/журнал; не відкривати другий serial з Cursor.  
3. Живлення Pixhawk / USB — рішення оператора; не патчити BootGuard без нового дефекту.  
4. Повернення до стенду лише після апаратної стабілізації.

## Загальні правила

- PWM і «команда APPLY/RELEASE» ≠ фізичний стан гальм (без feedback = UNKNOWN).  
- Немає авто-RELEASE на Wi-Fi reconnect, pageshow, reload.  
- Немає офлайн-черги команд руху/RELEASE.

КІНЕЦЬ
