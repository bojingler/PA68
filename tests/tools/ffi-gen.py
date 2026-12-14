#!/usr/bin/env python3
"""Generated calls of C functions (WP F; spec/foreign_interface.md 3.1, 4.1, 12): for every seed a small C library of
functions with random signatures, a PA/68 program that declares them as holes and calls them, and a C program that
makes the same calls on storage of the same shape and prints the same lines.  The C program's output is what every
engine must print.

A calling convention is not tested by the shapes its author thinks of: the first review of the foreign interface
found a sixteen-byte argument misplaced on the stack after an odd number of stack words with exactly such a
generator, in its first batch (2026-11-12).  What is generated: every scalar mode as a parameter and as the result
(truth values, characters, integers and words of 8 to 128 bits, the three real formats), up to fourteen parameters, so
that all classes run out of registers in every order; names of scalars (variables, elements of rows, the nil name, one
name twice), which the function reads and writes; rows by value and behind names (whole and trimmed, of every
length from none), the latter written by the function, and a name of an element together with the row behind a name
that it lies in; structures of one to six fields, one inside another, of every size and class the convention tells
apart (integer registers, real registers, both in either order, a lone long double, memory at both alignments), by
value as parameters and as results, behind names, as the elements of a row around a name with their number beside
it (C's array of structures), and with them a name of one field or the row of one field out of the same storage;
objects of the C library (a scalar or a structure each), which its functions read and change: the program reads one
as a value, assigns to it and to a field of it through its name, and gives its name or a name of one of its fields
to a function that reaches the same object by itself; calls of the hole's identifier and calls through a routine
variable, at the outer level and inside a routine, some levels down a recursion.  What is not: two rows that overlap without one containing the other (the reference engine
lends them apart, as the specification says), reals that a float does not hold.

Every second function also reads the BYTES of what it is given (X100, spec 3.1): of a structure with padding and of a
long double by value, behind a name, in the elements of a row.  A C function sees zeros in the bytes that are no
value, so the C driver, which is the expectation, clears those bytes in everything it hands such a function, by
the layout this tool works out itself: a value in a variable of its own (a long double in a structure of itself),
what it lends where it lies; always behind the last store of a value there.  The library itself never
writes such a byte: it stores a structure field by field.  One thing is left out, at its place below: the bytes of
an object of the library.

Usage: ffi-gen.py --build STAGE0 --seed N [--count K] [--out DIR] [--jobs J] [--keep]
       ffi-gen.py --seed N --emit DIR        (the three texts of one seed, nothing run)"""
import argparse, os, random, shutil, subprocess, sys, tempfile, threading, zlib
from concurrent.futures import ThreadPoolExecutor
from limited import run_limited
import limited

threading.stack_size(1 << 20)   # (a finite stack limit gives every thread the whole of it otherwise)

class Scalar:
    def __init__(self, mode, ctype, kind, bits):
        self.mode, self.c, self.kind, self.bits = mode, ctype, kind, bits

SCALARS = [Scalar("INT8", "int8_t", "int", 8), Scalar("INT16", "int16_t", "int", 16), Scalar("INT32", "int32_t", "int", 32),
           Scalar("INT", "int64_t", "int", 64), Scalar("INT128", "__int128", "int", 128),
           Scalar("BITS8", "uint8_t", "bits", 8), Scalar("BITS16", "uint16_t", "bits", 16), Scalar("BITS32", "uint32_t", "bits", 32),
           Scalar("BITS", "uint64_t", "bits", 64), Scalar("BITS128", "unsigned __int128", "bits", 128),
           Scalar("BOOL", "bool", "bool", 8), Scalar("CHAR", "uint32_t", "char", 32),
           Scalar("REAL32", "float", "real", 32), Scalar("REAL", "double", "real", 64), Scalar("REAL80", "long double", "real", 80)]
PREFIX = {8: "SHORT SHORT SHORT ", 16: "SHORT SHORT ", 32: "SHORT ", 64: "", 128: "LONG ", 80: "LONG "}
SCALAR = {t.mode: t for t in SCALARS}

class Struct:
    """a structure: the mode's name, the C struct's tag, the fields (selector, a scalar or a structure)"""
    kind = "struct"
    def __init__(self, name, fields):
        self.mode, self.c, self.fields = name, f"struct {name.lower()}", fields

def is_struct(t): return isinstance(t, Struct)

def layout(t):
    """size and alignment as C lays the type out"""
    if not is_struct(t):
        b = {8: 1, 16: 2, 32: 4, 64: 8, 128: 16, 80: 16}[t.bits]; return b, b
    off = 0; al = 1
    for _, ft in t.fields:
        size, a = layout(ft); off = (off + a - 1) // a * a + size; al = max(al, a)
    return (off + al - 1) // al * al, al

def leaves(t, base=0, a68_path="", c_path=""):
    """the scalars of a type: (byte offset, the selection in PA/68 as it stands before OF, the C member path, the scalar)"""
    if not is_struct(t): yield base, a68_path, c_path, t; return
    off = 0
    for name, ft in t.fields:
        size, a = layout(ft); off = (off + a - 1) // a * a
        yield from leaves(ft, base + off, f"{name} OF {a68_path}" if a68_path else name, f"{c_path}.{name}" if c_path else name)
        off += size

def classes(t):
    """how the convention passes a structure by value: the classes of its eightbytes (i, r), None for memory"""
    size, _ = layout(t)
    if size > 16: return None
    cl = [None] * ((size + 7) // 8)
    for off, _, _, leaf in leaves(t):
        if leaf.bits == 80: return None
        for eb in range(off // 8, (off + layout(leaf)[0] - 1) // 8 + 1):
            cl[eb] = "r" if leaf.kind == "real" and cl[eb] in (None, "r") else "i"
    return cl

def padded(t):
    """whether the C representation has a byte that is no value: padding, or the six bytes behind a long double's ten"""
    if not is_struct(t): return t.bits == 80
    return layout(t)[0] > sum(10 if leaf.bits == 80 else layout(leaf)[0] for _, _, _, leaf in leaves(t))

def runs(t):
    """the runs of bytes that are no value, as the C statements that clear them in the thing p points to"""
    size = layout(t)[0]; value = [False] * size
    for off, _, _, leaf in (leaves(t) if is_struct(t) else [(0, '', '', t)]):
        for b in range(off, off + (10 if leaf.bits == 80 else layout(leaf)[0])): value[b] = True
    out = []; b = 0
    while b < size:
        if value[b]: b += 1; continue
        e = b
        while e < size and not value[e]: e += 1
        out.append(f"memset((char *)p + {b}, 0, {e - b});"); b = e
    return " ".join(out)

READ_ARRAYS = True    # the elements of an array of structures (a name of the first and their number) are read by their bytes too

# the structures the convention treats in ways of their own, and what else a generated one is made of
SPECIAL = [["REAL80"], ["REAL80"], ["REAL80"], ["INT128"], ["REAL32", "REAL32"], ["REAL32", "REAL32"], ["REAL32", "REAL32", "INT32"],
           ["INT32", "INT32", "REAL32"], ["INT", "REAL"], ["REAL", "INT"], ["REAL", "REAL"], ["REAL", "REAL"], ["REAL", "REAL"], ["INT", "INT"],
           ["REAL32", "INT32"], ["BITS8", "BITS8", "BITS8"], ["BOOL", "CHAR"], ["REAL80", "INT32"], ["INT128", "INT8"], ["INT", "INT", "INT"],
           ["INT16", "INT16", "INT16"], ["REAL32"], ["REAL"], ["BOOL", "BITS8", "BOOL"], ["REAL", "REAL32"], ["REAL32", "REAL32", "REAL32"],
           ["BITS8", "REAL"], ["REAL32", "REAL32", "REAL"], ["BITS8", "BITS8", "BITS8", "BITS8", "BITS8"],
           ["INT", "REAL"], ["REAL", "INT"], ["REAL32", "REAL32", "INT32"], ["INT32", "INT32", "REAL32"], ["REAL", "INT32"], ["INT16", "REAL"]]

def value(r, t):
    """a value of the type: an integer for the integral kinds, eighths for the reals, the list of its fields' for a structure"""
    if is_struct(t): return [value(r, ft) for _, ft in t.fields]
    if t.kind == "int":
        top = (1 << (t.bits - 1)) - 1
        return r.choice([0, 1, -1, top, -top, r.randint(-top, top), r.randint(-100, 100)])
    if t.kind == "bits":
        top = (1 << t.bits) - 1
        return r.choice([0, 1, top, 1 << (t.bits - 1), r.randint(0, top), r.randint(0, 255)])
    if t.kind == "bool": return r.randint(0, 1)
    if t.kind == "char": return r.choice([65, 97, 122, 233, 8364, 128512, 1114111, r.randint(32, 126)])
    return r.randint(-8000, 8000)   # eighths

def a68(t, v):
    """the PA/68 text of the value (an operand: a negative one in parentheses); a structure as a display or through the
    routine that makes one (a structure of one field has no display), by the value"""
    if is_struct(t):
        parts = [a68(ft, fv) for (_, ft), fv in zip(t.fields, v)]
        if len(parts) >= 2 and zlib.crc32(repr(v).encode()) & 1: return "(" + ", ".join(parts) + ")"
        return f"make_{t.mode.lower()} ({', '.join(parts)})"
    p = PREFIX[t.bits]
    if t.kind == "int": return f"{p}{v}" if v >= 0 else f"(-{p}{-v})"
    if t.kind == "bits": return f"{p}16r{v:x}"
    if t.kind == "bool": return "TRUE" if v else "FALSE"
    if t.kind == "char": return f"REPR {v}"
    text = f"{abs(v) // 8}.{abs(v) % 8 * 125:03d}"
    return f"{p}{text}" if v >= 0 else f"(-{p}{text})"

def c(t, v):
    """the C text of the value"""
    if is_struct(t): return f"(({t.c}){{{', '.join(c(ft, fv) for (_, ft), fv in zip(t.fields, v))}}})"
    if t.kind in ("int", "bits") and t.bits == 128:
        u = v & ((1 << 128) - 1)
        return f"(({t.c})WIDE(0x{u >> 64:x}ULL, 0x{u & ((1 << 64) - 1):x}ULL))"
    if t.kind == "int": return f"(({t.c})({v}LL))" if v > -(1 << 63) else f"(({t.c})(-{-v - 1}LL - 1))"
    if t.kind == "bits": return f"(({t.c})0x{v:x}ULL)"
    if t.kind == "bool": return "true" if v else "false"
    if t.kind == "char": return f"((uint32_t){v})"
    suffix = {32: "f", 64: "", 80: "L"}[t.bits]
    return f"({v / 8!r}{suffix})"

def c_init(t, v):
    """the C text of the value as the initialiser of an object"""
    if is_struct(t): return "{" + ", ".join(c_init(ft, fv) for (_, ft), fv in zip(t.fields, v)) + "}"
    return c(t, v)

def shown(t, e):
    """the PA/68 units that show the value e as text: one for a scalar, one for every scalar of a structure with blanks between"""
    if is_struct(t): return ', " ", '.join(shown(leaf, f"{path} OF {e}") for _, path, _, leaf in leaves(t))
    if t.kind == "int": return f"whole ({e}, 0)"
    if t.kind == "bits": return f"whole (ABS {e}, 0)"
    if t.kind == "bool": return f'({e} | "T" | "F")'
    if t.kind == "char": return f"whole (ABS {e}, 0)"
    return f"fixed ({e}, 0, 3)"

def c_shown(t, e):
    """the C statements that print the same text"""
    if is_struct(t): return " putchar(' '); ".join(c_shown(leaf, f"({e}).{path}") for _, _, path, leaf in leaves(t))
    if t.kind == "int" or t.kind == "bits":
        signed = {8: "int8_t", 16: "int16_t", 32: "int32_t", 64: "int64_t", 128: "__int128"}[t.bits]
        return f"show_wide((__int128)({signed})({e}));"
    if t.kind == "bool": return f'fputs(({e}) ? "T" : "F", stdout);'
    if t.kind == "char": return f"show_wide((__int128)({e}));"
    return f"show_fixed((long double)({e}));"

HEAD = r'''#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#define WIDE(high, low) (((unsigned __int128)(high) << 64) | (unsigned __int128)(low))
'''
SHOWERS = r'''
static void show_wide(__int128 v) {   /* as whole (v, 0) writes it */
  char text[48]; int n = 0; unsigned __int128 u = v < 0 ? -(unsigned __int128)v : (unsigned __int128)v;
  do { text[n++] = (char)('0' + (int)(u % 10)); u /= 10; } while (u);
  if (v < 0) putchar('-');
  while (n) putchar(text[--n]);
}
static void show_fixed(long double x) {   /* as fixed (x, 0, 3) writes a multiple of an eighth: no zero before the point */
  long long thousandths = (long long)(x * 8) * 125, whole = (thousandths < 0 ? -thousandths : thousandths) / 1000;
  if (thousandths < 0) putchar('-');
  if (whole) printf("%lld", whole);
  printf(".%03lld", (thousandths < 0 ? -thousandths : thousandths) % 1000);
}
'''

def mix(t, e):
    """the value as a word for the checksum"""
    if is_struct(t):
        acc = "(uint64_t)3"
        for _, _, path, leaf in leaves(t): acc = f"({acc} * 31 + {mix(leaf, f'({e}).{path}')})"
        return acc
    if t.bits == 128: return f"((uint64_t)({e}) ^ (uint64_t)(({e}) >> 64) * 7u)"
    if t.kind == "real": return f"(uint64_t)(int64_t)(({e}) * 8)"
    if t.kind == "int": return f"(uint64_t)(int64_t)({e})"
    return f"(uint64_t)({e})"

def updated(t, e):
    """what the function leaves where it was lent a value: again a value the mode has"""
    if is_struct(t): return f"(({t.c}){{{', '.join(updated(ft, f'({e}).{name}') for name, ft in t.fields)}}})"
    if t.kind == "int": return f"({t.c})(({e}) / 2 + 1)"
    if t.kind == "bits": return f"({t.c})(({e}) / 2 + 1)"
    if t.kind == "bool": return f"!({e})"
    if t.kind == "char": return f"(uint32_t)(({e}) % 1000 + 65)"
    return f"({t.c})(1 - ({e}))"

def store(t, dst, e):
    """the C statement that leaves the updated value in dst: a structure field by field, so that no byte between is written"""
    return f"put_{t.mode.lower()}(&({dst}), {updated(t, e)});" if is_struct(t) else f"{dst} = {updated(t, e)};"

def result(t, s):
    """the function's result from the checksum s: a value of the result's type that shows its sign and its width"""
    if is_struct(t): return f"(({t.c}){{{', '.join(result(ft, f'({s} * {2 * i + 3}ULL + {i + 1})') for i, (_, ft) in enumerate(t.fields))}}})"
    if t.kind == "int":
        if t.bits == 128: return f"(__int128)((unsigned __int128)(int64_t){s} << 40) ^ (__int128){s}"
        if t.bits == 64: return f"(int64_t)({s} >> 1) - (int64_t)({s} & 1) * 1234567"
        top = (1 << (t.bits - 1)) - 1
        return f"({t.c})((int64_t)({s} % {2 * top + 1}ULL) - {top}LL)"
    if t.kind == "bits":
        if t.bits == 128: return f"WIDE({s}, {s} * 2654435761u)"
        return f"({t.c}){s}"
    if t.kind == "bool": return f"({s} & 1) != 0"
    if t.kind == "char": return f"(uint32_t)(65 + {s} % 1000)"
    return f"({t.c})((int64_t)({s} % 2001) - 1000) / 8"

class Param:
    def __init__(self, how, t): self.how, self.t = how, t
    # how: value; name; row (by value), rows (behind a name), both of scalars; array (a name of a structure and a number:
    # the first of so many structures in a row)

def words_on_stack(params, ret=None):
    """the stack words the platform's convention gives the arguments (the reference engine passes thirty-two)"""
    ints = reals = stack = 0
    if ret is not None and is_struct(ret) and classes(ret) is None and not (layout(ret)[0] == 16 and [l.bits for _, _, _, l in leaves(ret)] == [80]):
        ints = 1   # a result in memory: its place is the first integral argument
    for p in params:
        if p.how == "array": need = [("i", 8)] * 2
        elif p.how != "value": need = [("i", 8)] * (1 if p.how == "name" else 3)
        elif is_struct(p.t):
            size, al = layout(p.t); cl = classes(p.t)
            if cl is not None and ints + cl.count("i") <= 6 and reals + cl.count("r") <= 8:
                ints += cl.count("i"); reals += cl.count("r")
            else: stack = (stack + (stack & 1 if al == 16 else 0)) + (size + 7) // 8
            continue
        elif p.t.kind == "real": need = [("x", 16)] if p.t.bits == 80 else [("r", 8)]
        elif p.t.bits == 128: need = [("w", 16)]
        else: need = [("i", 8)]
        for cls, size in need:
            if cls == "i" and ints < 6: ints += 1
            elif cls == "r" and reals < 8: reals += 1
            elif cls == "w" and ints + 2 <= 6: ints += 2
            else: stack = (stack + (stack & 1 if size == 16 else 0)) + size // 8
    return stack

class Program:
    def __init__(self, seed):
        self.r = random.Random(seed); self.seed = seed; self.name = f"ffigen{seed}"
        self.types = []; self.modes = []   # the C structs (both C texts), the mode declarations and the routines that make a structure
        self.lib = []; self.decl = []; self.main = []; self.drv_decl = []; self.drv = []; self.count = 0
        self.rows = []   # (variable, type of the elements, lower bound, length)
        self.reads = {}  # the functions that read the bytes of what they are given; shapes: how often a call hands them what
        self.shapes = {}
        self.drv_funcs = []   # (X215) the driver's routines that the callback functions are given, at the file's level
        self.structs = []; self.objects = []; self.lib_objects = []   # the objects of the C library: (symbol, type)
        for k in range(self.r.randint(3, 5)): self.structure(k)
        for k in range(self.r.choice([0, 1, 2, 2, 3])): self.object(k)
        for k in range(self.r.randint(3, 5)): self.function(k)
        self.long_rows()
        for k in range(self.r.choice([1, 1, 2, 3])): self.callback_function(k)   # (X215: drawn behind everything else, so the rest of a seed's text stays)

    def fresh(self, stem):
        self.count += 1; return f"{stem}{self.count}"

    def structure(self, k):
        """a structure: one the convention treats in a way of its own, or any fields; now and then with an earlier one inside"""
        r = self.r
        if self.structs and r.random() < 0.12: fields = [r.choice(self.structs)]   # (a structure that is another one and nothing else)
        elif r.random() < 0.65: fields = [SCALAR[m] for m in r.choice(SPECIAL)]
        else: fields = [r.choice(SCALARS) for _ in range(r.choice([1, 2, 2, 2, 3, 3, 4, 6]))]
        if self.structs and len(fields) > 1 and r.random() < 0.3: fields.insert(r.randint(0, len(fields)), r.choice(self.structs))
        t = Struct(f"Shape{'abcdefgh'[k]}", [(f"f{'abcdefgh'[i]}", ft) for i, ft in enumerate(fields)])
        self.structs.append(t)
        self.types.append(f"{t.c} {{ " + " ".join(f"{ft.c} {name};" for name, ft in t.fields) + " };\n")
        self.types.append(f"static void put_{t.mode.lower()}({t.c} *p, {t.c} v) {{ " + " ".join(f"p->{cpath} = v.{cpath};" for _, _, cpath, _ in leaves(t)) + " }\n")
        self.modes.append(f"  MODE {t.mode} = STRUCT ({', '.join(f'{ft.mode} {name}' for name, ft in t.fields)});")
        formals = ", ".join(f"{ft.mode} p{i}" for i, (_, ft) in enumerate(t.fields))
        self.modes.append(f"  PROC make_{t.mode.lower()} = ({formals}) {t.mode}: BEGIN {t.mode} s; "
                          + " ".join(f"{name} OF s := p{i};" for i, (name, _) in enumerate(t.fields)) + " s END;")

    def object(self, k):
        """an object of the C library: defined there with a value, declared in the driver, and its name in the program"""
        r = self.r; t = r.choice(self.structs) if r.random() < 0.4 else r.choice(SCALARS)
        sym = f"{self.name}_o{k}"
        self.objects.append((sym, t))
        self.lib_objects.append(f"{t.c} {sym} = {c_init(t, value(r, t))};\n")
        self.drv_decl.insert(0, f"extern {t.c} {sym};")
        self.decl.append(f'  REF {t.mode} {sym}_name = NEST C "&{sym}";')

    def row(self, t):
        """a row variable of the type with its elements, declared in the program and in the driver"""
        r = self.r; n = r.choice([0, 1, 2, 3, 5]); lo = r.choice([1, 1, 0, -2, 7]); v = self.fresh("r")
        self.decl.append(f"  [{lo} : {lo + n - 1}] {t.mode} {v};")
        self.drv_decl.append(f"  {t.c} {v}[{max(n, 1)}];")
        for k in range(n):
            x = value(r, t)
            self.decl.append(f"  {v}[{lo + k}] := {a68(t, x)};"); self.drv_decl.append(f"  {v}[{k}] = {c(t, x)};")
        self.rows.append((v, t, lo, n)); return v, t, lo, n

    def function(self, k):
        r = self.r
        def any_type(): return r.choice(self.structs) if r.random() < 0.35 else r.choice(SCALARS)
        def scalar_in(t):   # a scalar that the structure holds, at any depth
            return r.choice([leaf for _, _, _, leaf in leaves(t)])
        while True:
            params = []
            for _ in range(r.choice([0, 1, 2, 3, 5, 8, 11, 14])):
                how = r.choice(["value"] * 7 + ["name"] * 2 + ["row", "rows", "array"])
                group = [Param(how, r.choice(self.structs) if how == "array" else r.choice(SCALARS) if how in ("row", "rows") else any_type())]
                # (a row behind a name is often followed by a name of its scalar: the call may then name an element of that row;
                #  a structure behind a name goes with a name of one of its scalars, and the first of so many structures with the
                #  row of one field or a name of one of them, before it or behind it: one storage for both)
                if how == "rows" and r.random() < 0.6: group.append(Param("name", group[0].t))
                if how == "name" and is_struct(group[0].t) and r.random() < 0.5: group.insert(r.randint(0, 1), Param("name", scalar_in(group[0].t)))
                if how == "array":
                    if r.random() < 0.5: group.insert(r.randint(0, 1), Param("rows", scalar_in(group[0].t)))
                    if r.random() < 0.3: group.insert(r.randint(0, len(group)), Param("name", group[0].t if r.random() < 0.5 else scalar_in(group[0].t)))
                params += group
            ret = r.choice(SCALARS + [None, None] + self.structs * 3)
            if words_on_stack(params, ret) <= 30: break
        sym = f"{self.name}_f{k}"
        # (X100) every second function reads the bytes of what it is given as well, where there are bytes that are no value: it
        # sees zeros there.  Not behind a name of an object of the library (own): the program's assignation to an object
        # leaves in those bytes what the value's storage had, and nothing is promised of them (spec 2.1)
        reads = k % 2 == 0; self.reads[sym] = reads
        def raw(p, e): return f" s = s * 31 + bytes_of(&({e}), sizeof ({e}));" if reads and padded(p.t) else ""
        # the C function: a checksum over everything it is given; what it is lent to write, it writes
        cps = []; dps = []; body = ["  uint64_t s = 17;"]
        for i, p in enumerate(params):
            if p.how == "value":
                cps.append(f"{p.t.c} a{i}"); body.append(f"  s = s * 31 + {mix(p.t, f'a{i}')};{raw(p, f'a{i}')}")
                dps.append(f"struct ld16 a{i}" if reads and not is_struct(p.t) and p.t.bits == 80 else cps[-1])
            elif p.how == "name":
                cps.append(f"{p.t.c} *a{i}"); dps.append(cps[-1])
                seen = f" if (!own(a{i})) {{{raw(p, f'*a{i}')} }}" if raw(p, "x") else ""
                body.append(f"  if (a{i}) {{ s = s * 31 + {mix(p.t, f'*a{i}')};{seen} {store(p.t, f'*a{i}', f'*a{i}')} }} else s = s * 31 + 5;")
            elif p.how == "array":
                cps.append(f"{p.t.c} *a{i}, int64_t n{i}"); dps.append(cps[-1])
                seen = raw(p, f"a{i}[k]") if READ_ARRAYS else ""
                body.append(f"  for (int64_t k = 0; k < n{i}; k++) {{ s = s * 31 + {mix(p.t, f'a{i}[k]')};{seen} {store(p.t, f'a{i}[k]', f'a{i}[k]')} }}")
                body.append(f"  s = s * 31 + (uint64_t)n{i};")
            else:
                cps.append(f"{'const ' if p.how == 'row' else ''}{p.t.c} *a{i}, size_t n{i}, ptrdiff_t d{i}"); dps.append(cps[-1])
                e = f"a{i}[(ptrdiff_t)k * d{i}]"
                write = f" {e} = {updated(p.t, e)};" if p.how == "rows" else ""
                body.append(f"  for (size_t k = 0; k < n{i}; k++) {{ s = s * 31 + {mix(p.t, e)};{raw(p, e)}{write} }}")
                body.append(f"  s = s * 31 + n{i};")
        # the function reads objects of its library into the checksum and changes them, before it looks at its arguments or after
        touched = r.sample(self.objects, r.choice([0, 1, 1, 2])) if len(self.objects) >= 2 else [o for o in self.objects if r.random() < 0.6]
        for sym_o, t_o in touched:
            body.insert(r.choice([1, len(body)]), f"  s = s * 31 + {mix(t_o, sym_o)}; {store(t_o, sym_o, sym_o)}")
        body.append("  (void)s;" if ret is None else f"  return {result(ret, 's')};")
        proto = f"{ret.c if ret else 'void'} {sym}({', '.join(cps) if cps else 'void'})"
        self.lib.append(proto + " {\n" + "\n".join(body) + "\n}\n")
        # (the driver hands a long double to a function that reads its bytes as a structure of itself: the same place by the
        #  convention, and a copy of sixteen bytes that the C compiler does not take apart)
        self.drv_decl.insert(0, f"extern {ret.c if ret else 'void'} {sym}({', '.join(dps) if dps else 'void'});")
        modes = []
        for p in params:
            modes.append({"value": p.t.mode, "name": f"REF {p.t.mode}", "row": f"[] {p.t.mode}", "rows": f"REF [] {p.t.mode}", "array": f"REF {p.t.mode}, INT"}[p.how])
        # (F6a) a function that reads what it is given and nothing else is a pure routine by the programmer's word
        pure = not touched and all(p.how in ("value", "row") for p in params)
        mode = ("PURE PROC " if pure else "PROC ") + (f"({', '.join(modes)}) " if modes else "") + (ret.mode if ret else "VOID")
        waits = not pure and k % 2 == 1   # (F6b) of the others every second is marked BLOCKING: the mark changes no result
        self.decl.append(f'  {mode} {sym} = NEST {"PURE " if pure else "BLOCKING " if waits else ""}C "{sym}";')
        for n in range(r.randint(1, 2)): self.call(sym, mode, params, ret, touched, body=pure and n == 0)

    def call(self, sym, mode, params, ret, touched=(), body=False):
        """body: the call stands in the iterations of a DPAR FOR (a pure routine that yields a value)"""
        r = self.r; args = []; cargs = []; after = []; cafter = []; pre = []; names = []; starts = []
        direct = any(p.how == "array" for p in params)   # the call names the hole itself, not a routine variable (below)
        before = []; cbefore = []   # what the program does with the objects before the call, and the driver likewise
        for o, t in self.objects:
            what = r.choice(["nothing", "nothing", "read", "assign", "field"])
            if what == "read":      # the value of the object now: shown, and shown again after the call (a value read stays what it was)
                v = self.fresh("p")
                before.append(f'{t.mode} {v} = NEST C "{o}"; print (("o ", {shown(t, v)}, " "));')
                cbefore.append(f'  {t.c} {v} = {o}; fputs("o ", stdout); {c_shown(t, v)} putchar(\' \');')
                after.append(shown(t, v)); cafter.append(c_shown(t, v))
            elif what == "assign":  # through its name
                x = value(r, t)
                before.append(f"{o}_name := {a68(t, x)};"); cbefore.append(f"  {o} = {c(t, x)};")
            elif what == "field" and is_struct(t):   # a scalar of it, through the name
                _, path, cpath, leaf = r.choice(list(leaves(t))); x = value(r, leaf)
                before.append(f"{path} OF {o}_name := {a68(leaf, x)};"); cbefore.append(f"  {o}.{cpath} = {c(leaf, x)};")
        written = []   # the rows of scalars this call lends behind names: (variable, scalar, lower bound, length)
        def show_row(v, t, lo, n):
            return [shown(t, f"{v}[{lo + q}]") for q in range(n)], [c_shown(t, f"{v}[{q}]") for q in range(n)]
        # the structures of this call that lie in storage of the program, decided before the parameters are gone through, so that a
        # parameter before them may name a part of the same storage: the rows of structures (for the first of so many, or for one
        # element behind a name) and the variables; for each what a name of a part is spelled like here and in C
        plan = {}; parts = []   # parts: (structure, the PA/68 text of a name of one, the C text of its address, whether it lies in a row)
        for o, t in self.objects:   # (an object that is a structure: a name of one of its scalars may go to the function)
            if is_struct(t): parts.append((t, f"{o}_name", o, False, None))
        for i, p in enumerate(params):
            if p.how == "array" or (p.how == "name" and is_struct(p.t)):
                kind = "row" if p.how == "array" else r.choice(["new", "new", "element", "nil"])
                if kind == "nil": plan[i] = ("nil",)
                elif kind == "new":
                    v = self.fresh("v"); x = value(r, p.t)
                    self.decl.append(f"  {p.t.mode} {v} := {a68(p.t, x)};"); self.drv_decl.append(f"  {p.t.c} {v} = {c(p.t, x)};")
                    plan[i] = ("new", v); parts.append((p.t, v, v, False, None))
                else:
                    v, _, lo, n = self.row(p.t); plan[i] = (kind, v, lo, n)
                    for q in range(n): parts.append((p.t, f"{v}[{lo + q}]", f"{v}[{q}]", True, (v, lo, n)))
        for i, p in enumerate(params):
            t = p.t; starts.append(len(cargs))
            if p.how == "value":
                x = value(r, t); args.append(a68(t, x)); cargs.append(c(t, x))
            elif p.how == "array":
                _, v, lo, n = plan[i]
                if n == 0: args += ["NIL", "0"]; cargs += [f"({t.c} *)0", "0"]
                else:
                    first = r.randint(0, n - 1); count = r.choice([n - first, n - first, r.randint(0, n - first)])
                    args += [f"{v}[{lo + first}]", str(count)]; cargs += [f"&{v}[{first}]", str(count)]
                    shows = show_row(v, t, lo, n); after += shows[0]; cafter += shows[1]
            elif p.how == "name" and [o for o in self.objects if o[1] is t] and r.random() < 0.4:
                # the name of an object of the library: the function gets the object's own address, and may reach it by itself as well
                o, _ = r.choice([o for o in self.objects if o[1] is t])
                args.append(f"{o}_name"); cargs.append(f"&{o}"); names.append((f"{o}_name", f"&{o}", t))
                after.append(shown(t, f"{o}_name")); cafter.append(c_shown(t, o))
            elif p.how == "name" and is_struct(t):
                inside = [q for q in parts if q[0] is t and q[3]]
                if plan[i][0] == "nil" and not (inside and r.random() < 0.5): args.append("NIL"); cargs.append(f"({t.c} *)0")
                elif plan[i][0] == "new" and not (inside and r.random() < 0.3):
                    v = plan[i][1]; args.append(v); cargs.append(f"&{v}"); after.append(shown(t, v)); cafter.append(c_shown(t, v))
                elif plan[i][0] == "element" and plan[i][3] > 0 and not (inside and r.random() < 0.3):
                    _, v, lo, n = plan[i]; at = r.randint(0, n - 1)
                    args.append(f"{v}[{lo + at}]"); cargs.append(f"&{v}[{at}]")
                    shows = show_row(v, t, lo, n); after += shows[0]; cafter += shows[1]
                elif inside:   # one of the structures in a row of this call: one storage for both
                    _, name, cname, _, (v, lo, n) = r.choice(inside)
                    args.append(name); cargs.append(f"&{cname}")
                    shows = show_row(v, t, lo, n); after += shows[0]; cafter += shows[1]
                else: args.append("NIL"); cargs.append(f"({t.c} *)0")
            elif p.how == "name":
                again = [n for n in names if n[2] is t]; inside = [w for w in written if w[1] is t and w[3] > 0]
                fields = [(q, path, cpath) for q in parts for _, path, cpath, leaf in leaves(q[0]) if leaf is t]
                kind = r.choice(["new", "new", "element", "nil", "again" if again else "new", "inside" if inside else "element"])
                if inside and r.random() < 0.6: kind = "inside"   # (the shape in which the order of lending shows: often, where it can be)
                if fields and r.random() < 0.6: kind = "field"
                if kind == "nil": args.append("NIL"); cargs.append(f"({t.c} *)0")
                elif kind == "field":   # a scalar of a structure that the same call lends: one storage for both
                    q, path, cpath = r.choice(fields)
                    args.append(f"{path} OF {q[1]}"); cargs.append(f"&{q[2]}.{cpath}"); names.append((f"{path} OF {q[1]}", f"&{q[2]}.{cpath}", t))
                    after.append(shown(t, f"{path} OF {q[1]}")); cafter.append(c_shown(t, f"{q[2]}.{cpath}"))
                elif kind == "inside":   # an element of a row that the same call lends behind a name: one storage for both
                    v, _, lo, n = r.choice(inside); at = r.randint(0, n - 1)
                    args.append(f"{v}[{lo + at}]"); cargs.append(f"&{v}[{at}]"); names.append((f"{v}[{lo + at}]", f"&{v}[{at}]", t))
                elif kind == "again":
                    n = r.choice(again); args.append(n[0]); cargs.append(n[1])
                elif kind == "element":
                    v, _, lo, n = self.row(t)
                    if n == 0: args.append("NIL"); cargs.append(f"({t.c} *)0")
                    else:
                        at = r.randint(0, n - 1)
                        args.append(f"{v}[{lo + at}]"); cargs.append(f"&{v}[{at}]"); names.append((f"{v}[{lo + at}]", f"&{v}[{at}]", t))
                        shows = show_row(v, t, lo, n); after += shows[0]; cafter += shows[1]
                else:
                    v = self.fresh("v"); x = value(r, t)
                    self.decl.append(f"  {t.mode} {v} := {a68(t, x)};"); self.drv_decl.append(f"  {t.c} {v} = {c(t, x)};")
                    args.append(v); cargs.append(f"&{v}"); names.append((v, f"&{v}", t))
                    after.append(shown(t, v)); cafter.append(c_shown(t, v))
            else:
                # the row of one field out of a row of structures of this call, behind a name: the structure's size is its stride
                field_rows = [(q, path, cpath) for q in parts if q[3] and q[4][2] > 0 and q[1].endswith(f"[{q[4][1]}]")
                              for _, path, cpath, leaf in leaves(q[0]) if leaf is t] if p.how == "rows" else []
                if field_rows and r.random() < 0.7:
                    q, path, cpath = r.choice(field_rows); v, lo, n = q[4]
                    first = r.randint(0, n - 1) if r.random() < 0.4 else 0
                    count = r.randint(0, n - first) if first else n
                    args.append(f"{path} OF {v}" if count == n else f"({path} OF {v})[{lo + first} : {lo + first + count - 1}]")
                    cargs.append(f"&{v}[{first}].{cpath}, {count}, (ptrdiff_t)(sizeof {v}[0] / sizeof {v}[0].{cpath})")
                    shows = show_row(v, q[0], lo, n); after += shows[0]; cafter += shows[1]
                    direct = True
                    continue
                v, _, lo, n = self.row(t)
                trimmed = r.random() < (0.6 if p.how == "rows" else 0.4)   # (a row behind a name is a strict trim more often than not)
                first = r.randint(0, n - 1) if n >= 2 and trimmed else 0
                count = r.randint(0, n - first) if first or (n and trimmed) else n
                whole = first == 0 and count == n
                args.append(v if whole else f"{v}[{lo + first} : {lo + first + count - 1}]")
                if p.how == "row":   # the function sees a copy of a row given by value, as a routine of the language would
                    copy = self.fresh("c")
                    pre.append(f"  {t.c} {copy}[{max(count, 1)}]; for (int k = 0; k < {count}; k++) {copy}[k] = {v}[{first} + k];")
                    cargs.append(f"{copy}, {count}, 1")
                else:
                    cargs.append(f"{v} + {first}, {count}, 1"); written.append((v, t, lo, n))
                    shows = show_row(v, t, lo, n); after += shows[0]; cafter += shows[1]
        # (the first of so many structures is the row around it only where the call names the element itself: through a routine
        #  variable the reference engine lends the one element, as the specification says; and then the row of one field of
        #  those structures would overlap that element without holding it)
        through = r.random() < 0.3 and not direct
        callee = sym
        if through:
            callee = self.fresh("g"); self.decl.append(f"  {mode} {callee} := {sym};")
        call = callee + (f" ({', '.join(args)})" if args else "")
        # (X100) a function that reads bytes sees zeros where no value is: the driver clears those bytes in what it hands over,
        # a value in a copy, what is lent where it lies (the copy of a row by value is made in pre, before this)
        if self.reads.get(sym):
            starts.append(len(cargs))
            for i, p in enumerate(params):
                if not padded(p.t): continue
                at = starts[i]; low = p.t.mode.lower()
                if p.how == "array" and not READ_ARRAYS: continue
                self.shapes[p.how] = self.shapes.get(p.how, 0) + 1
                if p.how == "value":   # (a variable of the driver's own, cleared and then filled: handed over as it lies)
                    z = f"z{len(self.drv)}_{i}"
                    pre.append(f"  {p.t.c} {z} = {cargs[at]}; cl_{low}(&{z});" if is_struct(p.t)
                               else f"  struct ld16 {z}; {z}.v = {cargs[at]}; cl_long(&{z}.v);")
                    cargs[at] = z
                elif p.how == "name": pre.append(f"  cl_{low if is_struct(p.t) else 'long'}({cargs[at]});")
                elif p.how == "array": pre.append(f"  for (int64_t k = 0; k < {cargs[at + 1]}; k++) cl_{low}(&({cargs[at]})[k]);")
                else: pre.append(f"  cl_longs((long double *)({cargs[at].split(', ')[0]}), {', '.join(cargs[at].split(', ')[1:])});")
        ccall = f"{sym}({', '.join(cargs)})"
        label = f'"{sym} "'; lines = list(before)
        for o, t in touched: after.append(shown(t, f"{o}_name")); cafter.append(c_shown(t, o))
        if ret is None:
            lines.append(f"{call}; print (({label}));"); self.drv += cbefore + pre + [f"  {ccall}; fputs({label}, stdout);"]
        elif body:
            # three iterations call the function side by side: the arguments are values the body holds (identities
            # declared before it: a routine that makes a structure is no pure routine), every result is the driver's one
            held = []
            for p, arg in zip(params, args):
                name = self.fresh("a"); held.append(name)
                lines.append(f"{'[] ' if p.how == 'row' else ''}{p.t.mode} {name} = {arg};")
            v = self.fresh("y"); first, last = f"{v}[1]", f"{v}[3]"
            lines.append(f"[] {ret.mode} {v} = DPAR FOR turn TO 3 DO {callee}{' (' + ', '.join(held) + ')' if held else ''} OD; "
                         f'print (({label}, {shown(ret, first)}, " ", {shown(ret, last)}));')
            self.drv += cbefore + pre + [f"  {ret.c} {v} = {ccall}; fputs({label}, stdout); {c_shown(ret, v)} putchar(' '); {c_shown(ret, v)}"]
        else:
            v = self.fresh("y")
            lines.append(f"{ret.mode} {v} = {call}; print (({label}, {shown(ret, v)}));")
            self.drv += cbefore + pre + [f"  {ret.c} {v} = {ccall}; fputs({label}, stdout); {c_shown(ret, v)}"]
        for e in after: lines.append(f'print ((" ", {e}));')
        for e in cafter: self.drv.append(f"  putchar(' '); {e}")
        lines.append("print (newline)"); self.drv.append("  putchar('\\n');")
        if r.random() < 0.35:   # the call inside a routine, some levels down a recursion: other frames around it
            w = self.fresh("w"); depth = r.randint(0, 3)
            self.main.append(f"  PROC {w} = (INT level, REAL carried) VOID:")
            self.main.append(f"    IF level > 0 THEN REAL more = carried * 2 + level; {w} (level - 1, more)")
            self.main.append("    ELSE " + "\n         ".join(lines) + "\n    FI;")
            self.main.append(f"  {w} ({depth}, 0.5);")
        else:
            self.main += ["  " + l for l in lines[:-1]] + ["  " + lines[-1] + ";"]

    def callback_function(self, k):
        """(X215, spec/foreign_interface.md 4.4) a C function that is given a routine of a random signature (values and names of
        the generator's scalars and structures, of any number, a result of any of them or none) behind integral arguments of
        any number (the routine's pointer in every argument register and on the stack), and calls it a few times: the
        arguments are values it holds, a name is one of its own locals, which the routine writes and the function reads
        back into its checksum with every result.  The routine prints what it is given (what a name refers to) and yields
        a value drawn here for the call; it is given as a routine declared over a counter, as a routine text where it
        stands, or through a routine variable.  The driver gives the function a C function that does the same, so its
        output is the expectation.  Not marked BLOCKING (a helper's callback is X215d's)"""
        r = self.r
        def any_type(): return r.choice(self.structs) if r.random() < 0.35 else r.choice(SCALARS)
        cbp = [Param(r.choice(["value", "value", "value", "name"]), any_type()) for _ in range(r.choice([0, 1, 2, 3, 4, 6, 9, 12]))]
        cret = r.choice(SCALARS + [None] + self.structs * 2)
        extra = r.choice([0, 0, 1, 3, 5, 6])
        ret = r.choice(SCALARS + [None])
        ncalls = r.choice([0, 1, 1, 2, 3])
        how = r.choice(["declared", "text", "variable"])
        sym = f"{self.name}_cb{k}"; tag = f"cb{k}"
        vals = [[value(r, p.t) for p in cbp] for _ in range(ncalls)]
        rets = [value(r, cret) if cret else None for _ in range(ncalls)]
        writes = [[value(r, p.t) if p.how == "name" else None for p in cbp] for _ in range(ncalls)]
        self.shapes["callback"] = self.shapes.get("callback", 0) + 1
        self.shapes["callback " + how] = self.shapes.get("callback " + how, 0) + 1
        if any(p.how == "name" for p in cbp): self.shapes["callback name"] = self.shapes.get("callback name", 0) + 1
        # the library: the function that calls back
        ptypes = [(f"{p.t.c} *" if p.how == "name" else p.t.c) for p in cbp]
        ctype_r = cret.c if cret else "void"
        self.types.append(f"typedef {ctype_r} (*{sym}_t)({', '.join(ptypes) if ptypes else 'void'});\n")
        body = ["  uint64_t s = 17;"]
        for j in range(ncalls):
            decl = []; args = []
            for i, (p, v) in enumerate(zip(cbp, vals[j])):
                decl.append(f"{p.t.c} v{i} = {c(p.t, v)};"); args.append(f"&v{i}" if p.how == "name" else f"v{i}")
            callx = f"f({', '.join(args)})"
            got = (f"{ctype_r} r = {callx}; s = s * 31 + {mix(cret, 'r')};" if cret else f"{callx};")
            back = " ".join(f"s = s * 31 + {mix(p.t, f'v{i}')};" for i, p in enumerate(cbp) if p.how == "name")
            body.append("  { " + " ".join(decl) + " " + got + " " + back + " }")
        for x in range(extra): body.append(f"  s = s * 31 + (uint64_t)x{x};")
        body.append("  (void)s;" if ret is None else f"  return {result(ret, 's')};")
        params_c = [f"int64_t x{x}" for x in range(extra)] + [f"{sym}_t f"]
        proto = f"{ret.c if ret else 'void'} {sym}({', '.join(params_c)})"
        self.lib.append(proto + " {\n" + "\n".join(body) + "\n}\n")
        self.drv_decl.insert(0, f"extern {proto};")
        # the driver's routine: prints, writes, yields as the program's does
        dparams = [f"{t} q{i}" for i, t in enumerate(ptypes)]
        dbody = [f"  {tag}_count++; fputs(\"{tag}\", stdout);"]
        for i, p in enumerate(cbp): dbody.append(f"  putchar(' '); {c_shown(p.t, f'(*q{i})' if p.how == 'name' else f'q{i}')}")
        dbody.append("  putchar('\\n');")
        for j in range(ncalls):
            ws = " ".join(f"*q{i} = {c(p.t, writes[j][i])};" for i, p in enumerate(cbp) if p.how == "name")
            rv = f" return {c(cret, rets[j])};" if cret else ""
            dbody.append(f"  if ({tag}_count == {j + 1}) {{ {ws}{rv} }}")
        if cret: dbody.append(f"  {{ {ctype_r} z; memset(&z, 0, sizeof z); return z; }}")
        self.drv_funcs.append(f"static int {tag}_count; static {ctype_r} {tag}_d({', '.join(dparams) if dparams else 'void'}) {{\n" + "\n".join(dbody) + "\n}")
        # the program: the hole, the counter, the routine
        pmodes = [(f"REF {p.t.mode}" if p.how == "name" else p.t.mode) for p in cbp]
        rmode = cret.mode if cret else "VOID"
        cbmode = "PROC " + (f"({', '.join(pmodes)}) " if pmodes else "") + rmode
        fmode = "PROC (" + ", ".join(["INT"] * extra + [cbmode]) + ") " + (ret.mode if ret else "VOID")
        self.decl.append(f'  {fmode} {sym} = NEST C "{sym}";')
        self.decl.append(f"  INT {tag}_count := 0;")
        shows = "".join(f', " ", {shown(p.t, f"q{i}")}' for i, p in enumerate(cbp))
        stmts = [f"{tag}_count +:= 1", f'print (("{tag}"{shows}, newline))']
        for j in range(ncalls):
            ws = [f"q{i} := {a68(p.t, writes[j][i])}" for i, p in enumerate(cbp) if p.how == "name"]
            if ws: stmts.append(f"IF {tag}_count = {j + 1} THEN {'; '.join(ws)} FI")
        if cret:
            if ncalls == 0: yv = "SKIP"
            else:
                yv = a68(cret, rets[ncalls - 1])
                for j in range(ncalls - 2, -1, -1): yv = f"({tag}_count = {j + 1} | {a68(cret, rets[j])} | {yv})"
            stmts.append(yv)
        rtext = "(" + ", ".join(f"{m} q{i}" for i, m in enumerate(pmodes)) + ") " if pmodes else ""
        routine = f"{rtext}{rmode}: BEGIN {'; '.join(stmts)} END"
        xs = [str(r.randint(-50, 50)) for _ in range(extra)]
        if how == "declared": self.decl.append(f"  PROC {tag}_r = {routine};"); given = f"{tag}_r"
        elif how == "variable": self.decl.append(f"  {cbmode} {tag}_v := {routine};"); given = f"{tag}_v"
        else: given = routine
        call = f"{sym} ({', '.join(xs + [given])})"
        cargs = ", ".join([f"(int64_t)({x})" for x in xs] + [f"{tag}_d"])
        label = f'"{sym} "'
        if ret is None:
            self.main.append(f"  {call}; print (({label}, newline));")
            self.drv.append(f"  {sym}({cargs}); fputs({label}, stdout); putchar('\\n');")
        else:
            y = self.fresh("y")
            self.main.append(f"  {ret.mode} {y} = {call}; print (({label}, {shown(ret, y)}, newline));")
            self.drv.append(f"  {ret.c} {y} = {sym}({cargs}); fputs({label}, stdout); {c_shown(ret, y)} putchar('\\n');")

    def long_rows(self):
        """(X100) in every program, without a draw: a row of long doubles handed to a function that reads its bytes, as a value
        (a trim of it) and behind a name, so that the pass over a row that is lent is in every program (a long double
        is one scalar of fifteen: the rows that are drawn have it in one program of ten)"""
        t = SCALAR["REAL80"]; seed = self.seed; n = 2 + seed % 4; lo = (1, 0, -2)[seed % 3]; v = "lr"; sym = f"{self.name}_fx"
        xs = [(seed * 37 + k * 101) % 16001 - 8000 for k in range(n)]
        at0, at1 = "a0[(ptrdiff_t)k * d0]", "a1[(ptrdiff_t)k * d1]"
        proto = f"int64_t {sym}(const long double *a0, size_t n0, ptrdiff_t d0, long double *a1, size_t n1, ptrdiff_t d1)"
        self.lib.append(proto + " {\n  uint64_t s = 17;\n"
                        f"  for (size_t k = 0; k < n0; k++) {{ s = s * 31 + {mix(t, at0)}; s = s * 31 + bytes_of(&{at0}, 16); }}\n"
                        f"  for (size_t k = 0; k < n1; k++) {{ s = s * 31 + {mix(t, at1)}; s = s * 31 + bytes_of(&{at1}, 16); {at1} = {updated(t, at1)}; }}\n"
                        "  return (int64_t)(s >> 1);\n}\n")
        self.drv_decl.insert(0, f"extern {proto};")
        self.decl.append(f'  PROC ([] REAL80, REF [] REAL80) INT {sym} = NEST C "{sym}";')
        self.decl.append(f"  [{lo} : {lo + n - 1}] REAL80 {v};")
        self.drv_decl.append(f"  long double {v}[{n}]; long double {v}c[{n}];")
        for k in range(n):
            self.decl.append(f"  {v}[{lo + k}] := {a68(t, xs[k])};"); self.drv_decl.append(f"  {v}[{k}] = {c(t, xs[k])};")
        shows = ', " ", '.join(shown(t, f"{v}[{lo + k}]") for k in range(n))
        self.main.append(f'  INT {v}y = {sym} ({v}[{lo + 1} : {lo + n - 1}], {v}); print (("{sym} ", whole ({v}y, 0), " ", {shows}, newline));')
        self.drv.append(f"  for (int k = 0; k < {n - 1}; k++) {v}c[k] = {v}[k + 1]; cl_longs({v}c, {n - 1}, 1); cl_longs({v}, {n}, 1);")
        self.drv.append(f'  int64_t {v}y = {sym}({v}c, {n - 1}, 1, {v}, {n}, 1); fputs("{sym} ", stdout); show_wide((__int128){v}y);')
        for k in range(n): self.drv.append(f"  putchar(' '); {c_shown(t, f'{v}[{k}]')}")
        self.drv.append("  putchar('\\n');")
        self.shapes["long row"] = self.shapes.get("long row", 0) + 1; self.shapes["long rows"] = self.shapes.get("long rows", 0) + 1

    def texts(self):
        # (F6b) two futures that allocate, created before the program's calls and awaited behind them: with more than one worker
        # the pool's threads exist and their collections come while the first thread is inside the functions.  A wrong sum
        # is a line the C driver does not write.
        beside = ["  PURE PROC ffi_beside = (INT n) INT:",
                  '    BEGIN INT s := 0; FOR i TO n DO [] INT r = (i, i + 1, i + 2); STRING t := "abcdefgh"; t +:= "ijkl"; HEAP INT h := i; s +:= r[2] - i + UPB t + h - i OD; s END;',
                  f"  FUT INT ffi_busy = ASYNC (ffi_beside ({BESIDE}));", f"  FUT INT ffi_busy_too = ASYNC (ffi_beside ({BESIDE} + 1));"]
        behind = [f'  IF AWAIT ffi_busy + AWAIT ffi_busy_too /= 13 * (2 * {BESIDE} + 1) THEN print (("the futures beside the calls are wrong", newline)) FI;']
        # (F6b-2) the programs of odd seeds make their calls in a constituent of a parallel clause beside one that ends at once:
        # the functions marked BLOCKING are called on a helper thread there (the reference interpreter starts them on one)
        calls = self.main if self.seed % 2 == 0 else ["  PAR (BEGIN"] + ["    " + l for l in self.main] + ["         SKIP", "       END,", "       SKIP);"]
        prog = f'PR link "{self.name}" PR\nBEGIN\n' + "\n".join(self.modes + self.decl + beside + calls + behind) + "\n  SKIP\nEND\n"
        types = "".join(self.types)
        # (X100) the driver's ways to clear the bytes that are no value: in a copy it hands over, and where a thing it lends lies
        clear = "#include <string.h>\nstruct ld16 { long double v; };\n" \
                "static void cl_long(long double *p) { if (p) memset((char *)p + 10, 0, 6); }\n" \
                "static void cl_longs(long double *p, size_t n, ptrdiff_t d) { for (size_t k = 0; k < n; k++) cl_long(&p[(ptrdiff_t)k * d]); }\n"
        for t in self.structs:
            low = t.mode.lower()
            clear += f"static void cl_{low}({t.c} *p) {{ if (p) {{ {runs(t)} }} }}\n"
        driver = HEAD + types + SHOWERS + clear + "\n".join(d for d in self.drv_decl if d.startswith("extern")) + "\n" + "\n".join(self.drv_funcs) + "\nint main(void) {\n" + \
                 "\n".join(d for d in self.drv_decl if not d.startswith("extern")) + "\n" + "\n".join(self.drv) + "\n  return 0;\n}\n"
        # (X100) what the functions that read bytes need: the sum of bytes, and whether a pointer leads into an object of this library
        own = "static uint64_t bytes_of(const void *p, size_t n) { const unsigned char *b = p; uint64_t s = 7; for (size_t k = 0; k < n; k++) s = s * 131 + b[k]; return s; }\n" + \
              "static int own(const void *p) { const char *c = p; (void)c; return " + \
              (" || ".join(f"(c >= (const char *)&{o} && c < (const char *)(&{o} + 1))" for o, _ in self.objects) or "0") + "; }\n"
        return prog, HEAD + types + "".join(self.lib_objects) + own + "".join(self.lib), driver

def emit(seed, d):
    p = Program(seed); prog, lib, driver = p.texts()
    open(os.path.join(d, p.name + ".a68"), "w").write(prog); open(os.path.join(d, p.name + ".c"), "w").write(lib)
    open(os.path.join(d, p.name + "_driver.c"), "w").write(driver)
    return p.name

BESIDE = 1500   # the turns of a future beside the calls (three blocks a turn: a collection each under the stress mode)
ENGINES = [("e1", "pa68run", [], {}), ("e2", "pa68crun", [], {}), ("e3", "pa68nrun", [], {}), ("e4", "pa68jrun", [], {}),
           ("e1opt", "pa68run", ["--opt"], {}), ("e2opt", "pa68crun", ["--opt"], {}), ("e3opt", "pa68nrun", ["--opt"], {}),
           ("e3gc", "pa68nrun", [], {"PA68_GC": "stress"}),
           ("e3w", "pa68nrun", [], {"PA68_WORKERS": "4", "PA68_GC": "stress"}), ("e3wopt", "pa68nrun", ["--opt"], {"PA68_WORKERS": "4", "PA68_GC": "stress"})]

def one(a, seed):
    d = tempfile.mkdtemp(prefix=f"ffigen{seed}.", dir=a.out)
    name = emit(seed, d); src = os.path.join(d, name)
    cc = subprocess.run(["cc", "-std=gnu11", "-O1", "-w", "-shared", "-fPIC", src + ".c", "-o", os.path.join(d, f"lib{name}.so")], capture_output=True, text=True)
    if cc.returncode == 0:
        cc = subprocess.run(["cc", "-std=gnu11", "-O1", "-w", src + "_driver.c", src + ".c", "-o", src + "_driver"], capture_output=True, text=True)
        if cc.returncode != 0 and limited.tool_crashed(cc.stderr):   # (the C compiler on itself: once more)
            limited.flake(f"ffi-gen seed {seed}, the C driver", cc.stderr)
            cc = subprocess.run(["cc", "-std=gnu11", "-O1", "-w", src + "_driver.c", src + ".c", "-o", src + "_driver"], capture_output=True, text=True)
    if cc.returncode != 0: return seed, [f"the C texts do not compile: {cc.stderr.strip().splitlines()[0][:160] if cc.stderr.strip() else '?'}"], d
    want = subprocess.run([src + "_driver"], capture_output=True, text=True, timeout=60)
    if want.returncode != 0: return seed, [f"the C driver ended with status {want.returncode}"], d
    bad = []
    for label, tool, more, env in ENGINES:
        if a.engines and label not in a.engines: continue
        def once():
            tmp = tempfile.mkdtemp(prefix="run.", dir=d)
            r = run_limited([os.path.join(a.build, tool), "--standard", "rt/prelude/standard.a68", "-L", d] + more + [src + ".a68"], a.timeout,
                            env=dict(os.environ, TMPDIR=tmp, **env))
            shutil.rmtree(tmp, ignore_errors=True)
            return r
        p = once()
        if p.returncode != 0 and limited.tool_crashed(p.stderr, p.returncode):   # (the tool on itself, not the program: once more)
            limited.flake(f"ffi-gen seed {seed}, {label}", p.stderr); p = once()
        if p.returncode != 0: bad.append(f"{label}: status {p.returncode}: {(p.stderr.strip().splitlines() or ['?'])[0][:200]}")
        elif p.stdout != want.stdout:
            lines = list(zip(p.stdout.splitlines(), want.stdout.splitlines()))
            first = next((f"{g!r} for {w!r}" for g, w in lines if g != w), "the number of lines")
            bad.append(f"{label}: prints {first[:200]}")
    if not bad and not a.keep: shutil.rmtree(d, ignore_errors=True)
    return seed, bad, d

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", help="the directory of the engines"); ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--count", type=int, default=1); ap.add_argument("--out", default=None); ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=120, help="seconds for one engine on one program (seconds are enough; a defect may make a C function loop over what is no count)")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--engines", default="", help="a list of the engines' labels in the place of all")
    ap.add_argument("--emit", default=None, help="write the texts of the seed into this directory and run nothing")
    a = ap.parse_args()
    if a.emit:
        os.makedirs(a.emit, exist_ok=True); print(emit(a.seed, a.emit)); return
    a.engines = [e for e in a.engines.split(",") if e]
    own = a.out is None
    a.out = a.out or tempfile.mkdtemp(prefix="pa68ffigen.")
    os.makedirs(a.out, exist_ok=True)
    failed = 0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for seed, bad, d in ex.map(lambda s: one(a, s), range(a.seed, a.seed + a.count)):
            if bad:
                failed += 1
                print(f"FFI-GEN FAIL seed {seed} (kept in {d})\n" + "\n".join("   " + b for b in bad[:6]))
    if own and not failed: shutil.rmtree(a.out, ignore_errors=True)
    limited.report_flakes()
    print(f"ffi-gen: {a.count} programs from seed {a.seed}, {failed} with a disagreement")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
