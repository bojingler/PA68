#!/usr/bin/env python3
"""The MC ALGOL 68 Test Set (D. Grune, The Revised MC ALGOL 68 Test Set, Mathematisch Centrum 1979; version 3.1) as a check.

The test set is one file: an information part, then 190 programs, each behind a line `#aaaadd#` (its identification:
a category and a number) and before a line of six `#`.  Its text marks bold words so that it can be turned into
several stroppings; this tool makes the upper style by the rule the file's head gives (delete `{`, `}` and `~`, a
blank for `^`), with one addition: where a bold word ends before a small letter or a digit (`}` there) it writes a
blank, because a bold word of PA/68 goes on through small letters and digits (`LexResult`, manifest 4.2) where the
upper style of 1979 ends it at the first of them.  The file is available through https://www.algol68.org ("The MC
Revised ALGOL 68 Test Set"); it has no copyright notice and is not part of the repository all the same: the tool is
given its path, writes the programs into a scratch directory and keeps nothing of them.

Every program is run on every engine named.  What must happen is said by a table in the repository
(tests/mcts/expect.txt): one line a program,

    id  outcome  output  [known: engine=outcome ...]  [# note]

outcome: `run` (status 0), `refuse` (a compile-time error), `fail CLASS-OR-STATUS` (a failure of the program, by the
class of its first failure line, as in `fail F-scope`), `skip` (not run: the note says why).
output:  a hash of what a program that runs must print (sha256 of its standard output, the first twelve hex digits;
the output itself is the test set's text in part and is not kept); `*` when the output is not compared (it depends
on the time or on chance); `?` when nobody has judged the output yet: then the engines must agree with each other;
`!HASH` when the output was judged and is wrong (the note says how): the check passes while the engines print that
and says when they do so no longer, so that the output is judged anew.
known:   an engine that is known to do something else, until it is corrected (`known: e3=crash`, a blank of the
outcome written `_`): the check passes while that is so and says when it is so no longer, so that the mark is
taken out.  `e1=skip` does not run the program on that engine (one that runs until the machine gives up).

A program's standard input is the file `<id>.in` of the directory --inputs (texts of our own), nothing without one.
The programs are read in the Report profile (--report, X155: they are Report programs, and numr06 declares a mode VEC).
A program runs in a scratch directory of its own (some of the programs open files by name), for --timeout seconds
and with --mem-gib of memory in use at most (the reference engine at stage 0 keeps what it allocates).
With --genie the outputs are also compared with Algol 68 Genie's, as a second opinion that decides nothing.
With --write-table a table is written from what the engines do (a start for a new table, to be judged line by
line: the first engine's outcome and the hash of its output, the other engines as known to differ where they do).

Usage: mcts-check.py --set FILE --build STAGE0 --out DIR [--expect FILE] [--inputs DIR] [--engines e1,e2,e3]
                     [--flags "..."] [--genie BIN] [--only ID,...] [--jobs N] [--timeout S] [--mem-gib G]
                     [--write-table FILE]"""
import argparse, hashlib, os, re, shutil, signal, subprocess, sys, threading
from concurrent.futures import ThreadPoolExecutor
import limited   # (the watcher on the memory in use of the programs this tool starts)

threading.stack_size(1 << 20)   # (a finite stack limit gives every thread the whole of it otherwise)
ENGINES = {"e1": ("pa68run", []), "e2": ("pa68crun", []), "e3": ("pa68nrun", []), "e2opt": ("pa68crun", ["--opt"]), "e3opt": ("pa68nrun", ["--opt"]),
           "e4": ("pa68jrun", [])}

def split(path):
    """the programs of the test set, in the upper style: {id: text}"""
    progs = {}; cur = None; body = []
    for l in open(path, encoding="ascii").read().split("\n"):
        m = re.fullmatch(r"#([a-z]{4}\d\d)#", l)
        if m and cur is None: cur = m.group(1); body = []
        elif l == "######":
            if cur and cur[:4] != "info": progs[cur] = "\n".join(body) + "\n"
            cur = None
        elif cur is not None: body.append(l)
    upper = lambda t: re.sub(r"\}(?=[a-z0-9])", " ", t).replace("{", "").replace("}", "").replace("~", "").replace("^", " ")
    return {k: upper(t) for k, t in progs.items()}

def run(cmd, stdin, timeout, tmp, mem_gib=None):
    """(status, stdout bytes, stderr text) of a program run in the directory tmp, which is removed afterwards; status
    "timeout" or "memory" when it was ended"""
    os.makedirs(tmp, exist_ok=True)
    proc = limited.watched(subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                                            start_new_session=True, cwd=tmp, env=dict(os.environ, TMPDIR=tmp)), mem_gib)
    try:
        try: out, err = proc.communicate(stdin, timeout=timeout); rc = proc.returncode
        except subprocess.TimeoutExpired:
            try: os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            out, err = proc.communicate(); rc = "timeout"
    finally:
        why = limited.verdict(proc)
        shutil.rmtree(tmp, ignore_errors=True)
    return ("memory" if why else rc), out, err.decode("utf-8", "replace")

def outcome(rc, err):
    """what a run came to: run, refuse, fail CLASS, crash, timeout, memory"""
    if rc in ("timeout", "memory"): return rc
    if "runtime error" in err and "/gen/" in err or "Segmentation fault" in err or "Aborted" in err: return "crash"
    if rc == 0: return "run"
    if rc == 3: return "refuse"
    if isinstance(rc, int) and (rc < 0 or rc >= 128): return "crash"
    m = re.search(r": error (F-[a-z-]+):", err)
    return "fail " + (m.group(1) if m else str(rc))

def digest(out): return hashlib.sha256(out).hexdigest()[:12]

def read_table(path):
    table = {}
    if not path or not os.path.exists(path): return table
    for n, l in enumerate(open(path), 1):
        text, _, note = l.partition("#"); w = text.split()
        if not w: continue
        ident = w[0]; known = {}
        if "known:" in w:
            k = w.index("known:")
            for item in w[k + 1:]:
                e, _, o = item.partition("="); known[e] = o.replace("_", " ")
            w = w[:k]
        if w[1] == "fail": want, rest = "fail " + w[2], w[3:]
        else: want, rest = w[1], w[2:]
        table[ident] = (want, rest[0] if rest else "?", known, note.strip())
    return table

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, help="the file of the test set"); ap.add_argument("--build", required=True)
    ap.add_argument("--out", required=True, help="a scratch directory for the programs"); ap.add_argument("--expect", default=None)
    ap.add_argument("--inputs", default=None); ap.add_argument("--engines", default="e1,e2,e3"); ap.add_argument("--flags", default="--standard rt/prelude/standard.a68 --report")
    ap.add_argument("--genie", default=None); ap.add_argument("--only", default=""); ap.add_argument("--jobs", type=int, default=16)
    ap.add_argument("--timeout", type=int, default=300); ap.add_argument("--mem-gib", type=float, default=16.0); ap.add_argument("--write-table", default=None)
    a = ap.parse_args()
    flags = [os.path.abspath(w) if not w.startswith("-") and os.path.exists(w) else w for w in a.flags.split()]   # (the programs run elsewhere)
    if not os.path.exists(a.set):
        print(f"mcts: no test set at {a.set}: nothing checked"); return
    progs = split(a.set); os.makedirs(os.path.join(a.out, "src"), exist_ok=True)
    for k, t in progs.items(): open(os.path.join(a.out, "src", k + ".a68"), "w").write(t)
    table = read_table(a.expect); engines = [e for e in a.engines.split(",") if e]
    ids = sorted(progs) if not a.only else [k for k in a.only.split(",") if k in progs]

    def one(k):
        want = table.get(k)
        if want and want[0] == "skip": return k, None, None
        src = os.path.abspath(os.path.join(a.out, "src", k + ".a68"))
        stdin = None
        if a.inputs and os.path.exists(os.path.join(a.inputs, k + ".in")): stdin = open(os.path.join(a.inputs, k + ".in"), "rb").read()
        res = {}
        for e in engines:
            if want and want[2].get(e) == "skip": continue
            tool, more = ENGINES[e]
            cmd = [os.path.abspath(os.path.join(a.build, tool))] + flags + more + [src]
            rc, out, err = run(cmd, stdin, a.timeout, os.path.abspath(os.path.join(a.out, f"tmp.{k}.{e}")), a.mem_gib)
            if rc != 0 and limited.tool_crashed(err, rc):   # (the tool on itself, not the program: once more)
                limited.flake(f"mcts {k}, {e}", err)
                rc, out, err = run(cmd, stdin, a.timeout, os.path.abspath(os.path.join(a.out, f"tmp.{k}.{e}")), a.mem_gib)
            res[e] = (outcome(rc, err), out, err)
        g = None
        if a.genie:
            rc, out, err = run([os.path.abspath(a.genie), "--quiet", src], stdin, 60, os.path.abspath(os.path.join(a.out, f"tmp.{k}.g")), a.mem_gib)
            g = ("run" if rc == 0 else "stops", out)
        return k, res, g

    bad = 0; counts = {}; lines = []; fixed = []; genie = {"same": 0, "layout": 0, "differs": 0, "one stops": 0}
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for k, res, g in ex.map(one, ids):
            if res is None: counts["skip"] = counts.get("skip", 0) + 1; continue
            want, wout, known, note = table.get(k, (None, "?", {}, ""))
            ran = [e for e in engines if e in res]
            if not ran: counts["skip"] = counts.get("skip", 0) + 1; continue
            first = res[ran[0]]
            others = [f"{e}={res[e][0].replace(' ', '_')}" for e in ran[1:] if res[e][0] != first[0]]
            lines.append(f"{k:8} {first[0]:22} {digest(first[1]) if first[0] == 'run' else '-'}" + ("   known: " + " ".join(others) if others else ""))
            counts[first[0].split()[0]] = counts.get(first[0].split()[0], 0) + 1
            problems = []
            for e in ran:
                got = res[e][0]
                if e in known:
                    if got != known[e]: fixed.append(f"{k}: {e} is no longer known to {known[e]}: it comes to {got}")
                    continue
                if want is not None and got != want: problems.append(f"{e} comes to {got}, not to {want}: {(res[e][2].strip().splitlines() or [''])[0][:150]}")
                elif got == "run":
                    d = digest(res[e][1])
                    if wout.startswith("!"):
                        if d != wout[1:]: fixed.append(f"{k}: {e} no longer prints the output known to be wrong ({d}, not {wout[1:]}): to be judged anew")
                    elif wout not in ("?", "*", "-") and d != wout: problems.append(f"{e} prints something else ({d}, not {wout})")
            running = [e for e in ran if res[e][0] == "run" and e not in known]
            if wout != "*" and len({res[e][1] for e in running}) > 1: problems.append("the engines print different things: " + ", ".join(f"{e} {digest(res[e][1])}" for e in running))
            if want is None and not a.write_table: problems.append("not in the table")
            if problems:
                bad += 1; print(f"MCTS FAIL {k}" + (f" ({note})" if note else "") + "\n" + "\n".join("   " + p for p in problems))
            if g and first[0] == "run" and g[0] == "run" and ran[0] == engines[0]:
                norm = lambda b: re.sub(rb"\s+", b" ", b).strip()
                genie["same" if first[1] == g[1] else "layout" if norm(first[1]) == norm(g[1]) else "differs"] += 1
            elif g: genie["one stops"] += (first[0] == "run") != (g[0] == "run")
    for f in fixed: print("MCTS KNOWN " + f)
    if a.write_table:
        open(a.write_table, "w").write("\n".join(lines) + "\n")
    limited.report_flakes()
    print(f"mcts: {len(ids)} programs on {', '.join(engines)}: " + ", ".join(f"{n} {c}" for c, n in sorted(counts.items())) +
          f"; {bad} not as the table says" + (f", {len(fixed)} known marks to take out" if fixed else ""))
    if a.genie: print("mcts: against Genie's output: " + ", ".join(f"{n} {c}" for c, n in genie.items()))
    sys.exit(1 if bad or fixed else 0)

if __name__ == "__main__":
    main()
