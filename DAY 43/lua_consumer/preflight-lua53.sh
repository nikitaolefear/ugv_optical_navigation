#!/bin/sh
set -eu

here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
compiler="${LUAC53:-luac5.3}"
if ! version=$("$compiler" -v 2>&1); then
    printf 'Не вдалося запустити компілятор Lua 5.3: %s\n' "$compiler" >&2
    exit 1
fi
case "$version" in
    "Lua 5.3."*) ;;
    *)
        printf 'Потрібен Lua 5.3.x; отримано: %s\n' "$version" >&2
        exit 1
        ;;
esac

cd "$root"
sha256sum -c --strict 'DAY 43/lua_consumer/SHA256SUMS'
"$compiler" -p "$here/ugv_brake.lua"
printf 'Синтаксис Lua 5.3: PASS (%s)\n' "$version"
