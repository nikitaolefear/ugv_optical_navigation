# LIVE Control observation-only acceptance

After separate operator approval, use the existing TLS certificate/key paths
and existing authorized operator credentials. Nothing changes in the 443,
8443 or 8444 site definitions. The new HTTPS listener is bound only to
192.168.110.60:8445; the Backend and Frontend bind loopback 5053 and 8767.
The deployment uses the existing Gunicorn venv and HTTP auth file read-only.
There is no autostart, serial, actuator adapter, Owner restart, or TX.

1. Run `--verify`, then `sudo bash ... --preflight`; note Owner PID.
2. With the actual certificate/key paths, run
   `sudo bash ... --apply --cert /path/to/cert --key /path/to/key`.
3. Use `--status` and compare Owner PID. Check authorized HTTPS 8445 and
   rejection without credentials. Verify the three existing HTTPS listeners
   are unaffected.
4. Verify actual Owner telemetry originates in the authenticated loopback
   LIVE_READONLY API, shows STOP and DISARMED, and leaves unconfirmed
   coordinates unknown. Check no active mission, no movement admission and
   no successful acknowledgement. Observe disabled physical controls; no
   physical command or movement is needed for this acceptance.
5. If checks fail, `sudo bash ... --rollback`; confirm the new listener and
   units are gone while existing profiles and Owner PID are unchanged.
   The former LIVE Control tree and journal are retained separately.

## Follow-up hotfix №23.7.1

`ugv-beta1-live-control-hotfix.sh` updates an installed №23.6.1 and its
original nginx site on HTTPS 8445. It is not a fresh installer. If preflight
reports `UNRECOGNIZED_FILE` or `UNRECOGNIZED_8445_SITE`, compare that path
against the installed release/site before proceeding.

The existing 8445 Basic Auth allowlist grants observer access only.
nginx overwrites the incoming role-proof headers, and Backend validates the
installed proof before returning the role. Role confirmation does not
grant command permissions. The proof file is accessible only to root
and the service group.

Run `--verify`, then run `--preflight` and `--apply` with `sudo sh`.
`--status` reports baseline, applied or mixed files. If application is
interrupted and reports `MIXED_FILES_RUN_ROLLBACK`, use this same
artifact with `sudo sh ... --rollback` before retrying. Rollback restores
№23.6.1 and the original 8445 site. Apply and rollback restart only
the two LIVE Control services and reload nginx.
