#!/bin/sh
set -eu
unit=ugv-hmi.service
drop=/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf
test "$(id -u)" = 0
test "$(systemctl is-active "$unit" || :)" = failed
test -f /run/ugv-disarm-policy/inhibit
test -c /dev/ttyACM1
boot=$(cat /proc/sys/kernel/random/boot_id)
test "$boot" = 70186241-b128-4f9c-8ef1-1a6e9358c987
test "$(grep -Fc -- '--functional-brake-boot-id 3a16863c-1c07-436b-8b0e-2325415dd751' "$drop")" = 1
test "$(grep -Fc -- '--functional-brake-boot-id' "$drop")" = 1
grep -Fq -- '--brake-hold-only' "$drop"
if grep -Fq -- '--first-motion-traction' "$drop"; then exit 1; fi
umask 077
backup=$(mktemp -d /var/lib/ugv-day44-owner-recovery.XXXXXXXX)
cp -a -- "$drop" "$backup/original.conf"
sha256sum "$backup/original.conf"
staged=$(mktemp "$drop.day44.XXXXXXXX")
trap 'rm -f -- "$staged"' EXIT
cp -a -- "$drop" "$staged"
sed "s/--functional-brake-boot-id 3a16863c-1c07-436b-8b0e-2325415dd751/--functional-brake-boot-id $boot/" "$drop" >"$staged"
cmp -s "$drop" "$backup/original.conf"
mv -T -- "$staged" "$drop"
systemctl daemon-reload
systemctl start "$unit"
systemctl show "$unit" -p ActiveState -p MainPID -p NRestarts
