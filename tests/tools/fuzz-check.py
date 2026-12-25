#!/usr/bin/env python3
"""fuzz-check.py: differential testing with generated programs (WP V, plan/v_design.md, spec 10.7).

Generates programs with a68gen.py (one seed each: seed * 1000 + k), runs every one on every engine named and compares
the standard output and the exit status byte for byte. The engines are PA/68 commands (--engine NAME=COMMAND, the
program file appended; environment settings go in front: "env PA68_WORKERS=4 build/stage0/pa68nrun --opt ...") and the
external oracles --a68g PATH (Algol 68 Genie, --strict) and --ga68 (GNU Algol 68, compiled with -fstropping=upper; the
ga68 profile, since it has no Report transput). A program on which the engines disagree is kept in --out with every
engine's output, and --reduce shrinks it first: lines are dropped one at a time while the disagreement persists (every
generated serial clause ends in SKIP, so dropping a statement line keeps the program well-formed). A program every engine
rejects or fails is a generator bug and is reported as "invalid".
The profile vec of a68gen.py (bodies on devices) has a judge of its own, vecfuzz-check.py.
Usage: fuzz-check.py --seed N --count N [--profile report|ga68|pa68] [--size N] --engine NAME=CMD ... [--a68g PATH]
       [--ga68] [--out DIR] [--reduce] [--timeout S] [--jobs N] [--only K]"""
import argparse, os, re, shutil, signal, subprocess, sys, tempfile
import limited   # (the watcher on the memory in use of the programs this tool starts)
from concurrent.futures import ThreadPoolExecutor
import threading
threading.stack_size(4 << 20)   # (the pool's threads start programs and wait; under a stack limit the system would give each of them the whole limit as its stack: tools/limits.sh)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a68gen

def run(cmd, cwd, timeout):
    """(status, stdout, stderr); on a timeout the whole process group dies (the wrappers run the compiled program as a grandchild);
    the status is "memory" when the watcher of the check tools ended the program for the memory it had in use"""
    p = limited.watched(subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True))
    try:
        out, err = p.communicate(timeout=timeout)
        result = (p.returncode, out, err)
    except subprocess.TimeoutExpired:
        try: os.killpg(p.pid, signal.SIGKILL)
        except OSError: pass
        p.communicate()
        result = ("timeout", "", "timeout")
    why = limited.verdict(p)
    return ("memory", "", why) if why else result

NOISE = re.compile(r"note:|retrying without|In function|^\s*\d+\s*\||^\s*[|^~]")   # the C compiler's notes on large programs
def clean(err): return "\n".join(l for l in err.split("\n") if l.strip() and not NOISE.search(l))

class Engines:
    def __init__(self, a, workdir):
        self.named = [e.split("=", 1) for e in a.engine]; self.a68g = a.a68g; self.ga68 = a.ga68; self.timeout = a.timeout; self.workdir = workdir
    def names(self): return [n for n, c in self.named] + (["a68g"] if self.a68g else []) + (["ga68"] if self.ga68 else [])
    def outcome(self, name, src):
        """(status, stdout, stderr) of one engine on the program"""
        for n, c in self.named:
            if n == name:
                rc, out, err = run(c.split() + [src], None, self.timeout)   # the engines' paths are relative to the caller's directory
                if tool_crashed(err):   # the stage-0 tool or the C compiler died on itself: not the program's result; once more, and counted
                    flakes.append("%s on %s: %s" % (name, os.path.basename(src), (err.strip().split("\n") or [""])[0][:120]))
                    rc, out, err = run(c.split() + [src], None, self.timeout)
                return rc, out, clean(err)
        if name == "a68g":
            rc, out, err = run([self.a68g, "--strict", "--quiet", src], None, self.timeout)
            return rc, out, err
        if name == "ga68":
            exe = os.path.join(self.workdir, os.path.basename(src) + ".ga68")
            rc, out, err = run(["ga68", "-fstropping=upper", src, "-o", exe], None, self.timeout)
            if rc != 0: return ("compile", "", err)
            rc, out, err = run([exe], None, self.timeout)
            return rc, out, err
        raise KeyError(name)

flakes = []
def tool_crashed(err):
    """as in run-check.py: the stage-0 tool (built by ga68) died on its own runtime check, or gcc on an internal error (seen
    once in a whole check, 2026-11-13: 'during RTL pass: cmpelim', and never again for the same text), or the system's
    assembler refused gcc's text (limited.tool_crashed has the cases)"""
    return limited.tool_crashed(err)

def verdict(results):
    """'agree', 'invalid' (every engine failed) or 'DISAGREE'; the key compared is (stdout, exit status is zero)"""
    keys = {n: (r[1], r[0] == 0) for n, r in results.items()}
    if all(not ok for out, ok in keys.values()): return "invalid"
    return "agree" if len(set(keys.values())) == 1 else "DISAGREE"

def signature(results):
    """which engines agree with which: the partition of the engine names by (stdout, exit status is zero), with the failing groups marked"""
    groups = {}
    for n, r in results.items(): groups.setdefault((r[1], r[0] == 0), []).append(n)
    return frozenset((frozenset(ns), ok) for (out, ok), ns in groups.items())

def reduce_program(text, check, workdir, rounds, wanted):
    """drop lines while the same engines keep disagreeing in the same way (the partition of the engines stays); the reduced text"""
    lines = text.split("\n")
    for _ in range(rounds):
        changed = False; i = len(lines) - 1
        while i > 0:
            if lines[i].strip() in ("BEGIN", "END", "SKIP", "") or lines[i].startswith("  PROC show") or lines[i].startswith("  PROC wrap") or lines[i].startswith("  PROC clamp") or lines[i].startswith("  PROC trim") or lines[i].startswith("  MODE "):
                i -= 1; continue
            candidate = lines[:i] + lines[i + 1:]
            src = os.path.join(workdir, "reduce.a68"); open(src, "w").write("\n".join(candidate) + "\n")
            v, results = check(src)
            if v == "DISAGREE" and signature(results) == wanted: lines = candidate; changed = True
            i -= 1
        if not changed: break
    return "\n".join(lines) + "\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=20); ap.add_argument("--only", type=int)
    ap.add_argument("--profile", default="report", choices=["report", "ga68", "pa68"]); ap.add_argument("--size", type=int, default=12)
    ap.add_argument("--engine", action="append", default=[], help="NAME=COMMAND (the program path is appended)")
    ap.add_argument("--a68g"); ap.add_argument("--ga68", action="store_true")
    ap.add_argument("--out", default=None, help="directory for the disagreeing programs and their outputs")
    ap.add_argument("--reduce", action="store_true"); ap.add_argument("--reduce-rounds", type=int, default=3)
    ap.add_argument("--timeout", type=float, default=120.0); ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)   # (X137) each line as it comes: in the nightly the output is a file, kept when the run is ended
    if a.ga68 and a.profile != "ga68": print("fuzz: the ga68 oracle needs --profile ga68 (puts instead of print)"); sys.exit(2)
    ks = [a.only] if a.only is not None else list(range(a.count))
    tmp = tempfile.mkdtemp(prefix="pa68fuzz.")
    engines = Engines(a, tmp); names = engines.names()
    if len(names) < 2: print("fuzz: at least two engines are needed"); sys.exit(2)
    if a.out: os.makedirs(a.out, exist_ok=True)

    def check_file(src):
        results = {n: engines.outcome(n, src) for n in names}
        return verdict(results), results

    def one(k):
        seed = a.seed * 1000 + k
        text = a68gen.generate(seed, a.profile, a.size)
        src = os.path.join(tmp, "fuzz-%d-%d.a68" % (a.seed, k)); open(src, "w").write(text)
        v, results = check_file(src)
        return k, seed, text, v, results

    with ThreadPoolExecutor(max_workers=a.jobs) as pool: outcomes = list(pool.map(one, ks))
    bad = invalid = 0
    for k, seed, text, v, results in outcomes:
        if v == "agree": continue
        if v == "invalid":
            invalid += 1
            first = results[names[0]]
            print("INVALID fuzz-%d-%d (seed %d): every engine failed; %s says: %s" % (a.seed, k, seed, names[0], (first[2] or first[1]).strip().split("\n")[0][:160]))
        else:
            bad += 1
            print("DISAGREE fuzz-%d-%d (seed %d): " % (a.seed, k, seed) + "  ".join("%s=%s/%d lines" % (n, r[0], len(r[1].split("\n")) - 1) for n, r in results.items()))
            outs = {}
            for n, r in results.items(): outs.setdefault((r[1], r[0] == 0), []).append(n)
            for (out, ok), ns in outs.items():
                print("  --- %s%s ---" % (", ".join(ns), "" if ok else " (failed)"))
                for l in out.split("\n")[:8]: print("    " + l)
                err = next(results[n][2] for n in ns)
                if err.strip(): print("    stderr: " + err.strip().split("\n")[0][:200])
        if a.out:
            final = text
            # (X137) every engine agrees and an oracle alone died by a signal: the oracle's own fault, which a reduction (every
            #  engine at every step) does not narrow; the nightly of 2026-11-22 spent its two hours on such reductions
            oracles = [n for n in results if n in ("ga68", "a68g")]
            ours = [n for n in results if n not in oracles]
            oracle_fault = (len({(results[n][0], results[n][1]) for n in ours}) == 1 and
                            any(isinstance(results[n][0], int) and (results[n][0] < 0 or results[n][0] >= 128) for n in oracles))
            if v == "DISAGREE" and a.reduce and oracle_fault: print("  not reduced: the engines agree and an oracle alone died by a signal")
            if v == "DISAGREE" and a.reduce and not oracle_fault:
                final = reduce_program(text, check_file, tmp, a.reduce_rounds, signature(results))
                print("  reduced to %d lines" % (len(final.split("\n")) - 1))
                if final != text:
                    src = os.path.join(tmp, "reduced-%d-%d.a68" % (a.seed, k)); open(src, "w").write(final)
                    vr, results = check_file(src)   # the outputs kept are the reduced program's
            base = os.path.join(a.out, "fuzz-%d-%d" % (a.seed, k))
            open(base + ".a68", "w").write(final)
            for n, r in results.items(): open("%s.%s.out" % (base, n), "w").write("status %s\n%s%s" % (r[0], r[1], ("stderr:\n" + r[2]) if r[2].strip() else ""))
    shutil.rmtree(tmp, ignore_errors=True)   # (130 of these directories had gathered in /tmp, a tmpfs, by 2026-11-11)
    for f in flakes: print("FLAKE (the tool crashed, rerun) " + f)
    print("fuzz: %d programs, %d disagreements, %d invalid (profile %s, seed %d, engines %s)" % (len(ks), bad, invalid, a.profile, a.seed, " ".join(names)))
    sys.exit(1 if bad or invalid else 0)

if __name__ == "__main__": main()
