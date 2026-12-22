#!/usr/bin/env python3
"""weblong-check.py --engine PA68WRUN [--standard FILE] [--gnu-standard FILE] [--jobs N]: (W1) every routine, operator
and constant of the standard prelude (and of the GNU layer) whose modes hold a LONG real or complex number, applied by a
program of one line, is refused on the browser's engine at the program's line, with the optimiser and without it.

The declarations are read from the prelude's text: a `PUB PROC`, `PUB OP` or `PUB LONG ...` list, its items split at the
commas outside brackets and strings.  An item is taken where every parameter has a mode this tool can write a value of
(the table MAKE) and its result can be printed (or is VOID); the others are counted as not tried, by their modes.  A
program is `BEGIN print ((APPLICATION, new_line)) END` (the value is used, so the optimiser cannot delete it).  The
refusal is status 70 and a first line on the standard error `prog.a68:2:...: error F-implementation:` with the text of the
refusal of LONG REAL; a refusal positioned in the prelude is an application that
escaped (the review of W1: LENG of a COMPL put in place by the optimiser).  Ends with 1 where one is not refused so."""
import argparse, concurrent.futures, os, re, shutil, subprocess, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited   # (the watcher on the memory in use of the programs this tool starts)
threading.stack_size(16 * 1024 * 1024)

LONGISH = re.compile(r"\bLONG\s+(LONG\s+)?(REAL|COMPL)\b")
MAKE = {"INT": "1", "REAL": "1.5", "BOOL": "TRUE", "CHAR": '"a"', "STRING": '"ab"', "BITS": "2r101",
        "LONG INT": "LENG 3", "LONG LONG INT": "LENG LENG 3", "LONG BITS": "LENG 2r101", "LONG LONG BITS": "LENG LENG 2r101",
        "COMPL": "(1.5 I 0.5)", "SHORT REAL": "SHORTEN 1.5", "SHORT INT": "SHORTEN 1",
        "REF LONG INT": "(LOC LONG INT := LENG 3)", "REF LONG LONG INT": "(LOC LONG LONG INT := LENG LENG 3)",
        "LONG REAL": "LENG 1.5", "LONG LONG REAL": "LENG LENG 1.5", "LONG COMPL": "LENG (1.5 I 0.5)",
        "LONG LONG COMPL": "LENG LENG (1.5 I 0.5)",
        "REF LONG REAL": "(LOC LONG REAL := LENG 1.5)", "REF LONG LONG REAL": "(LOC LONG LONG REAL := LENG LENG 1.5)",
        "REF LONG COMPL": "(LOC LONG COMPL := LENG (1.5 I 0.5))",
        "REF LONG LONG COMPL": "(LOC LONG LONG COMPL := LENG LENG (1.5 I 0.5))", "[] LONG REAL": "[] LONG REAL (LENG 1.5, LENG 2.5)"}
PRINTABLE = {"INT", "REAL", "BOOL", "CHAR", "STRING", "BITS", "LONG INT", "LONG LONG INT", "LONG BITS", "LONG LONG BITS",
             "COMPL", "SHORT REAL", "SHORT INT", "LONG REAL", "LONG LONG REAL", "LONG COMPL", "LONG LONG COMPL",
             "REF LONG REAL", "REF LONG LONG REAL", "REF LONG COMPL", "REF LONG LONG COMPL", "VOID"}
REFUSALS = ("LONG REAL is not available here",)

def split_top(text, sep=","):
    """text cut at sep outside brackets and strings"""
    out, depth, cur, q = [], 0, [], False
    for ch in text:
        if q:
            cur.append(ch); q = ch != '"'; continue
        if ch == '"': q = True
        elif ch in "([": depth += 1
        elif ch in ")]": depth -= 1
        elif ch == sep and depth == 0: out.append("".join(cur)); cur = []; continue
        cur.append(ch)
    out.append("".join(cur)); return out

def declarations(path):
    text = open(path).read()
    text = re.sub(r"COMMENT.*?COMMENT", " ", text, flags=re.S); text = re.sub(r"#[^#]*#", " ", text); text = re.sub(r"\{[^}]*\}", " ", text)
    items = []
    for m in re.finditer(r"PUB\s+(PROC|OP|LONG\s+(?:LONG\s+)?(?:REAL|COMPL))\s+(.*?);", text, flags=re.S):
        kind = "PROC" if m.group(1) == "PROC" else "OP" if m.group(1) == "OP" else "CONST"
        for it in split_top(m.group(2)):
            it = " ".join(it.split())
            if kind == "CONST":
                nm = it.split("=")[0].strip()
                if nm: items.append((kind, nm, [], " ".join(m.group(1).split())))
                continue
            h = re.match(r"(\S+)\s*=\s*(\((.*?)\))?\s*([^:]*?):", it)
            if not h: continue
            name, params, result = h.group(1), h.group(3), h.group(4).strip()
            modes, last = [], None
            for p in (split_top(params) if params else []):
                w = p.split()
                if len(w) >= 2: last = " ".join(w[:-1])
                modes.append(last)
            items.append((kind, name, modes, result))
    return items

def application(kind, name, modes):
    args = [MAKE[m] for m in modes]
    if kind == "CONST" or (kind == "PROC" and not args): return name
    if kind == "PROC": return "%s (%s)" % (name, ", ".join(args))
    return "(%s %s)" % (name, args[0]) if len(args) == 1 else "(%s %s %s)" % (args[0], name, args[1])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--standard", default="rt/prelude/standard.a68")
    ap.add_argument("--gnu-standard", default="rt/prelude/ga68compat.a68"); ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    cases, skipped = [], {}
    for source, gnu in ((a.standard, False), (a.gnu_standard, True)):
        for kind, name, modes, result in declarations(source):
            if not any(LONGISH.search(x or "") for x in modes + [result]): continue
            bad = [m for m in modes if m not in MAKE] + ([result] if result not in PRINTABLE else [])
            if bad: skipped[", ".join(sorted(set(str(b) for b in bad)))] = skipped.get(", ".join(sorted(set(str(b) for b in bad))), 0) + 1; continue
            cases.append((gnu, application(kind, name, modes), result == "VOID"))
    scratch = tempfile.mkdtemp(prefix="weblong-")
    def one(job):
        (gnu, app, void), opt, k = job
        d = os.path.join(scratch, "%d%s" % (k, "o" if opt else "")); os.makedirs(d)
        open(os.path.join(d, "prog.a68"), "w").write("BEGIN\n  %s\nEND\n" % (app if void else "print ((%s, new_line))" % app))
        flags = ["--standard", os.path.abspath(a.standard)] + (["--gnu", "--standard", os.path.abspath(a.gnu_standard)] if gnu else []) + (["--opt"] if opt else [])
        r = limited.run_limited([a.engine] + flags + ["prog.a68"], 120, cwd=d, env=dict(os.environ, TMPDIR=d))   # (run_limited gives the program no standard input)
        first = [x for x in (r.stderr or "").splitlines() if ": error " in x][:1]   # (a warning may come first: W-scope of a name yielded)
        ok = r.returncode == 70 and first and re.match(r"prog\.a68:2:\d+: error F-implementation: ", first[0]) and any(t in first[0] for t in REFUSALS)
        return None if ok else "%s%s: status %s, %s" % (app, " (--opt)" if opt else "", r.returncode, first[0] if first else "nothing on the standard error")
    jobs = [(c, opt, k) for k, c in enumerate(cases) for opt in (False, True)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as ex: bad = [x for x in ex.map(one, jobs) if x]
    shutil.rmtree(scratch, ignore_errors=True)
    for b in bad: print("NOT REFUSED " + b)
    print("weblong: %d applications of the prelude's LONG real and complex declarations, each with and without --opt: %d not refused as wanted; %d declarations not tried (%s)"
          % (len(cases), len(bad), sum(skipped.values()), "; ".join("%s: %d" % kv for kv in sorted(skipped.items()))))
    limited.report_flakes()
    sys.exit(1 if bad or not cases else 0)

if __name__ == "__main__": main()
