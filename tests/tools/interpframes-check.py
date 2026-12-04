#!/usr/bin/env python3
"""The frames of what the reference interpreter enters for every instruction and for every hole (X101).

The interpreter that PA/68 builds is a PA/68 program, and a routine of it pays for its frame at every entry: the
prologue clears it.  The routine `hole` of src/engine/interp.a68 was one case clause over all holes with one frame
for the places of all its alternatives (142 KB, cleared for every operator of the interpreted program).  Its
alternatives are routines of their own now (`hole_op`), and this check reads from the native text of the
interpreter (pa68c --native writes `# routine N: routine NAME at FILE:LINE:COLUMN` before a routine and
`subq $BYTES, %rsp` in its prologue) that it stays so:

  step, op_hole    entered for every instruction, for every hole:   at most 2048 bytes
  hole             entered for every hole (what is common to them): at most 3072 bytes
  a hole handler   every routine that the source gives to hole_op:  at most 6144 bytes
  a value          what copy_value of src/engine/values.a68 (a recursion, never put in place) is given as its Value
                   and its prologue copies from the stack word by word: at most 4 words (X105; set_reg was read
                   until X179b made it one subscript, which the optimiser puts in place everywhere)
  the mode table   what the accessors of src/sema/modes.a68 (resolve, canonical, kind_of_mode, child, arity, deflex:
                   the interpreter asks them for every operator, the front end everywhere) copy from the stack in
                   their prologues: at most 4 words (X179a: the table is handed on by its name; it was a structure
                   of 384 bytes, 48 words, copied onto the stack and into the callee's frame at every call)

The value is the size of everything the interpreter copies: a register, a slot, a cell, an argument, a result.  Its
largest constituent was the structure of a 128-bit word (eight limbs of the host's LONG INT, 128 bytes here), and
every value was 144 bytes; the word is held by its name now, and a value is a LONG INT or a LONG REAL of 16 bytes
and the mark.  A constituent that makes it larger again fails here.

Since X129 the values of a routine that never live at once share places in its frame: `hole` has 2048 bytes where
it had 4800, the largest handler (the complex assigning operators) 3904 where it had 10 704; the bounds were 10240
and 16384 before.  A routine named here that has no body in the text, or a handler of the source that the text lacks, fails the
check too: then the names have moved and the check reads nothing.  One exception: step is small enough since X106 for
the optimiser to put it in place in run, its one caller, and run in the routines that run a task (run_program,
schedule, dpar, dpar_for, await, each entered once for a task): where step's label has no body, no frame is entered
for an instruction, and there is nothing to bound for step.  Run where a stage 1 is built (check-fp-stage1).

Usage: interpframes-check.py --text STAGE1/pa68run.s [--source src/engine/interp.a68] [--table]"""
import argparse, re, sys

EVERY = 2048; COMMON = 3072; HANDLER = 6144; VALUE_WORDS = 4; TABLE_WORDS = 4
TABLE_ACCESSORS = ("resolve", "canonical", "kindofmode", "child", "arity", "deflex")

def value_words(path, source, name="setreg"):
    """the words the prologue of the routine `name` (set_reg unless named) of `source` copies from its stack
    arguments (set_reg's third parameter is a Value; the first two come in registers): None where the routine has no
    body in the text"""
    label = re.compile(r"^pa_r(\d+)_(\w*):$"); com = re.compile(r"^# routine (\d+): routine (\w+) at (\S+?):\d+:\d+")
    place = {}; cur = None; body = False; words = 0
    with open(path, errors="replace") as f:
        for line in f:
            m = com.match(line)
            if m: place[int(m.group(1))] = m.group(3); continue
            m = label.match(line)
            if m:
                cur = (int(m.group(1)), m.group(2)) if m.group(2) == name else None; body = False; words = 0; continue
            if cur is None or place.get(cur[0]) != source: continue
            s = line.strip()
            if s == ".cfi_startproc": body = True; continue
            if not body: continue
            if s.startswith("# %") or s == ".cfi_endproc": return words   # (the prologue ends at the first instruction)
            if re.match(r"movq \d+\+16\(%rbp\), %rax$", s): words += 1
    return None

def left_out(path, name):
    """whether the native text has a label for a routine `name` without a body (a routine the program does not need:
    its label and a jump to the failure; what is put in place everywhere is such a routine)"""
    label = re.compile(r"^pa_r\d+_(\w*):$"); cur = False
    with open(path, errors="replace") as f:
        for line in f:
            m = label.match(line)
            if m: cur = m.group(1) == name; continue
            if cur:
                t = line.strip()
                if t == ".cfi_startproc": return False
                if t.startswith("jmp .Lleft_out"): return True
    return False

def frames(path, source):
    """{name: frame} of the routines of `source` that have a body in the native text"""
    label = re.compile(r"^pa_r(\d+)_(\w*):$"); com = re.compile(r"^# routine (\d+): routine (\w+) at (\S+?):\d+:\d+")
    place = {}; out = {}; cur = None
    with open(path, errors="replace") as f:
        for line in f:
            m = com.match(line)
            if m: place[int(m.group(1))] = m.group(3); continue
            m = label.match(line)
            if m: cur = [int(m.group(1)), m.group(2), False]; continue
            if cur is None: continue
            s = line.strip()
            if s == ".cfi_startproc": cur[2] = True; continue   # (a routine the program does not need is a label and a jump)
            if s == ".cfi_endproc": cur = None; continue
            m = re.match(r"subq \$(\d+), %rsp", s)
            if m and cur[2]:
                if place.get(cur[0]) == source: out.setdefault(cur[1], int(m.group(1)))
                cur = None
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--text", required=True); ap.add_argument("--source", default="src/engine/interp.a68")
    ap.add_argument("--table", action="store_true", help="every handler's frame, the largest first")
    a = ap.parse_args()
    src = open(a.source).read()
    handlers = [h.replace("_", "") for h in re.findall(r"^ *hole_op\[\d+\] := (hole_\w+);$", src, re.M)]
    got = frames(a.text, a.source); bad = 0
    def fail(text):
        nonlocal bad
        print("INTERPFRAMES FAIL " + text); bad += 1
    if not handlers: fail(f"{a.source} gives no routine to hole_op: the hole handlers were looked for as lines `hole_op[N] := hole_NAME;`")
    every = [("step", EVERY, "entered for every instruction"), ("ophole", EVERY, "entered for every hole"), ("hole", COMMON, "entered for every hole")]
    in_place = "step" not in got and left_out(a.text, "step")   # (put in place in the routines that run a task, X106)
    if in_place: every = every[1:]
    for name, bound, what in every:
        if name not in got: fail(f"the routine {name} of {a.source} ({what}) has no body in {a.text}")
        elif got[name] > bound: fail(f"the routine {name} ({what}) has a frame of {got[name]} bytes; at most {bound} are expected")
    words = value_words(a.text, "src/engine/values.a68", "copyvalue")
    if words is None: fail(f"the routine copy_value of src/engine/values.a68 (a value copied) has no body in {a.text}")
    elif words == 0: fail(f"the prologue of copy_value copies no word from the stack: a Value was looked for as `movq N+16(%rbp), %rax` lines")
    elif words > VALUE_WORDS: fail(f"a value of the interpreter is {words} words (copy_value's prologue copies so many from the stack); at most {VALUE_WORDS} are expected")
    # (X179a) the mode table by its name: every accessor of it that has a body copies at most TABLE_WORDS from the stack
    table = {n: value_words(a.text, "src/sema/modes.a68", n) for n in TABLE_ACCESSORS}
    if all(w is None for w in table.values()): fail(f"none of the accessors of the mode table ({', '.join(TABLE_ACCESSORS)}) of src/sema/modes.a68 has a body in {a.text}")
    for n, w in table.items():
        if w is not None and w > TABLE_WORDS:
            fail(f"the accessor {n} of the mode table copies {w} words from the stack in its prologue; at most {TABLE_WORDS} are expected (the table is handed on by its name, X179a)")
    absent = [h for h in handlers if h not in got]
    if absent: fail(f"{len(absent)} of {len(handlers)} hole handlers have no body in {a.text}: {', '.join(absent[:6])}")
    for h in handlers:
        if got.get(h, 0) > HANDLER: fail(f"the hole handler {h} has a frame of {got[h]} bytes; at most {HANDLER} are expected")
    sizes = sorted((got[h] for h in handlers if h in got), reverse=True)
    if a.table:
        for h in sorted((h for h in handlers if h in got), key=lambda h: -got[h]): print(f"{got[h]:8d}  {h}")
    print("interpframes: step %s, op_hole %s, hole %s bytes; %d hole handlers, the largest %s, the median %s bytes; a value %s words; the mode table %s words: %s"
          % ("in place" if in_place else got.get("step", "?"), got.get("ophole", "?"), got.get("hole", "?"), len(sizes), sizes[0] if sizes else "?", sizes[len(sizes) // 2] if sizes else "?",
             words if words is not None else "?", max((w for w in table.values() if w is not None), default="?"), "ok" if not bad else f"{bad} failures"))
    sys.exit(1 if bad else 0)

if __name__ == "__main__": main()
