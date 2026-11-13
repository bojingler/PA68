#!/usr/bin/env python3
"""The modules CHARS and TEXTS on every code point, against the Unicode Character Database and against another
implementation of it.

tests/tools/chardump.a68 writes what the modules say of every code point: the classes as ranges, the simple and the
full case mappings, three sets that show the condition Final_Sigma from outside, and the white space of `words`.
1. The tables as they stand in rt/lib (their version is named in chartables.a68): the dump is compared with what
   this tool derives from the files of that version in the prerequisite cache (ucd/VERSION), by a reading of its
   own and, where the database gives a derivation, from the primary properties (Alphabetic from the general
   categories and Other_Alphabetic of PropList.txt, not from DerivedCoreProperties.txt, which the generator reads).
2. The generator: when the cache has the files of the version this Python's `unicodedata` is of, the tables are
   generated for that version into a scratch directory, the dump is taken with them (a module in the working
   directory is found first), and compared with Python: the general categories, Lowercase and Uppercase, the full
   case mappings of every character (`str.upper`, `str.lower`) and the final sigma.
A cache without the files is no failure: the check says what it could not do.
Usage: chars-check.py --engine "COMMAND ..." --prereq DIR [--tree DIR] [--timeout S]"""
import argparse, os, re, shutil, subprocess, sys, tempfile, unicodedata
import limited
from limited import run_limited

TOP = 0x110000
has_char = lambda c: not 0xD800 <= c <= 0xDFFF   # (a surrogate code has no character in PA/68: manifest 3.1; the dump leaves them out)

def ranges_of(member):
    out = []; start = None
    for c in range(TOP + 1):
        inside = c < TOP and member(c)
        if inside and start is None: start = c
        elif not inside and start is not None: out += [start, c - 1]; start = None
    return out

def parse_dump(text):
    """the dump as (version, sets: name -> list of ranges, maps: name -> {code point: [code points]})"""
    version = None; sets = {}; maps = {"to_upper": {}, "to_lower": {}, "upper": {}, "lower": {}}
    for line in text.splitlines():
        head, _, rest = line.partition(":")
        nums = [int(x) for x in rest.split()] if head != "version" else []
        if head == "version": version = rest.strip()
        elif head in ("to_upper", "to_lower"):
            for i in range(0, len(nums), 2): maps[head][nums[i]] = [nums[i + 1]]
        elif head.startswith("upper ") or head.startswith("lower "):
            kind, cp = head.split(); maps[kind][int(cp)] = nums
        else: sets[head] = nums
    return version, sets, maps

def dump(engine, tree, cwd, timeout):
    p = run_limited(engine + [os.path.join(tree, "tests/tools/chardump.a68")], timeout, cwd=cwd, env=dict(os.environ, PA68_WORKERS="1"))
    if p.returncode != 0: return None, f"the dump ended with status {p.returncode}: {p.stderr.strip()[:300]}"
    return parse_dump(p.stdout), None

# ---- the database, read here (not by the generator's routines) ----
def database(ucd):
    cat = ["Cn"] * TOP; up = {}; lo = {}; first = None
    with open(os.path.join(ucd, "UnicodeData.txt"), encoding="utf-8") as f:
        for line in f:
            fields = line.split(";")
            cp = int(fields[0], 16)
            if fields[1].endswith("First>"): first = cp
            elif fields[1].endswith("Last>"):
                for c in range(first, cp + 1): cat[c] = fields[2]
            else:
                cat[cp] = fields[2]
                if fields[12]: up[cp] = int(fields[12], 16)
                if fields[13]: lo[cp] = int(fields[13], 16)
    def props(name, wanted):
        got = {w: set() for w in wanted}
        with open(os.path.join(ucd, name), encoding="utf-8") as f:
            for line in f:
                m = re.match(r"([0-9A-F]+)(?:\.\.([0-9A-F]+))?\s*;\s*(\w+)", line)
                if m and m.group(3) in got: got[m.group(3)].update(range(int(m.group(1), 16), int(m.group(2) or m.group(1), 16) + 1))
        return got
    listed = props("PropList.txt", ("White_Space", "Hex_Digit", "Other_Alphabetic", "Other_Lowercase", "Other_Uppercase"))
    derived = props("DerivedCoreProperties.txt", ("Case_Ignorable",))
    full_up = {}; full_lo = {}
    with open(os.path.join(ucd, "SpecialCasing.txt"), encoding="utf-8") as f:
        for line in f:
            body = line.split("#")[0]
            fields = [x.strip() for x in body.split(";")]
            if len(fields) >= 5 and not fields[4]:   # (no condition)
                cp = int(fields[0], 16)
                full_lo[cp] = [int(x, 16) for x in fields[1].split()]; full_up[cp] = [int(x, 16) for x in fields[3].split()]
    return cat, up, lo, listed, derived, full_up, full_lo

def expected_from_database(ucd):
    cat, up, lo, listed, derived, full_up, full_lo = database(ucd)
    space = listed["White_Space"]
    lower = lambda c: cat[c] == "Ll" or c in listed["Other_Lowercase"]
    upper = lambda c: cat[c] == "Lu" or c in listed["Other_Uppercase"]
    alpha = lambda c: lower(c) or upper(c) or cat[c] in ("Lt", "Lm", "Lo", "Nl") or c in listed["Other_Alphabetic"]
    digit = lambda c: cat[c] == "Nd"
    blank = lambda c: cat[c] == "Zs" or c == 9
    cntrl = lambda c: cat[c] == "Cc"
    graph = lambda c: c not in space and cat[c] not in ("Cc", "Cs", "Cn")
    cased = lambda c: lower(c) or upper(c) or cat[c] == "Lt"
    ignorable = lambda c: c in derived["Case_Ignorable"]
    sets = {
        "alpha": alpha, "lower": lower, "upper": upper, "digit": digit, "alnum": lambda c: alpha(c) or digit(c),
        "space": lambda c: c in space, "blank": blank, "punct": lambda c: cat[c][0] == "P", "cntrl": cntrl, "graph": graph,
        "print": lambda c: (graph(c) or blank(c)) and not cntrl(c), "xdigit": lambda c: digit(c) or c in listed["Hex_Digit"],
        "words": lambda c: c in space,
        "sigma after a and x": lambda c: ignorable(c) or cased(c),
        "sigma before x and b": lambda c: not ignorable(c) and not cased(c),
        "sigma before x": lambda c: ignorable(c) or not cased(c),
    }
    maps = {"to_upper": {c: [u] for c, u in up.items() if u != c}, "to_lower": {c: [l] for c, l in lo.items() if l != c}, "upper": {}, "lower": {}}
    for c in range(TOP):
        u = full_up.get(c, [up.get(c, c)]); l = full_lo.get(c, [lo.get(c, c)])
        if c == 0x3A3: l = [0x3C3]   # (alone, the capital sigma ends no word)
        if u != [c]: maps["upper"][c] = u
        if l != [c]: maps["lower"][c] = l
    return {name: ranges_of(lambda c, member=member: has_char(c) and member(c)) for name, member in sets.items()}, maps

def expected_from_python(ucd):
    """what this Python says, for the classes it has: the others come from the database's own files"""
    cat = [unicodedata.category(chr(c)) for c in range(TOP)]
    space = set()
    with open(os.path.join(ucd, "PropList.txt"), encoding="utf-8") as f:
        for line in f:
            m = re.match(r"([0-9A-F]+)(?:\.\.([0-9A-F]+))?\s*;\s*White_Space", line)
            if m: space.update(range(int(m.group(1), 16), int(m.group(2) or m.group(1), 16) + 1))
    sigma, final = "Σ", "ς"
    sets = {
        "lower": lambda c: chr(c).islower(), "upper": lambda c: chr(c).isupper(), "digit": lambda c: cat[c] == "Nd",
        "blank": lambda c: cat[c] == "Zs" or c == 9, "punct": lambda c: cat[c][0] == "P", "cntrl": lambda c: cat[c] == "Cc",
        "graph": lambda c: c not in space and cat[c] not in ("Cc", "Cs", "Cn"),
        "sigma after a and x": lambda c: ("a" + chr(c) + sigma).lower()[-1] == final,
        "sigma before x and b": lambda c: ("a" + sigma + chr(c) + "b").lower()[1] == final,
        "sigma before x": lambda c: ("a" + sigma + chr(c)).lower()[1] == final,
    }
    maps = {"upper": {}, "lower": {}}
    for c in range(TOP):
        u = [ord(x) for x in chr(c).upper()]; l = [ord(x) for x in chr(c).lower()]
        if u != [c]: maps["upper"][c] = u
        if l != [c]: maps["lower"][c] = l
    return {name: ranges_of(lambda c, member=member: has_char(c) and member(c)) for name, member in sets.items()}, maps

def compare(what, got_sets, got_maps, want_sets, want_maps):
    bad = 0
    for name, want in want_sets.items():
        got = got_sets.get(name)
        if got != want:
            bad += 1
            g = {c for i in range(0, len(got or []), 2) for c in range(got[i], got[i + 1] + 1)}
            w = {c for i in range(0, len(want), 2) for c in range(want[i], want[i + 1] + 1)}
            only_g = sorted(g - w)[:5]; only_w = sorted(w - g)[:5]
            print(f"CHARS FAIL {what}: the class {name}: {len(g - w)} code points too many (first {['%04X' % c for c in only_g]}), {len(w - g)} missing (first {['%04X' % c for c in only_w]})")
    for name, want in want_maps.items():
        got = got_maps.get(name, {})
        if got != want:
            bad += 1
            diff = sorted(c for c in set(got) | set(want) if got.get(c) != want.get(c))
            c = diff[0]
            print(f"CHARS FAIL {what}: the mapping {name}: {len(diff)} code points differ, the first {c:04X}: {got.get(c)} for {want.get(c)}")
    return bad

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True, help="the command that runs a program (its file is appended)")
    ap.add_argument("--prereq", required=True, help="the prerequisite cache (ucd/VERSION holds the files of a version)")
    ap.add_argument("--tree", default=".")
    ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()
    tree = os.path.abspath(a.tree); engine = [os.path.abspath(w) if os.path.exists(w) else w for w in a.engine.split()]
    m = re.search(r'tables_version = "([0-9.]+)"', open(os.path.join(tree, "rt/lib/chartables.a68")).read())
    if not m: sys.exit("chars-check: no version in rt/lib/chartables.a68")
    version = m.group(1); bad = 0; done = []
    # 1: the tables as they stand
    ucd = os.path.join(a.prereq, "ucd", version)
    if not os.path.isdir(ucd): print(f"chars: the cache has no Unicode Character Database {version} ({ucd}): the tables of rt/lib are not compared with it")
    else:
        got, err = dump(engine, tree, tree, a.timeout)
        if err: print(f"CHARS FAIL {err}"); bad += 1
        else:
            dumped, sets, maps = got
            if dumped != version: print(f"CHARS FAIL the modules say version {dumped}, the tables {version}"); bad += 1
            want_sets, want_maps = expected_from_database(ucd)
            bad += compare(f"against the database {version}", sets, maps, want_sets, want_maps)
            done.append(f"the tables of version {version} against the database ({len(want_sets)} classes and sets, {sum(len(v) for v in want_maps.values())} mappings)")
    # 2: the generator, at this Python's version
    pyver = unicodedata.unidata_version; ucd = os.path.join(a.prereq, "ucd", pyver)
    if not os.path.isdir(ucd): print(f"chars: the cache has no Unicode Character Database {pyver}, the version of this Python: the generator is not compared with Python")
    else:
        work = tempfile.mkdtemp(prefix="pa68chars.")
        try:
            g = subprocess.run([sys.executable, os.path.join(tree, "rt/lib/gen_chartables.py"), "--ucd", ucd, "--out", os.path.join(work, "chartables.a68")], capture_output=True, text=True)
            if g.returncode != 0: print(f"CHARS FAIL the generator on version {pyver}: {g.stderr.strip()[:300]}"); bad += 1
            else:
                got, err = dump(engine, tree, work, a.timeout)
                if err: print(f"CHARS FAIL {err}"); bad += 1
                else:
                    dumped, sets, maps = got
                    if dumped != pyver: print(f"CHARS FAIL the dump with the tables of {pyver} says version {dumped}: the generated module was not the one found"); bad += 1
                    else:
                        want_sets, want_maps = expected_from_python(ucd)
                        bad += compare(f"against Python (Unicode {pyver})", sets, maps, want_sets, want_maps)
                        done.append(f"the generator at version {pyver} against Python ({len(want_sets)} classes and sets, {sum(len(v) for v in want_maps.values())} mappings)")
        finally: shutil.rmtree(work, ignore_errors=True)
    for line in done: print("chars: " + line)
    print(f"chars: {len(done)} of 2 comparisons made, {bad} failures")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
