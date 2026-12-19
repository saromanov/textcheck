# textcheck

Check UTF-8 before importing data or as part of a CI pipeline. `textcheck` reads a file or standard input, reports the first invalid byte sequence, and counts line endings, empty lines, and NUL bytes. It never prints the contents of a line.

Rattle's Rust dialect and `rustc` compile the same [source file](main.rs). The [Go implementation](main.go) uses the same algorithm. Each scanner reads into a 64 KiB buffer and uses constant memory regardless of line length.

See the [UTF-8 contract experiment](kernel/README.md) for what the proofs cover and the [compiler investigation](ISSUE.md) for instructions on reproducing the performance results.

## Build and run

The full build requires Linux x86-64, Go, Rust, and `rattle-run` from [rattleup](https://github.com/mikamika06/rattleup). The test and benchmark scripts require Python 3.9 or later. The assembly comparison also requires GNU binutils.

```sh
export PATH="$HOME/.rattle/bin:$PATH"
sh build.sh
bin/textcheck --json main.rs
bin/go --json main.go
bin/rust --json --strict < main.rs
python3 test.py
```

By default, the CLI prints a human-readable report. Use `--json` for machine-readable output. Prefix filenames that start with a dash with `./`, as in `./-name`.

Use `--strict` to fail a CI check when the input contains invalid UTF-8, NUL bytes, or mixed line endings. This example exits with code 3.

```sh
printf 'ok\r\n\377\n' | bin/textcheck --strict
```

| Exit code | Meaning |
|---|---|
| 0 | Analysis completed successfully |
| 1 | Input or output error |
| 2 | Invalid command-line arguments |
| 3 | Input failed a strict-mode check |

## JSON fields

| Field | Meaning |
|---|---|
| `bytes` | Total bytes, including the byte order mark (BOM) and line endings |
| `bom` | Whether the stream starts with the UTF-8 BOM (`EF BB BF`) |
| `lines` | Line count, including a final line without a terminator |
| `empty` | Number of zero-length lines |
| `max_bytes` | Longest line in bytes, excluding LF and CRLF. A lone CR counts as content. |
| `lf`, `crlf` | Separate counts of standalone LF and CRLF line endings |
| `nul` | Number of zero bytes |
| `invalid` | Number of invalid UTF-8 fragments |
| `first` | First invalid fragment's zero-based byte `offset`, one-based `line`, and initial `byte` in decimal. The value is `null` for valid UTF-8. |

When a continuation byte is invalid, the scanner counts the longest valid prefix of the incomplete sequence as one error. It then processes the offending byte again as a possible start of the next character.

## Verification and tests

The original Rust-dialect implementation passed Rattle's `--proved` checks. Those checks do not establish that the full CLI implements UTF-8 correctly or that it can never panic. The [plain Rattle kernel](kernel/utf8.rt) adds explicit contracts for individual byte transitions. Rattle is a research preview. Use the unproved build only for experiments.

[The test suite](test.py) compares each original binary against Python's independent UTF-8 decoder on 116 inputs and checks five CLI and I/O error cases. Inputs include characters and CRLF pairs split across buffer boundaries, surrogate encodings, truncated sequences, BOMs, and random bytes.

## Benchmarks

The recorded runs used Linux x86-64 on an Intel Core i7-9750H, Rattle `3237c1496` from the unofficial rattleup distribution, rustc 1.99.1, and Go 1.27.5.

```sh
python3 bench.py
python3 investigate.py
sh noinline.sh
python3 compare_asm.py
```

Running `bench.py` overwrites [results.csv](results.csv). Each program reads 32 MiB per dataset through standard input on one logical CPU with a warm filesystem cache. After two warmups, the harness runs 15 timed rounds in shuffled order. It includes process startup and JSON output in the timing and checks each result.

The `long` dataset repeats 65,535 ASCII bytes followed by a four-byte character and LF. The `invalid` dataset includes interrupted sequences, NUL bytes, and mixed line endings.

Median wall-clock time in milliseconds. Lower is faster.

| Dataset | Rattle proved | Rattle unproved | Rust -O | Rust native | Go |
|---|---:|---:|---:|---:|---:|
| ascii | 88.28 | 115.60 | 76.92 | 87.98 | 140.49 |
| cyrillic | 110.24 | 139.56 | 107.68 | 114.20 | 150.08 |
| mixed | 106.10 | 127.67 | 102.76 | 108.52 | 149.84 |
| invalid | 109.88 | 123.60 | 93.56 | 94.86 | 152.87 |
| long | 97.48 | 112.21 | 76.62 | 86.18 | 144.10 |

## Follow-up experiments

In [controls.txt](controls.txt) and [separate.txt](separate.txt), `file` means the program opened the file by path. For `stdin`, the harness redirected the same file to standard input. The two paths also select different specializations of `run<R: Read>`.

**Rattle build options.** A clean build reproduced the original SHA-256 digests. See [recheck.txt](recheck.txt) for timings. After `sh build.sh`, run `sh recheck.sh` to test `--no-fallback` with and without `--whole-program`. The script uses a temporary copy of the installed `rattle-run` wrapper. Both baseline binaries retained their original digests. Optimizing all crates together reversed which build was faster for file input. The cause remains open. See [whole-program.txt](whole-program.txt) and the [reproduction steps](ISSUE.md).

**Rust overflow checks.** By default, `rustc -O` disables integer overflow checks. In the [initial control](controls.txt), enabling them increased the median ASCII time via stdin from 78.84 to 154.69 ms. The follow-up script `sh rust-control.sh` tested how this interacts with the panic strategy.

| Panic strategy | Checks off | Checks on |
|---|---:|---:|
| `unwind` | 79.25 ms | 148.79 ms |
| `abort` | 78.75 ms | 82.54 ms |

The combination `panic=abort` and `overflow-checks=yes` more closely matches Rattle's Rust dialect. With that panic strategy, enabling checks had a much smaller effect on this input. See [rust-control.txt](rust-control.txt) for the full results. Timings depend on the CPU and compiler settings.
