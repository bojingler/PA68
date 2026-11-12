#!/usr/bin/env python3
"""ab-check.py: an A/B measurement of code generation settings (plan/x_design.md, slice X7).
Builds one program natively once per configuration (the same source, differing --cpu/--tune options), reports the
text size of each binary and the median wall time of its runs on the given arguments.
Usage: ab-check.py --nc BIN --flags "..." --program FILE [--args "..."] [--repeat N] CONFIG...
       CONFIG is name=options, e.g. base= prefetch=--tune=prefetch budget90=--tune=inline-budget=90"""
import argparse, os, resource, statistics, subprocess, sys, tempfile, time
import limited   # (the watcher on the memory in use of the programs this tool starts)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--flags", default=""); ap.add_argument("--program", required=True)
    ap.add_argument("--args", default=""); ap.add_argument("--repeat", type=int, default=3); ap.add_argument("configs", nargs="+")
    a = ap.parse_args()
    try: resource.setrlimit(resource.RLIMIT_STACK, (resource.RLIM_INFINITY, resource.RLIM_INFINITY))
    except (ValueError, OSError): pass
    rows = []
    with tempfile.TemporaryDirectory() as d:
        for cfg in a.configs:
            name, _, opts = cfg.partition("=")
            exe = os.path.join(d, name or "base")
            build = subprocess.run([a.nc] + a.flags.split() + opts.split() + [a.program, "-o", exe], capture_output=True, text=True)
            if build.returncode != 0:
                print(f"{name}: build failed\n{build.stderr[:400]}"); continue
            size = subprocess.run(["size", exe], capture_output=True, text=True).stdout.splitlines()
            text = int(size[1].split()[0]) if len(size) > 1 else 0
            times = []
            for _ in range(a.repeat):
                t0 = time.perf_counter()
                run = subprocess.run([exe] + a.args.split(), capture_output=True, text=True)
                times.append(time.perf_counter() - t0)
                if run.returncode != 0: print(f"{name}: run status {run.returncode}: {run.stderr[:200]}"); break
            rows.append((name, text, statistics.median(times), min(times)))
    print(f"{'configuration':16} {'text bytes':>11} {'median s':>9} {'best s':>8}")
    for name, text, med, best in rows: print(f"{name:16} {text:11d} {med:9.3f} {best:8.3f}")

if __name__ == "__main__": main()
