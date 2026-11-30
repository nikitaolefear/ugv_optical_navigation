# Встановлення фіксу FAIL 18:05 (`9996bfa`)

**Дата:** 30.11.2026 ~18:18 Київ  
**Статус:** Lua + HMI + рекордер **встановлено**; фізичний RELEASE **не виконувався**.

## Хеші (SHA-256)

| Компонент | Шлях | SHA-256 |
|---|---|---|
| Lua | `/var/lib/ugv-day30-4e59f5a/candidate.lua` (+ active APM) | `b28b96418fbd8fd42ea688d2047123a1053da149b60b5f7e11144cb60c2787bf` |
| HMI | `/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js` | `0937566bec8b39bb6cb69f7fb8dbb86dce825cc8e69e39b60367076e0e265051` |
| Recorder | `/home/ugvs2/day30-web-ready-fix/web_no_elrs_physical_cycle.py` | `b7c90efdb43b2ae6630c21d490630d433388044985574ae873b40fc84bfc1d1d` |

## Резерв
`/var/lib/ugv-day30-4e59f5a/web-fail-1805-fix-backup-20261130T161823Z`

## Перевірки після install

| Перевірка | Результат |
|---|---|
| HOLD/DISARMED / 999/999 / inhibit / тяга закрита | OK |
| BENCH_READY без ELRS | **PASS** |
| HMI: WEB без `confirm`; APPLY/`grant=null` негайно | OK |
| Recorder: `RELEASE_WINDOW_S=15`, `POST_RECORD_S=10` | OK |
| Owner lease 350 мс / WEB 15 с / CH8 3 с | OK |
| Lua offline suite (lease/STOP/ARM/no re-RELEASE/WEB без RC) | **OK** |
| Фізичний RELEASE | **не виконувався** |

Фізичний тест — лише після окремого часу й дозволу оператора.
