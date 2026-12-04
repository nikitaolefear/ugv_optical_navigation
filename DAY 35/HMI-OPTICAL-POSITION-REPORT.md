# DAY 35 — HMI optical position check (read-only)

**Branch:** `feature/ugv-day35-optical-acceptance`  
**Host:** `https://192.168.110.60/` (HTTPS login **200**)  
**Live HMI package:** `/opt/ugv-disarm/package/auth/web_hmi/`  
**Method:** read-only SSH inspection of templates/JS/API + local Owner `/api/telemetry` keys. No HMI login session opened with credentials. No capture, no service restart, no code changes.

## Tablet path (Sigma)

1. Браузер → `https://192.168.110.60/` (або звичний HTTPS URL стенда).  
2. Екран **«Увійти»** (`/login`) → обліковий запис із `status.view` / `telemetry.view`.  
3. Головний екран **«UGV №1 — HMI v0.3»** (посилання в шапці: **HMI** → `/`).  

На цьому екрані:

| Блок на сторінці | Що видно | Оптика? |
|---|---|---|
| **Pixhawk 6C** | CONNECTION, ARM/DISARM, Flight mode, АКБ, **Yaw** | **Ні** — Yaw з Pixhawk ATTITUDE (`/api/telemetry` → `yaw_deg`) |
| **Механічні гальма** | APPLY/RELEASE команди | Ні |
| **Місія симулятора** | Прогрес, демо-швидкість, **«Демо-позиція від A»** | **Ні** — позиція DEMO-симулятора (`/api/status` → `position_m`), не ArUco |

Інші пункти меню (шапка облікового запису): **Журнал подій**, **Статистика місій**, **Керування доступом** — без оптичних координат / карти.

**Висновок для оператора:** окремого екрана «оптична навігація» **немає**. Єдине «Yaw» на головному HMI — **курс Pixhawk**, не optical YAW.

## Checklist

| # | Питання | Результат | Доказ |
|---|---|---|---|
| 1 | Optical X/Y | **NO** | `index.html` / `app.js` — немає полів optical X/Y; telemetry keys без `x`/`y`/`pose` |
| 2 | Optical YAW | **NO** | UI `id="yaw"` ← `s.yaw_deg` з Pixhawk telemetry |
| 3 | Auto refresh | **YES** для Pixhawk/DEMO | `pollTelemetry` / `poll` кожні **500 ms**; не для оптики (немає джерела) |
| 4 | ArUco ID | **NO** | Немає в шаблоні чи `/api/telemetry` |
| 5 | Optical localization status | **NO** | Немає `VALID_POSE` / freshness optical у HMI |
| 6 | Optical vs Pixhawk separation | **N/A — optical absent** | Pixhawk telemetry і DEMO розділені; optical у HMI не підключена (nginx не проксує `/api/externalnav`) |
| 7 | Map / rover viz | **NO** | Немає карти маркерів / положення ровера |

## nginx / API (read-only)

Proxied to HMI: `/`, `/login`, `/api/telemetry`, `/api/status`, brakes status, static JS.  
**Not** exposed on HMI vhost: Owner `http://127.0.0.1:8084/api/externalnav` (optical_measurement). Live telemetry sample keys: `armed`, `connection`, `ekf`, `flight_mode`, `yaw_deg`, voltage/servo — **no optical fields**.

## Missing functionality (document only — no development today)

1. Display of optical X/Y/YAW (WORLD_FLU).  
2. Visible ArUco ID + localization status / freshness.  
3. Explicit optical vs Pixhawk labeling.  
4. Map visualization of rover vs markers.  
5. HMI route to Owner observe-only optical feed.

Optical pose remains available only via Owner observe-only pipeline (as in absolute-accuracy work), not via Sigma HMI UI.

## Non-actions

Pi/HMI/Owner/Stage B/Pixhawk/VESC unchanged. ExternalNav TX not touched. No new optical capture.
