#!/usr/bin/env python3
"""wrongcc.py: the C compiler of the loops' OpenCL C texts (PA68_SIM_CC) that makes a device which does one thing wrongly, PA68_WRONG_CC=WORD (tests/tools/wrongdev-check.py):

  fused64, fused32   a product and the sum or difference it goes into are rounded once, whatever FP_CONTRACT says
  tiny64, tiny32     operands below the normal range count as zeros of their signs, in comparisons too
  over, mod          a quotient, a remainder of 64 bits goes by way of binary64 beyond 2 ** 53
  round64, round32   ROUND is ENTIER (x + 0.5)
  shift              the distance of a shift counts modulo 64
  high               the high word of a product of 128 bits lacks what the low words carry
  less               of two numbers of 128 bits the high words alone are compared
  quotient64, quotient32   a quotient by way of the divisor's reciprocal
  narrow, narrow_integer   a REAL, an INT is cut off to SHORT REAL, not rounded
  character          a character's code is compared with its sign

A word that finds nothing to change in any text of a run would say nothing: the number of changes goes to the file PA68_WRONG_LOG."""
import os, re, subprocess, sys
# no memory watch: pa68devices starts this as its C compiler, and the check that runs pa68devices (wrongdev-check.py, limited.py) measures every program below it with it

word, src = os.environ.get("PA68_WRONG_CC", ""), sys.argv[-1]
with open(src) as f: s = f.read()
changed = 0
HEAD = """static float wr_f(float x) { return fabsf(x) < 0x1p-126f ? copysignf(0.0f, x) : x; }
static double wr_d(double x) { return fabs(x) < 0x1p-1022 ? copysign(0.0, x) : x; }
static float wr_cut(double x) { float f = (float)x; return fabs((double)f) > fabs(x) ? nextafterf(f, 0.0f) : f; }
static float wr_cuti(long x) { float f = (float)x; return (f > 0 && (f >= 0x1p63f || (long)f > x)) || (f < 0 && (long)f < x) ? nextafterf(f, 0.0f) : f; }
"""


def sub(pattern, by):
    global s, changed
    s, n = re.subn(pattern, by, s, flags=re.M); changed += n


kinds = {m.group(2): m.group(1) for m in re.finditer(r"^  (float|double|long|int|ulong|uint|uchar|pa_wide) (v\w+);$", s, re.M)}
single = word.endswith("32"); flag, kind, zero = ("pa_rf", "float", "wr_f") if single else ("pa_rd", "double", "wr_d")
if word in ("fused64", "fused32"):
    fma = "fmaf" if single else "fma"
    made = {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(r"^  (v\w+) = %s\(\((v\w+) \* (v\w+)\), &pa_bad\);$" % flag, s, re.M)}

    def fused(m):
        global changed
        to, a, op, b = m.groups(); minus = "-" if op == "-" else ""
        if a in made: p, q, r = made[a][0], made[a][1], minus + b
        elif b in made: p, q, r = minus + made[b][0], made[b][1], a
        else: return m.group(0)
        changed += 1; return "  %s = %s(%s(%s, %s, %s), &pa_bad);" % (to, flag, fma, p, q, r)
    s = re.sub(r"^  (v\w+) = %s\(\((v\w+) ([+-]) (v\w+)\), &pa_bad\);$" % flag, fused, s, flags=re.M)
elif word in ("tiny64", "tiny32"):
    sub(r"%s\(\((v\w+) ([-+*/]) (v\w+)\), &pa_bad\)" % flag, r"%s((%s(\1) \2 %s(\3)), &pa_bad)" % (flag, zero, zero))

    def compared(m):
        global changed
        a, op, b = m.groups()
        if kinds.get(a) != kind or kinds.get(b) != kind: return m.group(0)
        changed += 1; return "(uchar)(%s(%s) %s %s(%s))" % (zero, a, op, zero, b)
    s = re.sub(r"\(uchar\)\((v\w+) (==|!=|<=|>=|<|>) (v\w+)\)", compared, s)
elif word == "over": sub(r"return a / b; \}", "return a > 1L << 53 || a < -(1L << 53) ? (long)((double)a / (double)b) : a / b; }")
elif word == "mod": sub(r"  long r = a % b;", "  long r = a > 1L << 53 || a < -(1L << 53) ? a - (long)((double)a / (double)b) * b : a % b;")
elif word == "round64": sub(r"double f = trunc\(x \+ copysign\(0x1\.fffffffffffffp-2, x\)\);", "double f = floor(x + 0.5);")
elif word == "round32": sub(r"float f = trunc\(x \+ copysign\(0x1\.fffffep-2f, x\)\);", "float f = floor(x + 0.5f);")
elif word == "shift": sub(r"return n >= 64L \|\| n <= -64L \? 0UL : n >= 0L \? b << n : b >> \(-n\);", "return n >= 0L ? b << (n & 63) : b >> (-n & 63);")
elif word == "high": sub(r"hi = mul_hi\(a\.lo, b\.lo\) \+ a\.lo \* b\.hi \+ a\.hi \* b\.lo;", "hi = a.lo * b.hi + a.hi * b.lo;")
elif word == "less": sub(r"as_long\(a\.hi\) < as_long\(b\.hi\) \|\| \(a\.hi == b\.hi && a\.lo < b\.lo\)", "as_long(a.hi) < as_long(b.hi)")
elif word in ("quotient64", "quotient32"): sub(r"%s\(\((v\w+) / (v\w+)\), &pa_bad\)" % flag, r"%s((\1 * (1.0%s / \2)), &pa_bad)" % (flag, "f" if single else ""))
elif word in ("narrow", "narrow_integer"):
    def cut(m):
        global changed
        if (kinds.get(m.group(1)) == "double") != (word == "narrow"): return m.group(0)
        changed += 1; return "%s(%s)" % ("wr_cut" if word == "narrow" else "wr_cuti", m.group(1))
    s = re.sub(r"\(float\)(v\w+)(?=, &pa_bad)" if word == "narrow" else r"convert_float_rte\((v\w+)\)", cut, s)
elif word == "character":
    def signed(m):
        global changed
        a, op, b = m.groups()
        if kinds.get(a) != "uint": return m.group(0)
        changed += 1; return "(uchar)((int)(%s << 11) %s (int)(%s << 11))" % (a, op, b)
    s = re.sub(r"\(uchar\)\((v\w+) (<=|>=|<|>) (v\w+)\)", signed, s)
elif word: sys.exit("wrongcc: no such word: " + word)
if changed: s = s.replace("typedef unsigned char uchar;", "#include <math.h>\ntypedef unsigned char uchar;", 1).replace("#define __kernel\n", HEAD + "#define __kernel\n", 1)
with open(src, "w") as f: f.write(s)
if word and os.environ.get("PA68_WRONG_LOG"):
    with open(os.environ["PA68_WRONG_LOG"], "a") as f: f.write("%d\n" % changed)
sys.exit(subprocess.run(["cc", *sys.argv[1:]]).returncode)
