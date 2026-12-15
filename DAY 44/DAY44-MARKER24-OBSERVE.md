# DAY44 — observe-only відновлення ExternalNav на ArUco ID 24

Оператор: маркер ID 24 на ~2 м від ровера. Режим: **observe-only**.  
TX / ARM / RELEASE / Motor Test не виконувались. Карту і калібрування не змінювали.

## Результати перевірок

| Перевірка | Статус | Доказ |
| --- | --- | --- |
| Розпізнавання ID 24 камерою | **PASS** | 20/20 зразків `marker=24`, `source_marker=24`, `reason=VALID_POSE` |
| Маркер у чинній карті | **PASS** | `marker_map.json`: ID 24 → x=5.0, y=-0.00822, z=0.0, yaw=-90.756° (floor) |
| Свіжість оптичного потоку | **PASS** | `pose_age_s` mean ≈ 0.050 с (max 0.066 с) |
| Стабільність оптичного потоку | **PASS** | `finite_pose_count` зростає; range stdev ≈ 0.0008 м |
| Body X/Y/Z + Yaw для Pixhawk | **НЕ ГОТОВО** | У snapshot немає NED body pose; лише camera-frame optical |
| Alignment для поточного boot | **FAIL** | `RECORD_BOOT_MISMATCH` |
| Готовність до TX у Pixhawk | **НЕ ГОТОВО** | `tx_enabled=false`, `sent=0`; alignment не verified |

## Карта (без змін)

Файл: `/var/lib/ugv-day30-4e59f5a/payload/optical/marker_map.json`  
SHA256: `b1a0707d53614c83869e4adffd5ab0d82a9a593969cc1fd606c4b0fabe49039d`  
Збігається з записом alignment.

## Оптична поза (camera frame)

Геометрія Owner: `LEGACY_PLANAR_Z0_YAW_ONLY`.

За 20 зразків (лише observe):

- Optical Z (глибина камери) ≈ **3.01 м** (min 3.009 … max 3.012)
- Оператор заявив **~2 м** фізичної відстані — розбіжність зафіксована; карту/калібрування не чіпали
- Optical X/Y ≈ 0.024 / -0.134 м (стабільно)

Це **не** ще NED X/Y/Yaw для VISION_POSITION_ESTIMATE. Wire-pose з’являється лише після
verified alignment + окремого TX-профілю.

## Alignment

| Поле | Значення |
| --- | --- |
| Поточний boot | `70186241-b128-4f9c-8ef1-1a6e9358c987` |
| boot у `/etc/ugv-externalnav/alignment-verified.json` | `e3cecdcb-da04-4a6f-9abf-7b9a21c9ed98` |
| Причина | `RECORD_BOOT_MISMATCH` |
| SHA карти / камери / rover_config / pose_transform_2d | **усі збігаються** з записом |

Тобто активи валідні; потрібне лише **підтвердження alignment на поточний boot**
(без зміни карти чи калібрування), окремим допуском.

## Висновок

1. ID 24 камера бачить стабільно і він є в карті — оптичний observe **здоровий**.
2. До передачі в Pixhawk ExternalNav **ще не готовий**: немає verified alignment на цей boot,
   тому немає підтвердженої body X/Y/Yaw готовності до TX.
3. TX лишається **BLOCKED** до окремого допуску.

## Запит допуску

Потрібен окремий допуск на **перепідтвердження alignment** для boot
`70186241-b128-4f9c-8ef1-1a6e9358c987` (оновлення лише `boot_id` у root-protected
`alignment-verified.json`, карта і калібрування без змін), з повторною observe-перевіркою
body/NED готовності.

Після успішного alignment — окремий допуск на ExternalNav TX під
`VESC_ISOLATED_WEB_MANUAL`.

## Докази Windows

- `DAY 44/evidence/marker24-observe.json`
- `DAY 44/evidence/optical-hash-check.txt`

## GitHub SHA

`b608e7f6febd6f082fef006096e393c2542be5f1`
