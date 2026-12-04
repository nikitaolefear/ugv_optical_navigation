#!/bin/bash
set -euo pipefail

[[ $EUID == 0 ]]
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
payload=/var/lib/ugv-day30-4e59f5a/payload
file=production_stop/bench_brake_link.py
target=$payload/$file
backup=/var/lib/ugv-day30-4e59f5a/bench-startup-heartbeat.original.py
inhibit=/run/ugv-disarm-policy/inhibit

exec 9>/run/ugv-day30-4e59f5a.lock
flock -n 9
test -f "$inhibit"
pid=$(systemctl show ugv-hmi.service --property=MainPID --value)
grep -Fxq -- '--brake-hold-only' < <(tr '\0' '\n' < "/proc/$pid/cmdline")
if grep -Fxq -- '--isolated-brake-cycle' < <(tr '\0' '\n' < "/proc/$pid/cmdline"); then
    printf '%s\n' 'Потрібен штатний HOLD-only без активного сервісного циклу.' >&2
    exit 1
fi
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT

replace() {
    local next
    next=$(mktemp "$target.day30.XXXXXX")
    install -m 0644 -- "$1" "$next"
    mv -fT -- "$next" "$target"
}

if [[ ${1:-} == --rollback && $# == 1 ]]; then
    test -f "$backup"
    replace "$backup"
    printf '%s\n' 'Файл Owner відновлено. Поточний процес HOLD-only залишено запущеним.'
    exit
fi
test "$#" -eq 0
test ! -e "$backup"
mkdir -p "$temp/production_stop"
cp -- "$target" "$temp/$file"
(cd "$temp" && git apply --check "$here/bench-startup-heartbeat.patch" && git apply "$here/bench-startup-heartbeat.patch")
install -m 0600 -- "$target" "$backup"
replace "$temp/$file"
cmp -- "$temp/$file" "$target"
printf '%s\n' 'Правку встановлено. Вона набуде чинності під час наступного запуску Owner.'
