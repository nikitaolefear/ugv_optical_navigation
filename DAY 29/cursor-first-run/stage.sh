#!/usr/bin/env bash
# Offline staging only: verified B2-LOG payload -> combined 984e11d -> first-run patch.
# Never installs services, never opens serial.
set -euo pipefail
[[ $# == 3 && -d $1 && -d $2 && -d $3 && ! -L $3 ]]
base=$(realpath -- "$1")
combined=$(realpath -- "$2")
dest=$(realpath -- "$3")
case "$dest" in /tmp/ugv-first-run.*) ;; *) exit 2 ;; esac
[[ -z $(ls -A -- "$dest") ]]
bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
(cd "$bundle" && sha256sum --quiet -c SHA256SUMS)
work=$(mktemp -d /tmp/ugv-ekf-xy.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
bash "$combined/stage.sh" "$base" "$work"
(cd "$work" && sha256sum --quiet -c "$bundle/COMBINED-BASE.sha256")
cp -a -- "$work/." "$dest/"
(cd "$dest" && patch --batch --forward --fuzz=0 -p1 < "$bundle/first-run.patch")
