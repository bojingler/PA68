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
            alone, and the front end comes to its end.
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

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--interpreter", required=True); ap.add_argument("--compiler", default=""); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--only", default="")
    a = ap.parse_args()
    for n in (1, 2, 3, 30, 31, 32, 33, 34, 39, 40, 41, 42): steps(n)
    for n in (1, 40, 63, 64, 65, 130): behind(n)
    for n in (2, 16, 17, 36): union(n)
    for n in (1, 39, 40, 41, 63, 64, 65, 130): operators(n)
    for n in (0, 99, 100, 101, 199, 200, 201, 450): warnings(n)
    endless()
    only = [k for k in a.only.split(",") if k]; cases = [c for c in CASES if not only or c[0].split("/")[0] in only]
    tools = [t.split() for t in (a.interpreter, a.compiler) if t]
    def one(case):
        name, text, status, out, said = case; bad = []
        with tempfile.TemporaryDirectory(prefix="room.") as d:
            open(os.path.join(d, "p.a68"), "w").write(text)
            for tool in tools[:1 if status else None]:
                r = limited.run_limited(tool + ["p.a68"], 120, mem_gib=8, cwd=d)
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
