#!/usr/bin/env python3
"""opscan.py [--floor N] [--level N=REGEX]... [--guard REGEX]... [--self-test] FILE...: a second reader of the instructions of objects and programs, by
opcode bytes and not by mnemonics (baseline-check.py reads mnemonics for the legacy encodings).  Levels: 0 baseline,
1 x86-64-v2, 2 x86-64-v3, 3 x86-64-v4, 4 no level.  Legacy encodings: the maps 0F 38 and 0F 3A began with SSSE3, so
every instruction there is level 1 at least (MOVBE 2; ADX, AES, SHA, GFNI, PCLMULQDQ 4); in map 0F the SSE3 forms,
POPCNT, LZCNT, CMPXCHG16B, LAHF/SAHF, XGETBV and the XSAVE family (XSAVE is x86-64-v3's), RDTSCP, PREFETCHW, RDRAND,
RDSEED, SSE4a, 3DNow!, CLFLUSHOPT, CLWB.  VEX 2, EVEX 3, XOP 4; within VEX, what the mnemonic says is no level
(AVX-VNNI and its INT8/INT16 forms, SHA512, SM3, SM4, AVX-IFMA, AVX-NE-CONVERT, VAES, VPCLMULQDQ, GFNI) is 4.
Prints, for every function beyond what it may have, the instruction and its bytes; a summary at the end; the status is
1 where a function is beyond its level.  --guard REGEX names a function that tests the processor with CPUID before it
asks XGETBV or saves the state (the start check, the platform record's decision, Rust's detection): there XGETBV and the
XSAVE family count for nothing.  --self-test assembles one function for each class first and must tell each at its level.
(The review of X170 wrote it as its judge of baseline-check.py, F4; it runs beside it in make check-level.)
no memory watch: it starts objdump and the C compiler's assembler on the build's own objects alone, which end with
their input, and no program of the build."""
import re, subprocess, sys
PFX = {"26", "2e", "36", "3e", "64", "65", "66", "67", "f0", "f2", "f3"}
VEX4 = re.compile(r"^(\{vex\}\s*)?(v(pdp(bu|ws|bs|bss|bsu|buu|wsu|wus|wuu)|pmadd52|sha512|sm3|sm4|aes|pclmul|gf2p8|cvtneps2bf16|bcstnebf162ps|bcstnesh2ps|cvtnee|cvtneo)|cmp[a-z]+xadd|vf(n?m(add|sub)|maddsub|msubadd)(ps|pd|ss|sd)$)")   # (FMA4: the fused forms without 132, 213 or 231)
# (EVEX: the AVX-512 extensions beyond F, BW, CD, DQ and VL that no level has, by their mnemonics)
EVEX4 = re.compile(r"^(\{evex\}\s*)?(v4fn?madd|vp4dpwss|vpdp(bu|ws)sds?|vpmadd52|vpermb|vperm[it]2b|vpmultishiftqb|vp(compress|expand)[bw]"
                   r"|vpsh[lr]dv?[wdq]|vpopcnt|vpshufbitqmb|vdpbf16ps|vcvtne2?ps2bf16|vaes|vgf2p8|vpclmul|vp2intersect|vexp2|vrcp28|vrsqrt28"
                   r"|v(gather|scatter)pf|v\w+(ph|sh)$)")
GUARDED = {"xgetbv", "xsave/xrstor", "xsave family"}
def legacy_level(code, k, mn):
    p = set(code[:k]); rest = code[k:]
    if not rest: return 0, ""
    b0 = rest[0]
    if b0 in ("9e", "9f") and "48" not in code[:k]: return 1, "lahf/sahf"
    if b0 != "0f" or len(rest) < 2: return 0, ""
    b1 = rest[1]
    if b1 == "38" and len(rest) > 2:
        b2 = int(rest[2], 16)
        if b2 in (0xf0, 0xf1): return (1, "crc32") if "f2" in p else (2, "movbe")
        if b2 == 0xf6: return 4, "adx"
        if 0xc8 <= b2 <= 0xcd: return 4, "sha"
        if 0xdb <= b2 <= 0xdf: return 4, "aes"
        if b2 == 0xcf: return 4, "gfni"
        return 1, "0f38"
    if b1 == "3a" and len(rest) > 2:
        b2 = int(rest[2], 16)
        if b2 == 0xcc: return 4, "sha"
        if b2 == 0xdf: return 4, "aes"
        if b2 == 0x44: return 4, "pclmul"
        if b2 in (0xce, 0xcf): return 4, "gfni"
        return 1, "0f3a"
    b1i = int(b1, 16)
    if b1i == 0xb8 and "f3" in p: return 1, "popcnt"
    if b1i == 0xbd and "f3" in p: return 2, "lzcnt"
    if b1i in (0x7c, 0x7d) and ("66" in p or "f2" in p): return 1, "hadd/hsub"
    if b1i == 0xd0 and ("66" in p or "f2" in p): return 1, "addsub"
    if b1i == 0xf0 and "f2" in p: return 1, "lddqu"
    if b1i == 0x12 and ("f2" in p or "f3" in p): return 1, "movddup/movsldup"
    if b1i == 0x16 and "f3" in p: return 1, "movshdup"
    if b1i in (0x78, 0x79) and ("f2" in p or "66" in p): return 4, "sse4a"
    if b1i == 0x2b and ("f2" in p or "f3" in p): return 4, "movnts"
    if b1i == 0x0f: return 4, "3dnow"
    if b1i == 0x0d and len(rest) > 2 and (int(rest[2], 16) >> 3) & 7 == 1: return 4, "prefetchw"
    if b1i == 0xc7 and len(rest) > 2:
        reg = (int(rest[2], 16) >> 3) & 7
        if reg == 1 and any(re.fullmatch(r"4[89a-f]", x) for x in code[:k]): return 1, "cmpxchg16b"
        if reg in (6, 7) and int(rest[2], 16) >> 6 == 3: return 4, "rdrand/rdseed"
    if b1i == 0x01 and len(rest) > 2:
        m = int(rest[2], 16)
        if m == 0xd0: return 2, "xgetbv"
        if m == 0xf9: return 4, "rdtscp"
    if b1i == 0xae and len(rest) > 2:
        m = int(rest[2], 16); reg = (m >> 3) & 7
        if m >> 6 != 3 and reg in (4, 5) and "66" not in p and "f3" not in p: return 2, "xsave/xrstor"
        if reg == 7 and "66" in p and m >> 6 != 3: return 4, "clflushopt"
        if reg == 6 and "66" in p and m >> 6 != 3: return 4, "clwb"
    if b1i == 0xc7 and len(rest) > 2 and (int(rest[2], 16) >> 3) & 7 in (3, 4, 5) and int(rest[2], 16) >> 6 != 3: return 2, "xsave family"
    return 0, ""
def level_of(code, mn, ops):
    k = 0
    while k < len(code) and (code[k] in PFX or re.fullmatch(r"4[0-9a-f]", code[k])): k += 1
    if k >= len(code): return 0, ""
    b = code[k]
    if b in ("c4", "c5"):
        if VEX4.match(mn): return 4, "vex-no-level"
        if re.search(r"%k[0-7]\b", ops): return 3, "vex-mask"
        return 2, "vex"
    if b == "62": return (4, "evex-no-level") if EVEX4.match(mn) else (3, "evex")
    if b == "8f" and k + 1 < len(code) and int(code[k + 1], 16) & 0x1f >= 8: return 4, "xop"
    return legacy_level(code, k, mn)
def scan(path, floor, rules, guards=()):
    p = subprocess.run(["objdump", "-d", "--insn-width=16", "-M", "att", path], capture_output=True, text=True)
    name, worst, out = None, {}, []
    for line in p.stdout.splitlines():
        m = re.match(r"^[0-9a-f]+ <([^>]+)>:$", line)
        if m: name = m.group(1); continue
        parts = line.split("\t")
        if len(parts) < 3 or not re.match(r"^\s*[0-9a-f]+:$", parts[0]): continue
        code = parts[1].split(); ins = parts[2].split(None, 1)
        if not ins: continue
        mn, ops = ins[0], ins[1] if len(ins) > 1 else ""
        while mn.startswith("{") and ops:   # (the pseudo-prefixes {vex} and {evex} that objdump prints before the mnemonic)
            more = ops.split(None, 1); mn, ops = more[0], more[1] if len(more) > 1 else ""
        lvl, why = level_of(code, mn, ops)
        if why in GUARDED and any(re.search(rx, name or "") for rx in guards): lvl, why = 0, why + " (guarded)"
        if lvl > worst.get(name, (-1,))[0]: worst[name] = (lvl, why, parts[2].strip(), " ".join(code))
    for f, (lvl, why, ins, code) in worst.items():
        may = next((l for l, rx in rules if re.search(rx, f or "")), floor)
        if lvl > may: out.append((f, lvl, may, why, ins, code))
    return out
CLASSES = [("legacy_gfni", "gf2p8affineqb $0, %xmm1, %xmm0", 4), ("legacy_gfni_mul", "gf2p8mulb %xmm1, %xmm0", 4),
           ("vnni_int8", "vpdpbssd %ymm2, %ymm1, %ymm0", 4), ("vnni_int16", "vpdpwsud %ymm2, %ymm1, %ymm0", 4),
           ("avx_vnni", "{vex} vpdpbusd %ymm2, %ymm1, %ymm0", 4), ("ifma_vex", "{vex} vpmadd52luq %ymm2, %ymm1, %ymm0", 4),
           ("sha512", "vsha512rnds2 %xmm2, %ymm1, %ymm0", 4), ("sm3", "vsm3msg1 %xmm2, %xmm1, %xmm0", 4),
           ("sm4", "vsm4key4 %xmm2, %xmm1, %xmm0", 4), ("ne_convert", "vbcstnebf162ps (%rdi), %ymm0", 4),
           ("cmpccxadd", "cmpbexadd %eax, %ecx, (%rdi)", 4), ("fmaps4", "v4fmaddps (%rdi), %zmm4, %zmm0", 4),
           ("rdtscp_fn", "rdtscp", 4), ("prefetchw_fn", "prefetchw (%rdi)", 4), ("clwb_fn", "clwb (%rdi)", 4),
           ("rdpid_fn", "rdpid %rax", 4), ("pextrw_mem", "pextrw $1, %xmm0, (%rdi)", 1), ("pextrw_reg", "pextrw $1, %xmm0, %eax", 0),
           ("xgetbv_fn", "xgetbv", 2), ("xsave_fn", "xsave (%rdi)", 2), ("tzcnt_fn", "tzcnt %rdi, %rax", 0),
           ("avx2_fn", "vpaddq %ymm2, %ymm1, %ymm0", 2), ("avx512_fn", "vpaddq %zmm2, %zmm1, %zmm0", 3), ("mask_fn", "kmovw %edi, %k1", 3),
           ("popcnt_fn", "popcnt %rdi, %rax", 1), ("lzcnt_fn", "lzcnt %rdi, %rax", 2), ("movbe_fn", "movbe (%rdi), %rax", 2),
           ("aes_fn", "aesenc %xmm1, %xmm0", 4), ("fma4_fn", "vfmaddpd %xmm3, %xmm2, %xmm1, %xmm0", 4), ("sse2_fn", "addpd %xmm1, %xmm0", 0)]
def self_test():
    import tempfile, shutil
    d = tempfile.mkdtemp(prefix="opscan-"); ok = True
    try:
        asm = d + "/classes.s"; open(asm, "w").write("\t.text\n" + "".join(f"\t.globl {f}\n{f}:\n\t{i}\n\tret\n" for f, i, _ in CLASSES))
        r = subprocess.run(["cc", "-c", asm, "-o", d + "/classes.o"], capture_output=True, text=True)
        if r.returncode: print("opscan --self-test: cannot assemble the classes: " + r.stderr[-300:]); return False
        found = {fn: lvl for fn, lvl, may, why, ins, code in scan(d + "/classes.o", 0, [])}
        for f, insn, want in CLASSES:
            right = found.get(f, 0) == want
            print(f"opscan --self-test: `{insn}`, level {want}: {'right' if right else 'WRONG (level %s)' % found.get(f, 0)}")
            ok = ok and right
        g = {fn for fn, *_ in scan(d + "/classes.o", 0, [], guards=["^xgetbv_fn$"])}
        right = "xgetbv_fn" not in g and "xsave_fn" in g
        print(f"opscan --self-test: XGETBV in a function that tests the processor, XSAVE in one that does not: {'right' if right else 'WRONG'}")
        return ok and right
    finally:
        shutil.rmtree(d, ignore_errors=True)
if __name__ == "__main__":
    args = sys.argv[1:]; floor = 0; rules = []; files = []; guards = []; selftest = False
    while args:
        a = args.pop(0)
        if a == "--floor": floor = int(args.pop(0))
        elif a == "--level": n, rx = args.pop(0).split("=", 1); rules.append((int(n), rx))
        elif a == "--guard": guards.append(args.pop(0))
        elif a == "--self-test": selftest = True
        else: files.append(a)
    if selftest and not self_test(): sys.exit(1)
    total = 0
    for f in files:
        for fn, lvl, may, why, ins, code in scan(f, floor, rules, guards):
            total += 1; print(f"OPSCAN FAIL {f}: {fn}: level {lvl} ({why}) > {may}: {ins} [{code}]")
    print(f"opscan: level {floor}, {len(files)} files, {total} functions beyond their level")
    sys.exit(1 if total else 0)
