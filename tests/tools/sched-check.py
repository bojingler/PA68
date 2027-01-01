#!/usr/bin/env python3
"""sched-check.py LOG...: the second implementation of the scheduler of shared memory (X177c; plan/x177_design.md 4;
rt/c/pa68vec_sched.c).  A placement shows in no value, so the scheduler's decisions are read from its log
(PA68_VEC_VERBOSE=2, PA68_VEC_LOG=FILE: a line an event or a decision, with its inputs) and made again here by the rules
the design writes, from the inputs of the log alone: the device's facts at the adoption, the arenas, the units made and
freed, the granules a freed block gives back (those wholly inside the storage it owns), the working sets of the
computations and whether they ended well, the collector's count of what a domain took since the last collection, the
status of every move, and the sim's own lines (`pa68 sim:`): its answers to `where`, which are the only source of a
refresh here (the scheduler's refresh lines are judged by them, never taken as input), the advice it took (a read copy is
never believed where the sim's advice is withdrawn: the second review's N2; every withdrawal the scheduler reports follows
the sim's own line of it, where the adoption names the sim as the backend: the third review's M1), and what a loss took,
against which the belief of a lost device is judged.  At a plan that finds no room after every candidate the scheduler asks `where` of the
whole device (beyond-check) and the belief is held against those answers: a granule believed on the device, pinned by no
computation, whose move has run and that lies at home is invariant 3 broken (the second review's N3), judged apart from
the rules of the lists that the replay mirrors.  It fails where the log decides otherwise in either direction, on a line
it cannot read, and where the inputs contradict each other.  One input is taken on trust: the collector's answer at a
loss whether a block is live (`live=` of a lost-check line); no log line can say otherwise, and an altered flag passes.

The rules (as built after the second review of X177b+c): placement (4.3); the plan (4.4: W's units asked where they lie,
every one, in chunks; a granule whose last move is not settled keeps its belief; beyond the budget beside the granules
pinned, each once; dead granules first, home in runs; a collection where the domain took at least the shortfall, then
the candidates in the order of their eight lists (a unit with a granule believed on the device that no pin holds and W does
not need: X177d), each asked where it lies when it comes up and sent home only while the room is still short behind that
answer (the third review's E1); no pinned granule moves home; the moves of what is not on the device, a read copy where the advice is in force and W writes the granule not, the
units on the granules a move takes listed by their last use; the pins per granule); behind it (pins, with advice nobody
asks for withdrawn at a granule's last unpin; last uses, the moves settled, what it wrote exclusive on the device; a
result below `return` home, a map's unit kept, a sum's dropped; the return rule by the granules the host took in the last pass, else those
returned the last time, the whole unit where they are more than half, nothing where nothing is known (but a unit of at
most 16 granules whole at its first return; X177d: what goes home is what the host took in two passes in a row, a probe
at intervals judges each granule sent home, and a return is made only where it pays by the device's facts against the
host's faults it spares); read-mostly advice
on a value the host has taken home, ended where its unit is freed or its copies are dropped, withdrawn from the granules
no other advised unit lies on and nothing pins; a stale entry of the collector's goes as a freed unit does, its advice
ended first: the third review's R1); the host's work; a loss (4.9: the units believed on the device alone,
each asked where once more, and the live ones end the program; with the sim's answers the belief must be what the loss
took).  (X226) A move that meets the lost device (status 3) ends the work it belongs to: the plan, the rules behind a
computation (the units after the lost one get nothing, a map's result below `return` included: lostmany's "the rules
return unit U (result) first" was this judge's), the host's work and a division's host part (the units after it stay).
The working set of a computation is the plan-begin line's, and the plan line and the after line name the one they were
given: where they differ, the caller's working set changed under the scheduler (a defect outside every rule, told as
such: before X198 a stop on a worker wrote over an offer's frame on the main thread's stack, and this judge reported
"settled k=K: the rules unpin unit U first").

  (X177f) A division between a device and the host (plan/x177_design.md 5.2) is made again from the model: the facts of
  the adoption (devfacts, hostfacts), the moves the model read (moves tag=T: made again from the beliefs at that line),
  the history of a class (made again from the measured ends of its last division, which are facts of the run, as are
  the workers idle at the decision and the pool's count); the whole times, the terms, the share, the cut (a map at a
  granule boundary of every operand and of the result in shared memory, else not divided; a sum at a node of the
  tree), the decision, the run's nodes and the corrections must be what the lines say, and every division decided must
  end.  (V8a) Of a body's launch that marked iterations (redo: their number and the least) only the granules of its result that
  the host writes come home, behind the computation's end and under its number, by the same lines: 32 ranges at most, rising,
  within the result, from the least mark on, with room for every mark; all of the rest, where the marks were too many.
  Of a division's host part only the granules of its ranges come home (host-part, home-part), none of them goes
  back to the device by the division's plan, and the pool's helped computation is claimed behind both (split-claim).

  --self-test LOG [KIND]   the log is altered (a placement turned, an eviction dropped, a move added, an eviction's unit
                    changed, a return dropped, a sim's answer turned, the sim's line of a withdrawal deleted) and each
                    must fail; the log itself must pass (with KIND only the alterations whose name begins so, which
                    the log must allow)"""
import bisect, copy, math, re, struct, sys

# ---- (V8h) what a loop learns from its turns, written from the rules in doc/vec/place.md, not from the runtime's text ----
def f32(x): return struct.unpack("f", struct.pack("f", x))[0]
class Learnt:
    """for (entry, size, side) the last twelve factors, the newest first, and the loop's time at which the side was asked last; for (entry, size) the side that has the loop and its time (ns)"""
    MARGIN, KEEP, SHARE, LEAST, AHEAD, PART, DIVIDED = 1.5, 1.1, 32, 4, 1024, 17, 27
    def __init__(self): self.turns, self.asked, self.held, self.time, self.sizes, self.there, self.lost, self.price, self.sign, self.noted, self.each = {}, {}, {}, {}, {}, set(), {}, {}, {}, set(), {}
    @staticmethod
    def size(count): return (count.bit_length() - 1) // 2 if count > 0 else 0
    def first(self, e, count, each, behind):   # what the first iterations took: behind a wait for a device the lesser of the figures of the last two turns without one, where that is less
        at = (e, self.size(count)); was = self.each.get(at, [])
        if behind: return min(was) if was and min(was) * 1.01 < each else each
        if at in self.noted and each > 0: self.each[at] = ([struct.unpack("<f", struct.pack("<I", (struct.unpack("<I", struct.pack("<f", each))[0] + 0x8000 >> 16) << 16))[0]] + was)[:2]   # (kept in 16 bits)
        return each
    @staticmethod
    def kept(k):   # as the table keeps a factor: to a 32nd of an octave, from 2^-12 to the last step below 2^20, each step in 28 bits
        k *= 1.0108892860517005; m, e = math.frexp(k); m, e = m * 2, e - 1; at = lambda i: 1 + round((2.0 ** (i / 32.0) - 1) * 2 ** 28) / 2 ** 28
        return 2.0 ** -12 if not k > 0 or e < -12 else 2.0 ** 19 * at(31) if e > 19 else 2.0 ** e * at(next(i for i in range(31, -1, -1) if m >= at(i)))
    @staticmethod
    def mean(v):   # one turn and what the side began with, or two turns: the lesser.  Else the average, the dearest as the next to it; at least the least of the last three, and half the lesser of the last two
        if len(v) < 3: return min(v)
        o = sorted(v); return max((sum(o[:-1]) + o[-2]) / len(v), min(v[:3]), min(v[:2]) / 2)
    def known(self, e, z, side): v = self.turns.get((e, z, side)); return None if v is None else self.mean(v[1])
    def note(self, at, start, k, tried):   # (whether what it began with is there still, the factors)
        was = self.turns.get(at)
        if was is None or tried and k * self.KEEP < self.mean(was[1]): self.turns[at] = (True, [self.kept(k), self.kept(start if was is None else k)])
        else: self.turns[at] = (False, ([self.kept(k)] + (was[1][:1] if was[0] else was[1]))[:12])
    def nearest(self, e, z, side):
        have = [q for q in self.sizes.get((e, side), ())]
        return self.known(e, min(have, key=lambda q: (abs(q - z), q > z)), side) if have else None
    def start(self, e, loop, z, side):
        if side == self.DIVIDED: return 1.0   # (V8h4: its forecast is made of the parts' factors)
        k = self.nearest(e, z, side)
        if self.PART <= side < self.DIVIDED: own = 2 + 2 * (side - self.PART); return k if k is not None else self.start(e, loop, z, own) if self.known(e, z, own) is None else self.known(e, z, own)
        if k is None and loop != e: k = self.nearest(loop, z, side)
        for of in (e, loop):
            if k is None and side != 0: k = min((self.nearest(of, z, o) for g, o in self.sizes if g == of and o not in (0, side) and o < self.PART), default=None)
        return max(k, 1.0) if k is not None else 1.0
    def choose(self, e, loop, count, sides, prices={}):   # sides: (side, ahead, alone, count), the host first; prices: of the builds that a side needs; the side, whether it is a try, every side's factor
        z = self.size(count); all_ = [s[0] for s in sides]; held = self.held.get((e, z)); K = {}; at = {}
        for side, ahead, alone, _ in sides:
            k = self.known(e, z, side); K[side] = self.start(e, loop, z, side) if k is None else k; at[side] = ahead + K[side] * alone
        known = {s: self.known(e, z, s) is not None for s in all_}
        devs = [(at[s] * (1 if s == held else self.KEEP), c, i, s) for i, (s, _, _, c) in enumerate(sides) if s != 0]
        dev = min(devs)[3]; best = 0
        if known[0] and known[dev]: takes = not at[0] * self.KEEP < at[dev] if held not in (None, 0) else at[dev] * self.KEEP < at[0]
        else: takes = at[dev] * self.MARGIN < at[0]
        if takes: best = dev
        now = self.time.get((e, z), 0); ask = []; shared = len(sides) > 2 and self.asked.get((e, z, self.DIVIDED), 0) > now   # (the division is being tried: it has the devices)
        for i, (s, ahead, alone, _) in enumerate(sides):
            if s in (best, held) or s != 0 and not (ahead + alone) * self.MARGIN < at[best] or shared and 0 < s < self.PART and s % 2 == 0: continue
            loss = max(at[s] + ahead + prices.get(s, 0.0) - at[best], at[best] / self.LEAST); was = self.asked.setdefault((e, z, s), 0)
            if now > was and float(now - was) * 1e-9 >= loss * self.SHARE: ask.append((loss, i, s))
        if ask: loss, _, s = min(ask); self.asked[(e, z, s)] = now + int(min(loss * self.AHEAD * 1e9, 1e17)); return s, 1, K
        self.noted.add((e, z))
        if best != held:
            if held is not None and (e, z, held) in self.asked: self.asked[(e, z, held)] = now
            self.held[(e, z)] = best
        return best, 0, K
    # (V8h4) a division's own factor holds for the devices that shared the loop, and while their factors make the forecast as long as then, by a tenth either way
    def division(self, e, count, sign):
        at = (e, self.size(count), self.DIVIDED); was = self.sign.get(at)
        if at in self.turns and (was is None or was[0] != sign[0] or not (sign[1] < was[1] * self.KEEP and was[1] < sign[1] * self.KEEP)): del self.turns[at]; self.sizes.get((e, self.DIVIDED), set()).discard(self.size(count))
    def divided(self, e, count, sign): self.sign[(e, self.size(count), self.DIVIDED)] = sign
    def part(self, e, loop, count, side, start, foreseen, took):   # one device's part: its factor, and no time of the loop's
        if foreseen > 0 and took > 0:
            z = self.size(count); had = self.time.get((e, z)), self.asked.get((e, z, side), 0); self.turn(e, loop, count, side, start, foreseen, took, False); self.asked[(e, z, side)] = had[1]
            if had[0] is None: del self.time[(e, z)]
            else: self.time[(e, z)] = had[0]
    def ended(self, e, count, side):
        z = self.size(count)
        if (e, z, side) in self.asked: self.asked[(e, z, side)] = self.time.get((e, z), 0)
    # (V8h3) the build of a text: 2.5 ms a kilobyte or what the record says, times the mean of what the device's last two builds took over that
    def build_price(self, D, n, start): v = self.price.get(D); return float(n) / 1024 * start * ((v[0] + v[1]) / 2 if v else 1)
    def built(self, e, D, n, start, took, taken):   # (a text that the driver refused says nothing of what one costs)
        self.there.add((e, D)); k = None if not taken else took / (float(n) / 1024 * start) if n > 0 and start > 0 and took > 0 else None
        if k: was = self.price.get(D); self.price[D] = (f32(was[1] if was else k if k > 3 or k < 1.0 / 3 else 1), f32(k))
    def pays_build(self, e, D, gain, price):
        if gain < price:
            if not gain > 0: return False
            g = self.lost[(e, D)] = self.lost.get((e, D), 0) + int(gain * 1e9)
            if g < int(price * 1e9): return False
        self.paid(e); return True
    def paid(self, e):   # a text is built: what was lost was lost for want of any
        for k in self.lost:
            if k[0] == e: self.lost[k] = 0
    def look(self, e, loop, count, sides, prices={}): return copy.deepcopy(self).choose(e, loop, count, sides, prices)   # what would be chosen, nothing noted
    def would(self, e, loop, count, sides):
        side, _, K = self.look(e, loop, count, sides); return next(a + K[s] * t for s, a, t, _ in sides if s == side)
    def turn(self, e, loop, count, side, start, foreseen, took, tried):
        if not (foreseen > 0 and took > 0):
            if tried: self.ended(e, count, side)
            return
        if not start: start = self.start(e, loop, self.size(count), side)
        z = self.size(count); k = min(max(took / foreseen, 1e-6), 1e6); now = self.time[(e, z)] = self.time.get((e, z), 0) + int(took * 1e9) + 1
        self.asked.setdefault((e, z, side), 0); self.note((e, z, side), start, k, tried); self.noted.add((e, z))
        self.sizes.setdefault((e, side), set()).add(z)
        if tried: self.asked[(e, z, side)] = now
        if loop != e: self.turns[(loop, z, side)] = (True, [self.kept(k)] * 2); self.asked.setdefault((loop, z, side), 0); self.sizes.setdefault((loop, side), set()).add(z)

class Fail(Exception): pass
LOST = 3   # (PA_VEC_LOST: a move refused by a lost device ends the batch it belongs to)
READ_MOSTLY = 1   # (PA_VEC_ADV_READ_MOSTLY)
RETURN_FIRST = 16 # (a unit of at most this many granules goes home whole at its first return where nothing is known)
PROBE_CAP = 8     # (the review of X177d, C1) the return rule's probe interval doubles up to this many returns
PIECE_LEAF = 16384 # (X177d) a leaf of the library's kernel: a sum's piece holds one and its slot

def close(x, y):   # (X177f) two doubles of the same arithmetic in C and here, printed with 17 digits
    return x == y or abs(x - y) <= 1e-9 * max(abs(x), abs(y))

def fields(line):
    return dict(m.groups() for m in re.finditer(r"(\w+)=(\S*)", line))   # (a value may be empty: the granules of a row without elements)

class Checker:
    def __init__(self):
        self.devs = {}; self.arenas = {}; self.units = {}; self.bases = []; self.base_unit = {}
        self.sites = {}; self.clock = 0; self.line_no = 0
        self.pending = []      # the moves the rules expect next: (base, bytes, to, why[, as])
        self.plan = None; self.after = None; self.host_w = None; self.lost = None
        self.answers = []      # the sim's answers to `where` since they were last taken: (base, map)
        self.refused = 0       # where refused since then
        self.lost_set = {}     # what a loss took: arena base -> set of granules
        self.placing = None
        self.withdrawn = set() # granules whose advice the sim withdrew since the last line of the scheduler: (arena base, granule)
        self.cuts = {}         # (X177d) the computations cut into pieces in progress, by their first piece: granules so far, the
                               # whole their pieces cover, their piece's size (the review of X177d, S1, S1b)
        self.died = False      # (the review of X177d, O2) a loss ended the program (status 71): the others' work is cut where it stood
        self.ended = None      # (X196) the log's last line: why the run ended and the offers in flight then
        self.beyond_due = None # a plan beyond the room: its beyond-check is the next line of the scheduler
        self.split_devs = {}; self.hostf = None   # (X177f) the facts a division's model reads, by the layer's device numbers
        self.moves_tag = {}    # (X177f) the moves a division's model read: tag -> (moves in, moves home) as the beliefs make them
        self.splits = {}       # (X177f) the divisions decided and not ended: tag -> what their run and end are judged by
        self.split_corr = {}   # (X177f) the history: (0 device / 1 host, skeleton, kind) -> the correction of the class
        self.comp_moves = {}   # (X177f; the review's F2) the moves made, by the number of their computation
        self.redos = {}        # (V8a) the marked launches whose ranges are to come home, by the computation's number
        self.ended_ok = set()  # (V8a) the computations whose end was read well
        self.comp_seen = set() # (X177f; the review's F4) the numbers of the host parts' moves home and of the plans seen
        self.comp_w = {}       # (X177f; the review's F2) the ranges of the host parts' moves home and of the plans, by number
        self.bodyf = {}        # (V9a) every device's facts for the choice, by the layer's numbers
        self.result_tag = {}   # (V9e) a decision's tag -> the moves of its result's block, to the device and home
        self.moves_dev = {}    # (V9a) (tag, the scheduler's device) -> the moves in and home of a loop's ranges
        self.loops = {}        # (V9a) the loops chosen for, by their tag
        self.learnt = Learnt(); self.on_host = 0; self.pool_sum = self.pool_since = 0; self.least_shared = {}; self.firsts = {}; self.running = 0; self.seconds = 0; self.again = self.lies = None; self.looks = {}   # (V11) the second computations that the pool has now; the operands' way back that is being read; (V8h) what the turns told so far teach; the loops that the pool computes now
        self.loads = {}        # (V9a) by the layer's device: tag -> nanoseconds foreseen, of what it has in flight
        self.alive = {}        # (V9a) by the layer's device: when it last showed a sign of life (nanoseconds)
        self.rooms = {}        # (V9a) by the layer's device: tag -> bytes of buffers in memory the scheduler does not plan
        self.placing_due = False   # (V9a) the device that takes VEC storage was set aside, and another has a domain
        self.beyonds = set()   # the plans that found no room
        self.aside = set()     # (V9a) the devices set aside while the log was written
        self.own_of = {}       # (V9a) the buffers the scheduler counts for a launch by copies: computation -> (device, granules)
    def fail(self, what): raise Fail("line %d: %s" % (self.line_no, what))
    # ---- (X177f) co-execution: a division's model made again from the facts of the log (plan/x177_design.md 5.2) ----
    # The facts: every device's (devfacts, by the layer's numbers) and the host's (hostfacts) at the adoption; the moves the
    # model read, made again here from the beliefs at the scheduler's line (moves tag=T); the history of a class (the
    # corrections the measured ends of its last division made, from the split-end lines, made again here).  Taken from the
    # log as facts of the run: the idle workers at the claim (w), the pool's workers, the operand's address, the times a
    # division measured.  Everything else is made again and must be what the line says: the whole times, the terms, the
    # share, the cut, the decision; the run's cut and nodes; the history's corrections.
    def devfacts(self, f):
        d = {}
        for k, v in f.items():
            try: d[k] = int(v)
            except ValueError: d[k] = float(v)
        self.split_devs[d["dev"]] = d
    def hostfacts(self, f):
        def lst(v): return None if v == "-" else [int(x) for x in v.split(",")]
        self.hostf = {"have": int(f["have"]), "units": int(f["units"]), "b64": lst(f["b64"]), "int": lst(f["int"]), "conv": lst(f["conv"]),
                      "tree": lst(f["tree"]), "b64_1": float(f["b64_1"]), "bw_1": float(f["bw_1"]), "int_1": float(f["int_1"]),
                      "conv_1": float(f["conv_1"]), "b32_1": float(f["b32_1"]), "help": lst(f["help"]), "split": float(f["split"]), "split_mode": int(f["split_mode"])}
    def moves_line(self, f, body):   # (a negative number: the loop's of that number, asked for the place of its next result)
        tag = int(f["tag"])
        if " none" in body: self.moves_tag[tag] = (-1.0, -1.0); self.moves_dev[(tag, int(f["dev"]))] = (-1.0, -1.0, None, 0.0); return
        dev = int(f["dev"]); d = self.devs[dev]; g = d["granule"]; t = h = back = 0.0
        for p, n, wr in self.ranges(f.get("w", "")):
            if p == 0 or n == 0: continue
            b, a, g0, g1 = self.granules(dev, p, n)
            if a is None: continue
            u = self.unit_at(p) if wr else None   # (V9e: a result in memory nobody has used, or where nobody can tell where it lies)
            on = sum(1 for x in range(g0, g1) if a["belief"][x]) * g; off = (g1 - g0) * g - on
            if not off and u is not None and u["unsure"]: t += d["move_lat"]   # (V9e: asked for all the same)
            if off and u is not None and not u["fresh"] and d["renew"]: t += d["renew_lat"] + float(off) / d["renew_bw"]   # (V9e: without their contents)
            elif off: t += d["move_lat"] + float(off) / (d["fresh"] if u is not None and u["fresh"] and d["fresh"] > 0 else d["move_in"])
            if on: h += d["move_lat"] + float(on) / d["move_out"]
            read = self.unit_at(p); s = self.site(read["site"], make=False) if read else None
            if off and not wr and s and s["known"] and s["reads"] > 0: back += d["move_lat"] + float(off) / d["move_out"]   # (V8h2b: what the program reads comes home again)
        if "back" in f and not close(back, float(f["back"])): self.fail("moves tag=%d: the way home of what the program reads is %r, the line has %s" % (tag, back, f["back"]))
        if not (close(t, float(f["t"])) and close(h, float(f["home"]))):
            self.fail("moves tag=%d: the beliefs say %r and %r, the line %s and %s" % (tag, t, h, f["t"], f["home"]))
        self.moves_tag[tag] = (t, h); self.moves_dev[(tag, dev)] = (t, h, self.ranges(f.get("w", "")), back)
    def result_line(self, f):   # (V9e) what a result that is not made yet costs the device, where the collector would put it next
        if "p" not in f:
            if int(f["dev"]) >= 0 and self.devs[int(f["dev"])]["move_in"] > 0: self.fail("result tag=%s: the device has a rate for a move" % f["tag"])
            self.result_tag[int(f["tag"])] = (0.0, 0.0); return
        tag, dev, p, n, used = int(f["tag"]), int(f["dev"]), int(f["p"], 16), int(f["n"]), int(f["used"]); d = self.devs[dev]; g = d["granule"]; ml = max(d["move_lat"], 0.0); h = 0.0
        b, a, g0, g1 = self.granules(dev, p, n) if used and p else (None, None, 0, 0)
        if used and a is None: self.fail("result tag=%d: a used block at %#x, which lies in no arena" % (tag, p))
        if used:
            on = sum(1 for x in range(g0, g1) if a["belief"][x]) * g; off = (g1 - g0) * g - on
            t = (d["renew_lat"] if d["renew"] else ml) + float(min(off, n)) / (d["renew_bw"] if d["renew"] else d["move_in"]) if off else 0.0 if d["tells"] else ml   # (asked for all the same where nobody tells)
            if on and d["move_out"] > 0: h = ml + float(min(on, n)) / d["move_out"]
        else: t = ml + float(n) / (d["fresh"] if d["fresh"] > 0 else d["move_in"])
        if not (close(t, float(f["t"])) and close(h, float(f["home"]))): self.fail("result tag=%d: the beliefs say %r and %r, the line %s and %s" % (tag, t, h, f["t"], f["home"]))
        self.result_tag[tag] = (t, h)
    def at_home(self, dev, p, n):   # (V9e) the host has written there: its granules are at home, but those a computation pins
        b, a, g0, g1 = self.granules(dev, p, n)
        if a is None: return
        for g in range(g0, g1):
            if a["belief"][g] and not a["pins"][g]: self.believe(dev, a, g, 0)
        self.list_units_on(dev, b, g0, g1, False)
    # ---- (V9a) a loop among the devices ----
    # The facts: every device's for copies (bodyfacts), its load as the choice found it (what is in flight on it, by the lines choose, busy
    # and off, must add up to it; how long it has been quiet is the run's), the iterations' time on each without the moves (alone: the
    # body's profile at the device's rates); (V8h) what a turn took, what was taken off it, and how many loops the pool had on average during one
    # of the host's.  Made again: which way a device takes the loop, the copies' and the moves' time, whether it can have it, every side's
    # factor from the turns before, the side chosen, whether that is a try, the device's new load; the rows brought home before copies; the buffers against the budget.
    def bodyfacts(self, f):
        self.bodyf[int(f["dev"])] = {k: float(v) if k in ("bw", "copy_in", "copy_out", "most", "margin", "lat", "r64", "r32", "rint", "rconv", "build") else int(v) for k, v in f.items()}
    # (the review: a log in which devices were left out, or asked wrongly, passed.)  Which devices a loop is asked of: every one that runs bodies
    # (takes: 1 the simulated device's host form, 8 PTX, 16 OpenCL C) with a text of the body's that it takes, in the formats it does exactly, and that is
    # not set aside; which way it takes it: where every range lies in its shared memory (or on the host's, unified), else by copies
    def fits(self, D, L):
        b = self.bodyf[D]; return b["takes"] & L["texts"] != 0 and L["needs"] & ~b["formats"] == 0
    def way_of(self, D, w, apart):
        b = self.bodyf[D]; sd = b["sched"]; texted = b["takes"] & 24 != 0
        if apart: return "-"
        if sd < 0: return "c" if texted and b["buffers"] else "p" if b["unified"] else "-"   # (one with shared memory alone that got none has no way)
        return "p" if all(self.in_domain(sd, r[0]) for r in w if r[1]) else "c" if texted and b["buffers"] else "-"
    # (the runs on two cards: a loop of 100 000 steps an iteration was foreseen as one step.)  A loop's iterations on a device: the profile's one pass at the
    # device's rates, scaled by what an iteration took on the host over the same pass at the host's rates (nominal ones where these are not known)
    @staticmethod
    def mix(prof, r64, r32, rint, rconv, bw):
        t = 0.0
        for n, r in zip(prof, (r64, r32, rint, rconv)):
            if n > 0:
                if r <= 0: return -1.0
                t += n / r
        return -1.0 if bw <= 0 else max(prof[4] / bw, t)
    def host_mix(self, L):
        h = self.hostf; return self.mix(L["prof"], h["b64_1"], h["b32_1"], h["int_1"], h["conv_1"], h["bw_1"]) if h["have"] else -1.0
    def alone_of(self, D, L, one=False):   # (one: an iteration among many)
        b = self.bodyf[D]; p = L["prof"]; dm = self.mix(p[:2] + [p[2] + p[6]] + p[3:], b["r64"], b["r32"], b["rint"], b["rconv"], b["bw"]); hm = self.host_mix(L)
        if hm <= 0: hm = max(sum(p[:4]) * 1e-9, p[4] * 1e-10)
        if b["lat"] < 0 or dm < 0: return -1.0
        each = L["ns"] * 1e-9 * dm / hm if p[5] and hm > 0 and L["ns"] > 0 else dm
        if one: return each
        return b["lat"] + max(L["n"] * each, L["ns"] * 1e-9)   # (scaled where the body has a loop of its own; V8g: never less than an iteration takes the host's thread)
    def own_bytes(self, D, L, how):   # the memory of its own that a launch takes there
        b = self.bodyf[D]; up = lambda n: (n + 255) & ~255
        if how == "c": return up(L["rows"]) + up(L["rec"] or 8) + up(L["out"]) + b["own"]
        return up(L["rec"] or 8) + b["own"] if b["takes"] == 8 else 0
    def placed(self, f):
        self.placing = int(f["dev"]); self.placing_due = False; self.placing_rule()
    def set_aside(self, f):   # (one line, seen by every later choice; VEC storage goes to the next device by the rule, where one has a domain)
        D = int(f["dev"]); self.aside.add(D)
        if D in self.bodyf and self.bodyf[D]["sched"] == self.placing: self.placing_due = any(b["sched"] >= 0 and E not in self.aside for E, b in self.bodyf.items())
    def asked(self, f, body):   # what became of the loop on the device it was given to
        tag, D, sent, what = int(f["tag"]), int(f["dev"]), int(f["sent"]), body.split(" -> ")[1]; L = self.loops.get(tag)
        if L is None or L["dev"] != D or not L.get("open"): self.fail("asked tag=%d dev=%d: no such choice, or told already" % (tag, D))
        L["open"] = False; L["next"] = what == "next"
        if sent not in (0, 1) or what not in ("next", "lost", "end"): self.fail("asked tag=%d dev=%d: sent=%d -> %s" % (tag, D, sent, what))
        if what == "end" and not sent: self.fail("asked tag=%d dev=%d: nothing was launched there, and the next device is not asked" % (tag, D))
        if what == "next" and sent: self.fail("asked tag=%d dev=%d: another device asked behind what was queued there" % (tag, D))
        if L["room"] is False and what != "next": self.fail("asked tag=%d dev=%d: no room for its buffers, and the next device is not asked" % (tag, D))
        L["due"] = what == "next" and any(E not in self.aside for E in L["others"])
    def own_line(self, f, body):   # every byte that the driver of a device the scheduler plans is asked for, or gets back
        dev, n, held = int(f["dev"]), int(f["bytes"]), int(f["held"]); d = self.devs[dev]
        ok = n <= 0 or d["on_g"] * d["granule"] + d["held"] + n <= d["budget"]
        if body.endswith("-> ok") != ok: self.fail("own dev=%d bytes=%d: %d bytes on the device, %d given, the budget %d" % (dev, n, d["on_g"] * d["granule"], d["held"], d["budget"]))
        if ok: d["held"] += n
        if d["held"] != held or held < 0: self.fail("own dev=%d: held=%d, the lines before make %d" % (dev, held, d["held"]))
    def moves_home(self, f):   # (V9a) a computation has seen its own moves home end: they, and those asked for before them, have run
        d = self.devs[int(f["dev"])]; q = int(f["seq"])
        if q not in d["own_moves"] or q <= d["own_seen"]: self.fail("moves-home seq=%d: no move home of a computation's own that was open" % q)
        d["own_seen"] = q
    def lost_home(self, f):   # behind a loss that took no value: what is left of the device's shared memory lies at home
        dev = int(f["dev"]); self.devs[dev]["settled"] = self.devs[dev]["qseq"] + 1; self.devs[dev]["own_seen"] = self.devs[dev]["qseq"]
        for b, a in self.arenas.items():
            if a["dev"] != dev: continue
            for g in range(a["ng"]):
                if a["belief"][g]: self.believe(dev, a, g, 0)
            self.list_units_on(dev, b, 0, a["ng"], False)
    def placing_rule(self):
        best = None
        for D in sorted(self.bodyf):
            b = self.bodyf[D]
            if D not in self.aside and b["sched"] >= 0 and (best is None or (b["exact"], b["bw"]) > (self.bodyf[best]["exact"], self.bodyf[best]["bw"])): best = D
        if best is not None and self.bodyf[best]["sched"] != self.placing: self.fail("VEC storage goes to device %s of the scheduler's, the rule places it on %d" % (self.placing, self.bodyf[best]["sched"]))
    def in_domain(self, sched, p):
        b, a = self.arena_of(p); return a is not None and a["dev"] == sched
    def rows_of(self, w, sched): return [r for r in w if self.in_domain(sched, r[0])]   # (V9e: the result's part among them)
    def load(self, D, tag, ns, at):
        if not self.loads.setdefault(D, {}): self.alive[D] = at
        self.loads[D][tag] = ns
    def busy(self, f): self.load(int(f["dev"]), int(f["tag"]), int(f["ns"]), int(f["at"]))
    def off(self, f):
        D, tag = int(f["dev"]), int(f["tag"]); had = self.loads.get(D, {}).pop(tag, None), self.rooms.get(D, {}).pop(tag, None); ended = int(f["ended"]); L = self.loops.get(tag); P = self.piece_of(L, D)
        if P is not None and ended and not P["on"]: self.fail("off tag=%d dev=%d: a launch seen to end that was never made" % (tag, D))
        if had == (None, None): self.fail("off tag=%d dev=%d: nothing of that number is there" % (tag, D))
        if ended not in (0, 1): self.fail("off tag=%d dev=%d: ended=%d" % (tag, D, ended))
        if ended: self.alive[D] = int(f["at"])   # (the review: only what ended on the device is a sign of its life)
    def loop(self, f):
        tag, w = int(f["tag"]), self.ranges(f["w"]); rows, rec = int(f["rows"]), int(f["rec"]); ns = float(f["ns"])
        if tag in self.loops: self.fail("loop tag=%d: that number twice" % tag)
        if self.bodyf[min(self.bodyf)]["offload"] == 0 and not (lambda q: close(q[0], ns) and q[1:] == (f["entry"], int(f["count"])))(self.firsts.pop(tag, (-1.0, None, 0))): self.fail("loop tag=%d: %r ns an iteration, and the line `first` has another figure or another loop, or there is none" % (tag, ns))
        if not w[-1][2] or any(r[2] for r in w[:-1]): self.fail("loop tag=%d: its working set does not end in the result" % tag)
        if rows != sum((r[1] + 15) & ~15 for r in w[:-1]): self.fail("loop tag=%d: rows of %d bytes packed" % (tag, rows))
        self.loops[tag] = dict(w=w, rows=rows, rec=rec, out=w[-1][1], builds=[], ocl=int(f["ocl"]), ptx=int(f["ptx"]), needs=int(f["needs"]), texts=int(f["texts"]), apart=int(f["apart"]), gone=set(self.aside), on=False, n=int(f["n"]), entry=f["entry"], of=f["loop"], count=int(f["count"]), prof=[int(x) for x in f["prof"].split(",")], ns=ns, th=float(int(f["n"])) * ns * 1e-9 / float(int(f["workers"])),
                               asked=0, dev=-1, way=None, home=set(), room=None, due=False, others=[])
    def by_copies(self, L, since=False):   # (V9b) the devices that may have a part of the loop (since: also those set aside since it was offered)
        return [D for D in self.bodyf if self.fits(D, L) and D not in L["gone"] and (since or D not in self.aside) and self.bodyf[D]["takes"] & 24 and self.bodyf[D]["buffers"] and self.way_of(D, L["w"], L["apart"]) != "-"
                and not (self.bodyf[D]["most"] > 0 and L["prof"][5] and not (self.host_mix(L) > 0 and L["ns"] > 0))]
    def first_line(self, f, body):
        used = self.learnt.first(f["entry"], int(f["count"]), float(f["each"]), int(f["behind"])); said = float(body.split(" -> ")[1])
        if not close(said, used): self.fail("first tag=%s: %r ns an iteration, the turns before make %r" % (f["tag"], said, used))
        self.firsts[int(f["tag"])] = (said, f["entry"], int(f["count"]))
    def undivided(self, f):   # so many of them had no text of the loop that fewer than two were left, before anything of a division was decided
        tag, unready = int(f["tag"]), int(f["unready"], 16); L = self.loops.get(tag)
        if L is None or L["asked"] or L.get("asked_division") or not unready: self.fail("undivided tag=%d: no loop of that number whose division is still to be decided" % tag)
        self.unready_rule("undivided", tag, unready, L)
        left = [D for D in self.by_copies(L) if not unready >> D & 1]
        if len(left) > 1: self.fail("undivided tag=%d: devices %r take the loop by copies, and it is not decided whether they share it" % (tag, left))
        L["asked_division"] = True
    def choose(self, f, body):
        tag, asked = int(f["tag"]), int(f["asked"], 16); first = self.bodyf[min(self.bodyf)]; offload, margin = first["offload"], first["margin"]
        L = self.loops.get(tag)
        if L is None or L.get("done"): self.fail("choose tag=%d: no loop of that number, or divided and done" % tag)
        if not asked and (offload != 0 or first["loops"] == 2) and first["loops"] != 1 and first["of"] > 1 and L["n"] > 1 and not L.get("asked_division"):   # (V9b) several take it, two of them by copies: whether it is divided is asked first
            two = self.by_copies(L)
            if len(two) > 1: self.fail("choose tag=%d: whether the loop is divided among devices %r was not asked" % (tag, two))
        w, rows, rec, out, ns, th = (L[k] for k in ("w", "rows", "rec", "out", "ns", "th"))
        if asked != L["asked"]: self.fail("choose tag=%d: asked=%#x, the lines before %#x" % (tag, asked, L["asked"]))
        homes = 0.0; way = {}; of = [int(c.split(":")[0]) for c in f["of"].split(",")]
        for D in self.bodyf:
            if D in of and not self.fits(D, L): self.fail("choose tag=%d: device %d does not run this body exactly, and is asked" % (tag, D))
            if D not in of and self.fits(D, L) and D not in L["gone"]: self.fail("choose tag=%d: device %d runs this body, and is not asked" % (tag, D))
        for D in sorted(self.bodyf):
            sd = self.bodyf[D]["sched"]; mine = self.rows_of(w, sd) if sd >= 0 else []
            if mine and (offload == 0 or any(c.split(":")[1] == "c" for c in f["of"].split(","))):   # (V8h2b: they come home before the host has the loop, too)
                m = self.moves_dev.get((tag + 1, sd))
                if m is None or (m[2] is not None and m[2] != mine): self.fail("choose tag=%d: the moves home of the rows on device %d were not asked" % (tag, D))
                homes = -1.0 if homes < 0 or m[1] < 0 else homes + m[1]
        best, least, fewest = -1, 0.0, math.inf; tried = 0; loads = {}
        if int(f["loops"]) != self.on_host: self.fail("choose tag=%d: loops=%s on the pool, the lines before %d" % (tag, f["loops"], self.on_host))
        away = homes if homes > 0 else 0.0
        sides = [(0, away * Learnt.MARGIN / margin, th * (1 + self.on_host) * Learnt.MARGIN / margin, 0.0)]
        for c in f["of"].split(","):
            D, how, alone, t, load, quiet, p = c.split(":"); D, alone, t, load, quiet, p = int(D), float(alone), float(t), int(load), int(quiet), int(p)
            b = self.bodyf[D]; sd = b["sched"]; way[D] = how; mv = 0.0
            if how != self.way_of(D, w, L["apart"]): self.fail("choose tag=%d: device %d is asked by %r, the way it can take the loop is %r" % (tag, D, how, self.way_of(D, w, L["apart"])))
            full = how != "-" and self.own_bytes(D, L, how) > b["budget"]
            if how == "p" and sd >= 0: mv = self.moves_dev[(tag, sd)][0]
            if how == "c": mv = (rows + rec) / b["copy_in"] + out / b["copy_out"] + homes if b["copy_in"] > 0 and b["copy_out"] > 0 and homes >= 0 else -1.0
            want = -1.0 if how == "-" or full or alone < 0 or mv < 0 else alone + mv
            if not close(t, want): self.fail("choose tag=%d: device %d has the loop in %r s, the facts say %r" % (tag, D, t, want))
            pays = 0 if how == "-" or full else 1 if offload == 1 else int(t >= 0 and ns > 0)
            if how != "-" and not full and not close(alone, self.alone_of(D, L)): self.fail("choose tag=%d: device %d has the loop alone in %r s, the rates say %r" % (tag, D, alone, self.alone_of(D, L)))
            if b["most"] > 0 and (alone > b["most"] or L["prof"][5] and not (self.host_mix(L) > 0 and ns > 0)): pays = 0   # (longer than the device's system lets a launch run, or not known)
            if p == 2 and not (asked >> D & 1 or D in self.aside): self.fail("choose tag=%d: device %d passed over, and it was neither asked nor set aside" % (tag, D))
            if p == 1 and asked >> D & 1: self.fail("choose tag=%d: device %d asked twice" % (tag, D))
            if p == 1 and D in self.aside: self.fail("choose tag=%d: device %d is set aside, and asked" % (tag, D))
            if (p > 0) != (pays > 0): self.fail("choose tag=%d: device %d %s, the rules say otherwise (%r s, the host %r)" % (tag, D, "can have it" if p else "can not have it", t, th))
            mine = self.loads.get(D, {})
            still = int(f["at"]) - self.alive[D] if mine else 0
            if load != sum(mine.values()) or quiet != still: self.fail("choose tag=%d: device %d's load is %d ns, quiet for %d; %d in flight, %d ns, quiet for %d" % (tag, D, load, quiet, len(mine), sum(mine.values()), still))
            at = math.inf if t < 0 else float(max(load, quiet)) * 1e-9 + t
            count = math.inf if t < 0 else L["n"] * self.alone_of(D, L, True)   # (of equal ones the faster by the rates: V8g's floor makes a short loop's times equal)
            loads[D] = (t, alone)
            if p == 1 and offload == 0: sides.append((1 + 2 * D + (how == "c"), float(max(load, quiet)) * 1e-9 + (t - alone) + (self.moves_dev[(tag, sd)][3] if how == "p" and sd >= 0 else 0.0), alone, count))
            elif p == 1 and (best < 0 or at < least or at == least and count < fewest): best, least, fewest = D, at, count
        if offload == 0 and first["loops"] == 0 and first["of"] > 1 and L["n"] > 1 and not L.get("undivided") and len([D for D in self.by_copies(L) if not asked >> D & 1]) > 1:   # (V8h4)
            if not L.pop("shares", None): self.fail("choose tag=%d: whether devices share the loop was not asked" % tag)
            if L["cut"]: self.division(L, sides, int(f["at"]))
        if offload == 0:
            L["builds"], builds, K = [], L["builds"], {0: None}; side = tried = 0; host = None; L["wanted"] = L["put_off"] = 0
            text = lambda D: L["ptx"] if self.bodyf[D]["takes"] & 24 == 8 else L["ocl"]; price_of = lambda D: self.learnt.build_price(D, text(D), self.bodyf[D]["build"])
            wants = lambda s: [E for E in (sorted(L["cut"]["parts"]) if s == Learnt.DIVIDED else [(s - 1) // 2] if s else []) if self.bodyf[E]["build"] > 0 and (L["entry"], E) not in self.learnt.there]
            prices = {s[0]: sum(price_of(E) for E in wants(s[0])) for s in sides if wants(s[0])}; L["prices"] = prices
            while len(sides) > 1:   # (V8h3) while the device chosen has no program of the text, and the loop has not lost enough to pay for one, the choice is made without it
                side, tried, K = self.learnt.choose(L["entry"], L["of"], L["count"], sides, prices); none = wants(side)
                if not side or not none: break
                if tried:   # (a try pays for every text it wants)
                    self.learnt.paid(L["entry"]); told = [(E, text(E), price_of(E)) for E in none]; got, builds = builds[:len(told)], builds[len(told):]; L["wanted"] = sum(1 << E for E in none)
                    if len(got) != len(told) or any(g[:2] != q[:2] or not close(g[2], q[2]) or g[4] != "tried" for g, q in zip(got, told)): self.fail("choose tag=%d: a try of side %d needs the texts %r, the lines say %r" % (tag, side, told, got))
                    break
                rest = [s for s in sides if s[0] != side]
                if len(none) > 1: sides = rest; side = 0; K = {0: K[0]}; continue   # (a division builds one text at a time: where more are wanted, a single device's is the next)
                D = none[0]; n = text(D); need = [s for s in rest if s[0] == 0 or s[0] != Learnt.DIVIDED and s[0] not in prices]; a, t = next((s[1], s[2]) for s in sides if s[0] == side)
                gain = (self.learnt.would(L["entry"], L["of"], L["count"], need) if len(need) > 1 else need[0][1] + K[0] * need[0][2]) - (a + K[side] * t); price = price_of(D)
                now = self.learnt.pays_build(L["entry"], D, gain, price); b = builds.pop(0) if builds else None
                if b is None or b[0] != D or b[1] != n or not close(b[2], price) or abs(b[3] - gain) > 1e-9 * (abs(a + K[side] * t) + abs(gain)) or b[4] != ("now" if now else "later"): self.fail("choose tag=%d: the build for device %d is told as %s, the rules %r bytes, price %r, gain %r, %s" % (tag, D, b, n, price, gain, "now" if now else "later"))
                if now: L["wanted"] = 1 << D; break
                if side != Learnt.DIVIDED: L["put_off"] |= 1 << D
                side = tried = 0; host = K[0]; sides = rest; K = {0: K[0]}
            if builds: self.fail("choose tag=%d: a build told that no choice asked for: %s" % (tag, builds))
            said = {int(x.split(":")[0]): float(x.split(":")[1]) for x in f["k"].split(",")}
            if len(sides) > 1 and (set(said) != set(K) or any(not close(said[s], K[s]) for s in K)): self.fail("choose tag=%d: the factors %s, the turns before say %s" % (tag, f["k"], K))
            best = 99 if side == Learnt.DIVIDED else (side - 1) // 2 if side else -1; L.update(side=side, k=K[side] if K[side] is not None else 0.0, tried=tried, told=False, away=away, foreseen=th if side == 0 else L["cut"]["alone"] if best == 99 else loads[best][1])
            L["next_due"] = (sides, {D: self.stands(D, int(f["at"])) for D in self.bodyf}) if not asked and (L["entry"], Learnt.size(L["count"])) in self.learnt.noted else None
            L["noted"] = len(sides) > 1 or (L["entry"], Learnt.size(L["count"])) in self.learnt.noted; L.setdefault("chosen_first", int(f["at"])); L["chosen"] = int(f["at"])
            if best < 0: self.tick(int(f["at"])); self.on_host += 1; L["pool"] = (self.pool_sum, int(f["at"]))
        if tried != int(f["tried"]): self.fail("choose tag=%d: tried=%s, the rules %d" % (tag, f["tried"], tried))
        if best == 99: self.chosen_parts(L, tag, f, tried); return
        if best >= 0: t, alone = loads[best]; L["moves"] = t - alone; t = t - alone + L["k"] * alone if offload == 0 else t; ns_t = int(min(t, 1e6) * 1e9 + 0.5) if t > 0 else 0
        if best != int(f["dev"]): self.fail("choose tag=%d: device %s, the rules %d" % (tag, f["dev"], best))
        if L.get("open"): self.fail("choose tag=%d: what became of the loop on device %d was not told (asked)" % (tag, L["dev"]))
        L.update(dev=best, open=best >= 0, way=way.get(best), bytes=self.own_bytes(best, L, way[best]) if best >= 0 else 0, home=set(), room=None, due=False, others=[int(c.split(":")[0]) for c in f["of"].split(",") if c.endswith(":1") and int(c.split(":")[0]) != best])
        if best >= 0:
            L["asked"] |= 1 << best
            self.load(best, tag, ns_t, int(f["at"]))
    def left(self, f):   # loops of the main thread's that a session's input did not come to join: they have no line `turn`
        n = int(f["loops"])
        if n > self.on_host or not (n > 0 or self.seconds): self.fail("left: %d loops of the %d on the pool" % (n, self.on_host))
        self.tick(int(f["at"])); self.on_host -= n
    def tick(self, now): self.pool_sum += (self.on_host + self.seconds) * (now - self.pool_since); self.pool_since = now   # how many loops the pool had, summed over time
    # (V11) the word `verify`: the host does a computation again and compares.  The pool computes a loop's second time as it computes any loop; behind a comparison that found nothing, what
    # the host has read goes back where it lay: of each range the granules that are believed on the device alone, in runs, none to a device set aside; and no belief changes by it
    def verify_runs(self, f):
        by = int(f["by"]); self.tick(int(f["now"])); self.seconds += by
        if by not in (1, -1) or self.seconds < 0: self.fail("verify-runs by=%d: %d second computations on the pool" % (by, self.seconds))
    # What of the ranges lies on a device alone is noted before the host reads them: believed there, and there by the sim's own answer where it gives one
    def lies_begin(self, f): self.no_pending("lies-begin"); self.lies = (int(f["look"]), self.ranges(f["w"]), [])
    def lies_run(self, f): self.lies[2].append((int(f["u"]), int(f["dev"]), int(f["base"], 16), int(f["bytes"])))
    def lies_end(self, f):
        look, w, said = self.lies; want = []; self.lies = None
        for p, n, _ in w:
            u = self.unit_at(p) if p and n else None
            if u is None or u["dev"] < 0: continue
            b, a, g0, g1 = self.granules(u["dev"], p, n); size = self.devs[u["dev"]]["granule"]; g = g0
            if a is None or not any(a["belief"][x] == 1 for x in range(g0, g1)): continue
            there = self.take_answers(u["dev"], a, b, g0, g1); on = lambda x: a["belief"][x] == 1 and (there is None or there[x - g0])
            while g < g1:
                if not on(g): g += 1; continue
                e = g
                while e < g1 and on(e): e += 1
                want.append((u["id"], u["dev"], b + g * size, (e - g) * size)); g = e
        if want != said: self.fail("lies look=%d: %r lies on a device, the rules say %r" % (look, said, want))
        self.looks[look] = want
    def again_begin(self, f):
        self.no_pending("again-begin"); self.again = []; aside = {b["sched"] for D, b in self.bodyf.items() if D in self.aside}
        if int(f["look"]) not in self.looks: self.fail("again-begin look=%s: nothing was noted under that number" % f["look"])
        for u, dev, base, n in self.looks.pop(int(f["look"])):
            if dev in aside: continue
            b, a, g0, g1 = self.granules(dev, base, n); size = self.devs[dev]["granule"]; g = g0
            while a is not None and g < g1:
                if a["belief"][g] != 1: g += 1; continue
                e = g
                while e < g1 and a["belief"][e] == 1: e += 1
                self.again.append((u, dev, b + g * size, (e - g) * size)); g = e
    def again_move(self, f):
        what = (int(f["u"]), int(f["dev"]), int(f["base"], 16), int(f["bytes"]))
        if not self.again or self.again[0] != what: self.fail("again: %r goes back, the rules say %r" % (what, self.again[0] if self.again else None))
        self.again.pop(0)
        if int(f["status"]) == LOST: self.again = [x for x in self.again if x[1] != what[1]]   # (nothing more goes to it)
    def again_end(self):
        if self.again: self.fail("again-end: the rules send %r back too" % (self.again[0],))
        self.again = None
    def next_line(self, f, body):   # where the loop's next result is made, and why
        tag, p, why, moves, shared = int(f["tag"]), int(f["dev"]), f["why"], float(f["moves"]), body.endswith("-> shared"); L = self.loops.get(tag); D = next((E for E, b in self.bodyf.items() if b["sched"] >= 0 and b["sched"] == self.placing), -1)
        if L is None or not L.get("next_due"): self.fail("next tag=%d: no choice before it that asks for the place of the next result" % tag)
        sides, stands = L["next_due"]; L["next_due"] = None; e, z = L["entry"], Learnt.size(L["count"]); can = D >= 0 and self.fits(D, L) and D not in L["gone"]; how = self.way_of(D, L["w"], L["apart"]) if can else None
        if D in self.aside:   # (set aside: no line says that none takes storage from here on; and another task may read who does just before it is set right)
            if p == D: return
            D, can = -1, False
        if p != D: self.fail("next tag=%d: device %d takes VEC storage, the line has %d" % (tag, D, p))
        least = int(f["least"]); small = L["count"] * (L["out"] // L["n"]) < least
        if p >= 0 and self.least_shared.setdefault(p, least) != least: self.fail("next tag=%d: shared memory for %d bytes at least, for %d before" % (tag, least, self.least_shared[p]))
        rows = [q for q in L["w"][:-1] if q[1]]; there = can and all(self.in_domain(self.bodyf[D]["sched"], q[0]) for q in rows)
        if not can: want, rule = False, "none"
        elif how == "p" and self.own_bytes(D, L, how) <= self.bodyf[D]["budget"]: has = self.learnt.held.get((e, z)) == 1 + 2 * D; want, rule = has or bool(L["put_off"] >> D & 1), "has" if has else "text" if L["put_off"] >> D & 1 else "elsewhere"
        else:
            alone = self.alone_of(D, L); most = self.bodyf[D]["most"]; want = False
            if small: rule = "small"
            elif not there: rule = "rows"
            elif alone < 0 or not L["ns"] > 0 or most > 0 and alone > most: rule = "time"
            else:   # (as if this turn's result and the rows lay there: first without the way there, then with it)
                place = 1 + 2 * D; cut = L.get("cut"); left = [q for q in sides if q[0] != place + 1 and (q[0] != Learnt.DIVIDED or self.division_all(L, cut) < stands[D] + self.factor(L, place) * alone)]
                price = {s: v for s, v in L["prices"].items() if s != place}; ahead, count = stands[D], L["n"] * self.alone_of(D, L, True)
                if self.bodyf[D]["build"] > 0 and (e, D) not in self.learnt.there: price[place] = self.learnt.build_price(D, L["ptx"] if self.bodyf[D]["takes"] & 24 == 8 else L["ocl"], self.bodyf[D]["build"])
                goes = lambda way: self.learnt.look(e, L["of"], L["count"], left + [(place, ahead + way, alone, count)], price)[0] == place
                want = goes(0.0); rule = "would" if want else "slower"; m = self.moves_dev.pop((-tag, self.bodyf[D]["sched"]), None); q = self.result_tag.pop(-tag, None)
                if want and m is not None and q is not None:   # (not asked where a driver that plans by itself has the moves: planned=1 of the facts)
                    way = (m[0] + m[3] if m[0] > 0 else 0.0) + q[0]
                    if m[2] is not None and [tuple(x[:2]) for x in m[2]] != [tuple(x[:2]) for x in rows]: self.fail("next tag=%d: the moves of other rows were asked" % tag)
                    if not close(moves, way): self.fail("next tag=%d: the way there takes %r s, the line has %r" % (tag, way, moves))
                    want = m[0] >= 0 and goes(way); rule = "would" if want else "moves"
                elif want and moves: self.fail("next tag=%d: %r s for the way there, and no line says of what" % (tag, moves))
        if moves and rule not in ("would", "moves"): self.fail("next tag=%d: %r s for a way that was not asked for" % (tag, moves))
        if why != rule or shared != want: self.fail("next tag=%d: %s, %s; the rules say %s, %s" % (tag, why, "shared" if shared else "heap", rule, "shared" if want else "heap"))
    def build(self, f, body):   # (V8h3) what the build of a text would cost, told before the choice it belongs to
        L = self.loops.get(int(f["tag"]))
        if L is None: self.fail("build tag=%s: no such loop" % f["tag"])
        L["builds"].append((int(f["dev"]), int(f["bytes"]), float(f["price"]), float(f["gain"]), body.split(" -> ")[1]))
    def built(self, f):
        L = self.loops.get(int(f["tag"])); D = int(f["dev"])
        if L is None or L["dev"] != D and D not in (L.get("parts") or {}) or (L["entry"], D) in self.learnt.there: self.fail("built tag=%s dev=%d: no such choice, or built already" % (f["tag"], D))
        self.learnt.built(L["entry"], D, int(f["bytes"]), self.bodyf[D]["build"], float(f["took"]), int(f["taken"]))
        if not L.get("wanted", 0) >> D & 1: self.fail("built tag=%s dev=%d: a build that the choice did not ask for" % (f["tag"], D))
        L["built"] = L.get("built", 0.0) + float(f["took"])
    def ready(self, f):   # (X298) a text made ready though no choice asked for it: where every loop is divided whatever the model says, before the division is decided
        tag, D = int(f["tag"]), int(f["dev"]); L = self.loops.get(tag)
        if L is None or D not in self.by_copies(L, True) or (L["entry"], D) in self.learnt.there: self.fail("ready tag=%d dev=%d: no loop that could be divided with it, or ready already" % (tag, D))
        if self.bodyf[D]["loops"] != 2 or L["asked"] or "chosen" in L or L.get("parts"): self.fail("ready tag=%d dev=%d: a text that no choice asked for, where not every loop is divided, or behind the decision" % (tag, D))
        self.learnt.there.add((L["entry"], D))
    def turn(self, f):   # (V8h) the end of a loop's turn, whoever had it
        tag, side, told = int(f["tag"]), int(f["side"]), int(f["told"]); L = self.loops.get(tag); foreseen, off, took, loops = (float(f[k]) for k in ("foreseen", "off", "took", "loops"))
        if L is None or L.get("side") != side or L["told"]: self.fail("turn tag=%d side=%d: no such choice, or told already" % (tag, side))
        L["told"] = True
        if L.get("next_due"): self.fail("turn tag=%d: where the loop's next result is made was not told" % tag)
        if side == 0:
            if self.on_host < 1: self.fail("turn tag=%d: the pool had no loop" % tag)
            now = int(f["now"]); self.tick(now); self.on_host -= 1; was, since = L["pool"]; mean = max(float(self.pool_sum - was) / float(now - since), 1.0) if now > since and f["clock"] == "real" else 1.0
            if not close(loops, mean): self.fail("turn tag=%d: %r loops on the pool during it, the lines make %r" % (tag, loops, mean))
        elif not L["on"] and not L.get("split_over"): self.fail("turn tag=%d side=%d: nothing was launched" % (tag, side))
        if told and not int(f["ok"]): self.fail("turn tag=%d: a loop that failed or was cancelled teaches something" % tag)
        whole = float(f["whole"]); begun, ended, stood = int(f["from"]), int(f["at"]), int(f["stood"])
        # (a turn on a device begins with the offer, before any choice; the host's with the choice)
        if begun > L["chosen_first"] if side else begun != L["chosen"]: self.fail("turn tag=%d side=%d: it begins at %d, the choice was at %d" % (tag, side, begun, L["chosen_first"] if side else L["chosen"]))
        if ended < L["chosen"] or ended - begun < stood or stood < 0: self.fail("turn tag=%d: from %d to %d, %d of it a collection's; the choice at %d" % (tag, begun, ended, stood, L["chosen"]))
        if f["clock"] == "real" and not close(whole, float(ended - begun - stood) * 1e-9): self.fail("turn tag=%d: %r s in all, from %d to %d" % (tag, whole, begun, ended))
        if told and not int(f["ok"]) or int(f["now"]) != (0 if side else ended): self.fail("turn tag=%d side=%d: a turn that did not end well teaches, or it left the pool at %s" % (tag, side, f["now"]))
        if int(f["ok"]) and not told and (side or L["noted"]): self.fail("turn tag=%d side=%d: a turn that ended well teaches nothing" % (tag, side))
        if not close(took, max(whole - off, whole / 16)): self.fail("turn tag=%d: %r s are counted, of %r with %r taken off" % (tag, took, whole, off))
        if not told: return
        if not close(foreseen, L["foreseen"] * loops) or loops < 1 or side and loops != 1: self.fail("turn tag=%d: foreseen=%r with %r loops, the choice had %r" % (tag, foreseen, loops, L["foreseen"]))
        if not side and not close(off, L["away"]): self.fail("turn tag=%d: %r s taken off, the rows' way home was foreseen as %r" % (tag, off, L["away"]))
        if side and f["clock"] == "real":   # (what stood before the launch: the moves as foreseen, a build, the wait behind other launches)
            if "stood" not in L: self.fail("turn tag=%d: what stood before its launch was not told" % tag)
            if L["stood"][0] < L.get("built", 0.0) * (1 - 1e-9): self.fail("turn tag=%d: %r s before the launch, and a build in it took %r" % (tag, L["stood"][0], L["built"]))
            if side != Learnt.DIVIDED and not close(off, L["moves"] + sum(L["stood"])): self.fail("turn tag=%d: %r s taken off, the moves were foreseen as %r, %r s before the launch and for the wait" % (tag, off, L["moves"], L["stood"]))
        self.learnt.turn(L["entry"], L["of"], L["count"], side, L["k"], foreseen, took, L["tried"])
        if side == Learnt.DIVIDED:
            c = L["cut"]; self.learnt.divided(L["entry"], L["count"], c["sign"])
            if set(c.get("taught", {})) != set(c["parts"]): self.fail("turn tag=%d: what its parts took was not told" % tag)
            if max(c["waited"].values()) < 0:   # (by the modelled clock: until the last part has ended, its rows' copy behind those before it)
                last, copied = 0.0, max(c["homes"], 0.0)
                for D in c["parts"]: copied += c["copy"][D]; last = max(last, copied + c["launch"][D] + c["back"][D])
                if not (close(whole, last) if all(c["taught"].values()) else whole >= last * (1 - 1e-9)): self.fail("turn tag=%d: %r s in all, the last part has ended at %r" % (tag, whole, last))
            else:   # (by the clock: what the parts waited behind other launches, instead of the loads that were foreseen)
                stood, copied = 0.0, max(c["homes"], 0.0)
                for D in c["parts"]: copied += c["copy"][D]; stood = max(stood, copied + c["waited"][D] + c["k"][D] * c["foreseen"][D] + c["back"][D])
                want = max(stood - c["alone"], 0.0)
                if not close(L["stood"][1], want) or not close(off, sum(L["stood"])): self.fail("turn tag=%d: %r s taken off, %r before the launches and for the waits; the parts' waits make %r" % (tag, off, L["stood"], want))
    def untold(self, f):   # (V8h) a try that came to nothing
        tag, side = int(f["tag"]), int(f["side"]); L = self.loops.get(tag)
        if L is None or L.get("side") != side or not L["tried"] or L["told"]: self.fail("untold tag=%d side=%d: that was no try" % (tag, side))
        L["told"] = True; self.learnt.ended(L["entry"], L["count"], side)
    # (V9b) a loop divided among devices: who can take a part, when each could begin, the end that all have together, who joins, the cuts, whether it pays
    def homes_of(self, tag, w):
        homes = 0.0
        for D in sorted(self.bodyf):
            sd = self.bodyf[D]["sched"]; mine = self.rows_of(w, sd) if sd >= 0 else []
            if mine:
                m = self.moves_dev.get((tag + 1, sd))
                if m is None or (m[2] is not None and m[2] != mine): self.fail("divide tag=%d: the moves home of the rows on device %d were not asked" % (tag, D))
                homes = -1.0 if homes < 0 or m[1] < 0 else homes + m[1]
        return homes
    def divide(self, f, body):
        tag = int(f["tag"]); first = self.bodyf[min(self.bodyf)]; offload, margin, mode = first["offload"], first["margin"], first["loops"]; L = self.loops.get(tag)
        if L is None or L["asked"] or L.get("parts") is not None or L.get("split_over"): self.fail("divide tag=%d: no loop of that number whose devices are still to be chosen" % tag)
        w, rows, rec, out, n, ns, th = (L[k] for k in ("w", "rows", "rec", "out", "n", "ns", "th")); at, unready = int(f["at"]), int(f["unready"], 16); homes = self.homes_of(tag, w); bad = L.setdefault("bad", set())
        if mode == 1 or first["of"] < 2 or L["apart"] or offload == 0 and mode != 2: self.fail("divide tag=%d: no loop is divided here" % tag)
        self.unready_rule("divide", tag, unready, L)
        side, can = {}, []
        for c in f["of"].split(","):
            D, load, quiet, known = (int(x) for x in c.split(":")); b = self.bodyf[D]; can.append(D); mine = self.loads.get(D, {}); still = at - self.alive[D] if mine else 0
            if load != sum(mine.values()) or quiet != still: self.fail("divide tag=%d: device %d's load is %d ns, quiet for %d; in flight %d ns, quiet for %d" % (tag, D, load, quiet, sum(mine.values()), still))
            alone = self.alone_of(D, L); kn = alone >= 0 and b["copy_in"] > 0 and b["copy_out"] > 0 and homes >= 0 and ns > 0
            if bool(known) != kn: self.fail("divide tag=%d: device %d's times are %s, the facts say otherwise" % (tag, D, "known" if known else "not known"))
            a1 = self.alone_of(D, L, True) if kn else 0.0
            side[D] = dict(known=kn, fixed=float(max(load, quiet)) * 1e-9, copy=float(rows + rec) / b["copy_in"] if kn else 0.0, lat=b["lat"], alone=a1, each=a1 + float(out // n) / b["copy_out"] if kn else 0.0)
        for D in self.bodyf:
            b = self.bodyf[D]; may = self.fits(D, L) and b["takes"] & 24 != 0 and b["buffers"] and not (b["most"] > 0 and L["prof"][5] and not (self.host_mix(L) > 0 and ns > 0)) and D not in bad and not unready >> D & 1
            if D in can and not may: self.fail("divide tag=%d: device %d is to have a part, and does not take this loop by copies" % (tag, D))
            if D in can and D in self.aside: self.fail("divide tag=%d: device %d is set aside, and is to have a part" % (tag, D))
            if D not in can and may and D not in L["gone"] and D not in self.aside: self.fail("divide tag=%d: device %d takes this loop by copies, and is not among those that may have a part" % (tag, D))
        single = math.inf
        for D in sorted(self.bodyf):
            if not self.fits(D, L) or D in self.aside: continue
            b = self.bodyf[D]; how = self.way_of(D, w, L["apart"]); alone = self.alone_of(D, L)
            if how == "-" or self.own_bytes(D, L, how) > b["budget"] or alone < 0: continue
            mv = (self.moves_dev[(tag, b["sched"])][0] if b["sched"] >= 0 else 0.0) if how == "p" else (rows + rec) / b["copy_in"] + out / b["copy_out"] + homes if b["copy_in"] > 0 and b["copy_out"] > 0 and homes >= 0 else -1.0
            if mv < 0: continue
            t = alone + mv; stay = alone if how == "p" else t; mine = self.loads.get(D, {})   # (in place: as if the rows lay there already)
            pays = offload == 1 or ns > 0
            if b["most"] > 0 and (alone > b["most"] or L["prof"][5] and not (self.host_mix(L) > 0 and ns > 0)): pays = False
            if pays: single = min(single, float(max(sum(mine.values()), at - self.alive[D] if mine else 0)) * 1e-9 + stay)
        if not close(float(f["single"]), -1.0 if single == math.inf else single): self.fail("divide tag=%d: a single device has the loop by %s s, the facts say %r" % (tag, f["single"], single))
        order, fx, copies, s1, s2, T, even, one = [], [], homes if homes > 0 else 0.0, 0.0, 0.0, math.inf, 0.0, ns * 1e-9; equal = mode == 2 and any(not side[D]["known"] for D in can)
        while not equal:
            best, bt = None, math.inf if mode == 2 or not order else T * 0.95
            for D in sorted(can):
                s = side[D]
                if D in order or not s["known"]: continue
                fk = s["fixed"] + copies + s["copy"] + s["lat"]; t = (float(n) + s1 + fk / s["each"]) / (s2 + 1.0 / s["each"])
                end = max(t, max(fx + [fk]) + one)   # (V8g: no device ends before its fixed part and one iteration of the host's)
                if (mode == 2 or t > fk and all(t > q for q in fx)) and end < bt: best, bt, be = D, end, t
            if best is None: break
            s = side[best]; fx.append(s["fixed"] + copies + s["copy"] + s["lat"]); copies += s["copy"]; s1 += fx[-1] / s["each"]; s2 += 1.0 / s["each"]; T = bt; even = be; order.append(best)
        if mode == 2 and any(not even > q for q in fx): equal = True
        if equal: order = sorted(can)
        if not close(float(f["end"]), -1.0 if equal or T == math.inf else T): self.fail("divide tag=%d: the parts end at %s s, the facts say %r" % (tag, f["end"], -1.0 if equal else T))
        parts, cut, to = {}, 0, 0.0
        if len(order) >= 2 and n >= len(order):
            for q, D in enumerate(order):
                to += n / float(len(order)) if equal else (even - fx[q]) / side[D]["each"]; e = n if q == len(order) - 1 else min(max(int(math.floor(to + 0.5)), cut + 1), n - (len(order) - 1 - q)); parts[D] = (cut, e - cut); cut = e
        said = {} if f["parts"] == "-" else {int(x.split(":")[0]): (int(x.split(":")[1]), int(x.split(":")[2])) for x in f["parts"].split(",")}
        if said != parts or list(said) != list(parts): self.fail("divide tag=%d: the parts are %r, the facts make %r" % (tag, said, parts))
        size = lambda D: self.own_bytes(D, dict(L, out=parts[D][1] * (out // n)), "c")
        over = {D for D in parts if size(D) > self.bodyf[D]["budget"] or self.bodyf[D]["most"] > 0 and side[D]["known"] and side[D]["lat"] + max(float(parts[D][1]) * side[D]["alone"], ns * 1e-9) > self.bodyf[D]["most"]}
        go = len(parts) >= 2 and not over and (mode == 2 or T <= single * 0.95)
        bad |= over; L["asked_division"] = True
        if body.endswith("-> divided") != go: self.fail("divide tag=%d: %s, the rules say otherwise (all end at %r s, a single one at %r, the host %r)" % (tag, body.split(" -> ")[1], T, single, th))
        if go:
            L["parts"] = {D: dict(off=o, n=m, bytes=size(D), room=None, have=False, on=False, next=False, told=None) for D, (o, m) in parts.items()}; L.update(way="c", open=True, dev=order[0], refused_now=False)   # (home: not brought again where the loop is only divided anew)
            for D in parts:
                t = -1.0 if equal else T - side[D]["fixed"]; self.load(D, tag, int(min(t, 1e6) * 1e9 + 0.5) if t > 0 else 0, at)
    # (V8h4) by the model: the division as one side of the choice.  Every device's launch and iterations by its factor, its load, the copies of the rows one behind the other, its
    # result's copy home; who joins and where the cuts lie, as above.  Three times: as it is, without the loads, and without the loads and the factors
    def cut_of(self, side, can, n, homes):
        order, fx, copies, s1, s2, T, even, longest = [], [], homes if homes > 0 else 0.0, 0.0, 0.0, math.inf, 0.0, 0.0
        while True:
            best, bt = None, math.inf if not order else T * 0.95
            for D in sorted(can):
                s = side[D]
                if D in order or not s["known"]: continue
                fk = s["fixed"] + copies + s["copy"] + s["lat"]; t = (float(n) + s1 + fk / s["each"]) / (s2 + 1.0 / s["each"]); end = max(t, longest, fk + s["least"])
                if t > fk and all(t > q for q in fx) and end < bt: best, bt, be = D, end, t
            if best is None: break
            s = side[best]; fx.append(s["fixed"] + copies + s["copy"] + s["lat"]); longest = max(longest, fx[-1] + s["least"]); copies += s["copy"]; s1 += fx[-1] / s["each"]; s2 += 1.0 / s["each"]; T = bt; even = be; order.append(best)
        parts, cut, to = {}, 0, 0.0
        if len(order) >= 2 and n >= len(order):
            for q, D in enumerate(order): to += (even - fx[q]) / side[D]["each"]; e = n if q == len(order) - 1 else min(max(int(math.floor(to + 0.5)), cut + 1), n - (len(order) - 1 - q)); parts[D] = (cut, e - cut); cut = e
        return T, parts
    def factor(self, L, side): k = self.learnt.known(L["entry"], Learnt.size(L["count"]), side); return self.learnt.start(L["entry"], L["of"], Learnt.size(L["count"]), side) if k is None else k
    def stands(self, D, at): mine = self.loads.get(D, {}); return float(max(sum(mine.values()), at - self.alive[D] if mine else 0)) * 1e-9
    def shares(self, f):
        tag, at = int(f["tag"]), int(f["at"]); L = self.loops.get(tag); first = self.bodyf[min(self.bodyf)]
        if L is None or first["offload"] != 0 or first["loops"] != 0 or first["of"] < 2 or L.get("undivided") or L.get("done"): self.fail("shares tag=%d: no loop that the model divides now" % tag)
        w, rows, rec, out, n, ns = (L[k] for k in ("w", "rows", "rec", "out", "n", "ns")); homes = self.homes_of(tag, w); said = {int(c.split(":")[0]): float(c.split(":")[1]) for c in f["of"].split(",")}
        can = [D for D in self.by_copies(L) if not L["asked"] >> D & 1]; side, plain, K = {}, {}, {}; per = float(out // n)
        if sorted(said) != sorted(can) or len(can) < 2: self.fail("shares tag=%d: of devices %r, the facts say %r" % (tag, sorted(said), sorted(can)))
        for D in can:
            b = self.bodyf[D]; K[D] = k = self.factor(L, Learnt.PART + D)
            if not close(k, said[D]): self.fail("shares tag=%d: device %d's factor is %r, the turns before say %r" % (tag, D, said[D], k))
            alone = self.alone_of(D, L); kn = alone >= 0 and b["copy_in"] > 0 and b["copy_out"] > 0 and homes >= 0 and ns > 0; a1 = self.alone_of(D, L, True) if kn else 0.0; copy = float(rows + rec) / b["copy_in"] if kn else 0.0; home = per / b["copy_out"] if kn else 0.0
            side[D] = dict(known=kn, fixed=self.stands(D, at), copy=copy, lat=b["lat"] * k, alone=a1 * k, each=a1 * k + home, least=ns * 1e-9 * k, home=home)
            plain[D] = dict(known=kn, fixed=0.0, copy=copy, lat=b["lat"], alone=a1, each=a1 + home, least=ns * 1e-9)
        while True:
            T, parts = self.cut_of(side, can, n, homes)
            over = {D for D in parts if self.own_bytes(D, dict(L, out=parts[D][1] * (out // n)), "c") > self.bodyf[D]["budget"] or self.bodyf[D]["most"] > 0 and side[D]["lat"] + max(float(parts[D][1]) * side[D]["alone"], side[D]["least"]) > self.bodyf[D]["most"]}
            if not over: break
            can = [D for D in can if D not in over]
        told = {} if f["parts"] == "-" else {int(x.split(":")[0]): (int(x.split(":")[1]), int(x.split(":")[2])) for x in f["parts"].split(",")}; alone, base = -1.0, -1.0
        if parts:
            for s in side.values(): s["load"] = s["fixed"]; s["fixed"] = 0.0
            alone, _ = self.cut_of(side, list(parts), n, homes); base, _ = self.cut_of(plain, list(parts), n, homes)
        if told != parts or list(told) != list(parts) or not close(float(f["end"]), T if parts else -1.0) or not close(float(f["alone"]), alone): self.fail("shares tag=%d: %s until %s s, %s without the loads; the facts make %r, %r, %r" % (tag, f["parts"], f["end"], f["alone"], parts, T, alone))
        L["asked_division"] = L["shares"] = True; L["cut"] = None
        if parts: L["cut"] = dict(parts=parts, end=T, alone=alone, sign=(frozenset(parts), f32(alone / base)), k=K, foreseen={D: plain[D]["lat"] + max(float(m) * plain[D]["alone"], plain[D]["least"]) for D, (o, m) in parts.items()}, load={D: side[D]["load"] for D in parts}, copy={D: side[D]["copy"] for D in parts}, back={D: m * side[D]["home"] for D, (o, m) in parts.items()}, homes=homes, waited={})
    def division_all(self, L, c): return math.inf if not c else c["end"] - c["alone"] + (self.learnt.known(L["entry"], Learnt.size(L["count"]), Learnt.DIVIDED) or 1) * c["alone"]   # when it has ended, its own factor in it
    def division(self, L, sides, at):   # the division among the sides, where nothing that reads the rows in place is as short without their way in
        c = L["cut"]; self.learnt.division(L["entry"], L["count"], c["sign"]); every = self.division_all(L, c)
        if all(every < self.stands((s - 1) // 2, at) + self.factor(L, s) * a for s, _, a, _ in sides if s % 2 == 1): sides.append((Learnt.DIVIDED, c["end"] - c["alone"], c["alone"], 0.0))
    def chosen_parts(self, L, tag, f, tried):
        if int(f["dev"]) != 99 or L.get("open"): self.fail("choose tag=%d: device %s, the rules divide the loop" % (tag, f["dev"]))
        c = L["cut"]; L["parts"] = {D: dict(off=o, n=m, bytes=self.own_bytes(D, dict(L, out=m * (L["out"] // L["n"])), "c"), room=None, have=False, on=False, next=False, told=None) for D, (o, m) in c["parts"].items()}; L.update(way="c", open=True, dev=next(iter(c["parts"])), due=False, refused_now=False, chosen_whole=True)
        for D in c["parts"]:
            t = c["end"] - c["load"][D]; self.load(D, tag, int(min(t, 1e6) * 1e9 + 0.5) if t > 0 else 0, int(f["at"]))
    def part_took(self, f):   # what a part teaches its device, where nothing of the loop came back
        tag, D = int(f["tag"]), int(f["dev"]); L = self.loops.get(tag); c = L and L.get("cut")
        if not c or L.get("side") != Learnt.DIVIDED or D not in c["parts"] or D in c.setdefault("taught", {}): self.fail("part-took tag=%d dev=%d: no such part, or told already" % (tag, D))
        c["taught"][D] = int(f["told"]); c["waited"][D] = float(f["waited"]); back = any(P["told"][1] for P in (L.get("parts_were") or {}).values())
        if not close(float(f["foreseen"]), c["foreseen"][D]) or back == bool(int(f["told"])): self.fail("part-took tag=%d dev=%d: told=%s, foreseen %s s; the facts say %r, and that %s came back" % (tag, D, f["told"], f["foreseen"], c["foreseen"][D], "some" if back else "nothing"))
        launch = float(f["launch"]); c.setdefault("launch", {})[D] = launch
        if not close(float(f["took"]), launch if float(f["waited"]) < 0 else max(launch - c["back"][D], launch / 16)): self.fail("part-took tag=%d dev=%d: %s s are counted of a launch of %s s that copies its result home in %r" % (tag, D, f["took"], f["launch"], c["back"][D]))
        if int(f["told"]): self.learnt.part(L["entry"], L["of"], L["count"], Learnt.PART + D, c["k"][D], c["foreseen"][D], float(f["took"]))
    def stood(self, f):   # what stood before a launch, by the clock: the choice, an earlier device's refusal and a text's build; and the wait behind other launches (of a division: the end with its parts' waits over the one without)
        L = self.loops.get(int(f["tag"])); c = L and L.get("cut")
        if L is None or not L.get("side") or "stood" in L or float(f["before"]) < -1e-12 or float(f["waits"]) < 0 or L["side"] == Learnt.DIVIDED and set(c.get("taught", {})) != set(c["parts"]): self.fail("stood tag=%s: no launch of that loop's that has ended" % f["tag"])
        L["stood"] = (float(f["before"]), float(f["waits"]))
    def part_line(self, f):   # the end of one part, as the layer saw it
        tag, D, off, n, code = int(f["tag"]), int(f["dev"]), int(f["off"]), int(f["n"]), int(f["code"]); L = self.loops.get(tag); P = L and L.get("parts") and L["parts"].get(D); marks, least = int(f["marks"]), int(f["least"])
        if not P or P["told"] is not None or (off, n) != (P["off"], P["n"]): self.fail("part tag=%d dev=%d: no such part, or told already" % (tag, D))
        if int(f["launched"]) and not P["on"] or code == 0 and not int(f["launched"]) or code not in (0, 1, 2, 3, 4) or code == 0 and not int(f["over"]): self.fail("part tag=%d dev=%d: code=%d launched=%s over=%s" % (tag, D, code, f["launched"], f["over"]))
        if (marks != 0) != (least >= 0) or least >= 0 and not off <= least < off + n or marks > n or marks < -1 or code and marks: self.fail("part tag=%d dev=%d: %d marks, the first at %d" % (tag, D, marks, least))
        P["told"] = (code, marks, least, int(f["launched"]) or int(f["queued"])); P["seen"] = int(f["seen"])
        if (P["seen"] > 0) != bool(P["told"][3]) or float(f["took"]) < 0: self.fail("part tag=%d dev=%d: seen=%d took=%s, launched=%s queued=%s" % (tag, D, P["seen"], f["took"], f["launched"], f["queued"]))
    def refuse(self, f):   # a device that is to have a part, and has no text or no memory for it: who says so, and that it can be (what the driver answers is its own word)
        tag, D, why, by = int(f["tag"]), int(f["dev"]), f["why"], f["by"]; L = self.loops.get(tag); P = L and (L.get("parts") or {}).get(D)
        if L is None or L["asked"] and not L.get("chosen_whole") or L.get("split_over") or L.get("parts") and P is None or D not in self.by_copies(L, True): self.fail("refuse tag=%d dev=%d: it was not to have a part" % (tag, D))
        rooms = (("memory", "driver"), ("memory", "host"), ("budget", "plan"), ("budget", "room")); texts = (("text", "driver"), ("memory", "driver"), ("memory", "layer"), ("broken", "driver"), ("busy", "layer"), ("aside", "layer"))
        if (why, by) not in (rooms if P else texts) + (texts if L.get("chosen_whole") else ()):   # (by the model the parts are decided before their texts are asked for)
            self.fail("refuse tag=%d dev=%d: %s, by the %s" % (tag, D, why, by))
        if P and (P["have"] or P["on"]): self.fail("refuse tag=%d dev=%d: its part had its memory" % (tag, D))
        if by == "plan" and int(f["k"]) not in self.beyonds or by == "room" and P["room"] is not False: self.fail("refuse tag=%d dev=%d: the budget had room" % (tag, D))
        if why in ("broken", "aside") and D not in self.aside: self.fail("refuse tag=%d dev=%d: %s, and it was not set aside" % (tag, D, why))
        L.setdefault("refused", set()).add(D); L["refused_now"] = True
    def have(self, f):   # a part has its memory: planned, or in the budget
        tag, D, k = int(f["tag"]), int(f["dev"]), int(f["k"]); L = self.loops.get(tag); P = L and (L.get("parts") or {}).get(D)
        if not P or P["have"] or P["on"]: self.fail("have tag=%d dev=%d: no such part, or told already" % (tag, D))
        sd = self.bodyf[D]["sched"]; g = self.devs[sd]["granule"] if sd >= 0 else 1
        if self.own_of.get(k) != (sd, (P["bytes"] + g - 1) // g) if sd >= 0 else not P["room"]: self.fail("have tag=%d dev=%d: %d bytes that nothing planned nor counted" % (tag, D, P["bytes"]))
        P["have"] = True
    def unready_rule(self, what, tag, unready, L):
        if unready != sum(1 << D for D in L.get("refused", ())): self.fail("%s tag=%d: unready=%#x, and %r have refused a part of it" % (what, tag, unready, sorted(L.get("refused", ()))))
    def divided(self, f, body):   # and of all: what is settled ends at the least iteration that is marked or belongs to a part not done, where not every part is
        tag, least, what = int(f["tag"]), int(f["least"]), body.split(" -> ")[1]; L = self.loops.get(tag); first_ = self.bodyf[min(self.bodyf)]["offload"]
        if L is not None and L.get("parts") and what in ("again", "lost", "end") and not any(P["on"] or P["told"] for P in L["parts"].values()):   # (a part without memory, before anything was queued: divided anew without that device)
            if least: self.fail("divided tag=%d: least=%d -> %s, and nothing was queued" % (tag, least, what))
            if what == "again" and not L.get("refused_now"): self.fail("divided tag=%d: it is to be divided anew, and no part of it was refused" % tag)
            L["parts"] = None; L["open"] = False; L["done"] = what != "again"; L["undivided"] = first_ == 0; L["due"] = what == "again" and first_ == 0; return
        if L is None or not L.get("parts") or any(P["told"] is None for P in L["parts"].values()): self.fail("divided tag=%d: no such division, or a part of it was not told" % tag)
        T = [(P["off"], P["told"]) for P in L["parts"].values()]; lost = any(t[0] == 3 for _, t in T); sent = any(t[3] for _, t in T)
        ends = sorted(P["seen"] for P in L["parts"].values() if P["seen"])
        if ends != list(range(1, len(ends) + 1)): self.fail("divided tag=%d: the parts' ends were seen as %s" % (tag, ends))
        want = "lost" if lost else "end" if sent else "next"; open_ = [o for o, t in T if t[0]] + [t[2] for _, t in T if t[1] < 0]
        due = 0 if what != "end" else -1 if not open_ else min(open_ + [t[2] for _, t in T if t[1] > 0])
        if what != want or least != due: self.fail("divided tag=%d: least=%d -> %s, the parts say %d -> %s" % (tag, least, what, due, want))
        L["parts_were"] = L["parts"]; L["undivided"] = first_ == 0; L["parts"] = None; L["open"] = False; L["split_over"] = True; L["home"] = set(); L["on"] = False
        if what != "next": L["done"] = True
        L["due"] = what == "next" and first_ == 0   # (the choice is made again, without the division)
    @staticmethod
    def piece_of(L, D):   # what device D has of the loop: its part, or the whole
        return None if L is None else L["parts"].get(D) if L.get("parts") else L if L["dev"] == D else None
    def room_line(self, f, body):
        tag, D, own = int(f["tag"]), int(f["dev"]), int(f["own"]); L = self.loops.get(tag); P = self.piece_of(L, D)
        if P is None or own != P["bytes"] or not own: self.fail("room tag=%d dev=%d: no such launch" % (tag, D))
        held = sum(self.rooms.get(D, {}).values()); room = held + own <= self.bodyf[D]["budget"]
        if not body.endswith("taken" if room else "none") or int(f["held"]) != held + (own if room else 0): self.fail("room tag=%d dev=%d: %d bytes held beside %d, the budget %d" % (tag, D, held, own, self.bodyf[D]["budget"]))
        P["room"] = room
        if P is L: L["due"] = not room and bool(L["others"])   # (nothing is launched there: another device where the loop pays is asked next)
        if room: self.rooms.setdefault(D, {})[tag] = own
    def rows_home(self, f):
        tag, D, k = int(f["tag"]), int(f["dev"]), int(f["k"]); L = self.loops.get(tag)
        if L is None or L["way"] != "c" or self.comp_w.get(k) != self.rows_of(L["w"], self.bodyf[D]["sched"]): self.fail("rows-home tag=%d k=%d: not the rows of that loop on device %d" % (tag, k, D))
        L["home"].add(D)
    def on(self, f):   # the launch: on the device chosen, its rows home and its buffers counted before it
        tag, D, copies, k = int(f["tag"]), int(f["dev"]), int(f["copies"]), int(f["k"]); L = self.loops.get(tag); P = self.piece_of(L, D)
        if P is None or copies != (L["way"] == "c"): self.fail("on tag=%d dev=%d copies=%d: the choice was another" % (tag, D, copies))
        if P["on"] and not P.get("next"): self.fail("on tag=%d dev=%d: launched twice" % (tag, D))
        if L.get("parts") and not all(Q["have"] for Q in L["parts"].values()): self.fail("on tag=%d dev=%d: launched before every part has its memory (%r)" % (tag, D, {E: Q["have"] for E, Q in L["parts"].items()}))
        sd = self.bodyf[D]["sched"]; P["on"] = True; P["next"] = False
        if sd >= 0 and P["bytes"]:
            g = self.devs[sd]["granule"]
            if self.own_of.get(k) != (sd, (P["bytes"] + g - 1) // g): self.fail("on tag=%d k=%d: %d bytes of its own, the plan counts %s" % (tag, k, P["bytes"], self.own_of.get(k)))
        if copies:
            for E in self.bodyf:
                if self.bodyf[E]["sched"] >= 0 and self.rows_of(L["w"], self.bodyf[E]["sched"]) and E not in L["home"]: self.fail("on tag=%d: rows that lie in device %d's memory are copied, and were not brought home" % (tag, E))
            if sd < 0 and not P["room"]: self.fail("on tag=%d dev=%d: buffers of %d bytes were not counted" % (tag, D, P["bytes"]))
        elif sd >= 0 and self.comp_w.get(k) != L["w"]: self.fail("on tag=%d k=%d: the plan's ranges are not the loop's" % (tag, k))
    def buffers(self, f):   # a launch by copies ended: its buffers are the budget's again
        k = int(f["k"]); had = self.own_of.pop(k, None); g = self.devs[int(f["dev"])]["granule"]
        if had is None or had[0] != int(f["dev"]) or had[1] * g != int(f["back"]): self.fail("buffers k=%d: %s given back, %s counted" % (k, f["back"], had))
        self.devs[had[0]]["own_g"] -= had[1]
    def plan_drop(self):   # a plan that does not go keeps no room for buffers
        if self.plan is not None: self.devs[self.plan["dev"]]["own_g"] -= self.plan["own"]
        self.plan = None
    @staticmethod
    def at_threads(at, units, w):
        counts, c = [], 1
        for _ in at: counts.append(c); c = units if c * 2 > units else c * 2
        w = max(w, 1); r = at[-1]
        for i in range(len(at)):
            if w == counts[i]: r = at[i]; break
            if i + 1 < len(at) and counts[i] < w < counts[i + 1]: r = at[i] + (at[i + 1] - at[i]) * float(w - counts[i]) / float(counts[i + 1] - counts[i]); break
        return r
    def host_time_w(self, kind, skel, per, n, w):
        h = self.hostf; key = "tree" if skel == 4 else "b64" if kind == 1 else "int" if kind == 2 else "conv"
        measured = 8 if skel == 4 else 24 if kind in (1, 2) else 16
        lst = h[key]
        if lst is None:
            bw, rate = h["bw_1"], h["b64_1"] if kind == 1 else h["int_1"] if kind == 2 else h["conv_1"]
            return -1.0 if bw <= 0 or rate <= 0 else float(n) * max(float(per) / bw, 1.0 / rate)
        if any(v < 1 or v > 10000 for v in lst): return -1.0
        r = self.at_threads([float(v) * 1e7 for v in lst], h["units"], w)
        return float(n) / (r * measured / per)
    def help_cost(self, w):
        if w <= 0: return 0.0
        lst = self.hostf["help"] if self.hostf["have"] else None
        if not lst or any(v < 0 or v > 1000000 for v in lst): return -1.0
        return self.at_threads([float(v) * 1e-6 for v in lst], self.hostf["units"], w + 1)
    @staticmethod
    def map_cut(base, g, n, nd):
        ge = g // 8; first = ((g - base % g) % g) // 8
        if nd <= 0: return 0
        if nd >= n: return n
        j = math.floor((nd - float(first)) / float(ge)); lo = j * ge + first; hi = lo + ge
        lo = min(max(lo, 0), n); hi = min(hi, n)
        return lo if nd - float(lo) <= float(hi) - nd else hi
    @staticmethod
    def tree_starts(x, ln, e, out):
        if ln <= e: out.append(x); return
        left = (ln - 1) // 2 + 1
        Checker.tree_starts(x, left, e, out); Checker.tree_starts(x + left, ln - left, e, out)
    @staticmethod
    def sum_cut(n, nd):
        e = max((n + 63) // 64, PIECE_LEAF); starts = []; Checker.tree_starts(0, n, e, starts); best = 0
        for c in starts + [n]:
            if abs(float(c) - nd) < abs(float(best) - nd): best = c
        return best
    @staticmethod
    def split_count(x, ln, p, eh, cnt):   # cnt = [device subtrees, host nodes]
        if x + ln <= p: cnt[0] += 1; return
        if x >= p and ln <= eh: cnt[1] += 1; return
        left = (ln - 1) // 2 + 1
        Checker.split_count(x, left, p, eh, cnt); Checker.split_count(x + left, ln - left, p, eh, cnt)
    def split(self, f, body):
        tag = int(f["tag"]); dev = int(f["dev"]); kind = int(f["kind"]); skel = int(f["skel"]); n = int(f["n"]); per = int(f["per"])
        w = int(f["w"]); freep = int(f["free"]); pool = int(f["pool"]); forced = int(f["forced"]); share = float(f["share"])
        a = int(f["a"], 16); bq = int(f["b"], 16); g = int(f["g"]); h = self.hostf; d = self.split_devs.get(dev)
        if h is None or d is None: self.fail("a division without the facts of the adoption (hostfacts, devfacts)")
        if g != d["granule"]: self.fail("split: the granule %d is not the device's %d" % (g, d["granule"]))
        if per != (24 if skel == 2 else 8 if skel == 4 else 16): self.fail("split: %d bytes an element for skeleton %d" % (per, skel))
        if forced != (h["split_mode"] == 2): self.fail("split: forced=%d under split mode %d" % (forced, h["split_mode"]))
        if w < 0 or w > max(pool - 1, 0) or (not freep and w): self.fail("split: %d idle workers counted %s (the pool has %d)" % (w, "with the pool free" if freep else "with the pool busy", pool))
        shared = d["sched"] >= 0; sumk = skel == 4
        lat = d["launch"]; ml = d["ml"] if shared else 0.0
        mv, home = 0.0, 0.0
        if shared:
            if tag not in self.moves_tag: self.fail("split tag=%d: no moves line of the scheduler before it" % tag)
            mv, home = self.moves_tag.pop(tag)
            if home < 0: home = 0.0
            if tag not in self.result_tag: self.fail("split tag=%d: no result line of the scheduler before it" % tag)
            res, rhome = self.result_tag.pop(tag)
        rate = d["b64"] if kind == 1 else d["int"] if kind == 2 else d["conv"]
        work = -1.0 if d["bw"] <= 0 or rate <= 0 else float(n) * max(float(per) / d["bw"], 1.0 / rate)
        tb_log, th_log = float(f["tb"]), float(f["th"])
        if tb_log < 0: tb = -1.0
        elif shared:
            if mv < 0 or work < 0 or lat < 0: tb = -1.0
            else:
                ml2 = ml if ml >= 0 else 0.0; rb = 8.0 if sumk else float(n) * 8
                tb = lat + work + mv + res
                if rb < float(d["ret"]): tb += ml2 + rb / d["move_out"]
        else: tb = -1.0 if work < 0 or lat < 0 else lat + work
        th = -1.0 if th_log < 0 else self.host_time_w(kind, skel, per, n, pool) + home
        if shared and not sumk: home += rhome   # (V9e: the whole on the host makes a row of its own, a division's tail is the result's)
        tw = self.host_time_w(kind, skel, per, n, w + 1) if h["have"] else -1.0
        fd = lat + (ml if ml > 0 else 0.0); fh = self.help_cost(w)
        fs = d["split"] if d["split"] >= 0 else h["split"] if h["have"] else -1.0
        known = tb >= 0 and th >= 0 and tw >= 0 and lat >= 0 and fh >= 0 and fs >= 0 and mv >= 0
        kd = self.split_corr.get((0, skel, kind), 1.0); kh = self.split_corr.get((1, skel, kind), 1.0)
        cd = ch = nd = t = 0.0; k = nsub = 0; divide = False
        hr = 0.0
        if known:   # (the review's F2: the tail's moves home are waited for before the launch, apart from the host's rate)
            cd = (tb - fd) / float(n) * kd; ch = tw / float(n) * kh; hr = home / float(n)
            if cd <= 0 or ch <= 0: known = False
        if forced: nd = share * float(n)
        elif known: nd = min(max((ch * float(n) + fh - fd) / (cd + ch), 0.0), float(n))
        if forced or known:
            k = (self.sum_cut(n, nd) if n > 2 * PIECE_LEAF else 0) if sumk else self.map_cut(a, g, n, nd)
            if not sumk and shared and bq and bq % g != a % g: k = 0   # (the review's F3: no cut where the granules of every operand begin)
            if sumk and 0 < k < n: cnt = [0, 0]; self.split_count(0, n, k, n, cnt); nsub = cnt[0]
            fd2 = float(nsub) * lat + (ml if ml > 0 else 0.0) if sumk else fd
            if known: t = hr * float(n - k) + max(fd2 + cd * float(k), fh + ch * float(n - k))
            tbc, thc = fd + (tb - fd) * kd, th * kh
            divide = 0 < k < n and (bool(forced) or (known and t + fs < min(tbc, thc)))
        want = {"tb": tb, "th": th, "tw": tw, "mv": mv if shared else 0.0, "home": home, "lat": lat, "ml": ml, "fh": fh, "fs": fs, "kd": kd, "kh": kh,
                "cd": cd, "ch": ch, "nd": nd, "t": t}
        for key, v in want.items():
            if not close(v, float(f[key])): self.fail("split tag=%d: %s is %s, the model makes %r" % (tag, key, f[key], v))
        if int(f["k"]) != k or int(f["nsub"]) != nsub or int(f["known"]) != int(known):
            self.fail("split tag=%d: k=%s nsub=%s known=%s, the model makes %d, %d, %d" % (tag, f["k"], f["nsub"], f["known"], k, nsub, known))
        if body.endswith("-> divide") != divide or not (body.endswith("-> divide") or body.endswith("-> whole")):
            self.fail("split tag=%d: the line decides %r, the model %s" % (tag, body[-8:], "divide" if divide else "whole"))
        if divide: self.splits[tag] = {"n": n, "k": k, "nd": nd, "kind": kind, "skel": skel, "w": w, "a": a, "g": g, "forced": forced,
                                       "cd": cd, "ch": ch, "fd": fd, "fh": fh, "lat": lat, "ml": ml, "run": False, "shared": shared, "b": bq}
        elif known and not forced:   # (a decision that keeps the whole: the class's corrections a quarter of the way back to 1)
            for side in (0, 1):
                if (side, skel, kind) in self.split_corr: self.split_corr[(side, skel, kind)] = 1.0 + (self.split_corr[(side, skel, kind)] - 1.0) * 0.75
    def split_run(self, f):
        tag = int(f["tag"]); s = self.splits.get(tag)
        if s is None or s["run"]: self.fail("split-run tag=%d without a decision to divide" % tag)
        res = int(f["res"], 16); n, g = s["n"], s["g"]; k = s["k"]
        if res and s["skel"] != 4 and res % g != s["a"] % g: k = 0 if s["shared"] else self.map_cut(res, g, n, s["nd"])   # (F3: shared memory: no division; unified: the result's own cut)
        eh = nsub = nh = 0
        if s["skel"] == 4:
            eh = max((n - k + 8 * (s["w"] + 1) - 1) // (8 * (s["w"] + 1)), PIECE_LEAF); cnt = [0, 0]; self.split_count(0, n, k, eh, cnt); nsub, nh = cnt
        if (int(f["k"]), int(f["nsub"]), int(f["nh"]), int(f["eh"])) != (k, nsub, nh, eh):
            self.fail("split-run tag=%d: k=%s nsub=%s nh=%s eh=%s, the rules make %d, %d, %d, %d" % (tag, f["k"], f["nsub"], f["nh"], f["eh"], k, nsub, nh, eh))
        if s["skel"] != 4 and res and (res + 8 * k) % g != 0 and 0 < k < n: self.fail("split-run tag=%d: the result's cut %d is not where its granules begin" % (tag, k))
        if s["skel"] != 4 and s["shared"] and 0 < k < n and any(q and (q + 8 * k) % g != 0 for q in (s["a"], s["b"], res)):   # (F3: every operand's cut)
            self.fail("split-run tag=%d: the cut %d is not where the granules of every operand and the result begin" % (tag, k))
        s["run"] = True; s["k"] = k; s["nsub"] = nsub; s["nh"] = nh; s["res"] = res
        if not res or k <= 0 or k >= n: del self.splits[tag]   # (the whole goes on as before: no end of the division)
    # (the review of X177f, F2) a division's host part: of each range only its own granules come home (host-part, then
    # a home-part line a range with a granule to move: the moves of send_granules over those granules, why host_part);
    # the moves of each computation are noted by its number, and at a division's end no granule its host part sent home
    # may have gone back to the device by its plan
    def host_part(self, f):
        if f["k"] in self.redos: self.redo_ranges(f)
        self.no_pending("host-part"); self.comp_seen.add(f["k"]); self.comp_w[int(f["k"])] = self.ranges(f.get("w", ""))
        self.host_w = {"k": f["k"], "w": self.ranges(f.get("w", "")), "next": 0, "seen": set(), "part": True}
    # (V8a) the marked iterations of a body's launch, n of them in its result of es bytes each: marks of them (-1: more than
    # there was room for), least the first; where the computation was planned, its end was read well, and the ranges come next
    def redo(self, f):
        k, n, es, marks, least = f["k"], int(f["n"]), int(f["es"]), int(f["marks"]), int(f["least"])
        if not 0 <= least < n or not (marks == -1 or 1 <= marks <= min(n - least, 8190)): self.fail("redo k=%s: %d marks of %d iterations from %d on" % (k, marks, n, least))
        if k == "0": return
        if k not in self.ended_ok: self.fail("redo k=%s: no computation of that number has ended well" % k)
        res = [r for r in self.comp_w[int(k)] if r[2]]
        if len(res) != 1 or res[0][1] != n * es: self.fail("redo k=%s: %d iterations of %d bytes are not its result %s" % (k, n, es, self.ranges_text(res)))
        if es: self.redos[k] = (res[0][0], n, es, marks, least)
    def redo_ranges(self, f):
        p, n, es, marks, least = self.redos.pop(f["k"]); w = self.ranges(f["w"]); at = p + least * es
        if not 1 <= len(w) <= 32 or w[0][0] != at: self.fail("host-part k=%s: %d ranges from %#x on, the least mark is at %#x" % (f["k"], len(w), w[0][0] if w else 0, at))
        for q, nq, wr in w:
            if q < at or not nq or nq % es or q + nq > p + n * es or not wr: self.fail("host-part k=%s: %#x:%d:%d is no part of the result that its marks leave" % (f["k"], q, nq, wr))
            at = q + nq
        room = sum(r[1] for r in w) // es
        if room < marks or (marks == -1 and room != n - least): self.fail("host-part k=%s: room for %d iterations, %d marks from %d of %d on" % (f["k"], room, marks, least, n))
    def next_home_part(self):
        h = self.host_w
        if h.get("lost"): return None   # (X226) a move met the lost device: the units after it stay
        while h["next"] < len(h["w"]):
            q, nq, wr = h["w"][h["next"]]; h["next"] += 1
            u = self.unit_at(q) if q and nq else None
            if u is None or u["dev"] < 0: continue
            b, a, g0, g1 = self.granules(u["dev"], q, nq)
            if a is None: continue
            if any(a["belief"][gg] and not a["pins"][gg] for gg in range(g0, g1)): return (u, g0, g1, q, nq)
        return None
    def home_part(self, f):
        h = self.host_w
        if h is None or not h.get("part") or h["k"] != f["k"]: self.fail("home-part outside a division's host part")
        self.no_pending("home-part"); self.end_home_unit()
        nx = self.next_home_part()
        if nx is None: self.fail("home-part k=%s u=%s: the rules bring nothing more home" % (f["k"], f["u"]))
        u, g0, g1, q, nq = nx
        if (u["id"], q, nq) != (int(f["u"]), int(f["base"], 16), int(f["bytes"])):
            self.fail("home-part k=%s u=%s %s:%s: the rules unit %d %#x:%d" % (f["k"], f["u"], f["base"], f["bytes"], u["id"], q, nq))
        self.pending.extend(self.send_plan(u, g0, g1, None, "host_part")); h["current"] = u
    def split_claim(self, f):   # (the review's F4) the pool's helped computation claimed behind the moves home and the plan
        tag = int(f["tag"]); s = self.splits.get(tag)
        if s is None or not s["run"]: self.fail("split-claim tag=%d without its run" % tag)
        hk, pk = f["hk"], f["pk"]
        if hk != "0" and hk not in self.comp_seen: self.fail("split-claim tag=%d: claimed before the moves home of its host part (k=%s)" % (tag, hk))
        if pk != "0" and pk not in self.comp_seen: self.fail("split-claim tag=%d: claimed before its plan (k=%s)" % (tag, pk))
        s["claim"] = (int(hk), int(pk))
    def note_move(self, k, m):   # a move judged and made: noted by its computation's number
        self.comp_moves.setdefault(k, []).append((m[0], m[1], m[2]))
    # (the review of X177f, F2) the ranges of a division, as the layer gives them to the host part's moves home (part 0:
    # every range's tail, a sum's result none) and to the device part's plan (part 1: every range's head, a sum's operand
    # only up to the granule its cut lies in, which is the host part's, and a sum's result whole)
    def division_ranges(self, s, part):
        n, k, g, a, b, res, sumk = s["n"], s["k"], s["g"], s["a"], s["b"] or 0, s["res"], s["skel"] == 4
        if part == 0:
            return [(a + 8 * k, 8 * (n - k), 0), (b + 8 * k if b else 0, 8 * (n - k) if b else 0, 0), (0 if sumk else res + 8 * k, 0 if sumk else 8 * (n - k), 1)]
        head = 8 * k
        if sumk: e = (a + head) // g * g; head = e - a if e > a else 0
        return [(a if head else 0, head, 0), (b, 8 * k if b else 0, 0), (res, 8 * s["nsub"] if sumk else 8 * k, 1)]
    @staticmethod
    def ranges_text(w): return ",".join("%#x:%d:%d" % r for r in w)
    def split_end(self, f):
        tag = int(f["tag"]); s = self.splits.pop(tag, None)
        if s is None or not s["run"]: self.fail("split-end tag=%d without its run" % tag)
        hk, pk = int(f.get("hk", "0")), int(f.get("pk", "0"))
        if "claim" in s and s["claim"] != (hk, pk): self.fail("split-end tag=%d: its moves home and plan (k=%d, %d) are not those its claim came behind %s (F4)" % (tag, hk, pk, s["claim"]))
        gone = [(p0, nb) for p0, nb, to in self.comp_moves.pop(hk, []) if to == "host"] if hk else []
        back = [(p0, nb) for p0, nb, to in self.comp_moves.pop(pk, []) if to == "device"] if pk else []
        for p0, nb in gone:
            for p1, nc in back:
                if p0 < p1 + nc and p1 < p0 + nb: self.fail("split-end tag=%d: %#x:%d went home for the host's part and back to the device by the plan (F2)" % (tag, max(p0, p1), min(p0 + nb, p1 + nc) - max(p0, p1)))
        for part, kk in ((0, hk), (1, pk)):   # (F2) the ranges of the host part's moves home and of the plan, by the rules
            if not kk: continue
            got = self.comp_w.pop(kk, None); want = self.division_ranges(s, part)
            if got is None: self.fail("split-end tag=%d: no line of its %s (k=%d)" % (tag, ("host part", "plan")[part], kk))
            if got != want: self.fail("split-end tag=%d: its %s took %s, the rules %s" % (tag, ("host part", "plan")[part], self.ranges_text(got), self.ranges_text(want)))
        n, k = s["n"], s["k"]
        if int(f["k"]) != k: self.fail("split-end tag=%d: k=%s, the run's %d" % (tag, f["k"], k))
        ok, hist = int(f["ok"]), int(f["history"])
        want_w = min(s["w"], (s["nh"] if s["skel"] == 4 else (n - k + s["g"] // 8 - 1) // (s["g"] // 8)) - 1)
        if int(f["came"]) > max(want_w, 0): self.fail("split-end tag=%d: %s helpers came where %d were called" % (tag, f["came"], want_w))
        if ok and not s["forced"] and s["cd"] > 0 and s["ch"] > 0 and not hist: self.fail("split-end tag=%d: a division that ended well kept no history" % tag)
        if hist and (not ok or s["forced"]): self.fail("split-end tag=%d: a history of a division that %s" % (tag, "was forced" if s["forced"] else "did not end well"))
        if not hist: return
        fd = float(s["nsub"]) * s["lat"] + (s["ml"] if s["ml"] > 0 else 0.0) if s["skel"] == 4 else s["fd"]
        ph, pd = s["fh"] + s["ch"] * float(n - k), fd + s["cd"] * float(k)
        if not (close(ph, float(f["ph"])) and close(pd, float(f["pd"]))): self.fail("split-end tag=%d: predicted %s and %s, the model %r and %r" % (tag, f["ph"], f["pd"], ph, pd))
        mh, md, before, bound = float(f["host"]), float(f["dev"]), int(f["dev_before"]), float(f["bound"])
        cls = (s["skel"], s["kind"]); oh = self.split_corr.get((1,) + cls, 1.0); od = self.split_corr.get((0,) + cls, 1.0)
        nh2 = oh * mh / ph; nd2 = od
        if not before: nd2 = od * md / pd
        elif bound < pd: nd2 = od * bound / pd
        nh2 = min(max(nh2, 0.125), 8.0); nd2 = min(max(nd2, 0.125), 8.0)
        if not (close(nh2, float(f["corr_h"])) and close(nd2, float(f["corr_d"]))): self.fail("split-end tag=%d: corrections %s and %s, the history makes %r and %r" % (tag, f["corr_h"], f["corr_d"], nh2, nd2))
        self.split_corr[(1,) + cls] = nh2; self.split_corr[(0,) + cls] = nd2

    # ---- arenas, granules, units ----
    def arena_of(self, p):
        for b, a in self.arenas.items():
            if b <= p < b + a["bytes"]: return b, a
        return None, None
    def granules(self, dev, p, n):
        b, a = self.arena_of(p)
        if a is None or a["dev"] != dev or n == 0: return None, None, 0, 0
        g = self.devs[dev]["granule"]; off = p - b
        g0, g1 = off // g, min((off + n + g - 1) // g, a["ng"])
        return (b, a, g0, g1) if g1 > g0 else (None, None, 0, 0)
    def believe(self, dev, a, g, to):
        d = self.devs[dev]
        if to == 2 and not (a["sim_adv"][g] & READ_MOSTLY): self.fail("a read copy believed on granule %d where the sim's advice is not read-mostly" % g)
        if not a["belief"][g] and to: d["on_g"] += 1
        if a["belief"][g] and not to: d["on_g"] -= 1
        a["belief"][g] = to
    def unit_at(self, p):
        i = bisect.bisect_right(self.bases, p) - 1
        if i < 0: return None
        u = self.base_unit[self.bases[i]]
        return u if p < u["base"] + max(u["bytes"], 1) else None
    def unit_on(self, u):
        if u["dev"] < 0: return 0
        b, a, g0, g1 = self.granules(u["dev"], u["base"], u["bytes"])
        return 0 if a is None else sum(1 for g in range(g0, g1) if a["belief"][g])
    def count_granules(self, u, by):
        if u["dev"] < 0: return
        b, a, g0, g1 = self.granules(u["dev"], u["base"], u["bytes"])
        if a is None: return
        for g in range(g0, g1): a["nunits"][g] += by
    def add_unit(self, u):
        old = self.base_unit.get(u["base"])
        if old is not None: self.fail("unit %d where unit %d is, with no stale line" % (u["id"], old["id"]))
        self.units[u["id"]] = u; bisect.insort(self.bases, u["base"]); self.base_unit[u["base"]] = u
        self.count_granules(u, 1)
    def drop_unit(self, u):
        self.lru_remove(u); self.count_granules(u, -1)
        del self.units[u["id"]]; i = bisect.bisect_left(self.bases, u["base"]); del self.bases[i]; del self.base_unit[u["base"]]
        if u["dev"] >= 0:   # (V9a: a granule it shared, on the device: the unit left on it is listed)
            b, a, g0, g1 = self.granules(u["dev"], u["base"], u["bytes"])
            for g in sorted({g0, g1 - 1}) if a is not None else ():
                if a["belief"][g] and a["nunits"][g]: self.list_units_on(u["dev"], b, g, g + 1)
    def site(self, s, make=True):
        if s in ("0", "(nil)"): return None
        if not make: return self.sites.get(s)
        return self.sites.setdefault(s, {"blocks": 0, "offered": 0, "freed_unoffered": 0, "host_offered": 0, "back_and_forth": 0,
                                         "known": 0, "offers": 0, "escapes": 0, "writes": 0, "reads": 0, "repeats": 0})
    # ---- the lists of candidates ----
    def lru_class(self, u):
        s = self.site(u["site"], make=False)
        return (4 if s and s["known"] and s["repeats"] else 0) + (2 if u["kind"] == "name" else 0) + (1 if u["last"] > 0 else 0)
    def lru_remove(self, u):
        if u.get("lru") is None: return
        self.devs[u["dev"]]["lru"][u["lru"]].remove(u["id"]); u["lru"] = None
    def lru_append(self, u):   # into its list by its last use, then its number: least recently used first (N3)
        self.lru_remove(u)
        if u["dev"] < 0: return
        c = self.lru_class(u); L = self.devs[u["dev"]]["lru"][c]; key = (u["last"], u["id"])
        i = len(L)
        while i > 0 and (self.units[L[i - 1]]["last"], L[i - 1]) > key: i -= 1
        L.insert(i, u["id"]); u["lru"] = c
    def list_units_on(self, dev, b, g0, g1, to_device=True):   # (N3) to the device: the units in no list listed; home: those with nothing there unlisted
        gs = self.devs[dev]["granule"]; lo, hi = b + g0 * gs, b + g1 * gs; cand = []
        u = self.unit_at(lo)
        if u is not None: cand.append(u)
        j = bisect.bisect_right(self.bases, lo)
        while j < len(self.bases) and self.bases[j] < hi: cand.append(self.base_unit[self.bases[j]]); j += 1
        for u in cand:
            if u["dev"] == dev and to_device and u.get("lru") is None: self.lru_append(u)
            elif u["dev"] == dev and not to_device and u.get("lru") is not None and not self.unit_on(u): self.lru_remove(u)
    # ---- ranges ----
    @staticmethod
    def ranges(text):
        if not text: return []   # (the review of X226, F1: a working set of no range, "w=")
        if text.endswith("+"): raise ValueError("a working set the log could not name whole (it ends in +)")   # (X226: W_TEXT)
        out = []
        for part in text.split(","):
            p, n, wr = part.split(":"); out.append((int(p, 16), int(n), int(wr)))
        return out
    def in_w_granule(self, dev, base, g, w, upto=None):
        gs = self.devs[dev]["granule"]; lo = base + g * gs; hi = lo + gs
        return any(p and n and p < hi and p + n > lo for p, n, wr in (w if upto is None else w[:upto]))
    def w_units(self, dev, w):   # W's units of the device, each once, in the order of W
        out = []
        for p, n, wr in w:
            u = self.unit_at(p) if p else None
            if u is not None and u["dev"] == dev and u not in out: out.append(u)
        return out
    def no_pending(self, at):
        self.expand()
        if self.pending: self.fail("%s: the rules expect the moves %s first" % (at, [("%#x:%d:%s" % m[:3]) if not isinstance(m[0], str) else ("unadvise %#x:%d" % m[1:3]) if m[0] == "unadvise"
                                                                                  else ("%s of unit %d" % (m[0], m[1]["id"])) for m in self.pending[:3]]))
    # ---- a refresh, from the sim's answers alone ----
    def take_answers(self, dev, a, base, g0, g1):
        """the sim's answers for the granules [g0, g1) of the arena at `base`, asked in chunks: None where the sim refused"""
        if not self.devs[dev]["where"]: return None   # (X176e) a backend without `where` (CUDA) is asked nothing (ask_where)
        if self.refused: self.refused -= 1; return None
        gs = self.devs[dev]["granule"]; out = []
        while len(out) < g1 - g0:
            if not self.answers: self.fail("a refresh of granules %d to %d of %#x without the sim's answers" % (g0, g1, base))
            p, m = self.answers.pop(0)
            if p != base + (g0 + len(out)) * gs: self.fail("the sim answered for %#x, the rules ask for %#x" % (p, base + (g0 + len(out)) * gs))
            out.extend(int(c) for c in m)
        if len(out) != g1 - g0: self.fail("the sim's answers cover %d granules, the rules ask for %d" % (len(out), g1 - g0))
        return out
    def refresh(self, u, f):
        """the scheduler's refresh of u (its line f, or None where the sim refused): the belief from the sim's answers"""
        dev = u["dev"]; d = self.devs[dev]
        b, a, g0, g1 = self.granules(dev, u["base"], u["bytes"])
        if a is None: return
        ans = self.take_answers(dev, a, b, g0, g1)
        if ans is None:
            if f is not None: self.fail("refresh u=%d: the sim refused to answer" % u["id"])
            return
        if f is None: self.fail("refresh of unit %d: the sim answered and no refresh is logged" % u["id"])
        was = now = kept = took = 0
        for k, g in enumerate(range(g0, g1)):
            if a["qseq"][g] >= d["settled"]: kept += 1; was += a["belief"][g] != 0; now += a["belief"][g] != 0; continue
            to = (2 if a["belief"][g] == 2 else 1) if ans[k] else 0
            if a["belief"][g] and not to and a["nunits"][g] == 1 and u["on_device_once"]:
                took += 1; u["touched"].add(k)
            was += a["belief"][g] != 0; now += to != 0; self.believe(dev, a, g, to)
        if took and not u["host_touched"]:
            u["host_touched"] = 1; s = self.site(u["site"], make=False)
            if s is not None: s["back_and_forth"] += 1
        if (int(f["u"]), int(f["was"]), int(f["now"]), int(f["kept"]), int(f["took"])) != (u["id"], was, now, kept, took):
            self.fail("refresh u=%s was=%s now=%s kept=%s took=%s: the rules (from the sim's answers) %d %d %d %d" % (f["u"], f["was"], f["now"], f["kept"], f["took"], was, now, kept, took))
        if not self.unit_on(u): self.lru_remove(u)
        elif u.get("lru") is None: self.lru_append(u)   # (V9a: what a launch took unasked is a candidate as soon as it is seen)
    # ---- moves ----
    def runs(self, dev, base, g0, g1, take, to, why):
        gs = self.devs[dev]["granule"]; out = []; run = None
        for g in range(g0, g1 + 1):
            t = g < g1 and take(g)
            if t and run is None: run = g
            if not t and run is not None: out.append((base + run * gs, (g - run) * gs, to, why)); run = None
        return out
    # ---- read-mostly advice (N2): in force per granule (adv), asked for by the live units on it (advn) ----
    def end_advice(self, u, why):
        """a unit's advice ends: the withdrawals the rules make, ("unadvise", base, bytes, why, unit), granules no other advised
        unit lies on and nothing pins, in runs"""
        if not u["read_mostly"]: return []
        u["read_mostly"] = 0
        b, a, g0, g1 = self.granules(u["dev"], u["base"], u["bytes"])
        if a is None: return []
        for g in range(g0, g1):
            if a["advn"][g]: a["advn"][g] -= 1
        gs = self.devs[u["dev"]]["granule"]
        return [("unadvise",) + m[:2] + (why, u["id"]) for m in self.runs(u["dev"], b, g0, g1, lambda g: a["adv"][g] and not a["advn"][g] and not a["pins"][g], "-", why)]
    def send_plan(self, u, g0, g1, w, why):
        """send_granules, made when it is reached (expand; the review of X226, O2: one range after the other, as the scheduler
        sends them, so that a lost move leaves the ranges behind it with their advice): a unit with a read copy among the
        granules sent ends its advice first; then every granule still believed on the device goes home in runs, but those
        pinned and those W needs"""
        return [("sendplan", u, g0, g1, w, why)]
    def unit_home(self, u, w, why):
        b, a, g0, g1 = self.granules(u["dev"], u["base"], u["bytes"])
        return [] if a is None else self.send_plan(u, g0, g1, w, why)
    def expand(self):
        while self.pending and self.pending[0][0] in ("sendplan", "sendmoves"):
            if self.pending[0][0] == "sendplan":   # (its advice now, then its runs)
                _, u, g0, g1, w, why = self.pending.pop(0)
                b, a = self.arena_of(u["base"]); dev = u["dev"]; out = []
                if any(a["belief"][g] == 2 and not a["pins"][g] and not (w and self.in_w_granule(dev, b, g, w)) for g in range(g0, g1)): out += self.end_advice(u, why)
                self.pending[0:0] = out + [("sendmoves", u, g0, g1, w, why)]
                continue
            _, u, g0, g1, w, why = self.pending.pop(0)
            b, a = self.arena_of(u["base"]); dev = u["dev"]
            def takes(g): return a["belief"][g] and not a["pins"][g] and not (w and self.in_w_granule(dev, b, g, w))
            self.pending[0:0] = self.runs(dev, b, g0, g1, takes, "host", why)
    def take_move(self, f, why_kind):
        self.expand()
        if not self.pending: self.fail("a move the rules do not make: %s %s bytes to %s (%s)" % (f["base"], f["bytes"], f["to"], f["why"]))
        m = self.pending.pop(0)
        if m[0] == "unadvise": self.fail("a move %s:%s (%s) where the rules withdraw advice from %#x:%d first" % (f["base"], f["bytes"], f["why"], m[1], m[2]))
        if (m[0], m[1], m[2], m[3]) != (int(f["base"], 16), int(f["bytes"]), f["to"], f["why"]):
            self.fail("a move %s:%s to %s (%s), the rules %#x:%d to %s (%s)" % (f["base"], f["bytes"], f["to"], f["why"], m[0], m[1], m[2], m[3]))
        return m
    def belief_at(self, p):
        b, a = self.arena_of(p); gs = self.devs[a["dev"]]["granule"]; return a["belief"][(p - b) // gs]
    def renew(self, f):   # (V9e) granules that the launch writes whole, to the device without their contents: a move by its rules
        self.prefetch(dict(f, to="renew", why="operand"))
    def prefetch(self, f):
        p = self.plan
        if f["why"] == "dead": return self.dead_move(f)
        if not self.pending and p is not None and p.get("phase") in ("evict", "operands") and f["why"] == "operand": self.next_operand_moves()
        m = self.take_move(f, None)
        dev = self.arena_of(m[0])[1]["dev"]; d = self.devs[dev]
        d["qseq"] += 1
        if int(f["seq"]) != d["qseq"]: self.fail("prefetch seq=%s: the rules number it %d" % (f["seq"], d["qseq"]))
        st = int(f["status"])
        if st == 0: self.note_move(int(f["k"]), m)
        if st == 0:
            b, a = self.arena_of(m[0]); gs = d["granule"]; g0 = (m[0] - b) // gs
            for g in range(g0, g0 + m[1] // gs):
                self.believe(dev, a, g, (m[4] if len(m) > 4 else 1) if m[2] != "host" else 0); a["qseq"][g] = d["qseq"]; a["sent"][g] = 0 if m[2] != "host" else 2 if f.get("own") else 1
            if f.get("own"): d["own_moves"].add(d["qseq"])   # (V9a) a move home that its computation waits for
            self.list_units_on(dev, b, g0, g0 + m[1] // gs, m[2] != "host")
        elif st != LOST and f["why"] == "evict" and p is not None:   # (V9b's review: a device that has failed refuses the moves home, and the granules stay where they are)
            b, a = self.arena_of(m[0]); g0 = (m[0] - b) // d["granule"]; p.setdefault("stay", set()).update((b, g) for g in range(g0, g0 + m[1] // d["granule"]))
        elif st == LOST:
            self.pending = []; d["lost_move"] = True   # (the review of X177d, S1: a reason for a computation cut into pieces to stop)
            self.plan_drop()
            # (X226) the work the move belongs to ends there: the rules behind a computation give its other units nothing (its
            # current unit's own lines, return-part and handed, still follow), the host's work and host part bring no unit more
            if self.after is not None and self.after.get("phase") == "rest": self.after["rest"] = []
            if self.host_w is not None: self.host_w["lost"] = True
    def unadvise(self, f):
        if not self.pending or self.pending[0][0] != "unadvise": self.fail("an unadvise the rules do not give: %s:%s (%s)" % (f["base"], f["bytes"], f["why"]))
        m = self.pending.pop(0)
        b0, a0 = self.arena_of(int(f["base"], 16))
        if a0 is not None and self.devs[a0["dev"]].get("backend") == "sim":   # (the third review's M1) the sim's own line of the withdrawal, a pairing
            gs = self.devs[a0["dev"]]["granule"]; g0 = (int(f["base"], 16) - b0) // gs
            want = {(b0, g) for g in range(g0, g0 + int(f["bytes"]) // gs)}
            if not want <= self.withdrawn: self.fail("unadvise %s:%s: the sim did not withdraw the advice there" % (f["base"], f["bytes"]))
        if (m[1], m[2], m[3], m[4]) != (int(f["base"], 16), int(f["bytes"]), f["why"], int(f["u"])):
            self.fail("unadvise u=%s %s:%s (%s), the rules u=%d %#x:%d (%s)" % (f["u"], f["base"], f["bytes"], f["why"], m[4], m[1], m[2], m[3]))
        b, a = self.arena_of(int(f["base"], 16)); dev = a["dev"]; gs = self.devs[dev]["granule"]; g0 = (int(f["base"], 16) - b) // gs
        for g in range(g0, g0 + int(f["bytes"]) // gs):
            a["adv"][g] = 0
            if a["belief"][g] == 2: self.believe(dev, a, g, 0)
    def sim_advise(self, f):   # (the sim's own line: the advice it took, set or withdrawn)
        p = int(f["base"], 16); b, a = self.arena_of(p)
        if a is None: return
        gs = self.devs[a["dev"]]["granule"]; g0 = (p - b) // gs; bits = int(f["bits"])
        for g in range(g0, min(g0 + int(f["granules"]), a["ng"])):
            if int(f["unset"]):
                a["sim_adv"][g] &= ~bits
                if bits & READ_MOSTLY: self.withdrawn.add((b, g))
            else: a["sim_adv"][g] |= bits
    # ---- the events ----
    def adopt(self, f):
        d = {}
        for k, v in f.items():
            try: d[k] = int(v)
            except ValueError:
                try: d[k] = float(v)
                except ValueError: d[k] = v
        d.update(tells=d["where"], on_g=0, pinned_g=0, own_g=0, held=0, qseq=0, settled=1, own_seen=0, own_moves=set(), lru=[[] for _ in range(8)], flights={})
        self.devs[d["dev"]] = d
        if d["places"]: self.placing = d["dev"]
    def arena(self, f):
        b = int(f["base"], 16); n = int(f["bytes"]); dev = int(f["dev"]); g = self.devs[dev]["granule"]; ng = (n + g - 1) // g
        self.arenas[b] = {"bytes": n, "ng": ng, "dev": dev, "belief": [0] * ng, "pins": [0] * ng, "nunits": [0] * ng, "qseq": [0] * ng, "sent": [0] * ng,
                          "adv": [0] * ng, "advn": [0] * ng, "sim_adv": [0] * ng}
    def arena_gone(self, f):
        a = self.arenas.pop(int(f["base"], 16), None)
        if a is None: self.fail("an arena given back that was not mapped")
        d = self.devs[a["dev"]]
        d["on_g"] -= sum(1 for x in a["belief"] if x); d["pinned_g"] -= sum(1 for x in a["pins"] if x)
    def place(self, f, line):
        if self.placing is None: self.fail("a placement with no device that takes VEC storage")
        s = self.site(f["site"])
        if s is not None:
            s["blocks"] += 1
            for k in ("known", "offers", "escapes", "writes", "reads", "repeats"): s[k] = int(f[k])
            for k in ("blocks", "offered", "freed_unoffered", "host_offered"):
                if int(f[k]) != s[k]: self.fail("place: the site's %s is %s, the rules count %d" % (k, f[k], s[k]))
        dev = self.devs[self.placing]; n = int(f["bytes"])
        if n < dev["min_shared"]: want, why = "host", "small"
        elif s and s["known"] and s["escapes"] == 0 and s["offers"] == 0: want, why = "host", "host only"
        elif s and s["known"] and s["offers"] > 0: want, why = ("host", "never pays") if self.never_pays(dev, n) else ("shared", "offered")
        elif s and s["offered"] > 0: want, why = "shared", "history offered"
        elif s and s["freed_unoffered"] > 0 and s["host_offered"] == 0: want, why = "host", "history unoffered"
        elif s and s["host_offered"] > 0: want, why = ("host", "history offered on the host, nothing offloaded") if dev["offload"] == 2 else ("shared", "history offered on the host")
        else: want, why = "shared", "default"
        got = re.search(r"-> (\w+) why=(.*)$", line)
        if not got or got.group(1) != want or got.group(2) != why:
            self.fail("place: the log says %r, the rules %s (%s)" % (got.group(0) if got else line, want, why))
    @staticmethod
    def never_pays(d, n):
        if d["offload"] == 2: return True
        if d["offload"] != 0 or not d["host"]: return False
        def t(bw, b64): return None if bw <= 0 or b64 <= 0 else (n // 8) * max(24.0 / bw, 1.0 / b64)
        td, th = t(d["dev_bw"], d["dev_b64"]), t(d["host_bw"], d["host_b64"])
        if td is None or th is None: return False
        return not ((d["launch"] + td) * d["margin"] < th)
    def unit(self, f):
        uid = int(f["u"]); base = int(f["base"], 16); n = int(f["bytes"]); dev = int(f["dev"])
        if dev < 0:   # (a block on the host is a unit only where its site learns: no table that says what it is for)
            s = self.site(f["site"], make=False)
            if s is None or (s["known"] and (s["offers"] > 0 or s["escapes"] == 0)):
                self.fail("unit %d on the host of a site that does not learn" % uid)
        u = {"id": uid, "base": base, "bytes": n, "site": f["site"], "kind": f["kind"], "dev": dev, "pins": 0, "last": 0,
             "offered": 0, "on_device_once": 0, "host_touched": 0, "read_mostly": 0, "touched": set(), "retset": set(), "returned": 0, "lru": None,
             "probing": 0, "probe_every": 0, "since_probe": 0, "prevtook": set(), "fresh": f["how"] == "fresh", "unsure": False}
        if f["how"] not in ("new", "cleared", "lies", "fresh") or (f["how"] in ("lies", "fresh") and f["site"] not in ("0", "(nil)")) or (f["how"] == "cleared" and f["kind"] != "name"):
            self.fail("unit %d: a %s of site %s handed out %r" % (uid, f["kind"], f["site"], f["how"]))   # (V9e: a result as it lies, a generator's block cleared)
        self.add_unit(u)
        if dev >= 0 and f["how"] == "cleared": self.at_home(dev, base, n)
        if dev >= 0:
            d = self.devs[dev]; b, a, g0, g1 = self.granules(dev, base, n)
            if a is not None:
                ans = self.take_answers(dev, a, b, g0, g1)
                if ans is not None:
                    for k, g in enumerate(range(g0, g1)):
                        if a["qseq"][g] < d["settled"]: self.believe(dev, a, g, (2 if a["belief"][g] == 2 else 1) if ans[k] else 0)
                else: u["unsure"] = f["how"] == "lies"   # (V9e)
                if self.unit_on(u): self.lru_append(u)
            want = self.map_text(dev, base, n)
            if f["map"] != want: self.fail("unit %d: map %s, the rules %s" % (uid, f["map"], want))
    def map_text(self, dev, base, n):
        b, a, g0, g1 = self.granules(dev, base, n)
        if a is None: return ""
        t = "".join(str(a["belief"][g]) for g in range(g0, g1))
        return t if len(t) <= 296 else t[:296] + "+"
    def stale(self, f):   # (R1) a stale entry goes as a freed unit does, its advice ended first; its unit line follows
        u = self.units.get(int(f["u"]))
        if u is None: self.fail("stale: no unit %s" % f["u"])
        self.no_pending("stale")
        self.pending.extend(self.end_advice(u, "stale")); self.drop_unit(u)
    def freed(self, f):
        uid = int(f["u"]); u = self.units.get(uid)
        if u is None: self.fail("freed: no unit %d" % uid)
        if u["pins"]: self.fail("freed: unit %d is pinned" % uid)
        if int(f["offered"]) != u["offered"]: self.fail("freed: unit %d offered %s, the rules %d" % (uid, f["offered"], u["offered"]))
        s = self.site(u["site"], make=False)
        if s is not None and not u["offered"]: s["freed_unoffered"] += 1
        self.no_pending("freed")
        self.pending.extend(self.end_advice(u, "freed"))   # (F2, N2) withdrawn where no other advised unit lies and nothing pins
        self.drop_unit(u)
    def release(self, f):
        self.no_pending("release")
        p, n = int(f["base"], 16), int(f["bytes"]); st, sn = f["storage"].split(":"); st, sn = int(st, 16), int(sn)
        if not (st <= p and p + n <= st + sn): self.fail("release %#x: the storage %#x:%d does not hold the block" % (p, st, sn))
        b, a = self.arena_of(st)
        if a is None: self.fail("release outside every arena")
        g = self.devs[a["dev"]]["granule"]; g0, g1 = (st - b + g - 1) // g, min((st - b + sn) // g, a["ng"])
        there = sum(1 for k in range(g0, g1) if a["belief"][k])   # (V9e: they stay where they lie, dead ones where no unit is left on them)
        if int(f["there"]) != there: self.fail("release %#x: %s granules of its storage on the device, the rules %d" % (p, f["there"], there))
    # ---- the plan ----
    def body_line(self, f):   # (V7b) a body's launch: behind the plan of its computation (k), or planned by nobody (k 0: the driver alone)
        if f["k"] != "0" and f["k"] not in self.comp_seen: self.fail("body k=%s: no plan of that computation" % f["k"])
    def plan_begin(self, f):
        self.no_pending("plan-begin")
        dev = int(f["dev"]); w = self.ranges(f.get("w", ""))
        todo = [u for u in self.w_units(dev, w) if u.get("seen_plan") != f["k"]]   # (a plan made again behind a collection asks no unit twice)
        for u in todo: u["seen_plan"] = f["k"]
        own = int(f.get("own", 0)); g = self.devs[dev]["granule"]   # (V9a) the buffers of a launch by copies, beside a working set of none
        if own % g: self.fail("plan-begin k=%s: %d bytes of its own" % (f["k"], own))
        self.devs[dev]["own_g"] += own // g
        self.plan = {"own": own // g, "k": f["k"], "dev": dev, "w": w, "wtext": f.get("w", ""), "phase": "refresh", "todo": todo}
    def plan_refresh(self, f):
        p = self.plan
        while p["todo"]:
            u = p["todo"].pop(0)
            if f is not None and u["id"] == int(f["u"]): self.refresh(u, f); return
            self.refresh(u, None)   # (no line: the sim refused, else this fails)
        if f is not None: self.fail("refresh u=%s: the rules refresh no such unit here" % f["u"])
    def plan_line(self, f):
        p = self.plan
        if p is None or p["k"] != f["k"] or p["phase"] != "refresh": self.fail("plan k=%s without its plan-begin" % f["k"])
        if f.get("w", "") != p["wtext"]:   # (X226) the scheduler printed both from the caller's working set, which it reads under its lock
            self.fail("plan k=%s: the working set of its plan line (w=%s) is not its plan-begin's (w=%s): the caller's working set changed "
                      "while it was planned, a defect outside the scheduler's rules" % (f["k"], f.get("w", ""), p["wtext"]))
        self.plan_refresh(None)
        dev = p["dev"]; d = self.devs[dev]; w = p["w"]; gs = d["granule"]
        wset = need = wfree = 0
        for j, (q, n, wr) in enumerate(w):
            b, a, g0, g1 = self.granules(dev, q, n) if q else (None, None, 0, 0)
            if a is None: continue
            for g in range(g0, g1):
                if self.in_w_granule(dev, b, g, w, j): continue
                wset += 1; wfree += a["pins"][g] == 0; need += a["belief"][g] == 0
        room = self.room(p)
        if int(f.get("own", 0)) != d["own_g"] * gs: self.fail("plan %s: the log says own=%s, the launches in flight %d" % (f["k"], f.get("own"), d["own_g"] * gs))
        for k, v in (("wset", wset * gs), ("need", need * gs), ("room", room * gs), ("pinned", d["pinned_g"] * gs)):
            if int(f[k]) != v: self.fail("plan %s: the log says %s=%s, the rules %d" % (f["k"], k, f[k], v))
        p.update(need=need, collected=int(f["collected"]), since=int(f["allocated_since"]))
        if (d["pinned_g"] + wfree + d["own_g"]) * gs > d["budget"]: p["case"] = "beyond"
        elif need > room: p["case"] = "short"
        else: p["case"] = "fits"
        p["phase"] = "case"
    def room(self, p):
        d = self.devs[p["dev"]]; g = d["granule"]; return d["budget"] // g - max(d["own_g"], (d["held"] + g - 1) // g) - d["on_g"]
    def dead_granules(self, p):
        dev = p["dev"]; out = []
        for b, a in self.arenas.items():
            if a["dev"] != dev: continue
            for g in range(a["ng"]):
                if a["belief"][g] and not a["nunits"][g] and not a["pins"][g] and not self.in_w_granule(dev, b, g, p["w"]): out.append((b, g))
        return out
    def dead_move(self, f):
        p = self.plan
        if p is None or p.get("phase") != "dead": self.fail("a dead granule's move outside a plan's dead phase")
        if p["need"] <= self.room(p): self.fail("a dead granule moved where the plan has room")
        b, a = self.arena_of(int(f["base"], 16)); dev = p["dev"]; gs = self.devs[dev]["granule"]; g0 = (int(f["base"], 16) - b) // gs
        n = int(f["bytes"]) // gs; dead = set(self.dead_granules(p))   # (a run of dead granules, a prefetch a run: the second review)
        if n < 1 or int(f["bytes"]) % gs or f["to"] != "host" or any((b, g) not in dead for g in range(g0, g0 + n)):
            self.fail("prefetch %s:%s (dead): no run of dead granules by the rules" % (f["base"], f["bytes"]))
        for pb, p0, p1 in p.setdefault("dead_runs", []):   # (runs as long as they go: two of one plan never touch)
            if pb == b and (p1 == g0 or g0 + n == p0): self.fail("prefetch %s (dead): a run that %#x granules %d to %d continue" % (f["base"], b, p0, p1))
        p["dead_runs"].append((b, g0, g0 + n))
        d = self.devs[dev]; d["qseq"] += 1
        if int(f["seq"]) != d["qseq"]: self.fail("prefetch seq=%s: the rules number it %d" % (f["seq"], d["qseq"]))
        if int(f["status"]) == 0:
            for g in range(g0, g0 + n): self.believe(dev, a, g, 0); a["qseq"][g] = d["qseq"]; a["sent"][g] = 1
        elif int(f["status"]) == LOST: self.plan_drop()
    def beyond_check(self, f):
        """(N3, invariant 3) the sim's answers for every granule of the device, asked where a plan found no room after every
        candidate: a granule believed on the device that nothing pins, whose move has run and that lies at home fills the
        budget with nothing"""
        dev = int(f["dev"]); d = self.devs[dev]
        if self.beyond_due != dev: self.fail("a beyond-check where no plan found no room")
        self.beyond_due = None
        if not int(f["answered"]):
            if d["where"] and self.refused: self.refused -= 1
            return
        for b, a in list(self.arenas.items()):
            if a["dev"] != dev: continue
            ans = self.take_answers(dev, a, b, 0, a["ng"])
            if ans is None: self.fail("beyond-check: the sim refused to answer")
            bad = [g for g in range(a["ng"]) if a["belief"][g] and not ans[g] and not a["pins"][g] and a["qseq"][g] < d["settled"]]
            if bad: self.fail("invariant 3: a plan beyond the room where %d granules of %#x believed on the device lie at home (%s)" % (len(bad), b, bad[:8]))
    def end_dead(self, p):
        if p.get("phase") == "dead":
            if p["need"] > self.room(p) and self.dead_granules(p): self.fail("plan k=%s: the dead granules stopped while the plan lacks room and some are left" % p["k"])
            p["phase"] = "after-dead"
    def case_line(self, f, line):
        p = self.plan
        if p is None or p["k"] != f["k"]: self.fail("case outside its plan")
        got = line.split()[2]
        if got == "beyond": self.beyonds.add(int(p["k"]))
        if got == "beyond" and p["phase"] == "evict":
            self.finish_evictions(beyond=True); self.plan_drop(); self.beyond_due = p["dev"]; return   # (its beyond-check next)
        if p["phase"] != "case" and p["phase"] != "dead": self.fail("case k=%s %s where the rules have decided the case" % (f["k"], got))
        if got == "dead":
            if p["case"] != "short" or p["phase"] != "case": self.fail("case k=%s dead: the rules have no shortfall here" % f["k"])
            if not self.dead_granules(p): self.fail("case k=%s dead: no dead granule by the rules" % f["k"])
            p["phase"] = "dead"; return
        if p["case"] == "short": p["phase"] = "dead"   # (no dead granule moved: there must be none to move)
        self.end_dead(p)
        want = p["case"]
        if want == "short":
            if self.room(p) >= p["need"]: want = "fits"
            else:
                short = (p["need"] - self.room(p)) * self.devs[p["dev"]]["granule"]
                want = "collect" if not p["collected"] and p["since"] >= short else "evict"
        if got != want: self.fail("case k=%s: the log says %s, the rules %s" % (f["k"], got, want))
        if got in ("collect", "beyond"): self.plan_drop(); return
        if got == "evict":
            sh = (p["need"] - self.room(p)) * self.devs[p["dev"]]["granule"]
            if int(f["shortfall"]) != sh: self.fail("case k=%s evict: shortfall %s, the rules %d" % (f["k"], f["shortfall"], sh))
            d = self.devs[p["dev"]]
            p["phase"] = "evict"; p["cursor"] = [(c, list(d["lru"][c])) for c in range(8)]; p["current"] = None
        else: p["phase"] = "operands"
    def next_candidate(self, p):
        """the next unit of the lists that is no unit in flight and not W's"""
        while p["cursor"]:
            c, ids = p["cursor"][0]
            if not ids: p["cursor"].pop(0); continue
            uid = ids.pop(0); u = self.units.get(uid)
            if u is None or u.get("lru") is None: continue
            if not self.evictable(u, p["w"]): continue   # (X177d: a unit pinned in part, or W's in part, is a candidate for the rest)
            return u
        return None
    def evictable(self, u, w):   # (X177d) a granule of u believed on the device that no computation in flight pins and W does not need
        b, ar, g0, g1 = self.granules(u["dev"], u["base"], u["bytes"])
        return ar is not None and any(ar["belief"][g] and not ar["pins"][g] and not self.in_w_granule(u["dev"], b, g, w) for g in range(g0, g1))
    def evict_refresh(self, f):
        """a refresh during the evictions: the candidates before it that the sim refused, then it"""
        p = self.plan
        while True:
            if p["need"] <= self.room(p): self.fail("refresh during the evictions where the plan has room")
            u = self.next_candidate(p)
            if u is None: self.fail("refresh u=%s: no candidate is left by the rules" % (f["u"] if f else "?"))
            if f is not None and u["id"] == int(f["u"]): self.refresh(u, f); p["current"] = u; return
            self.refresh(u, None)
            if u.get("lru") is not None and self.evictable(u, p["w"]) and p["need"] > self.room(p): self.fail("evict of unit %d expected (the sim refused its answer)" % u["id"])
    def evict(self, f):
        p = self.plan
        if p is None or p.get("phase") != "evict" or p["k"] != f["k"]: self.fail("evict outside an eviction")
        self.no_pending("evict")
        u = p.get("current")
        if u is None:   # (the sim refused to answer: no refresh line; the candidate as the lists give it)
            u = self.next_candidate(p)
            if u is None: self.fail("evict k=%s: no candidate is left by the rules" % f["k"])
            self.refresh(u, None)
        if u["id"] != int(f["u"]): self.fail("evict k=%s: unit %s, the rules unit %d" % (f["k"], f["u"], u["id"]))
        if u.get("lru") is None or not self.evictable(u, p["w"]): self.fail("evict k=%s u=%s: nothing of it the walk may send home" % (f["k"], f["u"]))
        if p["need"] <= self.room(p): self.fail("evict k=%s: the moves have room already" % f["k"])
        p["current"] = None; p["evicting"] = u
        self.pending.extend(self.unit_home(u, p["w"], "evict"))
    def after_eviction(self):
        p = self.plan; u = p.pop("evicting", None)
        if u is not None and not self.unit_on(u): self.lru_remove(u)
        c = p.get("current")
        if c is not None:   # (a refreshed candidate with nothing on the device, or behind whose answer the room is there: no eviction, E1)
            p["current"] = None
            if c.get("lru") is not None and self.evictable(c, p["w"]) and p["need"] > self.room(p): self.fail("evict of unit %d expected behind its refresh" % c["id"])
    def finish_evictions(self, beyond):
        p = self.plan
        self.no_pending("the end of the evictions"); self.after_eviction()
        if beyond:
            if p["need"] <= self.room(p): self.fail("beyond k=%s: the plan has room" % p["k"])
            # (invariant 3, apart from the rules of the lists) every candidate tried, what the device holds by the belief is the
            # pinned granules and W's: a granule beside them is room no rule can make (the second review's N3)
            d = self.devs[p["dev"]]; wg = set()
            for q, n, wr in p["w"]:
                b, ar, g0, g1 = self.granules(p["dev"], q, n) if q else (None, None, 0, 0)
                if ar is not None: wg.update((b, g) for g in range(g0, g1) if ar["belief"][g] and not ar["pins"][g])
            other = d["on_g"] - d["pinned_g"] - len(wg | {(b, g) for b, g in p.get("stay", ()) if self.arenas[b]["belief"][g] and not self.arenas[b]["pins"][g]})
            if other > 0: self.fail("invariant 3: plan k=%s beyond the room where %d granules on the device are neither pinned nor W's" % (p["k"], other))
            while True:   # (every candidate tried: the rest the sim refused, with nothing on the device)
                u = self.next_candidate(p)
                if u is None: break
                self.refresh(u, None)
                if u.get("lru") is not None and self.evictable(u, p["w"]): self.fail("beyond k=%s: the rules evict unit %d" % (p["k"], u["id"]))
        elif p["need"] > self.room(p): self.fail("k=%s: the evictions stopped before the moves had room" % p["k"])
    def next_operand_moves(self):
        p = self.plan
        if p.get("phase") == "evict": self.finish_evictions(beyond=False)
        if p.get("phase") not in ("evict", "operands"): self.fail("plan k=%s: moves of operands before the case is decided" % p["k"])
        p["phase"] = "operands"; p.setdefault("next", 0)
        dev = p["dev"]
        while p["next"] < len(p["w"]):
            q, n, wr = p["w"][p["next"]]; p["next"] += 1
            b, a, g0, g1 = self.granules(dev, q, n) if q else (None, None, 0, 0)
            if a is None: continue
            u = self.unit_at(q)
            as_ = 2 if (u is not None and u["read_mostly"] and not wr) else 1
            every = wr and u is not None and u["unsure"]   # (V9e)
            # (V9e) a used block's granules that the launch writes whole go without their contents, where the device's record allows that; not where
            # another range of the working set lies there too
            r0 = r1 = g1
            if wr and self.devs[dev]["renew"] and u is not None and not u["fresh"] and not any(k != p["next"] - 1 and x and x < q + n and q < x + m for k, (x, m, _) in enumerate(p["w"])):
                gs = self.devs[dev]["granule"]; r0, r1 = (q - b + gs - 1) // gs, (q + n - b) // gs
            how = lambda g: 0 if not (every or not a["belief"][g]) else 2 if r0 <= g < r1 else 1
            moves = [m for kind, to in ((1, "device"), (2, "renew")) for m in self.runs(dev, b, g0, g1, lambda g: how(g) == kind, to, "operand")]
            if moves: self.pending.extend(m + (as_,) for m in sorted(moves)); return True
        return False
    def demote_written(self, p):   # (N2) a granule a range of W writes is no read copy behind the launch
        for q, n, wr in p["w"]:
            b, a, g0, g1 = self.granules(p["dev"], q, n) if (q and wr) else (None, None, 0, 0)
            if q and wr:
                u = self.unit_at(q)
                if u is not None: u["fresh"] = u["unsure"] = False
            if a is None: continue
            for g in range(g0, g1):
                if a["belief"][g] == 2: self.believe(p["dev"], a, g, 1)
    def pin(self, f):
        p = self.plan
        if p is None or p["k"] != f["k"]: self.fail("pin outside its plan")
        self.no_pending("pin")
        if p.get("pins_todo") is None:
            if self.next_operand_moves(): self.fail("pin k=%s: the rules move %#x:%d to the device first" % (f["k"], self.pending[0][0], self.pending[0][1]))
            self.demote_written(p); self.pin_w(p["dev"], p["w"], 1)
            p["pins_todo"] = [u for u in (self.unit_at(q) if q else None for q, n, wr in p["w"]) if u is not None and u["dev"] == p["dev"]]
        if not p["pins_todo"] or p["pins_todo"][0]["id"] != int(f["u"]): self.fail("pin k=%s u=%s: the rules pin %s" % (f["k"], f["u"], p["pins_todo"][0]["id"] if p["pins_todo"] else "nothing more"))
        u = p["pins_todo"].pop(0); u["pins"] += 1
    def pin_w(self, dev, w, by):
        d = self.devs[dev]
        for q, n, wr in w:
            b, a, g0, g1 = self.granules(dev, q, n) if q else (None, None, 0, 0)
            if a is None: continue
            for g in range(g0, g1):
                if by > 0:
                    if a["pins"][g] == 0: d["pinned_g"] += 1
                    a["pins"][g] += 1
                elif a["pins"][g]:
                    a["pins"][g] -= 1
                    if a["pins"][g] == 0:
                        d["pinned_g"] -= 1
                        if a["adv"][g] and not a["advn"][g]: self.pending.append(("unadvise", b + g * d["granule"], d["granule"], "unpinned", 0))   # (N2)
    def pinned(self, f):
        p = self.plan
        if p is None or p["k"] != f["k"]: self.fail("pinned outside its plan")
        self.no_pending("pinned")
        if p.get("pins_todo") is None:   # (a working set of no unit: the moves, then the pins of its granules)
            if self.next_operand_moves(): self.fail("pinned k=%s: the rules move %#x:%d first" % (f["k"], self.pending[0][0], self.pending[0][1]))
            self.demote_written(p); self.pin_w(p["dev"], p["w"], 1); p["pins_todo"] = []
        if p["pins_todo"]: self.fail("pinned k=%s: the rules pin unit %d too" % (f["k"], p["pins_todo"][0]["id"]))
        d = self.devs[p["dev"]]
        if int(f["granules"]) != d["pinned_g"]: self.fail("pinned k=%s: %s granules, the rules %d" % (f["k"], f["granules"], d["pinned_g"]))
        d["flights"][f["k"]] = d["qseq"] + 1
        self.last_w[f["k"]] = (p["dev"], p["w"], p["wtext"])
        if p["own"]: self.own_of[int(f["k"])] = (p["dev"], p["own"])
        self.plan = None
    # ---- behind the computation ----
    def piece_seen(self, f, dev, w):
        """(the review of X177d, S1, S1b) a piece of the computation `cut`: its working set joins the whole its pieces cover,
        range by range; its size is the one size of the computation's pieces"""
        c = self.cuts.setdefault(f["cut"], {"last": {}, "cum": 0, "n": 0, "dev": dev, "lo": {}, "hi": {}, "wr": {}, "piece": f["piece"], "bad": False, "own": self.own_of.get(int(f["k"]), (0, 0))[1]})
        if not int(f["ok"]): c["bad"] = True   # (a piece that ended not ok: the computation stopped)
        if c["dev"] != dev: self.fail("after k=%s: a piece of computation %s on device %d, its pieces on %d" % (f["k"], f["cut"], dev, c["dev"]))
        if f["piece"] != c["piece"]: self.fail("after k=%s: a piece of %s bytes in computation %s, whose pieces have %s" % (f["k"], f["piece"], f["cut"], c["piece"]))
        for q, (p, n, wr) in enumerate(w):
            if not p or not n: continue
            c["lo"][q] = min(c["lo"].get(q, p), p); c["hi"][q] = max(c["hi"].get(q, p + n), p + n); c["wr"][q] = wr
    def finish_whole(self, f):
        """(the review of X177d, S1, S1b) the end of a computation cut into pieces, which every one has: its pieces are in the log,
        and the rules behind it run over the whole they cover, range by range (not over the line's own).  It ends well (ok=1)
        only where every piece did, and its line then names that whole; it stops (ok=0) only for a reason the log shows: a
        piece that ended not ok, pieces that do not cover the whole (a plan beyond the room, a stop), a move that met a lost
        device.  Its pieces have the size the tune gives (whole granules), or the default: an eighth of the budget in granules,
        raised to the least a computation needs (two granules a range for a map, a leaf of the kernel and its slot for a sum)"""
        cut = f["cut"]
        if cut not in self.cuts: self.fail("after k=%s: the end of computation %s, of which the log has no piece" % (f["k"], cut))
        c = self.cuts.pop(cut); line = self.ranges(f.get("w", "")); dev = int(f["dev"])
        if dev != c["dev"]: self.fail("after k=%s: the end of computation %s on device %d, its pieces on %d" % (f["k"], cut, dev, c["dev"]))
        whole = [(c["lo"][q], c["hi"][q] - c["lo"][q], c["wr"][q]) if q in c["lo"] else ((0, 0, line[q][2]) if q < len(line) else (0, 0, 0)) for q in range(max(3, len(line)))]
        covers = [(p, n if p else 0, wr) for p, n, wr in line] == whole
        if int(f["ok"]) and c["bad"]: self.fail("after k=%s: computation %s ends well, but a piece of it ended not ok" % (f["k"], cut))
        if int(f["ok"]) and not covers:   # (the line of one that ended well names the whole its pieces cover, the result's range too)
            self.fail("after k=%s: the end of computation %s names %s, its pieces cover %s" % (f["k"], cut, f["w"], whole))
        if not int(f["ok"]) and not (c["bad"] or not covers or self.devs[dev].get("lost_move")):
            self.fail("after k=%s: computation %s stops, but every piece ended ok, they cover the whole, and no move met a lost device" % (f["k"], cut))
        d = self.devs[dev]; gs = d["granule"]; tune = int(d.get("piece", 0))
        total = line[0][1] if line else 0; sum_ = len(line) > 2 and line[2][1] != total   # (a sum's result is its nodes, a map's as long as its operands)
        k = (2 if len(line) > 1 and line[1][0] and line[1][1] else 1) + (0 if sum_ else 1)
        if tune > 0: want = tune - tune % gs
        else:
            want = d["budget"] // 8; want -= want % gs
            want = max(want, (2 + (PIECE_LEAF * 8 + gs - 1) // gs) * gs if sum_ else 2 * k * gs)
        want = max(want, gs)
        if int(c["piece"]) != want: self.fail("after k=%s: the pieces of computation %s have %s bytes, the rule %d (%s)" % (f["k"], cut, c["piece"], want, "the tune" if tune > 0 else "the default"))
        return whole
    def piece_rule(self, f, dev, w, mode):
        """(X177d, Q2; the review of X177d, C3) the kept part of a computation cut into pieces: the leading granules of its working
        set (range by range, a granule two pieces share counted once) up to budget - 2 * (piece + what a piece's launch takes of the device's own, V9a) stay; the piece across that bound
        keeps the granules it adds below it and the granule it shares with the piece before (edge, keep= the granules below);
        the rest stream; a piece holds at most `piece` granules.  Gives an edge's (keep, shared)"""
        d = self.devs[dev]; gs = d["granule"]; pg = int(f["piece"]) // gs
        c = self.cuts[f["cut"]]
        own = add = 0
        for q, (p, n, wr) in enumerate(w):
            if not p or not n: continue
            g0, g1 = p // gs, (p + n - 1) // gs
            own += g1 - g0 + 1
            last = c["last"].get(q, -1); frm = max(g0, last + 1)
            if g1 >= frm: add += g1 - frm + 1
            c["last"][q] = max(last, g1)
        if own > pg: self.fail("after k=%s: a piece of %d granules where a piece holds %d" % (f["k"], own, pg))
        before = c["cum"]; c["cum"] += add; keep = d["budget"] // gs - 2 * (pg + c["own"]); shared = c["n"] > 0; c["n"] += 1
        want = "keep" if c["cum"] <= keep else "edge" if before <= keep and (before < keep or shared) else "stream"
        if mode != want: self.fail("after k=%s: %s, the kept part's rule %s (%d granules so far, the kept part %d)" % (f["k"], mode, want, c["cum"], keep))
        if mode != "edge": return None
        if int(f.get("keep", -1)) != keep - before: self.fail("after k=%s: edge keep=%s, the kept part's rule %d below its bound" % (f["k"], f.get("keep"), keep - before))
        return (keep - before, shared)
    def after_line(self, f):
        self.no_pending("after")
        self.clock += 1
        mode = f.get("mode")
        if mode == "finish":   # (X177d) the end of a computation cut into pieces: the rules behind it, once, over the whole its pieces cover (S1)
            self.after = {"k": f["k"], "ok": int(f["ok"]), "dev": int(f["dev"]), "w": self.finish_whole(f), "unpins": [], "phase": "rest", "rest": None, "mode": mode}
            return
        if f["k"] not in self.last_w: self.fail("after k=%s: no plan of that computation" % f["k"])
        dev, w, wtext = self.last_w[f["k"]]; ok = int(f["ok"])
        if "w" not in f:   # (the review of X226, O1) a log of a runtime before X226, whose after lines name no working set
            self.fail("after k=%s: the line names no working set (a log of a runtime before X226, which wrote none there)" % f["k"])
        if f.get("w") != wtext:   # (X226) the computation's end is given the working set its plan was given, or the caller broke it
            self.fail("after k=%s: the working set given at its end (w=%s) is not its plan's (w=%s): the caller's working set changed "
                      "between the plan and the end, a defect outside the scheduler's rules" % (f["k"], f.get("w"), wtext))
        if mode in ("keep", "edge", "stream"): self.piece_seen(f, dev, w)
        edge = self.piece_rule(f, dev, w, mode) if mode in ("keep", "edge", "stream") and ok else None
        self.pin_w(dev, w, -1)
        self.after = {"k": f["k"], "ok": ok, "dev": dev, "w": w, "unpins": [], "phase": "unpin", "mode": mode, "edge": edge}
        seen = set()
        for q, n, wr in w:
            u = self.unit_at(q) if q else None
            if u is None or u["dev"] != dev: continue
            if u["pins"] > 0: u["pins"] -= 1
            if u["id"] in seen: continue
            seen.add(u["id"]); self.after["unpins"].append(u)
    def unpin(self, f):
        a = self.after
        if a is None or a["k"] != f["k"] or a["phase"] != "unpin": self.fail("unpin outside its after-phase")
        self.no_pending("unpin")
        if not a["unpins"] or a["unpins"][0]["id"] != int(f["u"]): self.fail("unpin k=%s u=%s: the rules unpin %s" % (f["k"], f["u"], a["unpins"][0]["id"] if a["unpins"] else "nothing"))
        u = a["unpins"].pop(0); self.lru_remove(u); u["last"] = self.clock
        if not a["ok"]:
            if self.unit_on(u): self.lru_append(u)
            return
        u["offered"] = 1; u["on_device_once"] = 1
        s = self.site(u["site"], make=False)
        if s is not None: s["offered"] += 1
        self.lru_append(u)
    def settled(self, f):
        a = self.after
        if a is None or a["k"] != f["k"] or a["phase"] != "unpin": self.fail("settled outside its after-phase")
        self.no_pending("settled")
        if a["unpins"]: self.fail("settled k=%s: the rules unpin unit %d first" % (f["k"], a["unpins"][0]["id"]))
        d = self.devs[a["dev"]]; seq = d["flights"].pop(a["k"], None)
        if a["ok"] and seq is not None and seq > d["settled"]: d["settled"] = seq
        if int(f["seq"]) != d["settled"]: self.fail("settled k=%s seq=%s: the rules %d" % (f["k"], f["seq"], d["settled"]))
        if a["ok"]:   # (what it wrote lies on the device alone)
            for q, n, wr in a["w"]:
                b, ar, g0, g1 = self.granules(a["dev"], q, n) if (q and wr) else (None, None, 0, 0)
                if ar is None: continue
                for g in range(g0, g1):
                    if ar["belief"][g] != 1: self.believe(a["dev"], ar, g, 1)
        if a.get("mode") in ("stream", "edge") and a["ok"]:   # (X177d) a piece behind the kept part: its granules home, but those pinned
            edge = a.get("edge") or (0, False); left = edge[0]
            for q, n, wr in a["w"]:
                u = self.unit_at(q) if q else None
                b, ar, g0, g1 = self.granules(a["dev"], q, n) if (u is not None and u["dev"] == a["dev"]) else (None, None, 0, 0)
                if ar is None: continue
                if a["mode"] == "edge" and edge[1] and q % self.devs[a["dev"]]["granule"]: g0 += 1   # (the granule the piece before shares stays)
                if a["mode"] == "edge": kk = min(left, g1 - g0); g0 += kk; left -= kk   # (C3: up to the kept part's bound)
                if g0 >= g1: continue
                self.pending.extend(self.send_plan(u, g0, g1, None, "stream"))
        a["phase"] = "rest"; a["rest"] = None
    def after_rest(self):
        a = self.after
        if a["rest"] is not None: return
        rest = []; seen = set()
        for (q, n, wr) in a["w"]:
            if not a["ok"] or a.get("mode") in ("keep", "stream", "edge"): break   # (X177d: a piece; the rules wait for the end of the whole)
            u = self.unit_at(q) if q else None
            if u is None or u["dev"] != a["dev"] or u["id"] in seen: continue
            seen.add(u["id"])
            s = self.site(u["site"], make=False); d = self.devs[u["dev"]]
            if wr and u["kind"] != "name" and u["bytes"] < d["return"]: rest.append(("return", u, "result"))
            elif u["kind"] == "name" and s and ((s["known"] and (s["writes"] == 2 or s["reads"] == 2)) or s["back_and_forth"] > 0):
                rest.append(("return", u, "history" if s["back_and_forth"] > 0 else "site"))
            elif not wr and u["kind"] == "value" and u["host_touched"] and d["advise"] and not u["read_mostly"]: rest.append(("advise", u, "read-mostly"))
        a["rest"] = rest
    def after_event(self, ev, f):
        a = self.after
        if a is None or a["k"] != f["k"] or a["phase"] != "rest": self.fail("%s outside its after-phase" % ev)
        self.after_rest(); self.no_pending(ev); self.end_after_unit()
        if not a["rest"]: self.fail("%s k=%s u=%s: the rules give nothing more" % (ev, f["k"], f["u"]))
        kind, u, why = a["rest"].pop(0)
        if kind != ev or u["id"] != int(f["u"]) or why != f.get("why", f.get("advice")):
            self.fail("%s k=%s u=%s (%s): the rules %s of unit %d (%s)" % (ev, f["k"], f["u"], f.get("why", f.get("advice")), kind, u["id"], why))
        if kind == "advise":   # (N2) the unit's granules: the advice in force, the unit among those that ask for it
            u["read_mostly"] = 1
            b, ar, g0, g1 = self.granules(u["dev"], u["base"], u["bytes"])
            if self.devs[u["dev"]].get("backend") == "sim" and any(not (ar["sim_adv"][g] & READ_MOSTLY) for g in range(g0, g1)):   # (X177d) the sim's own line
                self.fail("advise k=%s u=%d: the sim took no read-mostly advice there" % (f["k"], u["id"]))
            for g in range(g0, g1): ar["advn"][g] += 1; ar["adv"][g] = 1
            return
        a["current"] = (u, why)
        if why == "result":   # (N1: a map's result stays a unit; a sum's value goes, the program never holds it)
            self.pending.extend(self.unit_home(u, None, "result")); a["expect"] = "handed" if u["kind"] == "sum" else None; return
        # the return rule (F7, N4, N5): the granules the host took in the last pass, else those returned the last time; those
        # alone where at most half of the unit, the whole unit where more; nothing where nothing is known
        b, ar, g0, g1 = self.granules(u["dev"], u["base"], u["bytes"])
        ng = g1 - g0 if ar is not None else 0
        touched = set(u["touched"]); u["touched"] = set()
        if u["probing"]:   # (X177d) the pass behind a probe: of what was sent home before, what the host took meanwhile stays
            u["probing"] = 0; u["retset"] = u["retset"] & touched
            u["probe_every"] = 0 if not u["retset"] else min(2 * u["probe_every"], PROBE_CAP) if u["probe_every"] else 4
        u["retset"] = u["retset"] | (touched & u["prevtook"]); u["prevtook"] = touched   # (X177d) what the host took in two passes in a row
        nt = len([k for k in u["retset"] if k < ng])
        if not nt and not u["returned"] and ng <= RETURN_FIRST: u["returned"] = 1; self.pending.extend(self.unit_home(u, None, "return")); a["expect"] = None; return
        if not nt: a["expect"] = ("return-none", ng); return
        u["returned"] = 1
        part = 2 * nt <= ng
        if not self.return_pays(u["dev"], nt if part else ng, nt if part else 1, nt): a["expect"] = ("return-dear", nt, ng); return   # (X177d) the facts' weighing
        u["since_probe"] += 1
        if u["since_probe"] >= (u["probe_every"] or 2): u["since_probe"] = 0; u["probing"] = 1; a["expect"] = ("return-probe", nt, ng); return   # (X177d) a probe
        if 2 * nt <= ng:
            for k in sorted(u["retset"]):
                if k < ng: self.pending.extend(self.send_plan(u, g0 + k, g0 + k + 1, None, "return"))
            a["expect"] = ("return-part", nt, ng)
        else: self.pending.extend(self.unit_home(u, None, "return")); a["expect"] = None
    def end_after_unit(self):
        a = self.after
        if a is None or a.get("current") is None: return
        u, why = a["current"]
        if a.get("expect") not in (None,): self.fail("after k=%s: the rules expect %s of unit %d" % (a["k"], a["expect"], u["id"]))
        if not self.unit_on(u): self.lru_remove(u)
        a["current"] = None
    def handed(self, f):
        a = self.after
        if a is None or a.get("expect") != "handed": self.fail("handed outside the return of a sum's value")
        self.no_pending("handed")
        u, why = a["current"]
        if u["id"] != int(f["u"]): self.fail("handed u=%s: the rules unit %d" % (f["u"], u["id"]))
        self.drop_unit(u); a["current"] = None; a["expect"] = None
    def return_part(self, f):
        a = self.after
        if a is None or not isinstance(a.get("expect"), tuple) or a["expect"][0] != "return-part": self.fail("return-part outside a partial return")
        self.no_pending("return-part")
        if (int(f["granules"]), int(f["of"])) != a["expect"][1:]: self.fail("return-part: %s of %s, the rules %s" % (f["granules"], f["of"], a["expect"][1:]))
        a["expect"] = None
    def return_pays(self, dev, moved, runs, spared):   # (X177d) the scheduler's weighing, the same arithmetic in the same order
        d = self.devs[dev]; g = float(d["granule"])
        if d["move_out"] <= 0 or d["fault_out"] <= 0: return True
        return float(runs) * d["move_lat"] + float(moved) * g / d["move_out"] < float(spared) * g / d["fault_out"]
    def return_dear(self, f):
        a = self.after
        if a is None or not isinstance(a.get("expect"), tuple) or a["expect"][0] != "return-dear": self.fail("return-dear where the rules return")
        if (int(f["granules"]), int(f["of"])) != a["expect"][1:]: self.fail("return-dear: %s of %s, the rules %s" % (f["granules"], f["of"], a["expect"][1:]))
        a["expect"] = None
    def return_probe(self, f):
        a = self.after
        if a is None or not isinstance(a.get("expect"), tuple) or a["expect"][0] != "return-probe": self.fail("return-probe where the rules return")
        if (int(f["granules"]), int(f["of"])) != a["expect"][1:]: self.fail("return-probe: %s of %s, the rules %s" % (f["granules"], f["of"], a["expect"][1:]))
        a["expect"] = None
    def return_none(self, f):
        a = self.after
        if a is None or not isinstance(a.get("expect"), tuple) or a["expect"][0] != "return-none": self.fail("return-none where the rules return")
        if int(f["granules"]) != a["expect"][1]: self.fail("return-none: %s granules, the rules %d" % (f["granules"], a["expect"][1]))
        a["expect"] = None
    def done(self, f):
        a = self.after
        if a is None or a["k"] != f["k"]: self.fail("done outside its after-phase")
        if a["phase"] != "rest": self.fail("done k=%s before its settled line" % f["k"])
        self.after_rest(); self.no_pending("done"); self.end_after_unit()
        if a["rest"]: kind, u, why = a["rest"][0]; self.fail("done k=%s: the rules %s unit %d (%s) first" % (f["k"], kind, u["id"], why))
        if int(f["ok"]) != a["ok"]: self.fail("done k=%s: ok %s after %d" % (f["k"], f["ok"], a["ok"]))
        if a["ok"]: self.ended_ok.add(f["k"])   # (V8a)
        self.after = None
    # ---- the host's work ----
    def host(self, f):
        self.no_pending("host")
        self.host_w = {"k": f["k"], "w": self.ranges(f.get("w", "")), "next": 0, "seen": set()}
    def next_home(self):
        h = self.host_w
        if h.get("lost"): return None   # (X226) a move met the lost device: the units after it stay
        while h["next"] < len(h["w"]):
            q = h["w"][h["next"]][0]; h["next"] += 1
            u = self.unit_at(q) if q else None
            if u is None or u["dev"] < 0 or u["id"] in h["seen"]: continue
            h["seen"].add(u["id"])
            if self.unit_on(u): return u
        return None
    def home(self, f):
        h = self.host_w
        if h is None or h["k"] != f["k"]: self.fail("home outside the host's work")
        self.no_pending("home"); self.end_home_unit()
        u = self.next_home()
        if u is None: self.fail("home k=%s u=%s: the rules bring nothing more home" % (f["k"], f["u"]))
        if u["id"] != int(f["u"]): self.fail("home k=%s u=%s: the rules unit %d" % (f["k"], f["u"], u["id"]))
        self.pending.extend(self.unit_home(u, None, "host_work")); h["current"] = u
    def end_home_unit(self):
        h = self.host_w
        if h and h.get("current") is not None:
            if not self.unit_on(h["current"]): self.lru_remove(h["current"])
            h["current"] = None
    def end_host(self):
        if self.host_w is None: return
        self.no_pending("the end of the host's work"); self.end_home_unit()
        nx = self.next_home_part() if self.host_w.get("part") else self.next_home(); u = nx[0] if isinstance(nx, tuple) else nx
        if u is not None: self.fail("host k=%s: the rules bring unit %d home too" % (self.host_w["k"], u["id"]))
        self.host_w = None
    def offered_on_host(self, f):
        u = self.units.get(int(f["u"]))
        if u is None or u["dev"] >= 0 or u["offered"]: self.fail("offered-on-host of unit %s, which is no unoffered unit on the host" % f["u"])
        u["offered"] = 1
        s = self.site(u["site"], make=False)
        if s is not None: s["host_offered"] += 1
    # ---- a loss (4.9) ----
    def lose_line(self, f):
        b = int(f["base"], 16); self.lost_set.setdefault(b, set()).update(int(x) for x in f["lost"].split(",") if x)
    def lost_begin(self, f):
        dev = int(f["dev"]); d = self.devs[dev]; self.lost_settled = d["settled"]; d["settled"] = d["qseq"] + 1
        todo = [self.base_unit[b] for b in self.bases if self.base_unit[b]["dev"] == dev and self.granules(dev, b, self.base_unit[b]["bytes"])[1] is not None]
        self.lost = {"dev": dev, "todo": todo, "answered": False, "checks": []}
    def lost_refresh(self, f):
        L = self.lost
        while L["todo"]:
            u = L["todo"].pop(0)
            if f is not None and u["id"] == int(f["u"]): self.refresh(u, f); L["answered"] = True; L.setdefault("told", set()).add(u["id"]); return
            self.refresh(u, None)
        if f is not None: self.fail("refresh u=%s: no unit of the lost device is left" % f["u"])
    def lost_check(self, f):
        L = self.lost
        if L is None: self.fail("lost-check outside a loss")
        if L["todo"]: self.lost_refresh(None)
        L["checks"].append((int(f["u"]), int(f["live"])))
    def lost_end(self, f):
        L = self.lost
        if L is None: self.fail("lost-end outside a loss")
        if L["todo"]: self.lost_refresh(None)
        dev = L["dev"]
        cands = [self.base_unit[b] for b in self.bases if self.base_unit[b]["dev"] == dev and self.only_there(self.base_unit[b], self.base_unit[b]["id"] in L.get("told", ()))]
        if [u["id"] for u in cands] != [c[0] for c in L["checks"]]:
            self.fail("lost: the units not known at home are %s, the log asks for %s" % ([u["id"] for u in cands], [c[0] for c in L["checks"]]))
        dead = 1 if any(live for uid, live in L["checks"]) else 0
        if int(f["dead"]) != dead: self.fail("lost-end dead=%s: the rules %d" % (f["dead"], dead))
        if dead: self.died = True   # (O2: the program ends here with status 71; whatever another task had begun is cut)
        if L["answered"] and self.lost_set is not None:   # (with the sim's answers the belief is what the loss took)
            for b, a in self.arenas.items():
                if a["dev"] != dev: continue
                took = self.lost_set.get(b, set())
                for g in range(a["ng"]):
                    if (a["belief"][g] == 1) != (g in took) and a["nunits"][g]:
                        self.fail("lost: granule %d of %#x: the belief %d, the loss %s it" % (g, b, a["belief"][g], "took" if g in took else "did not take"))
        self.lost = None
    def only_there(self, u, told):   # (V9a) believed on the device, or, where the backend does not tell, on the way home by a move that nobody has seen end
        b, a, g0, g1 = self.granules(u["dev"], u["base"], u["bytes"]); d = self.devs[u["dev"]]
        open_ = lambda g: a["qseq"][g] >= self.lost_settled if a["sent"][g] == 1 else a["qseq"][g] > d["own_seen"] if a["sent"][g] == 2 else False
        return a is not None and any(a["belief"][g] == 1 or (not told and open_(g)) for g in range(g0, g1))

def check_lines(lines):
    c = Checker(); n = 0; c.last_w = {}
    for line in lines:
        if c.ended is not None and (line.startswith("pa68 sim: ") or line.startswith("pa68 sched: ")):   # (X196) nothing is written behind it
            raise Fail("line %d: a line behind the end of the log: %r" % (c.line_no + 1, line[:120]))
        if line.startswith("pa68 sim: "):
            body = line[len("pa68 sim: "):].rstrip("\n"); f = fields(body); ev = body.split(" ", 1)[0]
            if ev == "where" and body.startswith("where refused"):
                c.refused += 1; a = c.arena_of(int(f["base"], 16))[1]
                if a is not None: c.devs[a["dev"]]["tells"] = 0   # (V9e)
            elif ev == "where": c.answers.append((int(f["base"], 16), f["map"]))
            elif ev == "lose": c.lose_line(f)
            elif ev == "advise": c.sim_advise(f)
            continue
        if not line.startswith("pa68 sched: "): continue
        c.line_no += 1; n += 1; body = line[len("pa68 sched: "):].rstrip("\n"); ev = body.split(" ", 1)[0]; f = fields(body)
        if "w" not in f and re.search(r"(?:^| )w=(?: |$)", body): f["w"] = ""   # (the review of X226, F1: an empty working set is named too)
        try:
            if ev == "log-end" and f["why"] == "exit" and int(f["offers"]) > 0: c.ended = (f["why"], int(f["offers"])); continue   # (V8a's review, F5: a failure ends the run
                #   while another task's offer or loop is in the layer: its lines are cut where it stood, in the middle of its moves too)
            c.expand()   # (the moves of a unit sent home are made when the withdrawals before them have been read)
            if c.beyond_due is not None and ev != "beyond-check": c.fail("a plan beyond the room without its beyond-check")
            if c.again is not None and ev not in ("again", "again-end") or c.lies is not None and ev not in ("lies", "lies-end"): c.fail("a line between those of a comparison's rows (V11)")
            if c.plan is not None and c.plan.get("phase") == "evict" and ev not in ("prefetch", "renew", "evict", "refresh", "case", "unadvise"): c.after_eviction()
            if c.plan is not None and c.plan.get("phase") == "evict" and ev in ("refresh", "case") and not c.pending: c.after_eviction()
            if c.host_w is not None and ev not in ("home", "home-part", "prefetch", "unadvise"): c.end_host()
            if ev == "adopt": c.adopt(f)
            elif ev == "arena": c.arena(f)
            elif ev == "arena-gone": c.arena_gone(f)
            elif ev == "place": c.place(f, body)
            elif ev == "unit": c.unit(f)
            elif ev == "freed": c.freed(f)
            elif ev == "unadvise": c.unadvise(f)
            elif ev == "release": c.release(f)
            elif ev == "plan-begin": c.comp_seen.add(f["k"]); c.comp_w[int(f["k"])] = c.ranges(f.get("w", "")); c.plan_begin(f)
            elif ev == "refresh":
                if c.lost is not None: c.lost_refresh(f)
                elif c.plan is not None and c.plan["phase"] == "refresh": c.plan_refresh(f)
                elif c.plan is not None and c.plan["phase"] == "evict": c.evict_refresh(f)
                else: c.fail("a refresh outside a plan, an eviction and a loss")
            elif ev == "plan": c.plan_line(f)
            elif ev == "case": c.case_line(f, body)
            elif ev == "evict": c.evict(f)
            elif ev == "prefetch": c.prefetch(f)
            elif ev == "renew": c.renew(f)
            elif ev == "pin": c.pin(f)
            elif ev == "pinned": c.pinned(f)
            elif ev == "after": c.after_line(f)
            elif ev == "unpin": c.unpin(f)
            elif ev == "settled": c.settled(f)
            elif ev in ("return", "advise"): c.after_event(ev, f)
            elif ev == "beyond-check": c.beyond_check(f)
            elif ev == "stale": c.stale(f)
            elif ev == "handed": c.handed(f)
            elif ev == "dead-kept": c.fail("a dead granule a computation pins or W needs: a pinned granule with no unit on it (N1)")
            elif ev == "return-part": c.return_part(f)
            elif ev == "return-none": c.return_none(f)
            elif ev == "return-probe": c.return_probe(f)
            elif ev == "return-dear": c.return_dear(f)
            elif ev == "done": c.done(f)
            elif ev == "host": c.host(f)
            elif ev == "home": c.home(f)
            elif ev == "offered-on-host": c.offered_on_host(f)
            elif ev == "left": c.left(f)
            elif ev == "lost-begin": c.lost_begin(f)
            elif ev == "lost-check": c.lost_check(f)
            elif ev == "lost-end": c.lost_end(f)
            elif ev == "devfacts": c.devfacts(f)   # (X177f)
            elif ev == "hostfacts": c.hostfacts(f); c.placing_rule()
            elif ev == "bodyfacts": c.bodyfacts(f)   # (V9a)
            elif ev == "loop": c.loop(f)
            elif ev == "choose": c.choose(f, body)
            elif ev == "divide": c.divide(f, body)   # (V9b)
            elif ev == "shares": c.shares(f)   # (V8h4)
            elif ev == "part-took": c.part_took(f)
            elif ev == "stood": c.stood(f)
            elif ev == "first": c.first_line(f, body)
            elif ev == "next": c.next_line(f, body)   # (V8h: where the next result is made)
            elif ev == "part": c.part_line(f)
            elif ev == "refuse": c.refuse(f)
            elif ev == "have": c.have(f)
            elif ev == "divided": c.divided(f, body)
            elif ev == "undivided": c.undivided(f)
            elif ev == "busy": c.busy(f)
            elif ev == "turn": c.turn(f)   # (V8h)
            elif ev == "untold": c.untold(f)
            elif ev == "verify": pass   # (V11: what a comparison found; tests/tools/verify-check.py reads it)
            elif ev == "verify-runs": c.verify_runs(f)
            elif ev == "lies-begin": c.lies_begin(f)
            elif ev == "lies": c.lies_run(f)
            elif ev == "lies-end": c.lies_end(f)
            elif ev == "again-begin": c.again_begin(f)
            elif ev == "again": c.again_move(f)
            elif ev == "again-end": c.again_end()
            elif ev == "build": c.build(f, body)   # (V8h3)
            elif ev == "built": c.built(f)
            elif ev == "ready": c.ready(f)
            elif ev == "off": c.off(f)
            elif ev == "room": c.room_line(f, body)
            elif ev == "rows-home": c.rows_home(f)
            elif ev == "on": c.on(f)
            elif ev == "buffers": c.buffers(f)
            elif ev == "placing": c.placed(f)
            elif ev == "aside": c.set_aside(f)
            elif ev == "asked": c.asked(f, body)
            elif ev == "own": c.own_line(f, body)
            elif ev == "lost-home": c.lost_home(f)
            elif ev == "moves-home": c.moves_home(f)
            elif ev == "moves": c.moves_line(f, body)
            elif ev == "result": c.result_line(f)   # (V9e)
            elif ev == "split": c.split(f, body)
            elif ev == "split-run": c.split_run(f)
            elif ev == "split-end": c.split_end(f)
            elif ev == "host-part": c.host_part(f)
            elif ev == "home-part": c.home_part(f)
            elif ev == "split-claim": c.split_claim(f)
            elif ev == "body": c.body_line(f)   # (V7b)
            elif ev == "redo": c.redo(f)   # (V8a)
            elif ev == "log-end":   # (X196) the log's last line, written by the run's end: why, and the offers in flight then
                if f["why"] not in ("exit", "lost", "abort"): c.fail("log-end: why=%s" % f["why"])
                c.ended = (f["why"], int(f["offers"])); c.running = int(f.get("running", 0))
            elif ev == "lost-answer":   # (the review of X177d, O2) a loss the backend answered itself: where dead, the program ends here (71)
                if c.lost is not None: c.fail("lost-answer inside a loss of the scheduler's")
                if int(f["dead"]): c.died = True
            else: raise Fail("line %d: an event the rules do not know: %r" % (c.line_no, body[:120]))
        except (KeyError, ValueError, IndexError, TypeError, AttributeError) as e:
            raise Fail("line %d: cannot read %r (%s %s)" % (c.line_no, body[:160], type(e).__name__, e))
        for b, g in c.withdrawn:   # (N2) behind the line that answers the sim's withdrawal, no read copy believed there
            a = c.arenas.get(b)
            if a is not None and g < a["ng"] and a["belief"][g] == 2: c.fail("a read copy believed on granule %d of %#x where the sim's advice is withdrawn" % (g, b))
        c.withdrawn = set()
    if n > 0 and c.ended is None: raise Fail("the log has no end (log-end): the run's end did not end it, or a line behind it was cut")   # (X196)
    if c.died: return n   # (the review of X177d, O2) a loss ended the program (71): another task's plan, after-phase or computation is cut there
    if c.ended is not None and (c.ended[0] != "exit" or c.ended[1] > 0): return n   # (X196) an end with offers in flight, or no exit: their work is cut there
    if c.plan is not None: raise Fail("the log ends inside the plan of computation %s" % c.plan["k"])
    if c.beyond_due is not None: raise Fail("the log ends behind a plan beyond the room without its beyond-check")
    c.end_host(); c.no_pending("the end of the log")
    if c.after is not None: raise Fail("the log ends inside the after-phase of computation %s" % c.after["k"])
    if c.cuts: raise Fail("the log ends with computation %s cut into pieces and not ended (no finish)" % sorted(c.cuts)[0])   # (S1)
    if c.redos: raise Fail("the log ends with the marks of computation %s and no move home for them" % sorted(c.redos)[0])   # (V8a)
    if c.splits: raise Fail("the log ends with division %s decided and not ended" % sorted(c.splits)[0])   # (X177f)
    for D, of in list(c.loads.items()) + list(c.rooms.items()):   # (V9a)
        if of: raise Fail("the log ends with %d of device %d still counted, and nothing in the layer" % (len(of), D))
    if c.on_host and not c.running: raise Fail("the log ends with %d loops on the pool, and nothing in the layer" % c.on_host)   # (V8h)
    due = [t for t in c.loops if c.loops[t].get("due")]
    untold = [t for t in c.loops if c.loops[t].get("open")]
    if untold: raise Fail("the log ends and what became of loop %d on device %d was not told (asked)" % (untold[0], c.loops[untold[0]]["dev"]))
    if due: raise Fail("the log ends with loop %d not given to another device where it pays, though nothing was launched on its last" % due[0])
    if c.placing_due: raise Fail("the log ends with VEC storage on a device that is set aside, and another has a domain")
    if c.own_of: raise Fail("the log ends with the buffers of computation %s still counted" % sorted(c.own_of)[0])
    return n

def self_test(path, only=None):   # (only: the alterations whose name begins so, which must be there; no minimum of kinds)
    lines = open(path, errors="replace").read().split("\n")
    check_lines(lines)
    sched = [i for i, l in enumerate(lines) if l.startswith("pa68 sched: ")]
    def first(pred):
        for i in sched:
            if pred(lines[i][len("pa68 sched: "):]): return i
        return None
    variants = []
    i = first(lambda l: l.startswith("place ") and "-> shared" in l)
    if i is not None: variants.append(("a placement turned", lines[:i] + [lines[i].replace("-> shared", "-> host")] + lines[i + 1:]))
    i = first(lambda l: l.startswith("evict "))
    if i is not None: variants.append(("an eviction dropped", lines[:i] + lines[i + 1:]))
    i = first(lambda l: l.startswith("prefetch "))
    if i is not None: variants.append(("a move added", lines[:i + 1] + [lines[i]] + lines[i + 1:]))
    i = first(lambda l: l.startswith("evict "))
    if i is not None:
        u = re.search(r"u=(\d+)", lines[i]).group(1)
        variants.append(("an eviction of another unit", lines[:i] + [lines[i].replace("u=" + u, "u=" + str(int(u) + 1), 1)] + lines[i + 1:]))
    i = first(lambda l: l.startswith("return "))
    if i is not None: variants.append(("a return dropped", lines[:i] + lines[i + 1:]))
    i = first(lambda l: l.startswith("again "))   # (V11)
    if i is not None: variants += [("again: a move back dropped (V11)", lines[:i] + lines[i + 1:]), ("again: a move back twice (V11)", lines[:i + 1] + lines[i:]),
                                   ("again: less goes back (V11)", lines[:i] + [re.sub(r"bytes=(\d+)", lambda m: "bytes=%d" % (int(m.group(1)) - 65536), lines[i])] + lines[i + 1:])]
    i = first(lambda l: l.startswith("lies look="))
    if i is not None: variants.append(("again: rows that lie on a device forgotten (V11)", lines[:i] + lines[i + 1:]))
    i = first(lambda l: l.startswith("verify-runs ") and l.endswith("by=-1"))
    if i is not None: variants.append(("again: a second computation that ends twice (V11)", lines[:i + 1] + lines[i:]))
    i = first(lambda l: l.startswith("body k=") and not l.startswith("body k=0 "))
    if i is not None: variants.append(("a body's launch of a computation never planned (V7b)", lines[:i] + [re.sub(r"body k=\d+", "body k=999999", lines[i], count=1)] + lines[i + 1:]))
    i = first(lambda l: l.startswith("redo k=") and not l.startswith("redo k=0 "))   # (V8a)
    if i is not None:
        h = next(k for k in range(i, len(lines)) if lines[k].startswith("pa68 sched: host-part "))
        variants += [("marks: the moves home of a launch's dropped (V8a)", lines[:h] + [l for l in lines[h:] if not l.startswith(("pa68 sched: host-part ", "pa68 sched: home-part ")) and "why=host_part" not in l]),
                     ("marks: the least a later one (V8a)", lines[:i] + [re.sub(r"least=(\d+)", lambda m: "least=%d" % (int(m.group(1)) + 1), lines[i])] + lines[i + 1:]),
                     ("marks: of another number of iterations (V8a)", lines[:i] + [re.sub(r" n=(\d+)", lambda m: " n=%d" % (int(m.group(1)) + 1), lines[i])] + lines[i + 1:]),
                     ("marks: a range home beyond the result (V8a)", lines[:h] + [re.sub(r":(\d+):1$", lambda m: ":%d:1" % (int(m.group(1)) + (1 << 30)), lines[h])] + lines[h + 1:])]
        g = next((k for k in range(h, len(lines)) if lines[k].startswith("pa68 sched: home-part ")), None)
        if g is not None:   # (the review, F5) a run that ends in the middle of a loop's moves home: with an offer in flight, and with none
            cut = lines[:g + 1] + ["pa68 sched: log-end why=exit offers=1", ""]; check_lines(cut)
            variants.append(("marks: a run that ends in the middle of the moves home, with nothing in the layer (V8a)", cut[:-2] + ["pa68 sched: log-end why=exit offers=0", ""]))
    # (V9a) a loop's choice: turned, by another time, by another load; its rows not brought home; its buffers' room another
    i = first(lambda l: l.startswith("choose ") and "-> dev=-1" not in l)
    if i is not None:
        turned = lines[i].replace("-> dev=0", "-> dev=1") if ",1:" in lines[i] else lines[i].replace("-> dev=0", "-> dev=-1")
        variants += [("a loop's device another", lines[:i] + [turned] + lines[i + 1:]),
                     ("a loop's time on its device another", lines[:i] + [re.sub(r"of=(\d+):([pc]):([^:]+):([^:]+):", lambda m: "of=%s:%s:%s:%.17g:" % (m.group(1), m.group(2), m.group(3), float(m.group(4)) * 1.01), lines[i], count=1)] + lines[i + 1:]),
                     ("a loop's device with a load nobody put there", lines[:i] + [re.sub(r"(of=\d+:[pc]:[^:]+:[^:]+:)(\d+):", lambda m: "%s%d:" % (m.group(1), int(m.group(2)) + 1000), lines[i], count=1)] + lines[i + 1:])]
    # (V9b) a loop's division: another cut, another end, not made, forgotten; a part whose end is not told, its result half believed
    i = first(lambda l: l.startswith("divide ") and l.endswith("-> divided"))
    if i is not None:
        cut = re.sub(r"parts=(\d+):0:(\d+),(\d+):(\d+):(\d+)", lambda m: "parts=%s:0:%d,%s:%d:%d" % (m.group(1), int(m.group(2)) + 1, m.group(3), int(m.group(4)) + 1, int(m.group(5)) - 1), lines[i])
        variants += [("a divided loop's cut another", lines[:i] + [cut] + lines[i + 1:]), ("a divided loop's end another", lines[:i] + [re.sub(r" end=(\S+)", lambda m: " end=%.17g" % (float(m.group(1)) * 1.01), lines[i])] + lines[i + 1:]),
                     ("a divided loop's line turned", lines[:i] + [lines[i].replace("-> divided", "-> whole")] + lines[i + 1:]), ("a divided loop's line dropped", lines[:i] + lines[i + 1:]),
                     ("a divided loop's load another", lines[:i] + [re.sub(r" of=(\d+):(\d+):", lambda m: " of=%s:%d:" % (m.group(1), int(m.group(2)) + 1000), lines[i])] + lines[i + 1:])]
    i = first(lambda l: l.startswith("refuse "))
    if i is not None: variants += [("a divided loop's part, its refusal not told", lines[:i] + lines[i + 1:]), ("a divided loop's part, refused by nobody who could", lines[:i] + [re.sub(r" by=\w+", " by=chance", lines[i])] + lines[i + 1:])]
    i = first(lambda l: l.startswith("have "))
    if i is not None: variants += [("a divided loop's part launched before the others have their memory", lines[:i] + lines[i + 1:])]
    i = first(lambda l: l.startswith("part "))
    if i is not None: variants += [("a divided loop's part not told", lines[:i] + lines[i + 1:]), ("a divided loop's part broken and its result kept", lines[:i] + [re.sub(r" code=0 ", " code=2 ", lines[i])] + lines[i + 1:])]
    # (X298) a text that no choice asked for, made ready before a division: not told, told twice, told behind the loop's choice
    i = first(lambda l: l.startswith("ready "))
    if i is not None:
        k = first(lambda l: l.startswith("choose ") and " tag=%s " % re.search(r"tag=(\d+)", lines[i]).group(1) in l)
        variants += [("a text made ready and not told", lines[:i] + lines[i + 1:]), ("a text made ready twice", lines[:i] + [lines[i]] + lines[i:])]
        if k is not None: variants.append(("a text made ready behind the choice", lines[:i] + lines[i + 1:k + 1] + [lines[i]] + lines[k + 1:]))
    # (V8h) a turn by the clock: its time a tenth, its end another, a slow turn not taught, what stood before it left on; where the next result is made turned, and the first iterations' figure another
    i = first(lambda l: l.startswith("turn ") and " clock=real " in l and " told=1 " in l and " side=0 " not in l)
    if i is not None:
        turn_ = lambda l, **to: re.sub(r"\b(%s)=(\S+)" % "|".join(to), lambda m: "%s=%s" % (m.group(1), to[m.group(1)](m.group(2))), l); tenth = lambda v: "%.17g" % (float(v) / 10)
        variants += [("a turn's time a tenth", lines[:i] + [turn_(lines[i], whole=tenth, off=tenth, took=tenth)] + lines[i + 1:]), ("a turn's end another", lines[:i] + [turn_(lines[i], at=lambda v: str(int(v) + 1000000))] + lines[i + 1:]),
                     ("a turn's lesson left out", lines[:i] + [turn_(lines[i], told=lambda v: "0")] + lines[i + 1:]), ("a turn's lines without what stood before it", [l for l in lines if not l.startswith("pa68 sched: stood ")])]
        f = dict(m.group(1, 2) for m in re.finditer(r"(\w+)=(\S+)", lines[i])); whole = float(f["whole"])
        variants.append(("a turn's time all taken off", lines[:i] + [turn_(lines[i], off=lambda v: "%.17g" % whole, took=lambda v: "%.17g" % (whole / 16))] + lines[i + 1:]))
        i = first(lambda l: l.startswith("next ") and " why=none " not in l)
        if i is not None: variants.append(("a turn's next result elsewhere", lines[:i] + [lines[i].replace("-> heap", "-> shared") if "-> heap" in lines[i] else lines[i].replace("-> shared", "-> heap")] + lines[i + 1:]))
        i = first(lambda l: l.startswith("first ")); variants.append(("a turn's first iterations another", lines[:i] + [re.sub(r"-> (\S+)", lambda m: "-> %.17g" % (float(m.group(1)) * 1.1), lines[i])] + lines[i + 1:]))
    i = first(lambda l: l.startswith("rows-home "))
    if i is not None: variants.append(("a loop's rows copied and not brought home", lines[:i] + lines[i + 1:]))
    i = first(lambda l: l.startswith("plan-begin ") and " own=" in l)
    if i is not None: variants.append(("a loop's buffers counted as less than they are", lines[:i] + [re.sub(r" own=(\d+)", lambda m: " own=%d" % (int(m.group(1)) - 65536), lines[i])] + lines[i + 1:]))
    i = first(lambda l: l.startswith("off "))
    if i is not None: variants.append(("a loop's time left on its device", lines[:i] + lines[i + 1:]))
    j = [k for k, l in enumerate(lines) if l.startswith("pa68 sim: where ") and "refused" not in l and re.search(r"map=\d*0", l)]
    if j:
        k = j[0]; variants.append(("a sim's answer turned", lines[:k] + [re.sub(r"map=(\d*?)0", lambda m: "map=" + m.group(1) + "1", lines[k], count=1)] + lines[k + 1:]))
    j = [k for k, l in enumerate(lines) if l.startswith("pa68 sim: advise ") and re.search(r"\bunset=1\b", l)]
    if j: k = j[0]; variants.append(("the sim's line of a withdrawal deleted (M1)", lines[:k] + lines[k + 1:]))
    j = [k for k, l in enumerate(lines) if l.startswith("pa68 sim: advise ") and re.search(r"\bunset=0\b", l)]
    if j: k = j[-1]; variants.append(("the sim's line of advice turned into a withdrawal (X177d)", lines[:k] + [lines[k].replace("unset=0", "unset=1")] + lines[k + 1:]))
    # (the review of X177d, S1) the finish of a computation cut into pieces dropped with its after-phase, made not ok, its
    # result's range taken out of its working set; a piece of another size (S1b)
    j = [k for k, l in enumerate(lines) if l.startswith("pa68 sched: after ") and "mode=finish" in l and " ok=1 " in l]
    if j:   # (the last finish: nothing behind it can tell an alteration but the rule each one is for)
        k = j[-1]; kk = re.search(r" k=(\d+)", lines[k]).group(1)
        e = next((i for i in range(k, len(lines)) if lines[i].startswith("pa68 sched: done k=%s " % kk)), None)
        if e is not None:
            variants.append(("the finish of a computation cut into pieces dropped (S1)", lines[:k] + lines[e + 1:]))
            mine = lambda l: l.startswith("pa68 sched: ") and re.search(r" k=%s( |$)" % kk, l)
            rules = [l for l in lines[k + 1:e] if not mine(l)]   # (the finish's own lines taken out, the sim's and others' kept)
            variants.append(("the finish of a computation cut into pieces made not ok, its rules taken out (S1)",
                             lines[:k] + [lines[k].replace(" ok=1 ", " ok=0 ")] + rules + [lines[e].replace(" ok=1", " ok=0")] + lines[e + 1:]))
            rid = None
            for l in lines[k + 1:e]:
                m = re.match(r"pa68 sched: return k=%s u=(\d+) why=result$" % kk, l)
                if m: rid = m.group(1)
            if re.search(r",0x[0-9a-f]*[1-9a-f][0-9a-f]*:[1-9]\d*:1$", lines[k]):   # (the result's range; its return, the moves home behind it, its handing over where the rules make them; the rest kept)
                kept, skipping = [], False
                for l in lines[k + 1:e]:
                    if mine(l) and (l.startswith("pa68 sched: return k=%s u=%s " % (kk, rid)) or l.startswith("pa68 sched: handed k=%s u=%s" % (kk, rid))): skipping = True; continue
                    if skipping and mine(l) and l.startswith("pa68 sched: prefetch "): continue
                    if l.startswith("pa68 sched: "): skipping = False
                    kept.append(l)
                variants.append(("the result's range and its lines taken out of a finish (S1)",
                                 lines[:k] + [re.sub(r",(0x[0-9a-f]+):(\d+):1$", r",0x0:0:1", lines[k])] + kept + lines[e:]))
    j = [k for k, l in enumerate(lines) if l.startswith("pa68 sched: after ") and "mode=finish" in l and " ok=0 " in l]
    if j:   # (a stopped computation's finish made ok: behind a piece that ended not ok it cannot be)
        k = j[-1]; kk = re.search(r" k=(\d+)", lines[k]).group(1)
        e = next((i for i in range(k, len(lines)) if lines[i].startswith("pa68 sched: done k=%s " % kk)), None)
        if e is not None:
            variants.append(("the finish of a stopped computation made ok (S1)",
                             lines[:k] + [lines[k].replace(" ok=0 ", " ok=1 ")] + lines[k + 1:e] + [lines[e].replace(" ok=0", " ok=1")] + lines[e + 1:]))
    j = [k for k, l in enumerate(lines) if l.startswith("pa68 sched: after ") and " piece=" in l]
    if j:
        k = j[len(j) // 2]; pc = int(re.search(r" piece=(\d+)", lines[k]).group(1))
        variants.append(("a piece of another size (S1b)", lines[:k] + [lines[k].replace(" piece=%d" % pc, " piece=%d" % (pc + 65536))] + lines[k + 1:]))
        cut0 = re.search(r" cut=(\d+)", lines[j[0]]).group(1); pc0 = int(re.search(r" piece=(\d+)", lines[j[0]]).group(1))
        variants.append(("every piece of a computation a granule larger (S1b)",
                         [l.replace(" piece=%d" % pc0, " piece=%d" % (pc0 + 65536)) if l.startswith("pa68 sched: after ") and " cut=%s " % cut0 in l else l for l in lines]))
    # (X177f) a division's decision turned, its cut moved by a granule, a correction of its history altered
    j = [k for k, l in enumerate(lines) if l.startswith("pa68 sched: split ") and (l.endswith("-> divide") or l.endswith("-> whole"))]
    if j:
        k = j[-1]; turned = lines[k][:-len("divide")] + "whole" if lines[k].endswith("-> divide") else lines[k][:-len("whole")] + "divide"
        variants.append(("a division's decision turned (X177f)", lines[:k] + [turned] + lines[k + 1:]))
    j = [k for k, l in enumerate(lines) if l.startswith("pa68 sched: split ") and l.endswith("-> divide") and " skel=4 " not in l]
    if j:
        k = j[0]; kk = int(re.search(r" k=(\d+)", lines[k]).group(1))
        variants.append(("a division's cut moved by a granule (X177f)", lines[:k] + [re.sub(r" k=\d+", " k=%d" % (kk + 8192), lines[k], count=1)] + lines[k + 1:]))
    j = [k for k, l in enumerate(lines) if l.startswith("pa68 sched: split-end ") and " history=1 " in l]
    if j:
        k = j[0]; ch = float(re.search(r" corr_h=(\S+)", lines[k]).group(1))
        variants.append(("a correction of a division's history altered (X177f)", lines[:k] + [re.sub(r" corr_h=\S+", " corr_h=%.17g" % (ch * 1.5), lines[k], count=1)] + lines[k + 1:]))
    # (X196) the log's end: its line dropped (the run's end did not end the log), a line moved behind it
    j = [k for k, l in enumerate(lines) if l.startswith("pa68 sched: log-end ")]
    if j:
        k = j[-1]; variants.append(("the log's end dropped (X196)", lines[:k] + lines[k + 1:]))
        b = max((i for i in sched if i < k), default=None)
        if b is not None: variants.append(("a line behind the log's end (X196)", lines[:b] + lines[b + 1:k + 1] + [lines[b]] + lines[k + 1:]))
    if only is not None:
        variants = [v for v in variants if v[0].startswith(only)]
        if not variants: print("sched-check: --self-test: %s has no decision to alter as %r" % (path, only)); return 1
    elif len(variants) < 5: print("sched-check: --self-test: %s has too few kinds of decision to alter (%d of 5)" % (path, len(variants))); return 1
    bad = 0
    for what, v in variants:
        try: check_lines(v); print("sched-check: --self-test: %s passed: the checker sees nothing" % what); bad += 1
        except Fail: pass
    print("sched-check: --self-test: %d alterations of %s, %s" % (len(variants), path, "every one refused" if not bad else "%d passed" % bad))
    return 1 if bad else 0

def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--self-test": sys.exit(self_test(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))
    fails = 0
    for p in sys.argv[1:]:
        try: n = check_lines(open(p, errors="replace").read().split("\n")); print("sched-check: %s: %d events and decisions as the rules make them" % (p, n))
        except Fail as e: fails += 1; print("sched-check: %s: %s" % (p, e))
    sys.exit(1 if fails else 0)

if __name__ == "__main__": main()
