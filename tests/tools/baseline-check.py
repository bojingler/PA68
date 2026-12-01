#!/usr/bin/env python3
"""baseline-check.py --object FILE [--level NAME=REGEX]... [--self-test]

The instructions of a runtime object against the x86-64 levels (X170): every function of the object holds only
instructions of the x86-64 baseline (SSE2), except a function whose name matches the pattern given for a level,
which may hold the instructions of that level and below.  A runtime object that must run on any x86-64 processor (the
platform record, which says what the processor is; the kernels' dispatcher and their baseline forms) is read so, and
read without an emulator: by the disassembly of the object (objdump), function by function.  The system's C compiler
defaults to -march=x86-64-v3 here, so an object compiled without -march=x86-64 shows at once.

What lies beyond each level is recognised by its mnemonics and registers: a VEX or EVEX form (a mnemonic that begins
with v, a ymm, zmm or mask register) is level 2 at the least, a zmm or mask register or an EVEX-only form level 3;
the SSE3, SSSE3, SSE4.1, SSE4.2 forms and POPCNT, CMPXCHG16B and LAHF/SAHF are level 1; LZCNT, TZCNT, MOVBE, BMI1
and BMI2 are level 2.  Levels: 0 baseline, 1 x86-64-v2, 2 x86-64-v3, 3 x86-64-v4.

With --self-test the reader is first run on small objects compiled here with and without a level, each of which must
be told rightly; then on the object given."""
import argparse, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

LEVEL1 = set("""addsubpd addsubps haddpd haddps hsubpd hsubps lddqu movddup movshdup movsldup fisttp fisttps fisttpl fisttpll
pabsb pabsw pabsd palignr phaddw phaddd phaddsw phsubw phsubd phsubsw pmaddubsw pmulhrsw pshufb psignb psignw psignd
blendpd blendps blendvpd blendvps dppd dpps extractps insertps movntdqa mpsadbw packusdw pblendvb pblendw pcmpeqq pextrb
pextrd pextrq phminposuw pinsrb pinsrd pinsrq pmaxsb pmaxsd pmaxud pmaxuw pminsb pminsd pminud pminuw pmovsxbw pmovsxbd
pmovsxbq pmovsxwd pmovsxwq pmovsxdq pmovzxbw pmovzxbd pmovzxbq pmovzxwd pmovzxwq pmovzxdq pmuldq pmulld ptest roundpd
roundps roundsd roundss pcmpestri pcmpestrm pcmpistri pcmpistrm pcmpgtq crc32 crc32b crc32w crc32l crc32q popcnt cmpxchg16b
lahf sahf""".split())
LEVEL2 = set("""lzcnt tzcnt movbe andn bextr blsi blsmsk blsr bzhi mulx pdep pext rorx sarx shlx shrx""".split())

def level_of(mnemonic, operands):
    """the least level an instruction needs"""
    m = mnemonic.rstrip(",")
    for suffix in ("", "w", "l", "q"):   # (AT&T size suffixes: popcntq, lzcntl)
        base = m[:-1] if suffix and m.endswith(suffix) else m
        if base in LEVEL2: return 2
        if base in LEVEL1: return 1
    if re.search(r"%zmm|%k[0-7]\b|\{%k", operands): return 3
    if m.startswith("v") or "%ymm" in operands: return 2
    return 0

def functions(obj):
    """(name, [(mnemonic, operands)]) for every function of the object's text"""
    p = run_limited(["objdump", "-d", "--no-show-raw-insn", "-M", "att", obj], 120)
    if p.returncode != 0: raise SystemExit(f"baseline-check: objdump {obj}: status {p.returncode}: {p.stderr[-400:]}")
    out, name = [], None
    for line in p.stdout.splitlines():
        m = re.match(r"^[0-9a-f]+ <([^>]+)>:$", line)
        if m: name = m.group(1); out.append((name, [])); continue
        m = re.match(r"^\s+[0-9a-f]+:\s+(\S+)\s*(.*)$", line)
        if m and name is not None: out[-1][1].append((m.group(1), m.group(2)))
    return out

def check(obj, allowed):
    """the findings: a function beyond the level it may have"""
    bad = []
    for name, insns in functions(obj):
        may = max([lvl for lvl, rx in allowed if re.search(rx, name)] or [0])
        worst = max([(level_of(m, o), m, o) for m, o in insns] or [(0, "", "")])
        if worst[0] > may: bad.append(f"{os.path.basename(obj)}: {name} holds `{worst[1]} {worst[2]}` (level {worst[0]}), and may have level {may}")
    return bad

def self_test(cc):
    d = tempfile.mkdtemp(prefix="baseline-")
    src = os.path.join(d, "t.c")
    open(src, "w").write("""
#include <stddef.h>
double sum_base(const double *x, size_t n) { double s = 0; for (size_t i = 0; i < n; i++) s += x[i]; return s; }
__attribute__((target("avx2"))) void add_avx2(double *y, const double *x, size_t n) { for (size_t i = 0; i < n; i++) y[i] += x[i]; }
__attribute__((target("avx512f"))) void add_avx512(double *y, const double *x, size_t n) { for (size_t i = 0; i < n; i++) y[i] += x[i]; }
int pop_base(unsigned long x) { return __builtin_popcountl(x); }
""")
    ok = True
    cases = [("-march=x86-64", [], True, "a baseline object with its levels unnamed"),
             ("-march=x86-64", [(2, "_avx2$"), (3, "_avx512$")], False, "a baseline object, the levels named"),
             ("-march=x86-64-v3", [(2, "_avx2$"), (3, "_avx512$")], True, "an object compiled for x86-64-v3"),
             ("-march=x86-64-v2", [(2, "_avx2$"), (3, "_avx512$")], True, "an object compiled for x86-64-v2"),
             ("-march=x86-64", [(2, "_avx512$|_avx2$")], True, "AVX-512 allowed only level 2")]
    for march, allowed, want_bad, what in cases:
        obj = os.path.join(d, "t.o")
        r = subprocess.run(cc.split() + ["-O3", march, "-c", src, "-o", obj], capture_output=True, text=True)
        if r.returncode: print(f"baseline-check --self-test: cannot compile ({march}): {r.stderr[-300:]}"); return False
        bad = check(obj, allowed)
        told = bool(bad) == want_bad
        print(f"baseline-check --self-test: {what}: {'right' if told else 'WRONG'}" + (f" ({bad[0]})" if bad and not told else ""))
        ok = ok and told
    return ok

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    ap.add_argument("--object", action="append", default=[]); ap.add_argument("--level", action="append", default=[], help="N=REGEX")
    ap.add_argument("--self-test", action="store_true"); ap.add_argument("--cc", default="cc")
    a = ap.parse_args()
    if a.self_test and not self_test(a.cc): return 1
    allowed = []
    for spec in a.level:
        n, rx = spec.split("=", 1); allowed.append((int(n), rx))
    bad = []
    for obj in a.object: bad += check(obj, allowed)
    for b in bad: print("BASELINE FAIL " + b)
    print(f"baseline: {len(a.object)} objects, {len(bad)} functions beyond their level")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
