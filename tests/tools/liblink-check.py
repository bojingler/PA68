#!/usr/bin/env python3
"""liblink-check.py --build BUILD --shim SWAPLINK [--stage1 DIR]

The library where it is named through links (X194).  Only the modules of the library may apply the vector kernels of
the runtime (E-FFI-13).  A unit is the library's where the file its text was read from lies in the directory lib beside
the directory of a file of the standard environment: both taken from the descriptors the files were read through (the
path the kernel has for an open file, links resolved), compared as bytes; a unit read from no file (an input of a
session) never is.  In a directory of its own in the build (stage0/liblink, made anew and left writable), with a
TMPDIR of its own for every run:

  taken (status 0; a program prints its sum):
    L1, L2  pa68nc -c and pa68cc -c of parallel.a68 through a link to the build's share/pa68/lib (named beyond ASCII);
    L3, L4  a program that accesses PARALLEL with -I naming that link, on pa68run and pa68nrun;
    L5      the same with PA68_LIB naming the link;
    L6      pa68coerce of LINK/../lib/parallel.a68 (a .. behind a link: the target's parent);
    L7      an input of pa68i with -I naming the link;
    L8      pa68nc of a link to the whole build, on BLINK/share/pa68/lib/parallel.a68 (the release's case: the build
            reached through /tmp/pa68-VERSION);
    L9      a copy of the standard prelude and the library under a directory named beyond ASCII (inst ☃/share/pa68),
            the prelude given with --standard, the program's module found by the default search;
    L10     pa68coerce of parallel.a68 by its name alone in the library's directory (through the link);
    L11     the standard prelude given through a link to its directory (PLNK/standard.a68), the library named by the
            build's own path with -I: the library is beside the prelude's file as it was opened;
    L12     a copy under a directory named by a byte that is no UTF-8 (caf\\xe9), reached through a link named in
            ASCII: names are compared as bytes;
    L13     a copy above whose directory a directory may not be searched, the prelude and the program named relative to
            the working directory inside it;
    L14     parallel.a68 compiled for linking through the link (pa68nc -c), then a program against its interface (-I)
            compiled, linked and run: a unit taken from an interface is the library's where the module's file it names is;
    L15     a copy whose share/pa68/lib is a link to a directory elsewhere, its prelude given with --standard;
  refused (E-FFI-13):
    R1      a module outside the library that applies a kernel, found with -I through a link to its directory;
    R2, R3  the same module named by a path that begins with the library's directory as the tool names it and leads
            out of it (lib/../..), by pa68nc -c and with -I on pa68run;
    R4      the module in a directory beside the copy's library whose name begins with the library's (lib2);
    R5      the module where the standard prelude given has no library beside it;
    R6      an input of pa68i that applies a kernel, the session run in the library's directory (through the link);
    R7      the module as a link inside the copy's library (lib/kern.a68) to the file outside it, by the default search;
    R8      an input of pa68i (interpreting, and --native) that applies a kernel, the session run in a user's directory
            where links named like its inputs ("input 1" ...) name the library's parallel.a68: an input is read from no
            file, whatever its name names;
    R9      the standard prelude given through a link to its directory (plnk/standard.a68) in a user's directory that has
            lib/kern.a68 beside that link: the user's lib is no library;
    R10     the module found with -I through a link SW that the shim SWAPLINK makes name the copy's library (where a
            kern.a68 lies too) when the module's text, read through SW, is closed: the unit is the file that was read.
  With --stage1, L3, L7, L9, L11 to L13, L15, R1, R3 to R10 on the stage-1 pa68run and pa68i of DIR as well (HOSTTEXT's
  PA/68 variant)."""
import argparse, os, shutil, stat, sys
from limited import run_limited, tool_crashed, flake, report_flakes

PROGRAM = ("ACCESS PARALLEL BEGIN [1 : 1000] REAL a; FOR i TO 1000 DO a[i] := i OD;\n"
           "  print ((fixed (sum_real (a), 0, 1), new_line)) END\n")
KERN = ("MODULE Kern =\nDEF\n  PUB PROC kern_total = ([] REAL a) REAL: BEGIN INT ok := 0; pa68_vec_sum_real (a, LWB a, UPB a, ok) END;\n"
        "  SKIP\nFED\n")
KERN_INSIDE = "MODULE Kern =\nDEF\n  PUB PROC kern_total = ([] REAL a) REAL: 0.0;\n  SKIP\nFED\n"
KPROGRAM = "ACCESS Kern BEGIN print ((fixed (kern_total ((1.0, 2.0, 3.0)), 0, 1), new_line)) END\n"
INPUT = "ACCESS PARALLEL (print ((fixed (sum_real ((1.0, 2.0, 3.0)), 0, 1), new_line)))\n"
KINPUT = "print ((fixed (pa68_vec_sum_real ((1.0, 2.0, 3.0), 1, 3, LOC INT := 0), 0, 1), new_line))\n"

def writable_tree(path):   # (what an earlier run left, copied from a tree that may be read-only: made removable)
    if not os.path.lexists(path): return
    for top, dirs, files in os.walk(path):
        for name in dirs:
            p = os.path.join(top, name)
            if not os.path.islink(p): os.chmod(p, 0o755)
    os.chmod(path, 0o755)

def copy_install(src, dest):   # the standard prelude and the library's texts, copied without their modes
    for sub in ("prelude", "lib"): os.makedirs(os.path.join(dest, sub))
    shutil.copyfile(os.path.join(src, "prelude", "standard.a68"), os.path.join(dest, "prelude", "standard.a68"))
    lib = os.path.join(src, "lib")
    for f in os.listdir(lib):
        if f.endswith(".a68") or f.endswith(".a68.md") or f == "modules.index":
            shutil.copyfile(os.path.join(lib, f), os.path.join(dest, "lib", f))
    return dest

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--stage1", default="")
    ap.add_argument("--shim", required=True)
    a = ap.parse_args()
    build = os.path.abspath(a.build); s0 = os.path.join(build, "stage0"); shim = os.path.abspath(a.shim)
    share = os.path.join(build, "share", "pa68")
    root = os.path.join(s0, "liblink")
    writable_tree(root); shutil.rmtree(root, ignore_errors=True)
    if os.path.lexists(root): print("LIBLINK FAIL %s could not be removed" % root); return 1
    os.makedirs(os.path.join(root, "tmp"))
    env = dict(os.environ, TMPDIR=os.path.join(root, "tmp")); env.pop("PA68_LIB", None)
    for v in ("PA68_SWAP_SUFFIX", "PA68_SWAP_LINK", "PA68_SWAP_TO", "LD_PRELOAD"): env.pop(v, None)
    link = os.path.join(root, "lib ☃ link"); os.symlink(os.path.join(share, "lib"), link)
    plnk = os.path.join(root, "plnk"); os.symlink(os.path.join(share, "prelude"), plnk)
    other = os.path.join(root, "other"); os.makedirs(other)
    open(os.path.join(other, "kern.a68"), "w").write(KERN)
    via = os.path.join(root, "via ☃"); os.symlink(other, via)
    blink = os.path.join(root, "build link"); os.symlink(build, blink)
    for name, text in (("prog.a68", PROGRAM), ("kprog.a68", KPROGRAM), ("input.txt", INPUT), ("kinput.txt", KINPUT)):
        open(os.path.join(root, name), "w").write(text)
    # copies of the standard environment: under a name beyond ASCII (with lib2 beside its library, and a link in its
    # library to the module outside), under a name that is no UTF-8 (through an ASCII link), above an unsearchable
    # directory, with no library, and one with its own kern.a68 for the swap
    inst = copy_install(share, os.path.join(root, "inst ☃", "share", "pa68"))
    os.makedirs(os.path.join(inst, "lib2")); open(os.path.join(inst, "lib2", "kern.a68"), "w").write(KERN)
    os.symlink(os.path.join(other, "kern.a68"), os.path.join(inst, "lib", "kern.a68"))
    istd = os.path.join(inst, "prelude", "standard.a68")
    latin = os.path.join(root, os.fsdecode(b"caf\xe9"))
    copy_install(share, os.path.join(latin, "share", "pa68")); os.symlink(latin, os.path.join(root, "asc"))
    shut = os.path.join(root, "shut", "a"); copy_install(share, os.path.join(shut, "share", "pa68"))
    open(os.path.join(shut, "share", "pa68", "prog.a68"), "w").write(PROGRAM)
    symcopy = copy_install(share, os.path.join(root, "symcopy", "share", "pa68"))
    os.rename(os.path.join(symcopy, "lib"), os.path.join(root, "symlib")); os.symlink(os.path.join(root, "symlib"), os.path.join(symcopy, "lib"))
    nolib = os.path.join(root, "nolib", "prelude"); os.makedirs(nolib)
    shutil.copyfile(os.path.join(share, "prelude", "standard.a68"), os.path.join(nolib, "standard.a68"))
    nstd = os.path.join(nolib, "standard.a68")
    swap = copy_install(share, os.path.join(root, "swap", "share", "pa68"))
    open(os.path.join(swap, "lib", "kern.a68"), "w").write(KERN_INSIDE)
    sw = os.path.join(root, "sw")
    user = os.path.join(root, "user"); os.makedirs(os.path.join(user, "lib"))   # a user's own lib beside a link to the prelude
    open(os.path.join(user, "lib", "kern.a68"), "w").write(KERN); os.symlink(os.path.join(share, "prelude"), os.path.join(user, "plnk"))
    shutil.copyfile(os.path.join(root, "kprog.a68"), os.path.join(user, "kprog.a68"))
    inputs = os.path.join(root, "inputs"); os.makedirs(inputs)                 # links named like a session's inputs
    for k in (1, 2, 3): os.symlink(os.path.join(share, "lib", "parallel.a68"), os.path.join(inputs, "input %d" % k))
    # the library's directory as a tool names it (beside its own file, links resolved), and a path that begins with it
    # and leads to the module outside the library: the kernel resolves the .. behind the link physically
    def library_text(tool): return os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(tool))), "share", "pa68", "lib")
    def out_of(tool): return library_text(tool) + "/" + os.path.relpath(other, os.path.realpath(library_text(tool)))
    bad = []; done = 0
    def run(tag, cmd, want_status, want_out=None, want_err=None, stdin_file=None, extra_env=None, cwd=None, before=None, after=None):
        nonlocal done
        work = cwd or os.path.join(root, tag); os.makedirs(work, exist_ok=True)
        e = dict(env, **(extra_env or {}))
        kw = dict(cwd=work, env=e)
        if stdin_file: kw["input"] = open(stdin_file).read()
        for attempt in (1, 2):
            if before: before()
            try: p = run_limited(cmd, 600, **kw)
            finally:
                if after: after()
            if attempt == 1 and tool_crashed(p.stderr, p.returncode): flake(tag, p.stderr); continue
            break
        done += 1
        why = []
        if want_status is not None and p.returncode != want_status: why.append("status %s, not %s" % (p.returncode, want_status))
        if want_out is not None and want_out not in p.stdout: why.append("no %r in the output" % want_out)
        if want_err is not None and want_err not in p.stderr: why.append("no %s on the standard error" % want_err)
        if want_err is None and "E-FFI-13" in p.stderr: why.append("E-FFI-13")
        if why: bad.append("%s %s: %s; %s" % (tag, " ".join(os.path.basename(c) if i == 0 else c for i, c in enumerate(cmd)), ", ".join(why),
                                               (p.stderr.strip().split("\n") or [""])[0][:300]))
        return p
    prog, kprog = os.path.join(root, "prog.a68"), os.path.join(root, "kprog.a68")
    q = lambda x: "'" + x.replace("'", "'\\''") + "'"   # (a word for the shell)
    lib_parallel = os.path.join(link, "parallel.a68")
    def shut_on(): os.chmod(shut, 0o755)
    def swapped_from():   # SW names the module's directory outside; the shim makes it name the copy's library
        if os.path.lexists(sw): os.remove(sw)
        os.symlink(other, sw)
    swap_env = {"LD_PRELOAD": shim, "PA68_SWAP_SUFFIX": "/other/kern.a68", "PA68_SWAP_LINK": sw, "PA68_SWAP_TO": os.path.join(swap, "lib")}
    def swapped(tag):   # the shim did swap: else the case tells nothing
        if not (os.path.islink(sw) and os.readlink(sw) == os.path.join(swap, "lib")):
            bad.append("%s: the shim did not swap the link (it names %s)" % (tag, os.readlink(sw) if os.path.islink(sw) else "nothing"))
    tools = [("", s0)] + ([("S1", os.path.abspath(a.stage1))] if a.stage1 else [])
    run("L1", [os.path.join(s0, "pa68nc"), "-c", lib_parallel, "-o", "parallel.o"], 0)
    run("L2", [os.path.join(s0, "pa68cc"), "-c", lib_parallel, "-o", "parallel.o"], 0)
    run("L4", [os.path.join(s0, "pa68nrun"), "-I", link, prog], 0, "500500.0")
    run("L5", [os.path.join(s0, "pa68run"), prog], 0, "500500.0", extra_env={"PA68_LIB": link})
    run("L6", [os.path.join(s0, "pa68coerce"), os.path.join(link, "..", "lib", "parallel.a68")], 0)
    run("L8", [os.path.join(blink, "stage0", "pa68nc"), "-c", os.path.join(blink, "share", "pa68", "lib", "parallel.a68"), "-o", "parallel.o"], 0)
    run("L10", [os.path.join(s0, "pa68coerce"), "parallel.a68"], 0, cwd=link)
    os.makedirs(os.path.join(root, "L14", "objs"))
    run("L14", ["bash", "-c", "%s -c %s -o objs/parallel.o && %s -I objs %s -o prog && ./prog"
                % (q (os.path.join(s0, "pa68nc")), q (lib_parallel), q (os.path.join(s0, "pa68nc")), q (prog))], 0, "500500.0")
    run("R2", [os.path.join(s0, "pa68nc"), "-c", os.path.join(out_of(os.path.join(s0, "pa68c")), "kern.a68"), "-o", "kern.o"], 3, None, "E-FFI-13")
    for st, d in tools:
        run(st + "L3", [os.path.join(d, "pa68run"), "-I", link, prog], 0, "500500.0")
        run(st + "L7", [os.path.join(d, "pa68i"), "-I", link], 0, "6.0", stdin_file=os.path.join(root, "input.txt"))
        run(st + "L9", [os.path.join(d, "pa68run"), "--standard", istd, prog], 0, "500500.0")
        run(st + "L11", [os.path.join(d, "pa68run"), "--standard", os.path.join(plnk, "standard.a68"), "-I", os.path.join(share, "lib"), prog], 0, "500500.0")
        run(st + "L12", [os.path.join(d, "pa68run"), "--standard", os.path.join("asc", "share", "pa68", "prelude", "standard.a68"), prog], 0, "500500.0", cwd=root)
        # (the working directory is entered before the directory above is shut: a shell, as a user would)
        run(st + "L13", ["bash", "-c", "cd %s && chmod 600 %s && %s --standard prelude/standard.a68 prog.a68; s=$?; chmod 755 %s; exit $s"
                         % (q (os.path.join(shut, "share", "pa68")), q (shut), q (os.path.join(d, "pa68run")), q (shut))], 0, "500500.0", cwd=root, after=shut_on)
        run(st + "L15", [os.path.join(d, "pa68run"), "--standard", os.path.join(symcopy, "prelude", "standard.a68"), prog], 0, "500500.0")
        run(st + "R1", [os.path.join(d, "pa68run"), "-I", via, kprog], 3, None, "E-FFI-13")
        run(st + "R3", [os.path.join(d, "pa68run"), "-I", out_of(os.path.join(d, "pa68run")), kprog], 3, None, "E-FFI-13")
        run(st + "R4", [os.path.join(d, "pa68run"), "--standard", istd, "-I", os.path.join(inst, "lib2"), kprog], 3, None, "E-FFI-13")
        run(st + "R5", [os.path.join(d, "pa68run"), "--standard", nstd, "-I", other, kprog], 3, None, "E-FFI-13")
        run(st + "R6", [os.path.join(d, "pa68i")], 0, None, "E-FFI-13", stdin_file=os.path.join(root, "kinput.txt"), cwd=link)
        run(st + "R7", [os.path.join(d, "pa68run"), "--standard", istd, kprog], 3, None, "E-FFI-13")
        run(st + "R8", [os.path.join(d, "pa68i")], 0, None, "E-FFI-13", stdin_file=os.path.join(root, "kinput.txt"), cwd=inputs)
        run(st + "R8n", [os.path.join(d, "pa68i"), "--native"], 0, None, "E-FFI-13", stdin_file=os.path.join(root, "kinput.txt"), cwd=inputs)
        run(st + "R9", [os.path.join(d, "pa68run"), "--standard", os.path.join("plnk", "standard.a68"), "kprog.a68"], 3, None, "E-FFI-13", cwd=user)
        run(st + "R10", [os.path.join(d, "pa68run"), "--standard", os.path.join(swap, "prelude", "standard.a68"), "-I", sw, kprog], 3, None, "E-FFI-13",
            extra_env=swap_env, before=swapped_from)
        swapped(st + "R10")
    shut_on(); writable_tree(root)
    report_flakes()
    for b in bad: print("LIBLINK FAIL " + b)
    print("liblink: %d runs, %d failed" % (done, len(bad)))
    return 1 if bad else 0

sys.exit(main())
