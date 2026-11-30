# Ручний прохід 2 м з ізольованою тягою (ID23/24/25)

Мета: отримати фактичну точність оптичної навігації на 2 м до першого автономного руху. Алгоритм навігації не змінюється. Камеру читає наявний `aruco_rover_pose2d_dynamic_validate.py`, обгорнутий записувачем. Аналіз автоматичний.

## Склад
| Файл | Призначення |
|---|---|
| `manual_2m_record.py` | Перевіряє SHA256 6 оптичних файлів активного payload і валідатора. Запускає валідатор без змін і пише `pose.csv`, `checkpoints.csv`, `meta.json` у новий каталог (0700). |
| `analyze_manual_2m.py` | Звіт `report.md`, `summary.json`, `section-evidence.json`. Код виходу 0 лише для `SECTION_CANDIDATE`. |
| `manual-roll.patch` | Режим `--isolated-brake-cycle VESC_ISOLATED_MANUAL_ROLL`: той самий сервісний цикл CH8, вікно відпускання 60 с замість 3 с, Owner без камери. |
| `test_manual_2m.py`, `test_manual_roll.py` | Офлайн-тести (11 і 16 OK). |

Межі аналізатора: похибка вздовж осі ≤0,10 м, поперечна ≤0,10 м, дрейф yaw ≤5°, розрив пози ≤0,2 с, стрибок при зміні ID ≤0,10 м. Поза в контрольній точці інтерполюється лише між зразками, віддаленими не більше ніж на 0,2 с.

## Передумови (кожна — окремий допуск)
1. C/D фізично від'єднані від живлення VESC. Механічні гальма під час проходу відпускає лише сервісний цикл CH8.
2. Розмітка 0 / 0,5 / 1 / 1,5 / 2 м на підлозі вздовж осі ID23→24→25. Помічник з E-STOP. Вільна зона.
3. Lua у сервісному профілі (`UGVB_SERVICE=1`), як у DAY 30 ізольованій перевірці гальм. Маркер inhibit присутній.
4. Котити повільно, не швидше кроку: мотор-колеса без живлення VESC генерують зворотну ЕРС.

## Процедура
1. Codex або оператор після погодження накладає `manual-roll.patch` на staging-копію payload (`git apply --check`, потім `git apply`). Активний payload не змінювати.
2. Зупинити `ugv-hmi`. Запустити сервісний Owner зі staging з тими самими аргументами `ugv-hmi.service`, але:
   - прибрати `--externalnav-observe-only`, щоб звільнити камеру;
   - додати `--isolated-brake-cycle VESC_ISOLATED_MANUAL_ROLL`.
   Решта лишається: `--brake-hold-only --observe-brake-pwm --functional-brake-boot-id <boot>`, journal, web-disarm, inhibit.
3. Ровер на позначці 0, CH8 у APPLY, CH3 у нейтралі. Дочекатися `BENCH_READY` і PWM 999/999.
4. Запустити запис:
   ```bash
   /usr/bin/python3 manual_2m_record.py \
     --optical-dir /var/lib/ugv-day30-4e59f5a/payload/optical \
     --validator <repo>/aruco_rover_pose2d_dynamic_validate.py \
     --out ~/ugv-manual-2m/$(date +%Y%m%d-%H%M%S)
   ```
5. Enter — контрольна точка 0 м. CH8 у RELEASE (2000/2000, гальма відпущені на ≤60 с). Котити, натискаючи Enter точно на 0,5 / 1 / 1,5 / 2 м. `n текст` — примітка. `q` — завершити.
6. CH8 у APPLY. Перевірити 999/999 і затискання обох гальм. Будь-що з наступного скасовує цикл: CH8 APPLY, GPIO17 STOP, WEB APPLY, сплив 60 с. Повторного відпускання в тому ж запуску немає.
7. Аналіз (на Pi або Windows, лише stdlib): `python3 analyze_manual_2m.py <out>`.
8. Зупинити сервісний Owner і повернути штатний `ugv-hmi` (observe-only). Перевірити `/api/externalnav`: `camera_thread_alive=true`.

## Результат
- `SECTION_CANDIDATE`: `section-evidence.json` має статус `CANDIDATE_REQUIRES_OPERATOR_APPROVAL`, у ньому інтервали вздовж осі для кожного ID. Секцію `confirmed_sections` для 0–2 м відкриває лише оператор.
- `PENDING`: у `report.md` є перелік причин. Повторити прохід, змінивши лише причину.

Сирий запис лишається приватним і не публікується.
