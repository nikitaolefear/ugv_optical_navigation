#!/bin/bash
set -eu
unshare --user --map-root-user --mount --fork bash -lc '
set -eu
mount --make-rprivate /
mkdir -p /tmp/d613-fs/opt/ugv-disarm/package /tmp/d613-fs/var/lib/ugv-day30-4e59f5a/payload /tmp/d613-fs/var/lib/ugv-day41-d613
mount --bind /tmp/d613-fs/opt /opt
mount --bind /tmp/d613-fs/var/lib /var/lib
python3 - <<'"'"'PY'"'"'
import os
from pathlib import Path
paths = [
    Path("/var/lib/ugv-day41-d613"),
    Path("/var/lib/ugv-day30-4e59f5a/payload"),
    Path("/opt/ugv-disarm/package"),
]
for path in paths:
    print(path, path.stat().st_dev)
source = Path("/var/lib/ugv-day41-d613/probe")
source.write_text("x")
target = Path("/opt/ugv-disarm/package/probe")
try:
    os.replace(source, target)
    print("REPLACE_OK", target.read_text())
except OSError as exc:
    print("REPLACE_FAIL", exc)
PY
'
