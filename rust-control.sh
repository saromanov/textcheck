#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p bin/recheck
for panic in abort unwind; do
    for checks in yes no; do
        rustc -O -C panic="$panic" -C overflow-checks="$checks" main.rs -o "bin/recheck/$panic-$checks"
    done
done
python3 investigate.py recheck/abort-yes recheck/abort-no recheck/unwind-yes recheck/unwind-no
