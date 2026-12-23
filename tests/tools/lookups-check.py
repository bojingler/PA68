#!/usr/bin/env python3
"""lookups-check.py --compiler CMD

(X122) The record of a file is looked up where a routine of the formatless output is entered and handed on; behind a call
of a routine of the program (an event routine, a routine of the list) it is looked up again where it is next needed.
A `print ((i, new_line))` looked it up ten times, a fifth of its time; it looks it up twice now (put, newline).  No
output shows that, so the native text does: a program that writes every kind of item is compiled with CMD (without
the optimiser, which copies routines into their callers), and every routine of the path holds as many calls of the
lookup as the rule leaves it (pa68_rec, and the routines that look the record up themselves: pa68_reading,
pa68_set_mood, pa68_set_write_mood, pa68_set_read_mood, pa68_next_pos, pa68_put_char):

  put                 2   where it is entered, and behind a routine of its list (where the next item needs it)
  newline, newpage,   1   where they are entered (the routines of the good positions hand the record back)
  space
  pa68_good_file,     0   the record is looked up behind the event routine they call by pa68_mended_of (X125), and
  pa68_good_page,         the mood, newpage and newline behind it take that record (X126: good page and good line
  pa68_good_line,         looked it up twice there, put item once more for newline)
  pa68_put_item_of
  pa68_next_pos_of,   0   they are handed the record
  pa68_put_string_of,
  pa68_put_char_of,
  pa68_write_mood_of

and put writes its items through the routines that take the record (pa68_put_item_of, pa68_put_string_of,
pa68_next_pos_of, pa68_put_char_of), not through those that look it up (pa68_put_item, pa68_next_pos, pa68_put_char).  The build before fails it (put held one lookup and called the others).

(X125) The formatless input the same way: a program that reads every kind of item is compiled beside it, and (the
lookups now also counted in pa68_check_pos, backspace and pa68_view, the view of X124)

  get                 4   where it is entered, before an item behind a routine of its list, behind the value-error
                          routine (the Report sets the read mood there), and the view for the terminator of a string
  expect_char         1   behind the routine for character errors (the Report's op !, which sets the read mood)
  pa68_event_mended   1   behind the event routine it calls (X213: pa68_mended_of before)
  peek, peek_one,     0   they are handed the record (through get's name of it)
  checked, skip_initial_spaces, skip_spaces, read_digits, compl_read, truth_read, pa68_get_char_of, pa68_backspace_of (and pa68_check_pos_of
                          until X150, below)

and neither get nor these call pa68_check_pos, pa68_next_pos, pa68_set_read_mood or backspace.  The
build before fails it (get held one lookup, and its routines called those that look the record up).

(X150) Check pos looks the view up where a line has ended, to tell the program's line-end routine from the default,
which it does not call (it yields FALSE and changes nothing): pa68_check_pos_of 1 there, where it called pa68_mended_of
(the view, and the record behind the routine); pa68_line_turn 1 (the view: the record behind the routine is
pa68_event_mended's since X213, which gave up pa68_good_page_once with the counts of calls).

(X126) The formatted transput the same way (pa68_opened, space, newline, newpage and set_char_number counted too):

  putf, getf          4   where entered, before an item behind a routine of the list, and for the pictures that
                          follow the last value behind such a routine (whether the file is open, then its record)
  pa68_put_formatted  2   behind next picture (the routines of the format, the format-end routine), behind the
                          value-error routine
  pa68_get_formatted  3   the same, and behind the get of a general pattern
  pa68_put_general, pa68_do_format_pattern, pa68_alignment_of, pa68_get_insertion_of, expect (of indit),
  pa68_next_picture   1   behind put, the routine of the pattern, the routine for character errors, the format-end
                          routine (which may give the file another book, whose format goes on)
  pa68_edit_string, pa68_copy_run_of, pa68_copy_char_of, pa68_put_insertion_of, pa68_indit, pa68_get_edited
                      0
  pa68_put_choice,    2   (X130) behind the routine of a choice literal, which is staticized where the value chooses it
  pa68_get_choice         (on input where it is tried); (the review of X236) behind the picture's own insertion, which is
                          staticized behind the literal (X214) and whose routines may give the file another book

(X250) Binary transput the same way: put_bin and get_bin 2 (where entered, and behind a routine of the list),
pa68_put_bin_of, pa68_get_bin_of, pa68_bin_pass, pa68_bin_mood_of 0; none calls one that looks the record up.

and none of these calls a routine that looks the record up for a character, a mood or an alignment.  The build
before fails it (the routines of the formatted path looked the record up at every character read)."""
import argparse, os, re, sys, tempfile
from limited import run_limited

PROGRAM = """BEGIN
  print ((1, " ", "x", TRUE, 2r101, 1.5, new_line));
  space (stand_out);
  print ((new_page, "y", new_line));
  INT i; REAL x; COMPL z; STRING s; CHAR c; BOOL b; BITS w; [1 : 2] CHAR cs;
  read ((i, x, z, c, b, w, cs, s, new_line));
  FORMAT fmt = $ 3d $;
  printf (($ 3d, x, 2d.2d, 5k, g, x, 5a, x, b, l $, i, x, s, s, b));
  printf (($ g(4), f(fmt), b("y", "n") $, i, i, b));
  readf (($ 3d, q, 2d.2d, "x", 5a, b("y", "n"), g, l $, i, x, s, b, i));
  put_bin (stand_back, (i, new_line, x)); reset (stand_back); get_bin (stand_back, (i, new_line, x))
END
"""
LOOKERS = ("pa68rec", "pa68reading", "pa68setmood", "pa68setwritemood", "pa68setreadmood", "pa68nextpos", "pa68putchar",
           "pa68checkpos", "backspace", "pa68view", "pa68opened", "space", "newline", "newpage", "setcharnumber")
WANT = {"put": 2, "newline": 1, "newpage": 1, "space": 1, "pa68goodfile": 0, "pa68goodpage": 0, "pa68goodline": 0,
        "pa68putitemof": 0, "pa68nextposof": 0, "pa68putstringof": 0, "pa68putcharof": 0, "pa68writemoodof": 0,
        "get": 4, "expectchar": 1, "pa68eventmended": 1, "peek": 0, "peekone": 0, "checked": 0, "skipinitialspaces": 0,
        "skipspaces": 0, "readdigits": 0, "complread": 0, "truthread": 0,
        "pa68checkposof": 1, "pa68lineturn": 1, "pa68getcharof": 0,
        "pa68backspaceof": 0,
        "putf": 4, "getf": 4, "pa68putformatted": 2, "pa68getformatted": 3, "pa68putgeneral": 1, "pa68doformatpattern": 1,
        "pa68alignmentof": 1, "pa68getinsertionof": 1, "expect": 1, "pa68editstring": 0, "pa68copyrunof": 0,
        "pa68copycharof": 0, "pa68putinsertionof": 0, "pa68putchoice": 2, "pa68indit": 0, "pa68getchoice": 2,
        "pa68getedited": 0, "putbin": 2, "getbin": 2, "pa68putbinof": 0, "pa68getbinof": 0, "pa68binpass": 0, "pa68binmoodof": 0,
        "pa68nextpicture": 2}   # (at the format's end alone: is the file still open, and which book has it)
FMT_PATH = ("putf", "getf", "pa68putformatted", "pa68getformatted", "pa68putedited", "pa68editstring", "copy", "writeout",
            "pa68copyrunof", "pa68copycharof", "pa68alignmentof", "pa68putinsertionof", "pa68getinsertionof", "pa68putchoice",
            "pa68putgeneral", "pa68doformatpattern", "pa68indit", "expect", "pa68getedited", "pa68getchoice")
FMT_NOT = ("pa68putchar", "pa68checkpos", "pa68nextpos", "pa68setreadmood", "pa68setwritemood", "backspace",
           "space", "newline", "newpage", "setcharnumber", "pa68copychar", "pa68copyrun", "pa68alignment", "pa68putinsertion",
           "pa68getinsertion")
GET_PATH = ("get", "expectchar", "peek", "peekone", "checked", "skipinitialspaces", "skipspaces", "readdigits", "complread",
            "truthread")
GET_NOT = ("pa68checkpos", "pa68nextpos", "pa68setreadmood", "backspace")
BIN_PATH = ("putbin", "getbin", "pa68putbinof", "pa68getbinof", "pa68binpass", "pa68binend", "pa68binmoodof")
PUT_CALLS = ("pa68putitemof", "pa68putstringof", "pa68nextposof", "pa68putcharof")
PUT_NOT = ("pa68putitem", "pa68nextpos", "pa68putchar")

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
            m = re.match(r'^pa_r\d+(?:_([a-z0-9_]+))?:', line)
            if m:
                cur = m.group(1)
                if cur is not None: calls.setdefault(cur, [])
                continue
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
    for who in BIN_PATH:
        for name in FMT_NOT:
            if name in calls.get(who, []): bad.append("%s calls %s, which looks the record up again" % (who, name))
    for who in FMT_PATH:
        for name in FMT_NOT:
            if name in calls.get(who, []): bad.append("%s calls %s, which looks the record up again" % (who, name))
    for b in bad: print("LOOKUPS FAIL " + b)
    print("lookups: %d routines of the transput read from the native text: %s" % (len(WANT), "FAILED" if bad else "each looks the record up where the rule says and nowhere else"))
    sys.exit(1 if bad else 0)

main()
