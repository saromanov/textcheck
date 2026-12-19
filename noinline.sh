#!/bin/sh
set -eu
cd "$(dirname "$0")"
sed '/    fn scan(/i\    #[inline(never)]' main.rs > bin/separate.rs
rattle-run --release --build-only --name textcheck -o bin/separate-unproved bin/separate.rs
rattle-run --proved --release --build-only --name textcheck -o bin/separate bin/separate.rs
python3 investigate.py separate separate-unproved
