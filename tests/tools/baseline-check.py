#!/usr/bin/env python3
"""baseline-check.py [--floor N] [--level N=REGEX]... [--object FILE]... [--install MAKE --build BUILD] [--toolchain CC] [--self-test]

The instructions of the objects and programs of a build against the x86-64 levels (X170b, D105): every function holds
only instructions of the build's level (--floor: 0 for a baseline build, PA68_MARCH=x86-64; 2 for x86-64-v3, the
default), except a function whose name matches a --level rule, which may hold the instructions of that level and
below; the first rule a name matches decides, so a rule may also hold a function below the build's level.  The rules
name what chooses its form at run time (the runtime's vector kernels per level, the forms Rust's standard library
detects) and what must run on any processor (the start check, rt/c/pa68start.c, whose functions pa_start_... are held
to level 0 in every object and program that links it).  Read without an emulator: by the disassembly of each object
(objdump, with the bytes of every instruction), function by function; a program run on this machine says nothing of
an older processor.  With --install an installation is made from the build into a scratch directory (make install)
and every object and program in it is read too.  With --toolchain the functions of the C toolchain's own static
libraries (libgcc.a, libgcc_eh.a, libc_nonshared.a and the start files, as that compiler names them; the option may be
given for each compiler a build links with: cc, ga68) that a linked
program or shared library holds are counted apart and not judged: they are the system's, made for the system's level
(Ubuntu 26.04 builds them for x86-64-v3, as it builds its C library), and a baseline build made on a baseline system
links that system's.  What is ours (every object and archive the build makes, every function of a linked program that
is not the toolchain's) is judged.

Levels: 0 the baseline, 1 x86-64-v2, 2 x86-64-v3, 3 x86-64-v4, 4 an extension of no level.  An instruction is placed
by its encoding first: a VEX prefix (C4, C5) is level 2, an EVEX prefix (62: in 64-bit mode it begins nothing else) level
3, an XOP prefix (8F with a map of 8 or more) level 4; then by its mnemonic: the SSE3, SSSE3, SSE4.1, SSE4.2 forms,
POPCNT, CMPXCHG16B, LAHF and SAHF are level 1; LZCNT, MOVBE and BMI1, BMI2 level 2 (TZCNT is REP BSF to an older
processor, which gives the same result for every operand but zero, and the compilers emit it for the baseline only
where the operand is not zero: no finding); AMD's FMA4 and SSE4a, AES, PCLMULQDQ, SHA, ADX, RDRAND, RDSEED, AVX-VNNI,
VAES, GFNI and the AVX-512 extensions beyond F, BW, CD, DQ and VL are level 4, which no build has.

With --self-test the reader is first run on small objects compiled here (each level, the forms of AVX-512 on 256-bit
registers that hold no mask, the masks' own VEX forms, FMA4 and AES), each of which must be told rightly at both
floors; then on the objects given."""
import argparse, os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

LEVEL1 = set("""addsubpd addsubps haddpd haddps hsubpd hsubps lddqu movddup movshdup movsldup fisttp fisttps fisttpl fisttpll
pabsb pabsw pabsd palignr phaddw phaddd phaddsw phsubw phsubd phsubsw pmaddubsw pmulhrsw pshufb psignb psignw psignd
blendpd blendps blendvpd blendvps dppd dpps extractps insertps movntdqa mpsadbw packusdw pblendvb pblendw pcmpeqq pextrb
pextrd pextrq phminposuw pinsrb pinsrd pinsrq pmaxsb pmaxsd pmaxud pmaxuw pminsb pminsd pminud pminuw pmovsxbw pmovsxbd
pmovsxbq pmovsxwd pmovsxwq pmovsxdq pmovzxbw pmovzxbd pmovzxbq pmovzxwd pmovzxwq pmovzxdq pmuldq pmulld ptest roundpd
roundps roundsd roundss pcmpestri pcmpestrm pcmpistri pcmpistrm pcmpgtq crc32 crc32b crc32w crc32l crc32q popcnt cmpxchg16b
lahf sahf""".split())
LEVEL2 = set("""lzcnt movbe andn bextr blsi blsmsk blsr bzhi mulx pdep pext rorx sarx shlx shrx""".split())
LEVEL4 = set("""extrq insertq movntss movntsd aesenc aesenclast aesdec aesdeclast aesimc aeskeygenassist pclmulqdq pclmullqlqdq
pclmulhqlqdq pclmullqhqdq pclmulhqhqdq sha1rnds4 sha1nexte sha1msg1 sha1msg2 sha256rnds2 sha256msg1 sha256msg2 adcx adox
rdrand rdseed gf2p8affineqb gf2p8affineinvqb gf2p8mulb rdtscp prefetchw clwb rdpid clflushopt""".split())
# (the review of X170, F4) XGETBV and the XSAVE family need the system's word (OSXSAVE): x86-64-v3's; a function that tests
# the processor before it asks (--guard) may hold XGETBV and XSAVE at any level
GUARDED = set("""xgetbv xsave xsave64 xsaveopt xsaveopt64 xsavec xsavec64 xsaves xsaves64 xrstor xrstor64 xrstors xrstors64""".split())
# vector forms of no level: FMA4 (the fused forms without 132, 213 or 231), AVX-VNNI and AVX512-VNNI, IFMA, VBMI, VBMI2,
# BITALG, VPOPCNTDQ, BF16, FP16 (the forms on ph and sh), VAES, GFNI, VPCLMULQDQ, VP2INTERSECT, ER, PF, AMX
VECTOR4 = re.compile(r"^(vf(n?m(add|sub)|maddsub|msubadd)(ps|pd|ss|sd)$|vpdp[bw][su]{1,3}[sd]*$|vpmadd52|vpermb|vperm[it]2b|vpmultishiftqb"
                     r"|vsha512|vsm3|vsm4|vbcstne|vcvtne[eo]|vcvtneps2bf16|cmp[a-z]+xadd$|v4fn?madd|vp4dpwss"
                     r"|vp(compress|expand)[bw]|vpsh[lr]dv?[wdq]|vpopcnt|vpshufbitqmb|vdpbf16ps|vcvtne2?ps2bf16|vaes|vgf2p8"
                     r"|vpclmul|vp2intersect|vexp2|vrcp28|vrsqrt28|v(gather|scatter)pf"
                     r"|v(add|sub|mul|div|min|max|sqrt|rcp|rsqrt|getexp|getmant|reduce|rndscale|scalef|fpclass|cmp|f?c?mul|f?c?madd"
                     r"|fn?m(add|sub)(132|213|231)|fm(addsub|subadd)(132|213|231))(ph|sh|cph|csh)$|vcvt(u?w|u?dq|u?qq|pd)2ph|vcvtps2phx"
                     r"|vcvt\w*2u?w$|vcvtsh2|vcvt\w*2sh$|vmovsh$|vmovw$"
                     r"|t(dp|ileload|ilestore|ilezero|ilerelease)|ldtilecfg|sttilecfg)")
PREFIXES = {"26", "2e", "36", "3e", "64", "65", "66", "67", "f0", "f2", "f3"}

def level_of(mnemonic, operands, code):
    """the least level an instruction needs (code: its bytes in hexadecimal)"""
    m = mnemonic.rstrip(",")
    k = 0
    while k < len(code) and (code[k] in PREFIXES or re.fullmatch(r"4[0-9a-f]", code[k])): k += 1
    first = code[k] if k < len(code) else ""
    if re.search(r"%k[0-7]\b|%zmm|%[xy]mm(1[6-9]|2[0-9]|3[01])\b", operands) and not VECTOR4.match(m): return 3   # (VEX kmov too)
    if first in ("c4", "c5", "62"):
        if VECTOR4.match(m): return 4
        return 3 if first == "62" else 2
    if first == "8f" and k + 1 < len(code) and int(code[k + 1], 16) & 0x1f >= 8: return 4
    for base in (m, m[:-1] if m[-1:] in ("w", "l", "q") else m):   # (AT&T size suffixes: popcntq, lzcntl)
        if base in LEVEL4: return 4
        if base in LEVEL2 or base in GUARDED: return 2
        if base in LEVEL1: return 1
    # the maps 0F 38 and 0F 3A of the legacy encoding began with SSSE3 (pextrw to memory, 66 0F 3A 15, is SSE4.1's; the
    # review of X170, F4): every instruction there is x86-64-v2's at least
    if first == "0f" and k + 1 < len(code) and code[k + 1] in ("38", "3a"): return 1
    return 0

def functions(obj):
    """(name, [(mnemonic, operands, bytes)]) for every function of the object's text"""
    p = run_limited(["objdump", "-d", "--insn-width=16", "-M", "att", obj], 300)
    if p.returncode != 0: raise SystemExit(f"baseline-check: objdump {obj}: status {p.returncode}: {p.stderr[-400:]}")
    out, name = [], None
    for line in p.stdout.splitlines():
        m = re.match(r"^[0-9a-f]+ <([^>]+)>:$", line)
        if m: name = m.group(1); out.append((name, [])); continue
        parts = line.split("\t")
        if name is None or len(parts) < 3 or not re.match(r"^\s*[0-9a-f]+:$", parts[0]): continue
        insn = parts[2].split(None, 1)
        if not insn: continue
        mnemonic, operands = insn[0], insn[1] if len(insn) > 1 else ""
        while (mnemonic in ("rep", "repz", "repnz", "lock", "data16", "notrack", "bnd", "cs", "ds") or mnemonic.startswith("{")) and operands:
            more = operands.split(None, 1); mnemonic, operands = more[0], more[1] if len(more) > 1 else ""
        out[-1][1].append((mnemonic, operands, parts[1].split()))
    return out

def toolchain_functions(cc):
    """the names of the functions defined in the C toolchain's static libraries and start files"""
    names = set()
    for f in ("libgcc.a", "libgcc_eh.a", "libc_nonshared.a", "crt1.o", "Scrt1.o", "crti.o", "crtn.o", "crtbegin.o", "crtbeginS.o",
              "crtend.o", "crtendS.o"):
        r = subprocess.run(cc.split() + ["-print-file-name=" + f], capture_output=True, text=True)
        path = r.stdout.strip()
        if r.returncode != 0 or not os.path.isabs(path) or not os.path.exists(path): continue
        p = run_limited(["nm", "--defined-only", path], 120)
        for line in p.stdout.splitlines():
            w = line.split()
            if len(w) == 3 and w[1] in "TtWw": names.add(w[2])
    if not names: raise SystemExit(f"baseline-check: {cc} names no static library of its own")
    return names

def linked(obj):
    """a linked program or shared library (an ELF file that is no relocatable object), as against our objects and archives"""
    with open(obj, "rb") as h: head = h.read(18)
    return head[:4] == b"\x7fELF" and int.from_bytes(head[16:18], "little") in (2, 3)

GUARDS = []   # (--guard REGEX: the functions that test the processor with CPUID before they ask XGETBV or save the state)

# (the review of X170, F4) one function for each class of instruction the tables must tell, with the level it must be
# told: no level (4), x86-64-v3's (2: XGETBV and XSAVE, which the system's word OSXSAVE allows), x86-64-v2's (1), none (0)
CLASSES = [("legacy_gfni", "gf2p8affineqb $0, %xmm1, %xmm0", 4), ("legacy_gfni_mul", "gf2p8mulb %xmm1, %xmm0", 4),
           ("vnni_int8", "vpdpbssd %ymm2, %ymm1, %ymm0", 4), ("vnni_int16", "vpdpwsud %ymm2, %ymm1, %ymm0", 4),
           ("avx_vnni", "{vex} vpdpbusd %ymm2, %ymm1, %ymm0", 4), ("ifma_vex", "{vex} vpmadd52luq %ymm2, %ymm1, %ymm0", 4),
           ("sha512", "vsha512rnds2 %xmm2, %ymm1, %ymm0", 4), ("sm3", "vsm3msg1 %xmm2, %xmm1, %xmm0", 4),
           ("sm4", "vsm4key4 %xmm2, %xmm1, %xmm0", 4), ("ne_convert", "vbcstnebf162ps (%rdi), %ymm0", 4),
           ("cmpccxadd", "cmpbexadd %eax, %ecx, (%rdi)", 4), ("fmaps4", "v4fmaddps (%rdi), %zmm4, %zmm0", 4),
           ("rdtscp_fn", "rdtscp", 4), ("prefetchw_fn", "prefetchw (%rdi)", 4), ("clwb_fn", "clwb (%rdi)", 4),
           ("rdpid_fn", "rdpid %rax", 4), ("pextrw_mem", "pextrw $1, %xmm0, (%rdi)", 1), ("pextrw_reg", "pextrw $1, %xmm0, %eax", 0),
           ("xgetbv_fn", "xgetbv", 2), ("xsave_fn", "xsave (%rdi)", 2), ("tzcnt_fn", "tzcnt %rdi, %rax", 0)]
def classes_source():
    return "\t.text\n" + "".join(f"\t.globl {f}\n{f}:\n\t{insn}\n\tret\n" for f, insn, _ in CLASSES)

def check(obj, floor, rules, theirs=frozenset(), passed=None):
    """the findings: a function beyond the level it may have (the first rule its name matches, else the floor); in a
    linked file the functions of the toolchain's static libraries (theirs) are counted into passed and not judged"""
    bad = []
    skip = theirs if linked(obj) else frozenset()
    for name, insns in functions(obj):
        if name.split("@")[0] in skip:
            if passed is not None and max([level_of(m, o, c) for m, o, c in insns] or [0]) > floor: passed.add(name.split("@")[0])
            continue
        may = next((lvl for lvl, rx in rules if re.search(rx, name)), floor)
        guarded = any(re.search(rx, name) for rx in GUARDS)
        worst = max([(0 if guarded and m.rstrip(",") in GUARDED else level_of(m, o, c), m, o) for m, o, c in insns] or [(0, "", "")])
        if worst[0] > may: bad.append(f"{os.path.basename(obj)}: {name} holds `{worst[1]} {worst[2]}` (level {worst[0]}), and may have level {may}")
    return bad

def installed(make, build):
    """the objects and programs of an installation made from the build into a scratch directory, and the directory"""
    d = tempfile.mkdtemp(prefix="baseline-install-")
    p = run_limited([make, "-s", "O=" + build, "PREFIX=" + d, "install"], 1200)
    if p.returncode != 0: raise SystemExit(f"baseline-check: make install: status {p.returncode}: {(p.stdout + p.stderr)[-600:]}")
    found = []
    for root, _, files in os.walk(d):
        for f in sorted(files):
            path = os.path.join(root, f)
            with open(path, "rb") as h: head = h.read(8)
            if head[:4] == b"\x7fELF" or head == b"!<arch>\n": found.append(path)
    return found, d

SELF = r"""
#include <stddef.h>
#include <x86intrin.h>
double sum_base(const double *x, size_t n) { double s = 0; for (size_t i = 0; i < n; i++) s += x[i]; return s; }
__attribute__((target("avx2"))) void add_avx2(double *y, const double *x, size_t n) { for (size_t i = 0; i < n; i++) y[i] += x[i]; }
__attribute__((target("avx512f"))) void add_avx512(double *y, const double *x, size_t n) { for (size_t i = 0; i < n; i++) y[i] += x[i]; }
__attribute__((target("avx512f,avx512vl"))) __m256i tern_avx512vl(__m256i a, __m256i b, __m256i c) { return _mm256_ternarylogic_epi32(a, b, c, 0x96); }
__attribute__((target("fma4"))) __m128d macc_fma4(__m128d a, __m128d b, __m128d c) { return _mm_macc_sd(a, b, c); }
__attribute__((target("aes"))) __m128i round_aes(__m128i a, __m128i k) { return _mm_aesenc_si128(a, k); }
int pop_base(unsigned long x) { return __builtin_popcountl(x); }
void pa_start_probe(double *y, const double *x, size_t n) { for (size_t i = 0; i < n; i++) y[i] = x[i] * 2; }
void mask_ops(void) { __asm__ volatile ("kmovw %%edi, %%k1\n\tkandw %%k1, %%k1, %%k2" ::: "memory"); }   /* VEX forms of AVX-512's mask registers */
"""

def self_test(cc):
    d = tempfile.mkdtemp(prefix="baseline-")
    src = os.path.join(d, "t.c")
    open(src, "w").write(SELF)
    ok = True
    # every function of the probe named at its own level (in a unit for x86-64-v4 the function for AVX2 may use what
    # the unit has: it is named at 3 there); a case gives one of them a level too low, so that it alone can make the
    # finding (a case that another function's finding satisfies proves nothing)
    own = {"^pa_start_": 0, "_avx2$": 2, "_avx512$": 3, "_avx512vl$": 3, "^mask_": 3, "_fma4$": 4, "_aes$": 4}
    def named(**low):
        return [(low.get(k, lvl), rx) for (rx, lvl), k in zip(own.items(), ("start", "avx2", "avx512", "vl", "mask", "fma4", "aes"))]
    cases = [("-march=x86-64", 0, [], True, "a baseline object, the levels unnamed"),
             ("-march=x86-64", 0, named(), False, "a baseline object, the levels named"),
             ("-march=x86-64-v3", 0, named(), True, "an x86-64-v3 object in a baseline build"),
             ("-march=x86-64-v2", 0, named(), True, "an x86-64-v2 object in a baseline build"),
             ("-march=x86-64", 0, named(avx512=2), True, "AVX-512 allowed level 2 only"),
             ("-march=x86-64", 0, named(vl=2), True, "AVX-512 on 256-bit registers without a mask allowed level 2 only"),
             ("-march=x86-64", 0, named(mask=2), True, "AVX-512's masks, written in VEX, allowed level 2 only"),
             ("-march=x86-64", 0, named(fma4=3), True, "FMA4 allowed level 3 only"),
             ("-march=x86-64", 0, named(aes=3), True, "AES allowed level 3 only"),
             ("-march=x86-64-v3", 2, named(start=2), False, "an x86-64-v3 object in an x86-64-v3 build"),
             ("-march=x86-64-v3", 2, [], True, "an x86-64-v3 object in an x86-64-v3 build, the levels unnamed"),
             ("-march=x86-64-v3", 2, named(), True, "the start check compiled for x86-64-v3"),
             ("-march=x86-64", 2, named(), False, "a baseline object in an x86-64-v3 build"),
             ("-march=x86-64-v4", 3, named(start=3, avx2=3), False, "an x86-64-v4 object in an x86-64-v4 build"),
             ("-march=x86-64-v4", 3, named(start=3, avx2=3, fma4=3), True, "FMA4 allowed level 3 in an x86-64-v4 build"),
             ("-march=x86-64-v4", 3, named(avx2=3), True, "the start check compiled for x86-64-v4")]
    for march, floor, rules, want_bad, what in cases:
        obj = os.path.join(d, "t.o")
        r = subprocess.run(cc.split() + ["-O3", march, "-c", src, "-o", obj], capture_output=True, text=True)
        if r.returncode: print(f"baseline-check --self-test: cannot compile ({march}): {r.stderr[-300:]}"); return False
        bad = check(obj, floor, rules)
        told = bool(bad) == want_bad
        print(f"baseline-check --self-test: {what}: {'right' if told else 'WRONG'}" + (f" ({bad[0]})" if bad and not told else ""))
        ok = ok and told
    # every class of instruction told at its level, one function each; a function that tests the processor (--guard)
    # may hold XGETBV and XSAVE below their level, and no other function may
    asm = os.path.join(d, "classes.s"); open(asm, "w").write(classes_source()); cobj = os.path.join(d, "classes.o")
    r = subprocess.run(cc.split() + ["-c", asm, "-o", cobj], capture_output=True, text=True)
    if r.returncode: print(f"baseline-check --self-test: cannot assemble the classes: {r.stderr[-300:]}"); return False
    told = {name: max([level_of(m, o, c) for m, o, c in insns] or [0]) for name, insns in functions(cobj)}
    for f, insn, want in CLASSES:
        right = told.get(f) == want
        print(f"baseline-check --self-test: `{insn}`, level {want}: {'right' if right else 'WRONG (level %s)' % told.get(f)}")
        ok = ok and right
    GUARDS.append("^xgetbv_fn$")
    found = {b.split(": ")[1].split(" holds")[0] for b in check(cobj, 2, [])}
    GUARDS.pop()
    right = "xgetbv_fn" not in found and "xsave_fn" not in found and "legacy_gfni" in found
    GUARDS.append("^xgetbv_fn$"); found0 = {b.split(": ")[1].split(" holds")[0] for b in check(cobj, 0, [])}; GUARDS.pop()
    right = right and "xgetbv_fn" not in found0 and "xsave_fn" in found0 and "pextrw_mem" in found0 and "pextrw_reg" not in found0
    print(f"baseline-check --self-test: XGETBV in a function that tests the processor, XSAVE in one that does not: {'right' if right else 'WRONG'}")
    ok = ok and right
    # a linked program: what is ours is judged in it whatever --toolchain says; a function of the toolchain's own static
    # libraries is counted apart (here: libgcc's conversion of a 128-bit integer, which a system may build for any level)
    prog = os.path.join(d, "t")
    open(os.path.join(d, "m.c"), "w").write(
        "__attribute__((target(\"avx2\"))) double ours_avx2(double x) { return x * 3; }\n"
        "double __attribute__((noinline)) ours_base(__int128 v) { return (double) v; }\n"
        "int main(int argc, char **argv) { return (int) (ours_base(argc) + (argc > 5 ? ours_avx2(argc) : 0)); }\n")
    r = subprocess.run(cc.split() + ["-O1", "-march=x86-64", os.path.join(d, "m.c"), "-o", prog], capture_output=True, text=True)
    if r.returncode: print(f"baseline-check --self-test: cannot link: {r.stderr[-300:]}"); return False
    theirs, passed = toolchain_functions(cc), set()
    bad = check(prog, 0, [], theirs, passed)
    told = [b for b in bad if "ours_avx2" in b] != [] and all("ours_avx2" in b for b in bad) and "__floattidf" in theirs
    print(f"baseline-check --self-test: a linked program, the toolchain's functions apart: {'right' if told else 'WRONG'} ({len(bad)} findings, "
          f"{len(passed)} of the toolchain's beyond the level)")
    ok = ok and told
    shutil.rmtree(d, ignore_errors=True)
    return ok

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    ap.add_argument("--object", action="append", default=[]); ap.add_argument("--level", action="append", default=[], help="N=REGEX")
    ap.add_argument("--floor", type=int, default=2, help="the level of the build: 0 baseline, 2 x86-64-v3")
    ap.add_argument("--install", default=None, help="MAKE: an installation made with it from --build is read too")
    ap.add_argument("--build", default=None)
    ap.add_argument("--toolchain", action="append", default=[], help="CC: the functions of its static libraries in linked files are not judged")
    ap.add_argument("--self-test", action="store_true"); ap.add_argument("--cc", default="cc")
    ap.add_argument("--guard", action="append", default=[], help="REGEX: a function that tests the processor before it asks XGETBV or XSAVE")
    a = ap.parse_args()
    GUARDS.extend(a.guard)
    if a.self_test and not self_test(a.cc): return 1
    rules = []
    for spec in a.level:
        n, rx = spec.split("=", 1); rules.append((int(n), rx))
    objects, scratch = list(a.object), None
    if a.install:
        more, scratch = installed(a.install, a.build); objects += more
        if not more: print("BASELINE FAIL the installation holds no object and no program"); return 1
    bad, theirs, passed = [], set().union(*[toolchain_functions(cc) for cc in a.toolchain]), set()
    for obj in objects: bad += check(obj, a.floor, rules, theirs, passed)
    if scratch: shutil.rmtree(scratch, ignore_errors=True)
    for b in bad: print("BASELINE FAIL " + b)
    if passed:
        print(f"baseline: {len(passed)} functions of the C toolchain's static libraries beyond level {a.floor} are linked and not judged "
              f"(the system's: {', '.join(sorted(passed)[:8])}{', ...' if len(passed) > 8 else ''})")
    print(f"baseline: level {a.floor}, {len(objects)} objects and programs" + (" with an installation" if a.install else "") + f", {len(bad)} functions beyond their level")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
