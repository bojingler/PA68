#!/usr/bin/env python3
"""Frames that are no activation reached by name (M3b): in the native text, a routine named by --by-name walks no link of
the static chain (no `movq (%r), %r` of one register into itself) and takes a frame's address by its symbol (`pa_gN`);
a routine named by --walks walks at least one link (to an activation) and also takes a frame by its symbol.  In the
C text the same routines (found by the position of their texts) have no `->link` or a `hdr.link` respectively, and
`(&gN)`.  The values a program prints cannot show this: a walk and a name reach the same frame.
A routine without a name is named by the position of its text, @LINE:COLUMN.
Usage: byname-check.py --native "PA68C --native [options]" --c "PA68C [options]" --by-name NAME,... --walks NAME,... FILE"""
import argparse, os, re, resource, sys, tempfile
from limited import run_limited

def roomy_stack():
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

def compiled(cmd, file, ext, d):
    out = os.path.join(d, "text" + ext)
    p = run_limited(cmd.split() + ["-o", out, file], 600, preexec_fn=roomy_stack)
    if p.returncode != 0 or not os.path.exists(out):
        print(f"byname: the compiler failed on {file} (status {p.returncode})\n{p.stderr[:400]}"); sys.exit(1)
    return open(out).read().split("\n")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--native", required=True); ap.add_argument("--c", required=True)
    ap.add_argument("--by-name", default=""); ap.add_argument("--walks", default=""); ap.add_argument("file")
    a = ap.parse_args()
    by_name = [x for x in a.by_name.split(",") if x]; walks = [x for x in a.walks.split(",") if x]
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        s = compiled(a.native, a.file, ".s", d); c = compiled(a.c, a.file, ".c", d)
    # native: "# routine N: routine NAME at FILE:LINE:COL" up to the end of the procedure; the position kept for the C text
    native, where = {}, {}
    for i, l in enumerate(s):
        m = re.match(r"# routine \d+: routine(?: (\w+))? at (\S+):(\d+):(\d+)", l.strip())
        if not m or m.group(2) != a.file: continue
        j = i + 1
        while j < len(s) and ".cfi_endproc" not in s[j] and not s[j].strip().startswith("# routine "): j += 1
        key = m.group(1) or f"@{m.group(3)}:{m.group(4)}"   # (a routine without a name by the position of its text)
        native[key] = s[i:j]; where[key] = f"{m.group(2)}:{m.group(3)}:{m.group(4)}"
    # C: "/* routine N: routine at FILE:LINE:COL */" before the function, the function up to its closing line "}"
    cfun = {}
    for i, l in enumerate(c):
        m = re.match(r"/\* routine \d+: routine at (\S+:\d+:\d+) \*/", l.strip())
        if not m: continue
        j = i + 1
        while j < len(c) and c[j] != "}": j += 1
        cfun[m.group(1)] = c[i:j]
    def walks_in(text): return sum(1 for t in text if re.match(r"\s*movq \((%r\w+)\), \1$", t))
    def names_in(text): return sum(1 for t in text if re.search(r"\bpa_g\d+(\(%rip\)|@GOTPCREL)", t))
    for name, want_walk in [(n, False) for n in by_name] + [(n, True) for n in walks]:
        if name not in native: print(f"FAIL {name}: no routine of that name in the native text"); bad += 1; continue
        w, n = walks_in(native[name]), names_in(native[name])
        ok = (w > 0) == want_walk and n > 0
        print(f"{'PASS' if ok else 'FAIL'} {name} native: {w} links walked, {n} frames by name")
        bad += 0 if ok else 1
        body = cfun.get(where[name])
        if body is None: print(f"FAIL {name}: no function at {where[name]} in the C text"); bad += 1; continue
        cw = sum(t.count("hdr.link") + t.count("->link") for t in body if "fp->hdr.link = link" not in t)
        cn = sum(len(re.findall(r"\(&g\d+\)", t)) for t in body)
        ok = (cw > 0) == want_walk and cn > 0
        print(f"{'PASS' if ok else 'FAIL'} {name} C: {cw} links walked, {cn} frames by name")
        bad += 0 if ok else 1
    sys.exit(1 if bad else 0)

main()
