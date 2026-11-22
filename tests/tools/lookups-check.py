#!/usr/bin/env python3
"""lookups-check.py --compiler CMD

(X122) The record of a file is looked up where a routine of the formatless output is entered and handed on; behind a call
of a routine of the program (an event routine, a routine of the list) it is looked up again where it is next needed.
A `print ((i, new_line))` looked it up ten times, a fifth of its time; it looks it up twice now (put, newline).  No
output shows that, so the native text does: a program that writes every kind of item is compiled with CMD (without
the optimiser, which copies routines into their callers), and every routine of the path holds as many calls of the
lookup as the rule leaves it (pa68_rec, and the routines that look the record up themselves: pa68_reading,
pa68_set_mood, pa68_set_write_mood, pa68_set_read_mood, pa68_next_pos, pa68_put_char, pa68_put_string):

  put                 2   where it is entered, and behind a routine of its list (where the next item needs it)
  newline, newpage,   1   where they are entered (the routines of the good positions hand the record back)
  space
  pa68_good_file      1   in its loop, behind the event routine it has called
  pa68_good_page,     2   the same, and set mood behind the event routine where it calls newpage or newline
  pa68_good_line
  pa68_put_item_of    1   in its loop, behind the event routine and newline
  pa68_next_pos_of,   0   they are handed the record
  pa68_put_string_of,
  pa68_put_char_of,
  pa68_write_mood_of,
  pa68_reading_of

and put writes its items through the routines that take the record (pa68_put_item_of, pa68_put_string_of,
pa68_next_pos_of, pa68_put_char_of), not through those that look it up (pa68_put_item, pa68_put_string, pa68_next_pos,
pa68_put_char).  The build before fails it (put held one lookup and called the others).

(X125) The formatless input the same way: a program that reads every kind of item is compiled beside it, and (the
lookups now also counted in pa68_get_char, pa68_check_pos, backspace and pa68_view, the view of X124)

  get                 4   where it is entered, before an item behind a routine of its list, behind the value-error
                          routine (the Report sets the read mood there), and the view for the terminator of a string
  expect_char         1   behind the routine for character errors (the Report's op !, which sets the read mood)
  pa68_mended_of      1   behind the event routine check pos has called
  peek, peek_one,     0   they are handed the record (through get's name of it)
  checked, skip_initial_spaces, skip_spaces, read_digits, pa68_check_pos_of, pa68_get_char_of, pa68_backspace_of

and neither get nor these call pa68_get_char, pa68_check_pos, pa68_next_pos, pa68_set_read_mood or backspace.  The
build before fails it (get held one lookup, and its routines called those that look the record up)."""
import argparse, os, re, sys, tempfile
from limited import run_limited

PROGRAM = """BEGIN
  print ((1, " ", "x", TRUE, 2r101, 1.5, new_line));
  space (stand_out);
  print ((new_page, "y", new_line));
  INT i; REAL x; COMPL z; STRING s; CHAR c; BOOL b; BITS w; [1 : 2] CHAR cs;
  read ((i, x, z, c, b, w, cs, s, new_line))
END
"""
LOOKERS = ("pa68rec", "pa68reading", "pa68setmood", "pa68setwritemood", "pa68setreadmood", "pa68nextpos", "pa68putchar", "pa68putstring",
           "pa68getchar", "pa68checkpos", "backspace", "pa68view")
WANT = {"put": 2, "newline": 1, "newpage": 1, "space": 1, "pa68goodfile": 1, "pa68goodpage": 2, "pa68goodline": 2,
        "pa68putitemof": 1, "pa68nextposof": 0, "pa68putstringof": 0, "pa68putcharof": 0, "pa68writemoodof": 0,
        "pa68readingof": 0,
        "get": 4, "expectchar": 1, "pa68mendedof": 1, "peek": 0, "peekone": 0, "checked": 0, "skipinitialspaces": 0,
        "skipspaces": 0, "readdigits": 0, "pa68checkposof": 0, "pa68getcharof": 0, "pa68backspaceof": 0}
GET_PATH = ("get", "expectchar", "peek", "peekone", "checked", "skipinitialspaces", "skipspaces", "readdigits")
GET_NOT = ("pa68getchar", "pa68checkpos", "pa68nextpos", "pa68setreadmood", "backspace")
PUT_CALLS = ("pa68putitemof", "pa68putstringof", "pa68nextposof", "pa68putcharof")
PUT_NOT = ("pa68putitem", "pa68putstring", "pa68nextpos", "pa68putchar")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--compiler", required=True); a = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="lookups-") as d:
        src = os.path.join(d, "writes.a68"); out = os.path.join(d, "writes.s")
        with open(src, "w") as f: f.write(PROGRAM)
        p = run_limited(a.compiler.split() + ["-o", out, src], 600)
        if p.returncode != 0 or not os.path.exists(out):
            print("LOOKUPS FAIL the compiler failed (status %s): %s" % (p.returncode, p.stderr[-300:])); sys.exit(1)
        calls = {}; cur = None
        for line in open(out):
            m = re.match(r'^pa_r\d+_([a-z0-9_]+):', line)
            if m: cur = m.group(1); calls.setdefault(cur, []); continue
            m = re.match(r'\s+call pa_r\d+_([a-z0-9_]+)\s*$', line)
            if m and cur is not None: calls[cur].append(m.group(1))
    bad = []
    for name, n in WANT.items():
        if name not in calls: bad.append("%s is not in the text" % name); continue
        got = sum(calls[name].count(x) for x in LOOKERS)
        if got != n: bad.append("%s looks the record up at %d places, %d expected" % (name, got, n))
    for name in PUT_CALLS:
        if name not in calls.get("put", []): bad.append("put does not call %s" % name)
    for name in PUT_NOT:
        if name in calls.get("put", []): bad.append("put calls %s, which looks the record up again" % name)
    for who in GET_PATH:
        for name in GET_NOT:
            if name in calls.get(who, []): bad.append("%s calls %s, which looks the record up again" % (who, name))
    for b in bad: print("LOOKUPS FAIL " + b)
    print("lookups: %d routines of the formatless output and input read from the native text: %s" % (len(WANT), "FAILED" if bad else "each looks the record up where the rule says and nowhere else"))
    sys.exit(1 if bad else 0)

main()
