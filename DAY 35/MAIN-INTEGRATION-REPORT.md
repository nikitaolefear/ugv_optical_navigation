# DAY 35 — Main integration report

**Date:** 2026-12-04  
**Operator:** approved merge of accepted results into `main` + push  
**Force push:** NOT used  
**Pi deploy / live install:** NOT performed  

---

## 1. Pre-integration state

| Ref | SHA |
|---|---|
| `origin/main` (pre) | `69e4eec71db3a28427c5c1b738226d2e14569c47` |
| `backup/ugv-day35-pre-main-integration` | `69e4eec71db3a28427c5c1b738226d2e14569c47` (pushed) |
| `feature/ugv-day34-autonomous-prep` | `e39eb8fb2ff4f05490b953b456b6c01cb56d5a92` |
| `fix/ugv-day35-stage-b-stale-socket` | `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` |
| `feature/ugv-day35-optical-acceptance` | `faf7d4e5574c232c7612d0b5e42b91f695beaa3c` |

Working control points (DAY 35):

| Gate | SHA |
|---|---|
| Startup State Check PASS | `e9c2b5b9faac9cdd0e52749b6e0b083c6ee63cbb` |
| Readback/Lua restore PASS | `81fb987e229cd5cd8ea7615d5aa3c35d33f6428f` |
| HOLD admission PASS | `dc2d94baf2018181ba9c78273913a789fa012ada` |
| 35-min HOLD FAIL | `0cd2de451076db9370cc4d9a89a7e998f517ecfd` |
| Original Stage B pin | `58236aa3f0f9617b8a7638d08e29a661df0b56cf` |
| Final accepted Stage B candidate | `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` |
| Optical standalone PASS | `9b633c614c7c410022a2beb78b04ed1d832f4854` |
| Optical absolute accuracy PASS | `55685f6` |
| Optical route visibility PASS | `faf7d4e5574c232c7612d0b5e42b91f695beaa3c` |

---

## 2. Integration procedure

1. Stashed unrelated local hold-35min line-ending dirty files (not committed).
2. Created/pushed `backup/ugv-day35-pre-main-integration` from `origin/main`.
3. Created temporary `integrate/ugv-day35-to-main` from `origin/main`.
4. Merged `feature/ugv-day35-optical-acceptance` (includes day34 tip `e39eb8f`) → commit `33acade70d0d333218134ee19e6a0810ed61aa92`.
5. Merged `fix/ugv-day35-stage-b-stale-socket` → conflicts (see §3) → resolved → commit `88fb8a5a2faa983f7354ac177286978f198f13ad`.
6. Verified Stage B final zip SHA256 and package-member blob equality.
7. Secrets scan (tracked tree): no private keys / credential files found; existing `README_PASSWORD8.md` is policy docs only.
8. Final DAY 35 closeout docs + MANIFEST added on integration tip (this closeout commit).
9. Fast-forward / merge integration into local `main`, push `origin/main` (no force).
10. Create/push final backup `backup/ugv-day35-20261204-cursor`.

---

## 3. Conflict policy (Stage B payload protected)

Conflicts occurred only in documentation / patch-adjacent paths. **No conflict markers inside** `DAY 35/stage-b-final-package/*`, `DAY 33/STAGE-B-SHA256SUMS`, `DAY 33/FILE-MANIFEST.json`, `DAY 31/integration/bundle.py`, or `DAY 31/patches/stale-socket/*`.

| Decision | Paths |
|---|---|
| **THEIRS** (Stage B tip `98d8643`) — members of accepted final package | `DAY 31/WEB-MANUAL-ACCEPTANCE.md`, `DAY 31/integration/USB-POWER-DIAGNOSTICS.md`, `DAY 31/patches/web-manual-service/payload/frontend/brakes.js`, `DAY 32/patches/fc-reboot-safety/README.md`, `DAY 32/patches/fc-reboot-safety/SHA256SUMS`, `DAY 35/STAGE-B-INSTALLATION-RUNBOOK.md` |
| **OURS** (optical/day34 lineage) — not package members | Day 31 install docs/checklists/README; `hmi-nginx-bind` test+SUMS; `hmi-failure` docs/tests/SUMS |

Post-resolve verification: package-member working-tree blobs matched extracted zip contents (`FAIL_COUNT=0`). Outer zip:

- Path: `DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1.zip`
- Size: **147639** bytes
- SHA256: **cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf** — **PASS**

**Accepted Stage B SHA remains** `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` (final candidate) / pin `58236aa3f0f9617b8a7638d08e29a661df0b56cf`. **Main tip is NOT redesignated as a new accepted Stage B SHA.**

---

## 4. Branches preserved

Not deleted (local + remote at integration time):

- `feature/ugv-day34-autonomous-prep`
- `fix/ugv-day35-stage-b-stale-socket`
- `feature/ugv-day35-optical-acceptance`
- `backup/ugv-day35-pre-main-integration`
- `backup/ugv-day35-20261204-cursor` (final)

---

## 5. Result

| Item | Result |
|---|---|
| Main integration | **PASS** (after payload-preserving conflict resolution) |
| Accepted payload integrity | **PASS** |
| Package SHA256 | **PASS** |
| Secrets check | **PASS** (no secrets published) |
| Live Stage B install | **NOT DONE** (still BLOCKED) |
