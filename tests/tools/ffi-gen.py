#!/usr/bin/env python3
"""Generated calls of C functions (WP F; spec/foreign_interface.md 3.1, 4.1, 12): for every seed a small C library of
functions with random signatures, a PA/68 program that declares them as holes and calls them, and a C program that
makes the same calls on storage of the same shape and prints the same lines.  The C program's output is what every
engine must print.

A calling convention is not tested by the shapes its author thinks of: the first review of the foreign interface
found a sixteen-byte argument misplaced on the stack after an odd number of stack words with exactly such a
generator, in its first batch (2026-11-12).  What is generated: every scalar mode as a parameter and as the result
(truth values, characters, integers and words of 8 to 128 bits, the three real formats), up to fourteen parameters, so
that all classes run out of registers in every order; names of scalars (variables, elements of rows, the nil name, one
name twice), which the function reads and writes; rows by value and behind names (whole and trimmed, of every
length from none), the latter written by the function, and a name of an element together with the row behind a name
that it lies in; calls of the hole's identifier and calls through a routine variable, at the outer level and inside
a routine, some levels down a recursion.  What is not: two rows that overlap without one containing the other (the
reference engine lends them apart, as the specification says), reals that a float does not hold.

Usage: ffi-gen.py --build STAGE0 --seed N [--count K] [--out DIR] [--jobs J] [--keep]
       ffi-gen.py --seed N --emit DIR        (the three texts of one seed, nothing run)"""
import argparse, os, random, shutil, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from limited import run_limited

threading.stack_size(1 << 20)   # (a finite stack limit gives every thread the whole of it otherwise)

class Scalar:
    def __init__(self, mode, ctype, kind, bits):
        self.mode, self.c, self.kind, self.bits = mode, ctype, kind, bits

SCALARS = [Scalar("INT8", "int8_t", "int", 8), Scalar("INT16", "int16_t", "int", 16), Scalar("INT32", "int32_t", "int", 32),
           Scalar("INT", "int64_t", "int", 64), Scalar("INT128", "__int128", "int", 128),
           Scalar("BITS8", "uint8_t", "bits", 8), Scalar("BITS16", "uint16_t", "bits", 16), Scalar("BITS32", "uint32_t", "bits", 32),
           Scalar("BITS", "uint64_t", "bits", 64), Scalar("BITS128", "unsigned __int128", "bits", 128),
           Scalar("BOOL", "bool", "bool", 8), Scalar("CHAR", "uint32_t", "char", 32),
           Scalar("REAL32", "float", "real", 32), Scalar("REAL", "double", "real", 64), Scalar("REAL80", "long double", "real", 80)]
PREFIX = {8: "SHORT SHORT SHORT ", 16: "SHORT SHORT ", 32: "SHORT ", 64: "", 128: "LONG ", 80: "LONG "}

def value(r, t):
    """a value of the scalar: an integer for the integral kinds, eighths for the reals"""
    if t.kind == "int":
        top = (1 << (t.bits - 1)) - 1
        return r.choice([0, 1, -1, top, -top, r.randint(-top, top), r.randint(-100, 100)])
    if t.kind == "bits":
        top = (1 << t.bits) - 1
        return r.choice([0, 1, top, 1 << (t.bits - 1), r.randint(0, top), r.randint(0, 255)])
    if t.kind == "bool": return r.randint(0, 1)
    if t.kind == "char": return r.choice([65, 97, 122, 233, 8364, 128512, 1114111, r.randint(32, 126)])
    return r.randint(-8000, 8000)   # eighths

def a68(t, v):
    """the PA/68 text of the value (an operand: a negative one in parentheses)"""
    p = PREFIX[t.bits]
    if t.kind == "int": return f"{p}{v}" if v >= 0 else f"(-{p}{-v})"
    if t.kind == "bits": return f"{p}16r{v:x}"
    if t.kind == "bool": return "TRUE" if v else "FALSE"
    if t.kind == "char": return f"REPR {v}"
    text = f"{abs(v) // 8}.{abs(v) % 8 * 125:03d}"
    return f"{p}{text}" if v >= 0 else f"(-{p}{text})"

def c(t, v):
    """the C text of the value"""
    if t.kind in ("int", "bits") and t.bits == 128:
        u = v & ((1 << 128) - 1)
        return f"(({t.c})WIDE(0x{u >> 64:x}ULL, 0x{u & ((1 << 64) - 1):x}ULL))"
    if t.kind == "int": return f"(({t.c})({v}LL))" if v > -(1 << 63) else f"(({t.c})(-{-v - 1}LL - 1))"
    if t.kind == "bits": return f"(({t.c})0x{v:x}ULL)"
    if t.kind == "bool": return "true" if v else "false"
    if t.kind == "char": return f"((uint32_t){v})"
    suffix = {32: "f", 64: "", 80: "L"}[t.bits]
    return f"({v / 8!r}{suffix})"

def shown(t, e):
    """the PA/68 unit that shows the value e of the scalar as text"""
    if t.kind == "int": return f"whole ({e}, 0)"
    if t.kind == "bits": return f"whole (ABS {e}, 0)"
    if t.kind == "bool": return f'({e} | "T" | "F")'
    if t.kind == "char": return f"whole (ABS {e}, 0)"
    return f"fixed ({e}, 0, 3)"

def c_shown(t, e):
    """the C statement that prints the same text"""
    if t.kind == "int" or t.kind == "bits":
        signed = {8: "int8_t", 16: "int16_t", 32: "int32_t", 64: "int64_t", 128: "__int128"}[t.bits]
        return f"show_wide((__int128)({signed})({e}));"
    if t.kind == "bool": return f'fputs(({e}) ? "T" : "F", stdout);'
    if t.kind == "char": return f"show_wide((__int128)({e}));"
    return f"show_fixed((long double)({e}));"

HEAD = r'''#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#define WIDE(high, low) (((unsigned __int128)(high) << 64) | (unsigned __int128)(low))
'''
SHOWERS = r'''
static void show_wide(__int128 v) {   /* as whole (v, 0) writes it */
  char text[48]; int n = 0; unsigned __int128 u = v < 0 ? -(unsigned __int128)v : (unsigned __int128)v;
  do { text[n++] = (char)('0' + (int)(u % 10)); u /= 10; } while (u);
  if (v < 0) putchar('-');
  while (n) putchar(text[--n]);
}
static void show_fixed(long double x) {   /* as fixed (x, 0, 3) writes a multiple of an eighth: no zero before the point */
  long long thousandths = (long long)(x * 8) * 125, whole = (thousandths < 0 ? -thousandths : thousandths) / 1000;
  if (thousandths < 0) putchar('-');
  if (whole) printf("%lld", whole);
  printf(".%03lld", (thousandths < 0 ? -thousandths : thousandths) % 1000);
}
'''

def mix(t, e):
    """the value as a word for the checksum"""
    if t.bits == 128: return f"((uint64_t)({e}) ^ (uint64_t)(({e}) >> 64) * 7u)"
    if t.kind == "real": return f"(uint64_t)(int64_t)(({e}) * 8)"
    if t.kind == "int": return f"(uint64_t)(int64_t)({e})"
    return f"(uint64_t)({e})"

def updated(t, e):
    """what the function leaves where it was lent a value: again a value the mode has"""
    if t.kind == "int": return f"({t.c})(({e}) / 2 + 1)"
    if t.kind == "bits": return f"({t.c})(({e}) / 2 + 1)"
    if t.kind == "bool": return f"!({e})"
    if t.kind == "char": return f"(uint32_t)(({e}) % 1000 + 65)"
    return f"({t.c})(1 - ({e}))"

def result(t, s):
    """the function's result from the checksum s: a value of the result's type that shows its sign and its width"""
    if t.kind == "int":
        if t.bits == 128: return f"(__int128)((unsigned __int128)(int64_t){s} << 40) ^ (__int128){s}"
        if t.bits == 64: return f"(int64_t)({s} >> 1) - (int64_t)({s} & 1) * 1234567"
        top = (1 << (t.bits - 1)) - 1
        return f"({t.c})((int64_t)({s} % {2 * top + 1}ULL) - {top}LL)"
    if t.kind == "bits":
        if t.bits == 128: return f"WIDE({s}, {s} * 2654435761u)"
        return f"({t.c}){s}"
    if t.kind == "bool": return f"({s} & 1) != 0"
    if t.kind == "char": return f"(uint32_t)(65 + {s} % 1000)"
    return f"({t.c})((int64_t)({s} % 2001) - 1000) / 8"

class Param:
    def __init__(self, how, t): self.how, self.t = how, t   # how: value, name, row (by value), rows (behind a name)

def words_on_stack(params):
    """the stack words the platform's convention gives the arguments (the reference engine passes thirty-two)"""
    ints = reals = stack = 0
    for p in params:
        if p.how != "value": need = [("i", 8)] * (1 if p.how == "name" else 3)
        elif p.t.kind == "real": need = [("x", 16)] if p.t.bits == 80 else [("r", 8)]
        elif p.t.bits == 128: need = [("w", 16)]
        else: need = [("i", 8)]
        for cls, size in need:
            if cls == "i" and ints < 6: ints += 1
            elif cls == "r" and reals < 8: reals += 1
            elif cls == "w" and ints + 2 <= 6: ints += 2
            else: stack = (stack + (stack & 1 if size == 16 else 0)) + size // 8
    return stack

class Program:
    def __init__(self, seed):
        self.r = random.Random(seed); self.seed = seed; self.name = f"ffigen{seed}"
        self.lib = [HEAD]; self.decl = []; self.main = []; self.drv_decl = []; self.drv = []; self.count = 0
        self.rows = []   # (variable, scalar, lower bound, length)
        for k in range(self.r.randint(3, 5)): self.function(k)

    def fresh(self, stem):
        self.count += 1; return f"{stem}{self.count}"

    def row(self, t):
        """a row variable of the scalar with its elements, declared in the program and in the driver"""
        r = self.r; n = r.choice([0, 1, 2, 3, 5]); lo = r.choice([1, 1, 0, -2, 7]); v = self.fresh("r")
        self.decl.append(f"  [{lo} : {lo + n - 1}] {t.mode} {v};")
        self.drv_decl.append(f"  {t.c} {v}[{max(n, 1)}];")
        for k in range(n):
            x = value(r, t)
            self.decl.append(f"  {v}[{lo + k}] := {a68(t, x)};"); self.drv_decl.append(f"  {v}[{k}] = {c(t, x)};")
        self.rows.append((v, t, lo, n)); return v, t, lo, n

    def function(self, k):
        r = self.r
        while True:
            params = []
            for _ in range(r.choice([0, 1, 2, 3, 5, 8, 11, 14])):
                params.append(Param(r.choice(["value"] * 7 + ["name"] * 2 + ["row", "rows"]), r.choice(SCALARS)))
                # (a row behind a name is often followed by a name of its scalar: the call may then name an element of that row)
                if params[-1].how == "rows" and r.random() < 0.6: params.append(Param("name", params[-1].t))
            if words_on_stack(params) <= 30: break
        ret = r.choice(SCALARS + [None, None])
        sym = f"{self.name}_f{k}"
        # the C function: a checksum over everything it is given; what it is lent to write, it writes
        cps = []; body = ["  uint64_t s = 17;"]
        for i, p in enumerate(params):
            if p.how == "value":
                cps.append(f"{p.t.c} a{i}"); body.append(f"  s = s * 31 + {mix(p.t, f'a{i}')};")
            elif p.how == "name":
                cps.append(f"{p.t.c} *a{i}")
                body.append(f"  if (a{i}) {{ s = s * 31 + {mix(p.t, f'*a{i}')}; *a{i} = {updated(p.t, f'*a{i}')}; }} else s = s * 31 + 5;")
            else:
                cps.append(f"{'const ' if p.how == 'row' else ''}{p.t.c} *a{i}, size_t n{i}, ptrdiff_t d{i}")
                e = f"a{i}[(ptrdiff_t)k * d{i}]"
                write = f" {e} = {updated(p.t, e)};" if p.how == "rows" else ""
                body.append(f"  for (size_t k = 0; k < n{i}; k++) {{ s = s * 31 + {mix(p.t, e)};{write} }}")
                body.append(f"  s = s * 31 + n{i};")
        body.append("  (void)s;" if ret is None else f"  return {result(ret, 's')};")
        proto = f"{ret.c if ret else 'void'} {sym}({', '.join(cps) if cps else 'void'})"
        self.lib.append(proto + " {\n" + "\n".join(body) + "\n}\n")
        self.drv_decl.insert(0, f"extern {proto};")
        modes = []
        for p in params: modes.append({"value": p.t.mode, "name": f"REF {p.t.mode}", "row": f"[] {p.t.mode}", "rows": f"REF [] {p.t.mode}"}[p.how])
        mode = "PROC " + (f"({', '.join(modes)}) " if modes else "") + (ret.mode if ret else "VOID")
        self.decl.append(f'  {mode} {sym} = NEST C "{sym}";')
        for _ in range(r.randint(1, 2)): self.call(sym, mode, params, ret)

    def call(self, sym, mode, params, ret):
        r = self.r; args = []; cargs = []; after = []; cafter = []; pre = []; names = []
        written = []   # the rows this call lends behind names: (variable, scalar, lower bound, length)
        for i, p in enumerate(params):
            t = p.t
            if p.how == "value":
                x = value(r, t); args.append(a68(t, x)); cargs.append(c(t, x))
            elif p.how == "name":
                again = [n for n in names if n[2] is t]; inside = [w for w in written if w[1] is t and w[3] > 0]
                kind = r.choice(["new", "new", "element", "nil", "again" if again else "new", "inside" if inside else "element"])
                if inside and r.random() < 0.6: kind = "inside"   # (the shape in which the order of lending shows: often, where it can be)
                if kind == "nil": args.append("NIL"); cargs.append(f"({t.c} *)0")
                elif kind == "inside":   # an element of a row that the same call lends behind a name: one storage for both
                    v, _, lo, n = r.choice(inside); at = r.randint(0, n - 1)
                    args.append(f"{v}[{lo + at}]"); cargs.append(f"&{v}[{at}]"); names.append((f"{v}[{lo + at}]", f"&{v}[{at}]", t))
                elif kind == "again":
                    n = r.choice(again); args.append(n[0]); cargs.append(n[1])
                elif kind == "element":
                    v, _, lo, n = self.row(t)
                    if n == 0: args.append("NIL"); cargs.append(f"({t.c} *)0")
                    else:
                        at = r.randint(0, n - 1)
                        args.append(f"{v}[{lo + at}]"); cargs.append(f"&{v}[{at}]"); names.append((f"{v}[{lo + at}]", f"&{v}[{at}]", t))
                        after += [shown(t, f"{v}[{lo + q}]") for q in range(n)]; cafter += [c_shown(t, f"{v}[{q}]") for q in range(n)]
                else:
                    v = self.fresh("v"); x = value(r, t)
                    self.decl.append(f"  {t.mode} {v} := {a68(t, x)};"); self.drv_decl.append(f"  {t.c} {v} = {c(t, x)};")
                    args.append(v); cargs.append(f"&{v}"); names.append((v, f"&{v}", t))
                    after.append(shown(t, v)); cafter.append(c_shown(t, v))
            else:
                v, _, lo, n = self.row(t)
                trimmed = r.random() < (0.6 if p.how == "rows" else 0.4)   # (a row behind a name is a strict trim more often than not)
                first = r.randint(0, n - 1) if n >= 2 and trimmed else 0
                count = r.randint(0, n - first) if first or (n and trimmed) else n
                whole = first == 0 and count == n
                args.append(v if whole else f"{v}[{lo + first} : {lo + first + count - 1}]")
                if p.how == "row":   # the function sees a copy of a row given by value, as a routine of the language would
                    copy = self.fresh("c")
                    pre.append(f"  {t.c} {copy}[{max(count, 1)}]; for (int k = 0; k < {count}; k++) {copy}[k] = {v}[{first} + k];")
                    cargs.append(f"{copy}, {count}, 1")
                else:
                    cargs.append(f"{v} + {first}, {count}, 1"); written.append((v, t, lo, n))
                    after += [shown(t, f"{v}[{lo + q}]") for q in range(n)]; cafter += [c_shown(t, f"{v}[{q}]") for q in range(n)]
        through = r.random() < 0.3
        callee = sym
        if through:
            callee = self.fresh("g"); self.decl.append(f"  {mode} {callee} := {sym};")
        call = callee + (f" ({', '.join(args)})" if args else "")
        ccall = f"{sym}({', '.join(cargs)})"
        label = f'"{sym} "'; lines = []
        if ret is None:
            lines.append(f"{call}; print (({label}));"); self.drv += pre + [f"  {ccall}; fputs({label}, stdout);"]
        else:
            v = self.fresh("y")
            lines.append(f"{ret.mode} {v} = {call}; print (({label}, {shown(ret, v)}));")
            self.drv += pre + [f"  {ret.c} {v} = {ccall}; fputs({label}, stdout); {c_shown(ret, v)}"]
        for e in after: lines.append(f'print ((" ", {e}));')
        for e in cafter: self.drv.append(f"  putchar(' '); {e}")
        lines.append("print (newline)"); self.drv.append("  putchar('\\n');")
        if r.random() < 0.35:   # the call inside a routine, some levels down a recursion: other frames around it
            w = self.fresh("w"); depth = r.randint(0, 3)
            self.main.append(f"  PROC {w} = (INT level, REAL carried) VOID:")
            self.main.append(f"    IF level > 0 THEN REAL more = carried * 2 + level; {w} (level - 1, more)")
            self.main.append("    ELSE " + "\n         ".join(lines) + "\n    FI;")
            self.main.append(f"  {w} ({depth}, 0.5);")
        else:
            self.main += ["  " + l for l in lines[:-1]] + ["  " + lines[-1] + ";"]

    def texts(self):
        prog = f'PR link "{self.name}" PR\nBEGIN\n' + "\n".join(self.decl + self.main) + "\n  SKIP\nEND\n"
        driver = HEAD + SHOWERS + "\n".join(d for d in self.drv_decl if d.startswith("extern")) + "\nint main(void) {\n" + \
                 "\n".join(d for d in self.drv_decl if not d.startswith("extern")) + "\n" + "\n".join(self.drv) + "\n  return 0;\n}\n"
        return prog, "".join(self.lib), driver

def emit(seed, d):
    p = Program(seed); prog, lib, driver = p.texts()
    open(os.path.join(d, p.name + ".a68"), "w").write(prog); open(os.path.join(d, p.name + ".c"), "w").write(lib)
    open(os.path.join(d, p.name + "_driver.c"), "w").write(driver)
    return p.name

ENGINES = [("e1", "pa68run", [], {}), ("e2", "pa68crun", [], {}), ("e3", "pa68nrun", [], {}), ("e4", "pa68jrun", [], {}),
           ("e1opt", "pa68run", ["--opt"], {}), ("e2opt", "pa68crun", ["--opt"], {}), ("e3opt", "pa68nrun", ["--opt"], {}),
           ("e3gc", "pa68nrun", [], {"PA68_GC": "stress"})]

def one(a, seed):
    d = tempfile.mkdtemp(prefix=f"ffigen{seed}.", dir=a.out)
    name = emit(seed, d); src = os.path.join(d, name)
    cc = subprocess.run(["cc", "-std=gnu11", "-O1", "-w", "-shared", "-fPIC", src + ".c", "-o", os.path.join(d, f"lib{name}.so")], capture_output=True, text=True)
    if cc.returncode == 0:
        cc = subprocess.run(["cc", "-std=gnu11", "-O1", "-w", src + "_driver.c", src + ".c", "-o", src + "_driver"], capture_output=True, text=True)
    if cc.returncode != 0: return seed, [f"the C texts do not compile: {cc.stderr.strip().splitlines()[0][:160] if cc.stderr.strip() else '?'}"], d
    want = subprocess.run([src + "_driver"], capture_output=True, text=True, timeout=60)
    if want.returncode != 0: return seed, [f"the C driver ended with status {want.returncode}"], d
    bad = []
    for label, tool, more, env in ENGINES:
        if a.engines and label not in a.engines: continue
        tmp = tempfile.mkdtemp(prefix="run.", dir=d)
        p = run_limited([os.path.join(a.build, tool), "--prelude", "rt/prelude/standard.a68", "-L", d] + more + [src + ".a68"], a.timeout,
                        env=dict(os.environ, TMPDIR=tmp, **env))
        shutil.rmtree(tmp, ignore_errors=True)
        if p.returncode != 0: bad.append(f"{label}: status {p.returncode}: {(p.stderr.strip().splitlines() or ['?'])[0][:200]}")
        elif p.stdout != want.stdout:
            lines = list(zip(p.stdout.splitlines(), want.stdout.splitlines()))
            first = next((f"{g!r} for {w!r}" for g, w in lines if g != w), "the number of lines")
            bad.append(f"{label}: prints {first[:200]}")
    if not bad and not a.keep: shutil.rmtree(d, ignore_errors=True)
    return seed, bad, d

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", help="the directory of the engines"); ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--count", type=int, default=1); ap.add_argument("--out", default=None); ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=120, help="seconds for one engine on one program (seconds are enough; a defect may make a C function loop over what is no count)")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--engines", default="", help="a list of the engines' labels in the place of all")
    ap.add_argument("--emit", default=None, help="write the texts of the seed into this directory and run nothing")
    a = ap.parse_args()
    if a.emit:
        os.makedirs(a.emit, exist_ok=True); print(emit(a.seed, a.emit)); return
    a.engines = [e for e in a.engines.split(",") if e]
    own = a.out is None
    a.out = a.out or tempfile.mkdtemp(prefix="pa68ffigen.")
    os.makedirs(a.out, exist_ok=True)
    failed = 0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for seed, bad, d in ex.map(lambda s: one(a, s), range(a.seed, a.seed + a.count)):
            if bad:
                failed += 1
                print(f"FFI-GEN FAIL seed {seed} (kept in {d})\n" + "\n".join("   " + b for b in bad[:6]))
    if own and not failed: shutil.rmtree(a.out, ignore_errors=True)
    print(f"ffi-gen: {a.count} programs from seed {a.seed}, {failed} with a disagreement")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
