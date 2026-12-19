#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p bin
go build -o bin/go main.go
rustc -O main.rs -o bin/rust
rustc -O -C target-cpu=native main.rs -o bin/rust-native
rattle-run --release --build-only --name textcheck -o bin/unproved main.rs
rattle-run --proved --release --build-only --name textcheck -o bin/textcheck main.rs
if cmp -s bin/unproved bin/textcheck; then echo 'Identical Rattle binaries'; fi
