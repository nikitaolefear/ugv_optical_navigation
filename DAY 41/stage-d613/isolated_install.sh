#!/bin/bash
set -eu
CASE="$1"
unshare --user --map-root-user --mount --pid --fork bash -lc "
set -eu
mount --make-rprivate /
mkdir -p /tmp/d613-root
mount -t tmpfs tmpfs /tmp/d613-root
ROOT=/tmp/d613-root
mkdir -p \"\$ROOT/opt/ugv-disarm/package\" \"\$ROOT/var/lib/ugv-day30-4e59f5a/payload\"
mkdir -p \"\$ROOT/usr/local\" \"\$ROOT/etc/systemd/system\" \"\$ROOT/run\" \"\$ROOT/proc\" \"\$ROOT/dev\" \"\$ROOT/tmp/d613-bin\" \"\$ROOT/mnt\"
for item in usr/bin usr/lib usr/lib64 usr/sbin bin lib lib64 sbin; do
  if [ -e /\$item ]; then
    mkdir -p \"\$ROOT/\$item\"
    mount --rbind /\$item \"\$ROOT/\$item\"
  fi
done
mount --rbind /proc \"\$ROOT/proc\"
mount --rbind /mnt \"\$ROOT/mnt\"
printf '%s\n' '#!/bin/sh' 'if [ \"\$1\" = show ]; then echo inactive; exit 0; fi' 'exit 1' > \"\$ROOT/tmp/d613-bin/systemctl\"
chmod 755 \"\$ROOT/tmp/d613-bin/systemctl\"
chroot \"\$ROOT\" /usr/bin/env PATH=/tmp/d613-bin:/usr/bin:/bin python3 -IB '/mnt/c/Users/user/UGV-Day30/day41-stage-d613/DAY 41/stage-d613/isolated_install.py' '$CASE'
"
