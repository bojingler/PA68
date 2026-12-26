#!/usr/bin/env python3
"""The call of a C function whose hole is marked BLOCKING, in the native text (F6b; spec/foreign_interface.md 5.3).

Before such a call the thread leaves the pool's count of active workers (pa_x_h_blocking_begin) and behind it it comes
back (pa_x_h_blocking_end).  Between the two no collection may come and nothing may be allocated: the thread is not
counted there, so a collection it took part in would run beside the workers that are.  What a program prints cannot
show a poll at that place (it is a fault only when a collection is due at that very moment), nor a call that is not
bracketed (the collector only waits longer).  So the decision is read from the text, for the routines of the
program itself:
  - a call of a function named by --waits stands between a begin and its end;
  - between a begin and its end stand the loading of arguments, exactly one call, of such a function, and the
    storing of its result: no poll (pa_gc_pending), no other call;
  - nothing between a begin and its end touches the state of the thread (%fs:) but the word of the call in progress
    (X267, pa_c_call): for a constituent of a parallel clause a helper thread runs there, on the constituent's stack
    (F6b-2), and it is that thread's word which the call sets, to its node right before the call and to 0 right behind;
  - a function named by --plain is called outside every such bracket;
  - there are at least --min bracketed calls.
With --c-compiler (X153) the C text of the program is read as well: between a statement `pa_h_blocking_begin();` and its
`pa_h_blocking_end();` stands one call of a C function (`pa_f_N (`, declared there), between the two stores of the
thread's word (PA_C_CALL, PA_C_BACK), and nothing of the runtime (no
`pa_x_` routine, no `free` or `malloc`, no poll): the copy of a row value that is not the program's own is made before
the bracket and given back behind it there too.
Usage: waits-check.py [--compiler "PA68C --native [options]"] [--c-compiler "PA68C [options]"] --waits NAME,... [--plain NAME,...] [--min N] FILE"""
import argparse, os, re, resource, subprocess, sys, tempfile
from limited import run_limited

def roomy_stack():
    """the compiler's stack grows with its input: as much as the limits of the recipe allow (tools/limits.sh), never without a limit"""
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", default=None); ap.add_argument("--waits", required=True); ap.add_argument("--plain", default="")
    ap.add_argument("--min", type=int, default=1); ap.add_argument("--timeout", type=int, default=600, help="seconds for the compiler")
    ap.add_argument("--c-compiler", default=None, help="the compiler that writes the C text (pa68c without --native); without --compiler the C text alone is read")
    ap.add_argument("file")
    a = ap.parse_args()
    if not a.compiler and not a.c_compiler: sys.exit("waits-check.py: --compiler, --c-compiler or both")
    waits = set(n for n in a.waits.split(",") if n); plain = set(n for n in a.plain.split(",") if n)
    lines = []
    if a.compiler:
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "text.s")
            p = run_limited(a.compiler.split() + ["-o", out, a.file], a.timeout, preexec_fn=roomy_stack)
            if p.returncode != 0 or not os.path.exists(out):
                print(f"waits: the compiler failed on {a.file} (status {p.returncode})\n{p.stderr[:400]}"); sys.exit(1)
            lines = open(out).read().split("\n")
    bad = []; bracketed = 0; routines = 0
    i = 0
    while i < len(lines):
        m = re.match(r"# routine (\d+): .* at (\S+):(\d+):\d+", lines[i].strip())
        if not m or m.group(2) != a.file: i += 1; continue
        routines += 1; where = f"routine {m.group(1)} (line {m.group(3)})"
        j = i + 1; inside = False; calls = []
        while j < len(lines) and ".cfi_endproc" not in lines[j] and not lines[j].strip().startswith("# routine "):
            t = lines[j].strip(); j += 1
            c = re.match(r"call\s+(\S+)", t)
            if c and c.group(1) == "pa_x_h_blocking_begin":
                if inside: bad.append(f"{where}: a begin inside a begin")
                inside = True; calls = []; order = []
            elif c and c.group(1) == "pa_x_h_blocking_end":
                if not inside: bad.append(f"{where}: an end without a begin")
                elif len(calls) != 1 or calls[0] not in waits: bad.append(f"{where}: between a begin and its end stand the calls {calls or 'none'}, not one call of a function that waits")
                elif order != ["node", "call", "none"]: bad.append(f"{where}: around the call of {calls[0]} the word of the thread is set so: {order}")
                else: bracketed += 1
                inside = False
            elif c:
                name = c.group(1).split("@")[0]
                if inside: calls.append(name); order.append("call")
                elif name in waits: bad.append(f"{where}: {name} is called outside a begin and its end")
                if inside and name in plain: bad.append(f"{where}: {name}, whose hole has no mark, is called between a begin and its end")
            elif inside and "pa_gc_pending" in t: bad.append(f"{where}: a poll between a begin and its end")
            elif inside and re.match(r"movl\s+\$\d+, %fs:pa_c_call@tpoff$", t): order.append("none" if re.match(r"movl\s+\$0,", t) else "node")
            elif inside and "%fs:" in t: bad.append(f"{where}: the state of the thread is touched between a begin and its end: {t[:60]}")
        if inside: bad.append(f"{where}: a begin without its end")
        i = j
    if a.compiler and routines == 0: bad.append("no routine of the program in the native text")
    if a.compiler and bracketed < a.min: bad.append(f"{bracketed} bracketed calls, at least {a.min} expected")
    c_brackets = 0
    if a.c_compiler:
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "text.c")
            p = run_limited(a.c_compiler.split() + ["-o", out, a.file], a.timeout, preexec_fn=roomy_stack)
            if p.returncode != 0 or not os.path.exists(out): bad.append(f"the C compiler failed (status {p.returncode})")
            else:
                inside = False; calls = 0; at = 0
                for k, t in enumerate(open(out, errors="replace").read().split("\n")):
                    t = t.strip()
                    if t == "pa_h_blocking_begin();":
                        if inside: bad.append(f"C text line {k + 1}: a begin inside a begin")
                        inside = True; calls = 0; at = k + 1; order = []
                    elif t == "pa_h_blocking_end();":
                        if not inside: bad.append(f"C text line {k + 1}: an end without a begin")
                        elif calls != 1: bad.append(f"C text line {at}: {calls} calls of a C function between a begin and its end")
                        elif order != ["node", "call", "none"]: bad.append(f"C text line {at}: around the call the word of the thread is set so: {order}")
                        else: c_brackets += 1
                        inside = False
                    elif inside:
                        n = 0 if t.startswith("extern ") else len(re.findall(r"\bpa_f_\d+\(", t)); calls += n; order += ["call"] * n
                        if re.match(r"PA_C_CALL\([1-9]\d*\);$", t): order.append("node")
                        elif t == "PA_C_BACK;": order.append("none")
                        for word in ("pa_x_", "free(", "malloc(", "pa_gc_pending"):
                            if word in t: bad.append(f"C text line {k + 1}: {word.rstrip('(')} between a begin and its end: {t[:70]}")
                if inside: bad.append("C text: a begin without its end")
                if c_brackets < a.min: bad.append(f"C text: {c_brackets} bracketed calls, at least {a.min} expected")
    for b in bad: print(f"WAITS FAIL {a.file}: {b}")
    print(f"waits: {a.file}: {routines} routines, {bracketed} calls between a begin and its end{f', {c_brackets} in the C text' if a.c_compiler else ''}, {len(bad)} failures")
    sys.exit(1 if bad else 0)

main()
