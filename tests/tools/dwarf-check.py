#!/usr/bin/env python3
"""Checks the debugging information of a natively compiled program (doc/native.md, slice S5): the DWARF line table
names the source with its lines, every routine has a call frame entry, and gdb stops at a source line with a
backtrace that names the routine and the position.
Usage: dwarf-check.py --nc PA68NC [--flags "..."] --file F.a68 --line N [--symbol TEXT]"""
import argparse, os, re, subprocess, sys, tempfile
import limited   # (the watcher on the memory in use of the programs this tool starts)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nc", required=True); ap.add_argument("--flags", default="")
    ap.add_argument("--file", required=True); ap.add_argument("--line", type=int, required=True)
    ap.add_argument("--symbol", default="pa_r", help="text the stopped frame's name must contain")
    a = ap.parse_args()
    exe = tempfile.mktemp(prefix="pa68dwarf.")
    problems = []
    try:
        r = subprocess.run([a.nc] + a.flags.split() + [a.file, "-o", exe], capture_output=True, text=True)
        if r.returncode != 0: problems.append("compilation failed: " + r.stderr.strip()[:200])
        else:
            base = os.path.basename(a.file)
            lines = subprocess.run(["objdump", "--dwarf=decodedline", exe], capture_output=True, text=True).stdout
            nlines = len([l for l in lines.splitlines() if l.startswith(base) and re.search(r"\s\d+\s+0x", l)])
            if nlines < 10: problems.append(f"line table has {nlines} entries for {base}")
            frames = subprocess.run(["readelf", "-wF", exe], capture_output=True, text=True).stdout
            nfde = frames.count(" FDE ")
            routines = len(re.findall(r"^pa_r\d+", open(exe + ".s").read(), re.M)) if os.path.exists(exe + ".s") else 0
            if nfde < max(routines, 1): problems.append(f"{nfde} frame entries for {routines} routines")
            g = subprocess.run(["gdb", "-batch", "-ex", f"break {base}:{a.line}", "-ex", "run", "-ex", "bt 1", exe],
                               capture_output=True, text=True, timeout=120)
            out = g.stdout + g.stderr
            m = re.search(r"#0\s+(?:0x[0-9a-f]+ in )?(\S+) \(.*\) at (\S+):(\d+)", out)
            if not m: problems.append("gdb did not stop at a source line: " + out.strip().replace("\n", " | ")[-300:])
            else:
                name, where, line = m.group(1), m.group(2), int(m.group(3))
                if a.symbol not in name: problems.append(f"frame {name} does not name {a.symbol}")
                if os.path.basename(where) != base or line != a.line: problems.append(f"stopped at {where}:{line}")
        if problems: print(f"DWARF FAIL {a.file}: " + "; ".join(problems))
        else: print(f"dwarf: {a.file}: {nlines} line entries, {nfde} frame entries, gdb stops in {name} at {base}:{line}")
    finally:
        for f in (exe, exe + ".s", exe + ".o"):
            if os.path.exists(f): os.remove(f)
    sys.exit(1 if problems else 0)

if __name__ == "__main__":
    main()
