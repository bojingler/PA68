#!/usr/bin/env python3
"""Runs a program under the native engine with PA68_GC=verbose and checks the collector's report: at least
one collection happened and the peak heap stayed under the bound; the program's status and output must be
as usual (FILE.out).  With --max-walked N the collections walked at most N elements of marked blocks one by one:
a block whose elements hold no pointer is passed over whole (X80), which no output and, on a loaded machine, no
time shows.  With --max-stack-words N they read at most N words of data stacks (X81: a local row of plain elements
lies where no collection reads).  Usage: gc-check.py --engine BIN [--flags "..."] [--max-peak-kib N] [--max-walked N]
[--max-stack-words N] [--max-total-kib N] FILE...  With --max-total-kib N the program allocates at most N KiB in all
(X82: a row lent to a parallel loop is not copied); no collection is asked for then.  With --max-domain-kib D=N (X172c)
the collector's domain D (a device's shared memory) peaked at N KiB at most: its budget binds.  With --thread-caches N
(X229) at most N threads' caches of the collector are registered at the end and none was given back (no thread that
allocated ended): threads of a C library that call back take none."""
import argparse, os, re, subprocess, sys
from limited import run_limited

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--flags", default="")
    ap.add_argument("--max-peak-kib", type=int, default=65536); ap.add_argument("files", nargs="+")
    ap.add_argument("--timeout", type=int, default=600, help="seconds for one program")
    ap.add_argument("--max-walked", type=int, default=None, help="elements the collections may walk one by one")
    ap.add_argument("--max-collections", type=int, default=None, help="collections the run may make (X215: a poll that pays for a request again and again)")
    ap.add_argument("--max-stack-words", type=int, default=None, help="words of data stacks the collections may read")
    ap.add_argument("--max-total-kib", type=int, default=None, help="KiB the program may allocate in all")
    ap.add_argument("--max-domain-kib", action="append", default=[], help="D=N: the peak of the collector's domain D in KiB")
    ap.add_argument("--thread-caches", type=int, default=None, help="(X229) at most N threads' caches registered, none given back")
    a = ap.parse_args()
    bad = 0
    for path in a.files:
        env = dict(os.environ, PA68_GC="verbose")
        proc = run_limited([a.engine] + a.flags.split() + [path], a.timeout, env=env)
        stem = path[:-4]
        expected = open(stem + ".out").read() if os.path.exists(stem + ".out") else None
        m = re.search(r"pa68 gc: (\d+) collections in (\d+) ms, peak heap (\d+) KiB, (\d+) KiB allocated in all(?:, (\d+) elements walked)?(?:, (\d+) words of data stacks read)?", proc.stderr)
        problems = []
        if proc.returncode != 0: problems.append(f"status {proc.returncode}")
        if expected is not None and proc.stdout != expected: problems.append("output differs from the .out file")
        if not m: problems.append("no collector report on stderr")
        else:
            collections, ms, peak, total = (int(x) for x in m.groups()[:4]); walked = m.group(5); stack_words = m.group(6)
            if collections == 0 and a.max_total_kib is None and a.max_collections is None: problems.append("no collection happened")
            if a.max_collections is not None and collections > a.max_collections: problems.append(f"{collections} collections, at most {a.max_collections} expected")
            if a.max_total_kib is not None and total > a.max_total_kib: problems.append(f"{total} KiB allocated in all, at most {a.max_total_kib} expected")
            if peak > a.max_peak_kib: problems.append(f"peak heap {peak} KiB exceeds {a.max_peak_kib} KiB")
            if a.max_walked is not None:
                if walked is None: problems.append("the collector's report does not say how many elements it walked")
                elif int(walked) > a.max_walked: problems.append(f"the collections walked {walked} elements one by one, at most {a.max_walked} expected")
                elif int(walked) < 1: problems.append("the collections walked no element at all: the report counts nothing")
            if a.max_stack_words is not None:
                if stack_words is None: problems.append("the collector's report does not say how many words of data stacks it read")
                elif int(stack_words) > a.max_stack_words: problems.append(f"the collections read {stack_words} words of data stacks, at most {a.max_stack_words} expected")
                elif int(stack_words) < 1: problems.append("the collections read no word of a data stack: the report counts nothing")
        for bound in a.max_domain_kib:
            d, n = bound.split("=")
            dm = re.search(r"pa68 gc: domain " + d + r": peak (\d+) KiB", proc.stderr)
            if not dm: problems.append(f"the collector's report has no domain {d}")
            elif int(dm.group(1)) > int(n): problems.append(f"domain {d} peaked at {dm.group(1)} KiB, at most {n} expected")
        if a.thread_caches is not None:
            tm = re.search(r"pa68 gc: thread caches: (\d+) registered, (\d+) given back", proc.stderr)
            if not tm: problems.append("the collector's report counts no thread caches")
            elif int(tm.group(1)) > a.thread_caches: problems.append(f"{tm.group(1)} thread caches registered, at most {a.thread_caches} expected")
            elif int(tm.group(1)) < 1: problems.append("no thread cache registered: the report counts nothing")
            elif int(tm.group(2)) != 0: problems.append(f"{tm.group(2)} thread caches given back where their threads ended, none expected")
        if problems:
            bad += 1; print(f"GC FAIL {path}: " + "; ".join(problems))
        else:
            print(f"gc: {path}: {collections} collections in {ms} ms, peak heap {peak} KiB of {total} KiB allocated")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
