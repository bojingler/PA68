#!/usr/bin/env python3
"""nanrule-check.py --compiler CMD

(X212) What no output shows of the rule of the NaN (spec/manifest.md 9): a real to an integral power is a product by
product.  Where a NaN can be seen (a program without the real check) its steps keep the rule (pa_rpow_rule, pa_lrpow_rule
through C; pa_x_rpow_rule, pa_x_lrpow_rule natively); under the check a NaN result fails whatever its bits, and the steps
are C's own operators (pa_rpow, pa_lrpow; pa_x_rpow, pa_x_lrpow), which the build before X212 took: the rule's steps cost
programs with the default checks up to 1.5 times (the review of X212).  Both forms give the same values where the result
is a number, so only the texts tell: a program with REAL ** INT and LONG REAL ** INT is compiled with CMD through C and
natively, with the default checks and with --check=no-real, and the calls are counted (the definitions in the C text's copy
of the runtime's header are not calls)."""
import argparse, os, re, sys, tempfile
from limited import run_limited

PROGRAM = 'BEGIN REAL x := 1.5; LONG REAL y := LONG 1.5; INT n := 3; print ((x ** n, y ** n, x ** -n, new_line)) END\n'
NAMES = ("rpow", "lrpow", "rpow_rule", "lrpow_rule")


def c_calls(text):
    """the calls of each power helper in a C text: every occurrence but the definition's"""
    out = {}
    for n in NAMES:
        uses = len(re.findall(r'\bpa_%s\(' % n, text))
        defs = len(re.findall(r'^static inline pa_l?real pa_%s\(' % n, text, re.M))
        out[n] = uses - defs
    return out


def native_calls(text):
    return {n: len(re.findall(r'^\s+call pa_x_%s\s*$' % n, text, re.M)) for n in NAMES}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--compiler", required=True); a = ap.parse_args()
    bad = []
    with tempfile.TemporaryDirectory(prefix="nanrule-") as d:
        src = os.path.join(d, "pow.a68")
        with open(src, "w") as f: f.write(PROGRAM)
        for native in (False, True):
            for checks in ([], ["--check=no-real"]):
                out = os.path.join(d, "pow%d%d.%s" % (native, len(checks), "s" if native else "c"))
                p = run_limited(a.compiler.split() + (["--native"] if native else []) + checks + ["-o", out, src], 600)
                if p.returncode != 0 or not os.path.exists(out):
                    print("NANRULE FAIL the compiler failed (status %s): %s" % (p.returncode, p.stderr[-300:])); sys.exit(1)
                text = open(out).read()
                calls = native_calls(text) if native else c_calls(text)
                where = "%s, %s" % ("natively" if native else "through C", "--check=no-real" if checks else "the default checks")
                want = ("rpow_rule", "lrpow_rule") if checks else ("rpow", "lrpow")
                for n in NAMES:
                    if n in want and calls[n] == 0: bad.append("%s: no call of %s" % (where, n))
                    if n not in want and calls[n] != 0: bad.append("%s: %d calls of %s" % (where, calls[n], n))
    for b in bad: print("NANRULE FAIL", b)
    print("nanrule-check: %s" % ("FAIL" if bad else "the powers' steps by the check set, through C and natively"))
    sys.exit(1 if bad else 0)


main()
