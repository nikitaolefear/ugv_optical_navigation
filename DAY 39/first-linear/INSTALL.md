# First linear motion — installation

This package is source on the Windows branch only. It is not a rover installer.

Do not copy it to the Raspberry Pi. Do not restart a service. Do not remove `/run/ugv-disarm-policy/inhibit`. Do not send MAVLink, ARM, BRAKE RELEASE, RESET, or ExternalNav. Do not open the Pixhawk or VESC port.

`ProductionMotionAdapter.publish` does not write the Owner file descriptor. `real_output_enabled` stays false, and `enable_real_output()` raises. The duty limit stays ±0.02.

The HMI change is the existing mission panel: readiness, block reasons, target 2.0 m, traveled distance, motion state, brake state, STOP, and completion. It does not add X, Y, or yaw.

A live install is blocked until independent acceptance of this package, an accepted production traction transport, accepted physical brakes, verified optical alignment, accepted HOLD, and a separate operator admission.
