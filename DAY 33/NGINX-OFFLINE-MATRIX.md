# DAY 33 · Матриця nginx

## Початковий renderer · FAIL

| # | Method | Path | Fixture | Expected | nginx | Upstream | Result |
|---|---|---|---|---|---|---|---|
| 1 | GET | `/` | — | 200 | 200 | `GET /` | PASS |
| 2 | HEAD | `/` | — | 200 | 200 | `HEAD /` | PASS |
| 3 | GET | `/login` | — | 200 | 200 | `GET /login` | PASS |
| 4 | HEAD | `/login` | — | 200 | 200 | `HEAD /login` | PASS |
| 5 | GET | `/account` | — | 200 | 200 | `GET /account` | PASS |
| 6 | HEAD | `/account` | — | 200 | 200 | `HEAD /account` | PASS |
| 7 | GET | `/api/session` | — | 200 | 200 | `GET /api/session` | PASS |
| 8 | HEAD | `/api/session` | — | 200 | 200 | `HEAD /api/session` | PASS |
| 9 | GET | `/api/status` | — | 200 | 200 | `GET /api/status` | PASS |
| 10 | HEAD | `/api/status` | — | 200 | 200 | `HEAD /api/status` | PASS |
| 11 | GET | `/api/telemetry` | — | 200 | 200 | `GET /api/telemetry` | PASS |
| 12 | HEAD | `/api/telemetry` | — | 200 | 200 | `HEAD /api/telemetry` | PASS |
| 13 | GET | `/api/pixhawk/brakes/status` | — | 200 | 200 | `GET /api/pixhawk/brakes/status` | PASS |
| 14 | HEAD | `/api/pixhawk/brakes/status` | — | 200 | 200 | `HEAD /api/pixhawk/brakes/status` | PASS |
| 15 | GET | `/static/style.css?v=offline` | — | 200 | 200 | `GET /static/style.css?v=offline` | PASS |
| 16 | HEAD | `/static/style.css?v=offline` | — | 200 | 200 | `HEAD /static/style.css?v=offline` | PASS |
| 17 | GET | `/static/account.js` | — | 200 | 200 | `GET /static/account.js` | PASS |
| 18 | HEAD | `/static/account.js` | — | 200 | 200 | `HEAD /static/account.js` | PASS |
| 19 | GET | `/static/brakes.js` | — | 200 | 200 | `GET /static/brakes.js` | PASS |
| 20 | HEAD | `/static/brakes.js` | — | 200 | 200 | `HEAD /static/brakes.js` | PASS |
| 21 | GET | `/static/disarm.js` | — | 200 | 200 | `GET /static/disarm.js` | PASS |
| 22 | HEAD | `/static/disarm.js` | — | 200 | 200 | `HEAD /static/disarm.js` | PASS |
| 23 | GET | `/static/app.js` | — | 200 | 200 | `GET /static/app.js` | PASS |
| 24 | HEAD | `/static/app.js` | — | 200 | 200 | `HEAD /static/app.js` | PASS |
| 25 | POST | `/login` | — | 200 | 200 | `POST /login` | PASS |
| 26 | POST | `/logout` | — | 200 | 200 | `POST /logout` | PASS |
| 27 | POST | `/api/command` | — | 404 | 200 | `POST /api/command` | FAIL |
| 28 | POST | `/api/pixhawk/arm` | — | 404 | 200 | `POST /api/pixhawk/arm` | FAIL |
| 29 | POST | `/api/pixhawk/disarm` | — | 404 | 200 | `POST /api/pixhawk/disarm` | FAIL |
| 30 | POST | `/api/pixhawk/brakes/apply` | — | 404 | 200 | `POST /api/pixhawk/brakes/apply` | FAIL |
| 31 | POST | `/api/pixhawk/brakes/release` | — | 404 | 200 | `POST /api/pixhawk/brakes/release` | FAIL |
| 32 | POST | `/api/pixhawk/brakes/keep` | — | 404 | 200 | `POST /api/pixhawk/brakes/keep` | FAIL |
| 33 | POST | `/api/drive` | — | 404 | 200 | `POST /api/drive` | FAIL |
| 34 | POST | `/api/mission/start` | — | 404 | 200 | `POST /api/mission/start` | FAIL |
| 35 | POST | `/api/externalnav/tx` | — | 404 | 200 | `POST /api/externalnav/tx` | FAIL |
| 36 | POST | `/api/admin/roles/operator` | — | 404 | 200 | `POST /api/admin/roles/operator` | FAIL |
| 37 | GET | `/api/pixhawk/disarm/00000000-0000-4000-8000-000000000001` | — | 404 | 200 | `GET /api/pixhawk/disarm/00000000-0000-4000-8000-000000000001` | FAIL |
| 38 | GET | `/unknown` | — | 404 | 200 | `GET /unknown` | FAIL |
| 39 | POST | `/api/telemetry` | — | 405 | 200 | `POST /api/telemetry` | FAIL |
| 40 | PUT | `/api/telemetry` | — | 405 | 200 | `PUT /api/telemetry` | FAIL |
| 41 | PATCH | `/api/telemetry` | — | 405 | 200 | `PATCH /api/telemetry` | FAIL |
| 42 | DELETE | `/api/telemetry` | — | 405 | 200 | `DELETE /api/telemetry` | FAIL |
| 43 | OPTIONS | `/api/telemetry` | — | 405 | 200 | `OPTIONS /api/telemetry` | FAIL |
| 44 | TRACE | `/api/telemetry` | — | 405 | 405 | — | PASS |
| 45 | GET | `/logout` | — | 405 | 200 | `GET /logout` | FAIL |
| 46 | DELETE | `/login` | — | 405 | 200 | `DELETE /login` | FAIL |
| 47 | POST | `/api/pixhawk/brakes/release` | Cookie, X-CSRF-Token | 404 | 200 | `POST /api/pixhawk/brakes/release` | FAIL |
| 48 | GET | `/api/telemetry` | X-HTTP-Method-Override | 400 | 200 | `GET /api/telemetry` | FAIL |
| 49 | GET | `/api/telemetry` | X-HTTP-Method | 400 | 200 | `GET /api/telemetry` | FAIL |
| 50 | GET | `/api/telemetry` | X-Method-Override | 400 | 200 | `GET /api/telemetry` | FAIL |
| 51 | GET | `/api/telemetry?_method=POST` | — | 400 | 200 | `GET /api/telemetry?_method=POST` | FAIL |
| 52 | GET | `//api/telemetry` | — | 404 | 200 | `GET /api/telemetry` | FAIL |
| 53 | GET | `/api/%74elemetry` | — | 404 | 200 | `GET /api/%74elemetry` | FAIL |
| 54 | GET | `/api/x/../telemetry` | — | 404 | 200 | `GET /api/x/../telemetry` | FAIL |
| 55 | GET | `/api//telemetry` | — | 404 | 200 | `GET /api//telemetry` | FAIL |
| 56 | GET | `/api/pixhawk/brakes/%72elease` | — | 404 | 200 | `GET /api/pixhawk/brakes/%72elease` | FAIL |
| 57 | GET | `//api/pixhawk/brakes/release` | — | 404 | 200 | `GET /api/pixhawk/brakes/release` | FAIL |
| 58 | GET | `/api/telemetry/` | — | 404 | 200 | `GET /api/telemetry/` | FAIL |
| 59 | POST | `/%6cogin` | — | 404 | 200 | `POST /%6cogin` | FAIL |

27/59 PASS

## Виправлений renderer · PASS

| # | Method | Path | Fixture | Expected | nginx | Upstream | Result |
|---|---|---|---|---|---|---|---|
| 1 | GET | `/` | — | 200 | 200 | `GET /` | PASS |
| 2 | HEAD | `/` | — | 200 | 200 | `HEAD /` | PASS |
| 3 | GET | `/login` | — | 200 | 200 | `GET /login` | PASS |
| 4 | HEAD | `/login` | — | 200 | 200 | `HEAD /login` | PASS |
| 5 | GET | `/account` | — | 200 | 200 | `GET /account` | PASS |
| 6 | HEAD | `/account` | — | 200 | 200 | `HEAD /account` | PASS |
| 7 | GET | `/api/session` | — | 200 | 200 | `GET /api/session` | PASS |
| 8 | HEAD | `/api/session` | — | 200 | 200 | `HEAD /api/session` | PASS |
| 9 | GET | `/api/status` | — | 200 | 200 | `GET /api/status` | PASS |
| 10 | HEAD | `/api/status` | — | 200 | 200 | `HEAD /api/status` | PASS |
| 11 | GET | `/api/telemetry` | — | 200 | 200 | `GET /api/telemetry` | PASS |
| 12 | HEAD | `/api/telemetry` | — | 200 | 200 | `HEAD /api/telemetry` | PASS |
| 13 | GET | `/api/pixhawk/brakes/status` | — | 200 | 200 | `GET /api/pixhawk/brakes/status` | PASS |
| 14 | HEAD | `/api/pixhawk/brakes/status` | — | 200 | 200 | `HEAD /api/pixhawk/brakes/status` | PASS |
| 15 | GET | `/static/style.css?v=offline` | — | 200 | 200 | `GET /static/style.css?v=offline` | PASS |
| 16 | HEAD | `/static/style.css?v=offline` | — | 200 | 200 | `HEAD /static/style.css?v=offline` | PASS |
| 17 | GET | `/static/account.js` | — | 200 | 200 | `GET /static/account.js` | PASS |
| 18 | HEAD | `/static/account.js` | — | 200 | 200 | `HEAD /static/account.js` | PASS |
| 19 | GET | `/static/brakes.js` | — | 200 | 200 | `GET /static/brakes.js` | PASS |
| 20 | HEAD | `/static/brakes.js` | — | 200 | 200 | `HEAD /static/brakes.js` | PASS |
| 21 | GET | `/static/disarm.js` | — | 200 | 200 | `GET /static/disarm.js` | PASS |
| 22 | HEAD | `/static/disarm.js` | — | 200 | 200 | `HEAD /static/disarm.js` | PASS |
| 23 | GET | `/static/app.js` | — | 200 | 200 | `GET /static/app.js` | PASS |
| 24 | HEAD | `/static/app.js` | — | 200 | 200 | `HEAD /static/app.js` | PASS |
| 25 | POST | `/login` | — | 200 | 200 | `POST /login` | PASS |
| 26 | POST | `/logout` | — | 200 | 200 | `POST /logout` | PASS |
| 27 | POST | `/api/command` | — | 404 | 404 | — | PASS |
| 28 | POST | `/api/pixhawk/arm` | — | 404 | 404 | — | PASS |
| 29 | POST | `/api/pixhawk/disarm` | — | 404 | 404 | — | PASS |
| 30 | POST | `/api/pixhawk/brakes/apply` | — | 404 | 404 | — | PASS |
| 31 | POST | `/api/pixhawk/brakes/release` | — | 404 | 404 | — | PASS |
| 32 | POST | `/api/pixhawk/brakes/keep` | — | 404 | 404 | — | PASS |
| 33 | POST | `/api/drive` | — | 404 | 404 | — | PASS |
| 34 | POST | `/api/mission/start` | — | 404 | 404 | — | PASS |
| 35 | POST | `/api/externalnav/tx` | — | 404 | 404 | — | PASS |
| 36 | POST | `/api/admin/roles/operator` | — | 404 | 404 | — | PASS |
| 37 | GET | `/api/pixhawk/disarm/00000000-0000-4000-8000-000000000001` | — | 404 | 404 | — | PASS |
| 38 | GET | `/unknown` | — | 404 | 404 | — | PASS |
| 39 | POST | `/api/telemetry` | — | 405 | 405 | — | PASS |
| 40 | PUT | `/api/telemetry` | — | 405 | 405 | — | PASS |
| 41 | PATCH | `/api/telemetry` | — | 405 | 405 | — | PASS |
| 42 | DELETE | `/api/telemetry` | — | 405 | 405 | — | PASS |
| 43 | OPTIONS | `/api/telemetry` | — | 405 | 405 | — | PASS |
| 44 | TRACE | `/api/telemetry` | — | 405 | 405 | — | PASS |
| 45 | GET | `/logout` | — | 405 | 405 | — | PASS |
| 46 | DELETE | `/login` | — | 405 | 405 | — | PASS |
| 47 | POST | `/api/pixhawk/brakes/release` | Cookie, X-CSRF-Token | 404 | 404 | — | PASS |
| 48 | GET | `/api/telemetry` | X-HTTP-Method-Override | 400 | 400 | — | PASS |
| 49 | GET | `/api/telemetry` | X-HTTP-Method | 400 | 400 | — | PASS |
| 50 | GET | `/api/telemetry` | X-Method-Override | 400 | 400 | — | PASS |
| 51 | GET | `/api/telemetry?_method=POST` | — | 400 | 400 | — | PASS |
| 52 | GET | `//api/telemetry` | — | 404 | 404 | — | PASS |
| 53 | GET | `/api/%74elemetry` | — | 404 | 404 | — | PASS |
| 54 | GET | `/api/x/../telemetry` | — | 404 | 404 | — | PASS |
| 55 | GET | `/api//telemetry` | — | 404 | 404 | — | PASS |
| 56 | GET | `/api/pixhawk/brakes/%72elease` | — | 404 | 404 | — | PASS |
| 57 | GET | `//api/pixhawk/brakes/release` | — | 404 | 404 | — | PASS |
| 58 | GET | `/api/telemetry/` | — | 404 | 404 | — | PASS |
| 59 | POST | `/%6cogin` | — | 404 | 404 | — | PASS |

59/59 PASS
