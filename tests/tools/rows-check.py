#!/usr/bin/env python3
"""Rows that cannot be had, on every engine (X86).

Two rules (rt/c/pa68rt.h: pa_row_elems_exact, pa_trim_up; src/engine/interp.a68: row_room, trim_up).  The bounds: any two
integers, and a dimension whose upper bound is less than its lower one has no elements, however far apart they lie;
a dimension with elements has an integral number of them; the upper bound of a trim is worked out exactly.  A
generator with a dimension of more elements and a trim whose upper bound is no integer fail with `implementation`.
The storage: the elements of a row take as many bytes as there are elements times the size of one, and no row has
2^47 bytes of elements or more (the user address space); a maker that is asked for such a row fails with `resource
exhaustion`.  Each failure is at the maker's node, before any storage is taken, in every engine by the same rule.
And nothing forms a number of elements as u - l + 1 without comparing first: a row without elements is one
everywhere, whatever its bounds.  Until then the sizes and the bounds wrapped: a row of 2^61 integers took 16 bytes
and every subscript passed the bounds check; a trim from max int to min int of a row of four elements had two,
lying before the row; ELEMS of [max int : - max int] was 3 natively.

A program has a case for every maker or use; the table beside it names, for the case and the numbers on the
standard input, what must happen (tests/rows/beyond.a68 with beyond.cases: the makers that take bounds or a count
from the program; trims.a68 with trims.cases: trims and revised lower bounds, from a generator with a model;
flat.a68 with flat.cases: rows without elements whose bounds lie far apart, used as rows are):

  fine     the row is made: status 0 and the line the program prints
  apart    the failure `implementation: a bound, or the number of elements of a dimension, beyond the integers` at
           the position, status 70
  beyond   the failure `resource exhaustion: a row beyond the address space` at the position, status 71
  index    the failure `bounds: index outside the bounds of the row` at the position, status 1
  differ   the failure `bounds: the bounds of the assigned row differ from those of the name` at the position,
           status 1
  bits     the failure `bounds: index outside the width of the bits` at the position, status 1 (elem.a68: ELEM of bits is
           a subscript of the row of truth values)
  bytes    the failure `bounds: index outside the width of the bytes` in the standard prelude (bytes.a68), status 1
  longer   the failure `bounds: a text longer than the width in bytes pack` there, status 1
  packed   the failure `bounds: more truth values than the width in bits pack` at the position (bits.a68), status 1
  nil-...  the failure `nil dereference` in the words for the use the name was put to (NIL below), at the position or in the
           standard prelude, status 1 (nil.a68: names that are NIL, among them those taken out of rows and structures)
  far      fine on the compiled engines; the first-stage reference engine keeps bounds in the integers of its host
           (32 bits) and fails with `implementation` at the position, status 70
  stack    the row passes the rules (it is the last that does) and is refused by the data stack: `resource
           exhaustion: the data stack is exhausted` without a position, status 71; on the first-stage reference
           engine the host's integers again
  memory   the same for a heap row: `out of memory`

and, in a last field `first host L:C`, where the first-stage reference engine fails with the `implementation` of
its host at another position than the field before says (its row is not made where the compiled engines trim it).

Every expectation is worked out from the rules, none is taken from an engine.  Nothing large is ever made: a case
fails before any storage is taken, or its row is small.  So that a defect cannot take the machine's memory, every
run has one worker, a data limit of 8 GiB and the watcher's limit of 2 GiB in use (6 for an engine that is given
the program: the first-stage tools hold 0.5 and 2.1 GiB to read the prelude and compile).

A number of a table is given to the program as it stands, or, written =n, M-n or m+n, as two: 0 n, 1 n (max int - n)
or 2 n (the least integer + n): no engine reads the text of the least integer.

Usage: rows-check.py [--interpreter NAME=COMMAND] [--reference NAME=COMMAND] [--runner NAME=COMMAND ...]
                     [--compiler NAME=COMMAND ...] [--jobs N] [--timeout S] [--only TEXT] SOURCE CASES [SOURCE CASES ...]
  --interpreter  the first-stage reference engine: COMMAND FILE runs the program
  --reference    the reference engine of a later stage (compiled by PA/68: its host's integers are the language's):
                 `far` is fine there, and the cases `stack` and `memory` are not run (it would try to make the row)
  --runner       a compiled engine that is given the program: COMMAND FILE (the interactive engine)
  --compiler     COMMAND FILE -o EXECUTABLE compiles the program once; the executable runs every case"""
import argparse, os, re, resource, shutil, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import limited
from limited import run_limited
import threading
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit: tools/limits.sh)

SAID = {"beyond": "error F-resource-exhaustion: a row beyond the address space in task main",
        "apart": "error F-implementation: a bound, or the number of elements of a dimension, beyond the integers in task main",
        "index": "error F-bounds: index outside the bounds of the row in task main",
        "differ": "error F-bounds: the bounds of the assigned row differ from those of the name in task main",
        "bits": "error F-bounds: index outside the width of the bits in task main",
        "bytes": "error F-bounds: index outside the width of the bytes in task main",
        "longer": "error F-bounds: a text longer than the width in bytes pack in task main",
        "packed": "error F-bounds: more truth values than the width in bits pack in task main",
        "host": "error F-implementation: a bound, a subscript or a count beyond the integers of the host of the reference engine in task main"}
NIL = {"nil-bounds": "bounds of NIL", "nil-sliced": "slicing NIL", "nil-selected": "selection from NIL", "nil-dereferenced": "dereferencing NIL",
       "nil-assigned": "assignment to NIL", "nil-operated": "assignation to NIL", "nil-straightened": "straightening NIL", "nil-file": "a file that is NIL"}
SAID.update((k, f"error F-nil-dereference: {w} in task main") for k, w in NIL.items())
STATUS = {"beyond": 71, "apart": 70, "index": 1, "differ": 1, "bits": 1, "bytes": 1, "longer": 1, "packed": 1, "host": 70}
STATUS.update((k, 1) for k in NIL)
REFUSED = {"stack": "pa68: error F-resource-exhaustion: the data stack is exhausted\n", "memory": "pa68: error F-resource-exhaustion: out of memory\n"}
KINDS = ("fine", "apart", "beyond", "index", "differ", "bits", "bytes", "longer", "packed", "far", "stack", "memory", *NIL)

def alternatives(source):
    """the units of the program's case clause, in their order"""
    text = open(source).read()
    body = text[text.index("CASE which IN") + len("CASE which IN"):text.index("OUT print")]
    units, depth, cur = [], 0, ""
    for c in body:
        if c == "(": depth += 1
        if c == ")": depth -= 1
        if c == "," and depth == 0: units.append(" ".join(cur.split())); cur = ""
        else: cur += c
    units.append(" ".join(cur.split()))
    return units

def given(numbers):
    """the numbers of a case as the program reads them"""
    out = []
    for t in numbers.split():
        if t[0] == "=": out.append("0 " + t[1:])
        elif t[:2] == "M-": out.append("1 " + t[2:])
        elif t[:2] == "m+": out.append("2 " + t[2:])
        else: out.append(t)
    return " ".join(out)

def cases_of(path, units):
    cases = []
    for n, line in enumerate(open(path), 1):
        if line.startswith("#") or not line.strip(): continue
        fields = [f.strip() for f in line.rstrip("\n").split("|")]
        if len(fields) not in (5, 6): sys.exit(f"rows-check: {path}:{n}: five or six fields are wanted")
        call, numbers, kind, pos, text = fields[:5]; first = None
        if call not in units: sys.exit(f"rows-check: {path}:{n}: the program has no case `{call}`")
        if kind not in KINDS: sys.exit(f"rows-check: {path}:{n}: no such outcome: {kind}")
        if len(fields) == 6:
            words = fields[5].split()
            if len(words) != 3 or words[:2] != ["first", "host"]: sys.exit(f"rows-check: {path}:{n}: the last field is `first host L:C`")
            first = words[2]
        cases.append((call, f"{units.index(call) + 1} {given(numbers)}\n", kind, pos, text, first))
    return cases

def expected(case, name, how):
    """status, standard output, standard error of a case on an engine (how: first, the first-stage reference engine; later, the
    reference engine of a later stage; compiled)"""
    call, numbers, kind, pos, text, first = case
    if how == "first" and (first or kind in ("far", "stack", "memory")): return 70, "begun\n", f"{name}:{first or pos}: {SAID['host']}\n"
    if kind in ("fine", "far"): return 0, f"begun\n{text}\n", ""
    if kind in NIL: return 1, "begun\n" + (text if text != "-" else ""), f"{'standard.a68' if pos == 'prelude' else name + ':' + pos}: {SAID[kind]}\n"
    if kind in REFUSED: return 71, "begun\n", REFUSED[kind]
    if pos == "prelude": return STATUS[kind], "begun\n", f"standard.a68: {SAID[kind]}\n"   # (the place in the prelude moves with its text)
    return STATUS[kind], "begun\n", f"{name}:{pos}: {SAID[kind]}\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interpreter", action="append", default=[]); ap.add_argument("--reference", action="append", default=[])
    ap.add_argument("--runner", action="append", default=[]); ap.add_argument("--compiler", action="append", default=[])
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--only", default="", help="the cases whose call contains this text")
    ap.add_argument("tables", nargs="+", help="SOURCE CASES, as often as there are programs")
    a = ap.parse_args()
    if len(a.tables) % 2: sys.exit("rows-check: every program has its table: SOURCE CASES")
    limited.WATCH.quiet = True
    def small():   # one worker reserves little: a data limit can hold (limits-check.py)
        soft, hard = resource.getrlimit(resource.RLIMIT_DATA); size = 8 << 30
        if hard != resource.RLIM_INFINITY and hard < size: size = hard
        resource.setrlimit(resource.RLIMIT_DATA, (size, size))
    scratch = tempfile.mkdtemp(prefix="pa68rows.")
    bad = 0; lines = []; total = {k: 0 for k in KINDS}; own = 0; names = set(); jobs = []
    try:
        def words(cmd): return [os.path.abspath(w) if os.path.exists(w) else w for w in cmd.split()]   # (every run has a directory of its own: the files a command names are named in full)
        def compiled(job):   # (the programs of every table for every compiler, side by side in the pool)
            source, spec = job
            n, _, cmd = spec.partition("="); exe = os.path.join(scratch, f"{os.path.basename(source)}.{n}.exe")
            here = tempfile.mkdtemp(prefix="cc.", dir=scratch)
            p = run_limited(words(cmd) + [source, "-o", exe], 600, cwd=here, env=dict(os.environ, TMPDIR=here))
            if p.returncode != 0 and limited.tool_crashed(p.stderr, p.returncode):
                limited.flake(f"{os.path.basename(source)} compiled for {n}", p.stderr)
                p = run_limited(words(cmd) + [source, "-o", exe], 600, cwd=here, env=dict(os.environ, TMPDIR=here))
            return (source, n), (exe, p)
        sources = [os.path.abspath(a.tables[t]) for t in range(0, len(a.tables), 2)]
        with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
            made = dict(pool.map(compiled, [(source, spec) for source in sources for spec in a.compiler]))
        for t in range(0, len(a.tables), 2):
            source = os.path.abspath(a.tables[t]); name = os.path.basename(source)
            cases = [c for c in cases_of(a.tables[t + 1], alternatives(source)) if a.only in c[0]]
            for c in cases: total[c[2]] += 1; own += c[5] is not None
            engines = []   # (name, the command that runs the program, what it is: first, later, compiled; the limit in GiB)
            for spec in a.interpreter: n, _, cmd = spec.partition("="); engines.append((n, words(cmd) + [source], "first", 6))
            for spec in a.reference: n, _, cmd = spec.partition("="); engines.append((n, words(cmd) + [source], "later", 6))
            for spec in a.runner: n, _, cmd = spec.partition("="); engines.append((n, words(cmd) + [source], "compiled", 6))
            for spec in a.compiler:
                n = spec.partition("=")[0]; exe, p = made[(source, n)]
                if p.returncode != 0:
                    bad += 1; lines.append(f"ROWS FAIL {name} is not compiled for {n}: status {p.returncode}, {(p.stderr.strip().splitlines() or ['nothing said'])[-1][:160]}")
                else: engines.append((n, [exe], "compiled", 2))
            names.update(e[0] for e in engines)
            jobs += [(source, name, e, c) for e in engines for c in cases if not (e[2] == "later" and c[2] in ("stack", "memory"))]
        def one(job):
            source, name, (n, cmd, how, gib), case = job
            tmp = tempfile.mkdtemp(prefix="run.", dir=scratch)
            def run(): return run_limited(cmd, a.timeout, mem_gib=gib, input=case[1], preexec_fn=small, cwd=tmp, env=dict(os.environ, TMPDIR=tmp, PA68_WORKERS="1"))
            try:
                p = run()
                if limited.tool_crashed(p.stderr): limited.flake(f"{name} on {n}, case {case[0]}", p.stderr); p = run()
            finally: shutil.rmtree(tmp, ignore_errors=True)
            err = "".join(l + "\n" for l in p.stderr.replace(source, name).splitlines() if ": warning " not in l)
            err = re.sub(r"(?m)^\S*standard\.a68:\d+:\d+: ", "standard.a68: ", err)
            want = expected(case, name, how)
            if (p.returncode, p.stdout, err) == want: return None
            said = (err.strip().splitlines() or ["nothing on the standard error"])[-1][:170]
            return (f"ROWS FAIL {name}: {case[0]} with {case[1].strip()} on {n}: status {p.returncode} (wanted {want[0]}), printed {p.stdout[:300]!r} (wanted {want[1]!r}), said: {said}\n"
                    f"          wanted: {want[2].strip() or 'nothing'}")
        with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool: results = list(pool.map(one, jobs))   # (in the order of the jobs)
        for r in results:
            if r: bad += 1; lines.append(r)
    finally: shutil.rmtree(scratch, ignore_errors=True)
    for l in lines: print(l)
    limited.report_flakes()
    print(f"rows: {sum(total.values())} cases ({total['fine'] + total['far']} that can be had, {total['apart']} with a bound or a dimension beyond the integers, {total['beyond']} beyond the address space, "
          f"{total['index']} outside the row, {total['bits'] + total['bytes']} outside the width of the bits or the bytes, {total['longer'] + total['packed']} texts or rows too long for the bytes or the bits, {sum(total[k] for k in NIL)} through a name that is NIL, {total['differ']} assigned to other bounds, {total['stack'] + total['memory']} the last that pass the rules; {own} that the first-stage engine's host ends elsewhere) "
          f"on {len(names)} engines; {bad} failures")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
