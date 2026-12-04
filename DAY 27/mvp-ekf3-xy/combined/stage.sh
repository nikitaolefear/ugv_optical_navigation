#!/usr/bin/env bash
# Copy and patch an existing B2-LOG payload into a private offline staging directory.
set -euo pipefail
[[ $# == 2 && -d $1 && -d $2 && ! -L $2 ]]
base=$(realpath -- "$1")
dest=$(realpath -- "$2")
case "$dest" in /tmp/ugv-ekf-xy.*) ;; *) exit 2 ;; esac
[[ -z $(ls -A -- "$dest") ]]
bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
(cd "$base" && sha256sum --quiet -c "$bundle/BASE.sha256")
cp -aL -- "$base/." "$dest/"
(cd "$dest" && sha256sum --quiet -c "$bundle/BASE.sha256" &&
    patch --batch --forward --fuzz=0 -p1 < "$bundle/owner.patch")
install -m 0644 -- "$bundle/ekf_xy.py" "$dest/disarm_control/ekf_xy.py"
