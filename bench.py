import csv
import sys
import json
import os
import random
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
programs = ['textcheck', 'unproved', 'rust', 'rust-native', 'go']
kernel = '--kernel' in sys.argv
if kernel:
    programs = ['textcheck', 'dialect-dfa', 'plain-dfa']
patterns = {
    'ascii': b'x'*127 + b'\n',
    'cyrillic': ('Привет мир! '*5+'\r\n').encode(),
    'mixed': ('東京 🐈 café 🦀 пример 12345\n').encode(),
    'invalid': b'x'*119+b'\xf0\x90\x80\xff\0\n\r\n',
    'long': b'a'*65535+b'\xf0\x9f\x90\x88\n',
}
size = 32 * 1024**2
rng = random.Random(42)
cpu = min(os.sched_getaffinity(0))
os.sched_setaffinity(0, {cpu})
print('CPU', cpu)
rows = []
for name, unit in patterns.items():
    with tempfile.TemporaryFile() as f:
        block = unit * (size // len(unit) + 1)
        f.write(block[:size - size % len(unit)] + b"x" * (size % len(unit)))
        del block
        f.flush()
        ref = None
        samples = {p: [] for p in programs}
        for i in range(-1, 16):
            order = rng.sample(programs, len(programs))
            for p in order:
                f.seek(0)
                start = time.perf_counter_ns()
                out = subprocess.check_output(['bin/'+p,'--json'], stdin=f)
                elapsed = time.perf_counter_ns()-start
                result = json.loads(out)
                if ref is None:
                    ref = result
                if result != ref or result['bytes'] != size:
                    raise ValueError((p, name, result, ref))
                if i > 0:
                    samples[p].append(elapsed)
                    rows.append((name, p, i, elapsed))
        print(name, {p:round(statistics.median(t)/1e6,2) for p,t in samples.items()},flush=True)
with open('kernel-results.csv' if kernel else 'results.csv','w',newline='') as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(['case','program','round','ns'])
    w.writerows(rows)
