# Динамічний тест оптичної навігації на 2 м (офлайн-пакет)

Гілка: `feature/ugv-day30-cursor-motion`. Алгоритм **не** змінюється: чинний `aruco_active_marker_selector_v8` + карта ID23/24/25 з активного payload DAY 30. Для штатної камери використовуйте запис з Owner через pose-tap. Валідатор лишається запасним шляхом.

Статус: **WIP, NOT DEPLOYED**. Фізичний прохід, тяга, гальма, serial і перезапуск Owner — лише після окремого допуску оператора. Цей документ не змінює Pi і не дублює WEB-профіль гальм Codex.

## Що записується
| Поле | Джерело |
|---|---|
| X/Y, yaw (`rover_world_*`) | незмінений `aruco_rover_pose2d_dynamic_validate.py` → `pose.csv` |
| Активний ID / source | `active_marker`, `pose_source_marker` |
| Валідність | `pose_valid` |
| Частота | `SensorTimestamp` / wall time → у звіті `update_hz_median`, `valid_pose_hz_median` |
| Переходи ID | `switch_event`, стрибки `delta_*`, `same_frame_source_delta_*` |
| Контрольні точки 0 / 0,5 / 1 / 1,5 / 2 м | Enter оператора → `checkpoints.csv` |

Закріплені SHA256 (payload `/var/lib/ugv-day30-4e59f5a/payload/optical` + валідатор у корені репо) перевіряються перед стартом у `manual_2m_record.py` (`PINS`, `VALIDATOR_SHA256`).

## Автоматичний аналіз
`analyze_manual_2m.py` (лише stdlib) пише `report.md`, `summary.json`, за потреби `section-evidence.json`.

Межі (як у FIRST-RUN freshness 0,2 с):
- похибка вздовж осі ≤ 0,10 м;
- поперечне відхилення ≤ 0,10 м;
- дрейф yaw ≤ 5°;
- розрив валідної пози ≤ 0,2 с;
- стрибок при зміні ID у тому самому кадрі ≤ 0,10 м.

Вердикт `SECTION_CANDIDATE` (exit 0) — лише пропозиція; секцію 0–2 м у `confirmed_sections` відкриває оператор.

## Офлайн-перевірка пакета
```text
cd "DAY 30/motion-prep/manual-2m"
python -m unittest test_manual_2m
```
Очікування: 11 OK (синтетичний CSV, без камери). Зафіксовано в `ACCEPTANCE.md`.

Штатний запис із Owner, встановлення та відкат: `INTEGRATION-OWNER.md` (розширити snapshot / journal; валідатор — запасний шлях).

## Умови живого проходу (окремі допуски, не виконувати з цієї гілки)
1. **Камера.** Бажано: чинний Owner optical worker + pose-tap (`INTEGRATION-OWNER.md`). Запасний шлях: валідатор як єдиний клієнт `/dev/video*` (потребує окремого допуску звільнити камеру). Не перезапускати Owner без допуску.
2. **Тяга ізольована.** C/D без живлення VESC. Помічник з E-STOP. Розмітка 0…2 м уздовж осі ID23→24→25.
3. **Гальма.** Відпускання для кочення — окрема процедура (Codex WEB-профіль або сервісний CH8). Цей оптичний пакет гальма не керує і не патчить активний код гальм.
4. Котити повільно (зворотна ЕРС з неживих мотор-коліс).

### Запасний шлях, якщо камеру окремо звільнено
```bash
/usr/bin/python3 manual_2m_record.py \
  --optical-dir /var/lib/ugv-day30-4e59f5a/payload/optical \
  --validator <repo>/aruco_rover_pose2d_dynamic_validate.py \
  --out ~/ugv-dynamic-2m/$(date +%Y%m%d-%H%M%S)
```
Enter на 0 / 0,5 / 1 / 1,5 / 2 м; `n текст` — примітка; `q` — кінець. Далі:
```bash
python3 analyze_manual_2m.py <out>
```

Сирий CSV не публікувати.

## Зв’язок із майбутнім AUTO 2 м
Кандидат секції 0–2 м з цього тесту — вхідна умова для сценарію `../FUTURE-AUTO-2M.md` (≤0,1 м/с). Інтеграція гальм/ARM/AUTO — поза цим пакетом (Codex / окремий допуск).
