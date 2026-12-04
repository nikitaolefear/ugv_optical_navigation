#!/bin/bash
# Operator-approved one-shot: install root-owned libexec + optional sudoers draft.
# Does NOT enable physical RELEASE/ARM/traction. Requires interactive sudo.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
DEST=/usr/local/libexec/ugv-day30
SEALED=$DEST/sealed
SUDOERS_SRC=$HERE/ugv-day30-agent.sudoers.draft
SUDOERS_DST=/etc/sudoers.d/ugv-day30-agent

die() { echo "REFUSED: $*" >&2; exit 1; }
[ "$(id -u)" -eq 0 ] || die "run as root (sudo bash $0)"

install -d -m 755 -o root -g root "$DEST" "$SEALED"
for name in clear-backend-sock install-web-ready-fix install-rc-receiver-blocker bench-ready-only; do
  install -m 755 -o root -g root "$HERE/libexec/$name" "$DEST/$name"
done

# Seal copies of installers/probe from this tree (operator must place matching DAY 30 files).
for f in install-web-ready-fix.sh install-rc-receiver-blocker.sh \
         web-ready-fix.patch rc-receiver-blocker.patch bench_ready_only.py; do
  src="$HERE/../$f"
  [ -f "$src" ] || die "missing $src — copy DAY 30 artifacts next to sudo-agent/"
  install -m 644 -o root -g root "$src" "$SEALED/$f"
done
# bench_ready_only.py must be executable bit optional; python -I reads it
chmod 755 "$DEST"/* "$SEALED" || true
chmod 644 "$SEALED"/* || true

echo "Installed root-owned helpers under $DEST"
echo "Sealed artifacts under $SEALED (not writable by ugvs2)."

if [ "${1:-}" = --with-sudoers ]; then
  # Hardening: reject if any sealed path is writable by others
  while IFS= read -r path; do
    mode=$(stat -c '%a' "$path")
    owner=$(stat -c '%U' "$path")
    [ "$owner" = root ] || die "$path owner is $owner"
    case $mode in
      755|744|644|540|500|400) ;;
      *) die "$path mode $mode not acceptable" ;;
    esac
  done < <(find "$DEST" -type f)

  tmp=$(mktemp)
  # strip comments-only safety: install draft as-is after visudo
  grep -v '^# DRAFT ONLY' "$SUDOERS_SRC" | sed '/^# Install target/d' >"$tmp"
  visudo -cf "$tmp" || die "visudo rejected draft"
  install -m 440 -o root -g root "$tmp" "$SUDOERS_DST"
  rm -f "$tmp"
  visudo -cf "$SUDOERS_DST"
  echo "Installed $SUDOERS_DST"
else
  echo "Sudoers NOT installed. Re-run with --with-sudoers after operator approval."
fi
