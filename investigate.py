"""Compare stdin with file input and control for Rust overflow checks."""
import os
import random
import statistics
import subprocess
import sys
from time import perf_counter_ns
import tempfile
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
if not sys.argv[1:]:
    subprocess.run(['rustc','-O','-C','overflow-checks=yes','main.rs','-o','bin/checked-rust'],check=True)
rng = random.Random(2026)
with tempfile.NamedTemporaryFile() as f:
    for _ in range(32):
        f.write((b'x'*127+b'\n')*8192)
    f.flush()
    keys = [(p, mode) for p in (sys.argv[1:] or ['textcheck','unproved','rust','checked-rust'])
            for mode in ('stdin','file')]
    times = {key: [] for key in keys}
    ref = None
    for i in range(17):
        rng.shuffle(keys)
        for p,mode in keys:
            f.seek(0)
            cmd = ['bin/'+p,'--json']
            if mode == 'file':
                cmd.append(f.name)
            start = perf_counter_ns()
            out = subprocess.check_output(cmd, stdin=f if mode=='stdin' else subprocess.DEVNULL)
            elapsed = (perf_counter_ns()-start)/1e6
            if ref is None:
                ref = out
            assert out == ref
            if i>=2:
                times[p,mode].append(elapsed)
    for k,v in times.items():
        print(*k, 'median, Q1, Q3 (ms)', *[round(x,2) for x in
              [statistics.median(v), *statistics.quantiles(v)[::2]]])
