package main

import (
	"encoding/json"
	"fmt"
	"io"
	"os"
	"strings"
)

type issue struct {
	Offset uint64 `json:"offset"`
	Line   uint64 `json:"line"`
	Byte   byte   `json:"byte"`
}

type stats struct {
	Bytes                 uint64 `json:"bytes"`
	Lines                 uint64 `json:"lines"`
	Empty                 uint64 `json:"empty"`
	Max                   uint64 `json:"max_bytes"`
	LF                    uint64 `json:"lf"`
	CRLF                  uint64 `json:"crlf"`
	Nul                   uint64 `json:"nul"`
	BOM                   bool   `json:"bom"`
	Invalid               uint64 `json:"invalid"`
	First                 *issue `json:"first"`
	width, start          uint64
	cr                    bool
	need, low, high, lead byte
	prefix                uint32
}

func (s *stats) invalid() {
	if s.First == nil {
		s.First = &issue{s.start, s.Lines + 1, s.lead}
	}
	s.Invalid++
	s.need = 0
}

func (s *stats) utf8(b byte) {
	if s.need != 0 {
		if b >= s.low && b <= s.high {
			s.need--
			s.low, s.high = 128, 191
			return
		}
		s.invalid()
	}
	if b < 128 {
		return
	}
	s.start, s.lead = s.Bytes, b
	s.low, s.high = 128, 191
	switch {
	case b >= 194 && b <= 223:
		s.need = 1
	case b >= 224 && b <= 239:
		s.need = 2
		if b == 224 {
			s.low = 160
		}
		if b == 237 {
			s.high = 159
		}
	case b >= 240 && b <= 244:
		s.need = 3
		if b == 240 {
			s.low = 144
		}
		if b == 244 {
			s.high = 143
		}
	default:
		s.invalid()
	}
}

func (s *stats) endLine() {
	s.Lines++
	if s.width == 0 {
		s.Empty++
	}
	if s.width > s.Max {
		s.Max = s.width
	}
	s.width = 0
}

func (s *stats) scan(data []byte) {
	for _, b := range data {
		if s.Bytes < 3 {
			s.prefix = s.prefix*256 + uint32(b)
			s.BOM = s.prefix == 0xefbbbf
		}
		s.utf8(b)
		s.Bytes++
		if b == 0 {
			s.Nul++
		}
		if b == 10 {
			if s.cr {
				s.width--
				s.CRLF++
			} else {
				s.LF++
			}
			s.endLine()
		} else {
			s.width++
		}
		s.cr = b == 13
	}
}

func (s *stats) run(r io.Reader) error {
	var buf [65536]byte
	for {
		n, err := r.Read(buf[:])
		s.scan(buf[:n])
		if err == io.EOF {
			break
		}
		if err != nil {
			return err
		}
	}
	if s.need != 0 {
		s.invalid()
	}
	if s.width != 0 {
		s.endLine()
	}
	return nil
}

func run() int {
	var asJSON, strict bool
	var file string
	for _, arg := range os.Args[1:] {
		switch arg {
		case "--json":
			asJSON = true
		case "--strict":
			strict = true
		default:
			if file != "" || (strings.HasPrefix(arg, "-") && arg != "-") {
				fmt.Fprintln(os.Stderr, "usage: textcheck [--json] [--strict] [FILE|-]")
				return 2
			}
			file = arg
		}
	}
	f := os.Stdin
	if file != "" && file != "-" {
		var err error
		f, err = os.Open(file)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 1
		}
		defer f.Close()
	}
	var s stats
	if err := s.run(f); err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	var err error
	if asJSON {
		err = json.NewEncoder(os.Stdout).Encode(s)
	} else {
		msg := fmt.Sprintf("Bytes: %d  Lines: %d  Empty: %d  Max bytes: %d\nLF: %d  CRLF: %d  NUL: %d  BOM: %t  UTF-8 errors: %d\n", s.Bytes, s.Lines, s.Empty, s.Max, s.LF, s.CRLF, s.Nul, s.BOM, s.Invalid)
		if p := s.First; p != nil {
			msg += fmt.Sprintf("First error: offset %d, line %d, byte %d\n", p.Offset, p.Line, p.Byte)
		}
		_, err = fmt.Print(msg)
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	if strict && (s.Invalid != 0 || s.Nul != 0 || (s.CRLF != 0 && s.LF != 0)) {
		return 3
	}
	return 0
}

func main() { os.Exit(run()) }
