#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 kernel/generate.py
mkdir -p bin/negative/src bin/negative/proofs
cp bin/plain/src/main.rs bin/negative/src/
cp kernel/proofs/Lib.antt bin/negative/proofs/
# Permit a surrogate prefix ED A0, which the transition contract rejects.
sed 's/state == 5 \&\& b < 160/state == 5 \&\& b < 161/' kernel/utf8.rt > bin/negative/src/utf8.rt
if rattle-run --proved --release --build-only --name textcheck -o bin/negative-test bin/negative >bin/negative.log 2>&1; then
    echo "Unexpected verdict for the mutated DFA" >&2
    exit 1
fi
grep -q 'utf8-step' bin/negative.log || { cat bin/negative.log; exit 1; }
grep -q "known.args.b.*160" bin/negative.log || { cat bin/negative.log; exit 1; }
grep -m1 'utf8-step' bin/negative.log
