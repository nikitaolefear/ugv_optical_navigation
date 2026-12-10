# UGV — FULL LIFETIME PROJECT STATISTICS

Date: 10.12.2026.

This count covers the whole readable life of the project, from the first Git commit through the current local and `origin` refs. The earlier Day 1–Day 39 boundary is not used. Historical bodies are kept apart from the trees that are current now.

The count is read-only. No Raspberry Pi connection, no production-code edit, and no file deletion. `cloc` is not installed. Each physical line is classified once as code, comment, or blank. A trailing comment stays on its code line. Python docstrings count as comments. Net lines are the code class. They are not a raw count of every physical line.

## Sets

| Set | What it is | Anchor |
|---|---|---|
| A | Current `main` | `da29dd7d69333b7055c2aa26d1040a291973d80e` |
| B | Newest product development tree | `feature/ugv-day39-hold-recorder-preparation` at `b47d26a3a1e0f9e4bb58203f1999db31f5ea1f12` (10.12.2026 16:01 +0200) |
| C | Every distinct included body from Git history plus readable local copies | exact SHA256 duplicates counted once |
| D | Commit churn across that history | additions, deletions, commits, branches |

The statistics branch is newer than B by the statistics commit only. It is not used as B, so this report is not counted inside the current product tree. Its already committed predecessor is part of set C and set D because it is in Git history.

## Time

| Measure | Value |
|---|---|
| Earliest confirmed development | 2026-10-14 12:57:30 UTC, commit `0cca5f22ca37677d0aa4c006aef2769764c6613f`, “Initial UGV optical navigation setup” |
| Latest counted commit | 2026-12-10 16:13:42 +0200 |
| Calendar life, inclusive | 58 days (14 October 2026 through 10 December 2026) |
| Days with a commit | 26 |
| Average inserted lines on an active day | 12,736 |

The earliest author date and the earliest committer date are the same instant. Readable backup filenames begin on 16 October 2026, which is later. No earlier source date was confirmed.

The 26 active days are 14, 16, 19, 21, 22, 26, 27 and 28 October; 2, 13, 16, 17, 24, 25, 26, 27, 29 and 30 November; 1, 2, 3, 4, 7, 8, 9 and 10 December 2026.

## A, B, and C

| Measure | A main | B newest development | C lifetime, unique bodies |
|---|---:|---:|---:|
| Included files | 757 | 845 | 2,011 |
| Unique files by SHA256 | 710 | 794 | 2,011 |
| Directories | 117 | 145 | 424 |
| Unique size | 4,510,530 B (4.30 MiB) | 5,168,313 B (4.93 MiB) | 16,049,419 B (15.31 MiB) |
| Executable source files | 293 | 332 | 868 |
| Physical lines of executable source | 53,455 | 64,019 | 165,528 |
| Net lines of code | 44,608 | 53,935 | 142,529 |
| Comment lines | 2,220 | 2,407 | 5,215 |
| Blank lines | 6,627 | 7,677 | 17,784 |
| Own net code, tests removed | 33,705 | 40,157 | 107,006 |
| Executable test files | 80 | 90 | 221 |
| Test net lines | 10,903 | 13,778 | 35,523 |
| Markdown files | 252 | 291 | 658 |
| Report Markdown files | 75 | 97 | 236 |
| Documentation lines | 12,675 | 14,815 | 35,954 |
| Documentation words | 112,688 | 133,868 | 312,269 |
| Configuration files | 48 | 49 | 201 |
| Configuration data lines | 5,082 | 5,118 | 36,404 |

Own net code is executable net lines minus test net lines. Documentation and JSON, Parm, Conf, systemd, and sudoers data are not part of net code. YAML and SQL have no included files. Set C adds distinct historical versions and local copies that are not in the current trees. It is an inventory, not one running codebase.

Of the 2,011 lifetime bodies, 1,583 come from the canonical Git object store. The other 428 are exact-content additions from local trees that GitHub history does not already contain: the 23 November untracked archive (251), the Day 31–39 Windows copies outside the unread archives (116), `scripts` (18), the `work` repository (17), `web-ready` (15), `pi-ref` (5), `d63-isolated` (3), and three untracked worktree files. The 12 November desktop tree was examined (140 source-like files) and added nothing, because those bytes are already in Git.

## Languages

Executable files. Configuration is separate.

### B — newest development

| Language | Files | Net code | Comments | Blank |
|---|---:|---:|---:|---:|
| Python | 238 | 45,653 | 2,149 | 7,246 |
| JavaScript | 21 | 3,217 | 52 | 133 |
| Lua | 18 | 2,312 | 104 | 123 |
| Bash | 32 | 1,946 | 98 | 161 |
| HTML | 18 | 615 | 0 | 5 |
| PowerShell | 3 | 113 | 2 | 6 |
| CSS | 2 | 79 | 2 | 3 |
| SQL | 0 | 0 | 0 | 0 |

### C — lifetime unique bodies

| Language | Files | Net code | Comments | Blank |
|---|---:|---:|---:|---:|
| Python | 659 | 123,706 | 4,713 | 16,967 |
| JavaScript | 53 | 7,850 | 135 | 267 |
| Lua | 33 | 4,802 | 183 | 228 |
| Bash | 65 | 4,161 | 173 | 279 |
| HTML | 48 | 1,726 | 0 | 23 |
| CSS | 7 | 171 | 9 | 14 |
| PowerShell | 3 | 113 | 2 | 6 |
| SQL | 0 | 0 | 0 | 0 |

Main’s executable mix is unchanged from the previous count: Python 37,288 net, JavaScript 2,451, Lua 2,312, Bash 1,946, HTML 419, PowerShell 113, CSS 79.

## Ten largest components

Ranked by net executable lines in set C. The same rules put each non-documentation file in one component. File counts also include configuration and other text assigned to that area. Set B is the current development tree and is not added on top of C.

| Rank | Component | C files | C net code | B net code |
|---:|---|---:|---:|---:|
| 1 | Safety systems | 229 | 36,119 | 6,235 |
| 2 | Automated tests | 225 | 35,523 | 13,778 |
| 3 | Optical navigation | 74 | 15,798 | 11,313 |
| 4 | Other | 418 | 10,308 | 3,536 |
| 5 | HMI backend | 49 | 8,616 | 3,545 |
| 6 | Brake control | 50 | 7,214 | 3,404 |
| 7 | Pixhawk integration | 93 | 7,005 | 2,797 |
| 8 | Mission controller | 35 | 6,038 | 3,023 |
| 9 | Owner runtime | 39 | 5,180 | 1,462 |
| 10 | Installation / rollback | 30 | 4,855 | 2,811 |

HMI frontend (3,058 net in C, 863 in B) and diagnostic tools (2,815 in C, 1,168 in B) are smaller than these ten. Frontend is smaller because disarm, brake, and mission scripts are counted in those subsystems. Other is early operator code, patches, and notes that do not match a named subsystem. The safety and test totals in C are large because distinct historical bodies are kept, not because that much safety code is active at one commit.

## Largest own source file

The largest executable body in the lifetime inventory is `owner/stop_latch_test/hold_runner.py` from the local `work` repository: Python, 880 net lines, 961 physical lines, 57,200 bytes. It is classified with safety systems.

The largest executable body in the current development tree is the older copy at `DAY 37/stage-d63/candidate/owner/stop_latch_test/hold_runner.py`: 845 net lines, 921 physical lines, 54,285 bytes. The project is split across many modules. No single current file holds a large share of the 53,935 net lines.

## D — historical work

| Measure | Value |
|---|---|
| Unique commits | 328 |
| Canonical repository commits | 321 |
| Additional commits only in `web-ready` | 1 (2,143 inserted) |
| Additional commits only in `work` | 6 (11,622 inserted, 37 deleted) |
| Inserted lines | 331,131 |
| Deleted lines | 7,877 |
| Added plus deleted | 339,008 |
| Binary numstat rows omitted | 18 in the canonical history |
| Local branches | 56 |
| `origin` branches, excluding `origin/HEAD` | 81 |
| Unique branch names | 83 |
| Backup branches | 23 |
| Feature branches | 44 |

A modified line is one deletion plus one insertion. There is no third count of “changed” lines beyond that. Inserted and deleted lines visit each commit once. Merge commits are not expanded with `-m`.

In the canonical history, 14 commits of at least 5,000 insertions contain 222,702 lines, 70.2 percent of the 317,366 canonical insertions. The ten largest commits contain 60.0 percent. Those commits are snapshot, package, and tree imports. They are not 14 days of line-by-line typing.

## Person-hours

This is an estimate, not a timesheet.

Commit times were grouped by author identity. A new session starts after a gap of more than two hours. A session lasts at least 30 minutes, otherwise the span from its first commit to its last plus 15 minutes. That produces 40 sessions, 64.7 hours if every author name is added, and 55.9 hours on the wall clock after overlapping names are merged. The names in the history are the operator, Cursor, Codex, and snapshot identities. They are not seven separate workers. The wall-clock figure, about 56 hours, is the better floor for time adjacent to commits.

That floor misses work with no commit: hardware checks, review, and the time represented inside a large snapshot commit. It is only the time clustered around the recorded commits.

A second illustration uses the 26 active days. If each of those days contained 4 to 8 hours of operator attention, the band is 104 to 208 hours. Nothing in Git records which of those lengths occurred.

Inserted lines were not divided by a lines-per-hour rate. Because about 70 percent of canonical insertions sit in 14 large commits, that division would describe copy volume, not labor.

## What was excluded

Virtual environments, `node_modules`, Python cache, images, video, calibration binaries, sealed zip and tar duplicates already represented as source, extracted installer `bundle/` trees, the extracted Stage B package, the Day 28 snapshot directory when its bytes already exist elsewhere, generated `.jsonl`, `.log`, `.out`, and measurement `.csv` files, and filenames matched as private data. `DAY 34/prep/vendor/` remains included. It is project code.

Private file contents and credential paths are not copied into this report.

## Completeness limits

These materials were seen and not fully counted.

- Six temporary Pi packs under the Day 38 Windows copy, about 4.4 GiB, start with a Git `PACK` header and fail `git index-pack` with an early end of file. They are truncated. Their objects were not read.
- The Pi home backup tarballs were not unpacked: `ugv_backup_20261116_120313.tar.gz` (717 MB), `UGV_BACKUP_20261123.tar` (738 MB), `ugv_optical_navigation_backup_20261027.tar.gz` (351 MB), `UGV_PAUSE_20261124_120022.tar` (1.47 GB), `UGV_PAUSE_20261124_162733.tar` (1.47 GB), and `ugv1-private-backups/20261113T164847Z.tar` (1.08 GB). The matching restore directories contain only small sample binaries, not the archive contents.
- `Desktop\UGV_BACKUP_20261123\repository.bundle` points at `1eafb0b6ac0141b4501f4943935707698f9c4487`, which is already in the canonical history. Its untracked archive was scanned for source-like members and contributed the 251 new bodies above.
- `Desktop\UGV_backup_20261112\ugv_optical_navigation` has an empty Git object and cannot be queried as a repository. Loose source files beside it were hashed and were already in Git.
- `C:\Users\user\.git` is an empty unrelated repository and was not counted.
- Frame directories and generated measurement tables in the 12 November desktop tree were not treated as source.
- Anything that exists only inside the unread packs or the unpacked Pi tarballs is missing from set C. The earliest confirmed date cannot be moved earlier than 14 October 2026 from those unread archives.
