# DAY 35 — Optical route visibility (offline geometric)

**Branch:** `feature/ugv-day35-optical-acceptance`  
**Scope:** Calculated FOV / range / pixel size on route **0 → 2 → 0 m**, yaw fixed **0°**, Y=0 (OPTICAL-2M-CARD checkpoints).  
**Not:** live marker recognition, HMI, Stage B, motion.

Machine detail: `DAY 35/optical-standalone/route_visibility.json`  
Private copy: `Documents\UGV-Day35-secure-20261204\optical-standalone\route_visibility.json`

## Inputs used (no invention)

| Source | Used |
|---|---|
| `marker_map.json` | ID23/24/25 positions (m) |
| `pose_transform_2d.py` | Camera offset X/Y, yaw offset |
| `rover_config.json` / DAY27 front-datum | Camera height **1.215 m**, pitch-down **~25°** |
| `camera_calibration_fisheye.npz` K | fx/fy/cx/cy for **1280×720** (pinhole on rectifying K) |
| Marker side | **0.283 m** |
| OPTICAL-2M-CARD | Checkpoints 0 / 0.5 / 1.0 / 1.5 / 2.0 m |

## Model limits (missing / approximate)

- **Pitch** is not in `pose_transform_2d`; taken from config/docs (~25°). Sign chosen so HOME geometry places ID23 in-frame (matches live HOME detection of ID23).  
- **Fisheye** residual after K not modeled → pixel (u,v) approximate.  
- **Marker facing** (ArUco orientation) **not** simulated.  
- **Obstacles / clearance** — **UNKNOWN** (not in card).  
- Calculated visibility ≠ confirmed recognition.

HFOV ≈ **56.9°**, VFOV ≈ **34.0°** (from K).

## Forward route (Y=0, YAW=0°)

Camera XY from front-datum + planar extrinsics; optical RDF projection.

| Rover X | Expected in FOV (calc.) | Notes (dist / ~px side for in-FOV) |
|---|---|---|
| **0.0 m** | **23, 24** | 23: 3.25 m / ~103 px; 24: 5.64 m / ~61 px; 25: out (v margin) |
| **0.5 m** | **23, 24** | 23: 2.80 m / ~120 px; 24: 5.15 m / ~66 px |
| **1.0 m** | **23, 24** | 23: 2.37 m / ~142 px; 24: 4.67 m / ~73 px |
| **1.5 m** | **23, 24** | 23: 1.97 m / ~176 px; 24: 4.19 m / ~81 px |
| **2.0 m** | **24, 25** | **23 leaves FOV** (too near / large); 24: 3.72 m / ~90 px; 25: 6.13 m / ~56 px |

## Reverse route (no turn, yaw still 0°)

Same body heading while revisiting X=2→0 → **same predicted visibility** as forward at each X.

## Transitions / blind zones

| Topic | Result |
|---|---|
| Marker transitions | **23+24** dominate 0–1.5 m; near **2.0 m** ID23 drops, **25** enters with 24 (calc. handoff region) |
| Blind checkpoints | **None** in this pinhole model (every X has ≥1 marker in FOV) |
| Potential risk | Handoff / loss of 23 near 2 m; ID25 only marginal until end of leg; facing/occlusion unmodeled |
| Min distance (in-FOV samples) | **1.97 m** (ID23 @ X=1.5) |
| Min projected side (in-FOV) | **~56 px** (ID25 @ X=2.0) |
| Physical clearance | **UNKNOWN** |

## Continuity verdict

| Gate | Result |
|---|---|
| Predicted localization continuity (geometric) | **Plausible continuous** under assumptions — no empty FOV at checkpoints |
| Calculated route visibility | **PASS** *(geometric only; pitch/docs-dependent)* |
| Physical optical 2 m acceptance | **PENDING** |

Live anchor: HOME absolute-accuracy session **did** see ID23 — consistent with this pitch≈25° model at X≈0, not a substitute for a rolling 2 m recognition test.

## Non-actions

No live capture · no new modules · no map/calib/HMI/Stage B/Pi/Pixhawk/VESC changes · no TX/ARM/RELEASE/motion.
