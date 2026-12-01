#!/bin/sh
# NetworkManager dispatcher: refresh HMI HTTPS bind when wlan0 IPv4 changes.
# Install as /etc/NetworkManager/dispatcher.d/99-ugv-hmi-bind (mode 0755, root:root).
# Args from NM: $1=interface $2=action
#
# flock serializes concurrent NM bursts. Non-wlan0 (including wg0) is ignored
# inside nm_bind_event.py and never widens HMI listen scope.

IFACE=$1
ACTION=$2
LOCK=/run/ugv-hmi-bind.lock
EVENT=/usr/local/libexec/ugv/nm_bind_event.py

[ -x "$EVENT" ] || exit 1
mkdir -p /run
flock -w 60 "$LOCK" "$EVENT" "$IFACE" "$ACTION"
exit $?
