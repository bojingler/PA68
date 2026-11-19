#!/usr/bin/env python3
"""The reader of the platform record against a model, on generated systems (X96).

The runtime reads the platform record (rt/c/pa68platform.c) from the files Linux keeps under
/sys/devices/system/cpu.  This tool makes trees of such files in a scratch directory (what machines report, and
what they might: caches missing, levels beyond the third, instruction caches, sizes with and without a unit, lists
of processors with ranges, files without an end of line, with more lines, empty, absent), has the reader read each
(tests/native/platform_test.c, given as --reader) and compares its eight numbers with a model written here from the
prelude's text that the reader replaced: the first line of a file; a number is the digits it begins with, times
1024 or 1048576 before a K or an M; a list names its numbers and ranges; the arithmetic is the platform's word.

The record is read once a process: asked with the plain system as its root and asked again after the root has
become another, the hole's routine gives the first record twice.

With --system the reader's answer for this machine (no root given: the hole's own routine) is compared with the
model on the system's own files, and its items 0 and 9 with 0.  With --engine (any number of times) the program
given by --program, which prints the record of the standard prelude (tests/run/platform_values.a68), is run by
that engine and must print what the model reads on this machine: the hole on every engine, and the order of the
fields in the prelude's declaration.

Usage: platform-check.py --reader EXE [--count N] [--seed S] [--system] [--engine "COMMAND ..." --program FILE] [--keep DIR]"""
import argparse, os, random, shutil, subprocess, sys, tempfile
import limited
from limited import run_limited

WORD = 1 << 64
def word(v): v &= WORD - 1; return v - WORD if v >> 63 else v

def first_line(path):
    try: data = open(path, "rb").read()
    except OSError: return None
    return data.split(b"\n", 1)[0]

def number_of(s):
    if s is None: return 0
    v = 0; q = 0
    while q < len(s) and 48 <= s[q] <= 57: v = v * 10 + s[q] - 48; q += 1
    if q < len(s) and s[q] == ord("K"): v *= 1024
    elif q < len(s) and s[q] == ord("M"): v *= 1048576
    return word(v)

def list_count(s):
    if s is None: s = b""
    n = frm = v = 0; rng = any_ = False
    for c in s + b",":
        if 48 <= c <= 57: v = v * 10 + c - 48; any_ = True
        elif c == ord("-"): frm = v; v = 0; rng = True
        else:
            if any_: n += (v - frm + 1) if rng else 1
            v = 0; rng = any_ = False
    return word(n)

def model(root):
    size = [0, 0, 0, 0]; sharers = [0, 0, 0, 0]; line = 0; found = False
    for k in range(10):
        d = os.path.join(root, "cpu0", "cache", "index%d" % k)
        level = number_of(first_line(os.path.join(d, "level")))
        if level == 0: break
        if 1 <= level <= 3 and first_line(os.path.join(d, "type")) != b"Instruction":
            size[level] = number_of(first_line(os.path.join(d, "size")))
            sharers[level] = list_count(first_line(os.path.join(d, "shared_cpu_list")))
            if line == 0: line = number_of(first_line(os.path.join(d, "coherency_line_size")))
            found = True
    if not found: size[1] = 32768; size[2] = 524288; sharers[1] = sharers[2] = 1
    on_line = list_count(first_line(os.path.join(root, "online")))
    return [64 if line == 0 else line] + size[1:] + sharers[1:] + [1 if on_line == 0 else on_line]

def some_list(rnd):
    kind = rnd.randrange(8)
    if kind == 0: return "0-%d" % rnd.choice((0, 1, 3, 7, 15, 63, 127, 255))
    if kind == 1: return ",".join(str(x) for x in sorted(rnd.sample(range(256), rnd.randrange(1, 9))))
    if kind == 2: a = rnd.randrange(64); return "%d-%d,%d-%d" % (a, a + rnd.randrange(8), a + 64, a + 64 + rnd.randrange(8))
    if kind == 3: return str(rnd.randrange(512))
    if kind == 4: return ",".join(str(2 * x) for x in range(rnd.choice((300, 1200))))   # a list longer than the reader's buffer
    if kind == 5: return ""
    if kind == 6: return rnd.choice(("3-", "-4", "1,,2", " 5 , 6 ", "0-3 4-7", "x", "7-2", "0-3-9"))
    return "0-%d,%d" % (rnd.randrange(1, 32), rnd.randrange(64, 128))

def some_size(rnd):
    kind = rnd.randrange(8)
    if kind < 4: return "%d%s" % (rnd.choice((8, 16, 32, 48, 64, 256, 512, 1024, 2048, 32768)), rnd.choice(("K", "K", "K", "M")))
    if kind == 4: return str(rnd.randrange(1 << 30))
    if kind == 5: return rnd.choice(("", "K", "x64K", "64k", "64 K", "064K", "1G", "18446744073709551616K", "9223372036854775807", "99999999999999999999M"))
    if kind == 6: return "%dK\n%dK" % (rnd.randrange(1, 999), rnd.randrange(1, 999))
    return "%dM" % rnd.randrange(1, 2048)

def put(path, text, rnd):
    form = rnd.randrange(10)
    if form == 0: return                                   # absent
    end = "" if form == 1 else "\n" if form < 8 else "\nmore\n"
    with open(path, "w") as f: f.write(text + end)

def make_tree(root, rnd, case):
    os.makedirs(root)
    if case % 16 == 0: return                              # a system that reports nothing
    cache = os.path.join(root, "cpu0", "cache")
    nindex = rnd.choice((0, 1, 2, 3, 4, 4, 4, 5, 9, 10))
    gap = rnd.randrange(12) == 0
    for k in range(nindex):
        if gap and k == 1: continue
        d = os.path.join(cache, "index%d" % k); os.makedirs(d)
        level = rnd.choice(("1", "1", "1", "2", "2", "3", "3", "3", "3", "4", "0", "", "12", "2x", "x", "03")) if k > 0 and rnd.randrange(3) == 0 else str(min(k, 2) + 1 if k != 1 else 1)
        typ = rnd.choice(("Data", "Instruction", "Unified", "Unified", "Instructions", "Instruction ", "instruction", "", "Instruction\nData"))
        if k > 0: put(os.path.join(d, "level"), level, rnd)
        elif rnd.randrange(12):                            # (the first cache nearly always has its level, or nothing is found)
            with open(os.path.join(d, "level"), "w") as f: f.write(level + "\n")
        put(os.path.join(d, "type"), typ, rnd)
        put(os.path.join(d, "size"), some_size(rnd), rnd)
        put(os.path.join(d, "shared_cpu_list"), some_list(rnd), rnd)
        put(os.path.join(d, "coherency_line_size"), rnd.choice(("64", "64", "128", "32", "0", "", "64K", "x")), rnd)
    put(os.path.join(root, "online"), some_list(rnd), rnd)

def plain_tree(root):
    """a machine as machines are: four caches, the second of them the instruction cache"""
    os.makedirs(root)
    rows = (("1", "Data", "32K", "0,64"), ("1", "Instruction", "32K", "0,64"), ("2", "Unified", "512K", "0,64"), ("3", "Unified", "16384K", "0-7,64-71"))
    for k, (level, typ, size, shared) in enumerate(rows):
        d = os.path.join(root, "cpu0", "cache", "index%d" % k); os.makedirs(d)
        for name, text in (("level", level), ("type", typ), ("size", size), ("shared_cpu_list", shared), ("coherency_line_size", "64")):
            with open(os.path.join(d, name), "w") as f: f.write(text + "\n")
    with open(os.path.join(root, "online"), "w") as f: f.write("0-127\n")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--reader", required=True); ap.add_argument("--count", type=int, default=400); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--system", action="store_true"); ap.add_argument("--keep"); ap.add_argument("--engine", action="append", default=[]); ap.add_argument("--program")
    a = ap.parse_args()
    scratch = a.keep or tempfile.mkdtemp(prefix="platform-check.", dir=os.environ.get("TMPDIR"))
    if a.keep: os.makedirs(a.keep, exist_ok=True)
    rnd = random.Random(a.seed); roots = []; failures = 0
    plain = os.path.join(scratch, "plain"); plain_tree(plain); roots.append(plain)
    for case in range(a.count):
        root = os.path.join(scratch, "t%04d" % case); make_tree(root, rnd, case); roots.append(root)
    if model(plain) != [64, 32768, 524288, 16777216, 2, 2, 16, 128]:
        print("PLATFORM FAIL the model itself: a plain machine reads %s" % model(plain)); failures += 1
    shapes = {"nothing found": 0, "a third level": 0, "more than one processor": 0, "a line that is not 64": 0}
    for i in range(0, len(roots), 50):
        part = roots[i:i + 50]
        out = subprocess.run([a.reader] + [r + "/" for r in part], capture_output=True, text=True, timeout=120)
        lines = out.stdout.splitlines()
        if out.returncode != 0 or len(lines) != len(part):
            print("PLATFORM FAIL the reader: status %d, %d lines for %d trees %s" % (out.returncode, len(lines), len(part), out.stderr[:200])); failures += 1; continue
        for root, got in zip(part, lines):
            want = model(root)
            shapes["nothing found"] += want[1:7] == [32768, 524288, 0, 1, 1, 0]; shapes["a third level"] += want[3] != 0
            shapes["more than one processor"] += want[7] > 1; shapes["a line that is not 64"] += want[0] != 64
            if got.split() != [str(v) for v in want]:
                print("PLATFORM FAIL %s: the reader says %s, the model %s" % (os.path.basename(root), got, " ".join(map(str, want)))); failures += 1
    thin = [k for k, v in shapes.items() if v < max(1, a.count // 40)]
    if thin and a.count >= 100: print("PLATFORM FAIL the generated systems lack: %s" % ", ".join(thin)); failures += 1
    # once a process: the plain system first, then a root that reads otherwise
    other = next((r for r in roots[1:] if model(r) != model(plain)), None)
    if other is None: print("PLATFORM FAIL no generated system reads otherwise than the plain one"); failures += 1
    else:
        out = subprocess.run([a.reader, "--once", plain + "/", other + "/"], capture_output=True, text=True, timeout=60); lines = out.stdout.splitlines()
        want = " ".join(str(v) for v in model(plain))
        if out.returncode != 0 or lines != [want, want]: print("PLATFORM FAIL once a process: asked twice with two roots the reader says %s, expected is twice %s" % (lines, want)); failures += 1
    engines = 0
    for engine in a.engine:
        m = model("/sys/devices/system/cpu")
        want = "line %d processors %d\n" % (m[0], m[7]) + "".join("level %d %d shared by %d\n" % (l, m[l], m[3 + l]) for l in (1, 2, 3))
        with tempfile.TemporaryDirectory(prefix="platform-run-") as tmp:
            r = run_limited(engine.split() + [a.program], 600, env=dict(os.environ, TMPDIR=tmp))   # (where the tool runs: the engine's command names the prelude from there; the program makes no file)
        engines += 1
        if r.returncode != 0 or r.stdout != want: print("PLATFORM FAIL %s: status %s, the record printed is %r, the model reads %r %s" % (engine.split()[0], r.returncode, r.stdout, want, r.stderr[:200])); failures += 1
    system = ""
    if a.system:
        out = subprocess.run([a.reader], capture_output=True, text=True, timeout=60); got = out.stdout.split()
        want = [str(v) for v in model("/sys/devices/system/cpu")] + ["0", "0", "the", "same"]
        if out.returncode != 0 or got != want: print("PLATFORM FAIL this machine: the reader says %s, the model %s" % (out.stdout.strip(), " ".join(want))); failures += 1
        system = "; this machine: %s" % " ".join(got[:8])
    if not a.keep: shutil.rmtree(scratch, ignore_errors=True)
    print("platform: %d generated systems against the model (%s); read once a process%s%s; %d failures" % (len(roots), ", ".join("%s %d" % kv for kv in shapes.items()), system,
                                                                                                         ("; the record of the prelude on %d engines" % engines) if engines else "", failures))
    sys.exit(1 if failures else 0)

if __name__ == "__main__":
    main()
