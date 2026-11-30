#!/bin/bash
# Install or roll back WEB BENCH_READY fix (ready_blocker + RC 10 Hz for isolated cycles).
# After operator approval only. Does not arm, RELEASE, open a second serial, or change Lua.
set -euo pipefail
ROOT=/var/lib/ugv-day30-4e59f5a
PAYLOAD=$ROOT/payload
BACKUP=$ROOT/web-ready-fix-backup
UNIT=ugv-hmi.service
HERE=$(cd "$(dirname "$0")" && pwd)
PATCH=$HERE/web-ready-fix.patch

files=(
  production_stop/bench_brake_link.py
  production_stop/owner_bridge.py
  owner/stop_latch_test/diagnostics.py
  owner/stop_latch_test/hold_runner.py
)

die() { echo "REFUSED: $*" >&2; exit 1; }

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
  echo "Rolling back web-ready-fix"
  systemctl stop "$UNIT" || true
  sock=/run/ugv-pixhawk-control/backend.sock
  if [ -S "$sock" ] || [ -e "$sock" ]; then
    rm -f "$sock" || die "cannot clear stale $sock"
  fi
  restore_files
  systemctl start "$UNIT"
  systemctl is-active --quiet "$UNIT" || die "$UNIT failed to start after rollback"
  echo "Rollback complete; HOLD-only Owner restarted"
  exit 0
fi

[ -f "$PATCH" ] || die "missing $PATCH"
systemctl is-active --quiet "$UNIT" || die "$UNIT is not active"
conf=$(systemctl cat "$UNIT")
grep -q -- '--brake-hold-only' <<<"$conf" || die "HOLD-only profile required"
grep -q -- '--isolated-brake-cycle' <<<"$conf" && die "isolated brake cycle still active; restore HOLD-only first"

tmpdir=$(mktemp -d /tmp/ugv-web-ready.XXXXXX)
trap 'rm -rf "$tmpdir"' EXIT
mkdir -p "$tmpdir/payload"
cp -a "$PAYLOAD/." "$tmpdir/payload/"
( cd "$tmpdir/payload" && patch -p1 --dry-run < "$PATCH" && patch -p1 < "$PATCH" )

backup_files
systemctl stop "$UNIT"
# OwnerServer does not unlink-on-start; a leftover backend.sock after stop
# causes OSError EADDRINUSE and leaves ugv-hmi failed.
sock=/run/ugv-pixhawk-control/backend.sock
if [ -S "$sock" ] || [ -e "$sock" ]; then
  rm -f "$sock" || die "cannot clear stale $sock"
fi
for f in "${files[@]}"; do
  install -m 644 -o root -g root "$tmpdir/payload/$f" "$PAYLOAD/$f"
done
systemctl start "$UNIT"
systemctl is-active --quiet "$UNIT" || die "$UNIT failed to start after install"
echo "Installed web-ready-fix.patch; Owner restarted HOLD-only (no RELEASE)."
echo "Next WEB window: poll http://127.0.0.1:8084/api/production-stop → web_brake.ready_blocker while permit=BENCH_WAIT_APPLY."
echo "Rollback: sudo bash '$HERE/install-web-ready-fix.sh' --rollback"
