#!/usr/bin/env python3
"""Binary transput against a model of the book.

tests/tools/bookops.a68 does operations on one book: it puts and gets bytes in binary, and some characters as text; makes
lines and pages; notes positions and sets the book to them; closes the book and opens it again.  This tool draws the
operations, with the bytes 10 and 12 (which end a line and a page in the text of a book) in every second value, and
compares what the program tells with a model: every byte is got as it was put last at its position, whatever became of the
book in between (RR 10.3.6).

The model is flat: a book is a list of elements and a cursor.  An element is a character; an end of a line or a page that
the program made, which is none and is passed; or a 10 or a 12 of a text that was read in, which ends a line or a page for
the text transput and is a character for the binary one.  Of the prelude's own representation, rows of lines and pages, it
has nothing.

The event routines tell that they are called, or mend the end as the default action does, or say that they have mended it
and leave the book as it was: with the moods changed, the position moved and moved back, another file written, a copy of
the file.  Transput that is told so asks at most once more and fails (Foundation 3.8), at the first end it meets.

The kinds of book: a file on the stand back channel (back), a string (string), a file written on the stand out channel and
read on the stand in channel (stream), a book without a name (scratch), and the first and the third with bounds that the
values go over (backbound, streambound).  A case that goes over the end of its book ends there by a jump out of the event
routine; a few are told to fail there, each the last of its run.  A case that must fail otherwise ends a run of its own: an
end that is not mended, a 10 or a 12 put over a character of an output stream, whose line would end there, and any
character put over one that flush has written out.
Usage: bookops-check.py --engine "COMMAND ..." [--tree DIR] [--seed N] [--count N] [--kinds K,...] [--batch N] [--alone N]
[--jobs N] [--timeout S]      (--alone: at most so many of the cases that end a run of their own)"""
import argparse, collections, concurrent.futures, os, random, sys, tempfile
from limited import run_limited

FAR = 1 << 40                                   # (no bound)
KINDS = ("back", "string", "stream", "scratch", "backbound", "streambound")
(ESTABLISH, STREAM, CREATE, ASSOCIATE, OPEN, OPEN_IN, CLOSE, FLUSH, NO_TEXT, PUT_BIN, GET_BIN, NEWLINE, NEWPAGE, RESET, NOTE, SET, BACKSPACE,
 GET, TELL, EVENTS, PUT, TELL_TEXT, FAIL, QUIET, MENDED) = range(1, 26)
CHARACTER, LINE, PAGE, READ_LINE, READ_PAGE = "clpLP"    # the elements: LINE and PAGE made by the program, READ_LINE and READ_PAGE read in


class Failure(Exception):                       # what the program tells there, or the message it fails with
    def __init__(self, told=None, message="F-transput"): self.told, self.message = told, message


OVER = "the file end"


class Book:
    def __init__(self, kind, elements=(), bounds=(FAR,) * 3, mood=None):
        self.kind, self.elements, self.bounds, self.mood = kind, list(elements), bounds, mood
        self.cursor = 0; self.put = False; self.held = 0    # (a stream that is written: from where on it can be stepped back into)

    def here(self): return self.elements[self.cursor][0] if self.cursor < len(self.elements) else None

    def counts(self):                           # the page, the line and the characters before the cursor in it
        page = line = 1; chars = 0
        for what, _ in self.elements[:self.cursor]:
            if what == CHARACTER: chars += 1
            elif what in (LINE, READ_LINE): line += 1; chars = 0
            else: page += 1; line = 1; chars = 0
        return page, line, chars


class Model:
    def __init__(self):
        self.told, self.file, self.text, self.bounds, self.events, self.places, self.book = [], None, [], (FAR,) * 3, None, {}, None

    def event(self, what):
        if self.events == EVENTS: self.told.append(what)
        if self.events == QUIET: raise Failure(message="F-event-not-mended")
        if self.events == MENDED and self.moods: self.book.put = True

    @staticmethod
    def written(book):                          # the characters of the book's text: a page end behind characters has a newline before it
        out = []; before = None
        for what, value in book.elements:
            out += [10] if what == LINE else [10, 12] if what == PAGE and before == CHARACTER else [12] if what == PAGE else [value]
            before = what
        return out

    @staticmethod
    def read_in(text, pages=True):
        return [(READ_LINE if x == 10 else READ_PAGE if x == 12 and pages else CHARACTER, x) for x in text]

    def pass_end(self):
        b = self.book; what = b.here(); before = b.elements[b.cursor - 1][0] if b.cursor else None
        if what in (LINE, READ_LINE): self.event("line end")
        else:                                   # (a page that is read in has a line, if an empty one; one with more lines than its bound
            if b.counts()[1] <= b.bounds[1] and (before == CHARACTER if what == PAGE else before not in (LINE, READ_LINE)):
                self.event("line end")          # has ended already in the first of those too many)
            self.event("page end")
        b.cursor += 1

    def next_character(self, binary):           # whether there is one before the logical end
        while (what := self.book.here()) is not None:
            if what == CHARACTER or binary and what in (READ_LINE, READ_PAGE): return True
            self.pass_end()
        return False

    def end(self, what):
        self.event("line end" if what == LINE else "page end"); self.book.elements.append((what, None)); self.book.cursor += 1

    def write(self, value, binary):
        b = self.book
        if self.next_character(binary):
            if b.kind == "out" and b.cursor < b.held: raise Failure(message="writing over what has been written out")
            if b.kind == "out" and value in (10, 12): raise Failure(message="cannot replace a character of an output stream")
            b.elements[b.cursor] = (b.here(), value); b.cursor += 1; return
        for what in (PAGE, LINE, PAGE):         # (what has ended before the character finds a place)
            page, line, chars = b.counts()
            if page <= b.bounds[0] and (what == PAGE and line > b.bounds[1] or what == LINE and chars >= b.bounds[2]): self.end(what)
        if b.counts()[0] > b.bounds[0]: self.over()
        b.elements.append((CHARACTER, value)); b.cursor += 1
        if value in (10, 12): b.held = b.cursor

    def read(self, binary):
        b = self.book
        if self.next_character(binary): b.cursor += 1; return b.elements[b.cursor - 1][1]
        if b.kind == "in" and b.elements and b.elements[-1][0] == CHARACTER: self.event("line end")
        self.over()

    def over(self):
        if self.events == QUIET: self.event(OVER)
        raise Failure(told="file end")

    def leave(self):
        b = self.book
        if b.kind == "out" or b.kind == "back" and b.put: self.file = self.written(b)
        if b.kind == "string" and b.put: self.text = self.written(b)
        self.book = None; self.events = None

    def do(self, op, *a):
        b = self.book
        if op in (ESTABLISH, STREAM, CREATE):
            bounds = tuple(x or FAR for x in a) or (FAR,) * 3
            self.book = Book({ESTABLISH: "back", STREAM: "out", CREATE: "scratch"}[op], bounds=bounds, mood="w")
            if op != CREATE: self.file = []; self.bounds = bounds
        elif op == ASSOCIATE: self.book = Book("string", self.read_in(self.text))
        elif op == OPEN: self.book = Book("back", self.read_in(self.file), self.bounds)    # (the same run: with its bounds)
        elif op == OPEN_IN: self.book = Book("in", self.read_in(self.file, pages=False), mood="r")
        elif op == CLOSE: self.leave()
        elif op == FLUSH: b.held = len(b.elements)
        elif op == NO_TEXT: self.text = []
        elif op in (PUT_BIN, PUT):
            b.mood = "w"; b.put = True
            for value in a[op == PUT_BIN:]: self.write(value, op == PUT_BIN)
        elif op == GET_BIN: b.mood = "r"; self.told.append("got" + "".join([" %d" % self.read(True) for _ in range(a[0])]))
        elif op == GET: b.mood = "r"; self.told.append("character %d" % self.read(False))
        elif op == NEWLINE: self.leave_line(LINE)
        elif op == NEWPAGE:
            if b.here() in (LINE, READ_LINE): b.cursor += 1
            self.leave_line(PAGE)
        elif op == RESET: b.cursor = 0; b.mood = None
        elif op == NOTE: self.places[a[0]] = b.cursor
        elif op == SET: b.cursor = self.places[a[0]]
        elif op == BACKSPACE: b.cursor -= 1
        elif op == TELL: page, line, chars = b.counts(); self.told.append("at %d %d %d" % (page, line, chars + 1))
        elif op in (EVENTS, QUIET, MENDED): self.events = op; self.moods = op == MENDED and a[0] > 1
        elif op == TELL_TEXT: self.told.append("text" + "".join(" %d" % x for x in self.text))

    def leave_line(self, what):                 # newline or newpage: at the logical end one is made, before it one stands there
        b = self.book; b.put = b.put or b.mood == "w"
        if b.here() is None: b.elements.append((what, None))
        b.cursor += 1


def drawn_bytes(rng):
    hot = rng.random() < 0.3
    return [rng.choice((10, 12)) if hot or rng.random() < 0.25 else rng.choice((13, 0, 32, 65, 128, 200, 255)) if rng.random() < 0.5 else rng.randrange(256)
            for _ in range(rng.choice((1, 1, 2, 3, 4, 5, 8, 16, 17, 21)))]


def drawn_case(rng, kinds):
    """the operations of a case, what the program is to tell, and how it fails: drawn beside the model, so that a set goes
    to a place noted before, a backspace stays in its line, and a reader's newline or newpage stands where one is"""
    kind = rng.choice(kinds); bound = kind.endswith("bound"); base = kind.replace("bound", ""); m = Model(); ops = []
    bounds = (50, rng.choice((2, 3, 5, 40)), rng.choice((1, 3, 7, 16, 30))) if bound else (0, 0, 0)

    def do(*op): ops.append(op); m.do(*op)

    def routines():
        x = rng.random(); kind = m.book.kind
        if x < 0.3: do(EVENTS)
        elif x < 0.4: do(MENDED, rng.choice((1, 2) if kind in ("in", "out") else (1, 2, 3)))
        elif x < 0.45: do(QUIET, rng.choice({"in": (1, 3, 5, 8, 9), "out": (1, 2, 4, 8)}.get(kind, range(1, 10))))

    def again():
        do(CLOSE)
        if base == "string": do(TELL_TEXT); do(ASSOCIATE)
        else: do(OPEN_IN if base == "stream" else OPEN)
        routines()
    try:
        if base == "string": do(NO_TEXT); do(ASSOCIATE)
        elif base == "scratch": do(CREATE)
        else: do(STREAM if base == "stream" else ESTABLISH, *bounds)
        routines()
        noted = 0; lines = rng.random() < 0.35 and not bound
        for _ in range(rng.randrange(3, 16)):
            b = m.book; x = rng.random(); random_access = b.kind not in ("in", "out"); at_end = b.here() is None
            text = not (bound and random_access)   # (the text transput keeps to the bounds, which a book read in may exceed)
            if x < (0.5 if b.kind == "out" else 0.33) and b.kind != "in": v = drawn_bytes(rng); do(PUT_BIN, len(v), *v)
            elif x < 0.62 and b.kind != "out":
                left = sum(what in (CHARACTER, READ_LINE, READ_PAGE) for what, _ in b.elements[b.cursor:])
                if left == 0 and random_access and rng.random() < 0.8: do(RESET); continue
                do(GET_BIN, min(60, rng.randint(1, left) if left and rng.random() < 0.97 else left + 1))
            elif x < 0.66 and lines and b.mood == "w" and at_end: do(rng.choice((NEWLINE, NEWLINE, NEWPAGE)))
            elif x < 0.70 and b.mood == "r" and text and b.here() in (LINE, READ_LINE): do(NEWLINE)
            elif x < 0.73 and b.mood == "r" and text and random_access and b.here() in (PAGE, READ_PAGE): do(NEWPAGE)
            elif x < 0.80 and b.mood: do(TELL)
            elif x < 0.84 and b.mood and random_access: do(NOTE, noted); noted += 1
            elif x < 0.88 and b.mood and random_access and noted: do(SET, rng.randrange(noted))
            elif x < 0.90 and b.mood and b.counts()[2] and b.cursor > b.held:
                for _ in range(rng.randint(1, min(b.counts()[2], b.cursor - b.held)) if b.kind == "out" else 1): do(BACKSPACE)
            elif x < 0.92 and b.mood and text and b.kind != "out" and not at_end: do(GET)
            elif x < 0.94 and text and random_access and b.here() == CHARACTER: do(PUT, rng.choice((66, 10, 12)))
            elif x < 0.95: do(FLUSH)
            elif x > 0.95 and b.kind != "scratch": noted = 0; again()
        if m.book.kind != "scratch" and rng.random() < 0.7:
            again()
            if m.book.elements: do(GET_BIN, min(200, len(m.book.elements)))
    except Failure as e: return kind, ops, m.told + ([e.told] if e.told else []), e
    return kind, ops, m.told, None


def spelled(ops): return "".join(" ".join(map(str, op)) + "\n" for op in ops)


def run(a, batch):
    """the batch's cases in one run: what the program told of each, its status and its messages"""
    with tempfile.TemporaryDirectory(prefix="bookops-") as tmp:
        text = os.path.join(tmp, "book.bin") + "\n" + "".join(spelled(ops) for _, ops, _, _ in batch) + "-1\n"
        r = run_limited(a.engine.split() + ["tests/tools/bookops.a68"], a.timeout, input=text, cwd=a.tree, env=dict(os.environ, TMPDIR=tmp))
    told = [[]]
    for line in r.stdout.splitlines():
        told[-1].append(line)
        if line == "done": told.append([])
    return told, r.returncode, r.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True); ap.add_argument("--tree", default=".")
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=2000)
    ap.add_argument("--kinds", default=",".join(KINDS)); ap.add_argument("--batch", type=int, default=40)
    ap.add_argument("--alone", type=int); ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--timeout", type=int, default=300)
    a = ap.parse_args(); kinds = a.kinds.split(",")
    cases = [drawn_case(random.Random("%d/%d" % (a.seed, i)), kinds) for i in range(a.count)]
    alone = [c for c in cases if c[3] and not c[3].told][:a.alone]; others = [c for c in cases if not c[3] or c[3].told]
    batches = [others[i:i + a.batch] for i in range(0, len(others), a.batch)]
    for batch in batches:                       # (the last case that goes over the end fails there, behind the others)
        over = [c for c in batch if c[3]][-1:]
        batch[:] = [(kind, ops + [(0,)] * (not e), told + ["done"], None) for kind, ops, told, e in batch if not over or ops is not over[0][1]]
        batch += [(kind, [(FAIL,)] + ops, told, e) for kind, ops, told, e in over]
    batches += [[c] for c in alone]; cases = others + alone
    tally = collections.Counter(kind for kind, _, _, _ in cases); wrong = 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for batch, (told, status, messages) in zip(batches, pool.map(lambda b: run(a, b), batches)):
            e = batch[-1][3]
            for i, (kind, ops, want, _) in enumerate(batch):
                got = told[i] if i < len(told) else None
                if got == want: continue
                wrong += 1
                if wrong <= 6: print("BOOKOPS FAIL %s: %s\n  is to tell %s\n  tells      %s\n  status %d %s" % (kind, "; ".join(spelled(ops).splitlines()), want, got, status, messages.strip()[-300:]))
                if status and i == len(told) - 1: break
            if status != (1 if e else 0) or e and e.message not in messages:
                wrong += 1; print("BOOKOPS FAIL %s: a run ends with status %d, %s expected: %s" % ("; ".join(spelled(batch[-1][1]).splitlines()) if e else "", status, e.message if e else "0", messages.strip()[-300:]))
    ends = collections.Counter(b[-1][3].message for b in batches if b[-1][3])
    print("bookops: %d cases (%s) in %d runs, of which %s: %d wrong" % (len(cases), ", ".join("%s %d" % (k, tally[k]) for k in kinds), len(batches),
          ", ".join("%d end with %s" % (n, m) for m, n in sorted(ends.items())) or "none fails", wrong))
    return 1 if wrong else 0


if __name__ == "__main__": sys.exit(main())
