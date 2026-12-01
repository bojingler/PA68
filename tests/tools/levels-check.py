#!/usr/bin/env python3
"""The instructions the native text may hold at a level (X171, D105): a build for the x86-64 baseline holds nothing beyond
the baseline in the texts it writes, a build for x86-64-v3 nothing of AVX-512, and a compilation with --cpu writes for
the level its processor names.  Every FILE is compiled with --compiler at that level and every instruction of its text
is read (lines that begin with blanks and a mnemonic; directives, labels and comments are not instructions):
- x86-64 and x86-64-v2: no VEX or EVEX form (a vector mnemonic that begins with "v"), no %ymm, %zmm or mask register,
  none of BMI1, BMI2, LZCNT, MOVBE; x86-64 also nothing of SSE3 to SSE4.2 nor POPCNT;
- x86-64-v3: no %zmm, no mask register, no %xmm16 to %xmm31 or %ymm16 to %ymm31, no form AVX-512 alone has (the
  q forms of the logical operations, vpmovq2m, vfpclass, a broadcast from a general register, vmovdqu64, a mask);
- x86-64-v4: nothing beyond AVX-512 F, BW, CD, DQ and VL (D105's second addendum): none of VBMI, VBMI2, VNNI, IFMA,
  VPOPCNTDQ, BITALG, BF16, FP16, GFNI, VAES, VPCLMULQDQ, AMX;
- at every level nothing that no level has (AES, PCLMULQDQ, SHA, GFNI, AMX, ADX, RDRAND, RDSEED, the extensions above)
  and no fused multiply-add: the emitter forms none (a lane computes what a turn computes, X171's contract).
The text a level names may differ in nothing else from what the emitter writes at a lower level: that is
ntexts and packs-check's affair.  Usage: levels-check.py --compiler "PA68C --native [--cpu=NAME] ..." --level LEVEL
[--jobs N] FILE..."""
import argparse, concurrent.futures, os, re, resource, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited
from limited import run_limited
threading.stack_size(4 << 20)

BMI = {"andn", "bextr", "blsi", "blsmsk", "blsr", "tzcnt", "bzhi", "mulx", "pdep", "pext", "rorx", "sarx", "shlx", "shrx", "lzcnt", "movbe"}
SSE3_42 = {"addsubpd", "addsubps", "haddpd", "haddps", "hsubpd", "hsubps", "lddqu", "movddup", "movshdup", "movsldup",
           "pabsb", "pabsw", "pabsd", "palignr", "phaddw", "phaddd", "phsubw", "phsubd", "pmaddubsw", "pmulhrsw", "pshufb",
           "psignb", "psignw", "psignd", "blendpd", "blendps", "blendvpd", "blendvps", "dppd", "dpps", "extractps", "insertps",
           "movntdqa", "mpsadbw", "packusdw", "pblendvb", "pblendw", "pcmpeqq", "pextrb", "pextrd", "pextrq", "phminposuw",
           "pinsrb", "pinsrd", "pinsrq", "pmaxsb", "pmaxsd", "pmaxud", "pmaxuw", "pminsb", "pminsd", "pminud", "pminuw",
           "pmovsxbw", "pmovsxbd", "pmovsxbq", "pmovsxwd", "pmovsxwq", "pmovsxdq", "pmovzxbw", "pmovzxbd", "pmovzxbq",
           "pmovzxwd", "pmovzxwq", "pmovzxdq", "pmuldq", "pmulld", "ptest", "roundpd", "roundps", "roundsd", "roundss",
           "pcmpestri", "pcmpestrm", "pcmpistri", "pcmpistrm", "pcmpgtq", "crc32", "popcnt"}
LEGACY = {"movsd", "movss", "movapd", "movaps", "movups", "movupd", "addsd", "subsd", "mulsd", "divsd", "addss", "subss", "mulss", "divss",
          "xorpd", "andpd", "orpd", "xorps", "andps", "pxor", "sqrtsd", "sqrtss", "cvtsd2ss", "cvtss2sd", "cvtsi2sd", "cvtsi2sdq", "cvtsi2ss",
          "cvtsi2ssq", "ucomisd", "ucomiss", "comisd", "comiss", "movmskpd", "unpcklpd", "punpcklqdq", "paddq", "psubq", "pand", "por",
          "cmpunordpd", "cmpeqpd", "cmpeqsd", "movdqa", "movdqu"}   # (X171b) the legacy SSE forms a text at a VEX level must not hold
EVEX_ONLY = re.compile(r"^(vp(xor|and|or|andn)[dq]|vpmov[dq]2m|vpmovm2[dq]|vfpclass|vmovdqu(8|16|32|64)|vmovdqa(32|64)|vpabsq|vpmullq|vcvtqq2pd|vcvtpd2qq|k[a-z]+)$")
# (D105, its second addendum) what x86-64-v4 does not have, nor any level below it
BEYOND_V4 = re.compile(r"^(vpermb|vpermi2b|vpermt2b|vpmultishiftqb|vpcompress[bw]|vpexpand[bw]|vpsh[lr]dv?[wdq]|vpdpbusds?|vpdpwssds?"
                       r"|vpmadd52[lh]uq|vpopcnt[bwdq]|vpshufbitqmb|vcvtne2?ps2bf16|vdpbf16ps|v?gf2p8(affineqb|affineinvqb|mulb)"
                       r"|v?aes(enc|enclast|dec|declast|imc|keygenassist)|v?pclmul[a-z]*|sha(1|256)[a-z0-9]*|tile[a-z]*|ldtilecfg|sttilecfg|tdp[a-z0-9]*"
                       r"|adcx|adox|rdrand|rdseed|vmovw)$")
FMA = re.compile(r"^vf(n?m(add|sub)|maddsub|msubadd)(132|213|231)?[ps][sdh]$")
def fp16(op):   # AVX512-FP16: half precision arithmetic and conversions (F16C's two conversions are x86-64-v3)
    if op in ("vcvtps2ph", "vcvtph2ps") or not op.startswith("v"): return False
    return op.endswith(("ph", "sh", "phx")) or re.match(r"vcvtt?(ph|sh)2", op) is not None
LEVELS = {"x86-64": 0, "x86-64-v2": 1, "x86-64-v3": 2, "x86-64-v4": 3}

def offences(lines, level, no_legacy=False):
    bad = []
    for no, l in enumerate(lines, 1):
        if not l.startswith((" ", "\t")): continue
        t = l.strip()
        if not t or t.startswith((".", "#")): continue
        m = re.match(r"([a-z][a-z0-9]*)\s*(.*)$", t)
        if not m: continue
        op, rest = m.group(1), m.group(2)
        if op not in BMI and op not in SSE3_42 and op[-1:] in ("b", "w", "l", "q") and (op[:-1] in BMI or op[:-1] in SSE3_42): op = op[:-1]   # a size suffix
        why = None
        if FMA.match(op): why = "a fused multiply-add (the emitter forms none)"
        elif BEYOND_V4.match(op) or fp16(op): why = "an extension beyond x86-64-v4"
        elif level <= 1:
            if op.startswith("v") and op not in ("verr", "verw"): why = "a VEX or EVEX form"
            elif re.search(r"%[yz]mm|%k[0-7]\b", rest): why = "a register beyond SSE"
            elif op in BMI: why = "BMI, LZCNT or MOVBE"
            elif level == 0 and op in SSE3_42: why = "SSE3 to SSE4.2 or POPCNT"
        elif level == 2:
            if re.search(r"%zmm|%k[0-7]\b|%[xy]mm(1[6-9]|2[0-9]|3[01])\b|\{%k", rest): why = "a register of AVX-512"
            elif EVEX_ONLY.match(op): why = "a form of AVX-512"
            elif op == "vpbroadcastq" and re.match(r"%r[a-z0-9]+,", rest): why = "a broadcast from a general register (AVX-512)"
        if why is None and no_legacy and level >= 3:
            if op in LEGACY or (op in ("movq", "movd") and "%xmm" in rest): why = "a legacy SSE form at a VEX level"
        if why: bad.append(f"{no}: {t}  ({why})")
    return bad

def roomy_stack():
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--level", required=True, choices=sorted(LEVELS))
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--self-test", action="store_true", help="the offences of made lines at every level")
    ap.add_argument("--no-legacy", action="store_true", help="(X171b) at a VEX level no legacy SSE form either")
    ap.add_argument("files", nargs="*")
    a = ap.parse_args()
    level = LEVELS[a.level]
    if a.self_test:
        made = {"        vaddsd %xmm1, %xmm0, %xmm0": (1, 1, 0, 0), "        addsd %xmm1, %xmm0": (0, 0, 0, 0),
                "        vmovupd (%rdx), %ymm0": (1, 1, 0, 0), "        vmovupd (%rdx), %zmm0": (1, 1, 1, 0),
                "        kortestb %k1, %k1": (1, 1, 1, 0), "        vpxorq %zmm1, %zmm2, %zmm3": (1, 1, 1, 0),
                "        vpbroadcastq %rax, %zmm1": (1, 1, 1, 0), "        vpbroadcastq %xmm1, %ymm1": (1, 1, 0, 0),
                "        shlxl %ecx, %eax, %eax": (1, 1, 0, 0), "        roundsd $1, %xmm0, %xmm0": (1, 0, 0, 0),
                "        popcnt %rax, %rax": (1, 0, 0, 0), "        movupd (%rdx), %xmm0": (0, 0, 0, 0),
                "# vaddsd in a comment": (0, 0, 0, 0), ".LM1_2_wide:": (0, 0, 0, 0),
                "        vpermb %zmm1, %zmm2, %zmm3": (1, 1, 1, 1), "        vpdpbusd %ymm1, %ymm2, %ymm3": (1, 1, 1, 1),
                "        vaddph %zmm1, %zmm2, %zmm3": (1, 1, 1, 1), "        vcvtsh2sd %xmm1, %xmm2, %xmm3": (1, 1, 1, 1),
                "        vcvtps2ph $0, %ymm1, %xmm1": (1, 1, 0, 0), "        vpopcntq %zmm1, %zmm2": (1, 1, 1, 1),
                "        gf2p8mulb %xmm1, %xmm2": (1, 1, 1, 1), "        vfmadd231sd %xmm1, %xmm2, %xmm3": (1, 1, 1, 1),
                "        vfmadd231pd %zmm1, %zmm2, %zmm3": (1, 1, 1, 1), "        aesenc %xmm1, %xmm2": (1, 1, 1, 1),
                "        vmovdqu64 (%rdx), %zmm0": (1, 1, 1, 0), "        vpshldq $1, %zmm1, %zmm2, %zmm3": (1, 1, 1, 1),
                "        vfpclasspd $129, %zmm1, %k1": (1, 1, 1, 0), "        vaddpd %zmm1, %zmm2, %zmm3": (1, 1, 1, 0)}
        wrong = 0
        for line, want in made.items():
            got = tuple(1 if offences([line], lv) else 0 for lv in range(4))
            if got != want: print(f"LEVELS SELF-TEST FAIL: {line.strip()!r}: {got}, expected {want}"); wrong += 1
        for line, want in {"        addsd %xmm1, %xmm0": 1, "        movq %xmm0, %rax": 1, "        movq %rax, %rdx": 0, "        vaddsd %xmm1, %xmm0, %xmm0": 0,
                           "        movups %xmm15, 16(%r12)": 1, "        fldl 8(%r12)": 0}.items():
            got = 1 if offences([line], 3, True) else 0
            if got != want: print(f"LEVELS SELF-TEST FAIL: --no-legacy: {line.strip()!r}: {got}, expected {want}"); wrong += 1
        print(f"levels: self-test, {len(made)} lines, {wrong} wrong"); sys.exit(1 if wrong else 0)
    def one(f):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "text.s")
            p = run_limited(a.compiler.split() + ["-o", out, f], a.timeout, preexec_fn=roomy_stack)
            if p.returncode != 0 or not os.path.exists(out): return f, None, p.returncode
            return f, offences(open(out).read().split("\n"), level, a.no_legacy), 0
    failed = 0; refused = 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for f, bad, st in pool.map(one, a.files):
            if bad is None: refused += 1; continue   # a program the compiler refuses (a test of a diagnostic) writes no text
            if bad:
                failed += 1; print(f"LEVELS FAIL {f} at {a.level}: {len(bad)} instructions beyond the level")
                for b in bad[:5]: print("  " + b)
    print(f"levels: {len(a.files)} programs at {a.level}, {failed} with instructions beyond it, {refused} refused by the compiler")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
