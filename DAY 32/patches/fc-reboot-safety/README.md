# CURSOR | DAY 32 — FC reboot safety (фінальний офлайн-пакет)

**Статус:** READY for Codex Stage B integration · **NOT installed on Pi**

Виявляє регрес `time_boot_ms` при незмінному PID Owner (короткий USB gap).  
Консервативно: сумнівні/чужі/запізнілі пакети **не** відновлюють дозволи; uint32 wrap ≠ reboot.

Див. `INTEGRATION.md`, `SHA256SUMS`. Тести: 20 OK.

КІНЕЦЬ
