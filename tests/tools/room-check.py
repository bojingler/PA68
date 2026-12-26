#!/usr/bin/env python3
"""room-check.py: nothing is dropped because a table of the front end is full.

Generated programs whose size passes the room that such a table once had, or has, each with what is due worked out here:
  steps     one coercion of n steps (rowings; rowings behind a dereferencing, a call, a widening, two widenings;
            dereferencings; calls; rowings of a name; rowings and a uniting, which does not count): done up to 40, the limit
            of the manifest, refused with E-MODE-110 from 41 on, whatever the steps are;
  behind    a routine, a row, a structure and a name behind n names, called, sliced, selected from, asked for its bounds,
            assigned to and called as a statement: no limit;
  union     the operand of UPB as a choice between a union of n row modes and a row of another mode;
  operators two operators of one range whose operands are an integer and a name behind n names, which are firmly related: E-ID-7;
            the standard UPB in a range that declares one for a row behind n names, which hides it: E-MODE-127;
  warnings  n warnings of the parser or of the coercer and one error behind them: the error is told and the program refused
            whatever n is, and at most 100 or 200 of the warnings are told (the manifest, section 10);
  endless   a mode that leads to itself through names and routines without parameters, its values used in every way: E-MODE-2
            alone, and the front end comes to its end;
  circles   unions of each other, a structure in itself, used as a union, as a C function's mode, printed: E-MODE-2 and no more;
  unions    n modes, each the union of all before it; a union of an integer and a name behind n names: E-MODE-138;
  twice     n modes, each of which names the one before it twice or eight times (structures, unions, names, routines), in
            every use that makes no value too large: as if each named it once (natively, and for a C function, one whose
            size has no number there is refused: E-MODE-148);
  deep      n structures inside one another: printed; refused with E-MODE-4 where the innermost is a future;
  orders    n rowings behind n names: done in any order there is; refused for another mode;
  balances  choices inside one another, n deep, as an operand: done up to 20, the limit of the manifest, refused from 21 on;
  asked     two modes that name each other, one with a file: E-EFF-2 for both, whichever a body uses first.
Usage: room-check.py --interpreter "PA68RUN [ARG...]" [--compiler "PA68NC [ARG...]"] [--jobs N] [--only KIND,...]
A program that is run is run on every tool given; a refused one is given to the first."""
import argparse, os, re, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
threading.stack_size(16 * 1024 * 1024)

CASES = []   # (name, text, status, what the standard output is, what the diagnostics are: a routine of their text)
def runs(name, body, out): CASES.append((name, "BEGIN\n" + body + "  SKIP\nEND\n", 0, out, lambda err: err == ""))
def refused(name, body, said): CASES.append((name, "BEGIN\n" + body + "  SKIP\nEND\n", 3, "", said))
def natively_too_large(name, body, out):   # (the size of a value is asked there, and has no number: tests/tools/sizes-check.py)
    runs(name, body, out); CASES[-1] += (0,); refused(name + "/natively", body, only("E-MODE-148", 1)); CASES[-1] += (1,)
def show(e): return f"  print (({e}, newline));\n"

def steps(n):
    """one coercion of n steps, of every kind"""
    def rows(k, element): return "[] " * k + element
    def at(k): return "a" + "[1]" * k
    v = 60 + n
    kinds = [("rowings", f"  {rows(n, 'INT')} a = {v};\n" + show(f"whole ({at(n)}, 0)"), f"{v}\n"),
             ("rowed_name", f"  INT i := 5;\n  REF {rows(n, 'INT')} a = i;\n  {at(n)} := {v};\n" + show("whole (i, 0)"), f"{v}\n"),
             ("names", "  INT r0 := 5;\n" + "".join(f"  {'REF ' * q}INT r{q} := r{q - 1};\n" for q in range(1, n)) + f"  r0 := {v};\n  INT a = r{n - 1};\n" + show("whole (a, 0)"), f"{v}\n"),
             ("calls", f"  PROC INT p1 = INT: {v};\n" + "".join(f"  {'PROC ' * q}INT p{q} = {'PROC ' * (q - 1)}INT: p{q - 1};\n" for q in range(2, n + 1)) + f"  INT a = p{n};\n" + show("whole (a, 0)"), f"{v}\n")]
    # (a uniting stands at the end of a coercion and does not count: from there nothing is looked for)
    kinds += [("rowings_united", f"  {rows(n, 'UNION (INT, BOOL)')} a = {v};\n" + show(f"({at(n)} | (INT i): whole (i, 0) | \"?\")"), f"{v}\n")]
    if n > 1:
        kinds += [("rowings_of_a_variable", f"  INT i := {v};\n  {rows(n - 1, 'INT')} a = i;\n" + show(f"whole ({at(n - 1)}, 0)"), f"{v}\n"),
                  ("rowings_of_a_call", f"  PROC INT i = INT: {v};\n  {rows(n - 1, 'INT')} a = i;\n" + show(f"whole ({at(n - 1)}, 0)"), f"{v}\n"),
                  ("rowings_widened", f"  {rows(n - 1, 'REAL')} a = {v};\n" + show(f"fixed ({at(n - 1)}, 0, 1)"), f"{v}.0\n")]
    if n > 2: kinds += [("rowings_widened_twice", f"  {rows(n - 2, 'COMPL')} a = {v};\n" + show(f"fixed (RE {at(n - 2)}, 0, 1)"), f"{v}.0\n")]
    for name, body, out in kinds:
        if n <= 40: runs(f"steps/{name}/{n}", body, out)
        else: refused(f"steps/{name}/{n}", body, lambda err: err.count(": error ") == 1 and "error E-MODE-110: " in err)

def behind(n):
    def chain(base, mode): return "".join(f"  {'REF ' * q}{mode} {base}{q} := {base}{q - 1};\n" for q in range(1, n + 1))
    body = ("  MODE Pair = STRUCT (INT a, b); INT called := 0;\n  FLEX [1 : 3] INT row0 := (4, 5, 6); Pair pair0 := (7, 8); PROC (INT) INT twice0 := (INT x) INT: 2 * x; PROC VOID count0 := VOID: called +:= 1; INT int0 := 1;\n"
            + chain("row", "FLEX [] INT") + chain("pair", "Pair") + chain("twice", "PROC (INT) INT") + chain("count", "PROC VOID"))
    body += show(f"whole (row{n}[2], 0)") + show(f"whole (b OF pair{n}, 0)") + show(f"whole (twice{n} (21), 0)") + show(f"whole (UPB row{n}, 0)")
    body += f"  count{n}; count{n};\n" + show("whole (called, 0)") + f"  row{n}[1] := 9; a OF pair{n} := 3;\n" + show("whole (row0[1], 0) + \" \" + whole (a OF pair0, 0)")
    runs(f"behind/{n}", body, "5\n8\n42\n3\n2\n9 3\n")

def union(n):
    plain = ["INT", "REAL", "BOOL", "CHAR", "BITS", "COMPL", "LONG INT", "LONG REAL", "SHORT INT", "SHORT REAL", "LONG BITS", "SHORT BITS"]
    modes = (["[] " + m for m in plain] + ["[] [] " + m for m in plain] + ["[,] " + m for m in plain])[:n]
    body = f"  UNION ({', '.join(modes)}) u = [] INT (1, 2);\n  [] REF INT names = (LOC INT, LOC INT, LOC INT);\n  FOR i TO 2 DO print ((whole (UPB (i = 1 | u | names), 0), newline)) OD;\n"
    runs(f"union/{n}", body, "2\n3\n")

def operators(n):
    one = lambda code: lambda err: err.count(": error ") == 1 and f"error {code}: " in err
    refused(f"operators/related/{n}", f"  OP QQ = (INT a) INT: 1;\n  OP QQ = ({'REF ' * n}INT a) INT: 2;\n", one("E-ID-7"))
    refused(f"operators/hidden_own/{n}", f"  OP QQ = (INT a) INT: 1;\n  BEGIN OP QQ = ({'REF ' * n}INT a) INT: 2;\n" + show("whole (QQ 4, 0)")[:-2] + " END;\n", one("E-MODE-127"))
    refused(f"operators/hidden/{n}", f"  [] INT row = (1, 2);\n  BEGIN OP UPB = ({'REF ' * n}[] INT a) INT: 1;\n" + show("whole (UPB row, 0)")[:-2] + " END;\n", one("E-MODE-127"))

def warnings(n):
    def said(code, warning, most):
        return lambda err: err.count(f": error {code}: ") == 1 and err.count(": error ") == 1 and err.count(f": warning {warning}: ") == min(n, most)
    empty = "  BEGIN SKIP; END;\n"; vec = "  VOID (VEC REF INT);\n"
    refused(f"warnings/parser/{n}", empty * n + "  IF TRUE THEN FI;\n" + show("\"ran\""), said("E-SYN-41", "W-separator", 100))
    refused(f"warnings/coercer/{n}", vec * n + "  INT x := \"a\";\n" + show("\"ran\""), said("E-MODE-110", "W-vec", 200))

def endless():
    uses = "  a;\n  a (1);\n  a[1];\n  f OF a;\n  a := 1;\n  a := a;\n  INT i = UPB a, j = a;\n  a + 1;\n  a :=: a;\n  (i = 1 | a | a);\n  INT k = (i = 1 | a | 1);\n  VOID (UPB (i = 1 | a | \"ab\"));\n  FOR q TO a DO SKIP OD;\n  print ((a, newline));\n  print (((i = 1 | a | 2), newline));\n"
    uses += "  A b = a; PROC p = (A x) A: x; p (a); p (1); p (p (b))[1]; OP QQ = (A x) A: x; QQ a; QQ 1; QQ QQ b; OP UPB = (A x) INT: 1; UPB \"a\"; UPB b;\n  [1 : 2] A r; r[1]; r := (a, b); r[1][2]; STRUCT (A f, INT g) s; f OF s; f OF f OF s; s := (a, 1); A (a); A (1); A (a)[1]; REF A n := a; n; UNION (A, INT) u := a; (u | (A x): x);\n  AWAIT a; [] A many = DPAR FOR q TO 2 DO a OD; FORMAT t = $ n (a) d $; get (stand in, a);\n  SKIP\n"
    for name, d in (("name", "MODE A = REF A; A a := NIL;"), ("call", "MODE A = PROC A; A a = SKIP;"), ("both", "MODE A = PROC REF A; A a := SKIP;"), ("two", "MODE A = REF B, B = PROC A; A a := SKIP;"),
                    ("behind", "MODE A = REF A; REF PROC A a := SKIP;")):
        CASES.append((f"endless/{name}", "BEGIN\n  " + d + "\n" + uses + "END\n", 3, "", lambda err: "error E-MODE-2: " in err))

def level(i): return "M" + chr(65 + i // 26) + chr(65 + i % 26)   # (the name of a mode has no digit) #
def levels(n, base, of): return "  MODE " + ",\n    ".join([f"{level(0)} = {base}"] + [f"{level(i)} = {of(level(i - 1))}" for i in range(1, n + 1)]) + ";\n"
only = lambda code, times=0: lambda err: f"error {code}: " in err and err.count(": error ") == err.count(f"error {code}: ") and (times == 0 or err.count(": error ") == times)

def circles():
    three = "  MODE A = UNION (INT, B, C), B = UNION (A, C, REAL), C = UNION (A, B, CHAR);\n"
    refused("circles/unions", three, only("E-MODE-2", 3))
    refused("circles/unions_used", three + "  A a := 1; B b := 1; C c := 1; b := a; c := b; (c | (INT i): SKIP, (REAL x): SKIP, (CHAR d): SKIP);\n", only("E-MODE-2"))
    refused("circles/grammar", "  MODE Lit = UNION (INT, REAL), Prim = UNION (Lit, Expr, STRUCT (INT f, REF Expr a)), Fact = UNION (Prim, Term), Term = UNION (Prim, Fact, Expr), Expr = UNION (Term, Fact, Prim);\n", only("E-MODE-2", 4))
    refused("circles/one_union", "  MODE A = UNION (UNION (A, UNION (A, REAL)), UNION (A, UNION (A, INT)));\n", only("E-MODE-2", 1))
    refused("circles/unions_all", "  MODE " + ", ".join(f"{level(i)} = UNION ({', '.join(level(j) for j in range(12) if j != i)}, STRUCT ({'REF ' * i}INT s))" for i in range(12)) + ";\n", only("E-MODE-2", 12))
    refused("circles/beside", three + "  MODE D = UNION (A, STRING), E = UNION (REF A, BOOL);\n  E e := TRUE;\n", only("E-MODE-2", 4))
    refused("circles/c_function", "  MODE T = STRUCT (T a, b, c); PROC (T) INT f = NEST C \"abs\"; PROC (REF T) T g = NEST C \"abs\";\n", only("E-MODE-2", 1))
    refused("circles/printed", "  MODE T = STRUCT (T a, b, c, d, e, f, g, h); T v; print (v); print ((v, newline)); read (v);\n", only("E-MODE-2", 1))
    refused("circles/behind_names", "  MODE A = REF A; " + "REF " * 65 + "A a := NIL; INT b = a;\n", only("E-MODE-2", 1))

def unions(n):
    runs(f"unions/all_before/{n}", "  MODE " + ",\n    ".join([f"{level(0)} = UNION (INT, BOOL)"] + [f"{level(i)} = UNION ({', '.join(level(j) for j in range(i))}, STRUCT ({level(i - 1)} f, INT n))" for i in range(1, n + 1)])
         + f";\n  {level(n)} u := 5; {level(n - 1)} below := TRUE;\n" + show("(u | (INT i): whole (i, 0) | \"?\")") + f"  u := below;\n" + show("(u | (BOOL b): (b | \"T\" | \"F\") | \"?\")"), "5\nT\n")
def related(n): refused(f"unions/of_a_name/{n}", f"  UNION (INT, {'REF ' * n}INT) u;\n", only("E-MODE-138", 1))

TWICE = {"structures": ("INT", lambda m: f"STRUCT ({m} a, b)"), "characters": ("CHAR", lambda m: f"STRUCT ({m} a, b)"), "truths": ("BOOL", lambda m: f"STRUCT ({m} a, b)"), "eight": ("INT", lambda m: f"STRUCT ({m} a, b, c, d, e, f, g, h)"), "unions": ("INT", lambda m: f"UNION (STRUCT ({m} a), STRUCT ({m} b))"),
         "names": ("INT", lambda m: f"STRUCT (REF {m} a, b)"), "routines": ("INT", lambda m: f"PROC ({m}, {m}) {m}"), "mixed": ("INT", lambda m: f"UNION (REF {m}, PROC ({m}) VOID)")}
def twice(n):
    for name, (base, of) in TWICE.items():
        d = levels(n, base, of); m = level(n); small = name not in ("structures", "characters", "truths", "eight")
        body = f"  REF {m} nothing = NIL; REF [] {m} none = HEAP [1 : 0] {m};\n  PROC never = (REF {m} v) VOID: BEGIN {m} w = v; v := w END;\n" + show("nothing IS NIL") + show("whole (UPB none, 0)")
        if small: body += f"  {m} v := SKIP; {m} w := v; v := w; [1 : 2] {m} two; two[1] := v; two[2] := two[1]; PROC given = (UNION ({m}, STRING) u) INT: (u | ({m} x): 1 | 2);\n  VOID (given (v));\n" + show("whole (given (\"\"), 0)")
        else: body = body.replace(f"{m} w = v; v := w", "print (v)")
        (runs if small or n < 28 else natively_too_large)(f"twice/{name}/{n}", d + body, "T\n0\n" + ("2\n" if small else ""))
        refused(f"twice/{name}_refused/{n}", d + f"  PROC never = (REF {m} v) VOID: BEGIN [] CHAR s = v; v + 1 END;\n", lambda err: "error E-MODE-110: " in err and "error E-MODE-127: " in err and err.count(": error ") == 2)
    if n > 6:   # (the largest a native text places, near enough: a question of its parts at every generator is a thousand times 2 ** 29) #
        for base in ("BOOL", "CHAR"): runs(f"twice/made_often_{base.lower()}", levels(28, base, TWICE["structures"][1]) + f"  INT made := 0; TO 1000 DO REF [] {level(28)} none = HEAP [1 : 0] {level(28)}; made +:= UPB none + 1 OD;\n" + show("whole (made, 0)"), "1000\n")
    d = levels(n, "INT", TWICE["structures"][1]); none = f"REF [] {level(n)} none = HEAP [1 : 0] {level(n)}"
    (runs if n < 28 else natively_too_large)(f"twice/in_bodies/{n}", f"  [] INT r = DPAR FOR i TO 2 DO\n{d}  {none}; UPB none + i OD;\n  FUT INT f = ASYNC (\n{d}  {none}; 3 + UPB none);\n  PURE PROC p = (INT x) INT: (\n{d}  {none}; x + UPB none);\n"
         + show("whole (r[2] + AWAIT f + p (4), 0)"), "9\n")
    for what, base in (("plain", "INT"), ("padded", "STRUCT (INT i, CHAR c)"), ("truths", "BOOL")):
        name, body = f"twice/c_function_{what}/{n}", levels(n, base, TWICE["structures"][1]) + f"  PROC (REF {level(n)}) INT f = NEST C \"abs\"; REF {level(n)} v = NIL;\n  IF NOT (v IS NIL) THEN print (f (v)) FI;\n" + show("\"declared\"")
        if n < 28: runs(name, body, "declared\n")
        else: refused(name, body, only("E-MODE-148", 1))

def deep(n):
    runs(f"deep/printed/{n}", levels(n, "INT", lambda m: f"STRUCT ({m} a)") + f"  {level(n)} v; {'a OF ' * n}v := {n}; print ((v, newline));\n", f"{n:+20d}\n")
    runs(f"deep/made/{n}", levels(n, "CHAR", lambda m: f"STRUCT ({m} a, INT n)") + f"  REF [] {level(n)} made = HEAP [1 : 3] {level(n)}; [1 : 2] STRUCT ({level(n)} a, [1 : {n + 3}] CHAR s) rows; (s OF rows[1])[1] := \"x\";\n"
         + show(f"\"[\", {'a OF ' * n}made[1], {'a OF ' * n}made[3], {'a OF ' * n}a OF rows[2], (s OF rows[2])[1], \"]\", whole (UPB s OF rows[1], 0)"), f"[    ]{n + 3}\n")
    refused(f"deep/future/{n}", levels(n, "FUT INT", lambda m: f"STRUCT ({m} a)") + f"  {level(n)} v := SKIP; print (v);\n", only("E-MODE-4", 1))

def another_union():   # what a print can take apart, and what it cannot, is no answer for a read #
    runs("deep/print_and_read", "  STRUCT (INT a, b) w := (1, 2); STRING text := \"3 4\"; FILE f; associate (f, text);\n  PROC show = VOID: print ((whole (a OF w, 0), whole (b OF w, 0), newline));\n  put (stand out, w); newline (stand out); get (f, w); show;\n",
         f"{1:+20d}{2:+21d}\n34\n")
    refused("deep/print_then_read", "  STRUCT (INT a, FUT INT f) s := SKIP; STRUCT (INT a, b) w;\n  print (s); read (w);\n", only("E-MODE-4", 1))

def names_in_a_value():
    runs("deep/names_in_a_value", "  STRUCT (INT x, y) pair; INT k; STRUCT (REF STRUCT (INT x, y) r, REF INT s) held = (pair, k);\n  STRING text := \"1 2 3\"; FILE f; associate (f, text); get (f, held);\n"
         + show("whole (x OF pair, 0) + whole (y OF pair, 0) + whole (k, 0)"), "123\n")
def unqualified(n): refused(f"deep/unqualified/{n}", f"  {'REF ' * n}PROC INT p = NIL;\n  PURE PROC INT q = p;\n", only("E-MODE-3", 1))

def orders(n):
    names = "  INT v0 := 7;\n" + "".join(f"  {'REF ' * q}INT v{q} := v{q - 1};\n" for q in range(1, n + 1))
    runs(f"orders/{n}", names + f"  {'[] ' * n}INT t = v{n};\n" + show(f"whole (t{'[1]' * n}, 0)"), "7\n")
    runs(f"orders/names_kept/{n}", names + f"  {'[] ' * n}{'REF ' * n}INT t = v{n};\n" + show(f"whole (INT (t{'[1]' * n}), 0)"), "7\n")
    refused(f"orders/refused/{n}", names + f"  {'[] ' * n}CHAR t = v{n};\n", only("E-MODE-110", 1))

def balances(n):
    e = "1"
    for _ in range(n): e = f"(b | {e} | 2)"
    body = "  BOOL b := TRUE;\n" + show(f"whole (1 + {e}, 0)")
    if n <= 20: runs(f"balances/{n}", body, "2\n")
    else: refused(f"balances/{n}", body, only("E-MODE-127", 1))

def asked():
    modes = "  MODE A = STRUCT (REF B b, REF FILE f), B = STRUCT (REF A a, INT i);\n"
    use = lambda m: f"  BEGIN [] INT r = DPAR FOR i TO 2 DO {m} q := SKIP; q := q; i OD; SKIP END;\n"
    for first, then in ("AB", "BA"): refused(f"asked/{first}_first", modes + use(first) + use(then), lambda err: only("E-EFF-2")(err) and all(f"p.a68:{line}:" in err for line in (3, 4)))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--interpreter", required=True); ap.add_argument("--compiler", default=""); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--only", default=""); ap.add_argument("--limit", type=float, default=120)
    a = ap.parse_args()
    for n in (1, 2, 3, 30, 31, 32, 33, 34, 39, 40, 41, 42): steps(n)
    for n in (1, 40, 63, 64, 65, 130): behind(n)
    for n in (2, 16, 17, 36): union(n)
    for n in (1, 39, 40, 41, 63, 64, 65, 130): operators(n)
    for n in (0, 99, 100, 101, 199, 200, 201, 450): warnings(n)
    endless(); circles(); asked(); another_union(); names_in_a_value()
    for n in (1, 31, 32, 33, 60): unqualified(n)
    for n in (1, 2, 12, 30): unions(n)
    for n in (1, 62, 63, 64, 65, 66, 130): related(n)
    for n in (1, 6, 40): twice(n)
    for n in (1, 11, 12, 13, 19, 20, 21, 22, 60): deep(n)
    for n in (1, 4, 14, 19): orders(n)
    for n in (1, 12, 19, 20, 21, 30): balances(n)
    only = [k for k in a.only.split(",") if k]; cases = [c for c in CASES if not only or c[0].split("/")[0] in only]
    tools = [t.split() for t in (a.interpreter, a.compiler) if t]
    def one(case):
        name, text, status, out, said = case[:5]; bad = []
        with tempfile.TemporaryDirectory(prefix="room.") as d:
            open(os.path.join(d, "p.a68"), "w").write(text)
            for tool in tools[case[5]:case[5] + 1] if len(case) > 5 else tools[:1 if status else None]:
                r = limited.run_limited(tool + ["p.a68"], a.limit, mem_gib=8, cwd=d)
                if r.returncode != status or r.stdout != out or not said(r.stderr):
                    bad.append(f"{os.path.basename(tool[0])}: status {r.returncode}, not {status}: " + (r.stdout + " " + "; ".join(l[:160] for l in r.stderr.splitlines() if ": error " in l)[:300]).replace("\n", "|"))
        return name, bad
    fails = 0
    with ThreadPoolExecutor(a.jobs) as pool:
        for name, bad in pool.map(one, cases):
            if bad: fails += 1; print(f"ROOM FAIL {name}: {'; '.join(bad)}")
    print(f"room-check: {len(cases) - fails} of {len(cases)} as due")
    sys.exit(1 if fails or not cases else 0)
main()
