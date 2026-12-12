#!/bin/bash
set -eu
unshare --user --map-root-user --mount --pid --fork bash -lc '
set -eu
id
systemctl show ugv-hmi.service -p ActiveState --value || echo SYSTEMCTL_FAIL
mkdir -p /tmp/xattrtest
mount -t tmpfs tmpfs /tmp/xattrtest
touch /tmp/xattrtest/f
python3 - <<'"'"'PY'"'"'
import os
os.setxattr("/tmp/xattrtest/f", b"user.ugv_d613", b"abc")
print(os.getxattr("/tmp/xattrtest/f", b"user.ugv_d613"))
PY
'
