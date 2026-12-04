#!/bin/bash
# Install precise RC SYS_STATUS blocker names (same gates). No RELEASE.
set -euo pipefail
ROOT=/var/lib/ugv-day30-4e59f5a
PAYLOAD=$ROOT/payload
BACKUP=$ROOT/rc-receiver-blocker-backup
UNIT=ugv-hmi.service
HERE=$(cd "$(dirname "$0")" && pwd)
PATCH=$HERE/rc-receiver-blocker.patch
files=(production_stop/brake_link.py)
sock=/run/ugv-pixhawk-control/backend.sock

die() { echo "REFUSED: $*" >&2; exit 1; }

clear_sock() {
  if [ -S "$sock" ] || [ -e "$sock" ]; then
    rm -f "$sock" || die "cannot clear stale $sock"
  fi
}

backup_files() {
  mkdir -p -m 700 "$BACKUP"
  for f in "${files[@]}"; do
    [ -f "$PAYLOAD/$f" ] || die "missing $PAYLOAD/$f"
    mkdir -p -m 700 "$BACKUP/$(dirname "$f")"
    if [ ! -f "$BACKUP/$f" ]; then
      cp -a "$PAYLOAD/$f" "$BACKUP/$f"
    fi
  done
}

restore_files() {
  for f in "${files[@]}"; do
    [ -f "$BACKUP/$f" ] || die "missing backup $BACKUP/$f"
    cp -a "$BACKUP/$f" "$PAYLOAD/$f"
  done
}

if [ "${1:-}" = --rollback ]; then
  echo "Rolling back rc-receiver-blocker"
  systemctl stop "$UNIT" || true
  clear_sock
  restore_files
  systemctl start "$UNIT"
  systemctl is-active --quiet "$UNIT" || die "$UNIT failed after rollback"
  echo "Rollback complete"
  exit 0
fi

[ -f "$PATCH" ] || die "missing $PATCH"
systemctl is-active --quiet "$UNIT" || die "$UNIT is not active"
conf=$(systemctl cat "$UNIT")
grep -q -- '--brake-hold-only' <<<"$conf" || die "HOLD-only profile required"
grep -q -- '--isolated-brake-cycle' <<<"$conf" && die "isolated brake cycle still active"

tmpdir=$(mktemp -d /tmp/ugv-rc-recv.XXXXXX)
trap 'rm -rf "$tmpdir"' EXIT
mkdir -p "$tmpdir/payload"
cp -a "$PAYLOAD/." "$tmpdir/payload/"
( cd "$tmpdir/payload" && patch -p1 --dry-run < "$PATCH" && patch -p1 < "$PATCH" )

backup_files
systemctl stop "$UNIT"
clear_sock
for f in "${files[@]}"; do
  install -m 644 -o root -g root "$tmpdir/payload/$f" "$PAYLOAD/$f"
done
systemctl start "$UNIT"
systemctl is-active --quiet "$UNIT" || die "$UNIT failed to start after install"
echo "Installed rc-receiver-blocker.patch; HOLD-only restarted (gates unchanged)."
echo "Rollback: sudo bash '$HERE/install-rc-receiver-blocker.sh' --rollback"
