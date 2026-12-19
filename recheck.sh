#!/bin/sh
set -eu
cd "$(dirname "$0")"
export RATTLE_HOME="${RATTLE_HOME:-$HOME/.rattle}"
export XDG_CACHE_HOME="$(mktemp -d)"
mkdir -p bin/recheck
for config in base whole; do
    flags="--no-fallback"
    if [ "$config" = whole ]; then flags="$flags --whole-program"; fi
    sed "s/level=(-O3)/level=(-O3 $flags)/" "$RATTLE_HOME/bin/rattle-run" > "$XDG_CACHE_HOME/runner"
    grep -q "level=(-O3 $flags)" "$XDG_CACHE_HOME/runner"
    for mode in unproved proved; do
        bash "$XDG_CACHE_HOME/runner" --"$mode" --release --build-only --name textcheck -o "bin/recheck/$config-$mode" main.rs
    done
done
sha256sum bin/textcheck bin/unproved bin/recheck/base-* bin/recheck/whole-*
rustc -O -C overflow-checks=yes -C panic=abort main.rs -o bin/recheck/rust-check-abort
python3 investigate.py recheck/base-proved recheck/base-unproved recheck/whole-proved recheck/whole-unproved rust recheck/rust-check-abort
