# DAY44 — перепідтвердження ExternalNav alignment (ID 24)

База: `e2c28194c9b162f893b16c5f2fa4a9c529360c48`  
Режим: observe-only. Карту і калібрування не змінювали. TX / ARM / RELEASE /
Motor Test не виконувались. VESC не змінювали.

## 1. Чому 2 м ≠ 3.01 м

| Величина | Середнє | Точка відліку |
| --- | --- | --- |
| Optical range | **3.009 м** | PnP `‖tvec‖`: центр камери → центр маркера в `C_OPTICAL` (RIGHT_DOWN_FORWARD) |
| Rover XY → marker | **2.228 м** | Горизонталь map/world між body XY і маркером 24 |
| Rover front → marker | **1.629 м** | Body + `rover_front_offset` (0.600 м) → marker XY |
| Заява оператора | ~2 м | Ручна оцінка stand-off |

**Висновок:** 3.01 м — оптична глибина по осі камери, не дистанція бампера.
Порівнювана величина — front-to-marker ≈ **1.63 м** (близько до ~2 м з
урахуванням ручної оцінки). Карту/калібрування через цю різницю **не** міняли.

## 2. Body-frame X/Y/Z / Yaw

Отримано тим самим ланцюгом, що Owner optical worker
(`T_Coptical_M` → world camera → `camera_to_rover_pose` → FLU→FRD):

| Вісь | Mean | Stdev |
| --- | ---: | ---: |
| X (FRD, м) | 2.774 | 0.0017 |
| Y (FRD, м) | -0.098 | 0.0014 |
| Z (FRD, м) | 0.000 | 0 (LEGACY_PLANAR_Z0) |
| Yaw (deg) | 5.730 | 0.045 |

15/15 зразків стабільні. `geometry_ok_for_alignment: true`.

## 3. Перепідтвердження alignment на поточний boot

| Поле | Значення |
| --- | --- |
| Було | `RECORD_BOOT_MISMATCH` (boot `e3cecdcb-…`) |
| Стало | `VERIFIED` (boot `70186241-b128-4f9c-8ef1-1a6e9358c987`) |
| SHA карти/камери/rover_config/pose_transform | без змін, збіг з попереднім записом |
| observed_markers | `[24]` |
| nav_bench / nav_mission / TX grants | **не** копіювались |
| `/api/externalnav` | `alignment_verified=true`, `tx_enabled=false`, `sent=0` |

Backup: `/var/backups/ugv-day44-alignment.g6capyzf/`

## 4. Автоматична процедура після reboot

Скрипт: `DAY 44/reconfirm_alignment_after_reboot.py`

- Після reboot alignment навмисно падає в `RECORD_BOOT_MISMATCH`.
- Скрипт перераховує геометрію ID 24.
- **Не** переносить неперевірені дозволи (`nav_bench` / `nav_mission` / TX).
- Запис нового `boot_id` лише з явними прапорцями:
  `--apply-approved --physical-home-and-heading-confirmed --i-have-live-admission`
- `--dry-run` (без прапорців) лише звітує `AWAITING_PHYSICAL_CONFIRMATION`.

Супутні: `compute_body_pose_id24.py`, `reconfirm_alignment_current_boot.py`.

## 5. Запит допуску на ExternalNav TX

Alignment на поточний boot **VERIFIED**, ID 24 свіжий, TX вимкнений.

Потрібен **окремий допуск** на ExternalNav TX у профілі
`VESC_ISOLATED_WEB_MANUAL` (заміна observe-only → `--externalnav-tx`), зі
збереженням STOP / inhibit / ARMING_CHECK / failsafe.

До допуску: ExternalNav TX / ARM / RELEASE / Motor Test — **BLOCKED**.

## Докази Windows

- `DAY 44/evidence/body-pose-id24.json`
- `DAY 44/evidence/alignment-reconfirm-result.json`
- `DAY 44/evidence/alignment-verified.after.json`
- `DAY 44/evidence/alignment-verified.before.json`

## GitHub SHA

c9e33e895664ee4133be31ea50f77a83556cfd11

