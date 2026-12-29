# LIVE_READONLY power update

The update archive overlays the files listed in it on the deployed
LIVE_READONLY `current` directory only. Before copying, compare the deployed
files against the accepted baseline and retain copies of all four files.
The deployment owner must restart only `ugv-beta1-readonly-backend.service`
to reload Python; the frontend serves the new static files without an Owner
restart. For rollback, restore the four copies and restart the same Backend.
Do not overlay DEMO or `/var/lib/ugv-day30-4e59f5a/payload/owner`.

## Physical RTData and BMS follow-up

- The existing Owner's RTData decoder is downstream of MAVLink CAN-frame
  delivery. Zero frames does not prove that the VESC nodes are not transmitting.
  MAVLink ESC_TELEMETRY and VESC RTData are separate streams.
- At a separately approved diagnostic window, prefer a physically connected
  listen-only CAN capture on CAN1 at the verified 1 Mbit/s. Capture by node and
  transfer type, validate transfer CRC and freshness, then confirm both expected
  VESC identities and their RTData fields. Do not assign by ESC slot number.
  If there is no suitable passive interface, evaluate bounded forwarding through
  the sole existing serial Owner separately; this update does not enable it.
- Both Pixhawk battery monitors are disabled. Once the BMS model and protocol
  are confirmed, validate pack identity, electrical compatibility and units
  before implementing a receive-only CAN or Bluetooth provider. Compare fresh
  pack voltage with an independent measurement. Until then BMS remains UNKNOWN.
