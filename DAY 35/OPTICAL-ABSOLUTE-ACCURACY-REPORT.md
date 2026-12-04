# DAY 35 — Optical absolute accuracy

**Status:** **COMPLETE — position absolute accuracy PASS** (per-axis gates)  
**Branch:** `feature/ugv-day35-optical-acceptance`  
**Prior optical SHA:** `9b633c614c7c410022a2beb78b04ed1d832f4854`  
**Stage B (unchanged):** `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`

Private raw: `C:\Users\user\Documents\UGV-Day35-secure-20261204\optical-standalone\absolute\`  
Publishable comparison: `DAY 35/optical-standalone/absolute_comparison.json`

---

## 1. Coordinate system (unchanged)

| Item | Definition |
|---|---|
| Frame | `HOME_FRONT_DATUM` |
| Rover reference | Front rigid-frame edge → floor (FRONT DATUM) |
| Marker ID23 (map) | (2.50, 0.00) m, yaw −90°, side 0.283 m |
| Units | m, deg; +X forward, +Y left |

---

## 2. Safety (before fresh capture)

```text
SAFETY: traction_isolated=YES brakes_APPLY=YES moved=NO ExternalNav_TX=OFF
```

Confirmed by operator immediately before live sample. No motion, no ARM/RELEASE, Owner not restarted.

---

## 3. Operator physical survey

| Quantity | Value |
|---|---|
| physical_X_m | **+0.030** (front datum 3 cm closer to marker than HOME) |
| physical_Y_m | **0.000** |
| physical_YAW_deg | **0.0** (parallel to corridor) |
| Measurement uncertainty | **Not separately confirmed** |
| ID23 distance from front datum | **2.47 m calculated** (2.50 − 0.03); **not independently taped** |

---

## 4. Fresh optical sample

Method: existing observe-only `/api/externalnav` + `optical_measurement` → v8 compose + `pose_transform_2d` (no second camera, TX off).  
Duration: **5 s**, **100/100** valid, ~20 Hz, marker **23** only.

| Quantity | Value |
|---|---|
| optical_X_m (mean) | **−0.0356** |
| optical_Y_m (mean) | **+0.0933** |
| optical_YAW_deg (mean) | **−3.53** |
| ExternalNav TX | **OFF** (`sent=0`) |

---

## 5. Comparison (optical − physical)

| Metric | Value | Gate | Result |
|---|---|---|---|
| X error \|ΔX\| | **0.0656 m** | ≤ 0.10 m | **PASS** |
| Y error \|ΔY\| | **0.0933 m** | ≤ 0.10 m | **PASS** |
| Horizontal √(ΔX²+ΔY²) | **0.114 m** | reported only (gates are per-axis) | — |
| YAW error \|Δψ\| | **3.53°** | ≤ 5° | **PASS** |

Signed errors (optical − physical): ΔX = −0.0656 m, ΔY = +0.0933 m, Δψ = −3.53°.

No calibration/map/transform auto-correction applied.

---

## 6. Separation: pose vs map geometry

| Gate | Verdict |
|---|---|
| Absolute **pose** vs operator FRONT DATUM survey | **PASS** (X/Y/YAW per tasked limits) |
| Independent **marker-map** geometry (ID23 taped from HOME) | **UNKNOWN** — 2.47 m is arithmetic only |

---

## 7. Optical 2 m prep (no motion)

Checkpoints 0 / 0.5 / 1.0 / 1.5 / 2.0 m along +X remain documented. **Physical roll not started.**

---

## 8. Verdicts

| Item | Result |
|---|---|
| Absolute accuracy (pose) | **PASS** |
| Marker map physical verification | **UNKNOWN** |
| Ready for optical 2 m | **PREP READY** — needs separate motion admission; not auto-started |
| Raspberry Pi / Pixhawk / Stage B modified | **NO** |
