# DAY 41 — FULL FC READBACK

Offline preparation. This window was not opened. Pi and Pixhawk were not contacted.

Baseline: `c25b93194e8415af1bb4259a31dd6d42a09aa5d5`. Current confirmed profile from the DAY 41 restore is HOLD/DISARMED, `UGVB_APPLY_ONLY=1`, `UGVB_SERVICE=0`. The other five parameters and the active Lua files were not read on this boot.

## Seven parameters

| Parameter | HOLD-only now | WEB MANUAL later |
|---|---|---|
| `UGVB_SERVICE` | 0 | 3 |
| `UGVB_APPLY_ONLY` | 1 | 0 |
| `UGVB_CH_APPLY` | 999 | 999 |
| `UGVB_CH_RELEASE` | 2000 | 2000 |
| `SERVO5_FUNCTION` | 94 | 94 |
| `SERVO6_FUNCTION` | 95 | 95 |
| `RC_OPTIONS` | bit 2 set; record the integer | bit 2 set; record the integer |

A missing, non-finite, or stale value fails the gate. The historical DAY 40 value `1/0` is not a fresh read of this set.

## Tool

`DAY 41/full_fc_readback.py` SHA256 `b59cc0c389c2068c615611d55b7203b7ae4046a12f09bfe658fc98052fc7ab85`.

The accepted parser candidate pin `00c68b7178c31d82489f16e417bf23f7b2d8871fe31e29398cb15ac5ec3bb42a` is unchanged in ListDirectory behaviour. This revision only prints split Lua evidence and imports `lua_directory_completeness.py`. The previous live-readback pin `41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918` remains historical. The independent acceptance report still records `089bcb4051510dc242d875c91ea39c20ba3dbf873f5ec25cc46d82a1f9fee7fd`. This revision keeps `AUTOPILOT_VERSION.flight_sw_version`, refuses anything other than Rover 4.7.2, and refuses unexpected `*.lua` in `/APM/scripts` as well as `/APM/scripts/modules`. The ListDirectory parser walks Rover 4.7.2 double-NUL packing (`GCS_FTP.cpp` `gen_dir_entry` / `list_dir`, `index += required_space + 1`) and still fails closed on malformed, truncated, unknown, or ambiguous entries. A parse failure prints one JSON diagnostic with `payload_hex` of the declared payload (at most 239 bytes) for a future agreed read-only window. Firmware mismatch or extra Lua fails closed before `FULL_FC_READBACK_PASS`. There is still no `PARAM_SET`.

It reuses the exclusive window in `DAY 39/readback/exclusive_readback.py` SHA256 `ddcdeb6bd23eba0082031e7a831f64635de987b400ff4f588301d02d02d6f888`. The earlier DAY 40 report pin `5383eaae…` is the previous revision at `2031f346a7df`. This preparation pins the file that is in the DAY 41 baseline.

The tool requires HOLD mode 4 and DISARMED. It does not change mode. It sends only `PARAM_REQUEST_READ`, `AUTOPILOT_VERSION_REQUEST`, and read-only MAVFTP opcodes 1, 3, 4, 5 and 14. It checks the pinned hashes before import, keeps one serial owner, uses the existing timeout and restore path, and requires `POST_RESTORE_60S_PASS` plus `FULL_FC_READBACK_PASS`.

Active files are read from the FC with ListDirectory, OpenFileRO, ReadFile, TerminateSession and CalcFileCRC32. A local repository copy is not evidence that the file is active. If the FC does not advertise capability `0x20`, the Lua identity stays unconfirmed and the window fails closed.

Candidate hashes, not yet confirmed on this boot:

| FC path | SHA256 |
|---|---|
| `/APM/scripts/ugv_brake.lua` | `e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7` |
| `/APM/scripts/modules/rc_arbiter.lua` | `21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946` |
| `/APM/scripts/modules/web_manual_command.lua` | `727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d` |

The DAY 35 live hash `b28b96418fbd8fd42ea688d2047123a1053da149b60b5f7e11144cb60c2787bf` is the HOLD-only file from that earlier window. It does not confirm WEB MANUAL.

## Operator window

Only after a separate admission, physical fixation, C/D isolation, both brakes applied, and STOP in reach. Do not run this from the DAY 41 preparation task.

Stage `full_fc_readback.py` together with `lua_directory_completeness.py` and the pinned exclusive-window files into a new root directory, verify the hashes, then:

```bash
sudo systemd-run --wait --unit=ugv-day41-full-fc-readback \
  --property=RuntimeMaxSec=300 --property=TimeoutStopSec=100 \
  /opt/ugv-disarm/venv-owner/bin/python -EsB "$work/full_fc_readback.py" --owner-down-admitted
```

Listed identity PASS needs source `1/1`, Rover 4.7.2 `flight_sw_version`, all seven values, FTP capability, the three expected Lua files present in the listing, matching Lua hashes, `OWNER_RESTORED`, `POST_RESTORE_60S_PASS`, `LISTED_LUA_IDENTITY_PASS` and `FULL_FC_READBACK_PASS`. The journal must also print `EXECUTABLE_LUA_INVENTORY_UNPROVABLE`. That line is not a listed-identity failure. A listed directory is not a complete executable Lua inventory. Do not treat listed extra-Lua absence as proof that omitted autoload names are absent. Complete executable inventory is the separate operator SD procedure in `LUA-DIRECTORY-COMPLETENESS-RESOLUTION.md`. Active runtime profile is a separate window. On failure keep the journal and run the existing `restore-only` from the same directory. Do not repeat the read automatically.

## Offline tests

`python -m unittest test_full_fc_readback.py test_mavftp_directory.py` — 8 previous tests plus MAVFTP parser fixtures, PASS. No serial port was opened.
