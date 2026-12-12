#!/bin/bash
set -eu
unshare --user --map-root-user --mount --fork bash -lc '
set -eu
mount --make-rprivate /
mkdir -p /tmp/d613-root/usr
mount --rbind /usr /tmp/d613-root/usr && echo RBIND_USR_OK || echo RBIND_USR_FAIL
mount --bind /usr /tmp/d613-root/usr && echo BIND_USR_OK || echo BIND_USR_FAIL
ls /tmp/d613-root/usr/bin/python3
'
