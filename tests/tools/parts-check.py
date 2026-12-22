#!/usr/bin/env python3
"""A recipe that runs parts of a check side by side (tools/parts.sh) and is interrupted leaves nothing running: a Makefile
of the test's own with the Makefile's shell, two parts that each start programs in sessions of their own, the next where one
has ended, as the check tools do, and
  - the interrupt to make's whole process group (what a terminal does), and TERM to make alone: make ends at once with
    a failure, every process of the parts is gone, and so are their temporary files;
  - a recipe that leaves before it has waited for its parts: the same;
  - nothing interrupted: the recipe has the status of each part, and a part's temporary directory is the recipe's.
Then the tree's Makefile: no recipe starts a part in another way (an `&` behind a command).
Usage: parts-check.py [--parts FILE]   (from the tree's root)"""
import argparse, os, re, signal, subprocess, sys, tempfile, time
import limited   # (the watcher on the memory in use of the programs this tool starts)

PROGRAM = "import os, sys, time\nopen(sys.argv[1] + '/' + str(os.getpid()), 'w').close()\ntime.sleep(300)\n"
TOOL = ("import os, subprocess, sys, tempfile, threading\nthreading.stack_size(4 << 20)\ntempfile.mkdtemp(prefix='scratch.')\nopen(sys.argv[1] + '/' + str(os.getpid()), 'w').close()\n"
        "def run():   # one after the other, as a pool of a check tool does\n"
        "    while True: subprocess.Popen([sys.executable, sys.argv[2], sys.argv[1]], start_new_session=True).wait()\n"
        "for _ in range(3): threading.Thread(target=run).start()\n")
BEGUN = 8   # (two tools with three programs each)
RECIPES = """.RECIPEPREFIX := >
SHELL := {tree}/tools/limits.sh
TOOL := {python} {dir}/tool.py {dir}/pids {dir}/program.py
both:
> . {parts}; part $(TOOL); a=$$!; part $(MAKE) -f {dir}/Makefile inner; b=$$!; wait $$a; a=$$?; wait $$b; echo "reached $$a $$?"
inner:
> $(TOOL)
leaves:
> . {parts}; part $(TOOL); part $(TOOL); while [ $$(ls {dir}/pids | wc -l) -lt 8 ]; do sleep 0.1; done; exit 7
statuses:
> . {parts}; part sh -c 'exit 3'; a=$$!; part sh -c 'echo "$$TMPDIR"'; b=$$!; wait $$a; a=$$?; wait $$b; echo "statuses $$a $$?"
"""

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--parts", default="tools/parts.sh"); a = ap.parse_args()
    bad = []
    def alive(pid):
        try: return open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[0] != "Z"
        except OSError: return False
    def run(target, how=None):
        with tempfile.TemporaryDirectory(prefix="pa68partscheck.") as d:
            d = os.path.realpath(d); pids, tmp = d + "/pids", d + "/tmp"; os.mkdir(pids); os.mkdir(tmp)
            for name, text in (("program.py", PROGRAM), ("tool.py", TOOL),
                               ("Makefile", RECIPES.format(tree=os.getcwd(), python=sys.executable, dir=d, parts=os.path.abspath(a.parts)))):
                with open(f"{d}/{name}", "w") as f: f.write(text)
            env = {k: v for k, v in os.environ.items() if k not in ("MAKEFLAGS", "MFLAGS", "MAKELEVEL")}
            p = subprocess.Popen(["make", "--no-print-directory", "-f", d + "/Makefile", target], stdin=subprocess.DEVNULL, stdout=open(d + "/out", "w"),
                                 stderr=subprocess.DEVNULL, start_new_session=True, env=dict(env, TMPDIR=tmp),
                                 preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))   # (a check that runs in the background ignores the interrupt, and hands that on)
            if how is not None:   # both parts and their programs run
                end = time.time() + 60
                while len(os.listdir(pids)) < BEGUN and time.time() < end: time.sleep(0.05)
                if how == signal.SIGINT: os.killpg(p.pid, how)
                else: os.kill(p.pid, how)
            started = time.time()
            try: p.wait(60)
            except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait()
            took = time.time() - started; time.sleep(0.5)
            seen = [int(n) for n in os.listdir(pids)]; left = [n for n in seen if alive(n)]
            for n in left: os.kill(n, signal.SIGKILL)
            with open(d + "/out") as f: out = f.read()
            return p.returncode, out, took, len(seen), len(left), sorted(os.listdir(tmp))
    for what, target, how in (("the interrupt of a terminal", "both", signal.SIGINT), ("TERM to make alone", "both", signal.SIGTERM), ("a recipe that leaves early", "leaves", None)):
        st, out, took, seen, left, files = run(target, how)
        if st == 0 or seen < BEGUN or left or files or took > 30 or "\nreached" in out:
            bad.append(f"{what}: make's status {st} after {took:.0f} s, {seen} processes begun, {left} left, temporary files left: {files}")
    st, out, took, seen, left, files = run("statuses")
    if st != 0 or not re.search(r"/pa68parts\.\w+\n", out) or "\nstatuses 3 0\n" not in out or files: bad.append(f"nothing interrupted: status {st}, {out!r}, temporary files left: {files}")
    lines = open("Makefile").read().replace("\\\n", " ").split("\n")
    for l in lines:
        if l.startswith(">") and re.search(r"(?<![&>|<])&(?![&>\d])", re.sub(r"'[^']*'", "", l)): bad.append("a part started without tools/parts.sh: " + l[:160])
    users = sum(". tools/parts.sh;" in l for l in lines if l.startswith(">"))
    if users == 0: bad.append("no recipe of the Makefile uses tools/parts.sh")
    for b in bad: print("PARTS FAIL " + b)
    if not bad: print(f"parts: an interrupted recipe leaves nothing running (two ways, and one that leaves early); {users} recipes have parts")
    sys.exit(1 if bad else 0)
main()
