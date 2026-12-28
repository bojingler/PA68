#!/usr/bin/env python3
"""vecformat-check.py --build BUILD --record FILE: a table of sites of a format this runtime does not know is no data (the
review of X177a, F9; concept 4.8).  A program with a vector generator of half a megabyte is compiled natively, the
format word of its site's record is made 4 and its element bytes 0 (a table a later release might write), the text is
assembled and linked with the runtime, and the program is run with the simulated device of FILE attached: the layer must
say that it reads the table as no data and place the block as it places one without a table (in the device's shared
memory, D89's default), not by a field of the table it does not know (element bytes 0 would keep it on the host).  And
the same with the format word left at 2, and made 3 (V7a: format 2 with the bodies' verdicts, read as 2): its element bytes
0 do keep the block on the host (the field is read where the format is known).
(V8a) And the entry of a loop's body, which an object made by another release brings with a text of other parameters: of the
format this runtime knows the loop is done on the device, of any other the host does it and the layer does not count it."""
import argparse, os, re, shutil, sys, tempfile, threading
threading.stack_size(16 << 20)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limited import run_limited

PROGRAM = """COMMENT vecformat-check.py: one vector generator of half a megabyte, offered once COMMENT
ACCESS PARALLEL
BEGIN
  VEC [1 : 65536] REAL a;
  FOR i TO 65536 DO a[i] := i OD;
  print ((fixed (sum_real (a), 0, 1), newline))
END
"""

BODY = """COMMENT vecformat-check.py: one loop that a device computes COMMENT
BEGIN
  [] REAL r = DPAR FOR i TO 200000 DO i * 0.5 OD;
  REAL s := 0.0; FOR i TO 200000 DO s +:= r[i] OD;
  print ((fixed (s, 0, 1), newline))
END
"""

def forge(text, fmt, elem):
    """every site record of every table gets the format word fmt and the element bytes elem (None: as written); the count of
    records"""
    lines = text.split("\n"); inside = False; n = 0
    for i, l in enumerate(lines):
        if re.match(r"^pa_vecsites_\d+:$", l): inside = True; continue
        if inside:
            m = re.match(r"^(\s*)\.long 2, (\d+)$", l)
            if m and int(m.group(2)) > 0:
                lines[i] = "%s.long %d, %s" % (m.group(1), fmt, m.group(2))
                q = [x.strip() for x in lines[i + 1].strip()[5:].split(",")]
                lines[i + 1] = "        .quad %s, %s, %s" % (q[0], q[1], q[2] if elem is None else elem); n += 1
            elif not l.strip().startswith((".long", ".quad")): inside = False
    return "\n".join(lines), n

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--record", required=True)
    a = ap.parse_args()
    b = os.path.abspath(a.build); s0, rt = os.path.join(b, "stage0"), os.path.join(b, "rt")
    scratch = tempfile.mkdtemp(prefix="vecformat.", dir=os.environ.get("TMPDIR"))
    src = os.path.join(scratch, "p.a68"); open(src, "w").write(PROGRAM)
    p = run_limited([os.path.join(s0, "pa68c"), "--native", "-o", os.path.join(scratch, "p.s"), src], 600, cwd=scratch)
    if p.returncode != 0: print("vecformat: the compilation ended with %d: %s" % (p.returncode, (p.stderr or "")[-300:])); return 1
    text = open(os.path.join(scratch, "p.s")).read()
    failures = []
    for fmt, where, said in ((4, "shared memory", r"a table of format 4, read as no data"), (2, "the host's memory", None), (3, "the host's memory", None)):
        forged, n = forge(text, fmt, 0)
        if n != 1: failures.append("format %d: %d site records forged, 1 expected" % (fmt, n)); continue
        s = os.path.join(scratch, "f%d.s" % fmt); exe = os.path.join(scratch, "f%d" % fmt); open(s, "w").write(forged)
        p = run_limited(["bash", "-c", 'cc -c "$1" -o "$2.o" && cc "$2.o" "$3/pa68main.o" "$3/libpa68rt.a" "$3/libpa68sys.a" "$3/pa68start.o" -lm -lpthread -ldl -o "$2"',
                         "x", s, exe, rt], 600, cwd=scratch)
        if p.returncode != 0: failures.append("format %d: the link ended with %d: %s" % (fmt, p.returncode, (p.stderr or "")[-300:])); continue
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
        env.update({"PA68_VEC": "sim:" + os.path.abspath(a.record), "PA68_VEC_TUNE": "attach=wait", "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "1",
                    "PA68_VEC_MEMORY": "32M", "PA68_DEVICES": os.path.join(s0, "pa68devices")})
        p = run_limited([exe], 120, env=env, cwd=scratch)
        if p.returncode != 0 or p.stdout != "2147516416.0\n":
            failures.append("format %d: status %d, output %r" % (fmt, p.returncode, p.stdout[:80])); continue
        if not re.search(r"pa68 vec: site \S* ?at \S*: 1 blocks, 524288 bytes in " + re.escape(where) + "$", p.stderr, re.M):
            failures.append("format %d with element bytes 0: the block is not in %s: %s" % (fmt, where, " | ".join(l for l in p.stderr.split("\n") if "blocks" in l)))
        if said and not re.search(said, p.stderr):
            failures.append("format %d: the report does not say %r" % (fmt, said))
    # (V7a) the scheduler reads the table where the layer gives it the block (element bytes as written): its place line says
    # what it knows, the site's facts for formats 2 and 3, nothing for 4 (PA68_VEC_VERBOSE=2)
    for fmt, known in ((2, 1), (3, 1), (4, 0)):
        forged, n = forge(text, fmt, None)
        if n != 1: failures.append("format %d, bytes kept: %d site records forged, 1 expected" % (fmt, n)); continue
        s = os.path.join(scratch, "k%d.s" % fmt); exe = os.path.join(scratch, "k%d" % fmt); open(s, "w").write(forged)
        p = run_limited(["bash", "-c", 'cc -c "$1" -o "$2.o" && cc "$2.o" "$3/pa68main.o" "$3/libpa68rt.a" "$3/libpa68sys.a" "$3/pa68start.o" -lm -lpthread -ldl -o "$2"',
                         "x", s, exe, rt], 600, cwd=scratch)
        if p.returncode != 0: failures.append("format %d, bytes kept: the link ended with %d: %s" % (fmt, p.returncode, (p.stderr or "")[-300:])); continue
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
        env.update({"PA68_VEC": "sim:" + os.path.abspath(a.record), "PA68_VEC_TUNE": "attach=wait", "PA68_VEC_CACHE": "off", "PA68_VEC_VERBOSE": "2",
                    "PA68_VEC_MEMORY": "32M", "PA68_DEVICES": os.path.join(s0, "pa68devices")})
        p = run_limited([exe], 120, env=env, cwd=scratch)
        if p.returncode != 0 or p.stdout != "2147516416.0\n":
            failures.append("format %d, bytes kept: status %d, output %r" % (fmt, p.returncode, p.stdout[:80])); continue
        places = re.findall(r"pa68 sched: place site=\S+ known=(\d+) ", p.stderr)
        if not places or any(int(k) != known for k in places):
            failures.append("format %d, bytes kept: the scheduler places with known=%s, %d expected" % (fmt, ",".join(places) or "(no place line)", known))
    src = os.path.join(scratch, "b.a68"); open(src, "w").write(BODY); s = os.path.join(scratch, "b.s")
    p = run_limited([os.path.join(s0, "pa68c"), "--native", "--vec=sim:/dev/null", "-o", s, src], 600, cwd=scratch); text = open(s).read() if p.returncode == 0 else ""
    head = re.compile(r"^( *\.long )2(, 0\n *\.quad [^\n]*\n *\.long [^\n]*\n *\.quad [^\n]*pa_vec_layer$)", re.M); known = len(head.findall(text))
    if known != 1: failures.append("the entry of a body: %d of format 2 in the text, 1 expected (status %d)" % (known, p.returncode))
    for fmt in (2, 1, 3) if known == 1 else ():
        exe = os.path.join(scratch, "b%d" % fmt); open(exe + ".s", "w").write(head.sub(r"\g<1>%d\2" % fmt, text))
        p = run_limited(["bash", "-c", 'cc -c "$1" -o "$2.o" && cc "$2.o" "$3/pa68main.o" "$3/libpa68rt.a" "$3/libpa68sys.a" "$3/pa68start.o" -lm -lpthread -ldl -o "$2"',
                         "x", exe + ".s", exe, rt], 600, cwd=scratch)
        if p.returncode != 0: failures.append("a body's entry of format %d: the link ended with %d: %s" % (fmt, p.returncode, (p.stderr or "")[-300:])); continue
        env = {k: v for k, v in os.environ.items() if not k.startswith("PA68_")}
        env.update({"PA68_VEC": "sim:" + os.path.join(os.path.dirname(os.path.abspath(a.record)), "body_oclc.rec"), "PA68_VEC_TUNE": "attach=wait,offload=always", "PA68_VEC_CACHE": "off",
                    "PA68_MEASURE_NS": "1", "PA68_CHUNK_NS": "1",   # (V8f: the loop is offered however fast the host is)
                    "PA68_VEC_VERBOSE": "1", "PA68_VEC_MEMORY": "32M", "PA68_DEVICES": os.path.join(s0, "pa68devices")})
        p = run_limited([exe], 120, env=env, cwd=scratch); line = re.findall(r"^pa68 vec: bodies (.*)$", p.stderr, re.M)
        if p.returncode != 0 or p.stdout != "10000050000.0\n": failures.append("a body's entry of format %d: status %d, output %r" % (fmt, p.returncode, p.stdout[:80]))
        elif line != (["1: 1 done on a device;"] if fmt == 2 else []): failures.append("a body's entry of format %d: the layer says %r" % (fmt, line))
    shutil.rmtree(scratch, ignore_errors=True)
    if failures:
        print("\n".join(failures)); print("vecformat: %d failures" % len(failures)); return 1
    print("vecformat: a table of an unknown format is no data (the block placed as without a table), one of format 2 or 3 is read; a body's entry of another format is passed over")
    return 0

if __name__ == "__main__":
    sys.exit(main())
