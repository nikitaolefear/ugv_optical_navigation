# DAY 39 — Project statistics

Date: 10.12.2026.

Read-only count of the local Windows repository. No Raspberry Pi connection, no production-code edit, and no checkout of another agent's worktree.

`cloc` is not installed on this machine. The figures below come from a local counter that classifies each physical line once, in the same way `cloc` does: blank, comment-only, or code. A line with code and a trailing comment counts as code. Python docstrings count as comments through the standard-library tokenizer. These code figures are net lines, not a raw count of every physical line.

## Sets

| Set | Meaning | Commit |
|---|---|---|
| A | Current `main` | `da29dd7d69333b7055c2aa26d1040a291973d80e` |
| B | Latest named development checkpoint, `backup/ugv-day38-20261209-cursor` | `21e273120d89585a742c094e0e1cf136b79a21f6` |
| C | Every distinct included blob reachable from any local or `origin` ref | all 320 commits |

`feature/ugv-day39-hold-recorder-preparation` at `b47d26a3a1e0f9e4bb58203f1999db31f5ea1f12` (10.12.2026 16:01 +0200) is newer than B, but it is not a descendant of the Day 38 checkpoint and it belongs to a separate worktree. It is not set B. Its unique contents are included in set C. That worktree was not checked out or modified.

Set A and set B deduplicate by SHA256 inside the tree. Two tracked copies of the same bytes count as two files and as one unique file. Line totals use the unique body once. Set C counts each distinct body once. Different historical versions are different bodies, so set C is an inventory of distinct materials. It is not concurrent production code. Active production figures are A and B.

## Headline

| Measure | A main | B checkpoint | C unique inventory |
|---|---:|---:|---:|
| Included files | 757 | 839 | 1,582 |
| Unique files by SHA256 | 710 | 788 | 1,582 |
| Directories holding included files | 117 | 145 | 233 |
| Included size, raw sum | 4,865,569 B | 5,528,853 B | 10,646,043 B |
| Included size, unique bytes | 4,510,530 B | 5,134,476 B | 10,646,043 B |
| Executable source files | 293 | 333 | 664 |
| Physical lines of executable source | 53,455 | 65,002 | 130,893 |
| Net lines of code | 44,608 | 54,810 | 111,487 |
| Comment lines | 2,220 | 2,425 | 4,469 |
| Blank lines | 6,627 | 7,767 | 14,937 |
| Executable test files | 80 | 90 | 197 |
| Test net lines | 10,903 | 13,827 | 31,194 |
| Test physical lines | 12,660 | 15,946 | 35,610 |
| Markdown files | 252 | 283 | 603 |
| Report Markdown files | 75 | 93 | 222 |
| Documentation lines | 12,675 | 14,229 | 32,267 |
| Documentation words | 112,688 | 126,334 | 280,473 |
| Configuration files | 48 | 49 | 100 |
| Configuration data lines | 5,082 | 5,118 | 12,032 |

Unique sizes: A 4.30 MiB, B 4.90 MiB, C 10.15 MiB. Configuration data lines are not included in net lines of code. Documentation lines are not included in net lines of code.

## Languages

Executable files only. JSON, YAML, and the other configuration kinds follow in the next table. YAML and SQL have no included files in any set.

### A — main

| Language | Files | Net code | Comments | Blank |
|---|---:|---:|---:|---:|
| Python | 208 | 37,288 | 1,974 | 6,229 |
| JavaScript | 16 | 2,451 | 40 | 100 |
| HTML | 14 | 419 | 0 | 5 |
| CSS | 2 | 79 | 2 | 3 |
| Lua | 18 | 2,312 | 104 | 123 |
| Bash | 32 | 1,946 | 98 | 161 |
| PowerShell | 3 | 113 | 2 | 6 |
| SQL | 0 | 0 | 0 | 0 |

### B — development checkpoint

| Language | Files | Net code | Comments | Blank |
|---|---:|---:|---:|---:|
| Python | 238 | 46,449 | 2,167 | 7,330 |
| JavaScript | 22 | 3,296 | 52 | 139 |
| HTML | 18 | 615 | 0 | 5 |
| CSS | 2 | 79 | 2 | 3 |
| Lua | 18 | 2,312 | 104 | 123 |
| Bash | 32 | 1,946 | 98 | 161 |
| PowerShell | 3 | 113 | 2 | 6 |
| SQL | 0 | 0 | 0 | 0 |

### C — unique contents

| Language | Files | Net code | Comments | Blank |
|---|---:|---:|---:|---:|
| Python | 509 | 96,586 | 4,034 | 14,239 |
| JavaScript | 42 | 6,901 | 125 | 259 |
| HTML | 29 | 971 | 0 | 5 |
| CSS | 5 | 155 | 8 | 11 |
| Lua | 28 | 4,085 | 159 | 193 |
| Bash | 48 | 2,676 | 141 | 224 |
| PowerShell | 3 | 113 | 2 | 6 |
| SQL | 0 | 0 | 0 | 0 |

### Configuration data

Not executable code. Non-blank lines are data lines. No YAML files are present.

| Kind | A files | A data lines | B files | B data lines | C files | C data lines |
|---|---:|---:|---:|---:|---:|---:|
| JSON | 37 | 2,277 | 38 | 2,313 | 77 | 9,037 |
| Parm | 3 | 2,765 | 3 | 2,765 | 3 | 2,765 |
| Conf | 6 | 26 | 6 | 26 | 14 | 117 |
| systemd unit | 1 | 12 | 1 | 12 | 5 | 111 |
| sudoers | 1 | 2 | 1 | 2 | 1 | 2 |
| YAML | 0 | 0 | 0 | 0 | 0 | 0 |

## Components

Each included non-documentation file is assigned to one component. File counts include executable files, configuration, and other text. Code, comment, and blank figures are executable lines only. Markdown stays in the documentation totals and is not repeated here.

Assignment order: tests, installation/rollback, safety, brakes, mission, owner runtime, HMI frontend, HMI backend, Pixhawk, optical navigation, diagnostics, then other. A path keyword earlier in that list wins. `DAY 34/prep/vendor/` is project material and stays included.

### B — development checkpoint

| Component | Files | Net code | Comments | Blank |
|---|---:|---:|---:|---:|
| Optical navigation | 43 | 11,313 | 1,113 | 2,266 |
| Pixhawk integration | 35 | 2,797 | 145 | 694 |
| Owner runtime | 11 | 1,462 | 53 | 193 |
| HMI frontend | 29 | 863 | 4 | 15 |
| HMI backend | 23 | 3,588 | 153 | 441 |
| Brake control | 24 | 3,404 | 103 | 190 |
| Safety systems | 26 | 6,235 | 235 | 743 |
| Mission controller | 19 | 3,026 | 152 | 392 |
| Installation / rollback | 21 | 3,775 | 58 | 415 |
| Automated tests | 94 | 13,827 | 204 | 1,915 |
| Diagnostic tools | 15 | 1,168 | 33 | 166 |
| Other | 165 | 3,352 | 172 | 337 |

HMI frontend net code is low because `disarm.js`, `brakes.js`, and mission scripts match safety, brake, or mission first. The Other row is early operator runners, patch files, checksum manifests, and notes that do not match a named subsystem.

### A — main, net code only

Optical navigation 11,266. Pixhawk integration 2,797. Owner runtime 1,412. HMI frontend 874. HMI backend 3,000. Brake control 3,404. Safety systems 5,390. Mission controller 648. Installation / rollback 530. Automated tests 10,903. Diagnostic tools 1,168. Other 3,216.

### C — unique contents, net code only

Optical navigation 15,592. Pixhawk integration 5,275. Owner runtime 3,334. HMI frontend 1,469. HMI backend 5,848. Brake control 6,787. Safety systems 24,473. Mission controller 5,244. Installation / rollback 4,840. Automated tests 31,194. Diagnostic tools 1,775. Other 5,656.

The safety and test totals in C add distinct historical bodies. They are not the amount of safety code running at one commit.

## Git

| Measure | Value |
|---|---|
| Unique commits reachable from all refs | 320 |
| Local branches | 55 |
| `origin` branches, excluding `origin/HEAD` | 80 |
| Unique branch names across local and `origin` | 82 |
| Backup branches | 23 |
| Feature branches | 43 |
| First commit, committer time | 2026-10-14 12:57:30 UTC |
| Last commit, committer time | 2026-12-10 16:01:21 +0200 |
| Historical inserted lines | 317,185 |
| Historical deleted lines | 7,840 |

Historical inserted and deleted lines are the sum of non-binary `--numstat` rows. Each commit is visited once. Merge commits are not expanded with `-m`, so a merge does not add the branch diff a second time. Eighteen binary numstat rows are omitted. This is change churn across history, not a count of lines present in any tree.

## Excluded materials

Excluded before the totals above.

| Reason | A files | A bytes | B files | B bytes | C unique blobs | C bytes |
|---|---:|---:|---:|---:|---:|---:|
| Extracted installer `bundle/` copies | 0 | 0 | 164 | 1,906,842 | 19 | 259,421 |
| Extracted Stage B source package | 65 | 533,687 | 65 | 533,687 | 3 | 155,070 |
| Zip and tar archives | 1 | 17,091 | 5 | 571,222 | 5 | 571,222 |
| `backup_20261028_142018/` snapshot | 8 | 69,390 | 8 | 69,390 | 0 | 0 |
| Images, video, and other binaries | 5 | 127,512 | 13 | 491,667 | 12 | 444,334 |
| Generated logs (`.jsonl`, `.log`, `.out`) | 12 | 431,309 | 12 | 431,309 | 13 | 4,109,927 |
| Credential or private-data filename | 1 | 7,567 | 1 | 7,567 | 2 | 20,180 |

The Day 28 snapshot directory does not add a unique blob in set C because those bytes also exist at another included path. No tracked `node_modules`, virtualenv, or Python cache was present. `DAY 34/prep/vendor/` was kept because it is project code, not a third-party library. The private-data rule matched filenames containing a credential word. Those files were not opened and their paths are not listed here.

## Counting method

1. Trees come from `git ls-tree -r -l`. Working trees of other agents were not used.
2. A file is identified by the SHA256 of its bytes. Git blob identity matches that result.
3. Directories are the parent paths of included files.
4. Executable source is Python, JavaScript, HTML, CSS, Lua, Bash, PowerShell, and SQL. Extensionless files count only when a shebang names one of those interpreters.
5. Net lines of code are executable lines that are neither blank nor comment-only. Physical lines are the sum of code, comment, and blank lines for those same files.
6. JSON, Parm, Conf, systemd units, and sudoers are configuration data.
7. Markdown is documentation. A report is a Markdown file whose name contains report, handover, acceptance, runbook, checkpoint, append, daily, or manifest. Words are whitespace-separated tokens.
8. Tests are files under `tests/` or named `test_*`, `*_test.py`, `*_tests.py`, `*_test.sh`, `*_test.lua`, or `test-*`.
9. Set C does not treat older and newer bodies of one path as simultaneously active production code. Use A or B for a single tree.
