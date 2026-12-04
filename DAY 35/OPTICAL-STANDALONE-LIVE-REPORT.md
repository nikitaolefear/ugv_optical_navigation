# DAY 35 — Standalone live optical navigation acceptance

**Branch:** `feature/ugv-day35-optical-acceptance`  
**Stage B candidate (unchanged):** `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`  
**Host:** `ugvs2@192.168.110.60`  
**UTC capture:** 2026-12-04 ~15:38–15:39  
**Private full run (Windows):** `C:\Users\user\Documents\UGV-Day35-secure-20261204\optical-standalone\run\`  
**Publishable summary/plots:** `DAY 35/optical-standalone/`

## Operator / safety

| Item | Status |
|---|---|
| Operator admission | Task charter for DAY 35 standalone optical (this session) |
| Physical isolation / APPLY / fixture | **Not re-acknowledged in-chat before capture** — capture was observe-only, no motion, no Owner restart, no ARM/RELEASE |
| Platform moved | **NO** |
| ExternalNav TX | **OFF** (`tx_enabled=false`, `sent=0` throughout) |

## Method (Pixhawk-independent)

1. Owner already held the camera (`camera_thread_alive=true`) — **no second camera process**.  
2. Polled existing `http://127.0.0.1:8084/api/externalnav` for 60 s @ 20 Hz.  
3. `pose_tap` **absent** on this Owner build; used published `optical_measurement` + existing `aruco_active_marker_selector_v8` compose + `pose_transform_2d.camera_to_rover_pose` (same transforms as `owner_optical_worker`).  
4. No Stage B install, no Owner restart, no Lua/param/VESC/map/calibration changes.

## Camera

| Field | Value |
|---|---|
| Model | **hm2131l** (SkyPulse HM2131L) via libcamera/`Picamera2.global_camera_info` |
| Status | Available; held by Owner optical thread |
| Resolution (configured) | **1280×720** (`rover_config.json` + worker gate) |
| Valid pose rate (this poll) | **20.02 Hz** (1200/1200 samples / 59.95 s) |
| Calibration | `camera_calibration_fisheye.npz` present; loaded by Owner optical path |

## Markers / map

| Field | Value |
|---|---|
| Detected IDs (session) | **23** only |
| Map IDs | 23, 24, 25 (`HOME_FRONT_DATUM`) |
| Map compliance | **YES** (23 ∈ map) |
| Control frames with overlays | **BLOCKED** — camera owned by Owner; no snapshot API |

## Stationary optical pose (WORLD_FLU via existing transforms)

| Metric | Value |
|---|---|
| Mean X/Y/YAW | **−0.0296 m / +0.0831 m / −1.78°** |
| X jitter peak–peak | **0.0099 m** (limit ref 0.10 m) |
| Y jitter peak–peak | **0.0096 m** (limit ref 0.10 m) |
| YAW jitter peak–peak | **0.269°** (limit ref 5°) |
| X/Y/YAW RMS jitter | 0.0015 m / 0.0012 m / 0.032° |
| Gaps > 0.2 s | **0** |
| Jumps > 0.10 m | **0** |
| Valid fraction | **1.0** |

Limits from `DAY 34/prep/OPTICAL-2M-CARD.json` + `manual-2m/ACCEPTANCE.md` (stationary interpretation of gap/jump/yaw-drift envelopes; along/cross-track apply to future 2 m roll).

## Absolute accuracy

| Field | Value |
|---|---|
| Physical reference X/Y/YAW | **Not provided** |
| Absolute position error | **UNKNOWN** |
| Note | Optical mean is near HOME (~0,0). Operator survey required before PASS |

## Future 0→2→0 control points (map; no motion)

From marker map / OPTICAL-2M-CARD checkpoints: **0.0 / 0.5 / 1.0 / 1.5 / 2.0 m** along corridor. Markers at map X≈2.5 / 5.0 / 7.5 m (IDs 23/24/25). Physical roll **not** executed.

## Defects / blockers

1. **`pose_tap` not exposed** — world pose derived from `optical_measurement` via existing modules (documented; no new nav architecture).  
2. **Annotated frames unavailable** without second camera grab.  
3. **Absolute accuracy UNKNOWN** without operator tape/survey.  
4. Live Stage B / USB-Pixhawk instability unchanged (out of scope).

## Verdicts

| Gate | Result |
|---|---|
| Camera acceptance | **PASS** |
| Optical localization (stationary) | **PASS** |
| Absolute accuracy | **UNKNOWN** |
| Ready for optical 2 m | **PREP READY** — stationary optical OK; rolling 2 m still needs explicit motion admission + physical marks; do not auto-run integrated 2 m |
| Raspberry Pi modified | **NO** (temp `/tmp` recorder removed) |
| Pixhawk modified | **NO** |
