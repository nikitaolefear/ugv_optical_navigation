# Критерії приймання динамічного тесту 2 м

## Вхід
- Оптика: `aruco_active_marker_selector_v8` + карта ID23/24/25 з payload `day30-4e59f5a` (хеші в `manual_2m_record.PINS`).
- Валідатор: `aruco_rover_pose2d_dynamic_validate.py` (SHA у `VALIDATOR_SHA256`) **або** майбутній запис із Owner (див. `INTEGRATION-OWNER.md`) з тими самими полями.
- Контрольні точки оператора: 0 / 0,5 / 1 / 1,5 / 2 м.

## Межі (приймання секції)
| Перевірка | Межа |
|---|---|
| Похибка вздовж осі на кожній точці | ≤ 0,10 м |
| Поперечне відхилення | ≤ 0,10 м |
| Дрейф yaw у секції | ≤ 5° |
| Розрив валідної пози | ≤ 0,2 с |
| Стрибок при зміні ID (same-frame) | ≤ 0,10 м |

Вердикт аналізатора `SECTION_CANDIDATE` (exit 0) — кандидат. Відкриття `confirmed_sections` — лише оператор.

## Офлайн-тести пакета (2026-11-30)
Команда: `python -m unittest test_manual_2m` у `DAY 30/motion-prep/manual-2m/`.

**Результат: Ran 11 tests — OK**

| Тест | Що перевіряє |
|---|---|
| `test_clean_pass_with_handoff_is_a_candidate` | Чистий прохід 23→24, частота, кандидат секції |
| `test_gap_at_checkpoint_reports_missing_pose` | Розрив на репері |
| `test_handoff_jump_is_detected` | Стрибок handoff |
| `test_main_writes_outputs` | `report.md` / `summary.json` |
| `test_missing_intermediate_checkpoint` | Відсутня проміжна точка |
| `test_pose_gap_over_freshness_keeps_pending` | Gap > 0,2 с → PENDING |
| `test_scale_error_is_detected` | Похибка масштабу дистанції |
| `test_checkpoint_sequence_notes_and_finish` | Enter / note / q |
| `test_existing_checkpoint_file_is_not_overwritten` | Немає перезапису |
| `test_pin_mismatch_refuses` | Невідповідність SHA |
| `test_validator_uses_pinned_optical_dir_and_new_csv` | Імпорт v8 з pinned dir |

Живий прохід на ровері цим комітом не виконувався.
