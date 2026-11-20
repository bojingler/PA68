#!/usr/bin/env python3
"""What the emitted texts write for the bytes of a C function's arguments that are no value (X100; spec/foreign_interface.md 3.1).

A C function sees zeros in the padding of a structure and in the six bytes behind a long real: in a value it is
given, behind a name, in the elements of a row.  Three things about that show in no output and are read from the
texts here, the native one and the C one, routine by routine of the program (each makes one call and is named for
what it shows):
  - ONLY such a call pays: a routine named plain_... has no line for it at all (no mask, no pass of the runtime, no
    cleared copy);
  - a value is cleared where it is handed over: padded_value has the mask of its register (natively) or the cleared
    copy (in C), long_value the zeros behind the ten bytes on the stack (natively) or the copy in a structure (in C);
    own_call, which gives the same structure to a C function and to a routine of the program, has that once;
  - what is lent is written by the runtime BEFORE the call, and before the program says that it waits: padded_name
    has one pass over a name, long_row one over a row, and in waiting_... the pass stands before `blocking begin`
    with nothing of it between that and `blocking end`.
With --rows the program is the one for the row behind the name of one of its elements: ..._around has one pass over
the whole row before the call (waiting_around before `blocking begin`); one_element (the name through an identity)
has the pass over one name and none over the row; plain_around (elements without such bytes) and through_variable
(a call of a routine variable) have none over a row.
Usage: cpad-check.py --compiler "PA68C [options]" [--rows] FILE      (the compiler is run with and without --native)"""
import argparse, os, re, resource, subprocess, sys, tempfile
from limited import run_limited

def roomy_stack():
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

HEAD = re.compile(r"^(?:# |/\* )routine \d+: routine(?: \w+)? at .*:(\d+):\d+")   # (the C text names a routine by its place alone)
ANY = {"native": re.compile(r"pa_x_c_pad|movabsq \$0x[0-9a-f]{16}, %rax|andq %rax,|mov[qlwb] \$0, \d+\+\d+\(%rsp\)"),
       "C": re.compile(r"pa_x_c_pad|pa_x_c_value|struct s_t\d+|struct o_t\d+")}
NAME = {"native": re.compile(r"call pa_x_c_pad$"), "C": re.compile(r"pa_x_c_pad\(")}
ROW = {"native": re.compile(r"call pa_x_c_pad_row$"), "C": re.compile(r"pa_x_c_pad_row\(")}
AROUND = {"native": re.compile(r"call pa_x_c_pad_around$"), "C": re.compile(r"pa_x_c_pad_around\(")}
MASK = {"native": re.compile(r"andq %rax, %r"), "C": re.compile(r"  \w+ t\d+; \{ \w+ whole = .*pa_x_c_value\(&t\d+, &whole, sizeof whole, \(const int32_t\[\]\)\{1, 1, 7\}\); \}")}
LONG = {"native": re.compile(r"mov[lw] \$0, \d+\+\d+\(%rsp\)"), "C": re.compile(r"struct s_t\d+ \{ long double v; \} t\d+; .*pa_x_c_value\(&t\d+, &whole, sizeof whole, \(const int32_t\[\]\)\{1, 10, 6\}\); \}")}
# (a structure of more than sixteen bytes: on the stack; in the C text an array of bytes of its size and alignment, cleared there)
WIDE = {"native": re.compile(r"mov[qlwb] \$0, \d+\+\d+\(%rsp\)"),
        "C": re.compile(r"struct o_t\d+ \{ unsigned char b\[sizeof\(\w+\)\]; \} __attribute__\(\(aligned\(_Alignof\(\w+\)\)\)\) t\d+; .*pa_x_c_value\(&t\d+, &whole, sizeof whole, \(const int32_t\[\]\)\{3, 1, 7, 17, 7, 33, 7\}\); \}")}
BEGIN = {"native": re.compile(r"call pa_x_h_blocking_begin"), "C": re.compile(r"pa_h_blocking_begin\(\)")}
END = {"native": re.compile(r"call pa_x_h_blocking_end"), "C": re.compile(r"pa_h_blocking_end\(\)")}
CALL = {"native": re.compile(r"call ffitest_p_\w+"), "C": re.compile(r"= pa_f_\d+\(")}

def routines(text, names):
    """the lines of every routine of the program that is declared `PROC name = (` on a line of its own: by that line"""
    found = {}; name = None
    for line in text.splitlines():
        m = HEAD.match(line)
        if m: name = names.get(int(m.group(1))); found.update({name: []} if name else {})
        elif line.startswith("# routine ") or line.startswith("/* routine "): name = None
        elif name is not None: found[name].append(line)
    return found

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--rows", action="store_true")
    ap.add_argument("--timeout", type=int, default=600); ap.add_argument("file")
    a = ap.parse_args()
    bad = []; seen = 0
    names = {k: m.group(1) for k, l in enumerate(open(a.file).read().splitlines(), 1) for m in [re.match(r"\s*PROC (\w+) = \(", l)] if m}
    with tempfile.TemporaryDirectory() as d:
        for kind, more, ext in (("native", ["--native"], "s"), ("C", [], "c")):
            out = os.path.join(d, "text." + ext)
            p = run_limited(a.compiler.split() + more + ["-o", out, a.file], a.timeout, preexec_fn=roomy_stack)
            if p.returncode != 0 or not os.path.exists(out):
                print(f"cpad: the compiler failed on {a.file} (status {p.returncode})\n{p.stderr[:400]}"); sys.exit(1)
            rs = routines(open(out, errors="replace").read(), names)
            def count(name, pattern): return sum(1 for l in rs[name] if pattern[kind].search(l))
            def first(name, pattern): return next((k for k, l in enumerate(rs[name]) if pattern[kind].search(l)), -1)
            def need(name):
                if name not in rs: bad.append(f"{kind}: no routine {name} in the text"); return None
                return name
            def say(cond, name, what):
                nonlocal seen
                seen += 1
                if not cond: bad.append(f"{kind}: {name}: {what}")
            def before_bracket(key, name, pattern, what):
                at, begin, end = first(key, pattern), first(key, BEGIN), first(key, END)
                say(0 <= at < begin < end, name, f"{what} does not stand before `blocking begin`")
                say(not any(ANY[kind].search(l) for l in rs[key][begin:end + 1]), name, "a line for the arguments' bytes stands between `blocking begin` and `blocking end`")
            if not a.rows:
                for name in ("plain_value", "plain_name"):
                    key = need(name)
                    if key: say(count(key, ANY) == 0, name, "a call whose parameters have no such bytes has a line for them")
                key = need("padded_value")
                if key: say(count(key, MASK) == 1 and count(key, NAME) + count(key, ROW) == 0, "padded_value", "not exactly one mask (or cleared copy) of the padding, or a pass of the runtime")
                key = need("own_call")
                if key: say(count(key, MASK) == 1, "own_call", "the padding is cleared for a routine of the program too, or not for the C function")
                key = need("padded_name")
                if key: say(count(key, NAME) == 1 and count(key, ROW) + count(key, AROUND) + count(key, MASK) == 0 and first(key, NAME) < first(key, CALL), "padded_name", "not exactly one pass over the name, before the call")
                key = need("long_value")
                if key: say(count(key, LONG) >= 1 and count(key, NAME) + count(key, ROW) == 0, "long_value", "the six bytes behind the long real are not cleared where it is handed over")
                key = need("wide_value")
                if key: say(count(key, WIDE) >= 1 and count(key, NAME) + count(key, ROW) == 0 and (kind == "native" or count(key, MASK) == 0), "wide_value",
                            "a structure of more than sixteen bytes is not handed over as bytes of its size with the runs cleared (C), or its copy on the stack is not cleared (native)")
                key = need("long_row")
                if key: say(count(key, ROW) == 1 and count(key, NAME) == 0 and first(key, ROW) < first(key, CALL), "long_row", "not exactly one pass over the row, before the call")
                key = need("waiting_name")
                if key: say(count(key, NAME) == 1, "waiting_name", "not exactly one pass over the name"); before_bracket(key, "waiting_name", NAME, "the pass over the name")
            else:
                for name in ("row_around", "long_around", "grid_around"):
                    key = need(name)
                    if key: say(count(key, AROUND) == 1 and 0 <= first(key, AROUND) < first(key, CALL), name, "not exactly one pass over the row behind the name, before the call")
                key = need("waiting_around")
                if key: say(count(key, AROUND) == 1, "waiting_around", "not exactly one pass over the row behind the name"); before_bracket(key, "waiting_around", AROUND, "the pass over the row")
                key = need("one_element")
                if key: say(count(key, AROUND) == 0 and count(key, NAME) == 1, "one_element", "a name through an identity is one element: one pass over the name, none over a row")
                key = need("plain_around")
                if key: say(count(key, ANY) == 0, "plain_around", "a row whose elements have no such bytes has a line for them")
                key = need("through_variable")
                if key: say(count(key, AROUND) == 0, "through_variable", "a call of a routine variable has a pass over a row")
    if bad:
        print(f"CPAD FAIL {a.file}:"); [print("  " + b) for b in bad]; sys.exit(1)
    print(f"cpad: {os.path.basename(a.file)}: {seen} decisions read from the native and the C text")

if __name__ == "__main__":
    main()
