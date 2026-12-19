"""Compare the disassembly ignoring relocation addresses and RIP offsets."""
import re
import subprocess
from pathlib import Path


def functions(path):
    dump = subprocess.check_output(['objdump','-d','--no-show-raw-insn',path],text=True)
    found = {}
    for block in dump.split('\n\n'):
        lines = block.splitlines()
        if not lines or not re.search(r'<textcheck::impl-Stats::(run|scan)',lines[0]):
            continue
        name = lines[0].split('<')[1].split('>')[0]
        body = []
        for line in lines[1:]:
            ins = line.split('\t')[-1].split('# ')[0]
            ins = re.sub(r'\b[0-9a-f]+ <','<',ins)
            ins = re.sub(r'-?0x[0-9a-f]+\(%rip\)','REL(%rip)',ins)
            body.append(ins)
        found[name] = body
        print(path,lines[0],len(body))
    return found


for a,b in [('bin/textcheck','bin/unproved'),('bin/separate','bin/separate-unproved')]:
    if not Path(a).exists() or not Path(b).exists():
        continue
    left,right=functions(a),functions(b)
    for k in sorted(left.keys() & right.keys()):
        print(k,'normalized match:', left[k]==right[k])
