# DAY 34 — Autonomous linear motion (implementation)

## Реалізовано

- `LinearMotionController`: s-координата, FORWARD/REVERSE без зміни YAW, залишкова відстань, децелерація, HOLD у цілі, послідовності та цикл A→B→A, STOP latch, duty ≤ ±2%.
- `LinearSimulator`: mock інтегратор позиції; `movement_allowed=false`, `externalnav_tx=false`.
- HMI: панель поточної/цільової s, відстань, напрямок, прогрес, START/STOP/RESET, статус цілі.
- DEMO app + 12/12 unittest.
- Опційний hook у наявний HMI (`UGV_LINEAR_DEMO=1`).

## Не зроблено (навмисно)

- Реальні команди тяги / ARM / ExternalNav TX.
- Повороти / диференціал.
- Зміни accepted Stage B payload.
