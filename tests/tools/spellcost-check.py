#!/usr/bin/env python3
"""spellcost-check.py --build BUILD [--tree DIR]

What a mode costs where it is spelled, and what a refused program costs behind its error (X188).  A mode is spelled by
its parts for the dumps of the passes, for the diagnostics and for the names the native emitter writes; a mode built of
a mode twice over, 28 times (tests/run/fail_deflex_wide.a68), has 2 ** 28 parts, and its spelling took 4 GB a second
until a limit ended the tool, in the dumps of pa68coerce and pa68ir and in a diagnostic that names the mode (E-MODE-110
for `Nzb y := 1`, which took the compiler past 40 GB).  And behind an error of the front end the lowering went on with
what the error left: through a mode that is not well formed (E-MODE-2, through a flexible row) for 21 s and 8.7 GB until
an index ended the tool, and through the 2 ** 28 rows of that variable's declarer.  A spelling now has room for 2000
characters, and nothing is lowered behind an error of the front end.

The runs, each with 60 s and 2 GiB (tests/tools/limited.py) and its standard input /dev/null: the coercion dump of the
wide program (refused for a line of its own), the IR dump of the wide program without that line (a program the front
end takes: the IR's modes are spelled for every instruction), pa68run on the wide program with the variable, pa68run
on the mode that is not well formed, pa68run on a structure of 600 fields named in a diagnostic (one part, many parts
below it: every part pays for its room) and on rows of 32 dimensions 80 deep (a part of one part each: a part that
finds no room is not spelled, and a row pays for its commas).  Each must end with its status (3 where the program is refused, 0 for
the dump of the program taken), tell what it must tell, write at most a megabyte, and no diagnostic beyond two modes of
2000 characters (one for the structure) and the words around them.  The build before X188 fails all four runs
(each ends by its limit)."""
import argparse, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

WIDE_VARIABLE = ("  Nzb y := 1;\n", "  INT wrong = \"a\";\n")
NOT_WELL_FORMED = "BEGIN\n  MODE Ma = STRUCT (Ma fa, FLEX [1 : 0] Ma fb);\n  Ma x;\n  SKIP\nEND\n"
# a structure of 600 fields named in a diagnostic: one part with many parts below it, each of which has room
# rows of 32 dimensions, 80 deep, named in a diagnostic: parts of one part each, which no loop bounds, whose own words
# are long (a name of a name 700 deep would do it too, but the mode pass of the bootstrap stage holds 4 MB a level)
ROWS = "BEGIN\n  " + ("[" + "," * 31 + "] ") * 80 + "INT r = SKIP;\n  CHAR wrong = r;\n  SKIP\nEND\n"
FIELDS = "BEGIN\n  MODE Many = STRUCT (" + ", ".join("LONG LONG INT f%d" % k for k in range(600)) + ");\n  Many m;\n  INT wrong = m;\n  SKIP\nEND\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--tree", default=os.getcwd())
    a = ap.parse_args()
    s0 = os.path.join(os.path.abspath(a.build), "stage0"); tree = os.path.abspath(a.tree)
    wide = os.path.join(tree, "tests", "run", "fail_deflex_wide.a68")
    std = ["--standard", os.path.join(tree, "rt", "prelude", "standard.a68")]
    gnu = ["--gnu", "--standard", os.path.join(tree, "rt", "prelude", "ga68compat.a68")]
    bad = 0
    with tempfile.TemporaryDirectory(prefix="spellcost.") as tmp:
        text = open(wide).read()
        if text.count(WIDE_VARIABLE[1]) != 1: sys.exit("spellcost: the wide program has changed: " + wide)
        variable = os.path.join(tmp, "wide_variable.a68"); open(variable, "w").write(text.replace(WIDE_VARIABLE[1], WIDE_VARIABLE[0]))
        legal = os.path.join(tmp, "wide_legal.a68"); open(legal, "w").write(text.replace(WIDE_VARIABLE[1], ""))
        loop = os.path.join(tmp, "not_well_formed.a68"); open(loop, "w").write(NOT_WELL_FORMED)
        fields = os.path.join(tmp, "many_fields.a68"); open(fields, "w").write(FIELDS)
        rows = os.path.join(tmp, "deep_rows.a68"); open(rows, "w").write(ROWS)
        # (the last: how many modes of 2000 characters a line of the standard error may name)
        runs = [("the coercion dump of the wide mode", [os.path.join(s0, "pa68coerce")] + std + [wide], 3, "E-MODE-110", 2),
                ("the IR dump of the wide mode", [os.path.join(s0, "pa68ir")] + std + [legal], 0, "", 2),
                ("a diagnostic that names the wide mode", [os.path.join(s0, "pa68run")] + std + gnu + [variable], 3, "E-MODE-110", 2),
                ("the lowering behind a mode that is not well formed", [os.path.join(s0, "pa68run")] + std + gnu + [loop], 3, "E-MODE-2", 2),
                ("a diagnostic that names a structure of 600 fields", [os.path.join(s0, "pa68run")] + std + gnu + [fields], 3, "E-MODE-110", 1),
                ("a diagnostic that names rows 80 deep", [os.path.join(s0, "pa68run")] + std + gnu + [rows], 3, "E-MODE-110", 1)]
        for what, cmd, status, code, modes in runs:
            r = run_limited(cmd, 60, mem_gib=2, cwd=tmp)
            fails = []
            if r.returncode != status: fails.append(f"status {r.returncode}")
            if code not in r.stderr: fails.append(f"no {code}")
            if len(r.stdout) > 1 << 20: fails.append(f"{len(r.stdout)} bytes written")
            longest = max((len(l) for l in r.stderr.splitlines()), default=0)
            if longest > modes * 2000 + 400: fails.append(f"a diagnostic of {longest} characters")   # (the modes of 2000 and the words around them)
            if fails:
                bad += 1; print(f"SPELLCOST FAIL {what}: {', '.join(fails)}"); print("   " + "\n   ".join(r.stderr.strip().splitlines()[-3:]))
            else: print(f"spellcost: {what}: status {status}, {len(r.stdout)} bytes, the longest diagnostic {longest} characters")
    print(f"spellcost: {len(runs)} runs, {bad} beyond their bounds")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
