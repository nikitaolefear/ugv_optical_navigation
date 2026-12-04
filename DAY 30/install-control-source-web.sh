#!/bin/bash
# Install WEB-without-ELRS control-source gates (after operator approval).
# Does not ARM, RELEASE, change RC_OPTIONS, or open a second serial.
set -euo pipefail
ROOT=/var/lib/ugv-day30-4e59f5a
PAYLOAD=$ROOT/payload
BACKUP=$ROOT/control-source-web-backup
UNIT=ugv-hmi.service
HERE=$(cd "$(dirname "$0")" && pwd)
PATCH=$HERE/control-source-web-without-elrs.patch
sock=/run/ugv-pixhawk-control/backend.sock
files=(
  production_stop/brake_link.py
  production_stop/bench_brake_link.py
  owner/stop_latch_test/hold_runner.py
)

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
  echo "Rolling back control-source-web"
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

tmpdir=$(mktemp -d /tmp/ugv-control-source.XXXXXX)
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
echo "Installed control-source-web-without-elrs.patch; HOLD-only restarted."
echo "Rollback: sudo bash '$HERE/install-control-source-web.sh' --rollback"
