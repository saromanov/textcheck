use std::io::{self, Read, Write};
use std::process::ExitCode;

#[derive(Default)]
struct Stats {
    bytes: u64,
    lines: u64,
    empty: u64,
    longest: u64,
    crlf: u64,
    lf: u64,
    nul: u64,
    bom: bool,
    errors: u64,
    first: u64,
    line: u64,
    byte: u8,
    width: u64,
    cr: bool,
    need: u8,
    low: u8,
    high: u8,
    start: u64,
    lead: u8,
    prefix: u32,
}

impl Stats {
    fn invalid(&mut self) {
        if self.errors == 0 {
            self.first = self.start;
            self.line = self.lines + 1;
            self.byte = self.lead;
        }
        self.errors += 1;
        self.need = 0;
    }

    fn utf8(&mut self, b: u8) {
        if self.need != 0 {
            if b >= self.low && b <= self.high {
                self.need -= 1;
                self.low = 128;
                self.high = 191;
                return;
            }
            // The offending byte may itself start a new character.
            self.invalid();
        }
        if b < 128 {
            return;
        }
        self.start = self.bytes;
        self.lead = b;
        self.low = 128;
        self.high = 191;
        if b >= 194 && b <= 223 {
            self.need = 1;
        } else if b >= 224 && b <= 239 {
            self.need = 2;
            if b == 224 {
                self.low = 160;
            }
            if b == 237 {
                self.high = 159;
            }
        } else if b >= 240 && b <= 244 {
            self.need = 3;
            if b == 240 {
                self.low = 144;
            }
            if b == 244 {
                self.high = 143;
            }
        } else {
            self.invalid();
        }
    }

    fn end_line(&mut self) {
        self.lines += 1;
        if self.width == 0 {
            self.empty += 1;
        }
        if self.width > self.longest {
            self.longest = self.width;
        }
        self.width = 0;
    }

    fn scan(&mut self, data: &[u8]) {
        for &b in data {
            if self.bytes < 3 {
                self.prefix = self.prefix * 256 + b as u32;
                self.bom = self.prefix == 0xefbbbf;
            }
            self.utf8(b);
            self.bytes += 1;
            if b == 0 {
                self.nul += 1;
            }
            if b == 10 {
                if self.cr {
                    self.width -= 1;
                    self.crlf += 1;
                } else {
                    self.lf += 1;
                }
                self.end_line();
            } else {
                self.width += 1;
            }
            self.cr = b == 13;
        }
    }

    fn run(&mut self, mut input: impl Read) -> io::Result<()> {
        let mut buf = [0; 65536];
        loop {
            let n = input.read(&mut buf)?;
            if n == 0 {
                break;
            }
            self.scan(&buf[..n]);
        }
        if self.need != 0 {
            self.invalid();
        }
        if self.width != 0 {
            self.end_line();
        }
        Ok(())
    }
}

fn main() -> io::Result<ExitCode> {
    let mut json = false;
    let mut strict = false;
    let mut file = None;
    for arg in std::env::args().skip(1) {
        match arg.as_str() {
            "--json" => json = true,
            "--strict" => strict = true,
            _ if file.is_none() && (!arg.starts_with('-') || arg == "-") => file = Some(arg),
            _ => {
                eprintln!("usage: textcheck [--json] [--strict] [FILE|-]");
                return Ok(ExitCode::from(2));
            }
        }
    }
    let mut s = Stats::default();
    match file {
        Some(path) if path != "-" => s.run(std::fs::File::open(path)?)?,
        _ => s.run(io::stdin().lock())?,
    }
    let mut out = io::stdout().lock();
    if json {
        write!(out, "{{\"bytes\":{},\"lines\":{},\"empty\":{},\"max_bytes\":{},\"lf\":{},\"crlf\":{},\"nul\":{},\"bom\":{},\"invalid\":{},\"first\":", s.bytes,s.lines,s.empty,s.longest,s.lf,s.crlf,s.nul,s.bom,s.errors)?;
        if s.errors == 0 {
            write!(out, "null")?;
        } else {
            write!(
                out,
                "{{\"offset\":{},\"line\":{},\"byte\":{}}}",
                s.first, s.line, s.byte
            )?;
        }
        writeln!(out, "}}")?;
    } else {
        writeln!(
            out,
            "Bytes: {}  Lines: {}  Empty: {}  Max bytes: {}",
            s.bytes, s.lines, s.empty, s.longest
        )?;
        writeln!(
            out,
            "LF: {}  CRLF: {}  NUL: {}  BOM: {}  UTF-8 errors: {}",
            s.lf, s.crlf, s.nul, s.bom, s.errors
        )?;
        if s.errors != 0 {
            writeln!(
                out,
                "First error: offset {}, line {}, byte {}",
                s.first, s.line, s.byte
            )?;
        }
    }
    out.flush()?;
    if strict && (s.errors != 0 || s.nul != 0 || (s.crlf != 0 && s.lf != 0)) {
        return Ok(ExitCode::from(3));
    }
    Ok(ExitCode::SUCCESS)
}
