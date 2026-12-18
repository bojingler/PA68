#!/usr/bin/env python3
"""reads-check.py --build BUILD --programs "NAME ..." --probe EXE --shim LIB [--tree DIR]

How the tools of the bootstrap stage read their texts (X98).  The bootstrap compiler's library reads a file a byte
a system call: some 276 000 calls of read for the standard prelude in every compilation, little for one compilation and
much for the twenty thousand of a whole check side by side (the processes contend in the system for what holds
the file, by an amount that depends on how the file happened to be written: 32 compilations at a time took 1.05 s
with the prelude's file as git writes it and 1.46 s with the same text written in one piece).  The tools take a
text through the module HOSTTEXT (src/sysio/hosttext.a68): the bytes in one block by src/sysio/wholefile.c, decoded
there (X219, D122: UTF-8 by the Unicode Standard's maximal subparts, U+FFFD for each; the library took bytes behind a
malformed one into it and made nothing of a sequence cut short at the end of a text).
No output of a tool shows how it read, and a wrong text would show as a program compiled otherwise.  So:

  1. the module against the library (EXE: tests/native/hosttext_probe.a68, built with the bootstrap compiler and
     the module's objects; `block` reads through the module, `library` by fgets).  Files made here: every code
     of ASCII, null characters, carriage returns, random texts of sizes around the powers of two up to a
     megabyte, UTF-8 that is well formed and that is not, a byte beyond ASCII as the first, a middle and the
     last byte of a long text, an empty file, a directory, a name that is not there, and the system's file of a
     size that is not its length where there is one.  (X219) The judge is Python's decoder (errors="replace"): the
     module must write its text for every file, also when a hundred characters more are asked for than the file has
     (`block+`: a file may end before the size the system says), read to the end through a pipe (`zero` on
     /dev/stdin) and a little at a time (`chars 1`, `chars 3`, `lines`, `codes`, from the file and from a pipe: the
     byte that broke a sequence is put back); the library must write the same as the module for texts of ASCII and
     of well-formed UTF-8 (it took bytes behind a malformed one).  All files also go
     through one run in an order that puts short texts behind long ones and texts of ASCII behind others (a
     block that outlives its file shows there).  And the calls, counted by LIB (tests/native/countreads.c,
     loaded before the C library): a file takes no read of one byte and one pread (two where the file ends before
     the size asked for), whatever its bytes (X219: one beyond ASCII was read by the library, a byte a call); a
     directory, which cannot be read, is left to the library after one pread.  A text of a megabyte is read under
     a stack of 2 MiB (the text made of a block is a row of the heap; as a local row a text of 50 MB ended a tool
     with a fault under a hard stack limit of 64 MiB, where the library read it).
  2. every program of the stage (--programs: the Makefile's PROGRAMS) on a usual text under LIB: no read of one
     byte from a descriptor other than the standard input, and at most 128 calls of read and pread in all.  The
     build before X98 has 276 000 reads of one byte and more for a compilation.  A program without a line in the table
     below fails the check: a new program of the stage gets one.

The standard input is read a byte a call as before (a session's lines, a program's own input under the reference
interpreter): what is not taken stays for whoever reads the descriptor next, so nothing may be read ahead there."""
import argparse, os, random, resource, shutil, sys, tempfile
from limited import run_limited, tool_crashed, flake, report_flakes

PROGRAM = "BEGIN print ((whole (6 * 7, 0), new_line)) END"   # (no line end behind it: a text that lost its last character is no program)
SESSION = "INT n = 6\nprint ((whole (n * 7, 0), new_line))\n"
MOST_CALLS = 128   # (the session's own runtime asks the system for the processor's caches in some seventy reads; a compiler takes four)

def sums(codes):
    """the two sums of the probe over the codes of a text, the places counted from 1"""
    first, second = 7, 1
    for i, c in enumerate(codes, 1):
        first = (first * 1000003 + c + 1) % 2147483629
        second = (second * 16777619 + c * (i % 251 + 1)) % 2147483587
    return first, second

def lines_of_ascii(path, data, more=0):
    """what the probe writes for a file whose bytes are all characters of ASCII: the text is the bytes, from 1 on"""
    out = ["file " + path, "size %d" % (len(data) + more), "characters %d from 1" % len(data), "sums %d %d" % sums(data)]
    if len(data) <= 4096: out += [str(b) for b in data]
    return out

def lines_of_text(path, data, more=0):
    """(X219) what the probe writes for any file: the text is Python's decoding of the bytes (errors="replace")"""
    codes = [ord(c) for c in data.decode("utf-8", errors="replace")]
    out = ["file " + path, "size %d" % (len(data) + more), "characters %d from 1" % len(codes), "sums %d %d" % sums(codes)]
    if len(codes) <= 4096: out += [str(c) for c in codes]
    return out

def little_lines(path, data, way, count=0):
    """(X219) what the probe writes reading a little at a time: a line for every call, its codes"""
    text = data.decode("utf-8", errors="replace"); calls = []
    if way == "chars": calls = [text[i:i + count] for i in range(0, len(text), count)]
    elif way == "codes": calls = list(text)
    else:
        cur = ""
        for c in text:
            cur += c
            if c == "\n": calls.append(cur); cur = ""
        if cur: calls.append(cur)
    if way == "codes": return ["file " + path] + ["call %d" % ord(c) for c in calls]
    return ["file " + path] + ["call" + "".join(" %d" % ord(c) for c in piece) for piece in calls]

def well_formed(data):
    try: data.decode("utf-8"); return True
    except UnicodeDecodeError: return False

def files_made(d):
    """(name, bytes) of the files of part 1, written into d"""
    rnd = random.Random(1998); made = []
    def w(name, data):
        open(os.path.join(d, name), "wb").write(data); made.append((name, data))
    def plain(n): return bytes(rnd.randrange(128) for _ in range(n))
    def printing(n): return bytes(rnd.randrange(32, 127) for _ in range(n))
    w("every_code", bytes(range(128))); w("every_code_back", bytes(reversed(range(128))))
    w("one", b"x"); w("null", b"\x00"); w("nulls", b"a\x00b\x00\x00c\x00"); w("returns", b"line\r\nline\rline\n\x0c\x1a\x7f")
    for n in (2, 3, 255, 256, 257, 4095, 4096, 4097, 65535, 65536, 65537, 131073, 300000, 1048577): w("plain_%d" % n, plain(n))
    long = printing(70000)
    w("beyond_first", b"\xc3\xa9" + long); w("beyond_middle", long[:35000] + b"\xe2\x82\xac" + long[35000:]); w("beyond_last", long + b"\xc3\xa9")
    w("beyond_last_byte", long + b"\x80"); w("beyond_only", b"\xff"); w("lead_at_the_end", long[:5000] + b"\xc3")
    w("utf8", ("a line with é, € and \U0001f600\n" * 300).encode())
    w("latin1", ("café naïve\n" * 200).encode("latin-1"))
    w("malformed", b"abc\x80def\xffghi\xc0\xafjkl\xed\xa0\x80mno\xf8\x88\x80\x80\x80pqr\xc3")
    w("mark", b"\xef\xbb\xbfBEGIN SKIP END\n")
    # (X219) the shapes the library got wrong: a sequence cut short at the end, a quote, a comment's end and a newline
    # behind a malformed byte, the review's generator's sequences
    w("cut_at_end", b"BEGIN SKIP END\n\xf0"); w("cut_newline", b"END # c #\xe2\x82\n"); w("quote_behind", b'STRING s = "\xff";\n')
    w("closer_behind", b"# x \xf0\n  # INT y;\n"); w("broken_by_ascii", b"a\xc3Ab\xe2\x82Ac\xf0\x9f\x98Ad")
    w("sequences", b"\x80|\xbf|\xc0\xaf|\xc0\x80|\xc1\xbf|\xe0\x80\xaf|\xed\xa0\x80|\xed\xbf\xbf|\xf4\x90\x80\x80|\xf0\x80\x80\x80|"
                   b"\xf8\x88\x80\x80\x80|\xfe|\xff|\xc3\xc3\xa9|\xef\xbf\xbe|\xef\xbf\xbf|\xef\xbf\xbd|\xf4\x8f\xbf\xbf|\xf5\x80\x80\x80|\xe0\xa0|\xf0\x9f")
    for k in range(24): w("mixed_%d" % k, bytes(rnd.choice([rnd.randrange(128), rnd.randrange(256)]) for _ in range(rnd.choice([1, 5, 100, 5000]))))
    w("empty", b"")
    return made

def sections(text):
    """the probe's output by file: {name: lines}"""
    out = {}; name = None
    for line in text.split("\n"):
        if line.startswith("file "): name = line[5:]; out[name] = [line]
        elif name is not None and line != "": out[name].append(line)
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--programs", required=True)
    ap.add_argument("--probe", required=True); ap.add_argument("--shim", required=True); ap.add_argument("--tree", default=".")
    a = ap.parse_args()
    s0 = os.path.join(os.path.abspath(a.build), "stage0"); tree = os.path.abspath(a.tree)
    probe = os.path.abspath(a.probe); shim = os.path.abspath(a.shim)
    scratch = tempfile.mkdtemp(prefix="reads-"); bad = []; tried = 0
    def run(cmd, counted=None, stdin=None, limit=300, **more):
        env = dict(os.environ, TMPDIR=scratch)
        if counted: env.update(LD_PRELOAD=shim, PA68_COUNT_READS=counted)
        kw = dict(cwd=scratch, env=env, **more)
        if stdin is not None: kw["input"] = stdin
        p = run_limited(cmd, limit, **kw)
        if tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
            flake(os.path.basename(cmd[0]), p.stderr)
            if counted and os.path.exists(counted): os.remove(counted)
            p = run_limited(cmd, limit, **kw)
        return p
    def counts(path, name):
        """(reads of one byte, other reads, preads) of the program of that name, from the shim's file"""
        found = [l.split() for l in open(path).read().split("\n") if l.split()[:1] == [name]] if os.path.exists(path) else []
        return tuple(int(x) for x in found[-1][1:4]) if found else None
    try:
        # ---- 1. the module against the library ----
        made = files_made(scratch)
        os.mkdir(os.path.join(scratch, "a_directory"))
        names = [n for n, _ in made] + ["a_directory", "not_there"]
        special = "/sys/devices/system/cpu/online"
        if os.path.exists(special) and os.path.getsize(special) > len(open(special, "rb").read()) > 0: names.append(special)
        both = {}
        for way in ("library", "block", "library+", "block+"):
            p = run([probe, way] + names); tried += 1
            if p.returncode != 0: bad.append("the probe, %s: status %s %s" % (way, p.returncode, p.stderr.strip()[-200:]))
            both[way] = sections(p.stdout)
        for more, word in (("", ""), ("+", ", a hundred characters more asked for than the file has")):
            for n in names:
                lib, blk = both["library" + more].get(n), both["block" + more].get(n)
                data = dict(made).get(n)
                if lib is None or blk is None: bad.append("%s: the probe wrote nothing for it" % n)
                elif data is not None and blk != lines_of_text(n, data, 100 if more else 0):
                    want = lines_of_text(n, data, 100 if more else 0)
                    where = next((i for i, (x, y) in enumerate(zip(want, blk)) if x != y), min(len(want), len(blk)))
                    bad.append("%s%s: read through the module it is another text than Python's decoder makes (line %d: %s, Python %s)"
                               % (n, word, where + 1, blk[where] if where < len(blk) else "nothing", want[where] if where < len(want) else "nothing"))
                elif data is not None and not well_formed(data): pass   # (the library takes bytes behind a malformed one: no judge there)
                elif lib != blk:
                    where = next((i for i, (x, y) in enumerate(zip(lib, blk)) if x != y), min(len(lib), len(blk)))
                    bad.append("%s%s: read through the module it is another text than by the library (line %d: %s, by the library %s)"
                               % (n, word, where + 1, blk[where] if where < len(blk) else "nothing", lib[where] if where < len(lib) else "nothing"))
            for n, data in made:
                if all(b < 128 for b in data) and both["block" + more].get(n) != lines_of_ascii(n, data, 100 if more else 0):
                    bad.append("%s%s: a file of ASCII is not read as its bytes through the module" % (n, word))
                if all(b < 128 for b in data) and both["library" + more].get(n) != lines_of_ascii(n, data, 100 if more else 0):
                    bad.append("%s%s: a file of ASCII is not read as its bytes by the library (the module rests on that)" % (n, word))
        # (X219) read to the end through a pipe, and a little at a time from the file and from a pipe
        for n, data in made:
            if len(data) > 300000: continue   # (a pipe holds 64 KiB: the probe reads while it is written; the long ones say nothing more)
            p = run(["bash", "-c", 'cat "$1" | "$0" zero /dev/stdin', probe, os.path.join(scratch, n)]); tried += 1   # (a pipe)
            got = sections(p.stdout).get("/dev/stdin"); want = lines_of_text("/dev/stdin", data); want[1] = "size 0"   # (a pipe tells no size)
            if got != want: bad.append("%s through a pipe: read through the module it is another text than Python's decoder makes" % n)
            if len(data) > 5000: continue
            for way, extra in (("chars", ["1"]), ("chars", ["3"]), ("lines", []), ("codes", [])):
                for src in (n, "/dev/stdin"):
                    if src == n: p = run([probe, way] + extra + [src])
                    else: p = run(["bash", "-c", 'cat "$1" | "$0" ' + " ".join([way] + extra) + " /dev/stdin", probe, os.path.join(scratch, n)])
                    tried += 1
                    got = sections(p.stdout).get(src); want = little_lines(src, data, way, int(extra[0]) if extra else 0)
                    if got != want:
                        bad.append("%s, %s%s %s: read a little at a time it is another text than Python's decoder makes"
                                   % (n, way, " " + extra[0] if extra else "", "from the file" if src == n else "through a pipe"))
        if both["block"].get("not_there") != ["file not_there", "cannot be opened"]: bad.append("a name that is not there: " + repr(both["block"].get("not_there")))
        if both["block"].get("a_directory", [])[2:3] != ["characters 0 from 1"]: bad.append("a directory: " + repr(both["block"].get("a_directory")))
        # one run over all, short texts behind long ones, texts of ASCII behind others
        by_size = sorted(made, key=lambda nd: -len(nd[1]))
        order = []
        for k in range((len(by_size) + 1) // 2):
            order.append(by_size[k][0])
            if k != len(by_size) - 1 - k: order.append(by_size[len(by_size) - 1 - k][0])
        order = order + ["a_directory"] + order[::-1] + ["not_there"] + order[:6]
        p = run([probe, "block"] + order); tried += 1   # (X219: the single runs are judged by Python's decoder above)
        alone = []
        for n in order: alone += both["block"].get(n, [])
        if [l for l in p.stdout.split("\n") if l != ""] != alone:
            bad.append("the files in one run (%d of them, mixed): read through the module they are other texts than each read alone" % len(order))
        # the calls of a file each
        for n, data in made + [("a_directory", "cannot be read")] + ([(special, None)] if special in names else []):
            log = os.path.join(scratch, "counts.txt")
            if os.path.exists(log): os.remove(log)
            p = run([probe, "block", n], counted=log); tried += 1
            c = counts(log, os.path.basename(probe))
            if c is None: bad.append("%s: no counts from the shim" % n); continue
            ones, others, places = c
            if data == "cannot be read":
                if places != 1 or ones + others < 1: bad.append("%s: %d calls of pread and %d of read; a file that cannot be read at a place is left to the library after one pread" % (n, places, ones + others))
            elif data is None:
                if ones != 0 or places != 2: bad.append("%s (ends before its size): %d reads of one byte and %d calls of pread, 0 and 2 are expected" % (n, ones, places))
            elif len(data) == 0:
                if (ones, others, places) != (0, 0, 0): bad.append("%s: an empty file is read (%d, %d, %d calls)" % (n, ones, others, places))
            else:   # (X219: a byte beyond ASCII too)
                if ones != 0 or others != 0 or places != 1: bad.append("%s: a file of %d bytes takes %d reads of one byte, %d other reads and %d calls of pread; 0, 0 and 1 are expected" % (n, len(data), ones, others, places))
        # (a file that ends before the size asked for, wherever the system has no such file of its own: the block is
        #  taken as far as it goes and the library is not asked)
        log = os.path.join(scratch, "counts_more.txt")
        p = run([probe, "block+", "plain_4097"], counted=log); tried += 1
        c = counts(log, os.path.basename(probe))
        if c is None or c[0] != 0 or c[2] != 2: bad.append("a file of ASCII that ends before the size asked for: %s reads of one byte and calls of pread, 0 and 2 are expected" % (c,))
        # (a long text does not stand on the machine stack: under a stack of 2 MiB, which the megabyte of this file
        #  would overrun twice as a local row of characters, the module reads it as the library does)
        def small_stack():
            resource.setrlimit(resource.RLIMIT_STACK, (2 << 20, resource.getrlimit(resource.RLIMIT_STACK)[1]))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        long_text = dict(made)["plain_1048577"]
        for way in ("library", "block"):
            p = run([probe, way, "plain_1048577"], preexec_fn=small_stack); tried += 1
            if p.returncode != 0 or sections(p.stdout).get("plain_1048577") != lines_of_ascii("plain_1048577", long_text):
                bad.append("a text of a megabyte under a stack of 2 MiB, %s: status %s (the text of a block is a row of the heap: a local row of four megabytes does not fit)" % (way, p.returncode))
        # ---- 2. every program of the stage on a usual text ----
        prelude = os.path.join(tree, "rt/prelude/standard.a68"); modes = os.path.join(tree, "tools/restyle-modes.txt")
        program = os.path.join(scratch, "program.a68"); open(program, "w").write(PROGRAM)
        long_enough = os.path.getsize(prelude) > 100000 and all(b < 128 for b in open(prelude, "rb").read())
        if not long_enough: bad.append("rt/prelude/standard.a68 is no long text of ASCII any more: this check needs another text")
        with_prelude = ["--standard", prelude, program]
        table = {"pa68lex": ([prelude], None), "pa68neutralize": ([prelude, "-o", os.path.join(scratch, "neutral.a68")], None),
                 "pa68skel": ([prelude], None), "pa68parse": ([prelude], None), "pa68restyle": (["--modes", modes, "--check", prelude], None),
                 "pa68modes": (with_prelude, None), "pa68ident": (with_prelude, None), "pa68coerce": (with_prelude, None), "pa68scope": (with_prelude, None),
                 "pa68effects": (with_prelude, None), "pa68ir": (with_prelude, None), "pa68run": (with_prelude, None),
                 "pa68c": (with_prelude + ["-o", os.path.join(scratch, "program.c")], None), "pa68i": (["--standard", prelude], SESSION)}
        for name in a.programs.split():
            if name not in table: bad.append("%s: a program of the stage without a line in tests/tools/reads-check.py" % name); continue
            arguments, stdin = table[name]
            log = os.path.join(scratch, "counts.txt")
            if os.path.exists(log): os.remove(log)
            p = run([os.path.join(s0, name)] + arguments, counted=log, stdin=stdin); tried += 1
            if p.returncode != 0: bad.append("%s: status %s %s" % (name, p.returncode, p.stderr.strip()[-200:])); continue
            c = counts(log, name)
            if c is None: bad.append("%s: no counts from the shim" % name); continue
            ones, others, places = c
            if ones != 0: bad.append("%s reads a byte a call: %d reads of one byte from descriptors other than the standard input" % (name, ones))
            elif others + places > MOST_CALLS: bad.append("%s: %d calls of read and pread, at most %d are expected" % (name, others + places, MOST_CALLS))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    for line in bad: print("READS FAIL " + line)
    report_flakes()
    print("reads: %d runs of the probe and of the %d programs of the stage, %d wrong" % (tried, len(a.programs.split()), len(bad)))
    sys.exit(1 if bad else 0)
main()
