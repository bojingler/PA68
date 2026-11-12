#!/usr/bin/env python3
"""The module ENCODINGS against another implementation of UTF-8.

tests/tools/utf8dump.a68 writes what the module says of bytes and of texts, a number for each group of rows: every row
of one to four bytes over the bytes at the edges of the table of well-formed sequences, rows drawn by a rule, rows
of 200 000 bytes whole and with bytes changed, and every character as bytes.  This tool works the same numbers out
with Python's own decoder and encoder: `bytes.decode` with the replacement of every maximal part of an ill-formed
sequence by U+FFFD (the practice the Unicode Standard recommends, and the module's rule), the place of the first
error from the exception of the strict decoder, `str.encode` for the bytes of a text.
Usage: utf8-check.py --engine "COMMAND ..." [--tree DIR] [--cwd DIR] [--timeout S]
(--cwd: where the dump runs; a module in the working directory is found first, so a changed copy of the library there
is the one that is checked)"""
import argparse, os, sys
import limited
from limited import run_limited

M = 1000000007
ALPHABET = [65, 128, 143, 144, 159, 160, 191, 192, 193, 194, 223, 224, 225, 236, 237, 238, 239, 240, 241, 243, 244, 245, 255]

def fold(h, v): return (h * 31 + v) % M

def say(h, b):
    """what Python says of a row of bytes, folded as the dump folds what the module says"""
    t = b.decode("utf-8", "replace")
    try:
        b.decode("utf-8"); bad = 0
    except UnicodeDecodeError as e:
        bad = e.start + 1
    h = fold(h, len(t)); h = fold(h, len(t)); h = fold(h, bad); h = fold(h, 1 if bad == 0 else 0)
    for c in t: h = fold(h, ord(c))
    return h

class Draw:
    def __init__(self): self.seed = 20261112
    def next(self):
        self.seed = (self.seed * 1103515245 + 12345) % 2147483648
        return self.seed // 65536

def expected():
    lines = []; n = len(ALPHABET); draw = Draw()
    for a in ALPHABET:
        one = two = three = four = 7
        one = say(one, bytes([a]))
        for b in ALPHABET:
            two = say(two, bytes([a, b]))
            for c in ALPHABET:
                three = say(three, bytes([a, b, c]))
                for d in ALPHABET: four = say(four, bytes([a, b, c, d]))
        lines.append(f"short {a} {one} {two} {three} {four}")
    for group in range(1, 21):
        h = 7
        for _ in range(100):
            length = draw.next() % 64; row = bytearray()
            for _ in range(length):
                r = draw.next(); row.append(r // 3 % 256 if r % 3 == 0 else ALPHABET[r // 3 % n])
            h = say(h, bytes(row))
        lines.append(f"drawn {group} {h}")
    for variant in range(1, 5):
        long = 200000 + variant; row = bytearray()
        while len(row) < long:
            r = draw.next(); kind = r % 16; part = r // 16
            cp = (97 + part % 26 if kind < 6 else 128 + part % 1900 if kind < 9 else 2048 + part % 2000 if kind < 12
                  else 65536 + part % 2000 if kind < 15 else 57344 + part % 1000)
            row += chr(cp).encode("utf-8")
        del row[long:]
        if variant == 2: row[150000] = 255
        elif variant == 3:
            for k in range(50, long // 2048 + 1): row[k * 2048 - 1] = draw.next() % 256
        elif variant == 4:
            for _ in range(12):
                high = draw.next(); low = draw.next(); row[(high * 32768 + low) % long] = draw.next() % 256
        lines.append(f"long {variant} {say(7, bytes(row))}")
    for block in range(272):
        text = "".join(chr(c) for c in range(block * 4096, block * 4096 + 4096) if c < 55296 or c > 57343)
        b = text.encode("utf-8"); h = 7
        h = fold(h, len(b)); h = fold(h, len(b)); h = fold(h, 1)
        for x in b: h = fold(h, x)
        lines.append(f"block {block} {h}")
    return lines

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--cwd", default=None)
    a = ap.parse_args()
    p = run_limited(a.engine.split() + [os.path.join(os.path.abspath(a.tree), "tests/tools/utf8dump.a68")], a.timeout, cwd=a.cwd or a.tree)
    if p.returncode != 0:
        print(f"UTF8 FAIL: the dump ended with status {p.returncode}: {p.stderr.strip()[:300]}"); sys.exit(1)
    got = p.stdout.splitlines(); want = expected(); bad = 0
    if len(got) != len(want):
        print(f"UTF8 FAIL: {len(got)} lines for {len(want)}"); bad += 1
    for g, w in zip(got, want):
        if g != w:
            bad += 1
            if bad <= 8: print(f"UTF8 FAIL: the module says {g!r}, Python {w!r}")
    print(f"utf8: {len(want)} groups of rows ({len(ALPHABET) + len(ALPHABET) ** 2 + len(ALPHABET) ** 3 + len(ALPHABET) ** 4} short, 2000 drawn, 4 long, every character), {bad} differences from Python's decoder and encoder")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
