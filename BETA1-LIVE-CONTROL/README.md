# Beta 1.0 LIVE Control — local integration only

Frontend pin: `e657c9a24216c80e49813adb1e38959b6ea2d439`.
Backend pin: `80dba582cad82d95546b1b6e45725ae040a71e2d`.

This package does not install services, access the Pi, use serial, or open a
physical Owner channel. It contains two separate local paths:

1. `python BETA1-LIVE-CONTROL/run_local_mission.py` runs the existing
   `LinearMotionController` and an in-process mock plant on `0 → 2 → 0 m`.
   The reversal requires zero measured mock speed. Results stay in the CLI
   and never enter LIVE_CONTROL telemetry or acknowledgements.
2. With Flask installed, `python -m unittest discover -s BETA1-LIVE-CONTROL`
   exercises the backend and actual frontend proxy on ephemeral loopback
   ports, with temporary credentials and data. Command refusals are expected.

The physical profile remains unadmitted. Neither the simulated route nor a
successful local test constitutes physical localization, delivery, or movement.
