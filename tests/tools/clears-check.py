#!/usr/bin/env python3
"""What the prologues of a native text clear (X95), read from the text and compared with the frame maps of the same text:
a second reading of the rule, which the values a program prints do not show (a cell that is not cleared is a fault
only when a collection comes before the routine has written it, and then only if what the stack held points into
a block; a cell cleared for nothing is only slower).

The rule.  A frame is cells of sixteen bytes from its base.  A routine that is linked into the collector's chain
clears every cell below the end of its scratch area (the header, the slots, the scratch words) and every cell in
which a value lies that its frame map names behind them; a bare routine (X21: no collection can come in it) clears
the cells below its scratch area (its header and slots) and nothing else.  No other cell is cleared, none twice,
and the stores stand in the order of the addresses.  A run of up to sixteen adjacent cells is written out as stores
of %xmm15 at the frame's base register; a longer run is a loop of four stores a turn through %rax up to %r11 over
the turns that fit, and what is left of a turn written out behind it; a run of 256 cells and more (four
kilobytes) is one string store in its one form (`rep stosq` over the run's words from `leaq n(%r12), %rdi`, with
%rdi and %rcx kept in %r10 and %r11 around it).  But a run of one or two cells of the value area (the cells behind
the scratch area) is cleared word by word: `movq $0` for every word of it in which a value lies that the map
names, and for no other word.

Every routine of the text is one of three: a routine without a body (its name before a jump to the common failure:
nothing needs it), a routine whose frame is static storage (`leaq pa_gN(%rip), %r12` before anything moves the
stack pointer), or a routine whose first move of the stack pointer behind its pushes is `subq $N, %rsp`, with
`movq %rsp, %r12` and the clearing of %xmm15 behind it at once (X203b: in a routine that is not bare the probe
between the two, `testb $0, -16384(%rsp)`, which a bare routine has not; either way round is a failure).  A routine
that is none of the three is a failure: the tool does not pass over what it cannot read.

The rule is written out here a second time: from the frame map the tool works out the stores a prologue must
have, in their order, and compares them with the stores it reads.  It fails where a word that the rule names is
not cleared, where a word is cleared that the rule does not name, where a cell is cleared twice or the stores are
out of order, where a store lies beyond the frame, where a frame is no multiple of sixteen bytes, where a run is
written otherwise than the rule says (a string store for a run below the length, a loop or stores written out
for one of the length and more), where any line of the text has a string store that is not such a run of a
prologue, or names a register of more than 128 bits (the text stays legacy SSE but in the packed forms of maps, X171; a
thunk's lines too).  Anything in a prologue's clearing that is not
one of the forms above ends it: a loop through another register is not read as a loop, and its cells count as
not cleared.  The counts given (--routines, --bare, --loops, --left, --strings) must be the counts read: a routine that
vanishes from a text is a failure too (when the prelude moves them, read why, then write the new counts into
the Makefile).

A frame map names every place once (X129: the values that share a place have its mode, and the map and the prologue
name the place by the first of them): a map with an offset twice is a failure.

What it does not read: the frame maps themselves (an entry that the emitter left out of a map is the collector's
loss, and shows here only where the value's words were cleared by themselves or no other entry lies in its
cells); a thunk's frame (pa_thN: it clears nothing and copies its arguments); what stands in a prologue behind
the clearing (the chain's link, the parameters' stores, a register cleared there); the texts of a session
(position independent, never written to a file).

Usage: clears-check.py --compiler "PA68C --native [options]" [--routines N] [--bare N] [--loops N] [--left N]
       [--show NAME,...] [--text] FILE...   (--left: loops with stores left of a turn behind them; --text: the
       files are native texts)"""
import argparse, os, re, resource, subprocess, sys, tempfile
from limited import run_limited

def roomy_stack():
    """the compiler's stack grows with its input: as much as the limits of the recipe allow (tools/limits.sh), never without a limit"""
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 8 << 30
        resource.setrlimit(resource.RLIMIT_STACK, (want if hard == resource.RLIM_INFINITY else min(want, hard), hard))
    except (ValueError, OSError): pass

WRITTEN_OUT = 16; WORDS_RUN = 2; STRING_FROM = 256; SCRATCH_WORDS = 14; STORE = "v?movups"   # (X171b: vmovups from x86-64-v4 on)
STRING = [r"\s+movq %rdi, %r10$", r"\s+movq %rcx, %r11$", r"\s+leaq (\d+)\(%r12\), %rdi$", r"\s+xorl %eax, %eax$", r"\s+movq \$(\d+), %rcx$", r"\s+rep stosq$",
          r"\s+movq %r10, %rdi$", r"\s+movq %r11, %rcx$"]      # (the one form of a string store: the two argument registers it takes kept around it)

def read_text(path):
    """the descriptors' sizes, the frame maps (routine number: list of (offset, words, descriptor or None)) and the
    prologues (routine number: its lines up to the text of the first instruction, and whether it is a routine
    without a body) of a native text"""
    sizes = {}; maps = {}; pros = {}; names = {}
    lines = open(path, errors="replace").read().split("\n")
    # (any line of the text, a thunk's too: a register of more than 128 bits, a string store)
    packed = set()   # (X171) the lines of the packed forms of maps, from their comment to the store of the control behind their _slow label
    k = 0
    while k < len(lines):
        if lines[k].startswith("# X171 a map, packed"):
            j = k
            while j < len(lines) and not re.match(r"^\.LM\d+_\d+_slow:$", lines[j]): j += 1
            packed.update(range(k, j + 3)); k = j
        k += 1
    wide = [("line %d names a register of more than 128 bits" % (k + 1)) for k, l in enumerate(lines) if not l.startswith("#") and k not in packed and re.search(r"%[yz]mm\d", l)]
    strings = sum(1 for l in lines if not l.startswith("#") and re.search(r"\brep\w*\s+stos", l))      # (each must be one that a prologue's clearing has by the rule)
    i = 0; n = len(lines)
    while i < n:
        l = lines[i]
        m = re.match(r"pa_desc_(\d+):$", l)
        if m and i + 1 < n:
            d = re.match(r"\s+\.long\s+(-?\d+),\s*(-?\d+)", lines[i + 1])
            if d: sizes[int(m.group(1))] = int(d.group(2))
            i += 1; continue
        m = re.match(r"pa_\w*?map(\d+):$", l)
        if m:
            r = int(m.group(1)); entries = []; labels = 0; i += 1
            while i < n and labels < 2:
                e = lines[i]
                if re.match(r"\S+:$", e): labels += 1
                else:
                    a = re.match(r"\s+\.long\s+(\d+),\s*(\d+)$", e)
                    if a and i + 1 < n:
                        q = re.match(r"\s+\.quad\s+(?:pa_desc_(\d+)|0)$", lines[i + 1])
                        if q: entries.append((int(a.group(1)), int(a.group(2)), int(q.group(1)) if q.group(1) else None)); i += 1
                i += 1
            maps[r] = entries; continue
        m = re.match(r"pa_r(\d+)(?:_(\w+))?:$", l)
        if m:
            r = int(m.group(1)); names[r] = m.group(2) or ""; body = []; i += 1
            # (a routine that nothing needs has no body: its name stands before a jump, and the next routine follows at once)
            while i < n and not lines[i].startswith("# %") and ".cfi_endproc" not in lines[i] and not re.match(r"pa_r\d+\w*:$", lines[i]) and "jmp .Lleft_out" not in lines[i]: body.append(lines[i]); i += 1
            pros[r] = (body, i < n and "jmp .Lleft_out" in lines[i]); continue
        i += 1
    return sizes, maps, pros, names, wide, strings

def clearing(body):
    """what a prologue is and clears: (kind, bytes of the frame, the stores in the order of the text as (offset, cells,
    how) with how one of "out", "loop", "word", a complaint or None).  kind: "static" (a frame in static storage,
    nothing to read), "frame", or None with the complaint (a prologue the tool cannot read)."""
    code = [l for l in body if l.strip() and not re.match(r"\s+\.(cfi|loc|file|text|globl|type|p2align|balign)", l)]
    # (the first line that says where the frame lies: the static storage's address into %r12, or a move of the stack pointer
    #  other than a push; what moves the stack pointer behind the clearing, a parameter that came in a register, is not read)
    lies = [k for k, l in enumerate(code) if re.match(r"\s+leaq pa_\w*g\d+\(%rip\), %r12$", l)
            or (re.search(r"%rsp$", l) and re.match(r"\s+(subq|addq|leaq|andq|movq|xchgq)\b", l) and not re.match(r"\s+movq %rsp, %rbp$", l))]
    if lies and re.match(r"\s+leaq pa_", code[lies[0]]): return "static", None, [], None
    if not lies or not re.match(r"\s+subq \$(\d+), %rsp$", code[lies[0]]): return None, None, [], "its frame is not taken by subq $N, %rsp (nor is it static storage)"
    k = lies[0]; size = int(re.match(r"\s+subq \$(\d+), %rsp$", code[k]).group(1))
    if k + 1 >= len(code) or not re.match(r"\s+movq %rsp, %r12$", code[k + 1]): return None, size, [], "movq %rsp, %r12 does not stand behind the taking of its frame at once"
    probe = k + 2 < len(code) and re.match(r"\s+testb \$0, -16384\(%rsp\)$", code[k + 2]) is not None   # (X203b, the probe)
    if probe: k += 1
    if k + 2 >= len(code) or not re.match(r"\s+(pxor %xmm15, %xmm15|vpxor %xmm15, %xmm15, %xmm15)$", code[k + 2]): return None, size, [], "%xmm15 is not cleared behind the taking of its frame at once (pxor %xmm15, %xmm15)"
    k += 3; stores = [("probe", 0, "probe")] if probe else []
    while k < len(code):
        m = re.match(r"\s+%s %%xmm15, (\d+)\(%%r12\)$" % STORE, code[k])
        if m: stores.append((int(m.group(1)), 1, "out")); k += 1; continue
        m = re.match(r"\s+movq \$0, (\d+)\(%r12\)$", code[k])
        if m: stores.append((int(m.group(1)), 1, "word")); k += 1; continue
        got = [re.match(w, code[k + j]) if k + j < len(code) else None for j, w in enumerate(STRING)]
        if all(got):
            a, words = int(got[2].group(1)), int(got[4].group(1))
            if words % 2 or not words: return None, size, [], "a string store over %d words, no whole cells, at %s" % (words, code[k + 2].strip())
            stores.append((a, words // 2, "string")); k += 8; continue
        m = re.match(r"\s+leaq (\d+)\(%r12\), %rax$", code[k])
        if not m: break
        want = [r"\s+leaq (\d+)\(%r12\), %r11$", r"(\.L\w+):$"] + [r"\s+%s %%xmm15, %d\(%%rax\)$" % (STORE, 16 * q) for q in range(4)] + [r"\s+addq \$64, %rax$", r"\s+cmpq %r11, %rax$", r"\s+jb (\.L\w+)$"]
        got = [re.match(w, code[k + 1 + j]) if k + 1 + j < len(code) else None for j, w in enumerate(want)]
        if not all(got) or got[1].group(1) != got[8].group(1): return None, size, [], "a loop that is not written as the rule says, at " + code[k].strip()
        a, b = int(m.group(1)), int(got[0].group(1))
        if b <= a or (b - a) % 64: return None, size, [], "a loop over %d bytes, no whole turns, at %s" % (b - a, code[k].strip())
        stores.append((a, (b - a) // 16, "loop")); k += 10
    return "frame", size, stores, None

def check(path, show, counts):
    sizes, maps, pros, names, wide, strings = read_text(path); faults = []; ruled = 0      # (ruled: the string stores of this text that the rule has)
    faults += wide[:4]
    for r in sorted(pros):
        body, left_out = pros[r]; label = "pa_r%d%s" % (r, "_" + names[r] if names[r] else "")
        if left_out: continue
        kind, size, stores, bad = clearing(body)
        if kind == "static": continue
        counts["routines"] += 1
        if bad: faults.append("%s: %s: the tool cannot read what it clears" % (label, bad)); continue
        probed = bool(stores) and stores[0][2] == "probe"; stores = [e for e in stores if e[2] != "probe"]   # (X203b)
        if size % 16: faults.append("%s: a frame of %d bytes, no multiple of sixteen" % (label, size)); continue
        wrong = None
        for off, n, how in stores:
            if (how != "word" and off % 16) or (how == "word" and off % 8) or off + (16 * n if how != "word" else 8) > size: wrong = "a store at %d that lies beyond its frame of %d bytes or at no cell" % (off, size); break
        if wrong: faults.append("%s: %s" % (label, wrong)); continue
        if r not in maps: faults.append("%s: no frame map in the text" % label); continue
        named = [e[0] for e in maps[r] if e[2] is not None]
        if len(named) != len(set(named)): faults.append("%s: its frame map names the place at %d more than once (X129: one entry a place)" % (label, next(o for o in named if named.count(o) > 1))); continue
        scratch = [e for e in maps[r] if e[1] == SCRATCH_WORDS and e[2] is None]
        if len(scratch) != 1: faults.append("%s: its frame map has %d scratch areas" % (label, len(scratch))); continue
        temp = scratch[0][0]; bare = not any(re.search(r"pa_\w*?map%d\(%%rip\)" % r, l) for l in body)
        half = set()                       # (the eight-byte halves of the value area in which a value lies that the map names)
        if probed == bare: faults.append("%s: %s" % (label, "a bare routine reads its stack below its frame (the probe of X203b)" if bare else "no probe of its stack behind the taking of its frame (X203b: every routine that is not bare has one)"))
        if bare: counts["bare"] += 1; end = temp
        else:
            end = temp + 8 * SCRATCH_WORDS
            for off, words, d in maps[r]:
                if off < end: continue
                if d is None or d not in sizes: faults.append("%s: a value at %d whose descriptor has no size in the text" % (label, off)); continue
                half.update(range(off // 8, (off + sizes[d] - 1) // 8 + 1))
        if end % 16 or max([2 * (end // 16)] + [h + 1 for h in half]) > size // 8: faults.append("%s: its frame map names bytes beyond its frame of %d bytes, or its scratch area ends at no cell" % (label, size)); continue
        # the rule, written out anew: the stores the prologue must have, in their order
        value = sorted(set(h // 2 for h in half)); by_word = set(); k = 0
        while k < len(value):
            j = k
            while j + 1 < len(value) and value[j + 1] == value[j] + 1: j += 1
            if j - k + 1 <= WORDS_RUN: by_word.update(value[k:j + 1])
            k = j + 1
        cells = sorted(set(range(0, end // 16)) | set(value)); want = []; k = 0; loops = left = 0; expected_strings = 0
        while k < len(cells):
            c = cells[k]
            if c in by_word: want += [(8 * h, 1, "word") for h in (2 * c, 2 * c + 1) if h in half]; k += 1; continue
            j = k
            while j + 1 < len(cells) and cells[j + 1] == cells[j] + 1 and cells[j + 1] not in by_word: j += 1
            n = j - k + 1; turns = n // 4 if n > WRITTEN_OUT else 0
            if n >= STRING_FROM: want.append((16 * c, n, "string")); expected_strings += 1; k = j + 1; continue
            if turns: want.append((16 * c, 4 * turns, "loop")); loops += 1; left += 1 if n % 4 else 0
            want += [(16 * (c + q), 1, "out") for q in range(4 * turns, n)]
            k = j + 1
        if stores != want:
            covered = lambda seq: set(h for off, n, how in seq for h in (range(off // 8, off // 8 + 1) if how == "word" else range(off // 8, off // 8 + 2 * n)))
            must = covered(want); has = covered(stores); missing = sorted(must - has); extra = sorted(has - must)
            what = "of its header and slots (a bare routine)" if bare else "that the collector can read or a declaration expects cleared"
            hard = [h for h in missing if h < end // 8 or h in half]      # (the words that something reads: the others are halves of cells the rule clears whole)
            if hard: faults.append("%s: %d words %s are not cleared (the first at %d of a frame of %d bytes)" % (label, len(hard), what, 8 * hard[0], size))
            elif missing: faults.append("%s: %d words that the rule clears with their cells are not cleared (the first at %d of a frame of %d bytes; no value lies in them: a run written by words that the rule writes as vector stores)"
                                        % (label, len(missing), 8 * missing[0], size))
            if extra: faults.append("%s: %d words are cleared that the rule does not name (the first at %d of a frame of %d bytes%s)" % (label, len(extra), 8 * extra[0], size, ", a bare routine" if bare else ""))
            if not missing and not extra:
                q = next((i for i in range(min(len(stores), len(want))) if stores[i] != want[i]), min(len(stores), len(want)))
                say = lambda x: "%s at %d%s" % ({"out": "a store written out", "loop": "a loop", "word": "a word", "string": "a string store"}[x[2]], x[0], " over %d cells" % x[1] if x[2] in ("loop", "string") else "")
                faults.append("%s: its clearing is written otherwise than the rule says: store %d is %s, the rule has %s (a cell twice, the stores out of order, a run of %d cells and less not by words, a run of more than %d written out, or a loop over other turns)"
                              % (label, q + 1, say(stores[q]) if q < len(stores) else "missing", say(want[q]) if q < len(want) else "none", WORDS_RUN, WRITTEN_OUT))
        else: counts["loops"] += loops; counts["left"] += left; counts["strings"] += expected_strings; ruled += expected_strings
        cleared = set(off // 16 + q for off, n, how in stores for q in range(n))
        if names[r] in show or label in show:
            print("  %s: a frame of %d bytes%s, %d cells cleared: %d stores written out, %d loops over %d cells, %d single words" % (label, size, ", bare" if bare else "", len(cleared),
                  sum(1 for s in stores if s[2] == "out"), sum(1 for s in stores if s[2] == "loop"), sum(s[1] for s in stores if s[2] == "loop"), sum(1 for s in stores if s[2] == "word")))
    if strings != ruled:
        faults.append("the text has %d string stores, %d of them where the rule has one (a run of %d cells and more of a prologue's clearing, written as the rule says)" % (strings, ruled, STRING_FROM))
    return faults

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True); ap.add_argument("--timeout", type=int, default=600, help="seconds for the compiler")
    for name in ("routines", "bare", "loops", "left", "strings"): ap.add_argument("--" + name, type=int, default=None)
    ap.add_argument("--show", default=""); ap.add_argument("--text", action="store_true", help="the files are native texts already")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args(); failed = False
    counts = {"routines": 0, "bare": 0, "loops": 0, "left": 0, "strings": 0}
    with tempfile.TemporaryDirectory() as d:
        for f in a.files:
            out = f
            if not a.text:
                out = os.path.join(d, "text.s")
                if os.path.exists(out): os.remove(out)
                p = run_limited(a.compiler.split() + ["-o", out, f], a.timeout, preexec_fn=roomy_stack)
                if p.returncode != 0 or not os.path.exists(out):
                    print("clears: the compiler failed on %s (status %s)\n%s" % (f, p.returncode, p.stderr[:400])); sys.exit(1)
            faults = check(out, set(x for x in a.show.split(",") if x), counts)
            for x in faults[:12]: print("CLEARS FAIL %s: %s" % (f, x))
            if len(faults) > 12: print("CLEARS FAIL %s: and %d more" % (f, len(faults) - 12))
            failed = failed or bool(faults)
    words = {"routines": "routines with a frame of their own", "bare": "bare routines", "loops": "loops", "left": "loops with stores left of a turn", "strings": "string stores"}
    for key in ("routines", "bare", "loops", "left", "strings"):
        want = getattr(a, key)
        if want is not None and counts[key] != want:
            print("CLEARS FAIL: %d %s read, %d expected: a routine the texts had is gone, or one has come (read why before the count is changed)" % (counts[key], words[key], want)); failed = True
    print("clears: %d files, %d routines with a frame of their own (%d bare), %d loops (%d with stores left of a turn), %d string stores: %s" % (
        len(a.files), counts["routines"], counts["bare"], counts["loops"], counts["left"], counts["strings"], "FAILED" if failed else "every prologue clears the cells the rule names and no other"))
    sys.exit(1 if failed else 0)

if __name__ == "__main__": main()
