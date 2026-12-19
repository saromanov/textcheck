#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 kernel/generate.py
for variant in plain dialect; do
    rattle-run --proved --release --build-only --name textcheck \
        -o "bin/$variant-dfa" "bin/$variant"
done
