#!/usr/bin/env python3
"""declinecost-check.py --build STAGE0 [--table]: what a loop pays that every device declines.

Most DPAR FOR loops of a program are short, and the model of devices says no to them.  The question itself must cost
little, and what it costs must not grow much with every device of the list: each offers a time, and with two of them or
more it is also asked whether they would have the loop done sooner together.  Counted are the instructions of a loop of
twenty iterations (tests/tools/steps.py), with a list of simulated devices whose launches take ten seconds, against the
same loop where no device is ever asked (offload=never).

Bounded are the instructions that one, two and three such devices add: 2400, 4600 and 5900 as measured.  Seven hundred
of them, 1100 and 1300 are what the loop learns from its turns: the factor of every side looked up, the loop counted
among those on the pool and its turn's end noted, where the next result is made, and with two devices and more the
division as one side of the choice.  A rate looked up by its name in a device's record costs a thousand each time:
with ten and more of them a device it was 15 600, 49 600 and 73 700.  The tool looks into the layer's report whether every loop was really asked for: a device
whose facts were not verified is passed over, and costs nothing.

--table prints the counts and passes."""
import argparse, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steps

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
PROGRAM = steps.LINK + "BEGIN\n" + steps.PROLOGUE + """  HEAP [1 : 100] REAL a; FOR i TO 100 DO a[i] := i OD; REAL sink := 0.0;
  PROC loop = VOID: BEGIN [] REAL r = DPAR FOR i TO 20 DO a[i] * 2.0 + 1.0 OD; sink +:= r[20] END;
  TO 20 DO loop OD; TO 2 DO count ("nothing", VOID: SKIP); count ("loop", loop) OD;
  print ((fixed (sink, 0, 1), newline))
END
"""
BOUND = {1: 3200, 2: 6000, 3: 7700}

def record(path, n):   # n devices of tests/vec/records/body_two.rec's first, whose launches take ten seconds
    text = open(os.path.join(ROOT, "tests/vec/records/body_two.rec"), encoding="utf-8").read()
    head, rest = text.split("[device]\n", 1); first = re.sub(r"^rate\.launch_lat = .*$", "rate.launch_lat = 10", rest.split("[device]\n")[0], flags=re.M)
    assert "rate.launch_lat = 10\n" in first
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "".join("[device]\n" + re.sub(r"^(uuid = .*)-\w+$", r"\1-%012d" % (900 + i), first, flags=re.M) for i in range(n)) + "[host]\n" + text.split("[host]\n")[1])

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", required=True); ap.add_argument("--table", action="store_true"); a = ap.parse_args(); bad = 0
    with tempfile.TemporaryDirectory(prefix="declinecost.") as d:
        env = {"PA68_DEVICES": a.build + "/pa68devices", "PA68_VEC_CACHE": "off", "PA68_VEC_MEMORY": "64M", "PA68_WORKERS": "1", "PA68_VEC_VERBOSE": "1"}
        try:
            s = steps.Steps(d); exe = s.compiled(a.build + "/pa68nc --gnu --vec=sim:/dev/null", "declinecost", PROGRAM); got = {}
            for n in (0, 1, 2, 3):   # (0: one device that is never asked)
                rec = "%s/%d.rec" % (d, n); record(rec, max(n, 1)); e = dict(env, PA68_VEC="sim:" + rec, PA68_VEC_TUNE="attach=wait,offload=" + ("model" if n else "never"))
                got[n] = s.cases([exe], e)["loop"][0]
                m = re.search(r"^pa68 vec: bodies (\d+): (\d+) (\S.*?);$", s.report, re.M)
                if not m or m.group(1) != m.group(2) or m.group(3) != ("the model chose the host" if n else "offload=never"): raise steps.Failed("%d devices: the loops were not all %s: %s" % (n, "declined by the model" if n else "kept from the device", m and m.group(0)))
            for n in BOUND:
                more = got[n] - got[0]
                print("declinecost: %d device%s that decline%s a loop of 20 iterations add%s %d instructions to its %d (bound %d)" % (n, "" if n == 1 else "s", "s" if n == 1 else "", "s" if n == 1 else "", more, got[0], BOUND[n]))
                if more > BOUND[n] and not a.table: bad += 1; print("FAIL declinecost: %d devices: %d instructions, more than %d" % (n, more, BOUND[n]))
        except steps.NotHad as e: steps.not_had("declinecost", e); return 0
        except steps.Failed as e: print("FAIL declinecost: %s" % e); return 1
    print("declinecost: %d failures" % bad); return 1 if bad else 0

if __name__ == "__main__": sys.exit(main())
