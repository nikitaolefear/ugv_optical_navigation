# Isolated WEB RELEASE window: 3 s → 15 s

**Дата:** 30.11.2026  
**Гілка:** `feature/ugv-day30-web-ready-fix`  
**Статус Pi:** патч **встановлено** (`acebeca` / payload `8cfc46e`); READY PASS; фізичний RELEASE **не виконувався**. Див. `WEB-RELEASE-15S-INSTALL.md`.

## Зміна (мінімальна, лише WEB_ONLY)

| Шар | Було | Стало | Умова |
|---|---|---|---|
| Owner `BenchBrakeLink.release_s` | 3.0 | **15.0** | лише `web_direct=True` |
| Owner CH8 / WEB_CH8 | 3.0 | **3.0** | без змін |
| Lua `web_window` | 3000 ms | **15000 ms** | лише коли `web_started` (direct WEB) |
| Lua `lease` | 350 ms | **350 ms** | без змін |
| HMI `brakes.js` | WEB без цифри вікна | текст **15 с** для WEB; CH8 лишає **3 с** | UX |

## Інваріанти (збережено)

- lease KEEP = 350 мс  
- пріоритет STOP та WEB APPLY  
- затискання при втраті чинного дозволу  
- заборона автоматичного повторного RELEASE  
- DISARMED та inhibit  
- 10 с запису після APPLY  
- штатні режими руху / CH8 3 с **не змінені**

## Офлайн-тести (Pi overlay `/tmp/web-release-15s-test`, без install)

| Набір | Результат |
|---|---|
| `test_web_release_window` | **6 OK** |
| `test_web_release_invariants` | **4 OK** |
| `test_control_source_gates` | **5 OK** |
| `test_web_ready_blocker` | **6 OK** |
| **Разом Python** | **21 OK** |
| Lua `run_lua_test.py` (liblua5.4) | **OK** (functional + isolated + direct WEB 15 s) |

## Встановлення

Лише після окремого OK: `install-web-release-15s.sh` + FTP Lua (`web-direct-lua-install.py`).  
C/D знеструмлені; ровер зафіксований; **без фізичного RELEASE** у цьому кроці.