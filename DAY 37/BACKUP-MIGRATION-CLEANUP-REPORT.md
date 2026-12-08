# DAY 37 — backup migration and disk cleanup record

Date: 08.12.2026.

This file records the completed Windows backup migration and the cleanup figures supplied by the agent reports. It does not contain archive bytes, the Git pack, private logs, or the Windows backup tree. The Raspberry Pi was not contacted for this record, and the protected recovery sets were not hashed again after cleanup.

## Migration

- Result: PASS.
- Total transferred: 12154820191 bytes.
- Windows backup: `C:\Users\user\Documents\UGV-Day37-secure-20261208\pi-backup-migration\`
- Manifest: `BACKUP-MIGRATION-MANIFEST.json` in that directory.
- SHA256 and inventory verification: PASS.
- Sample restore: PASS.
- Sources on the Pi were not deleted as part of the copy. Host-key checking stayed on.

The two historical UGV_PAUSE sets were copied separately. They are not duplicates. File-level comparison found 414 identical hashes, 7 shared paths with different content, and 108 files present only in the later set.

## Historical SOURCE_MANIFEST drift

Both UGV_PAUSE copies contain the same nested `SOURCE_MANIFEST.json` mismatches against files stored beside them:

- `ugv-bench-frontend.LP7XSm`: 71 matched, 7 mismatched.
- `ugv-bench-prepared.SUuqmH`: 68 matched, 10 mismatched.
- `ugv-main-rbac-test.xHDxVt`: 73 matched, 5 mismatched.

This drift is not declared fixed. The sets' own `SHA256SUMS` matched the files that were copied.

## Cleanup record

Recorded from the supplied agent report. Not re-measured here.

- Disk cleanup: PASS.
- Approved deleted paths: 8/8.
- Actual reclaimed: 6580760576 bytes.
- Disk usage: 100% to 78%.
- Available space: 6.13 GiB.
- Owner MainPID: 963.
- Owner NRestarts: 0.
- HTTPS `/login`: 200.
- Pi Git HEAD unchanged: `ab31cad0a248bd0346edc32726a6d83f75efa811`.

Protected recovery sets remained on the Pi. No second hash pass was run after the cleanup.
