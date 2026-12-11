#!/usr/bin/env python3
"""stackend-check.py EXE [--native PROGRAM ...]: where a stack ends (X203).

EXE is tests/native/stackend_test.c linked with the runtime.  The runtime's handler of a fault (stack_fault in
rt/c/pa68par.c) takes a fault for the end of a stack, the failure resource exhaustion (status 71), only where it lies in
the guard of the stack in use: the main thread's, asked when the runtime starts (the gap of the kernel on either side of
the end its limit gives it), a worker's, asked when the worker starts, or the stack of the fiber that runs a constituent.
Every other fault is the system's (SIGSEGV).  Each case of the test runs in a process of its own under a stack limit of
64 MiB (`main-near` puts a mapping below the main thread's stack, which the stack then meets before its limit):

  the end of a stack, the failure:       main-recurse, main-near, worker-recurse, inplace-recurse, fiber-recurse (the
                                         constituent's line)
  a protected page above the stack       main-above (above the main thread's stack), main-touch, worker-touch, fiber-touch
  pointer, the system's fault:           (a page of the stack's own above the stack pointer: before X203 any fault up to a
                                         mebibyte above it was the end of the stack)

and, where the hard limit lets this run lift the stack's limit (not under the recipes of the Makefile, whose hard limit is
8 GiB), main-recurse without a limit and with the address space limited (the test of before X203 stays there: the owner's
Q6).  A case that cannot be set up where it runs fails the check, except that one, which is named as not tried.

A PROGRAM is a native executable of a test of tests/limits whose frames, task frames or stack arguments are larger than
the guard below a stack (1 MiB), with its text beside it (PROGRAM.s, as pa68nc leaves it).  Its text must lower the
stack pointer by no more than the margin of the native emitter (64 KiB) at a step, and every larger area must be taken
by the emitter's probes, page by page from the top down (sp_down in src/backend/amdsysv.a68): a loop where r11 is free,
else the pages written out; the texts together must have each of the three forms (a routine's frame, a task's frame,
stack arguments).  And it runs on the main thread under 32 stack limits a quarter mebibyte apart from 64 MiB, which put
the end of the stack at every place of the pattern its frames make, and must end with the failure every time: a frame
that stepped over the guard ends with the system's fault where its first store lies below the guard, which happens
under some of the limits only."""
import argparse, os, re, resource, signal, sys, threading
from concurrent.futures import ThreadPoolExecutor
from limited import run_limited

threading.stack_size(4 << 20)   # (the pool's threads start programs and wait: tools/limits.sh)
MARGIN = 65536
LOOP = ["{L}:", "subq $4096, %rsp", "cmpq %r11, %rsp", "jbe {D}", "orq $0, (%rsp)", "jmp {L}", "{D}:", "movq %r11, %rsp", "orq $0, (%rsp)"]

def text_rules(path):   # (failures, forms found): the steps of the stack pointer in a native text
    bad, forms = [], set()
    lines = [l.strip() for l in open(path, errors="replace") if not l.strip().startswith((".loc", ".cfi"))]
    owner = "?"; label = re.compile(r"^([A-Za-z_][\w.$]*):$"); sub = re.compile(r"^subq \$(\d+), %rsp$"); lea = re.compile(r"^leaq -(\d+)\(%rsp\), %r11$")
    kind = lambda o: "a task's frame" if o.startswith("pa_th") else "a routine's frame"
    i = 0
    while i < len(lines):
        l = lines[i]
        m = label.match(l)
        if m and not l.startswith(".L"): owner = m.group(1)
        m = lea.match(l)
        if m and int(m.group(1)) > MARGIN:
            got = lines[i + 1:i + 1 + len(LOOP)]
            lab = got[0][:-1] if got and got[0].endswith(":") else "?"; done = got[3].split()[-1] if len(got) > 3 else "?"
            want = [w.replace("{L}", lab).replace("{D}", done) for w in LOOP]
            if got != want: bad.append(f"{path}: {owner}: the area of {m.group(1)} bytes is not taken by the probe loop: {got}")
            else: forms.add(kind(owner))
            i += 1 + len(LOOP); continue
        m = sub.match(l)
        if m:
            n = int(m.group(1))
            if n > MARGIN: bad.append(f"{path}: {owner}: the stack pointer lowered by {n} bytes at one step")
            if n == 4096 and i + 1 < len(lines) and lines[i + 1] == "orq $0, (%rsp)":   # (the pages written out: a run of them, then the rest)
                k = i
                while k + 1 < len(lines) and lines[k] == "subq $4096, %rsp" and lines[k + 1] == "orq $0, (%rsp)": k += 2
                rest = sub.match(lines[k]) if k < len(lines) else None
                if rest and int(rest.group(1)) < 4096 and k + 1 < len(lines) and lines[k + 1] == "orq $0, (%rsp)": k += 2   # (the rest below a page)
                if (k - i) // 2 * 4096 > MARGIN: forms.add("stack arguments")
                i = k; continue
        i += 1
    return bad, forms

STACK = 64 << 20
OWN = "pa68: error F-resource-exhaustion: the stack is exhausted"
PAR = "pa68: error F-resource-exhaustion: the stack of a parallel constituent is exhausted"
CASES = [("main-recurse", 1, "own"), ("main-near", 1, "own"), ("main-above", 1, "fault"), ("main-touch", 1, "fault"),
         ("worker-recurse", 4, "own"), ("worker-touch", 4, "fault"), ("inplace-recurse", 1, "own"),
         ("fiber-recurse", 1, "par"), ("fiber-touch", 1, "fault")]

def judge(p, expect):
    err = p.stderr
    if p.returncode == 3: return "not tried: " + (p.stdout.strip() or "?")
    if expect == "fault":
        if p.returncode == -signal.SIGSEGV and "F-resource-exhaustion" not in err: return None
        return f"wanted the system's fault (SIGSEGV), got status {p.returncode}: {(err.strip().splitlines() or [''])[-1][:160]}"
    want = OWN if expect == "own" else PAR
    if p.returncode == 71 and want in err and (expect == "par" or PAR not in err): return None
    return f"wanted status 71 and `{want}`, got status {p.returncode}: {(err.strip().splitlines() or [''])[-1][:160]}"

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("exe")
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--native", action="append", default=[], help="a native executable of a test that recurses with large frames, PROGRAM.s beside it")
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    def limits(stack, space=None):
        def set_them():
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
            resource.setrlimit(resource.RLIMIT_STACK, (stack if hard == resource.RLIM_INFINITY or stack <= hard else hard, hard))
            if space is not None: resource.setrlimit(resource.RLIMIT_AS, (space, space))
        return set_them
    bad = 0
    for case, workers, expect in CASES:
        p = run_limited([a.exe, case], a.timeout, preexec_fn=limits(STACK), env=dict(os.environ, PA68_WORKERS=str(workers)))
        why = judge(p, expect)
        if why: bad += 1; print(f"STACKEND FAIL {case} ({workers} workers): {why}")
        else: print(f"stackend: {case} ({workers} workers): {'the system' + chr(39) + 's fault' if expect == 'fault' else 'the failure resource exhaustion'}")
    if resource.getrlimit(resource.RLIMIT_STACK)[1] == resource.RLIM_INFINITY:
        p = run_limited([a.exe, "main-recurse"], a.timeout, preexec_fn=limits(resource.RLIM_INFINITY, 4 << 30), env=dict(os.environ, PA68_WORKERS="1"))
        why = judge(p, "own")
        if why: bad += 1; print(f"STACKEND FAIL main-recurse without a stack limit (4 GiB of address space): {why}")
        else: print("stackend: main-recurse without a stack limit (4 GiB of address space): the failure resource exhaustion")
    else:
        print(f"stackend: main-recurse without a stack limit: not tried (the hard limit of the stack is {resource.getrlimit(resource.RLIMIT_STACK)[1] >> 10} KiB here)")
    forms = set()
    for exe in a.native:
        fails, found = text_rules(exe + ".s"); forms |= found
        for f in fails: bad += 1; print("STACKEND FAIL " + f)
    if a.native:
        missing = {"a routine's frame", "a task's frame", "stack arguments"} - forms
        if missing: bad += 1; print(f"STACKEND FAIL the native texts have no area of {', '.join(sorted(missing))} above {MARGIN} bytes")
        else: print(f"stackend: the native texts lower the stack pointer by at most {MARGIN} bytes at a step, larger areas page by page (a routine's frame, a task's frame, stack arguments)")
    runs = [(exe, (64 << 20) + k * (256 << 10)) for exe in a.native for k in range(32)]
    def sweep(job):
        exe, lim = job
        return exe, lim, judge(run_limited([exe], a.timeout, preexec_fn=limits(lim), env=dict(os.environ, PA68_WORKERS="1")), "own")
    with ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(sweep, runs))
    for exe in a.native:
        wrong = [(lim, why) for e, lim, why in results if e == exe and why]
        for lim, why in wrong: bad += 1; print(f"STACKEND FAIL {os.path.basename(exe)} under a stack of {lim >> 10} KiB: {why}")
        if not wrong: print(f"stackend: {os.path.basename(exe)} under 32 stack limits from 64 MiB a quarter mebibyte apart: the failure resource exhaustion every time")
    if bad: sys.exit(f"stackend-check: {bad} of the cases failed")
    print("stackend-check: ok")

main()
