# DAY 41 — SD LUA INVENTORY OPERATOR RUNBOOK

Коротка процедура для Windows. Фізичні кроки в цьому завданні не запускалися.

Мета: один offline read SD-карти закриває повний Lua inventory на карті. MAVFTP ListDirectory для цього більше не використовується.

Очікувані файли:

| Шлях на SD | SHA256 | Байти |
|---|---|---|
| `APM\scripts\ugv_brake.lua` | `e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7` | 14370 |
| `APM\scripts\modules\rc_arbiter.lua` | `21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946` | 2308 |
| `APM\scripts\modules\web_manual_command.lua` | `727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d` | 892 |

Скрипт: `DAY 41/sd_lua_inventory.ps1`. Результати пишуться лише в `Documents\UGV-Day41-secure-20261212\sd-lua-inventory\`.

## Обладнання

Обов'язково:

1. Апаратний USB write-blocker для SD, або картридер, чий write-protect Windows реально бачить як read-only.
2. Картридер.
3. Windows ПК.
4. Фіксація ровера, ізоляція C/D, обидва гальма затиснуті, незалежний STOP у зоні досяжності.

Звичайне підключення SD до Windows дає запис. Перемикач LOCK на карті часто ігнорується картридером. `Set-Disk -IsReadOnly` сам по собі не є захистом. Якщо після апаратного захисту `Get-Disk` показує `IsReadOnly = False`, зупинитися.

## Допуск

Усі пункти явні, до кроку 1:

- `sd-lua-inventory-admitted`
- `owner-down-admitted`
- `traction-isolated`
- `platform-fixed`
- `independent-stop-reachable`
- `brakes-physically-clamped`
- апаратний write-block наявний

Не ARM. Не PARAM_SET. Не MAVFTP write. Не рух. Не RELEASE.

## Процедура

1. Підтвердити HOLD/DISARMED уже допущеним read-only шляхом. Гальма лишаються затиснутими.
2. Зупинити Owner штатним exclusive-window шляхом (`DAY 39/readback/exclusive_readback.py`). Serial ніхто не тримає. Автоматичний restart Owner до повернення карти заборонений.
3. Знеструмити Pixhawk повністю: основне живлення, USB до Pi або ПК, будь-яке інше джерело. Pixhawk 6C може лишатися живим від USB після зняття основного живлення. Дочекатися згасання світлодіодів.
4. Перевірити відсутність живлення: немає LED, немає USB-пристрою Pixhawk, карта більше не монтується FC. Карту з живого Pixhawk не виймати.
5. Вийняти SD. Ровер лишається зафіксованим, C/D ізольовані, STOP доступний.
6. Вставити карту в картридер через апаратний write-block. Підключити до Windows. Відмовитися від format, scan-and-fix, `chkdsk /f`.
7. Перевірити read-only до будь-якого читання inventory:

```powershell
Get-Disk | Format-Table Number, FriendlyName, BusType, IsReadOnly, IsOffline
Get-Partition -DriveLetter E
```

`IsReadOnly` має бути `True`. Інакше STOP. Карту не відкривати в Explorer для копіювання.

8. Запустити inventory. Підставити літеру диска:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "DAY 41\sd_lua_inventory.ps1" -SdRoot "E:\"
```

Скрипт сам відмовляється працювати, якщо диск не read-only, і пише лише на Windows.

9. PASS лише якщо `verdict.txt` містить `SD LUA INVENTORY PASS` і:

- у `APM\scripts` рівно один autoload `.lua`: `ugv_brake.lua`;
- у `APM\scripts\modules` рівно `rc_arbiter.lua` і `web_manual_command.lua`, без інших `.lua`, включно з вкладеними;
- три SHA256 і розміри збігаються з таблицею вище;
- довгі імена (довжина ≥ 226) і приховані імена записані в `inventory.json`.

Приховане ім'я, що починається з `.`, firmware не autoload. Його все одно записати. Зайвий autoload `.lua`, зайвий module `.lua`, розбіжність hash, нечитабельна карта або будь-який запис на карту = FAIL.

10. Безпечно витягти карту: `Eject` у Windows, потім вийняти з ридера.
11. Повернути карту в знеструмлений Pixhawk. Перевірити посадку карти.
12. Повернути живлення Pixhawk і USB. Дочекатися application Pixhawk. Відновити Owner штатним restore. Підтвердити один serial owner, HOLD/DISARMED, свіжий heartbeat, PWM 999/999, STOP, inhibit, C/D ізоляція, гальма затиснуті.

## Після boot

Попередні PASS не переносяться:

- 5MIN USB 212/212, evidence `15d60c33a0ad49836912a717909e9fa0c51c7ed477bd8083072e7165ce052b52`
- 35MIN HOLD 1051/1051, 2100.230 s, evidence `c7e4ed7e188f61a96f755e53dae6893a2fe75c493e30d1d26c446b9abaa91b2d`

Вони чинні лише для boot `bb644826-93ac-4107-9403-bb0d58db7583`. Після power cycle FC потрібні нові вікна.

Окремо допустити:

1. Listed-identity readback `DAY 41/full_fc_readback.py`. Journal має містити `LISTED_LUA_IDENTITY_PASS` і `EXECUTABLE_LUA_INVENTORY_UNPROVABLE`. Listed identity не замінює SD inventory.
2. Нове 5MIN USB вікно на новому boot.
3. Нове 35MIN HOLD вікно після нового 5MIN PASS.

SD inventory доводить склад Lua на карті. Active runtime profile лишається окремим вікном.

## STOP

Зупинитися при живленні на Pixhawk, сумніві в write-block, `IsReadOnly = False`, запиті format, зайвому `.lua`, hash mismatch, втраті фіксації, ізоляції або STOP.
