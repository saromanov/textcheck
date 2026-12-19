# How can I isolate code layout effects when benchmarking verdict vs build --unproved at -O3?

I compiled the same streaming UTF-8 scanner with the same crate name and -O3
through the verdict and unproved paths. The faster build changes depending on
whether the same regular file is passed via stdin redirection or opened by path.
Both paths use a 64 KiB buffer and return identical JSON.

Intel i7-9750H, Linux x86-64, upstream 3237c1496bb7566637d2bacf51c67d8c984d4e56,
unofficial rattleup 9e70ea861f8a2b66454066be57b3694263019a1a.
Compiler SHA-256 f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0.

## Reproduction

From the root of this repository, with rattle-run, Python 3 and GNU binutils on PATH:

```sh
mkdir -p bin
rattle-run --release --build-only --name textcheck -o bin/unproved main.rs
rattle-run --proved --release --build-only --name textcheck -o bin/textcheck main.rs
python3 investigate.py textcheck unproved
sh noinline.sh
python3 compare_asm.py
```

The driver generates 32 MiB of 127 ASCII bytes followed by LF per record.
One logical CPU, warm cache, shuffled order, 2 warmups and 15 timed runs per case.
Median wall times in ms:

| Build | stdin | File | stdin, noinline | File, noinline |
|---|---:|---:|---:|---:|
| proved | 92.52 | 109.72 | 112.03 | 110.88 |
| unproved | 113.10 | 74.74 | 96.73 | 96.77 |

A second Rattle-only run reproduced the reversal (repeat.txt). Medians were
88.67 vs 106.14 ms via stdin and 104.71 vs 69.43 ms via File, proved first.

Changing only Stats::scan to #[inline(never)] collapses the within-build gap.
The two specializations of Stats::run have matching instruction sequences across
builds after normalizing addresses and RIP-relative offsets. In the noinline
control the single 931-byte scan function starts at 0xb140 vs 0x1d890, also
with matching normalized disassembly. See assembly.txt. This comparison does
not establish that alignment is the cause. I found no output discrepancy.

A clean rebuild reproduced both original hashes. strace showed 512 successful
65536-byte reads plus EOF in all four base cases. File and StdinLock instantiate
different versions of run<R: Read>, so this comparison also changes the caller.

The [backend guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/backend/README.md#o3)
distinguishes compiling all crates at O3 from optimizing them together. I tried
both configurations with --no-fallback. Here are the medians in ms for one
interleaved run (whole-program.txt):

| Mode | stdin | File |
|---|---:|---:|
| verdict -O3 | 97.17 | 116.15 |
| build --unproved -O3 | 116.69 | 76.82 |
| verdict -O3 --whole-program | 106.65 | 77.21 |
| build --unproved -O3 --whole-program | 118.64 | 114.95 |

To reproduce this additional control, first run the two initial build commands,
then run `sh recheck.sh` with rustc available. It adds flags to a temporary
copy of the pinned rattle-run wrapper. The installed wrapper is unchanged.

I understand that identical code layout and timing are not guaranteed and that
--profile can affect multiple optimization decisions. Is there a supported way
to hold function order or loop alignment fixed independently of those decisions,
or to dump the ordering decisions for these two compilation paths?
