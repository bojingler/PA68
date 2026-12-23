#!/usr/bin/env python3
"""ptx-check.py --tool PTXKERNELS [--cuda DIR] [--self-test]: the PTX of the CUDA backend (X199, D113), without a device.

The text is the one the runtime gives the driver (PTXKERNELS dump: tests/native/ptxkernels.c linked with the build's
pa68vec_kernels.o).  Two judges:

  - the text itself (no toolkit needed): every floating-point add, sub, mul, fma, div, sqrt and rcp names its rounding
    (.rn, .rz, .rm, .rp), none is .ftz, .approx or div.full, no mad, ex2, lg2, sin or cos (approximations): a plain mul
    followed by an add is contracted into a fused multiply-add by the driver's compiler (P4: thousands of a million
    results differed), and an approximation is not the host's bit;
  - ptxas and nvdisasm of the CUDA Toolkit (--cuda DIR: DIR/bin alone; else $CUDA_HOME/bin, /usr/local/cuda/bin, the PATH):
    the text is valid PTX for every architecture of ARCHS this ptxas knows (ptxas ends with 0 and says nothing), and its
    machine code with contraction allowed (--fmad true, the driver's default) is the machine code with it forbidden
    (--fmad false), function by function: nothing was contracted.  The division and the square root expand into fused
    operations of their own in both.  Where the toolkit is absent this part says "not tried".

--self-test: defects planted in copies of the text, each to be found by the judge named: the .rn of the multiply of
pa_v32_3's multiply-add dropped (the text; ptxas does not contract it, the add keeping its .rn), the .rn of both
dropped (the text, and the machine code: an FFMA), a .ftz added (the text), a register never declared (ptxas)."""
import argparse, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited   # (the check tools' watcher of memory, and a time limit on every program)

ARCHS = ["sm_75", "sm_80", "sm_86", "sm_89", "sm_90", "sm_100", "sm_120"]
FLOAT_OPS = re.compile(r"\b(add|sub|mul|fma|div|sqrt|rcp|rsqrt|mad|ex2|lg2|sin|cos|tanh)((?:\.[a-z0-9]+)*)\.(f16|f16x2|bf16|f32|f64)\b")

def kernel_at(text, pos):
    k = text.rfind(".entry ", 0, pos)
    return re.match(r"\.entry\s+(\w+)", text[k:]).group(1) if k >= 0 else "(outside a kernel)"

def lint(text):
    bad = []
    if not re.search(r"^\.version\s+\d+\.\d+", text, re.M) or not re.search(r"^\.target\s+sm_\d+", text, re.M):
        bad.append("the text has no .version or no .target")
    for m in FLOAT_OPS.finditer(text):
        op, mods = m.group(1), m.group(2).split(".")[1:]
        where = "%s: %s" % (kernel_at(text, m.start()), m.group(0))
        if op in ("mad", "ex2", "lg2", "sin", "cos", "tanh", "rsqrt"): bad.append("%s is an approximation or a contractible form" % where)
        elif "ftz" in mods or "approx" in mods or "full" in mods: bad.append("%s flushes or approximates" % where)
        elif not any(r in mods for r in ("rn", "rz", "rm", "rp")): bad.append("%s names no rounding: a plain one may be contracted" % where)
    return bad

def toolkit(given):   # (--cuda DIR: that directory alone; else $CUDA_HOME, /usr/local/cuda, the PATH)
    for d in [given] if given else ([os.environ["CUDA_HOME"]] if os.environ.get("CUDA_HOME") else []) + ["/usr/local/cuda"]:
        p, n = os.path.join(d, "bin", "ptxas"), os.path.join(d, "bin", "nvdisasm")
        if os.access(p, os.X_OK) and os.access(n, os.X_OK): return p, n
    p, n = (None, None) if given else (shutil.which("ptxas"), shutil.which("nvdisasm"))
    return (p, n) if p and n else (None, None)

def functions(sass):   # the machine code by function, addresses and the section's bookkeeping kept (both sides alike)
    out, name = {}, None
    for line in sass.splitlines():
        m = re.match(r"\s*\.text\.(\w+):", line)
        if m: name = m.group(1); out[name] = []; continue
        if name: out[name].append(line)
    return out

def machine(ptxas, nvdisasm, text, work):
    """[(arch, problem)] for the text: ptxas refuses or speaks, or the machine code differs with contraction allowed"""
    src = os.path.join(work, "k.ptx"); open(src, "w").write(text)
    found, tried = [], 0
    for arch in ARCHS:
        sass = {}
        for fmad in ("true", "false"):
            cubin = os.path.join(work, "k-%s-%s.cubin" % (arch, fmad))
            p = run_limited([ptxas, "--gpu-name", arch, "--fmad", fmad, "-o", cubin, src], 300)
            said = (p.stdout + p.stderr).strip()
            if p.returncode != 0 and re.search(r"(Unknown|unsupported|not defined).*(arch|gpu|sm_)|Value '%s' is not defined" % arch, said, re.I):
                sass = None; break   # (an architecture this ptxas does not know)
            if p.returncode != 0 or said:
                found.append((arch, "ptxas --fmad %s: status %d: %s" % (fmad, p.returncode, said[:300]))); sass = None; break
            d = run_limited([nvdisasm, "-c", cubin], 300)
            if d.returncode != 0: found.append((arch, "nvdisasm: %s" % d.stderr[:200])); sass = None; break
            sass[fmad] = functions(d.stdout)
        if sass is None: continue
        tried += 1
        for f in sorted(set(sass["true"]) | set(sass["false"])):
            t, u = sass["true"].get(f, []), sass["false"].get(f, [])
            if t != u:
                fused = sum(1 for l in t if re.search(r"\b[DFH]FMA\b", l)) - sum(1 for l in u if re.search(r"\b[DFH]FMA\b", l))
                found.append((arch, "%s: the machine code differs where contraction is allowed (%+d fused multiply-adds)" % (f, fused)))
    if tried == 0: found.append(("-", "ptxas took none of the architectures %s" % " ".join(ARCHS)))
    return found, tried

def judge(text, ptxas, nvdisasm, work):
    t = lint(text)
    m, tried = machine(ptxas, nvdisasm, text, work) if ptxas else ([], 0)
    return t, m, tried

def self_test(text, ptxas, nvdisasm, work):
    v32 = "mul.rn.f32 %f5, %f1, %f2; add.rn.f32 %f3, %f5, %f4;"
    plants = [("the .rn of a multiply-add's multiply dropped", v32, "mul.f32 %f5, %f1, %f2; add.rn.f32 %f3, %f5, %f4;", "text"),
              ("the .rn of a multiply-add's multiply and add dropped", v32, "mul.f32 %f5, %f1, %f2; add.f32 %f3, %f5, %f4;", "text,machine"),
              ("a .ftz added", v32, "mul.rn.ftz.f32 %f5, %f1, %f2; add.rn.f32 %f3, %f5, %f4;", "text"),
              ("a register never declared", v32, "mul.rn.f32 %f5, %f1, %f99; add.rn.f32 %f3, %f5, %f4;", "machine")]
    bad = 0
    for name, old, new, judges in plants:
        if text.count(old) != 1: print("PTX SELF-TEST: %s: the text to plant into is found %d times" % (name, text.count(old))); bad += 1; continue
        planted = text.replace(old, new)
        d = tempfile.mkdtemp(dir=work)
        t, m, tried = judge(planted, ptxas, nvdisasm, d)
        for j in judges.split(","):
            if j == "machine" and not ptxas: print("ptx-check self-test: %s: the machine code's judge not tried (no toolkit)" % name); continue
            if not (t if j == "text" else m):
                print("PTX SELF-TEST: %s: the %s's judge missed it" % (name, j)); bad += 1
            else: print("ptx-check self-test: %s: found by the %s (%s)" % (name, j, ((t if j == "text" else [x[1] for x in m]) or [""])[0][:100]))
    return bad

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tool", required=True); ap.add_argument("--cuda", default=""); ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    p = run_limited([a.tool, "dump"], 60)
    if p.returncode != 0 or ".entry" not in p.stdout: print("PTX FAIL: %s dump: status %d" % (a.tool, p.returncode)); return 1
    text = p.stdout
    ptxas, nvdisasm = toolkit(a.cuda)
    work = tempfile.mkdtemp(prefix="ptx-check.", dir=os.environ.get("TMPDIR"))
    try:
        t, m, tried = judge(text, ptxas, nvdisasm, work)
        for x in t: print("PTX FAIL: the text: " + x)
        for arch, x in m: print("PTX FAIL: %s: %s" % (arch, x))
        kernels = len(re.findall(r"\.entry\s+\w+", text))
        if ptxas: print("ptx-check: %d kernels; the text: %d problems; ptxas and nvdisasm (%s) on %d architectures: %d problems" % (kernels, len(t), os.path.dirname(ptxas), tried, len(m)))
        else: print("ptx-check: %d kernels; the text: %d problems; ptxas and nvdisasm: not tried (no CUDA Toolkit)" % (kernels, len(t)))
        bad = len(t) + len(m)
        if a.self_test: bad += self_test(text, ptxas, nvdisasm, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 1 if bad else 0

if __name__ == "__main__": sys.exit(main())   # ((V7d) ptxbody-check.py takes its toolkit, and its judge of the machine code)
