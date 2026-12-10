# Independent acceptance order

Acceptance is offline. A passing mock run is not clearance for live motion.

1. Check this branch out in a clean worktree. Do not use another agent's worktree.
2. Compare `DAY 39/first-linear/PACKAGE-SHA256.txt` with the zip and with each listed file.
3. Confirm `DAY 34/patches/linear-motion/linear_controller.py` is unchanged and `VESC_DUTY_LIMIT` is still `0.02`.
4. Confirm `DAY 37/stage-d63/candidate/web_hmi/templates/index.html` is unchanged.
5. Confirm `publish` never calls `fd.write`, and `enable_real_output` leaves `real_output_enabled` false.
6. Run `python -m unittest test_first_linear.py` from `DAY 39/first-linear` with no Pixhawk, VESC, or rover connection.
7. Run the two existing HMI checks that read the mission panel: `test_index_keeps_brakes_stop_and_hides_mission_pose` and `test_prepare_stop_and_no_resume_after_reconnect` in `DAY 37/stage-d63/test_exact_baseline.py`.
8. Stop. Do not install, arm, release the brake, or start a mission.

D6.12 (`a18bb6037dfaa5da47cf3d584898c4f507de5b70`, checkpoint `21e273120d89585a742c094e0e1cf136b79a21f6`) has targeted startup evidence and no independent acceptance. This package does not accept D6.12.
