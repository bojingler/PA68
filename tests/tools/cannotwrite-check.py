#!/usr/bin/env python3
"""cannotwrite-check.py --build BUILD [--tree DIR] [--shim LIB] [--stage1 DIR]

A tool that cannot write its text says so (X99).  Until X99 a tool of the bootstrap stage gave its text to the
bootstrap compiler's library, which tells nothing of a write that fails and makes one call of it: `pa68c -o FILE`
on a full device ended with the status 0 and not a word, and so did the neutralizer and the restyle tool, which
had every line for the case and never came to it; a write that the system took in pieces or interrupted left a
part of the text, status 0.  The tools write their text files through the module HOSTTEXT now
(src/sysio/hosttext.a68, src/sysio/wholefile.c), which goes on until the text is whole and says, with the
system's error number, when the system does not take it.

Tried here, for every tool that writes a text file:

  pa68c            natively and through C, a program in a file of a plain name and one in a file whose name has
                   characters beyond ASCII (the emitters write the name into their texts): status 2 and
                   `cannot write FILE` on the standard error
  pa68neutralize   -o FILE: status 2 (as the others since X157; it was 1, the status it had for everything it
                   refused) and `cannot write FILE`
  pa68restyle      a file that is not in the house style, which it writes in place (under the limits only):
                   status 2 and `cannot write FILE`, and (X103) the file as it was with nothing left beside it: the
                   text goes first into FILE.pa68new and the file is written only when that is whole; where the
                   text can be written, nothing is left beside it either, and a file FILE.pa68new that is there
                   already is not written over (status 2, `cannot write FILE: FILE.pa68new is in the way`)

in these ways of making a write fail: a device that takes nothing (/dev/full, where the tool is given the name
of its output); and the system's limit on the size of a file, of nothing and of sixteen bytes (the first write
takes a part and the next one fails), each with the signal that the system sends with it in force, as a shell
has it under a plain `ulimit -f`, and with the signal ignored: the tool does not take the signal while it
writes, so it ends in its own way and names the file either way, and what the limit let through is in the file.
And every one of the commands once more where the text can be written: status 0 and the file is there.

With --shim (tests/native/shapewrites.c, loaded before the C library) the answers of the system that no file
gives on demand, for the compiler natively and through C: a write that takes a thousand bytes a call, a write
that is interrupted every other call, both at once with seven bytes a call (the text is whole each time: the
bytes of the text written undisturbed); a device that is full from the first byte and one that is full after
five thousand (`cannot write`, status 2, the part in the file); a write that fails once, the third of a
thousand bytes each (`cannot write`, status 2, the two thousand bytes before it in the file); a block that
cannot grow, at its first request for storage and at a later one (`cannot write`, status 2: the text has no
place, so nothing is written, and the shim says that it refused one request).  And the restyle tool where its
text is whole beside the source and the source itself cannot be written (a device full from the first byte for
that file alone): status 2, `cannot write FILE: its text is in FILE.pa68new`, and the text there.  And the wrappers of the checks
where the compiler behind them cannot write its text: pa68nc and pa68cc end with the compiler's 2 and its line,
and no assembler or C compiler is asked; pa68nrun and pa68crun end with 2, which is their status for what is
wrong with the command, and not with the 3 of a program that is refused, and run nothing.

With --stage1 DIR (make check-fp-stage1): the compiler that PA/68 built, DIR/pa68c, natively and through C, on a
device that takes nothing and under the limit with its signal ignored: status 2 and `cannot write FILE`, as at
the bootstrap stage; and where the text can be written, the bytes that the compiler of the bootstrap stage
writes.  With the shim there too: a write that fails once, the second block of the text, while every write
behind it is taken (the runtime of PA/68 says so at that write and has nothing left to say at the close: the
compiler must have asked the write).  (The runtime holds the lines of a text until a block has come together or
the file is closed, and says what the system did not take at the write or at the close.  It does not hold the
limit's signal back: under a plain `ulimit -f` a program of PA/68 ends by the signal, a compiler that PA/68
built among them.)

And (X111) the standard output of the tools of the bootstrap stage, which went through the bootstrap compiler's
library and ended a tool with 0 on a full device: a dump tool (pa68lex, pa68ident, pa68ir), the neutralizer
without -o, the restyle tool with --stdout, --version, --help, a session (pa68i), each with its standard
output a device that takes nothing: status 2 and `cannot write the standard output` as the last line of the
standard error; and each once more where its standard output can be written: status 0 and a text.  The output
of a program that the reference interpreter runs is no tool's (no engine checks it on a full device).

A tool that PA/68 built (stage 1) writes its standard output through the runtime, which holds the lines of a
descriptor that is no terminal: since X121 the end of its run is told that the system refused them and the tool
fails with F-transput and the status 1, as every program does (tests/tools/fullout-check.py --stage1); and since
X146 its runtime holds back the signal of a file that may not grow, as the tools of the bootstrap stage do, so the
compiler that PA/68 built says `cannot write` with the signal in force too (it ended by the signal, status 153)."""
import argparse, os, resource, signal, sys, tempfile
import limited
from limited import run_limited

PROGRAM = "BEGIN print ((whole (6 * 7, 0), new_line)) END\n"
CAPITALS = "BEGIN MODE NODE = STRUCT (INT k, INT m); NODE n := (1, 2); SKIP END\n"   # (the house style writes Node)

def limit_of(n, ignored):
    """for the tool alone: no file grows beyond n bytes; the signal that goes with it in force or ignored"""
    def set_it():
        resource.setrlimit(resource.RLIMIT_FSIZE, (n, n)); resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN if ignored else signal.SIG_DFL)
    return set_it

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--tree", default="."); ap.add_argument("--shim"); ap.add_argument("--stage1")
    a = ap.parse_args()
    tree = os.path.abspath(a.tree); s0 = os.path.join(os.path.abspath(a.build), "stage0")
    prelude = ["--standard", os.path.join(tree, "rt/prelude/standard.a68")]
    modes = ["--modes", os.path.join(tree, "tools/restyle-modes.txt")]
    bad = []; tried = 0
    with tempfile.TemporaryDirectory(prefix="cannotwrite-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        def run(cmd, limit=None, more=None):
            kw = dict(preexec_fn=limit) if limit else {}
            e = dict(env, **more) if more else env
            p = run_limited(cmd, 300, cwd=tmp, env=e, **kw)
            if limited.tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
                limited.flake(os.path.basename(cmd[0]), p.stderr); p = run_limited(cmd, 300, cwd=tmp, env=e, **kw)
            return p
        def size(name): return os.path.getsize(name) if os.path.exists(name) else None
        plain = os.path.join(tmp, "plain.a68"); beyond = os.path.join(tmp, "café_ü_\U0001f600.a68"); source = os.path.join(tmp, "source.a68")
        for name in (plain, beyond, source):
            with open(name, "w") as f: f.write(PROGRAM)
        full = os.path.exists("/dev/full")
        # the limits: (what is said of it, bytes, the signal ignored)
        limits = [("no file may grow, the signal in force", 0, False), ("no file may grow, the signal ignored", 0, True),
                  ("a file may have sixteen bytes, the signal in force", 16, False), ("a file may have sixteen bytes, the signal ignored", 16, True)]

        if a.stage1:   # ---- the compiler that PA/68 built ----
            s1 = os.path.abspath(a.stage1)
            for what, args in (("natively", ["--native"]), ("through C", [])):
                what = "the compiler that PA/68 built, " + what; cmd = [os.path.join(s1, "pa68c")] + args + prelude + [plain, "-o"]
                out = os.path.join(tmp, "stage1." + ("s" if args else "c")); ref = os.path.join(tmp, "stage0." + ("s" if args else "c"))
                p = run(cmd + [out]); q = run([os.path.join(s0, "pa68c")] + args + prelude + [plain, "-o", ref]); tried += 2
                if p.returncode != 0 or q.returncode != 0 or not size(out) or open(out, "rb").read() != open(ref, "rb").read():
                    bad.append("%s, where the text can be written: status %s (the compiler of the bootstrap stage: %s), %s bytes for its %s %s" % (what, p.returncode, q.returncode, size(out), size(ref), p.stderr.strip()[-160:]))
                ways = ([("a device that takes nothing", "/dev/full", None)] if full else []) + [("a file may have sixteen bytes, the signal ignored", os.path.join(tmp, "limited1"), limit_of(16, True)),
                                                                                                 ("a file may have sixteen bytes, the signal in force", os.path.join(tmp, "limited2"), limit_of(16, False))]   # (X146: the runtime holds the signal back too)
                for way, target, limit in ways:
                    p = run(cmd + [target], limit); tried += 1
                    if p.returncode != 2 or "cannot write " + target not in p.stderr:
                        bad.append("%s, %s: status %s and %r on the standard error (status 2 and `cannot write %s` are expected)" % (what, way, p.returncode, p.stderr.strip()[-120:], os.path.basename(target)))
                if a.shim:
                    target = os.path.join(tmp, "once1." + ("s" if args else "c")); count = os.path.join(tmp, "once1.count")
                    if os.path.exists(count): os.remove(count)
                    p = run(cmd + [target], more={"LD_PRELOAD": os.path.abspath(a.shim), "PA68_SHAPE_FILE": os.path.basename(target), "PA68_SHAPE_ONCE": "2", "PA68_SHAPE_COUNT": count}); tried += 1
                    told = [l.split() for l in open(count).read().splitlines() if l.split()[0] == "pa68c"] if os.path.exists(count) else []
                    if p.returncode != 2 or "cannot write " + target not in p.stderr:
                        bad.append("%s, a write that fails once: status %s and %r on the standard error (status 2 and `cannot write %s` are expected)" % (what, p.returncode, p.stderr.strip()[-120:], os.path.basename(target)))
                    elif not told or int(told[0][1]) < 2: bad.append("%s, a write that fails once: the shim saw %s writes of the text: nothing failed" % (what, told[0][1] if told else "no"))
            for b in bad: print("CANNOTWRITE FAIL " + b)
            limited.report_flakes()
            if not full: print("cannotwrite: not tried: a device that takes nothing (this system has no /dev/full)")
            print("cannotwrite: %d runs of the compiler that PA/68 built, where its text can be written and where it cannot, %d findings" % (tried, len(bad)))
            sys.exit(1 if bad else 0)

        # ---- the tools of the bootstrap stage: (what is said of it, the command up to the output, the status when the text cannot be written) ----
        cases = [("pa68c natively", [os.path.join(s0, "pa68c"), "--native"] + prelude + [plain, "-o"], 2),
                 ("pa68c through C", [os.path.join(s0, "pa68c")] + prelude + [plain, "-o"], 2),
                 ("pa68c natively, a name beyond ASCII in the text", [os.path.join(s0, "pa68c"), "--native"] + prelude + [beyond, "-o"], 2),
                 ("pa68c through C, a name beyond ASCII in the text", [os.path.join(s0, "pa68c")] + prelude + [beyond, "-o"], 2),
                 ("pa68neutralize", [os.path.join(s0, "pa68neutralize"), source, "-o"], 2)]
        for k, (what, cmd, status) in enumerate(cases):
            out = os.path.join(tmp, "out%d.txt" % k)
            p = run(cmd + [out]); tried += 1
            if p.returncode != 0 or not size(out):
                bad.append("%s, where the text can be written: status %s, %s %s" % (what, p.returncode, "a text" if size(out) else "no text", p.stderr.strip()[-160:]))
            ways = ([("a device that takes nothing", "/dev/full", None, None)] if full else []) \
                 + [(way, os.path.join(tmp, "limited%d_%d.txt" % (k, j)), limit_of(n, ignored), n) for j, (way, n, ignored) in enumerate(limits)]
            for way, target, limit, part in ways:
                p = run(cmd + [target], limit); tried += 1
                if p.returncode != status or "cannot write " + target not in p.stderr:
                    bad.append("%s, %s: status %s and %r on the standard error (status %d and `cannot write %s` are expected)" % (what, way, p.returncode, p.stderr.strip()[-120:], status, os.path.basename(target)))
                elif part is not None and size(target) != part:
                    bad.append("%s, %s: the file has %s bytes (the %d that the limit lets through are expected)" % (what, way, size(target), part))
        # the restyle tool writes the file it was given: whole or not at all (X103)
        for j, (way, n, ignored) in enumerate([("where the text can be written", None, False)] + limits):
            victim = os.path.join(tmp, "capitals_%d.a68" % j)
            with open(victim, "w") as f: f.write(CAPITALS)
            p = run([os.path.join(s0, "pa68restyle")] + modes + [victim], None if n is None else limit_of(n, ignored)); tried += 1
            text = open(victim).read()
            if n is not None and (p.returncode != 2 or "cannot write " + victim not in p.stderr):
                bad.append("pa68restyle, %s: status %s and %r on the standard error (status 2 and `cannot write` are expected)" % (way, p.returncode, p.stderr.strip()[-120:]))
            if n is not None and text != CAPITALS:
                bad.append("pa68restyle, %s: the file is %r (it is to be as it was)" % (way, text[:60]))
            if n is None and (p.returncode != 0 or "MODE Node" not in text):
                bad.append("pa68restyle, %s: status %s, the file is %r" % (way, p.returncode, text[:60]))
            if os.path.exists(victim + ".pa68new"):
                bad.append("pa68restyle, %s: %s.pa68new is left beside the file" % (way, os.path.basename(victim)))
        victim = os.path.join(tmp, "capitals_in_the_way.a68")
        with open(victim, "w") as f: f.write(CAPITALS)
        with open(victim + ".pa68new", "w") as f: f.write("a file of its own\n")
        p = run([os.path.join(s0, "pa68restyle")] + modes + [victim]); tried += 1
        mine, other = (open(n).read() if os.path.exists(n) else None for n in (victim, victim + ".pa68new"))
        if p.returncode != 2 or "cannot write " + victim + ": " + victim + ".pa68new is in the way" not in p.stderr \
           or mine != CAPITALS or other != "a file of its own\n":
            bad.append("pa68restyle, a file in the way: status %s, %r on the standard error, the file %r, the file in the way %r"
                       % (p.returncode, p.stderr.strip()[-120:], (mine or "gone")[:40], (other or "gone")[:40]))

        # HOSTTEXT's PA/68 variant (the tools that PA/68 builds; no tool there removes a file yet): remove_file removes, a
        # name with characters of two, three and four bytes in UTF-8 too, and says that a file that is not there is not removed; natively and on the
        # reference engine (X103)
        gone = ["gone.txt", "gone_\u00e9_\u20ac_\U0001f600.txt"]
        remover = os.path.join(tmp, "remover.a68")
        with open(remover, "w") as f:
            f.write('ACCESS HOSTTEXT\nBEGIN\n  BOOL a = remove_file ("gone.txt"), b = remove_file ("gone_" + REPR 233 + "_" + REPR 8364 + "_" + REPR 128512 + ".txt"),\n'
                    '      c = remove_file ("never_there.txt");\n  print (((a | "yes" | "no"), " ", (b | "yes" | "no"), " ", (c | "yes" | "no"), new_line))\nEND\n')
        variant = prelude + ["--standard", os.path.join(tree, "rt/prelude/ga68compat.a68"), "--prelude", os.path.join(tree, "src/sysio/hosttext_pa68.a68")]
        for engine in ("pa68nrun", "pa68run"):
            for g in gone:
                with open(os.path.join(tmp, g), "w") as f: f.write("x\n")
            p = run([os.path.join(s0, engine)] + variant + [remover]); tried += 1
            left = [g for g in gone if os.path.exists(os.path.join(tmp, g))]
            if p.returncode != 0 or p.stdout.strip() != "yes yes no" or left:
                bad.append("HOSTTEXT's PA/68 variant on %s: status %s, %r (yes yes no is expected), left: %s %s" % (engine, p.returncode, p.stdout.strip(), left, p.stderr.strip()[-160:]))

        if a.shim:   # ---- the answers that no file gives on demand ----
            shim = os.path.abspath(a.shim); count = os.path.join(tmp, "shaped.count")
            def shaped(cmd, ends, **shape):
                if os.path.exists(count): os.remove(count)
                p = run(cmd, more=dict({"LD_PRELOAD": shim, "PA68_SHAPE_FILE": ends, "PA68_SHAPE_COUNT": count}, **{"PA68_SHAPE_" + k: str(v) for k, v in shape.items()}))
                told = [l.split() for l in open(count).read().splitlines()] if os.path.exists(count) else []
                return p, [t for t in told if t[0] == os.path.basename(cmd[0])]
            # the restyle tool: the text is whole beside the source, the source itself cannot be written (X103)
            victim = os.path.join(tmp, "capitals_shaped.a68")
            with open(victim, "w") as f: f.write(CAPITALS)
            p = run([os.path.join(s0, "pa68restyle")] + modes + [victim], more={"LD_PRELOAD": shim, "PA68_SHAPE_FILE": os.path.basename(victim), "PA68_SHAPE_FULL": "0"}); tried += 1
            kept = open(victim + ".pa68new").read() if os.path.exists(victim + ".pa68new") else None
            if p.returncode != 2 or "cannot write " + victim + ": its text is in " + victim + ".pa68new" not in p.stderr or kept is None or "MODE Node" not in kept:
                bad.append("pa68restyle, the source alone cannot be written: status %s, %r on the standard error, beside it %r" % (p.returncode, p.stderr.strip()[-120:], (kept or "nothing")[:40]))
            for what, args, ext in (("pa68c natively", ["--native"], ".s"), ("pa68c through C", [], ".c")):
                cmd = [os.path.join(s0, "pa68c")] + args + prelude + [plain, "-o"]
                whole = os.path.join(tmp, "whole" + ext); out = os.path.join(tmp, "shaped" + ext)
                p = run(cmd + [whole]); tried += 1
                if p.returncode != 0 or not size(whole): bad.append("%s, undisturbed: status %s" % (what, p.returncode)); continue
                text = open(whole, "rb").read()
                assert len(text) > 131072, "the text of the one line is shorter than the block's second request"
                for way, shape in (("a write takes a thousand bytes a call", dict(PIECE=1000)), ("a write is interrupted every other call", dict(INTERRUPT=1)),
                                   ("seven bytes a call, interrupted every other call", dict(PIECE=7, INTERRUPT=1))):
                    if os.path.exists(out): os.remove(out)
                    p, told = shaped(cmd + [out], "shaped" + ext, **shape); tried += 1
                    calls = int(told[0][1]) if told else 0
                    if p.returncode != 0 or not os.path.exists(out) or open(out, "rb").read() != text:
                        bad.append("%s, %s: status %s, %s bytes for the %d of the text %s" % (what, way, p.returncode, size(out), len(text), p.stderr.strip()[-120:]))
                    elif calls < 2: bad.append("%s, %s: the shim saw %d writes of the text: nothing was shaped" % (what, way, calls))
                for way, shape, part in (("the device is full from the first byte", dict(FULL=0), 0), ("the device is full after five thousand bytes", dict(FULL=5000), 5000),
                                         ("the third write of a thousand bytes each fails once", dict(PIECE=1000, ONCE=3), 2000)):
                    if os.path.exists(out): os.remove(out)
                    p, told = shaped(cmd + [out], "shaped" + ext, **shape); tried += 1
                    if p.returncode != 2 or "cannot write " + out not in p.stderr or size(out) != part:
                        bad.append("%s, %s: status %s, %r, %s bytes in the file (status 2, `cannot write`, %d bytes)" % (what, way, p.returncode, p.stderr.strip()[-100:], size(out), part))
                for way, request in (("no storage for the block at its first request", 65536), ("no storage for the block where it grows", 131072)):
                    if os.path.exists(out): os.remove(out)
                    p, told = shaped(cmd + [out], "shaped" + ext, STORAGE=request); tried += 1
                    refused = int(told[0][3]) if told else -1
                    if p.returncode != 2 or "cannot write " + out not in p.stderr or size(out) != 0 or refused != 1:
                        bad.append("%s, %s: status %s, %r, %s bytes in the file, %d requests refused (status 2, `cannot write`, an empty file, one request)"
                                   % (what, way, p.returncode, p.stderr.strip()[-100:], size(out), refused))
            # the wrappers of the checks, the compiler behind them unable to write its text
            for tool, ext, wanted in (("pa68nc", ".s", 2), ("pa68cc", ".c", 2), ("pa68nrun", ".s", 2), ("pa68crun", ".c", 2)):
                made = tool in ("pa68nc", "pa68cc"); cmd = [os.path.join(s0, tool)] + prelude + [plain] + (["-o", os.path.join(tmp, "prog_" + tool)] if made else [])
                p = run(cmd); tried += 1
                if p.returncode != 0 or (not made and p.stdout != "42\n"):
                    bad.append("%s, where the compiler can write its text: status %s, it prints %r %s" % (tool, p.returncode, p.stdout[:40], p.stderr.strip()[-160:]))
                p, told = shaped(cmd, ext, FULL=0); tried += 1
                if p.returncode != wanted or "cannot write " not in p.stderr or p.stdout != "":
                    bad.append("%s, the compiler behind it cannot write its text: status %s, it prints %r, the standard error ends %r (status %d and the compiler's `cannot write FILE` are expected, and nothing run)"
                               % (tool, p.returncode, p.stdout[:40], p.stderr.strip()[-160:], wanted))
                elif len(p.stderr.strip().splitlines()) != 1:
                    bad.append("%s, the compiler behind it cannot write its text: %d lines on the standard error, the last %r (the compiler's line alone is expected: nothing else is asked for the text)"
                               % (tool, len(p.stderr.strip().splitlines()), p.stderr.strip().splitlines()[-1][:120]))
        # ---- (X111) the standard output of the tools of the bootstrap stage ----
        if full:
            for what, cmd, given in (("pa68lex", [os.path.join(s0, "pa68lex"), plain], None),
                                     ("pa68ident", [os.path.join(s0, "pa68ident")] + prelude + [plain], None),
                                     ("pa68ir", [os.path.join(s0, "pa68ir")] + prelude + [plain], None),
                                     ("pa68neutralize without -o", [os.path.join(s0, "pa68neutralize"), plain], None),
                                     ("pa68restyle --stdout", [os.path.join(s0, "pa68restyle")] + modes + ["--stdout", plain], None),
                                     ("pa68c --version", [os.path.join(s0, "pa68c"), "--version"], None),
                                     ("pa68run --help", [os.path.join(s0, "pa68run"), "--help"], None),
                                     ("pa68i, a session", [os.path.join(s0, "pa68i")] + prelude, "1 + 1\n")):
                kw = dict(input=given) if given is not None else {}
                p = run_limited(["sh", "-c", 'exec "$0" "$@" > /dev/full'] + cmd, 300, cwd=tmp, env=env, **kw); tried += 1
                if p.returncode != 2 or p.stderr.strip().splitlines()[-1:] != ["cannot write the standard output"]:
                    bad.append("%s, its standard output a device that takes nothing: status %s, the standard error ends %r (status 2 and `cannot write the standard output` are expected)"
                               % (what, p.returncode, p.stderr.strip()[-160:]))
                q = run_limited(cmd, 300, cwd=tmp, env=env, **kw); tried += 1
                if q.returncode != 0 or "cannot write" in q.stderr or q.stdout == "":
                    bad.append("%s, where its standard output can be written: status %s, %d characters written, the standard error ends %r"
                               % (what, q.returncode, len(q.stdout), q.stderr.strip()[-120:]))
    for b in bad: print("CANNOTWRITE FAIL " + b)
    limited.report_flakes()
    if not full: print("cannotwrite: not tried: a device that takes nothing (this system has no /dev/full)")
    if not a.shim: print("cannotwrite: not tried: writes in pieces, interrupted writes, a block that cannot grow, the wrappers (no --shim)")
    print("cannotwrite: %d runs of the tools that write a text file, where it can be written and where it cannot, %d findings" % (tried, len(bad)))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
