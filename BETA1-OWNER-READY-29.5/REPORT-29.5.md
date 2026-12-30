# REPORT · CURSOR №1 / №29.5

Автоматична готовність Owner після POWER ON. Combined 29.4 і Gateway 29.4 не перероблялись.

Pi не змінювався. Owner не перезапускався. ARM / RELEASE / START / TX цим агентом не виконувались. Codex лишається виконавцем фізичного apply.

## Послідовність

POWER ON → Owner → Pixhawk → Origin → SRC2 → підтвердження alignment/HOME → ExternalNav → EKF position → VESC RTData → READY.

`current-hold-only` сам вмикає navigation readback і `LOCAL_POSITION_NED` 10 Гц. Ручний overlay `--local-ekf-bench-action` більше не потрібен для холодного старту. TX, ARM і рух лишаються забороненими цим профілем.

## CAN forwarding

Codex Local підтвердив статичну RTData обох VESC після штатного маркера:

- C — CAN ID 2
- D — CAN ID 1
- RPM=0
- fault code=0

Попередня відсутність RTData — закритий `CanForwardGate` через відсутність `/run/ugv-day43-vesc-rtdata/can-forward-admitted`.

Узгоджений механізм: Owner створює той самий маркер лише коли HOLD, DISARMED, STOP latch і inhibit уже істинні. `CanForwardGate.admitted()` як і раніше перевіряє файл маркера. Gate як і раніше вимагає HOLD / DISARMED / STOP / inhibit. Обходу немає.

Каталог `/run` після reboot порожній. Codex один раз ставить tmpfiles, щоб процес Owner (`ugvs2`) міг записати маркер. Якщо запис неможливий, forwarding лишається закритим.

## MissionOwner

Поздовжня швидкість платформи:

1. свіжий `LOCAL_POSITION_NED` `hypot(vn, ve)`
2. інакше optical delta за двома свіжими позами
3. інакше невідома

Невідома швидкість не дорівнює нулю.

Повна зупинка вимагає:

- оптичну витримку ≥ 0.6 с і зміщення ≤ 0.025 м
- свіжу швидкість `|v| ≤ 0.02` м/с з витримкою ≥ 0.6 с
- RPM обох приводів FRESH, `|rpm| ≤ 1`, fault code 0

Після `COMPLETED` нова PREVIEW/REQUEST можлива без перезапуску Owner. `FAILED` і STOP як і раніше не відновлюються автоматично.

## Навігація

ACK `SET_EKF_SOURCE_SET` не є підтвердженням набору. Потрібен свіжий `S3SRC1 1` після ACK.

`alignment_verified` не ставиться без підтвердженої геометрії поточного boot. `RECORD_BOOT_MISMATCH` лишається `WAIT_ALIGNMENT_COLD_BOOT`.

`motion_ready` завжди false. `owner_ready` / `READY` лише після aiding, EKF position і RTData обох VESC.

На `current-hold-only` TX вимкнений, тому після Origin/SRC2/HOME/alignment черга зупиняється на `WAIT_OPTICAL_AIDING`, доки окремий допущений профіль не відкриє TX.

## Тести

19/19 OK. Сумісність Combined 29.4: 3/3 OK.

## Сумісність

Пакет ставиться лише поверх Combined 29.4. Зберігає Mission IPC, `/api/nav-boot`, SRC2 readback і heartbeat `< 1.5`.

Rollback 29.5 повертає Combined 29.4. Combined rollback виконувати лише після rollback 29.5.

## SHA256 після локального apply на Combined 29.4

| Файл | SHA256 |
|---|---|
| installer | `4027fa8ce181af178077f38b827f08feb6900f3398e20d9649dfc1cbc9b33640` |
| hold_runner.py | `1dd6ef5fb131a14fd41baa60b95428c7ebe1e703d899aa484f1425c0b25611be` |
| diagnostics.py (без змін, 29.3) | `23953a0a128fa25f473841eb58a215b83fd7d48b9384ea4890e51579ef8774fe` |
| nav_boot.py | `862a7555b507a82cf9112d2da849a19b48810a5e60fc6e6423daa1fd584ce00e` |
| can_forward_admit.py | `04aca6eb719fb2bec005cd8bc0ccc01d1c63a7931ad4646294ea621892a51d13` |
| auto_nav_boot.py | `6b4eade6d38365aa52268c84b184591346355985c8b3b86467576e66fd2b109c` |
| motion_ipc.py | `fc5a15fa13e762d3ebe1bb1bc30b9a84a019e570728123a0ea705761bb778fd1` |
| mission_owner.py | `70662d8d6685df890723e73dc5f6597ad6091c935c71e97cb9cb0a470299a0cd` |
| platform_speed.py | `b2364506e2a6abbe7eb365b59a81e569efd3cebbfe70b1b3c0cfdf065662e40e` |
