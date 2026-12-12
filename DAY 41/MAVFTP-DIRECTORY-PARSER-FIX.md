# DAY 41 — MAVFTP DIRECTORY PARSER FIX

Offline targeted fix. No SSH, no Pi, no FC, no exclusive window, no PARAM_SET, no MAVFTP write, no Lua deployment, no service restart, no ARM, no movement, no RELEASE, no safety bypass, no main merge.

Branch: `feature/ugv-day41-mavftp-parser-fix` from accepted candidate `9296d5c4e549d38a2e95c3f61057d94131df2d57`.

Independent acceptance `bf769b40f7f5362bc01b0d35456e4f3f8c410493` was not edited. Historical acceptance reports were not edited.

## Evidence

Live report `DAY 41/FULL-LIVE-FC-READBACK.md` at `12b61c3ecf5d9a24e8232a569f0b062c6c97bc39` and Windows copy `C:\Users\user\Documents\UGV-Day41-secure-20261212\full-live-fc-readback\`:

- Seven parameters matched HOLD-only expected values.
- Rover 4.7.2, `flight_sw_version=67568383`, MAVFTP capability `0x20`.
- `list_directory` failed at `parse_directory` line 155: `Unsupported FTP directory entry`.
- No directory JSON was printed, so listing failed on the first page of `/APM/scripts`.
- Owner restore PASS, `POST_RESTORE_60S_PASS`, new Owner PID 125125.
- Lua hashes and extra Lua files UNCONFIRMED because listing did not complete.

The live tool did not print the raw ListDirectory payload. `full-fc-readback-run.txt` and `full-fc-readback-journal.txt` contain the traceback only. The exact failed entry is not in the saved evidence. This report does not invent an FC response.

## Root cause

The live parser stripped one trailing NUL and split on NUL. Rover 4.7.2 packs each serializable entry as `record + NUL(%c) + NUL(snprintf terminator)` and sets `response.size` to that packed length. Splitting therefore yields empty tokens. Empty tokens took the `else` branch and raised `Unsupported FTP directory entry`.

That packing is in ArduPilot `Rover-4.7.2` `libraries/GCS_MAVLink/GCS_FTP.cpp`:

- `gen_dir_entry` (lines 158–201): files `F%s\t%u%c`, directories `D%s%c`, with `%c` = NUL. Unserializable entries return `-1` and are omitted. The firmware does not emit MAVLink skip type `S`; the comment says it prefers dropping the entry over sending skips.
- `list_dir` (lines 203–284): `index += required_space + 1`, `response.size = index`. Offset counts only serializable entries, including `D.` / `D..`. EOF is NAK `EndOfFile` when `readdir` is exhausted during the offset burn or when `index == 0`.

This is the same source-backed double-NUL defect as DAY 27 B2-FTP. The live packet remains unavailable, as it was then.

## Parser correction

`DAY 41/full_fc_readback.py` SHA256 `00c68b7178c31d82489f16e417bf23f7b2d8871fe31e29398cb15ac5ec3bb42a`.

- Walk records with a cursor. The first NUL ends the record. One optional extra NUL after that record is consumed.
- Accept documented file (`Fname\tsize`) and directory (`Dname`) records, including `D.` / `D..`.
- Skip only documented skip records: exact `S`, `D.`, `D..`. Unknown types, `S` with payload, empty records, triple NUL, truncated pages, path separators in names, non-ASCII, signed or overflowing sizes, and empty ACK remain fail-closed.
- Pagination offset advances by every serialized record, including skipped `D.` / `D..` / `S`, matching firmware offset accounting. Visible listing still omits those skip records.
- Exact NAK `EOF` completes the listing. Any other NAK is rejected.
- On parse failure the tool prints one JSON line with `ftp_list_parse_error`, directory, offset, declared size, and `payload_hex` of at most 239 bytes. That is for a future agreed read-only window. It does not change the fail-closed outcome.

Extra Lua detection, file hashes, Rover 4.7.2 `flight_sw_version`, exclusive ownership, Owner restore, and read-only FTP opcodes 1, 3, 4, 5, 14 are unchanged. Brake control logic is unchanged.

`web_manual_profile_transition.py` pins the new readback hash. Source-identity fail-closed is preserved.

## Tests

Fixtures are built from the Rover 4.7.2 packing rules above. The exact live payload is not reproduced because it was not saved.

- Valid files, valid directories, documented skips, mixed single/double NUL, pagination, EOF: PASS.
- Malformed entries, truncated pages, unknown types, unexpected Lua scripts, unexpected Lua modules, hash mismatch: PASS.
- Previous packaged suite: 56 tests PASS.
- Independent 18, criteria unchanged.
- Additional negative tests: 31 PASS in `test_mavftp_directory.py`.

No serial port was opened.

## Remaining blockers

- Exact live ListDirectory payload is still unknown.
- Lua hashes and extra Lua files remain UNCONFIRMED on the FC.
- Observability candidate is not deployed.
- Independent re-acceptance of this parser fix is required before any live readback retry.
- Historical independent candidate pin `9325251d…` is unchanged.

READY FOR LIVE READBACK RETRY remains NO until independent acceptance.
