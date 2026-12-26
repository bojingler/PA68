#!/usr/bin/env python3
"""sizes-check.py: values of a mebibyte to two gibibytes, laid out by the native emitter or refused by name (E-MODE-148).

A tower of level n is a structure of two of the level below it, down to INT: 2 ** (n + 3) bytes.  Big is a structure of the
towers from a level down to level 2 and of integers behind them.  Its size and every offset are worked out here; the texts are
small whatever the size is, because nothing in them copies a value.
  texts     the native text for sizes from a mebibyte to a gibibyte: the size, the field count and the offsets in the
            descriptor; the size a generator asks for; the offset at which a field is read behind a name; the two places of two
            values in one frame, which lie apart, inside it and as they are aligned; the field read in each;
  runs      programs on the engines that compile: fields at both ends of a value just below the limit, twelve fields of
            128 mebibytes, a row of three elements of half a gibibyte; through C also a value beyond the limit;
  refused   a value of the limit and more, the values of a routine and what a unit hands on that take too much together: for a
            program, an object for linking and the interactive engine, each told once, where it stands, and nothing written;
            in a session the next input runs;
  accepted  a mode beyond the limit that is only declared, and in a program one in a routine that nothing needs;
  c         the same limit for what a C function is given and yields and for a C object, on every engine;
  records   the offsets of the values that a body of a parallel loop holds, as pa68ir --vec-bodies lists them.
Usage: sizes-check.py --tools DIR [--jobs N] [--only KIND,...]     DIR: where pa68c, pa68i, pa68ir, pa68run and the run wrappers are"""
import argparse, os, re, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
threading.stack_size(16 * 1024 * 1024)

MOST = 2 ** 31 - 16                                  # c_size_most of src/backend/cabi.a68
def letters(k): return chr(97 + k // 10) + chr(97 + k % 10)   # (a tag may have digits, a mode indication may not) #
def tower(k): return "INT" if k == 0 else "T" + letters(k) + "x"
def at(k, end): return " OF ".join([end] * k)        # the first (a) or the last (b) integer of a tower of level k
class Big:
    def __init__(s, top, integers, least=2):
        s.levels = list(range(top, least - 1, -1)); s.offsets = []; off = 0
        for size in [2 ** (k + 3) for k in s.levels] + [8] * integers: s.offsets.append(off); off += size
        s.size = off; s.last = s.offsets[-1]
        fields = [f"{tower(k)} t{letters(k)}" for k in s.levels] + [f"INT i{letters(k)}" for k in range(1, integers)] + ["INT last"]
        s.modes = "MODE " + ", ".join(f"{tower(k)} = STRUCT ({tower(k - 1)} a, b)" for k in range(1, top + 1)) + ",\n  Big = STRUCT (" + ", ".join(fields) + ");\n"
JUST, OVER = Big(27, 1), Big(27, 2)                  # eight bytes below the limit, and the limit
assert JUST.size == MOST - 8 and OVER.size == MOST

CASES = []                                           # (name, a routine of the tools and a directory that yields what is wrong)
def case(name, act): CASES.append((name, act))
def run(tools, d, tool, args, feed=""):
    return limited.run_limited([os.path.join(tools, tool.split()[0])] + tool.split()[1:] + args, 170, mem_gib=12, cwd=d, input=feed)
def program(d, modes, body, name="p.a68"):
    open(os.path.join(d, name), "w").write("BEGIN " + modes + body + "\nEND\n")
def head(r): return (r.stdout + "|" + r.stderr).replace("\n", "|")[:300]

def text(big, name):
    places = big.size * 2 + 4096 < MOST
    def act(tools, d):
        two = "PROC two = (PROC (INT) Big f, INT k) INT: last OF f (k)" + (" + last OF f (k + 1);" if places else ";")
        program(d, big.modes, two + "\n  PROC named = (REF Big n) INT: last OF n;\n  PROC made = REF Big: HEAP Big;\n  PROC (INT) Big f;\n  print (whole ((UPB \"\" > 0 | two (f, 1) + named (made) | 1), 0))")
        r = run(tools, d, "pa68c --native -o p.s", ["p.a68"])
        if r.returncode: return [f"status {r.returncode}: {head(r)}"]
        s = open(os.path.join(d, "p.s"), errors="replace").read(); bad = []
        n = len(big.offsets)
        found = [m for m in re.finditer(r"^pa_desc_(\d+):\n\s+\.long 10, (-?\d+), 8, (\d+),", s, re.M) if (int(m[2]), int(m[3])) == (big.size, n)]
        if len(found) != 1: return [f"{len(found)} descriptors of a structure of {n} fields and {big.size} bytes"]
        listed = re.search(rf"^pa_offsets_{found[0][1]}:\n((?:\s+\.long .*\n)+)", s, re.M)
        if [int(x) for x in re.findall(r"-?\d+", listed[1].replace(".long", ""))] != big.offsets: bad.append("the offsets of the descriptor are others")
        routine = {q: re.search(rf"^# routine \d+: routine {q} at .*?\.cfi_endproc", s, re.M | re.S)[0] for q in ("two", "named", "made")}
        if f"movq ${big.size}, %rdx" not in routine["made"]: bad.append("the generator asks for another size")
        if not re.search(rf"[ $]{big.last}[,(]", routine["named"]): bad.append(f"no field at {big.last} behind the name")
        starts = sorted(int(x) for x in re.findall(r"leaq 0\+(\d+)\(%r12\), %rdi", routine["two"]))
        frame = re.search(r"(?:subq \$|leaq -)(\d+)(?:, |\()%rsp", routine["two"])
        if len(starts) != 1 + places: bad.append(f"{len(starts)} places for the values")
        elif places and starts[1] - starts[0] < big.size: bad.append(f"the places of the two values are {starts[1] - starts[0]} bytes apart")
        elif int(frame[1]) < starts[-1] + big.size: bad.append(f"a frame of {frame[1]} bytes for a value at {starts[-1]}")
        for x in starts:
            if not re.search(rf"[ +]{x + big.last}\(%r12\)", routine["two"]): bad.append(f"no field read at {x + big.last}")
        return bad
    case(f"texts/{name}", act)

def aligned(tools, d):   # behind an odd number of words too a value with a 128-bit integer in it lies at a multiple of sixteen (the C compiler's code relies on it)
    routines = "".join(f"  PROC r{letters(k)} = (PROC (INT) INT g, PROC (INT) Wide h) INT: {'g (1) + (' * k}n OF h (2){')' * k};\n" for k in range(5))
    program(d, "MODE Wide = STRUCT (LONG INT w, INT n);\n", routines + "  PROC (INT) INT g; PROC (INT) Wide h;\n  print (whole ((UPB \"\" > 0 | " + " + ".join(f"r{letters(k)} (g, h)" for k in range(5)) + " | 1), 0))")
    r = run(tools, d, "pa68c --native -o p.s", ["p.a68"])
    if r.returncode: return [f"status {r.returncode}: {head(r)}"]
    s = open(os.path.join(d, "p.s"), errors="replace").read(); at = []
    for k in range(5): at += [int(x) for x in re.findall(r"leaq 0\+(\d+)\(%r12\), %rdi", re.search(rf"^# routine \d+: routine r{letters(k)} at .*?\.cfi_endproc", s, re.M | re.S)[0])]
    return [] if len(at) == 5 and all(x % 16 == 0 for x in at) else [f"the places {at}"]

def runs(name, engines, modes, body, out):
    def act(tools, d):
        program(d, modes, body); bad = []
        for e in engines:
            r = run(tools, d, e, ["p.a68"])
            if r.returncode or r.stdout != out or r.stderr: bad.append(f"{e}: status {r.returncode}: {head(r)}, not {out!r}")
        return bad
    case("runs/" + name, act)

def refused(name, commands, modes, body, says, places):   # places: line and column of each refusal, or its line
    def act(tools, d):
        bad = []
        for command, module in commands:
            if module: open(os.path.join(d, "p.a68"), "w").write("MODULE Large = DEF " + modes + body + "\n  SKIP\nFED\n")
            else: program(d, modes, body + "\n  SKIP")
            r = run(tools, d, command, ["p.a68"]); told = re.findall(r"^p\.a68:(\d+):\d+: error E-MODE-148: (.*)$", r.stderr, re.M)
            if r.returncode != 3 or r.stdout or r.stderr.count("\n") != len(told) or [int(x) for x, _ in told] != places or any(says not in m for _, m in told):
                bad.append(f"{command}: status {r.returncode}: {head(r)}")
            for left in ("p.s", "large.pa68i"):
                if os.path.exists(os.path.join(d, left)): bad.append(f"{command}: {left} was written"); os.remove(os.path.join(d, left))
        return bad
    case(name, act)
NATIVE = [("pa68c --native -o p.s", False), ("pa68c --native --module -o p.s", True), ("pa68jrun", False)]
EVERY = [("pa68run", False), ("pa68c -o p.s", False)] + NATIVE

def accepted(name, engines, modes, body, out):
    runs(name, engines, modes, body, out); CASES[-1] = ("accepted/" + name, CASES[-1][1])

def session(tools, d):
    lines = [" ".join(OVER.modes.split()).rstrip(";"), "REF Big n = HEAP Big", 'print (("behind it", newline))', "PROC f = (REF Big n) INT: last OF n", 'print (("and again", newline))', ""]
    r = run(tools, d, "pa68i --native", [], "\n".join(lines))
    told = re.findall(r"^input \d+:1:\d+: error E-MODE-148: the mode BIG takes", r.stderr, re.M)
    return [] if r.returncode == 0 and len(told) == 2 and r.stderr.count("\n") == 2 and "behind it" in r.stdout and "and again" in r.stdout else [f"status {r.returncode}: {head(r)}"]

def records(tools, d):
    program(d, Big(26, 1).modes, "PROC f = (Big a, b, c, d, INT e) [] INT:\n  DPAR FOR i TO 3 DO last OF a + last OF b + last OF c + last OF d + e OD;\n  SKIP")
    r = run(tools, d, "pa68ir --vec-bodies", ["p.a68"]); size = Big(26, 1).size
    due = [min(8 + k * size, MOST) for k in range(5)]; seen = [int(x) for x in re.findall(r"^  capture \d+: slot \d+, offset (-?\d+),", r.stdout, re.M)]
    return [] if seen == due else [f"status {r.returncode}: the offsets {seen}, not {due}"]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tools", required=True); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--only", default="")
    a = ap.parse_args(); tools = os.path.abspath(a.tools)
    for top in (15, 16, 17, 21, 22, 23, 24, 25): text(Big(top, 1), f"2^{top + 4}")
    for top in (21, 22, 23, 24, 25): text(Big(top, 5), f"2^{top + 4}_and_more")
    case("texts/aligned", aligned)
    text(Big(26, 1), "2^30"); text(Big(26, 2), "2^30_and_more"); text(Big(26, 5), "2^30_and_much_more")
    ends = f"REF Big n = HEAP Big; INT k := 0;\n  last OF n := 7; {at(27, 'a')} OF t{letters(27)} OF n := 1; {at(27, 'b')} OF t{letters(27)} OF n := 2; {at(26, 'b')} OF t{letters(26)} OF n := 3;\n" \
           f"  print ((whole (last OF n, 0), whole ({at(27, 'a')} OF t{letters(27)} OF n, 0), whole ({at(27, 'b')} OF t{letters(27)} OF n, 0), whole ({at(26, 'b')} OF t{letters(26)} OF n, 0), newline))"
    both, all3 = ["pa68nrun", "pa68jrun"], ["pa68nrun", "pa68jrun", "pa68crun"]
    runs("just_below", all3, JUST.modes, ends, "7123\n")
    runs("beyond", ["pa68crun"], OVER.modes, ends, "7123\n")
    towers = JUST.modes.split(",\n")[0]
    names = [letters(k) for k in range(12)]; t24 = tower(24)
    runs("twelve_fields", both, towers + f", Wide = STRUCT (INT first, {', '.join(t24 + ' w' + x for x in names)}, INT x, y);\n",
         "REF Wide n = HEAP Wide; first OF n := 1; x OF n := 2; y OF n := 3;\n" + "".join(f"  {at(24, 'a')} OF w{x} OF n := {100 + k}; {at(24, 'b')} OF w{x} OF n := {200 + k};\n" for k, x in enumerate(names))
         + "  print ((whole (first OF n, 0), whole (x OF n, 0), whole (y OF n, 0)));\n" + "".join(f"  print ((whole ({at(24, 'a')} OF w{x} OF n, 0), whole ({at(24, 'b')} OF w{x} OF n, 0)));\n" for x in names) + "  print (newline)",
         "123" + "".join(f"{100 + k}{200 + k}" for k in range(12)) + "\n")
    t26 = tower(26)
    runs("a_row", both, towers + ";\n", f"REF [] {t26} r = HEAP [1 : 3] {t26};\n" + "".join(f"  {at(26, 'a')} OF r[{i}] := {i}; {at(26, 'b')} OF r[{i}] := {i + 4};\n" for i in (1, 2, 3))
         + "".join(f"  print ((whole ({at(26, 'a')} OF r[{i}], 0), whole ({at(26, 'b')} OF r[{i}], 0)));\n" for i in (1, 2, 3)) + "  print (newline)", "152637\n")
    G = Big(26, 1); big, routine, unit = [w + f" takes {MOST} bytes or more" for w in ("the mode BIG", "what this routine holds", "what this unit hands on, and what goes with it,")]
    refused("refused/a_generator", NATIVE, OVER.modes, "  REF Big n = HEAP Big;", big, [3])
    refused("refused/told_once", NATIVE, OVER.modes, "  REF Big n = HEAP Big;\n  last OF n := 1;\n  PROC f = (REF Big n) INT: last OF n;\n  INT k = f (n);", big, [3])
    refused("refused/elements", NATIVE, OVER.modes, "  REF [] Big n = HEAP [1 : 2] Big;", big, [3])
    refused("refused/a_field_of_a_name", NATIVE, OVER.modes, "  MODE Holder = STRUCT (INT i, [1 : 1] Big row);\n  REF Holder n = HEAP Holder;", big, [4])
    refused("refused/behind_a_tower", NATIVE, OVER.modes, f"  MODE Holder = STRUCT ({tower(25)} t, [1 : 1] STRUCT (INT i, [1 : 1] Big row) rows);\n  REF Holder n = HEAP Holder;", big, [4])
    refused("refused/a_union", NATIVE, OVER.modes, "  REF UNION (INT, Big) n = HEAP UNION (INT, Big);", f"takes {MOST} bytes or more", [3])
    refused("refused/an_activation", NATIVE, G.modes, "  PROC two = (PROC (INT) Big f, INT k) INT:\n    last OF f (k) + last OF f (k + 1);\n  PROC (INT) Big g; INT k = (UPB \"\" > 0 | two (g, 1) | 1);", routine, [3])
    refused("refused/parameters", NATIVE, G.modes, "  PROC f = (Big a, b, c) INT: 1;\n  PROC (Big, Big, Big) INT g = (UPB \"\" = 0 | f | SKIP);", routine, [3])
    refused("refused/a_parameter_not_used", NATIVE, OVER.modes, "  PROC f = (INT k, Big v) INT: k;\n  PROC (INT, Big) INT g = (UPB \"\" = 0 | f | SKIP);", big, [3])
    refused("refused/a_task_and_its_value", NATIVE, G.modes, "  PROC f = (Big v) FUT Big:\n    ASYNC (v);\n  PROC (Big) FUT Big g = (UPB \"\" = 0 | f | SKIP);", unit, [4])
    refused("refused/a_program_of_the_interactive_engine", [("pa68jrun", False)], G.modes, "  PROC (INT) Big g; IF UPB \"\" > 0 THEN print (last OF g (1)); print (last OF g (2)); print (last OF g (3)) FI;", routine, [1])
    refused("refused/what_a_unit_hands_on", NATIVE, G.modes, "  PROC two = (PROC (Big, Big) INT f, Big v) INT:\n    f (v, v);\n  PROC (PROC (Big, Big) INT, Big) INT g = (UPB \"\" = 0 | two | SKIP);", unit, [4])
    refused("refused/no_page_left", NATIVE, Big(26, 1, 7).modes, "  PROC two = (PROC (Big, Big) INT f, Big v) INT:\n    f (v, v);\n  PROC (PROC (Big, Big) INT, Big) INT g = (UPB \"\" = 0 | two | SKIP);", unit, [4])
    case("refused/in_a_session", session)
    accepted("values_one_after_another", ["pa68nrun", "pa68crun", "pa68run"], G.modes, "PROC (INT) Big g; IF UPB \"\" > 0 THEN print (last OF g (1)); print (last OF g (2)); print (last OF g (3)) FI;\n  print ((\"well\", newline))", "well\n")
    accepted("declared", ["pa68nrun", "pa68jrun", "pa68run"], OVER.modes, "print ((\"well\", newline))", "well\n")
    accepted("a_routine_nothing_needs", ["pa68nrun", "pa68run"], OVER.modes, "PROC f = (REF Big n) INT: last OF n;\n  print ((\"well\", newline))", "well\n")
    for name, body in [("a_value", "  PROC (Big) INT f = NEST C \"getpid\";"), ("a_name", "  PROC (REF Big) INT f = NEST C \"getpid\";"), ("a_result", "  PROC (INT) Big f = NEST C \"getpid\";"),
                       ("a_callback", "  PROC (PROC (REF Big) VOID) VOID f = NEST C \"getpid\";"), ("an_object", "  REF Big o = NEST C \"&environ\";")]:
        refused("c/" + name, EVERY, OVER.modes, body, big, [3])
    refused("c/together", EVERY, G.modes, "  PROC (Big, REF Big, PROC (Big) INT) INT f = NEST C \"getpid\";", f"what this C function is given and yields, and what goes with it, takes {MOST} bytes or more together", [3])
    refused("c/no_page_left", EVERY, Big(26, 1, 7).modes, "  PROC (PROC (Big, Big) VOID) INT f = NEST C \"getpid\";", "what this C function is given and yields, and what goes with it,", [3])
    case("records", records)
    only = [k for k in a.only.split(",") if k]; cases = [c for c in CASES if not only or c[0].split("/")[0] in only]
    def one(c):
        with tempfile.TemporaryDirectory(prefix="sizes.") as d: return c[0], c[1](tools, d)
    fails = 0
    with ThreadPoolExecutor(a.jobs) as pool:
        for name, bad in pool.map(one, cases):
            if bad: fails += 1; print(f"SIZES FAIL {name}: {'; '.join(bad)}")
    print(f"sizes-check: {len(cases) - fails} of {len(cases)} as due")
    sys.exit(1 if fails or not cases else 0)
main()
