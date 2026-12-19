# UTF-8 transition contracts

The [plain Rattle kernel](utf8.rt) classifies a leading byte and advances a
finite-state machine by one byte. State 0 is a character boundary. States 1–3
count pending continuations. States 4–7 enforce the second-byte bounds after
E0, ED, F0 and F4. State 8 signals a rejected fragment.

All three functions are total. The precondition on advance prevents unsigned
underflow. The postconditions partition the possible input bytes and specify
the next state, including rejection. The compiler discharged the obligations
with the standard AnTT auto tactic in [proofs/Lib.antt](proofs/Lib.antt).

The driver stays in the Rust dialect. It counts errors, reprocesses a failed
continuation as a potential lead and handles EOF. The contracts do not prove
that this recovery policy is independent of chunking or equivalent to an
external Unicode specification.

## Reproduce from the repository root

Use Linux x86-64, Python 3.9+, GNU binutils and rattle-run on PATH.
The tested unofficial [rattleup release](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496)
uses upstream 3237c1496. Rattle is a research preview.

```sh
mkdir -p bin
rattle-run --proved --release --build-only --name textcheck -o bin/textcheck main.rs
sh kernel/build.sh
python3 test.py --kernel
sh kernel/negative.sh
python3 bench.py --kernel
for exe in bin/plain-dfa bin/dialect-dfa; do
    objcopy -O binary --only-section=.text "$exe" "$exe.text"
done
sha256sum bin/*-dfa.text
cmp bin/plain-dfa.text bin/dialect-dfa.text
```

The negative test changes the ED continuation bound from <160 to <161 in a
temporary copy. The expected proof failure identifies state 5 and byte 160.
The normal suite covers 124 inputs and five CLI checks per binary, including
all 256 next bytes after each of eight prefixes in aggregate fixtures.

## Full CLI medians in milliseconds

All three variants use Rattle --proved --release. The original tracks bounds
and remaining length. The other two share a generated driver and the same DFA
function bodies. The Rust dialect control omits the contracts. Each case uses
32 MiB via stdin, one logical CPU on an i7-9750H, two warmups and 15 shuffled
timed rounds. Every JSON result is compared. [Raw timings](../kernel-results.csv).

| Input | Original Rust dialect | DFA Rust dialect | DFA plain Rattle |
|---|---:|---:|---:|
| ASCII | 91.66 | 102.12 | 103.02 |
| Cyrillic | 109.78 | 127.97 | 128.04 |
| Mixed Unicode | 102.80 | 121.64 | 123.20 |
| Invalid | 97.62 | 108.83 | 107.81 |
| Long lines | 101.05 | 109.47 | 107.40 |

Both DFA binaries have the same .text SHA-256
`9662fee219b451ebea3433924e0e00eb471c43aea0f24e704997a07fc4aaa9ee`.
Their complete ELF files differ. The original is faster here, but changing
the algorithm and code layout confounds any attribution to contracts.
