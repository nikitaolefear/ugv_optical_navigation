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
