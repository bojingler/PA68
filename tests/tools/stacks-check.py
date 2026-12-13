#!/usr/bin/env python3
"""stacks-check.py --build S0 --standard FILE [--stage1 S1] [--jobs N]: the sizes of the stacks (X210, D117 and its two
addenda; spec/manifest.md section 10, doc/options.md).

What no golden of tests/stackend shows, on the compiled engines of the build S0 (natively and through C) and its
reference interpreter and sessions:
  sizes    the rule of a size is one rule: every text of a table is judged alike by the compiler (E-SYN-58 for
           PR main stack TEXT PR) and by the runtime (status 2 for PA68_MAIN_STACK=TEXT), and the compiler records the
           KiB a model of the rule works out (pa_main_stack_kib in the native text);
  shell    a program that states its main stack runs under the stack limit of a shell (8 MiB), which ends the same
           program without the pragmat; and its stack has an end where the shell gives no limit (where the hard limit
           allows the soft one to be lifted: not under the recipes, whose hard limit is 8 GiB);
  exact    the size is what the code runs on, the guard not counted: a recursion goes twice as deep on 4 MiB as on
           2 MiB, for the user task and for a constituent of a PAR (with the guard counted it would go three times);
  order    PA68_MAIN_STACK and PA68_TASK_STACK override the pragmat, both ways, exactly;
  workers  the workers' stacks are the task stack: a DPAR FOR whose iterations recurse 100 000 levels fails at 128
           workers with a task stack of 1 MiB under a main stack of 1 GiB (an iteration a worker runs ends), and runs
           with a task stack of 512 MiB;
  session  the compiled session runs its inputs on the main stack its environment says (PA68_MAIN_STACK, or a module
           given with --prelude that asks for one), and the interpreting session's depth of calls is raised by it;
  interp   the reference interpreter's depth of calls is raised by the main stack in force (the variable where it is set,
           as on the compiled engines, the review's F4; else the pragmats') and never lowered (D117's second addendum):
           PA68_CALL_DEPTH=1000 stays below a pragmat's 256 MiB, PR main stack 1M PR leaves 100 000;
  tools    a tool reads neither variable for itself (ownstack.o): the stage-0 compiler and, with --stage1, the
           stage-1 interpreter run as before under PA68_MAIN_STACK=64K and PA68_TASK_STACK=64K."""
import argparse, os, re, resource, shutil, sys, tempfile
from fractions import Fraction
from concurrent.futures import ThreadPoolExecutor
import threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
from limited import run_limited
threading.stack_size(16 * 1024 * 1024)

LINE = "pa68: error F-resource-exhaustion: the stack is exhausted in task main"
PAR_LINE = "pa68: error F-resource-exhaustion: the stack of a parallel constituent is exhausted in task main/PAR@"
DEEP = "PROC depth = (INT n) INT: (n = 0 | 0 | 1 + depth (n - 1));"
# a recursion that says how deep it went, every 100 levels, until its stack ends
PROBE = "PROC down = (INT n) INT: BEGIN IF n MOD 100 = 0 THEN print ((whole (n, 0), newline)) FI; 1 + down (n + 1) END;"

def model_kib(text):
    """the rule of a size (COMPILATION.stack_size_of): the KiB, or None where it is no size from 64K to 1T; a fraction is
    rounded up to a byte exactly (the review's F3: both readers once kept six digits)"""
    m = re.fullmatch(r"([0-9]+)(?:\.([0-9]+))?([KkMmGgTt]?)", text)
    if not m: return None
    unit = {"": 1, "k": 1 << 10, "m": 1 << 20, "g": 1 << 30, "t": 1 << 40}[m.group(3).lower()]
    v = (Fraction(int(m.group(1))) + (Fraction(int(m.group(2)), 10 ** len(m.group(2))) if m.group(2) else 0)) * unit
    b = -(-v.numerator // v.denominator)
    if b > 1 << 40: return None
    kib = (b + 1023) // 1024
    return kib if kib >= 64 else None

# the sizes of the review of X210 (its sizes.py) and of the author: a pragmat's text has its layout reduced (a blank
# before or behind the size goes), a variable's is taken as it stands
SIZES = ["64K", "64k", "65536", "65535", "65537", "63K", "64", "0", "-1", "1.", ".5M", "1.5", "1M", "1m", "1.5M", "1.5G",
         "1.5g", "0.0625M", "0.06249M", "2M", "63.99999K", "63.999999K", "63.9999991K", "1.0000001K", "64.0000001K",
         "64.0000009K", "0.0000001K", "64KB", "64 K", " 64K", "64K ", "+64K", "1e3", "1e6", "0x40K", "0x100K", "64KK",
         "0K", "1T", "1t", "1.0000001T", "1.000001T", "1.0000000T", "1024G", "1025G", "1023.9999999G", "2T",
         "1099511627776", "1099511627777", "2199023255552", "2199023255553", "18446744073709551616", "9223372036854775807",
         "99999999999999999999K", "100000000000000000000K", "100000000000000000000000", "1048576K", "2097152K",
         "1073741824K", "1073741825K", "1048576M", "0064K", "00064K", "7.25M", "64.K", "1.5.5M", "\uff11M", "64\uff2b",
         "64.000000000000000000000001K", "65536.5", "1.9999999999T", "0.0000009T", "0.00000099T", "0.00006104T",
         "1.9999999G", "0.00000000000000000001K"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--standard", required=True)
    ap.add_argument("--stage1", default=None); ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    s0 = os.path.abspath(a.build); std = os.path.abspath(a.standard)
    bad, n = [], [0]
    lock = threading.Lock()
    work = tempfile.mkdtemp(prefix="stacks.", dir=os.environ.get("TMPDIR"))
    def judge(what, ok, detail=""):
        with lock:
            n[0] += 1
            if not ok: bad.append(what); print(f"STACKS FAIL {what}: {detail}")
    def env_with(**kw):
        e = dict(os.environ)
        for k in ("PA68_MAIN_STACK", "PA68_TASK_STACK", "PA68_CALL_DEPTH", "PA68_WORKERS"): e.pop(k, None)
        e.update({k: str(v) for k, v in kw.items()}); e["TMPDIR"] = work
        return e
    def source(name, text):
        path = os.path.join(work, name + ".a68"); open(path, "w").write(text); return path
    def compiled(name, text, wrap):   # an executable through the wrapper (pa68nc or pa68cc)
        exe = os.path.join(work, name + "." + wrap)
        p = run_limited([os.path.join(s0, wrap), "--standard", std, source(name, text), "-o", exe], 600, env=env_with(), cwd=work)
        if p.returncode != 0: judge(f"{name} compiles ({wrap})", False, p.stderr[-400:]); return None
        return exe
    def run(cmd, limit=300, stack=None, input=None, **env):
        pre = []
        if stack is not None: pre = ["bash", "-c", f"ulimit -S -s {stack} && exec \"$@\"", "run"]
        kw = {"input": input} if input is not None else {}
        return run_limited(pre + cmd, limit, env=env_with(**env), cwd=work, **kw)
    def last_depth(p):
        nums = [int(l) for l in p.stdout.split() if l.isdigit()]
        return nums[-1] if nums else 0

    # ---- sizes: the compiler's verdict, the runtime's, and the KiB recorded
    plain = compiled("plain", "BEGIN print ((\"ran\", newline)) END\n", "pa68nc")
    for i, size in enumerate(SIZES):
        want = model_kib(" ".join(size.split()))   # (the compiler reads the pragmat's words, layout reduced)
        src = source(f"size{i}", f"PR main stack {size} PR\nBEGIN SKIP END\n")
        out = os.path.join(work, f"size{i}.s")
        c = run_limited([os.path.join(s0, "pa68c"), "--native", "--standard", std, "-o", out, src], 300, env=env_with(), cwd=work)
        if want is None:
            judge(f"sizes: the compiler refuses {size!r}", c.returncode == 3 and "E-SYN-58" in c.stderr, f"status {c.returncode} {c.stderr[-200:]!r}")
        else:
            text = open(out).read() if c.returncode == 0 and os.path.exists(out) else ""
            m = re.search(r"^pa_main_stack_kib:\n\s+\.quad (\d+)$", text, re.M)
            judge(f"sizes: the compiler takes {size!r} as {want} KiB", c.returncode == 0 and m is not None and int(m.group(1)) == want,
                  f"status {c.returncode}, recorded {m.group(1) if m else None}")
        if plain:
            want = model_kib(size)   # (a variable is taken as it stands)
            r = run([plain], PA68_MAIN_STACK=size) if size else None
            if r is not None:
                ok = (r.returncode == 2 and "is not a stack size" in r.stderr) if want is None else (r.returncode == 0 and r.stdout == "ran\n")
                judge(f"sizes: the runtime {'refuses' if want is None else 'takes'} PA68_MAIN_STACK={size!r}", ok, f"status {r.returncode} {r.stderr[-200:]!r}")

    # ---- shell, exact and order, natively and through C
    for wrap in ("pa68nc", "pa68cc"):
        deep_plain = compiled("deep_plain_" + wrap, f"BEGIN {DEEP} print ((whole (depth (60000), 0), newline)) END\n", wrap)
        deep_main = compiled("deep_main_" + wrap, f"PR main stack 64M PR\nBEGIN {DEEP} print ((whole (depth (60000), 0), newline)) END\n", wrap)
        probe = compiled("probe_" + wrap, f"BEGIN {PROBE} print ((whole (down (1), 0), newline)) END\n", wrap)
        probe_par = compiled("probe_par_" + wrap, f"BEGIN {PROBE} INT a := 0, b := 0; PAR (a := down (1), b := 1); print ((whole (a, 0), newline)) END\n", wrap)
        big_main = compiled("big_main_" + wrap, f"PR main stack 256M PR\nBEGIN {DEEP} print ((whole (depth (150000), 0), newline)) END\n", wrap)
        if deep_plain and deep_main and wrap == "pa68nc":   # (through C a level may take 48 bytes: 60 000 of them fit in 8 MiB)
            p = run([deep_plain], stack=8192)
            judge(f"shell ({wrap}): without the pragmat the shell's 8 MiB end 60 000 levels", p.returncode == 71 and LINE in p.stderr, f"status {p.returncode}")
        if deep_main:
            p = run([deep_main], stack=8192)
            judge(f"shell ({wrap}): with PR main stack 64M PR 60 000 levels run under the shell's 8 MiB", p.returncode == 0 and p.stdout == "60000\n", f"status {p.returncode} {p.stderr[-200:]!r}")
            hard = resource.getrlimit(resource.RLIMIT_STACK)[1]
            if hard == resource.RLIM_INFINITY:
                p = run([probe], stack="unlimited", PA68_MAIN_STACK="2M") if probe else None
                judge(f"shell ({wrap}): under no limit a main stack of 2 MiB still ends", p is not None and p.returncode == 71 and LINE in p.stderr, f"{p.returncode if p else None}")
            else:
                print(f"stacks: shell ({wrap}): a soft limit of none is not tried (the hard limit is {hard})")
        if probe and probe_par:
            for what, exe, var, line in (("the user task", probe, "PA68_MAIN_STACK", LINE), ("a constituent", probe_par, "PA68_TASK_STACK", PAR_LINE)):
                two = run([exe], **{var: "2M"}); four = run([exe], **{var: "4M"})
                d2, d4 = last_depth(two), last_depth(four)
                ratio = d4 / d2 if d2 else 0
                judge(f"exact ({wrap}): {what} goes twice as deep on 4 MiB as on 2 MiB ({d2}, {d4})",
                      two.returncode == 71 and four.returncode == 71 and line in two.stderr and 1.7 <= ratio <= 2.3, f"ratio {ratio:.2f}, status {two.returncode} {four.returncode}")
        if big_main:
            p = run([big_main], PA68_MAIN_STACK="1M")
            judge(f"order ({wrap}): PA68_MAIN_STACK=1M over PR main stack 256M PR ends 150 000 levels", p.returncode == 71 and LINE in p.stderr, f"status {p.returncode}")
            p = run([big_main], PA68_MAIN_STACK="512M")
            judge(f"order ({wrap}): PA68_MAIN_STACK=512M runs them", p.returncode == 0 and p.stdout == "150000\n", f"status {p.returncode}")
        task_small = compiled("task_small_" + wrap, f"PR task stack 1M PR\nBEGIN {DEEP} INT a := 0, b := 0; PAR (a := depth (150000), b := 1); print ((whole (a, 0), newline)) END\n", wrap)
        if task_small:
            p = run([task_small])
            judge(f"order ({wrap}): PR task stack 1M PR ends a constituent's 150 000 levels", p.returncode == 71 and PAR_LINE in p.stderr, f"status {p.returncode}")
            p = run([task_small], PA68_TASK_STACK="512M")
            judge(f"order ({wrap}): PA68_TASK_STACK=512M runs them", p.returncode == 0 and p.stdout == "150000\n", f"status {p.returncode}")

        # ---- workers
        loop = compiled("loop_" + wrap, f"PR main stack 1G PR\nBEGIN PURE PROC depth = (INT n) INT: (n = 0 | 0 | 1 + depth (n - 1));\n"
                                       f"  [] INT r = DPAR FOR i TO 256 DO depth (100000 + i) OD;\n  print ((whole (r[256], 0), newline)) END\n", wrap)
        if loop and wrap == "pa68nc":
            p = run([loop], PA68_WORKERS=128, PA68_TASK_STACK="1T")
            judge(f"workers ({wrap}): a worker the system cannot give a stack of 1 TiB ends the program", p.returncode == 71 and "the stack of a worker (1024 GiB) cannot be had" in p.stderr, f"status {p.returncode} {p.stderr[-200:]!r}")
        # (X203b's room on the user task's own stack: a recursion that allocates polls at every allocation under the
        #  collector's stress mode, and a poll near the end is that stack's end, with the user task's words)
        alloc = compiled("alloc_" + wrap, "PR main stack 1M PR\nBEGIN PROC down = (INT n) INT: BEGIN STRING s = whole (n, 0); UPB s + down (n + 1) END;\n"
                                          "  print ((whole (down (1), 0), newline)) END\n", wrap)
        if alloc:
            p = run([alloc], PA68_GC="stress")
            judge(f"room ({wrap}): a recursion that allocates ends the user task's own stack with its words", p.returncode == 71 and LINE in p.stderr and "parallel" not in p.stderr, f"status {p.returncode} {p.stderr[-200:]!r}")
        if loop:
            p = run([loop], PA68_WORKERS=128, PA68_TASK_STACK="1M")
            judge(f"workers ({wrap}): a task stack of 1 MiB ends an iteration at 128 workers", p.returncode == 71 and "exhausted in task main/DPAR FOR@" in p.stderr, f"status {p.returncode} {p.stderr[-200:]!r}")
            p = run([loop], PA68_WORKERS=128, PA68_TASK_STACK="512M")
            judge(f"workers ({wrap}): a task stack of 512 MiB runs every iteration at 128 workers", p.returncode == 0 and p.stdout == "100256\n", f"status {p.returncode} {p.stderr[-200:]!r}")

    # ---- session
    pa68i = os.path.join(s0, "pa68i")
    deep_input = DEEP.replace("PROC depth", "PROC depth", 1)[:-1] + "\nprint ((whole (depth (150000), 0), newline))\nprint ((\"after\", newline))\n"
    p = run([pa68i, "--native", "--standard", std], input=deep_input, PA68_MAIN_STACK="1M")
    judge("session (compiled): PA68_MAIN_STACK=1M: the input's stack ends and the session goes on", LINE in p.stderr and "after" in p.stdout and "150000" not in p.stdout, f"{p.stdout[-200:]!r} {p.stderr[-200:]!r}")
    p = run([pa68i, "--native", "--standard", std], input=deep_input)
    judge("session (compiled): without it the input runs on the session's own stack", "150000" in p.stdout, f"{p.stdout[-200:]!r} {p.stderr[-200:]!r}")
    need = source("needsmall", "PR main stack 1M PR\nMODULE NEEDSMALL = DEF PUB INT small = 1; SKIP FED\n")
    p = run([pa68i, "--native", "--standard", std, "--prelude", need], input=deep_input)
    judge("session (compiled): a module given with --prelude asks for 1 MiB: the input's stack ends", LINE in p.stderr and "after" in p.stdout and "150000" not in p.stdout, f"{p.stdout[-200:]!r} {p.stderr[-200:]!r}")
    p = run([pa68i, "--standard", std], input=deep_input)
    judge("session (interpreting): the default depth of calls ends 150 000 levels", LINE in p.stderr and "after" in p.stdout, f"{p.stdout[-200:]!r}")
    p = run([pa68i, "--standard", std], input=deep_input, PA68_MAIN_STACK="1G")
    judge("session (interpreting): PA68_MAIN_STACK=1G raises the depth of calls", "150000" in p.stdout and "after" in p.stdout, f"{p.stdout[-200:]!r} {p.stderr[-200:]!r}")

    # ---- interp
    pa68run = os.path.join(s0, "pa68run")
    plain_deep = source("plain_deep", f"BEGIN {DEEP} print ((whole (depth (150000), 0), newline)) END\n")
    main_deep = source("main_deep", f"PR main stack 256M PR\nBEGIN {DEEP} print ((whole (depth (150000), 0), newline)) END\n")
    p = run([pa68run, "--standard", std, plain_deep])
    judge("interp: the default depth of calls ends 150 000 levels", p.returncode == 71 and LINE in p.stderr, f"status {p.returncode}")
    p = run([pa68run, "--standard", std, plain_deep], PA68_MAIN_STACK="64M")
    judge("interp: PA68_MAIN_STACK=64M raises it", p.returncode == 0 and p.stdout == "150000\n", f"status {p.returncode}")
    p = run([pa68run, "--standard", std, main_deep], PA68_CALL_DEPTH="1000")
    judge("interp: PA68_CALL_DEPTH=1000 stays below the depth PR main stack 256M PR asks for", p.returncode == 0 and p.stdout == "150000\n", f"status {p.returncode}")
    p = run([pa68run, "--standard", std, main_deep], PA68_MAIN_STACK="1M")
    judge("interp: PA68_MAIN_STACK=1M is the main stack over PR main stack 256M PR, as on the compiled engines: 150 000 levels end",
          p.returncode == 71 and LINE in p.stderr, f"status {p.returncode}")
    # (the review's F4: every engine takes the variable over the units' pragmats; the interpreter's depth stays 100 000)
    dp = source("dp200k", f"PR main stack 64M PR\nBEGIN {DEEP} print ((whole (depth (200000), 0), newline)) END\n")
    for eng in ("pa68run", "pa68nrun", "pa68crun", "pa68jrun"):
        p = run([os.path.join(s0, eng), "--standard", std, dp], PA68_MAIN_STACK="1M")
        judge(f"variable: PA68_MAIN_STACK=1M over PR main stack 64M PR ends 200 000 levels on {eng}", p.returncode == 71 and LINE in p.stderr, f"status {p.returncode}")
    small_mid = source("small_mid", f"PR main stack 1M PR\nBEGIN {DEEP} print ((whole (depth (50000), 0), newline)) END\n")
    p = run([pa68run, "--standard", std, small_mid])
    judge("interp: PR main stack 1M PR does not lower the depth of calls: 50 000 levels run", p.returncode == 0 and p.stdout == "50000\n", f"status {p.returncode}")
    p = run([pa68run, "--standard", std, plain_deep], PA68_MAIN_STACK="1GB")
    judge("interp: a malformed PA68_MAIN_STACK ends the run with status 2", p.returncode == 2 and "is not a stack size" in p.stderr, f"status {p.returncode}")

    # ---- tools
    hello = source("hello", "BEGIN print ((\"hello\", newline)) END\n")
    p = run([os.path.join(s0, "pa68nrun"), "--standard", std, hello], PA68_MAIN_STACK="64K", PA68_TASK_STACK="64K")
    judge("tools: the stage-0 compiler runs under PA68_MAIN_STACK=64K", p.returncode == 0 and p.stdout == "hello\n", f"status {p.returncode} {p.stderr[-200:]!r}")
    if a.stage1:
        p = run([os.path.join(os.path.abspath(a.stage1), "pa68run"), "--standard", std, hello], PA68_MAIN_STACK="64K", PA68_TASK_STACK="64K")
        judge("tools: the stage-1 interpreter runs under PA68_MAIN_STACK=64K", p.returncode == 0 and p.stdout == "hello\n", f"status {p.returncode} {p.stderr[-200:]!r}")

    print(f"stacks: {n[0]} cases, {len(bad)} failures")
    shutil.rmtree(work, ignore_errors=True)   # (its programs and texts: a check leaves nothing in its TMPDIR)
    sys.exit(1 if bad else 0)

main()
