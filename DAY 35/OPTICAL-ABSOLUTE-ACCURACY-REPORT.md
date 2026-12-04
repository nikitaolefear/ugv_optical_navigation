# DAY 35 — Optical absolute accuracy

**Status:** **WAITING FOR OPERATOR TAPE MEASUREMENTS**  
**Branch:** `feature/ugv-day35-optical-acceptance`  
**Prior optical SHA:** `9b633c614c7c410022a2beb78b04ed1d832f4854`  
**Stage B (unchanged):** `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`

Absolute accuracy remains **UNKNOWN** until physical X/Y/YAW are supplied. No PASS without those values.

---

## 1. Coordinate system (from live map + existing docs — not invented)

| Item | Definition |
|---|---|
| Frame name | `HOME_FRONT_DATUM` (`marker_map.json` v2) |
| Units | metres, degrees |
| +X | Forward along the corridor / rover forward when yaw ≈ 0 |
| +Y | Left |
| +Z | Up (planar pose uses Z≈0) |
| Origin (0,0) | Floor mark **HOME** — coincides with the floor projection of the rover **front-frame datum** when the rover is in the HOME pose |
| Yaw = 0 | Rover forward axis aligned with +X (FLU). Positive yaw toward +Y (left) |
| Marker ID23 (map) | **x = 2.500 m, y = 0.000 m, z = 0**, yaw **−90°**, floor, side **0.283 m** |
| Rover reference point for optical X/Y | **FRONT DATUM** — centre of the **front edge of the rigid frame** (without bumper), projected vertically to the floor |
| Bumper (do **not** use as datum) | Separate overhang historically ~0.060 m ahead of the frame — ignore for this survey |
| Camera → rover (active `pose_transform_2d.py`) | Camera centre in rover FLU: **X = −0.4817 m** (aft of front datum), **Y = +0.4724 m** (left); yaw offset **−7.03°** (camera heading − rover heading). Used by software only — **do not re-measure for this acceptance unless asked** |

Last optical mean (stationary, marker 23): **X = −0.0296 m, Y = +0.0831 m, YAW = −1.78°** (for later comparison only).

```text
  +Y (left)
   ^
   |
   |     HOME (0,0)     ID23 centre (2.50, 0)
   O--------------------◆==================► +X (forward / corridor)
   |  front-datum floor
   |  projection when HOME
   |
   Rover body (top view, yaw≈0):  rear ●====[frame]====| front datum
                                      camera roughly aft-left of front datum
```

Acceptance limits (unchanged): along ≤ **0.10 m**, cross ≤ **0.10 m**, yaw ≤ **5°**  
(`OPTICAL-2M-CARD.json` / `manual-2m/ACCEPTANCE.md`).

---

## 2. Operator instruction — tape survey (rover **stationary**)

**Safety first (reply with YES/NO before numbers):**  
traction isolated · both brakes APPLY · no ARM/RELEASE · platform not moved · ExternalNav TX stays OFF.

**Tools:** tape (≥3 m), chalk/tape marks, optional plumb line / square, protractor or angle app for yaw (±1° ok).

### Step A — Find HOME origin on the floor

1. Locate the physical **HOME** floor mark used for this bench (same mark as map origin).  
2. If the mark is missing: stop and report `HOME_MARK=MISSING` — do not invent a new origin.  
3. Record: `HOME_MARK=FOUND` and a short description (e.g. “tape cross on floor at …”).

### Step B — Rover front datum on the floor

1. On the rover, find the **front edge of the rigid frame** (not the bumper). Mark its centre on the longitudinal axis.  
2. Drop a plumb (or careful vertical) from that point to the floor → point **O_R**.  
3. Measure with tape from **HOME** to **O_R**:  
   - Distance along the corridor axis toward ID23 → **physical X** (metres, + if O_R is toward ID23 / +X).  
   - Distance left/right of the corridor axis → **physical Y** (+ left, − right).  
4. Estimate yaw of the rover centreline relative to the corridor +X axis: **physical YAW** in degrees (+ left / toward +Y).  
5. Write uncertainty: e.g. tape ±5 mm, yaw ±1°.

### Step C — Confirm ID23 (map check only)

1. Measure floor distance from **HOME** along the corridor to the **centre of ID23**.  
2. Expected map value: **2.50 m** on centreline (y≈0).  
3. Record measured distance and lateral offset of the marker centre.  
4. Do **not** move the marker. If far from 2.50 m, report the measured value — map will not be edited in this task.

### Step D — Reply format (copy/paste)

```text
SAFETY: traction_isolated=YES/NO brakes_APPLY=YES/NO moved=NO
HOME_MARK=FOUND/MISSING
physical_X_m=...
physical_Y_m=...
physical_YAW_deg=...
uncertainty_xy_m=0.005
uncertainty_yaw_deg=1.0
ID23_distance_from_HOME_m=...
ID23_lateral_m=...
notes: ...
```

After this reply, Cursor will take a **fresh** observe-only optical sample (no Owner restart, no second camera) and fill section 3.

---

## 3. Comparison (empty until operator data)

| Quantity | Value |
|---|---|
| Physical X/Y/YAW | *pending* |
| Fresh optical X/Y/YAW | *pending* |
| X error | *pending* |
| Y error | *pending* |
| Horizontal error √(ex²+ey²) | *pending* |
| YAW error | *pending* |
| Absolute accuracy | **UNKNOWN** |

---

## 4. Optical 2 m route prep (no motion)

Checkpoints along +X from confirmed HOME: **0.0 / 0.5 / 1.0 / 1.5 / 2.0 m**, reverse same path without turn (per `OPTICAL-2M-CARD`). Marker 23 at 2.5 m remains ahead of the 2 m mark. **Physical roll not started.**

---

## 5. Explicit non-actions this step

No new code · no Stage B install · no Owner restart · no map/calib change · no ARM/RELEASE/motion · no ExternalNav TX · Absolute accuracy **not** PASS.
