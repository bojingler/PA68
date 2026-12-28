#!/usr/bin/env python3
"""cudah-check.py --source FILE... [--cuda DIR] [--self-test]: our declarations of the CUDA driver's entries held against the
CUDA Toolkit's cuda.h (X199, D113), without a device.

The runtime calls the driver through pointers it takes by name (rt/c/pa68vec_cuda.c: `static CUresult (*cuX)(...)` and
the table `S(cuX, "name")`, `S2(cuX, "name", "older name")`, `sym ("name")`), with types of its own (an int for CUresult and
CUdevice, void * for the handles), and the numbers of the interface in an enum of its own: cuda.h is never read by the
build (the runtime needs the driver alone, D113).  Here, for every FILE given, the declarations and the enum are copied
into a namespace of a C++ text that includes cuda.h (--cuda DIR: DIR/include alone; else $CUDA_HOME/include,
/usr/local/cuda/include) with __CUDA_API_VERSION_INTERNAL defined, under which cuda.h declares every name the driver
exports under that name (the older entries too, which its macros otherwise turn into the newer: cuMemPrefetchAsync has
other parameters than cuMemPrefetchAsync_v2), and the C++ compiler holds them against it:

  - every name the table looks up is an entry cuda.h declares under that name, and its pointer has the entry's
    parameters: as many, each as the machine passes it (an integer or an enumeration of the same size; a structure of
    the same size, by value; a pointer to the same: a pointer to a pointer, to a scalar of the same size, to bytes where
    cuda.h has a structure or bytes, to void or a handle where cuda.h has a handle, an opaque structure or void); and
    its result;
  - every number of the enum is cuda.h's (a table below names the enumerator of cuda.h each of ours stands for: a
    number of ours the table does not name fails, so that a new one is taught here);
  - our CUmemLocation is cuda.h's in size and in the places of its fields.

Where cuda.h is absent this says "not tried".  --self-test: defects planted in a copy of the first FILE, each to be
refused: a parameter of another type (size_t * as unsigned *), a parameter left out, a number changed, a name the driver
does not export, the older cuMemPrefetchAsync for its _v2."""
import argparse, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited   # (the check tools' watcher of memory, and a time limit on every program)

# our enumerators and the enumerators of cuda.h they stand for
NUMBERS = {"CUDA_SUCCESS": "CUDA_SUCCESS", "CUDA_ERROR_OUT_OF_MEMORY": "CUDA_ERROR_OUT_OF_MEMORY",
           "CUDA_ERROR_DEVICE_UNAVAILABLE": "CUDA_ERROR_DEVICE_UNAVAILABLE", "CUDA_ERROR_ECC_UNCORRECTABLE": "CUDA_ERROR_ECC_UNCORRECTABLE",
           "CUDA_ERROR_NOT_READY": "CUDA_ERROR_NOT_READY", "CUDA_ERROR_NOT_SUPPORTED": "CUDA_ERROR_NOT_SUPPORTED",
           "A_MAX_THREADS": "CU_DEVICE_ATTRIBUTE_MAX_THREADS_PER_BLOCK", "A_WARP": "CU_DEVICE_ATTRIBUTE_WARP_SIZE",
           "A_MULTIPROCESSORS": "CU_DEVICE_ATTRIBUTE_MULTIPROCESSOR_COUNT", "A_KERNEL_TIMEOUT": "CU_DEVICE_ATTRIBUTE_KERNEL_EXEC_TIMEOUT", "A_INTEGRATED": "CU_DEVICE_ATTRIBUTE_INTEGRATED",
           "A_CC_MAJOR": "CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR", "A_CC_MINOR": "CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MINOR",
           "A_MANAGED": "CU_DEVICE_ATTRIBUTE_MANAGED_MEMORY", "A_CONCURRENT_MANAGED": "CU_DEVICE_ATTRIBUTE_CONCURRENT_MANAGED_ACCESS",
           "A_PAGEABLE": "CU_DEVICE_ATTRIBUTE_PAGEABLE_MEMORY_ACCESS", "A_FROM_HOST": "CU_DEVICE_ATTRIBUTE_DIRECT_MANAGED_MEM_ACCESS_FROM_HOST", "CU_MEM_ATTACH_GLOBAL": "CU_MEM_ATTACH_GLOBAL",
           "CU_STREAM_NON_BLOCKING": "CU_STREAM_NON_BLOCKING", "CU_EVENT_DISABLE_TIMING": "CU_EVENT_DISABLE_TIMING",
           "LOC_DEVICE": "CU_MEM_LOCATION_TYPE_DEVICE", "LOC_HOST": "CU_MEM_LOCATION_TYPE_HOST",
           **{"CUDA_ERROR_" + n: "CUDA_ERROR_" + n for n in "ILLEGAL_ADDRESS LAUNCH_TIMEOUT HARDWARE_STACK_ERROR ILLEGAL_INSTRUCTION MISALIGNED_ADDRESS INVALID_ADDRESS_SPACE INVALID_PC LAUNCH_FAILED TENSOR_MEMORY_LEAK NVLINK_UNCORRECTABLE CONTAINED CONTEXT_IS_DESTROYED ASSERT MPS_CLIENT_TERMINATED EXTERNAL_DEVICE".split()},   # (what ends a context)
           **{n: n for n in ["CUDA_ERROR_INVALID_IMAGE", "CUDA_ERROR_NO_BINARY_FOR_GPU", "CUDA_ERROR_INVALID_PTX", "CUDA_ERROR_JIT_COMPILER_NOT_FOUND",
                             "CUDA_ERROR_UNSUPPORTED_PTX_VERSION", "CUDA_ERROR_JIT_COMPILATION_DISABLED", "CUDA_ERROR_NOT_FOUND", "CU_JIT_INPUT_PTX"]},   # (V7d)
           "CU_JIT_ERROR_LOG_BUFFER": "CU_JIT_ERROR_LOG_BUFFER", "CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES": "CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES"}

PRELUDE = r'''#include <cuda.h>
#include <cstddef>
#include <cstdint>
#include <tuple>
#include <type_traits>
#include <utility>
template <class T, class = void> struct complete : std::false_type {};
template <class T> struct complete<T, std::void_t<decltype(sizeof(T))>> : std::true_type {};
template <class T> constexpr bool bytes = std::is_same_v<T, char> || std::is_same_v<T, signed char> || std::is_same_v<T, unsigned char>;
template <class T> constexpr bool scalar = std::is_integral_v<T> || std::is_enum_v<T>;
// whether the machine passes A (ours) as it passes B (cuda.h's)
template <class A, class B> constexpr bool same_abi() {
  using a = std::remove_cv_t<A>; using b = std::remove_cv_t<B>;
  if constexpr (std::is_pointer_v<a> != std::is_pointer_v<b>) return false;
  else if constexpr (std::is_pointer_v<a>) {
    using pa = std::remove_cv_t<std::remove_pointer_t<a>>; using pb = std::remove_cv_t<std::remove_pointer_t<b>>;
    if constexpr (std::is_void_v<pa>) return std::is_void_v<pb> || std::is_class_v<pb> || !complete<pb>::value;
    else if constexpr (std::is_pointer_v<pa> || std::is_pointer_v<pb>) return same_abi<pa, pb>();
    else if constexpr (bytes<pa>) return bytes<pb> || std::is_class_v<pb> || std::is_array_v<pb>;
    else if constexpr (!complete<pb>::value || std::is_void_v<pb>) return false;
    else return same_abi<pa, pb>();
  }
  else if constexpr (std::is_floating_point_v<a> || std::is_floating_point_v<b>) return std::is_same_v<a, b>;
  else if constexpr (std::is_class_v<a> || std::is_class_v<b>) return std::is_class_v<a> && std::is_class_v<b> && sizeof(a) == sizeof(b);
  else if constexpr (std::is_void_v<a> || std::is_void_v<b>) return std::is_void_v<a> && std::is_void_v<b>;
  else return scalar<a> && scalar<b> && sizeof(a) == sizeof(b);
}
template <class F> struct fn;
template <class R, class... P> struct fn<R (*)(P...)> { using ret = R; using args = std::tuple<P...>; static constexpr std::size_t n = sizeof...(P); };
template <class F, class G, std::size_t... I> constexpr bool params(std::index_sequence<I...>) {
  return (same_abi<std::tuple_element_t<I, typename fn<F>::args>, std::tuple_element_t<I, typename fn<G>::args>>() && ...);
}
template <class F, class G> constexpr bool same_entry() {
  if constexpr (fn<F>::n != fn<G>::n) return false;
  else return same_abi<typename fn<F>::ret, typename fn<G>::ret>() && params<F, G>(std::make_index_sequence<fn<F>::n>());
}
'''

def extract(text):
    """(the declarations to copy, [(pointer, name)], [our enumerators]) of a source that declares driver entries"""
    m = re.search(r"typedef int CUresult;.*?\n", text)
    if not m: return None
    copied = []
    for t in re.finditer(r"typedef [^;{]*(?:\{[^}]*\}[^;]*)?;", text):
        if re.search(r"\bCU\w*\b", t.group(0)) and not re.search(r"\b(cu_|pa_)", t.group(0)): copied.append(t.group(0))
    enums = []
    for e in re.finditer(r"enum\s*\{([^}]*)\}\s*;", text, re.S):
        names = re.findall(r"\b([A-Z_][A-Z0-9_]*)\s*=", e.group(1))
        if any(n.startswith("CU") or n.startswith("A_") or n.startswith("LOC_") for n in names):
            copied.append(re.sub(r"/\*.*?\*/", "", e.group(0), flags=re.S)); enums += names
    for d in re.finditer(r"static CUresult \(\*[^;]*;", text): copied.append(d.group(0))
    pairs = [(p, n) for p, n in re.findall(r"\bS\((\w+),\s*\"(\w+)\"\)", text)]
    for p, n1, n2 in re.findall(r"\bS2\((\w+),\s*\"(\w+)\",\s*\"(\w+)\"\)", text): pairs += [(p, n1), (p, n2)]
    pairs += re.findall(r"\*\(void \*\*\)&(\w+) = sym\(\"(\w+)\"\)", text)
    return copied, pairs, enums

def compose(sources):
    out, asserts, problems = [PRELUDE], [], []
    for i, (path, text) in enumerate(sources):
        ex = extract(text)
        if ex is None: problems.append("%s: no declarations of the driver's entries found" % path); continue
        copied, pairs, enums = ex
        if not pairs: problems.append("%s: no table of the driver's entries found" % path)
        out.append("namespace ours%d {\n%s\n}\n" % (i, "\n".join(copied)))
        for p, n in pairs:
            asserts.append('static_assert(same_entry<decltype(ours%d::%s), decltype(&::%s)>(), "%s: the pointer %s is not as cuda.h declares %s");' % (i, p, n, os.path.basename(path), p, n))
        for e in enums:
            if e not in NUMBERS: problems.append("%s: our number %s stands for no enumerator of cuda.h the check knows: name it in NUMBERS" % (path, e)); continue
            asserts.append('static_assert((long long)ours%d::%s == (long long)::%s, "%s: %s is not cuda.h\'s %s");' % (i, e, NUMBERS[e], os.path.basename(path), e, NUMBERS[e]))
        if "CUmemLocation" in "\n".join(copied):
            asserts.append('static_assert(sizeof(ours%d::CUmemLocation) == sizeof(::CUmemLocation) && offsetof(ours%d::CUmemLocation, type) == offsetof(::CUmemLocation, type) '
                           '&& offsetof(ours%d::CUmemLocation, id) == offsetof(::CUmemLocation, id), "%s: CUmemLocation is not cuda.h\'s");' % (i, i, i, os.path.basename(path)))
    return "\n".join(out) + "\n" + "\n".join(asserts) + "\n", len(asserts), problems

def include_dir(given):
    for d in [given] if given else ([os.environ["CUDA_HOME"]] if os.environ.get("CUDA_HOME") else []) + ["/usr/local/cuda"]:
        if os.path.exists(os.path.join(d, "include", "cuda.h")): return os.path.join(d, "include")
    return None

def judge(sources, inc, work):
    """the problems found: the extraction's, and the C++ compiler's static assertions and errors"""
    code, n, problems = compose(sources)
    path = os.path.join(work, "cudah.cc"); open(path, "w").write(code)
    p = run_limited([os.environ.get("CXX", "c++"), "-std=c++17", "-fsyntax-only", "-D__CUDA_API_VERSION_INTERNAL", "-I", inc, path], 300)
    if p.returncode != 0:
        said = re.findall(r"(?:static assertion failed: |error: )(.*)", p.stderr)
        problems += said or [p.stderr.strip()[:400]]
    return problems, n

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--source", action="append", required=True); ap.add_argument("--cuda", default=""); ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    inc = include_dir(a.cuda)
    if not inc: print("cudah-check: not tried (no CUDA Toolkit: cuda.h)"); return 0
    sources = [(s, open(s).read()) for s in a.source]
    work = tempfile.mkdtemp(prefix="cudah-check.", dir=os.environ.get("TMPDIR"))
    bad = 0
    try:
        problems, n = judge(sources, inc, work)
        for x in problems: print("CUDAH FAIL: " + x)
        print("cudah-check: %d assertions over %s against %s/cuda.h: %d problems" % (n, ", ".join(os.path.basename(s) for s in a.source), inc, len(problems)))
        bad += len(problems)
        if a.self_test:
            path, text = sources[0]
            plants = [("a parameter of another type", "(*cuDeviceTotalMem)(size_t *, CUdevice)", "(*cuDeviceTotalMem)(unsigned *, CUdevice)"),
                      ("a parameter left out", "(*cuMemPrefetchAsync)(CUdeviceptr, size_t, CUmemLocation, unsigned, void *)", "(*cuMemPrefetchAsync)(CUdeviceptr, size_t, CUmemLocation, unsigned)"),
                      ("a number changed", "A_WARP = 10", "A_WARP = 11"),
                      ("a name the driver does not export under it", 'S(cuMemAlloc, "cuMemAlloc_v2")', 'S(cuMemAlloc, "cuMemAlloc_v3")'),
                      ("an older entry of another shape under its own name", 'sym("cuMemPrefetchAsync_v2")', 'sym("cuMemPrefetchAsync")')]
            for name, old, new in plants:
                if text.count(old) != 1: print("CUDAH SELF-TEST: %s: the text to plant into is found %d times in %s" % (name, text.count(old), path)); bad += 1; continue
                d = tempfile.mkdtemp(dir=work)
                found, _ = judge([(path, text.replace(old, new))] + sources[1:], inc, d)
                if found: print("cudah-check self-test: %s: refused (%s)" % (name, found[0][:110]))
                else: print("CUDAH SELF-TEST: %s: not refused" % name); bad += 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 1 if bad else 0

sys.exit(main())
