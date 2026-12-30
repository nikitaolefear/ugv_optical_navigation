# CAN forwarding admission · №29.5

Узгоджено з підтвердженням Codex Local: статична RTData з'являється, коли існує штатний маркер допуску.

## Маркер

`/run/ugv-day43-vesc-rtdata/can-forward-admitted`

`CanForwardGate.admitted()` = `os.path.isfile(marker)`.

## Автоматичний штатний допуск

Owner на кожному serial tick, перед `CanForwardGate.tick()`:

1. читає HOLD, DISARMED, STOP latch, inhibit
2. якщо всі чотири істинні — створює той самий файл маркера, якщо його ще немає
3. викликає незмінений `CanForwardGate.tick()`

Gate як і раніше надсилає `CAN_FORWARD` bus 1 лише коли маркер є і всі чотири умови істинні. Інакше forwarding вимикається.

Не створювати інший маркер. Не пропускати `admitted()`. Не слати `CAN_FORWARD` в обхід gate.

Якщо каталог `/run/ugv-day43-vesc-rtdata` недоступний для запису Owner, маркер не з'являється і RTData лишається закритою.
