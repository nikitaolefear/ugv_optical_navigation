# First linear motion — rollback

Nothing on the Raspberry Pi or the Pixhawk changes with this package, so the rover needs no rollback action.

On the Windows branch, restore the parent commit `21e273120d89585a742c094e0e1cf136b79a21f6` for these paths, or delete `DAY 39/first-linear` and restore:

- `DAY 36/stage-d4/hmi_mission.py`
- `DAY 36/stage-d4/candidate/static/mission_hmi.js`
- `DAY 36/stage-d4/candidate/templates/mission_section.html`
- `DAY 37/stage-d63/candidate/web_hmi/static/mission_hmi.js`
- `DAY 37/stage-d63/candidate/web_hmi/templates/mission_section.html`

Do not clear STOP, inhibit, or the brake interlock while reverting. Do not enable traction output as part of rollback.
