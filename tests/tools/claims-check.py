#!/usr/bin/env python3
"""The claim of the pool's helped computation in a division of the layer of devices, and the layer's collections, read
from the source (X177f; its review's F4 and F5; doc/vec/offer.md, "Co-execution").

A division (offer_divided in rt/c/pa68vec.c) claims the pool's helped computation (pa_x_help_claim) for its host part.
Between the claim and its run (pa_x_help_run) nothing may park, wait, collect, plan or return: a long copy asked for
meanwhile runs alone, and a cancellation point there leaves the layer by a jump with the claim held (F4).  Every
collection the layer asks for goes through layer_collect, which takes the collection that is no cancellation point
(pa_x_collect_quiet, whose world stop has none): a cancellation inside a collection of the layer would leave by a jump
what the layer holds at that moment, its held rows, its plan's pins, a division's buffers (F5).  Neither shows in what
a program prints or in a run's values: the first only where another helped computation is asked for in that window, the
second only where a cancellation is owed at the moment the layer collects, and the layer collects where its device's
budget is short, a few microseconds no program can time from outside (the planted defect that made layer_collect the
ordinary collection was missed by every test that runs programs).  So the rules are read from the text:
  - in offer_divided the moves home of the host part (pa_sched_home_own), their wait (own_moves_end, which parks), the
    plan (pa_sched_plan_own) and its collection (layer_collect) stand before the claim;
  - between the claim and the run there is no return, wait, park, collection, plan, stress point or loss;
  - every collection in rt/c/pa68vec.c (a call pa_x_collect ()) stands in layer_collect, which takes pa_x_collect_quiet;
  - pa_x_collect_quiet (rt/c/pa68native.c) is the collection with pa_x_stop_world_quiet, which is the bare world stop of
    rt/c/pa68par.c (stop_world): neither that, nor the collection's own body, nor the world's resumption has a
    cancellation point.
--self-test plants a defect of each rule into the texts read (in memory) and wants every one refused, the texts as they
are passing.  Usage: claims-check.py [--tree DIR] [--self-test]   (DIR: the tree, by default the working directory).
Prints one line; status 1 where a rule does not hold."""
import os, re, sys

def body_of(text, head):
    i = text.index(head)
    return text[i:text.index("\n}\n", i)]

def check(vec, nat, par):
    """the rules' failures in the three texts (none: [])"""
    bad = []
    try: body = body_of(vec, "static int64_t offer_divided(")
    except ValueError: return ["rt/c/pa68vec.c: no offer_divided"], 0, 0
    if "pa_x_help_claim()" not in body or "pa_x_help_run(" not in body: return ["offer_divided: no claim, or no run"], 0, 0
    claim = body.index("pa_x_help_claim()")
    run = body.find("pa_x_help_run(", claim)
    if run < 0: return ["offer_divided: no run behind the claim"], 0, 0
    for before in ("pa_sched_home_own(", "own_moves_end(", "pa_sched_plan_own(", "layer_collect()"):
        if before not in body[:claim]: bad.append("offer_divided: %s does not stand before the claim" % before)
    window = body[claim:run]
    for forbidden in ("return", "pa_x_wait_begin", "pa_x_collect", "pa_x_collect_quiet", "layer_collect", "stress_point", "met_loss",
                      "pa_sched_plan", "park", "piece_wait", "be->wait", "own_moves_end", "home_for_host", "pa_sched_home_own"):
        if re.search(r"(?<![\w>])" + re.escape(forbidden) + r"\b", window): bad.append("offer_divided: %s between the claim and its run" % forbidden)
    calls = [m.start() for m in re.finditer(r"\bpa_x_collect\(\)", vec)]
    if "static void layer_collect(void)" not in vec: return bad + ["rt/c/pa68vec.c: no layer_collect"], len(calls), len(window)
    lc = vec.index("static void layer_collect(void)"); lc_end = vec.index("\n", lc)
    for c in calls:
        if not (lc <= c < lc_end): bad.append("rt/c/pa68vec.c: a collection not through layer_collect (line %d)" % (vec.count("\n", 0, c) + 1))
    if not re.search(r"\bpa_x_collect_quiet\(\)", vec[lc:lc_end]): bad.append("layer_collect does not take the quiet collection")
    if not re.search(r"void pa_x_collect_quiet\(void\) \{ collect_with\(pa_x_stop_world_quiet\); \}", nat):
        bad.append("rt/c/pa68native.c: pa_x_collect_quiet is not the collection with the quiet world stop")
    try:
        cw = body_of(nat, "static void collect_with(int (*stop)(void)) {")
        if re.search(r"\bpa_x_cancel_poll\b|\blongjmp\b", cw): bad.append("rt/c/pa68native.c: the collection's body has a cancellation point")
    except ValueError: bad.append("rt/c/pa68native.c: no collect_with")
    if not re.search(r"int pa_x_stop_world_quiet\(void\) \{ return stop_world\(\); \}", par):
        bad.append("rt/c/pa68par.c: pa_x_stop_world_quiet is not the bare world stop")
    for head in ("static int stop_world(void) {", "void pa_x_resume_world(void) {"):
        try:
            b = body_of(par, head)
            if re.search(r"\bcancellation_point\b|\bpa_x_cancel_poll\b|\blongjmp\b", b): bad.append("rt/c/pa68par.c: %s has a cancellation point" % head.split("(")[0].split()[-1])
        except ValueError: bad.append("rt/c/pa68par.c: no %s" % head)
    return bad, len(calls), len(window)

# (each rule's defect, planted into the texts read: file, the text, what takes its place)
PLANTS = [
    ("layer_collect takes the ordinary collection (F5)", "vec", "if (pa_x_collect_quiet) pa_x_collect_quiet(); else pa_x_collect();", "pa_x_collect();"),
    ("a collection of the layer beside layer_collect", "vec", "static void layer_collect(void)", "static void another_collect(void) { pa_x_collect(); }\nstatic void layer_collect(void)"),
    ("the claim before the moves home (F4)", "vec", "  long hcomp = 0; void *hmark = NULL; int hr = sched ? pa_sched_home_own(", "  (void)pa_x_help_claim();\n  long hcomp = 0; void *hmark = NULL; int hr = sched ? pa_sched_home_own("),
    ("the wait for the moves home between the claim and the run (F4)", "vec", "    int c = pa_x_help_claim();", "    int c = pa_x_help_claim(); hr = own_moves_end(best, hmark, hr);"),
    ("a wait between the claim and the run (F4)", "vec", "    int c = pa_x_help_claim();", "    int c = pa_x_help_claim(); pa_x_wait_begin(); pa_x_wait_end();"),
    ("a collection between the claim and the run (F4)", "vec", "    int c = pa_x_help_claim();", "    int c = pa_x_help_claim(); layer_collect();"),
    ("the quiet collection with the ordinary world stop", "nat", "void pa_x_collect_quiet(void) { collect_with(pa_x_stop_world_quiet); }", "void pa_x_collect_quiet(void) { collect_with(pa_x_stop_world); }"),
    ("the quiet world stop with a cancellation point", "par", "int pa_x_stop_world_quiet(void) { return stop_world(); }", "int pa_x_stop_world_quiet(void) { cancellation_point(); return stop_world(); }"),
    ("a cancellation point in the world stop itself", "par", "static int stop_world(void) {\n", "static int stop_world(void) {\n  cancellation_point();\n"),
    ("a cancellation point in the world's resumption", "par", "void pa_x_resume_world(void) {", "void pa_x_resume_world(void) { cancellation_point();"),
]

def main():
    args = sys.argv[1:]; tree = "."; self_test = False
    while args:
        a = args.pop(0)
        if a == "--tree" and args: tree = args.pop(0)
        elif a == "--self-test": self_test = True
        else: print("claims-check: usage: claims-check.py [--tree DIR] [--self-test]", file=sys.stderr); return 2
    texts = {k: open(os.path.join(tree, "rt/c", f)).read() for k, f in (("vec", "pa68vec.c"), ("nat", "pa68native.c"), ("par", "pa68par.c"))}
    bad, ncalls, nwin = check(texts["vec"], texts["nat"], texts["par"])
    print("claims-check: %d calls of pa_x_collect in the layer, the window between the claim and the run %d characters: %s" %
          (ncalls, nwin, "every rule holds" if not bad else "; ".join(bad)))
    if bad: return 1
    if self_test:
        missed = []
        for name, f, old, new in PLANTS:
            if texts[f].count(old) != 1: print("claims-check: --self-test: the place of %r is found %d times" % (name, texts[f].count(old))); return 1
            t = dict(texts); t[f] = t[f].replace(old, new)
            if not check(t["vec"], t["nat"], t["par"])[0]: missed.append(name)
        if missed: print("claims-check: --self-test: not refused: " + "; ".join(missed)); return 1
        print("claims-check: --self-test: %d planted defects, every one refused" % len(PLANTS))
    return 0

if __name__ == "__main__":
    sys.exit(main())
