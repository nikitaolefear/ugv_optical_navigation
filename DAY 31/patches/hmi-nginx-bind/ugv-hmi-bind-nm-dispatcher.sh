#!/bin/sh
# NetworkManager dispatcher: refresh HMI HTTPS bind when wlan0 IPv4 changes.
# Install as /etc/NetworkManager/dispatcher.d/99-ugv-hmi-bind (mode 0755, root:root).
# Args: $1=interface $2=action

IFACE=$1
ACTION=$2

[ "$IFACE" = "wlan0" ] || exit 0

case "$ACTION" in
    up|dhcp4-change|reapply)
        ;;
    *)
        exit 0
        ;;
esac

/usr/local/libexec/ugv/render_ugv_hmi_bind.py || exit 1
systemctl reload nginx.service 2>/dev/null || systemctl try-restart nginx.service || exit 1
systemctl try-restart ugv-hmi-auth.service || exit 1
exit 0
