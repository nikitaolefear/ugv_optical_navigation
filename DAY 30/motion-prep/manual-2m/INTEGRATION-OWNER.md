# Мінімальний план інтеграції з актуальним Owner (без конфлікту камери)

Мета: записувати динамічний прохід 2 м **з тієї ж камери**, яку вже тримає observe-only Owner, без другого клієнта `/dev/video*` і без перезапуску Owner під час підготовки.

## Що вже є в чинному оптичному потоці
`owner_optical_worker` → `ExternalNav.submit()` уже має в `last_pose` / `pending`:
- `x`, `y`, `z` (FRD / world planar),
- `q` (yaw quaternion),
- `source_marker`, `acquired_at`,
- опційно `optical_measurement` (камера-маркер, не world X/Y).

Публічний `GET /api/externalnav` (`ExternalNav.snapshot`) зараз віддає лише службові поля: `marker`, `pose_fresh`, `pose_age_s`, `finite_pose_count`, `reason`, `camera_thread_alive`, … — **без world X/Y/yaw**. Тому сам по собі HTTP-зріз **недостатній** для аналізатора контрольних точок.

## Рекомендований мінімум (окремий допуск, staging; не чіпати Codex WEB)
1. У `ExternalNav.snapshot()` додати read-only поля зі свіжого `last_pose` (лише якщо `pose_fresh`):
   - `x_m`, `y_m`, `yaw_deg` (з `q`, та сама конвенція, що у валідаторі WORLD_FLU_ROVER / FRD → deg),
   - `source_marker`, `acquired_at`, `sequence`.
2. Не відкривати другу камеру. Не змінювати optical worker, v8, карту.
3. Записувач на localhost: полінг `http://127.0.0.1:8082/api/externalnav` (~20–50 Гц) + Enter для реперів → CSV у форматі, сумісному з `analyze_manual_2m.py` (ті самі колонки `pose.csv` / `checkpoints.csv`).
4. Аналіз без змін: `python3 analyze_manual_2m.py <out>`.

Альтернатива тому ж ефекту: Owner пише append-only journal (0700) з тими полями; записувач лише читає файл. Теж без другої камери.

## Що не робити
- Не зупиняти Owner лише щоб віддати камеру валідатору, якщо можна розширити snapshot.
- Не змішувати цей read-only pose-tap із WEB/CH8 правками Codex.
- Не відкривати Pixhawk serial і не вмикати ExternalNav TX заради тесту пози.

## Тимчасовий обхід (лише якщо pose-tap відхилено)
Валідатор як єдиний клієнт камери — див. `DYNAMIC-2M.md`, умова «камера вільна». Це гірший шлях через конфлікт з optical worker.

## Порядок після погодження pose-tap
1. Staging-патч snapshot (або journal) → офлайн-тест на синтетичному JSON.
2. На Pi: лише після допуску, без зміни гальмівного шляху Codex.
3. Живий прохід з ізольованою тягою (гальма — окрема процедура Codex/оператор).
4. `analyze_manual_2m.py` → критерії з `ACCEPTANCE.md`.
