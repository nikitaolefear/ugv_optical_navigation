#!/bin/sh
# dhcpcd hook: refresh HMI HTTPS bind when wlan0 IPv4 changes.
# Install as /usr/lib/dhcpcd/dhcpcd-hooks/99-ugv-hmi-bind (executable bit optional; sourced).

if [ "${interface}" != "wlan0" ]; then
    return 0
fi

case "${reason}" in
    BOUND|REBIND|REBOOT|REFRESH|IPV4LL)
        ;;
    *)
        return 0
        ;;
esac

if ! /usr/local/libexec/ugv/render_ugv_hmi_bind.py; then
    return 1
fi
if ! systemctl reload nginx.service; then
    systemctl try-restart nginx.service || return 1
fi
systemctl try-restart ugv-hmi-auth.service || return 1
return 0
