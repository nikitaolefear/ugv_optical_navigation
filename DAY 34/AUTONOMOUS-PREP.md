# DAY 34 — Autonomous motion software prep (post-repair)

## Реалізовано

- `POST-REPAIR-RUNBOOK.md` — упорядковані кроки на наявних інструментах.
- Vendor: manual-2m analyzer + ACCEPTANCE + PRACTICAL-START + check_hold_only + POST-HARDWARE-RECOVERY.
- `prep/motion_gate.py` — fail-closed обгортка LinearMotion (STOP/TX/ARM/repair).
- `prep/along_track.py` — існуюча along-проекція optical 2 m (не новий адаптер).
- `prep/optical_2m_card.py` + `OPTICAL-2M-CARD.json`.
- `prep/linear_2m_route.py` — маршрут 0→2→0 FORWARD/REVERSE, ±2%.
- `verify_prep.py` — inventory + Stage B pin + linear 12 + optical 11 тестів.

## До фізичного запуску підготовлено

Офлайн картки, gated linear DEMO, optical analyze/unittest, runbook після ремонту.

## Після комплектуючих лишається лише live

Repair confirm → USB/Owner/readback → check_hold_only → admitted HOLD/stability → Stage B install → optical 2 m live → окремий допуск на реальну тягу.
