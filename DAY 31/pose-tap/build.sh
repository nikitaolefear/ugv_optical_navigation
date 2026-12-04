#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source_dir="$here/../../DAY 30/motion-prep/manual-2m"
destination=${1:?Usage: build.sh NEW_DIRECTORY}
mkdir -- "$destination"
cp -- "$here/README.md" "$destination/"
cp -- "$here/../pose-tap-stage-manifest.json" "$destination/stage-reference.json"
cp -- "$source_dir/"{install_owner_pose_tap.py,owner-pose-tap.patch,POSE-TAP-BASE.sha256,record_owner_2m.py,manual_2m_record.py,analyze_manual_2m.py} "$destination/"
(
    cd -- "$destination"
    sha256sum -- README.md stage-reference.json install_owner_pose_tap.py owner-pose-tap.patch \
        POSE-TAP-BASE.sha256 record_owner_2m.py manual_2m_record.py analyze_manual_2m.py > SHA256SUMS
)
