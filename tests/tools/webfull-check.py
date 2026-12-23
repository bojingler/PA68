#!/usr/bin/env python3
"""webfull-check.py --engine PA68WRUN [--standard FILE] [--gnu-standard FILE] [--jobs N]: a program that uses up the 4 GiB
of the browser's engine ends with status 71 and one line, whatever the length of what it makes.

The interpreter does not collect there, so a loop that makes a string fills the memory, and the last string is asked for
where the address space ends: a sum of an address and a length is 2^32 or more there, a small number in 32 bits.  Which
lengths meet that place depends on how the collector's memory was cut before (without its reserve, `TOP` in
rt/sys/src/gc.rs, some end in a panic and some do not end), so there are many, in even steps through every size
of a run of its granules.  Two programs: one writes a string in a loop, and what came out must be that string over and
over, the last time perhaps a part of it; one makes a string from two in a loop.  Ends with 1 where a run ends otherwise."""
import argparse, concurrent.futures, os, shutil, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import limited   # (the watcher on the memory in use of the programs this tool starts)
threading.stack_size(16 * 1024 * 1024)

STEPS = 48                  # lengths of the first program; every third of them is the second's
LINE = "pa68: error F-resource-exhaustion: out of memory\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--standard", default="rt/prelude/standard.a68")
    ap.add_argument("--gnu-standard", default="rt/prelude/ga68compat.a68"); ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    # (a character takes four bytes; a little less than the step leaves room for the header of a block)
    lengths = [k * (1 << 20) // STEPS - 400 for k in range(1, STEPS + 1)]
    programs = [("written", n, 'BEGIN STRING s = "0123456789" * %d + REPR 10; DO fputs (stdout, s) OD END' % (n // 10)) for n in lengths]
    programs += [("made", n, 'BEGIN STRING s = "0123456789" * %d; STRING t; DO t := s + "x" OD END' % (n // 10)) for n in lengths[2::3]]
    scratch = tempfile.mkdtemp(prefix="webfull-")
    def one(program):
        kind, n, text = program
        d = os.path.join(scratch, "%s%d" % (kind, n)); os.makedirs(d)
        open(os.path.join(d, "prog.a68"), "w").write(text + "\n")
        r = limited.run_limited([a.engine, "--standard", os.path.abspath(a.standard), "--gnu", "--standard", os.path.abspath(a.gnu_standard), "prog.a68"],
                                60, cwd=d, env=dict(os.environ, TMPDIR=d))   # (run_limited gives the program no standard input)
        line = "0123456789" * (n // 10) + "\n"
        right = r.stdout == "" if kind == "made" else r.stdout != "" and (line * (len(r.stdout) // len(line) + 1)).startswith(r.stdout)
        if r.returncode == 71 and r.stderr == LINE and right: return None
        return "a string of %d characters, %s: status %s, %s%s" % (n, kind, r.returncode, " ".join((r.stderr or "nothing on the standard error").split())[:200],
                                                                   "" if right else "; the output is not what the program writes")
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(a.jobs, 8)) as ex: bad = [x for x in ex.map(one, programs) if x]
    shutil.rmtree(scratch, ignore_errors=True)
    for b in bad: print("FAIL " + b)
    print("webfull: %d programs that use up the memory of the browser's engine, %d not ended as they must" % (len(programs), len(bad)))
    limited.report_flakes()
    sys.exit(1 if bad else 0)

if __name__ == "__main__": main()
