import codecs
import sys
import json
import os
import random
import subprocess
import tempfile
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
programs = ['textcheck', 'unproved', 'rust', 'rust-native', 'go']
if '--kernel' in sys.argv:
    programs = ['textcheck', 'dialect-dfa', 'plain-dfa']


def oracle(data):
    errors = []

    def record(exc):
        errors.append(exc.start)
        return ('', exc.end)

    codecs.register_error('tc_record', record)
    data.decode('utf-8', 'tc_record')
    parts = data.split(b'\n')
    lines = [p.removesuffix(b'\r') for p in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    crlf = data.count(b'\r\n')
    first = None
    if errors:
        pos = errors[0]
        first = dict(offset=pos, line=data[:pos].count(b'\n')+1, byte=data[pos])
    return dict(bytes=len(data), lines=len(lines), empty=lines.count(b''),
                max_bytes=max(map(len, lines), default=0), lf=data.count(b'\n')-crlf,
                crlf=crlf, nul=data.count(b'\0'), bom=data.startswith(codecs.BOM_UTF8),
                invalid=len(errors), first=first)


rng = random.Random(2026)
cases = [b'', b'\r', b'\n', b'\r\n\n', b'a\0b', b'\r\r\n', b'abc', b'\xef\xbb\xbf',
         b'\xef\xbb\xbf\n', 'Ж東京🐈�'.encode(), bytes(range(256)),
         b'\xed\xa0\x80', b'\xe0\x80\x80', b'\xf4\x90\x80\x80', b'\xf4\x8f\xbf\xbf',
         b'\xc0\xaf', b'\xf0\x90\n', b'\xe1\x80', b'\n\xe1\x80Z', b'ab\ncd\r\n']
for split in range(1, 5):
    for suffix in [b'\r\n', '🐈'.encode(), b'\xf0\x90\x80', b'\xe1\x80\xff\n']:
        cases.append(b'x'*(65536-split)+suffix)
if "--kernel" in sys.argv:
    # Reach every pending state and try every next byte with a delimiter.
    for prefix in [b"", b"\xc2", b"\xe1", b"\xf1", b"\xe0", b"\xed", b"\xf0", b"\xf4"]:
        cases.append(b"".join(prefix + bytes([b]) + b"\n" for b in range(256)))
cases += [rng.randbytes(rng.randrange(4096)) for _ in range(80)]
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)/'input file'
    for i, data in enumerate(cases):
        expected = oracle(data)
        code = 3 if (expected['invalid'] or expected['nul'] or
                     (expected['lf'] and expected['crlf'])) else 0
        path.write_bytes(data)
        for p in programs:
            cmd = ['bin/'+p, '--json', '--strict']
            if i % 2 or len(data) > 65535:
                proc = subprocess.run(cmd+[path], capture_output=True)
            else:
                proc = subprocess.run(cmd+['-'], input=data, capture_output=True)
            assert proc.returncode == code and json.loads(proc.stdout) == expected, (i,p,proc,expected)
    for p in programs:
        for args, code in [(['--bad'],2), ([tmp],1), ([path,path],2), ([path/'missing'],1)]:
            proc = subprocess.run(['bin/'+p]+args,capture_output=True)
            assert proc.returncode == code and not proc.stdout, (p,proc)
        with open('/dev/full','wb') as full:
            proc = subprocess.run(['bin/'+p],input=b'a',stdout=full,stderr=subprocess.PIPE)
            assert proc.returncode == 1, (p,proc)
print(len(cases), 'oracle cases + 5 CLI checks per binary x',len(programs))
