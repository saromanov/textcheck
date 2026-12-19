"""Generate two identical drivers and vary only the dialect of the DFA."""
from pathlib import Path
import re

base = Path('main.rs').read_text()
a = base.index('    fn utf8(')
b = base.index('    fn end_line(')
driver = '''mod utf8;
''' + base[:a] + '''    fn utf8(&mut self, b: u8) {
        let mut next = utf8::step(self.need, b);
        if self.need != 0 && next == 8 {
            self.invalid();
            next = utf8::lead(b);
        }
        if self.need == 0 && next != 0 {
            self.start = self.bytes;
            self.lead = b;
        }
        if next == 8 {
            self.invalid();
        } else {
            self.need = next;
        }
    }

''' + base[b:]
driver = driver.replace('    low: u8,\n    high: u8,\n', '')
source = Path('kernel/utf8.rt').read_text()
for name, ext in [('plain','rt'), ('dialect','rs')]:
    out = Path('bin') / name / 'src'
    out.mkdir(parents=True, exist_ok=True)
    (out/'main.rs').write_text(driver)
    code = source if ext == 'rt' else re.sub(
        r'(?m)^(?:#\[total\]|    (?:requires|ensures) .*?)\n', '', source)
    (out/('utf8.'+ext)).write_text(code)
proofs = Path('bin/plain/proofs')
proofs.mkdir(exist_ok=True)
(proofs/'Lib.antt').write_text(Path('kernel/proofs/Lib.antt').read_text())
