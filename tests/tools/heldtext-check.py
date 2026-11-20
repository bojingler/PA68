#!/usr/bin/env python3
"""heldtext-check.py --probe EXE [--compiler "COMMAND ..."] [--shim LIB]

A text written from where it stands (X99).  The compiler of the bootstrap stage hands the text of a compilation
from its emitter to the file by its name (HELDTEXT of SYSIO), and every tool writes a text file through the module
HOSTTEXT (put_descriptor_text in src/sysio/hosttext.a68): the characters go one by one into a block in C
(src/sysio/wholefile.c), which holds them as UTF-8 and is written in one piece.  Before, the bootstrap compiler's
library was given a string, which a program built by that compiler copies, and made the bytes in a second row; and
it told nothing of a write that failed.  That a text is written the other way no compilation shows as long as it
is written right; this check compares the two ways on texts made for it (EXE:
tests/native/hosttext_put_probe.a68, built with the bootstrap compiler and the module's objects):

  - every character there is (the 1 112 064 of them, in one text), every code of ASCII, null characters, carriage
    returns, texts of sizes around the powers of two up to a megabyte, a character beyond ASCII as the first, a
    middle and the last one of a long text, in the head alone, in both, characters of two, three and four bytes
    side by side, an empty text, an empty text behind a head, a head behind none;
  - all pairs in one run, in an order that puts short texts behind long ones and texts of ASCII behind others;
  - the file is the bytes of the head and of the text (worked out here, without either way), and the same bytes
    both ways for every pair; the row of the text is longer than the text, and nothing of what stands behind it
    is written;
  - a device that takes nothing (/dev/full): written from the row, every text is said not to be written, with
    the system's error number for a device without space (the library says of every text that it is written,
    there too);
  - with --shim (tests/native/shapewrites.c): a block that cannot grow.  Of three texts in one run the second
    needs the block's second request for storage, which the shim refuses: it is said not to be written, with
    the error number for storage that is not to be had, and its file is empty; the texts before and behind it
    are written (a text that is refused is not said to be written, and the block is begun anew behind it).

With --compiler (pa68c of the build with a prelude): a program whose native text and C text have characters
beyond ASCII (the name of its file, which the emitters write into their texts) is compiled, and the text written
is well-formed UTF-8 that has the name.  What the tools do where a text cannot be written is
tests/tools/cannotwrite-check.py."""
import argparse, os, random, sys, tempfile
import limited
from limited import run_limited

def pairs_made(d):
    """(name of the head or "-", name of the text, bytes of the head, bytes of the text) of the pairs, their files written into d"""
    rnd = random.Random(1999); made = []
    def w(name, data):
        open(os.path.join(d, name), "wb").write(data); return name
    def printing(n): return bytes(rnd.randrange(32, 127) for _ in range(n))
    def plain(n): return bytes(rnd.randrange(128) for _ in range(n))
    def pair(name, head, text):
        made.append(("-" if head is None else w("head_" + name, head), w("text_" + name, text), head or b"", text))
    pair("every_code", None, bytes(range(128))); pair("nulls", b"a\x00b", b"\x00\x00c\x00"); pair("returns", b"# link\r\n", b"line\r\nline\rline\n\x0c\x1a\x7f")
    pair("one", None, b"x"); pair("one_behind_a_head", b"h", b"x"); pair("empty", None, b""); pair("empty_behind_a_head", b"# pa68 link: m\n", b"")
    for n in (2, 255, 256, 257, 4095, 4096, 4097, 65535, 65536, 65537, 131073, 300000, 1048577):
        pair("plain_%d" % n, (printing(rnd.randrange(1, 80)) + b"\n" if n % 2 else None), plain(n))
    long = printing(70000)
    pair("beyond_first", None, "é".encode() + long); pair("beyond_middle", b"# head\n", long[:35000] + "€".encode() + long[35000:])
    pair("beyond_last", None, long + "é".encode()); pair("beyond_in_the_head", "# pa68 link: café\n".encode(), long)
    pair("beyond_both", "é\n".encode(), ("a line with é, € and \U0001f600\n" * 300).encode()); pair("beyond_only", None, "\U0001f600".encode())
    # the ends of every length of UTF-8, side by side, and the characters around the surrogates
    edges = [0x7f, 0x80, 0x7ff, 0x800, 0xfff, 0x1000, 0xd7ff, 0xe000, 0xfffd, 0xffff, 0x10000, 0x3ffff, 0x40000, 0xfffff, 0x100000, 0x10ffff]
    pair("the_ends_of_the_lengths", "".join(chr(c) for c in edges[:4]).encode(), "".join(chr(c) + "x" for c in edges).encode() * 50)
    pair("every_character", None, "".join(chr(c) for c in range(0x110000) if not 0xd800 <= c <= 0xdfff).encode())
    return made

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", required=True); ap.add_argument("--compiler"); ap.add_argument("--shim")
    a = ap.parse_args()
    probe = os.path.abspath(a.probe); bad = []; tried = 0
    with tempfile.TemporaryDirectory(prefix="heldtext-") as tmp:
        env = dict(os.environ, TMPDIR=tmp)
        def run(cmd, where=tmp, more=None):
            e = dict(env, **more) if more else env
            p = run_limited(cmd, 300, cwd=where, env=e)
            if limited.tool_crashed(p.stderr, p.returncode if isinstance(p.returncode, int) else None):
                limited.flake(os.path.basename(cmd[0]), p.stderr); p = run_limited(cmd, 300, cwd=where, env=e)
            return p
        made = pairs_made(tmp)
        by_size = sorted(made, key=lambda m: -len(m[3])); order = []
        for k in range((len(by_size) + 1) // 2):   # a long one, a short one, and so on: ASCII behind others and others behind ASCII
            order.append(by_size[k])
            if len(by_size) - 1 - k > k: order.append(by_size[len(by_size) - 1 - k])
        for name, pairs in (("as they were made", made), ("short behind long", order)):
            files = {}
            for way in ("library", "block"):
                d = os.path.join(tmp, way + "_" + name.replace(" ", "_")); os.mkdir(d)
                p = run([probe, way, d] + [x for m in pairs for x in m[:2]]); tried += 1
                want = "".join("%d written\n" % (k + 1) for k in range(len(pairs)))
                if p.returncode != 0 or p.stdout != want:
                    bad.append("the probe, %s, %s: status %s, it says %r %s" % (way, name, p.returncode, p.stdout[-60:], p.stderr.strip()[-200:]))
                files[way] = [open(os.path.join(d, str(k + 1)), "rb").read() if os.path.exists(os.path.join(d, str(k + 1))) else None for k in range(len(pairs))]
            for k, (head, text, hb, tb) in enumerate(pairs):
                lib, blk = files["library"][k], files["block"][k]
                if blk is None or lib is None: bad.append("%s, %s: no file is written (%s)" % (text, name, "from the row" if blk is None else "by the library"))
                elif blk != lib:
                    where = next((i for i, (x, y) in enumerate(zip(blk, lib)) if x != y), min(len(blk), len(lib)))
                    bad.append("%s, %s: written from the row it is another file than by the library (%d bytes and %d, the first difference at byte %d)" % (text, name, len(blk), len(lib), where))
                if blk is not None and blk != hb + tb:
                    where = next((i for i, (x, y) in enumerate(zip(blk, hb + tb)) if x != y), min(len(blk), len(hb + tb)))
                    bad.append("%s, %s: the text is not written as its bytes from the row (%d bytes for %d, the first difference at byte %d)" % (text, name, len(blk), len(hb + tb), where))
                if lib is not None and lib != hb + tb: bad.append("%s, %s: the text is not written as its bytes by the library (%d bytes for %d): the comparison rests on that" % (text, name, len(lib), len(hb + tb)))
        # a device that takes nothing
        if os.path.exists("/dev/full"):
            some = [m for m in made if m[1] in ("text_plain_4097", "text_beyond_middle", "text_one", "text_beyond_only")]
            p = run([probe, "block", "/dev/full"] + [x for m in some for x in m[:2]]); tried += 1
            if p.returncode != 0 or p.stdout != "".join("%d not written 28\n" % (k + 1) for k in range(len(some))):
                bad.append("a device that takes nothing: status %s, the probe says %r (not written, with the error number 28 of a device without space, is expected for each)" % (p.returncode, p.stdout))
        # a block that cannot grow
        if a.shim:
            by_name = {m[1]: m for m in made}; three = [by_name["text_one"], by_name["text_beyond_middle"], by_name["text_plain_4097"]]
            assert 65536 < len(three[1][2]) + len(three[1][3]) < 131072 - 4
            d = os.path.join(tmp, "no_storage"); os.mkdir(d); count = os.path.join(tmp, "shaped.count")
            p = run([probe, "block", d] + [x for m in three for x in m[:2]],
                    more={"LD_PRELOAD": os.path.abspath(a.shim), "PA68_SHAPE_STORAGE": "131072", "PA68_SHAPE_COUNT": count}); tried += 1
            told = open(count).read().split() if os.path.exists(count) else []
            got = [open(os.path.join(d, str(k + 1)), "rb").read() if os.path.exists(os.path.join(d, str(k + 1))) else None for k in range(3)]
            if p.returncode != 0 or p.stdout != "1 written\n2 not written 12\n3 written\n":
                bad.append("a block that cannot grow: status %s, the probe says %r (the second of three texts not written, with the error number 12 of storage not to be had, is expected) %s" % (p.returncode, p.stdout, p.stderr.strip()[-200:]))
            elif got[0] != three[0][2] + three[0][3] or got[1] != b"" or got[2] != three[2][2] + three[2][3]:
                bad.append("a block that cannot grow: the files have %s bytes (%d, 0 and %d are expected: the texts before and behind the one that is refused)"
                           % ([None if g is None else len(g) for g in got], len(three[0][2] + three[0][3]), len(three[2][2] + three[2][3])))
            elif told[-1:] != ["1"]: bad.append("a block that cannot grow: the shim says %r (one request refused is expected)" % " ".join(told))
        # ---- the compiler: a text with characters beyond ASCII ----
        if a.compiler:
            compiler = a.compiler.split(); here = os.getcwd()   # (the command names its prelude from where the check is started)
            program = os.path.join(tmp, "café_ü_\U0001f600.a68")
            with open(program, "w") as f: f.write("BEGIN print ((whole (6 * 7, 0), new_line)) END\n")
            for kind, args, out in (("natively", ["--native"], "beyond.s"), ("through C", [], "beyond.c")):
                p = run(compiler + args + [program, "-o", os.path.join(tmp, out)], here); tried += 1
                data = open(os.path.join(tmp, out), "rb").read() if os.path.exists(os.path.join(tmp, out)) else b""
                try: text = data.decode(); wrong = None if "café_ü_\U0001f600.a68" in text else "the name of the program's file is not in it"
                except UnicodeDecodeError as e: wrong = "it is no UTF-8 (%s)" % e
                if p.returncode != 0 or wrong: bad.append("the text of a program in a file with a name beyond ASCII, %s: status %s, %s %s" % (kind, p.returncode, wrong, p.stderr.strip()[-200:]))
    for b in bad: print("HELDTEXT FAIL " + b)
    limited.report_flakes()
    print("heldtext: %d runs that write a text from where it stands and by the library, %d findings" % (tried, len(bad)))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
