#!/usr/bin/env python3
"""What a runtime core holds and elaborates: the compiler's rule on small cores, and on the core itself (X96).

`pa68c --runtime` writes the C text of a runtime core: the last file is the module of the core, whose routines
declared under an identifier are exported (pa68rt_<identifier>), the files before it are its units.  The text
holds and elaborates what the exported routines need (src/backend/cgen.a68, the liveness): a unit is needed when
a needed routine is declared in it or loads from its frame, a needed unit is elaborated whole and in its place,
and of another unit only the head of its frame stays, for the static chain.  The text says which units are
elaborated (`/* pa68 core: elaborated: ...; not elaborated: ... */`) and why.

A case (DIR/NAME.case) names the units, the module of the core, the line expected, calls of exported routines
(integers to an integer) and what they yield; with `fails:` the last call fails and the failure names that
place (the positions a core's text knows are those of what it holds, and no others: no row of its table is of a
unit that is not elaborated).  For every case the core is compiled, its line compared, and its
initialisation read: a call for every unit that is elaborated, the head's link for every other, in the order of
the units.  The C text is compiled, linked with a driver and the runtime (the test core's initialisation under
another name beside the real core's), and the calls must yield what the case says: that shows the elaboration,
its order and the static chain through heads.  Then the same with the optimiser (--opt), which puts routines in
place and makes routine values where they are called: the units elaborated are then those of the case or fewer
(a routine put in place is not loaded from its unit), and the calls yield the same.

That a wrong "not needed" cannot go unnoticed rests on the C compiler: in a copy of the first case's text the frame
of a unit that is elaborated is cut down to its head, and the compiler must refuse the text (a routine reads a
slot of a frame that is not there).

With --core the text of the real core is read: its line is the one expected (--units), every unit that is not
elaborated has a head and no more, and no routine of such a unit is in the text.

Usage: core-check.py --compiler "PA68C --standard STANDARD" --cc "CC FLAGS" --rt DIR --include DIR [--core RTCORE.C --units LINE] DIR"""
import argparse, glob, os, re, sys, tempfile
import limited
from limited import run_limited

def read_case(path):
    case = {"name": os.path.basename(path)[:-5]}
    for raw in open(path):
        if raw.startswith("#") or not raw.strip(): continue
        key, _, value = raw.partition(":"); case[key.strip()] = value.strip()
    for key in ("units", "core", "line", "calls", "prints"):   # (and `fails`, where the last call does)
        if key not in case: sys.exit("core-check: %s lacks `%s:`" % (path, key))
    return case

def units_of(text):
    """the unit routines of a core's text in their order: (number, title, elaborated), the module of the core last"""
    out = []
    for m in re.finditer(r"^/\* routine (\d+): (?:module (\w+)|program)", text, re.M): out.append([m.group(1), m.group(2) or "", True])
    return out

def read_core(text):
    """the line, the frames that are heads, the steps of the initialisation; None with a reason when the text has not the form"""
    m = re.search(r"^/\* pa68 core: (.*) \*/$", text, re.M)
    if not m: return None, "no line `pa68 core:`"
    heads = re.findall(r"^static pa_frame g(\d+);$", text, re.M); frames = re.findall(r"^static struct f\d+ g(\d+);$", text, re.M)
    i = re.search(r"^void pa68rt_init\(void\) \{\n(.*?)^\}$", text, re.M | re.S)
    if not i: return None, "no initialisation"
    steps = []
    for line in i.group(1).splitlines():
        line = line.strip()
        if line.startswith("pa68_gc_root_range("): steps.append(("root", re.match(r"pa68_gc_root_range\(&g(\d+), sizeof g\d+\);", line).group(1)))
        elif re.match(r"r\d+\(", line): steps.append(("call", re.match(r"r(\d+)\((NULL|\(pa_frame \*\)&g(\d+))\);", line).group(1, 3)))
        elif re.match(r"g\d+\.link = ", line): steps.append(("head", re.match(r"g(\d+)\.link = (NULL|\(pa_frame \*\)&g(\d+));", line).group(1, 3)))
        else: return None, "a step of the initialisation that is not known: " + line
    return {"line": m.group(1), "heads": heads, "frames": frames, "steps": steps}, None

def shape_faults(text, core):
    """what the text's own parts say against each other; a list of complaints"""
    bad = []
    order = [s[1][0] for s in core["steps"] if s[0] in ("call", "head")]
    if sorted(order, key=int) != order: bad.append("the units are not initialised in their order: %s" % order)
    if sorted(order, key=int) != sorted(core["heads"] + core["frames"], key=int): bad.append("the initialisation does not go through every frame: %s against %s" % (order, core["heads"] + core["frames"]))
    before = None
    for kind, (unit, link) in [s for s in core["steps"] if s[0] != "root"]:
        if link != before: bad.append("the frame of unit %s is linked to %s where the unit before it is %s" % (unit, link, before))
        before = unit
        if kind == "call" and unit not in core["frames"]: bad.append("unit %s is elaborated and has no frame" % unit)
        if kind == "head" and unit not in core["heads"]: bad.append("unit %s is not elaborated and has more than a head" % unit)
    called = sorted(s[1][0] for s in core["steps"] if s[0] == "call"); roots = sorted(s[1] for s in core["steps"] if s[0] == "root")
    if called != roots: bad.append("the frames that are roots of the collector (%s) are not those of the units elaborated (%s)" % (roots, called))
    for unit in core["heads"]:
        if re.search(r"\bstruct f%s\b" % unit, text): bad.append("the frame of unit %s, which is not elaborated, is described" % unit)
        if re.search(r"^static [^\n;]*\br%s\(pa_frame \*link" % unit, text, re.M): bad.append("the routine of unit %s, which is not elaborated, is in the text" % unit)
    return bad

def titles(text, core):
    """the titles of the units by the comments of the routines the text holds, for the line: elaborated ones only"""
    return [m.group(2) for m in re.finditer(r"^/\* routine (\d+): module (\w+)", text, re.M)]

DRIVER = """#define PA_PROGRAM 1
#include "pa68rt.h"
#include <stdio.h>
static const char *pa_pos(int64_t node) { (void)node; return "core-check"; }
extern void pa68rt_init(void); extern void pa68rt_coretestinit(void);
%s
int main(void) {
  pa_init(); pa_pos_hook = pa_pos; pa68rt_init(); pa68rt_coretestinit();
%s
  return 0;
}
"""

def run_case(a, case, tmp, bad, opt=False):
    name = case["name"] + (".opt" if opt else "")
    def fail(what): bad.append("CORE FAIL %s: %s" % (name, what))
    text_path = os.path.join(tmp, name + ".c"); cmd = a.compiler.split() + (["--opt"] if opt else [])
    for u in case["units"].split(): cmd += ["--prelude", os.path.join(a.dir, u)]
    r = run_limited(cmd + ["--runtime", "-o", text_path, os.path.join(a.dir, case["core"])], 600)
    if r.returncode != 0 or not os.path.exists(text_path): fail("the core is not compiled (status %s) %s" % (r.returncode, r.stderr[:300])); return None
    text = open(text_path).read(); core, why = read_core(text)
    if core is None: fail(why); return None
    def elaborated(line): return line.split(";")[0].replace("elaborated:", "").split()
    if not opt and core["line"] != case["line"]: fail("the text says `%s`, expected is `%s`" % (core["line"], case["line"]))
    if opt and not (set(elaborated(core["line"])) <= set(elaborated(case["line"])) and ("exports nothing" in core["line"]) == ("exports nothing" in case["line"])):
        fail("with the optimiser the text says `%s`, which is more than `%s`" % (core["line"], case["line"]))
    for b in shape_faults(text, core): fail(b)
    named = set(titles(text, core)); said = elaborated(core["line"])
    for t in said:
        if t not in named: fail("%s is said to be elaborated and its routine is not in the text" % t)
    # the text compiles, and the calls yield what the case says
    obj = os.path.join(tmp, name + ".o")
    r = run_limited(a.cc.split() + ["-Dpa68rt_init=pa68rt_coretestinit", "-c", text_path, "-o", obj], 600)
    if r.returncode != 0: fail("the C compiler refuses the text: %s" % r.stderr[:400]); return text_path
    calls = case["calls"].split(); decl = []; body = []
    for c in calls:
        m = re.match(r"(\w+)\((-?\d+)\)$", c)
        if not m: fail("a call that is not NAME(INTEGER): " + c); return text_path
        d = "extern pa_int pa68rt_%s(pa_int);" % m.group(1)
        if d not in decl: decl.append(d)
        body.append('  printf("%%lld\\n", (long long)pa68rt_%s(%s));' % m.groups())
    exports = re.findall(r"^[^\n/]* pa68rt_(\w+)\([^\n]*\) \{ ", text, re.M)
    if sorted(exports) != sorted(set(re.match(r"\w+", c).group(0) for c in calls)): fail("the text exports %s, the case calls %s" % (exports, case["calls"]))
    drv = os.path.join(tmp, name + ".driver.c"); exe = os.path.join(tmp, name + ".exe")
    with open(drv, "w") as f: f.write(DRIVER % ("\n".join(decl), "\n".join(body)))
    r = run_limited(a.cc.split() + ["-I", a.include, drv, obj, os.path.join(a.rt, "libpa68rt.a"), os.path.join(a.rt, "libpa68sys.a"), "-lm", "-lpthread", "-ldl", "-o", exe], 600)
    if r.returncode != 0: fail("the driver is not linked: %s" % r.stderr[:400]); return text_path
    r = run_limited([exe], 60, cwd=tmp)
    if "fails" in case:
        if r.returncode in (0, "timeout", "memory") or r.stdout.split() != case["prints"].split() or case["fails"] not in r.stderr or "error F-" not in r.stderr:
            fail("the calls %s yield `%s` and end with status %s saying `%s`; expected is `%s` and a failure at %s" % (case["calls"], " ".join(r.stdout.split()), r.returncode, r.stderr.strip()[:200], case["prints"], case["fails"]))
    elif r.returncode != 0 or r.stdout.split() != case["prints"].split(): fail("the calls %s yield `%s` (status %s), expected is `%s` %s" % (case["calls"], " ".join(r.stdout.split()), r.returncode, case["prints"], r.stderr[:200]))
    # the positions the text knows: of every unit that is elaborated some, of another none
    names = re.search(r"pa_unit_name\[\] = \{([^\n]*)\};", text); rows = set(int(u) for u in re.findall(r"^  \{ \d+, (\d+), \d+, \d+ \},$", text, re.M))
    files = [f.strip().strip('"') for f in names.group(1).split(",")] if names else []
    held = set(os.path.basename(files[u]) for u in rows if 0 < u < len(files)); given = case["units"].split()
    not_said = core["line"].split("not elaborated:")[1].split(";")[0].split()
    if len([t for t in said + not_said if t != "STANDARD"]) != len(given): fail("the line names %d units beside the standard prelude, the case gives %d" % (len(said + not_said) - 1, len(given)))
    for u in given:
        mod = re.search(r"^MODULE (\w+)", open(os.path.join(a.dir, u)).read(), re.M).group(1)
        if mod in said and u not in held: fail("the text knows no position of %s, which is elaborated" % u)
        if not opt and mod in not_said and u in held: fail("the text knows positions of %s, which is not elaborated" % u)   # (a routine put in place brings its positions along)
    if not opt and "STANDARD" in not_said and re.search(r"^static const pa_char str\d+\[\]", text, re.M): fail("the text holds denotations of texts, and nothing it holds has one")
    if (not opt or "STANDARD" not in not_said) and ("STANDARD" in not_said) == ("standard.a68" in held): fail("the positions of the standard prelude: %s in the text, and the line says `%s`" % ("some" if "standard.a68" in held else "none", core["line"]))
    return text_path

def refused(a, text_path, tmp, bad):
    """a frame that a routine of the text reads, cut down to its head: the C compiler must refuse the text"""
    text = open(text_path).read(); core, _ = read_core(text)
    readers = [u for u in core["frames"] if re.search(r"\(\(struct f%s \*\)fp->hdr\.link|\(&g%s\)" % (u, u), text)]   # (M3b: a static frame by its name)
    if not readers: bad.append("CORE FAIL the refusal: no routine of %s reads the frame of another unit" % os.path.basename(text_path)); return
    u = readers[0]
    cut = re.sub(r"^struct f%s \{[^\n]*\};\n" % u, "", text, count=1, flags=re.M)
    cut = cut.replace("static struct f%s g%s;" % (u, u), "static pa_frame g%s;" % u)
    cut = re.sub(r"^(static [^\n;]*\br%s\(pa_frame \*link[^\n]*\) \{\n)(.*?)(^\}\n)" % u, r"\1\3", cut, count=1, flags=re.M | re.S)   # (its own routine goes with it)
    cut = cut.replace("  pa68_gc_root_range(&g%s, sizeof g%s);\n" % (u, u), "")
    if cut == text or "struct f%s {" % u in cut: bad.append("CORE FAIL the refusal: the frame of unit %s could not be cut" % u); return
    path = os.path.join(tmp, "cut.c"); open(path, "w").write(cut)
    r = run_limited(a.cc.split() + ["-c", path, "-o", os.path.join(tmp, "cut.o")], 600)
    if r.returncode == 0: bad.append("CORE FAIL the refusal: the C compiler takes a text whose routines read a frame that is only a head (unit %s)" % u)
    elif "f%s" % u not in r.stderr and "g%s" % u not in r.stderr: bad.append("CORE FAIL the refusal: the C compiler refuses the cut text for another reason: %s" % r.stderr[:300])

def real_core(a, bad):
    text = open(a.core).read(); core, why = read_core(text)
    if core is None: bad.append("CORE FAIL %s: %s" % (a.core, why)); return
    if core["line"] != a.units: bad.append("CORE FAIL %s: the text says `%s`, expected is `%s`" % (a.core, core["line"], a.units))
    for b in shape_faults(text, core): bad.append("CORE FAIL %s: %s" % (a.core, b))
    want_heads = len(a.units.split("not elaborated:")[1].split(";")[0].split())
    if len(core["heads"]) != want_heads: bad.append("CORE FAIL %s: %d frames are heads, %d units are not elaborated" % (a.core, len(core["heads"]), want_heads))
    named = set(titles(text, core))
    for t in a.units.split(";")[0].replace("elaborated:", "").split():
        if t not in named: bad.append("CORE FAIL %s: %s is said to be elaborated and its routine is not in the text" % (a.core, t))
    for t in a.units.split("not elaborated:")[1].split(";")[0].split():
        if t in named: bad.append("CORE FAIL %s: %s is said not to be elaborated and its routine is in the text" % (a.core, t))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--cc", required=True); ap.add_argument("--rt", required=True); ap.add_argument("--include", required=True)
    ap.add_argument("--core"); ap.add_argument("--units"); ap.add_argument("--keep"); ap.add_argument("dir")
    a = ap.parse_args(); bad = []
    cases = [read_case(p) for p in sorted(glob.glob(os.path.join(a.dir, "*.case")))]
    if len(cases) < 7: sys.exit("core-check: %d cases in %s" % (len(cases), a.dir))
    with tempfile.TemporaryDirectory(prefix="core-check-") as scratch:
        tmp = a.keep or scratch; os.makedirs(tmp, exist_ok=True); first = None
        for case in cases:
            path = run_case(a, case, tmp, bad)
            if case["name"] == "reads": first = path
            run_case(a, case, tmp, bad, True)
        if first: refused(a, first, tmp, bad)
        else: bad.append("CORE FAIL the refusal: no text of the case `reads`")
    if a.core: real_core(a, bad)
    for b in bad: print(b)
    print("core: %d small cores compiled, read, linked and called, each with the optimiser too%s; a text with a frame cut to its head refused; %d failures" % (len(cases), ("; the core %s read" % a.core) if a.core else "", len(bad)))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
