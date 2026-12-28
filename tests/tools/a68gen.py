#!/usr/bin/env python3
"""a68gen.py: a grammar-based generator of ALGOL 68 programs for differential testing (WP V, plan/v_design.md).

Every program it writes is well-formed, deterministic and terminates: the generator keeps a symbol table so every
applied identifier is declared with the right mode, bounds every loop, guards every division and index, and keeps
integers below 2^31 and reals far from the exceptional values, so the program fails on no oracle and its output must
be the same everywhere. The language is the Report's (UPPER stropping, no extensions): declarations of integers,
booleans, characters, strings, reals, rows, structures, unions and procedures (recursive, with reference and routine
parameters), the choice clauses in both forms, conformity clauses, loops, nested serial clauses, and the standard
prelude's whole, fixed, REPR, ABS, ENTIER, ROUND, SIGN, ODD, UPB, LWB, and BYTES values through bytes pack, their
comparisons, ELEM and the widening to the row (never past the packed text: the oracles print a null character
differently). Output goes through one procedure, show, declared per profile:
  report  print and newline (Algol 68 Genie, PA/68)              pa68  report plus LONG INT, BITS, the elementary functions and
  ga68    puts (GNU Algol 68 has no Report transput), no reals         deterministic bodies (DPAR FOR, DPAR, ASYNC) whose free
          (its REAL is binary32)                                       variables, rows and structures are captured by value
  vec     programs whose DPAR FOR bodies a graphics processor may run (vecgen.py; the judge is vecfuzz-check.py)
Usage: a68gen.py --seed N [--profile report|ga68|pa68|vec] [--size N] > program.a68
One statement per line and SKIP as the last unit of every serial clause, so that a reducer may drop any line."""
import argparse, random, re, sys

INT, BOOL, CHAR, STRING, REAL, LONGINT, BITS = "INT", "BOOL", "CHAR", "STRING", "REAL", "LONG INT", "BITS"
SCALARS = [INT, BOOL, CHAR, STRING, REAL]
STRUCTS = {"PAIR": [("x", INT), ("y", INT)], "NAMED": [("name", STRING), ("value", INT)]}
MATRIX = ("MATRIX", 2, 3)   # [1 : 2, 1 : 3] INT
# (X187) reals at the ends of ROUND and ENTIER: ties, near-ties, the greatest reals below an integer; results of 2^52 are
# taken MOD 1009.  Algol 68 Genie rounds +-0.49999999999999994 to +-1 (half added, then the floor): the pa68 profile only,
# where they are a third of the ends (the stage-0 reference interpreter rounded the negative one to -1 before X187)
REAL_ENDS = ["2.5", "(-2.5)", "0.5", "(-0.5)", "1.4999999999999998", "(-1.4999999999999998)", "0.9999999999999999",
             "(-0.9999999999999999)", "2.4999999999999996", "(-3.5000000000000004)", "4503599627370495.5", "(-4503599627370495.5)"]
PA68_REAL_ENDS = ["0.49999999999999994", "(-0.49999999999999994)"]
UNION_ALTS = [INT, BOOL, STRING]   # MODE CHOICE = UNION (INT, BOOL, STRING), with VOID where the profile has it (union_alts)

class Decl:
    def __init__(self, name, mode, var=False, extra=None):
        self.name, self.mode, self.var, self.extra = name, mode, var, extra   # extra: row length, proc signature

class Gen:
    def __init__(self, seed, profile, size):
        self.r = random.Random(seed); self.profile = profile; self.size = size
        self.reals = profile != "ga68"; self.wide = profile == "pa68"; self.bytes = profile != "ga68"
        self.scopes = [[]]; self.counter = 0; self.lines = []; self.indent = 1; self.no_calls = False

    # ---- helpers ----
    def fresh(self, prefix):
        self.counter += 1; return "%s%d" % (prefix, self.counter)
    def emit(self, text): self.lines.append("  " * self.indent + text)
    def pick(self, seq): return self.r.choice(seq)
    def chance(self, p): return self.r.random() < p
    def visible(self, pred):
        return [d for scope in self.scopes for d in scope if pred(d)]
    def declare(self, d): self.scopes[-1].append(d); return d

    # ---- expressions: each yields text of the given mode, never failing at run time ----
    def expr(self, mode, depth=0):
        if mode == INT: return self.int_expr(depth)
        if mode == BOOL: return self.bool_expr(depth)
        if mode == CHAR: return self.char_expr(depth)
        if mode == STRING: return self.string_expr(depth)
        if mode == REAL: return self.real_expr(depth)
        if mode == LONGINT: return self.longint_expr(depth)
        if mode == BITS: return self.bits_expr(depth)
        raise ValueError(mode)

    def ident(self, mode):
        """an applied identifier of the mode (a variable dereferences), or None"""
        ds = self.visible(lambda d: d.mode == mode and d.extra is None)
        return self.pick(ds).name if ds else None

    def leaf_int(self):
        name = self.ident(INT)
        if name and self.chance(0.6): return name
        v = self.r.randint(0, 99)
        # one denotation in seven with zeros before it (no further draw: the programs of a seed keep their shape).  The C
        # backend wrote the digits into its text as they stood, where a numeral that begins with 0 is an octal one
        return "0" * (v % 3 + 1) + str(v) if v % 7 == 3 else str(v)

    def int_expr(self, depth):
        if depth >= 3 or self.chance(0.25): return self.leaf_int()
        d = depth + 1
        k = self.r.randint(0, 32 if self.wide else 30)   # (the other profiles keep their programs)
        if k <= 2:
            # at the last level the left operand is generated locally (no further draw: the programs of a seed keep their
            # shape): the formula has an environ of its own, which ends behind it (RR 5.4.2.2)
            return ("((LOC INT := %s) + %s)" if d == 3 else "(%s + %s)") % (self.int_expr(d), self.int_expr(d))
        if k == 3: return "(%s - %s)" % (self.int_expr(d), self.int_expr(d))
        if k == 4: return "((%s MOD 10007 - 5000) * (%s MOD 10007 - 5000))" % (self.int_expr(d), self.int_expr(d))   # a product of two values below 5001 in magnitude: every integer stays below 2^31
        if k == 5:
            a, b = self.int_expr(d), self.int_expr(d)
            return "(%s = 0 | 0 | %s OVER %s)" % (b, a, b)
        if k == 6:
            a, b = self.int_expr(d), self.int_expr(d)
            return "(%s = 0 | 0 | %s MOD %s)" % (b, a, b)
        if k == 7: return "((%s MOD 100) ** (%s MOD 4))" % (self.int_expr(d), self.int_expr(d))
        if k == 8: return "ABS %s" % self.char_expr(d)
        if k == 9: return "ABS %s" % self.bool_expr(d)
        if k == 10: return "SIGN %s" % self.int_expr(d)
        if k == 11:   # (X73) at the second level through a field of a field of an element of a row value
            return ("- x OF p OF crates[1 + ABS %s MOD 3]" if d == 2 else "- %s") % self.leaf_int()
        if k == 12: return "(%s | %s | %s)" % (self.bool_expr(d), self.int_expr(d), self.int_expr(d))
        if k == 13: return "CASE 1 + (%s MOD 3) IN %s, %s OUT %s ESAC" % (self.int_expr(d), self.int_expr(d), self.int_expr(d), self.int_expr(d))
        if k == 14:
            rows = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROW")
            if rows:
                row = self.pick(rows)
                return "%s[1 + (%s MOD %d)]" % (row.name, self.int_expr(d), row.mode[1])
        if k == 15:
            ss = self.visible(lambda dd: dd.mode in STRUCTS and dd.extra is None)
            if ss:
                s = self.pick(ss); fields = [f for f, m in STRUCTS[s.mode] if m == INT]
                return "%s OF %s" % (self.pick(fields), s.name)
        if k == 16: return "UPB %s" % self.string_expr(d)
        if k == 17 and self.reals:
            op, x = self.pick(["ENTIER", "ROUND"]), self.real_expr(d)
            if len(self.lines) % (3 if self.profile == "pa68" else 7) == 1:   # (X187) a real at an end, chosen by the lines written so far: no further draw
                ends = (PA68_REAL_ENDS * 6 if self.profile == "pa68" else []) + REAL_ENDS   # (the near-ties half of them)
                end = ends[(len(self.lines) // 7 + self.counter) % len(ends)]
                return ("(%s %s MOD 1009)" if "4503599627370495" in end else "%s %s") % (op, end)
            return "%s %s" % (op, x)
        if k == 18 and not self.no_calls:
            procs = self.visible(lambda dd: dd.extra is not None and dd.extra[1] == INT)
            if procs: return self.call(self.pick(procs), d)
        if k == 19:
            us = self.visible(lambda dd: dd.mode == "CHOICE")
            if us:
                u = self.pick(us)
                if not self.has_void(): return "CASE %s IN (INT ci): ci, (BOOL cb): ABS cb, (STRING cs): UPB cs ESAC" % u.name
                # (the test for VOID first or last: an engine once kept its truth value where the frame's head is)
                if self.chance(0.5): return "CASE %s IN (VOID): 7, (INT ci): ci, (BOOL cb): ABS cb, (STRING cs): UPB cs ESAC" % u.name
                return "CASE %s IN (INT ci): ci, (BOOL cb): ABS cb, (STRING cs): UPB cs, (VOID): 7 ESAC" % u.name
        if k == 20:
            v = self.fresh("t")
            return "BEGIN INT %s = %s; %s + %s END" % (v, self.int_expr(d), v, self.int_expr(d))
        if k == 22:
            ms = self.visible(lambda dd: dd.mode == MATRIX)
            if ms: return "%s[1 + (%s MOD 2), 1 + (%s MOD 3)]" % (self.pick(ms).name, self.int_expr(d), self.int_expr(d))
        if k == 23:
            ms = self.visible(lambda dd: dd.mode == MATRIX)
            if ms: return "(%s UPB %s)" % (self.pick([1, 2]), self.pick(ms).name)   # parenthesised: a monadic operator in front binds tighter
        if k == 24:
            rs = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROWS")
            if rs:
                r = self.pick(rs); return "UPB %s[1 + (%s MOD %d)]" % (r.name, self.int_expr(d), r.mode[1])
        if k == 25:
            ls = self.visible(lambda dd: dd.mode == "LIST")
            if ls: return "sum (%s)" % self.pick(ls).name
        if k == 26:
            pps = self.visible(lambda dd: dd.mode == "PROCINT")
            if pps and not self.no_calls: return self.pick(pps).name   # deprocedured
        if k == 27:
            ps = self.visible(lambda dd: dd.mode == "PAIR" and dd.extra is None)
            if len(ps) >= 1:
                a, b = self.pick(ps).name, self.pick(ps).name
                return self.pick(["NORM (%s PLUSP %s)" % (a, b), "x OF (%s MAXP %s)" % (a, b), "NORM %s" % a])
        if k == 28:
            rows = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROW")
            if rows: return "rowsum (%s)" % self.pick(rows).name
        if k == 29:
            rp = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROWP")
            if rp:
                r = self.pick(rp); return "%s OF %s[1 + (%s MOD %d)]" % (self.pick(["x", "y"]), r.name, self.int_expr(d), r.mode[1])
        if k == 30:
            rows = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROW")
            if rows:
                row = self.pick(rows); return "rowsum (%s[2 : %d])" % (row.name, row.mode[1]) if row.mode[1] >= 2 else "rowsum (%s)" % row.name
        if k == 21 and self.wide:   # (X181) at the greatest or the least INT as well, chosen by the line (no further draw)
            e, end = self.longint_expr(d), len(self.lines) % 3
            if end == 1: return "(SHORTEN (%s MOD LENG 1000000 + LENG (max int - 999999)) - (max int - 999999))" % e
            if end == 2: return "(SHORTEN (%s MOD LENG 1000000 - LENG max int - LONG 1) + max int + 1)" % e
            return "SHORTEN (%s MOD LENG 1000000)" % e
        if k == 31 and not self.no_calls:   # a C function through a formal hole (WP F): never where only deterministic routines may be called
            if self.chance(0.5): return "c_labs (%s)" % self.int_expr(d)
            return "LENG c_abs (SHORTEN (%s MOD 100000))" % self.int_expr(d)
        if k == 32 and not self.no_calls:   # a structure whose eightbytes are of two classes as the result of a routine (X53)
            v = self.fresh("t")
            if self.chance(0.5):
                return "BEGIN MIXED %s = mixed_of (%s); ENTIER (LENG a OF %s * 8.0) + ENTIER LENG b OF %s + LENG n OF %s END" % (v, self.int_expr(d), v, v, v)
            return "BEGIN DEXIM %s = dexim_of (%s); LENG m OF %s + LENG n OF %s + ENTIER (LENG a OF %s * 4.0) END" % (v, self.int_expr(d), v, v, v)
        return self.leaf_int()

    def bool_expr(self, depth):
        if depth >= 3 or self.chance(0.2):
            name = self.ident(BOOL)
            return name if name and self.chance(0.6) else self.pick(["TRUE", "FALSE"])
        d = depth + 1
        k = self.r.randint(0, 10)
        if k <= 2: return "(%s %s %s)" % (self.int_expr(d), self.pick(["<", "<=", "=", "/=", ">=", ">"]), self.int_expr(d))
        if k == 10 and self.bytes:   # two packed texts compare as their rows do (RR 10.2.3.9.a)
            return "(%s %s %s)" % (self.packed(d), self.pick(["<", "<=", "=", "/=", ">=", ">"]), self.packed(d))
        if k == 3: return "(%s %s %s)" % (self.string_expr(d), self.pick(["<", "=", "/=", ">"]), self.string_expr(d))
        if k == 4: return "(%s %s %s)" % (self.char_expr(d), self.pick(["<", "=", "/="]), self.char_expr(d))
        if k == 5: return "NOT %s" % self.bool_expr(d)
        if k == 6: return "(%s %s %s)" % (self.bool_expr(d), self.pick(["AND", "OR"]), self.bool_expr(d))
        if k == 7: return "ODD %s" % self.int_expr(d)
        if k == 8 and self.reals: return "(%s %s %s)" % (self.real_expr(d), self.pick(["<", ">", "<="]), self.real_expr(d))
        if k == 9: return "(%s = %s)" % (self.bool_expr(d), self.bool_expr(d))
        return "TRUE"

    def char_expr(self, depth):
        if depth >= 3 or self.chance(0.3):
            name = self.ident(CHAR)
            return name if name and self.chance(0.6) else '"%s"' % self.pick("abcdefxyzABC0123 +-*")
        d = depth + 1
        k = self.r.randint(0, 4)
        if k == 0: return "REPR (33 + (%s MOD 94))" % self.int_expr(d)   # printable, never the quote's neighbours' control codes
        if k == 4 and self.bytes:   # a character of a packed text (RR 10.2.3.9.b), inside the text
            return "BEGIN STRING es = %s; INT en = (UPB es > 32 | 32 | UPB es); (en > 0 | (1 + (%s MOD en)) ELEM bytes pack (es[1 : en]) | \"?\") END" % (self.string_expr(d), self.int_expr(d))
        if k == 1:
            s = self.string_expr(d)
            return "BEGIN STRING cs = %s; (UPB cs > 0 | cs[1 + (%s MOD UPB cs)] | \"?\") END" % (s, self.int_expr(d))
        if k == 2: return "(%s | %s | %s)" % (self.bool_expr(d), self.char_expr(d), self.char_expr(d))
        return '"%s"' % self.pick("abcxyz")

    def packed(self, depth):
        """a BYTES value: at most bytes width (32 on every oracle) characters of a string, packed"""
        return "BEGIN STRING ps = %s; bytes pack ((UPB ps > 32 | ps[1 : 32] | ps)) END" % self.string_expr(depth)

    def string_expr(self, depth):
        if depth >= 3 or self.chance(0.25):
            name = self.ident(STRING)
            if name and self.chance(0.6): return name
            return '"%s"' % "".join(self.pick("abcdefgh xyz") for _ in range(self.pick([0, 2, 3, 4, 5, 6])))   # never one character: that is a CHAR denotation
        d = depth + 1
        k = self.r.randint(0, 12)
        if k <= 1: return "(%s + %s)" % (self.string_expr(d), self.string_expr(d))
        if k == 12 and self.bytes:   # through BYTES and back: the widening yields the row, cut to the packed text
            return "BEGIN STRING bs = %s; INT bn = (UPB bs > 32 | 32 | UPB bs); BYTES bb = bytes pack (bs[1 : bn]); STRING wide = bb; wide[1 : bn] END" % self.string_expr(d)
        if k == 2: return "(%s + %s)" % (self.char_expr(d), self.string_expr(d))
        if k == 3: return "(%s + %s)" % (self.string_expr(d), self.char_expr(d))
        if k == 4: return "whole (%s, %s)" % (self.int_expr(d), self.pick(["0", "0", "0", "8", "-8"]))
        if k == 5:
            s = self.string_expr(d)
            return "BEGIN STRING ss = %s; (UPB ss > 1 | ss[2 : UPB ss] | ss) END" % s
        if k == 6: return "(%s | %s | %s)" % (self.bool_expr(d), self.string_expr(d), self.string_expr(d))
        if k == 7:
            ss = self.visible(lambda dd: dd.mode == "NAMED" and dd.extra is None)
            if ss: return "name OF %s" % self.pick(ss).name
        if k == 8 and not self.no_calls:
            procs = self.visible(lambda dd: dd.extra is not None and dd.extra[1] == STRING)
            if procs: return self.call(self.pick(procs), d)
        if k == 9: return "((%s MOD 4) * %s)" % (self.int_expr(d), self.char_expr(d))
        if k == 10:
            rs = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROWS")
            if rs:
                r = self.pick(rs); return "%s[1 + (%s MOD %d)]" % (r.name, self.int_expr(d), r.mode[1])
        if k == 11:   # trimmers: from, up to, and revised lower bound
            s = self.string_expr(d); c = self.r.randint(0, 2)
            if c == 0: return "BEGIN STRING tr = %s; (UPB tr > 2 | tr[2 : ] | tr) END" % s
            if c == 1: return "BEGIN STRING tr = %s; (UPB tr > 2 | tr[ : 2] | tr) END" % s
            return "BEGIN STRING tr = %s; (UPB tr > 2 | tr[2 : UPB tr AT 1] | tr) END" % s
        return '"st"'

    def real_expr(self, depth):
        if depth >= 3 or self.chance(0.3):
            name = self.ident(REAL)
            if name and self.chance(0.6): return name
            return self.pick(["0.5", "2.25", "-1.5", "3.0", "0.125", "10.0", "7.75"])
        d = depth + 1
        k = self.r.randint(0, 13 if self.wide else 12)
        if k <= 1: return "clamp (%s + %s)" % (self.real_expr(d), self.real_expr(d))
        if k == 2: return "clamp (%s - %s)" % (self.real_expr(d), self.real_expr(d))
        if k == 3: return "clamp (%s * %s)" % (self.real_expr(d), self.real_expr(d))
        if k == 4:
            n, m = self.real_expr(d), self.real_expr(d)
            return "BEGIN REAL dv = %s; (ABS dv < 0.001 | 0.0 | clamp (%s / dv)) END" % (m, n)
        if k == 5: return "(%s / 8.0)" % self.int_expr(d)
        if k == 6: return "ABS %s" % self.real_expr(d)
        if k == 7: return "(%s | %s | %s)" % (self.bool_expr(d), self.real_expr(d), self.real_expr(d))
        if k == 8: return "clamp (%s + %s)" % (self.int_expr(d), self.real_expr(d))   # the integer operand widened
        if k == 9 and self.wide: return "%s (%s)" % (self.pick(["sin", "cos", "arctan"]), self.real_expr(d))
        if k == 10: return "(%s | %s | %s)" % (self.bool_expr(d), self.int_expr(d), self.real_expr(d))   # balanced by widening the integer
        if k == 11:
            x, y = self.real_expr(d), self.real_expr(d)
            if self.profile == "pa68" and len(self.lines) % 2 == 1:   # (X212) SIGN of a SHORT REAL, which the native engine got wrong
                return "clamp (SIGN SHORTEN %s * %s)" % (x, y)
            return "clamp (SIGN %s * %s)" % (x, y)
        if k == 12:
            zs = self.visible(lambda dd: dd.mode == "COMPL")
            if zs:
                a, b = self.pick(zs).name, self.pick(zs).name
                return "clamp (%s)" % self.pick(["RE (%s + %s)" % (a, b), "IM (%s - %s)" % (a, b), "RE (%s * %s)" % (a, b), "IM %s" % a, "ABS %s" % a])
        if k == 13 and not self.no_calls: return "%s (%s)" % (self.pick(["c_floor", "c_fabs"]), self.real_expr(d))   # C functions (WP F)
        return "1.5"

    def longint_expr(self, depth):
        d = depth + 1
        if depth >= 2 or self.chance(0.4): return "LENG %s" % self.int_expr(d)
        k = self.r.randint(0, 2)
        if k == 0: return "(%s * %s)" % (self.longint_expr(d), self.longint_expr(d))
        if k == 1: return "(%s + %s)" % (self.longint_expr(d), self.longint_expr(d))
        return "(%s - LENG 1)" % self.longint_expr(d)

    def bits_expr(self, depth):
        d = depth + 1
        if depth >= 2 or self.chance(0.4): return "BIN (ABS %s)" % self.int_expr(d)
        k = self.r.randint(0, 3)
        if k == 0: return "(%s AND %s)" % (self.bits_expr(d), self.bits_expr(d))
        if k == 1: return "(%s OR %s)" % (self.bits_expr(d), self.bits_expr(d))
        if k == 2: return "(%s SHL %d)" % (self.bits_expr(d), self.r.randint(0, 7))
        return "(%s SHR %d)" % (self.bits_expr(d), self.r.randint(0, 7))

    def call(self, proc, depth):
        params, result = proc.extra
        args = []
        for pm in params:
            if pm == "REF INT":
                vs = self.visible(lambda dd: dd.mode == INT and dd.var)
                args.append(self.pick(vs).name if vs else None)
            elif pm == "PROC":
                fs = self.visible(lambda dd: dd.extra is not None and dd.extra[0] == [INT] and dd.extra[1] == INT and dd.name != proc.name)
                args.append(self.pick(fs).name if fs else None)
            elif pm == INT: args.append("(%s MOD 8)" % self.int_expr(depth))   # recursion depth stays small
            else: args.append(self.expr(pm, depth))
        if any(a is None for a in args): return self.leaf_int() if result == INT else ('"c"' if result == STRING else "TRUE")
        return "%s (%s)" % (proc.name, ", ".join(args))

    def bounded(self, mode, e):
        """the value an assignation stores: integers wrapped into [-1000001, 1000001], reals clamped to 1.0e6"""
        if mode == INT: return "wrap (%s)" % e
        if mode == REAL: return "clamp (%s)" % e
        if mode == LONGINT: return "(%s MOD LENG 1000000007)" % e
        if mode == STRING: return "trim (%s)" % e   # strings stored stay short: a doubling in a loop would grow without bound
        return e

    # ---- showing values: one procedure, declared per profile ----
    def show(self, mode, e):
        if mode == INT: return "show (whole (%s, 0))" % e
        if mode == BOOL: return "show ((%s | \"T\" | \"F\"))" % e
        if mode == CHAR: return "show (%s)" % e
        if mode == STRING: return "show (%s)" % e
        if mode == REAL: return "show (fixed (%s, 0, 6))" % e
        if mode == LONGINT: return "show (whole (%s, 0))" % e
        if mode == BITS: return "show (whole (ABS %s, 0))" % e
        raise ValueError(mode)

    def unwritten(self):
        """(X259) storage that the program reads before it has written to it (the pa68 profile: the zero pattern of the mode is
        PA/68's rule, the Report and Algol 68 Genie leave the value undefined): a clause that declares it, reads it as one
        value and shows what it read.  The shapes in turn from what is written so far; no draw, and no line of its own"""
        if self.profile != "pa68" or len(self.lines) % 5 != 2: return ""
        n = 1 + self.counter % 4; turn = (len(self.lines) + self.counter) % 8
        return " " + [
            'BEGIN [1 : %d] CHAR ux; show ("[" + ux + "]") END;' % n,
            'BEGIN REF [] CHAR ux = HEAP [1 : %d] CHAR; INT uk := 0; show (((ux = %d * " ") | "blank " | "other ") + (char_in_string (" ", uk, ux) | whole (uk, 0) | "none")) END;' % (n, n),
            'BEGIN [1 : 2] BYTES ux; [] CHAR uy = ux[2]; show ("<" + uy + ">" + whole (UPB uy, 0)) END;',
            'BEGIN LONG BITS ux; [] BOOL uy = ux; INT us := 0; FOR uq TO UPB uy DO (uy[uq] | us +:= 1) OD; show (whole (1000 * us + UPB uy, 0)) END;',
            'BEGIN PROC up = STRING: BEGIN [1 : %d] CHAR ux; STRING us = ux; FOR uq TO %d DO ux[uq] := "x" OD; us END; show (up + "," + up) END;' % (n, n),
            'BEGIN [1 : 2] STRUCT (CHAR a, [1 : %d] CHAR t, INT k) ux; show ("(" + t OF ux[2] + a OF ux[1] + whole (k OF ux[2], 0) + ")") END;' % n,
            'BEGIN [1 : %d] CHAR ux; PROC (REF CHAR, INT) INT uc = NEST C "wcsnlen"; show (whole (uc (ux[1], %d), 0)) END;' % (n, n),
            'BEGIN [] STRING us = DPAR FOR uq TO 3 DO ([1 : %d] CHAR ux; ux + whole (uq, 0)) OD; show (us[2] + ";") END;' % n][turn]

    def afresh(self):
        """(X259) a variable declared without a value whose declaration is elaborated several times: it starts afresh each time (the
        profiles pa68 and ga68: GNU Algol 68 clears it too; Algol 68 Genie refuses to read it).  Read, updated or assigned in one
        branch only, in loops, in a routine called in a loop, behind a jump back; in the enquiry of a loop and in the body of a
        parallel loop (pa68).  The shapes in turn, no draw, no line of its own"""
        if self.profile == "report" or len(self.lines) % 5 != 4: return ""
        n = 2 + self.counter % 3; forms = [
            'BEGIN INT ut := 0; FOR ui TO %d DO INT us; FOR uk TO ui DO us +:= uk OD; ut := ut * 10 + us OD; show (whole (ut, 0)) END;' % n,
            'BEGIN INT ut := 0; FOR ui TO 4 DO BOOL ub; IF ui = %d THEN ub := TRUE FI; IF ub THEN ut +:= 1 FI OD; show (whole (ut, 0)) END;' % n,
            'BEGIN STRING ut := ""; FOR ui TO 3 DO STRING us; IF ui = %d THEN us := "a" + whole (ui, 0) FI; ut := ut + "[" + us + "]" OD; show (ut) END;' % (n - 1),
            'BEGIN PROC uf = (INT ua) INT: BEGIN INT ur; ur +:= ua; ur END; INT ut := 0; FOR ui TO %d DO ut := ut * 10 + uf (ui) OD; show (whole (ut, 0)) END;' % n,
            'BEGIN INT ut := 0; FOR ui TO 3 DO FLEX [1 : 3] INT uq; IF ui = %d THEN uq := (ui, 7) FI; [] INT uv = uq; ut := ut * 10 + UPB uv OD; show (whole (ut, 0)) END;' % (n - 1),
            'BEGIN INT ut := 0, ui := 0; ul: BEGIN INT uw; uw +:= ui + 1; ut := ut * 10 + uw END; ui +:= 1; IF ui < %d THEN GOTO ul FI; show (whole (ut, 0)) END;' % n]
        if self.profile == "pa68": forms += [   # (GNU Algol 68 clears no variable of a WHILE part a second time)
            'BEGIN INT ut := 0, ui := 0; WHILE INT uw; uw +:= 1; ui +:= uw; ui < %d DO ut +:= ui OD; show (whole (ut, 0)) END;' % (n + 2),
            'BEGIN [] INT ur = DPAR FOR ui TO 9 DO BEGIN INT us; us +:= ui; us END OD; INT ut := 0; FOR ui TO 9 DO ut := ut * 10 + ur[ui] OD; show (whole (ut, 0)) END;',
            'BEGIN [] INT ur = DPAR FOR ui TO 9 DO BEGIN INT us; IF ui MOD %d = 1 THEN us := ui FI; us END OD; INT ut := 0; FOR ui TO 9 DO ut := ut * 10 + ur[ui] OD; show (whole (ut, 0)) END;' % n]
        return " " + forms[(len(self.lines) + self.counter) % len(forms)]

    # ---- declarations ----
    def declaration(self):
        k = self.r.randint(0, 22)
        if k <= 3:
            mode = self.pick([INT, INT, BOOL, CHAR, STRING] + ([REAL] if self.reals else []) + ([LONGINT, BITS] if self.wide else []))
            name = self.fresh("v" if self.chance(0.7) else "c"); var = name[0] == "v"
            self.emit("%s %s %s %s;" % (mode, name, ":=" if var else "=", self.bounded(mode, self.expr(mode))))
            self.declare(Decl(name, mode, var))
        elif k == 4:
            n = self.r.randint(2, 5); name = self.fresh("a")
            # (X171) behind the row two maps that give it back as it was: the control added and taken off, lane by lane
            self.emit("[1 : %d] INT %s := (%s); FOR %sq TO %d DO %s[%sq] := %s[%sq] + %sq OD; FOR %sq TO %d DO %s[%sq] := %s[%sq] - %sq OD;"
                      % (n, name, ", ".join(self.int_expr(1) for _ in range(n)), name, n, name, name, name, name, name, name, n, name, name, name, name, name))
            self.declare(Decl(name, ("ROW", n), True))
        elif k == 5:
            s = self.pick(list(STRUCTS)); name = self.fresh("p")
            self.emit("%s %s := (%s);" % (s, name, ", ".join(self.expr(m, 1) for f, m in STRUCTS[s])))
            self.declare(Decl(name, s, True))
        elif k == 6:
            name = self.fresh("u"); mode = self.pick(self.union_alts())
            self.emit("CHOICE %s := %s;" % (name, self.union_value(mode)))
            self.declare(Decl(name, "CHOICE", True))
        elif k == 7:   # a recursive function of one integer
            name = self.fresh("f"); self.scopes.append([Decl("n", INT)]); self.no_calls = True
            self.declare_in_outer(Decl(name, "PROC", False, ([INT], INT)))
            body = "IF n <= 0 THEN %s ELSE wrap (%s + %s (n - 1)) FI" % (self.int_expr(1), self.int_expr(1), name)
            self.scopes.pop(); self.no_calls = False
            self.emit("PROC %s = (INT n) INT: %s;" % (name, body))
        elif k == 8:   # a procedure writing through a reference parameter
            name = self.fresh("g"); self.scopes.append([Decl("r", INT, True), Decl("k", INT)]); self.no_calls = True
            self.declare_in_outer(Decl(name, "PROC", False, (["REF INT", INT], "VOID")))
            body = "(r := wrap (%s); SKIP)" % self.int_expr(1)
            self.scopes.pop(); self.no_calls = False
            self.emit("PROC %s = (REF INT r, INT k) VOID: %s;" % (name, body))
        elif k == 9:   # a higher-order procedure
            name = self.fresh("h"); self.scopes.append([Decl("n", INT)]); self.no_calls = True
            self.declare_in_outer(Decl(name, "PROC", False, (["PROC", INT], INT)))
            body = "wrap (p (n MOD 8) + %s)" % self.int_expr(1)
            self.scopes.pop(); self.no_calls = False
            self.emit("PROC %s = (PROC (INT) INT p, INT n) INT: %s;" % (name, body))
        elif k == 10:   # a string function
            name = self.fresh("s"); self.scopes.append([Decl("t", STRING), Decl("k", INT)]); self.no_calls = True
            self.declare_in_outer(Decl(name, "PROC", False, ([STRING, INT], STRING)))
            body = self.string_expr(1)
            self.scopes.pop(); self.no_calls = False
            self.emit("PROC %s = (STRING t, INT k) STRING: %s;" % (name, body))
        elif k == 11:
            vs = self.visible(lambda dd: dd.mode == INT and dd.var)
            if vs:
                name = self.fresh("rf")
                self.emit("REF INT %s = %s;" % (name, self.pick(vs).name))
                self.declare(Decl(name, INT, True))
            else: self.declaration()
        elif k == 12:
            name = self.fresh("pv")
            fs = self.visible(lambda dd: dd.extra is not None and dd.extra[0] == [INT] and dd.extra[1] == INT)
            if fs:
                f = self.pick(fs).name
                # (X211) on the same line a procedure variable without its declarer, whose source is a routine text (RR
                #  4.4.1.f), assigned to the one before it: the values stay, no further draw is taken, and the number of
                #  lines (on which later choices depend) is that of before
                self.emit("PROC (INT) INT %s := %s; PROC %st := (INT a) INT: %s (a); %s := %st;" % (name, f, name, f, name, name))
                self.declare(Decl(name, "PROC", True, ([INT], INT)))
            else: self.declaration()
        elif k == 13:
            name = self.fresh("fl")
            self.emit("FLEX [1 : 0] INT %s := (%s, %s);" % (name, self.int_expr(1), self.int_expr(1)))
            self.declare(Decl(name, "FLEX", True))
            # beside it a flexible row of pairs, without an element at first: its elements keep the bounds of the declarer
            # (the ghost element, RR 2.1.3.4.c).  It is used where the row above is (no further draw)
            self.emit("FLEX [1 : 0] [1 : 2] INT %sp;" % name)
        elif k == 14:   # a matrix with static bounds
            name = self.fresh("m")
            rows = ", ".join("(%s)" % ", ".join(self.int_expr(1) for _ in range(3)) for _ in range(2))
            self.emit("[1 : 2, 1 : 3] INT %s := (%s);" % (name, rows))
            self.declare(Decl(name, MATRIX, True))
        elif k == 15:   # a row of strings
            n = self.r.randint(2, 4); name = self.fresh("rs")
            self.emit("[1 : %d] STRING %s := (%s);" % (n, name, ", ".join(self.string_expr(1) for _ in range(n))))
            self.declare(Decl(name, ("ROWS", n), True))
        elif k == 16:   # a heap name; in the pa68 profile every other one a VEC name (X156: decided by the name's number, no draw)
            name = self.fresh("hp")
            gen = "VEC" if self.profile == "pa68" and self.counter % 2 == 0 else "HEAP"
            self.emit("REF INT %s = %s INT := %s;" % (name, gen, self.bounded(INT, self.int_expr(1))))
            self.declare(Decl(name, INT, True))
        elif k == 18:   # a list on the heap
            name = self.fresh("ls")
            self.emit("REF NODE %s = list (%s MOD 6);" % (name, self.int_expr(1))); self.declare(Decl(name, "LIST"))
        elif k == 19:   # a parameterless procedure over the variables in scope, deprocedured where it is applied
            name = self.fresh("pp"); self.no_calls = True
            body = self.int_expr(1); self.no_calls = False
            self.emit("PROC %s = INT: wrap (%s);" % (name, body)); self.declare(Decl(name, "PROCINT"))
        elif k == 20 and self.reals:
            name = self.fresh("z")
            self.emit("COMPL %s := %s I %s;" % (name, self.real_expr(1), self.real_expr(1))); self.declare(Decl(name, "COMPL", True))
        elif k == 22:   # a routine made by a routine: it needs nothing of its maker and is called when that has returned (RR 5.4.1.2)
            maker, made, spare = self.fresh("mk"), self.fresh("md"), self.fresh("z")
            self.scopes.append([Decl("a", INT)]); self.no_calls = True
            body = "wrap (a + %s)" % self.int_expr(1)
            self.scopes.pop(); self.no_calls = False
            # (X137) not in the GNU profile: GNU Algol 68 makes the routine text a nested function behind a trampoline on
            #  its maker's stack and calls it after other calls have written over that stack (its executables died by a
            #  signal in 37 of the 300 programs of a nightly, each with such a maker).  The made routine is declared
            #  directly there, with the same draws, so that the other profiles keep their programs
            argument = self.int_expr(1)
            if self.profile == "ga68":
                self.emit("PROC (INT) INT %s = (INT a) INT: %s;" % (made, body))
            else:
                self.emit("PROC %s = (INT %s) PROC (INT) INT: (INT a) INT: %s;" % (maker, spare, body))
                self.emit("PROC (INT) INT %s = %s (%s);" % (made, maker, argument))
            self.declare(Decl(made, "PROC", False, ([INT], INT)))
        elif k == 21:
            n = self.r.randint(2, 3); name = self.fresh("ps")
            self.emit("[1 : %d] PAIR %s := (%s);" % (n, name, ", ".join("(%s, %s)" % (self.int_expr(1), self.int_expr(1)) for _ in range(n))))
            self.declare(Decl(name, ("ROWP", n), True))
        else:   # a real or a boolean through a cast, an identity relation as a boolean
            vs = self.visible(lambda dd: dd.mode == INT and dd.var)
            name = self.fresh("c")
            if vs and self.chance(0.5):
                a, b = self.pick(vs).name, self.pick(vs).name
                self.emit("BOOL %s = %s %s %s;" % (name, a, self.pick(["IS", "ISNT"]), b)); self.declare(Decl(name, BOOL))
            elif self.reals:
                self.emit("REAL %s = REAL (%s);" % (name, self.int_expr(1))); self.declare(Decl(name, REAL))
            else:
                self.emit("INT %s = INT (%s);" % (name, self.int_expr(1))); self.declare(Decl(name, INT))

    def declare_in_outer(self, d): self.scopes[-2].append(d)

    # the union has VOID among its modes except for GNU Algol 68: programs compiled by it end with a fault on such a union
    # (4 of 40 generated programs, 2026-11-13; plan/scratch/mc/ga68_void_crash.a68 outside the repository has one)
    def has_void(self): return self.profile != "ga68"
    def union_alts(self): return UNION_ALTS + (["VOID"] if self.has_void() else [])
    def union_value(self, mode):
        if mode == "VOID": return "EMPTY"
        if mode == STRING:
            name = self.ident(STRING)
            return name if name else '"united"'
        return self.expr(mode, 1)

    # ---- statements ----
    def row_variables(self): return self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROW" and dd.var)
    def names(self, text, d): return re.search(r"\b%s\b" % re.escape(d.name), text) is not None
    def lent_use(self, body, idx):
        """the body of a DPAR FOR with a subscripted element of a row variable that it does not name otherwise: it is
        lent that row (X82).  No draw: the newest such row, the subscript from the control identifier."""
        for row in reversed(self.row_variables()):
            if not self.names(body, row): return "(%s) + %s[1 + (%s MOD %d)]" % (body, row.name, idx, row.mode[1])
        return body
    def reader_text(self, v):
        """(X83) a pure routine that only reads its row in place, declared where a parallel loop stands; reader_call
        gives it a row variable behind the loop (the row is lent to the call).  No draw."""
        return "PURE PROC rd%s = ([] INT r, INT k) INT: r[LWB r + k MOD (UPB r - LWB r + 1)] + UPB r; " % v if self.row_variables() else ""
    def reader_call(self, v, n):
        rows = self.row_variables()
        return "; " + self.show(INT, "rd%s (%s, %d)" % (v, rows[-1].name, n)) if rows else ""
    def named_text(self, v, n):
        """(X84) two pure routines declared where a deterministic clause stands and called in its bodies: a body holds them
        as values, and the optimiser knows which routines they are.  They read a constant of the program, so that
        the frame they were made over must be found from wherever they are put in place.  No draw."""
        return ("PURE PROC nm%s = (INT x) INT: (x MOD 1009) * 3 + %d + outerbound; "
                "PURE PROC nq%s = (INT x) INT: (x MOD 1013) * 5 - outerbound; " % (v, n, v))
    def mapper_text(self, v):
        """(X84) a routine that hands the routine it is given on to the body of a loop; mapper_call gives it the routines of
        named_text behind the loop: one of them from a routine declared there and from nowhere else (with the
        optimiser the copy for it is made for a call from a frame further in: a call from the block would
        make it first, the outer routine being rebuilt first), the other from the block.  No draw."""
        # (X90) ap calls the routine it is given in a loop and outside it and is too long to stand in place: a copy for a simple
        # routine, with the routine in place in the loop and, where it is light, outside it; gv is short and gives it
        # on to both (put in place it keeps what it was given, and the calls it brings are calls of the copies); ns
        # has a slot (not light), nr a row of its own (not simple: no copy where it is only called)
        return ("PURE PROC mp%s = (INT m, PURE PROC (INT) INT f) [] INT: DPAR FOR q TO m DO f (q) - q OD; "
                "PURE PROC ap%s = (INT m, PURE PROC (INT) INT f) INT: BEGIN INT s := 0; FOR q TO m DO s +:= f (q) + f (q + 1) OD; "
                "s := (s * 3 + f (m)) MOD 10007; s := (s * 5 + f (m + 1) * 7 + m) MOD 10009; s := (s + f (2) * f (3) + f (s MOD 5)) MOD 10037; "
                "(s * 11 + m * 13 + f (1)) MOD 10039 END; "
                "PURE PROC gv%s = (INT m, PURE PROC (INT) INT f) INT: ap%s (m, f) + mp%s (m, f)[1]; "
                "PURE PROC ns%s = (INT x) INT: (x MOD 3 = 1 | x MOD 1019 + 7 | x MOD 1021 * 2); "
                "PURE PROC nr%s = (INT x) INT: BEGIN [1 : 2] INT t; t[1] := x MOD 1031; t[2] := 3; t[1] * t[2] + 1 END; " % (v, v, v, v, v, v, v))
    def mapper_call(self, v, n):
        return ("; PROC cl%s = INT: mp%s (%d, nq%s)[%d] + mp%s (2, nq%s)[1]; " % (v, v, n + 1, v, n + 1, v, v) + self.show(INT, "cl%s" % v)
                + "; " + self.show(INT, "mp%s (%d, nm%s)[%d]" % (v, n + 1, v, n + 1))
                + "; " + self.show(INT, "ap%s (%d, nm%s) + gv%s (%d, nq%s)" % (v, n + 2, v, v, n + 1, v))
                + "; " + self.show(INT, "ap%s (%d, ns%s) + gv%s (%d, nr%s) + ap%s (%d, nr%s)" % (v, n + 1, v, v, n + 2, v, v, n + 1, v)))
    def touch_row(self, n, body):
        """behind a parallel loop: the creator assigns to an element of a row variable before the loop's values are shown
        and its futures awaited (X82: what a body made must hold what the row was).  No draw: a row that the body
        names if there is one, else the newest; the element and the value come from the loop's length."""
        rows = self.row_variables()
        if not rows: return ""
        named = [row for row in rows if self.names(body, row)]
        row = named[-1] if named else rows[-1]
        return "%s[%d] := %d - %s[%d]; " % (row.name, 1 + n % row.mode[1], 100 + n, row.name, 1 + n % row.mode[1])
    # ---- deterministic bodies (profile pa68; Foundation 5.3): DPAR FOR, DPAR and ASYNC over the visible integers ----
    ASYNC_FORMS = ("(%s)", "BEGIN %s END",
        "IF INT %sq = %s; ODD %sq THEN %sq ELSE %sq + 1 FI", "(INT %sq = %s; %sq > 50 | %sq - 50 |: %sq > 25 | %sq - 25 | %sq)", "IF INT %sq = %s; %sq < 30 THEN %sq ELIF %sq < 60 THEN %sq + 2 ELSE %sq + 4 FI",
        "CASE INT %sq = %s; %sq MOD 4 IN %sq, %sq + 1 OUT %sq + 2 ESAC", "(INT %sq = %s; %sq MOD 3 | %sq, %sq - 1 | %sq - 2)",
        "CASE UNION (INT, BOOL) %su = (INT %sq = %s; ODD %sq | %sq | TRUE); %su IN (INT i): i + 1, (BOOL b): 7 ESAC", "(UNION (INT, BOOL) %su = (INT %sq = %s; %sq > 20 | %sq | FALSE); %su | (BOOL b): 9, (INT i): i - 1)")
    ASYNC_ROWS = ("(%s, 7)", "BEGIN 7, %s END", "DPAR (%s, 7)", "DPAR BEGIN 7, %s END", "DPAR FOR i FROM 2 TO 4 DO i + (%s) OD", "IF INT %sq = %s; ODD %sq THEN (%sq, 1) ELSE (2, %sq) FI")
    def async_clause(self, e, v, forms=ASYNC_FORMS):
        """(Foundation 5.8) the clause after ASYNC in every form, over the integer expression e (elaborated once): a closed clause, a choice whose enquiry
        is the future's, for a row a display, a DPAR, a DPAR FOR.  The form is chosen by the number in the name v: nothing is drawn."""
        f = forms[int(re.search(r"\d+", v).group()) // (4 if forms is self.ASYNC_ROWS else 2) % len(forms)]; parts = f.split("%s")
        if len(parts) == 2: return f % e
        at = next(k for k in range(1, len(parts)) if parts[k - 1].endswith("= "))   # (the one place of the expression; every other is the name)
        return "".join(p + ("" if k == len(parts) - 1 else e if k + 1 == at else v) for k, p in enumerate(parts))
    def body_int(self, depth, idx, inside=True):
        """an integer expression that may stand in a deterministic body: no call of a declared routine or operator and
        no transput. The identifiers it applies are captured, variables by value (rule C2), so rows and structures
        are sliced and selected as values, through parentheses and trims too; a body may hold a body. idx is the
        control identifier of the enclosing DPAR FOR, or None. inside: the expression stands in a body (a variable
        of the outside is a value there, and a pure routine text may apply it); outside one it is an ordinary unit."""
        def leaf():
            if idx and self.chance(0.3): return idx
            name = self.ident(INT)
            return name if name and self.chance(0.7) else str(self.r.randint(0, 99))
        if depth >= 3 or self.chance(0.2): return leaf()
        d = depth + 1; k = self.r.randint(0, 19)
        sub = lambda: self.body_int(d, idx, inside)
        rows = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROW")
        if k <= 1: return "(%s + %s)" % (sub(), sub())
        if k == 2:   # (F6a) every second difference through a C function that is pure by the programmer's word (NEST PURE C)
            return ("pure_labs (%s - %s)" if depth % 2 == 0 else "(%s - %s)") % (sub(), sub())
        if k == 3: return "((%s MOD 10007 - 5000) * (%s MOD 10007 - 5000))" % (sub(), sub())
        if k == 4: return "(%s > %s | %s | %s)" % (sub(), sub(), sub(), sub())
        if k == 5 and rows:
            row = self.pick(rows); return "%s[1 + (%s MOD %d)]" % (row.name, sub(), row.mode[1])
        if k == 6 and rows:
            row = self.pick(rows)
            if row.mode[1] >= 2: return "(%s[2 : %d])[1 + (%s MOD %d)]" % (row.name, row.mode[1], sub(), row.mode[1] - 1)
            return "(%s)[1]" % row.name
        if k == 7:
            ss = self.visible(lambda dd: dd.mode == "PAIR" and dd.extra is None)
            if ss: return "%s OF %s" % (self.pick(["x", "y"]), self.pick(ss).name)
        if k == 8:
            ms = self.visible(lambda dd: dd.mode == MATRIX)
            if ms: return "%s[1 + (%s MOD 2), 1 + (%s MOD 3)]" % (self.pick(ms).name, sub(), sub())
        if k == 9:
            rp = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROWP")
            if rp:
                r = self.pick(rp); return "%s OF %s[1 + (%s MOD %d)]" % (self.pick(["x", "y"]), r.name, sub(), r.mode[1])
        if k == 10 and rows: return "UPB %s" % self.pick(rows).name
        if k == 11 and depth == 1:   # (F6a) the hole itself in the body: a routine of the body's own
            v = self.fresh("t")
            return 'BEGIN PURE PROC (INT) INT %sc = NEST PURE C "labs"; INT %s = %sc (%s); %s + %s END' % (v, v, v, sub(), v, sub())
        if k == 11:
            v = self.fresh("t"); return "BEGIN INT %s = %s; %s + %s END" % (v, sub(), v, sub())
        if k == 12 and depth <= 1:   # a body inside the body: it captures the values this one holds
            v, j, n = self.fresh("d"), self.fresh("i"), self.r.randint(1, 4)
            return "BEGIN [] INT %s = DPAR FOR %s TO %d DO %s OD; %s[1 + (%s MOD %d)] END" % (v, j, n, self.body_int(d, j), v, sub(), n)
        if k == 13 and depth <= 1:
            v = self.fresh("f"); return "BEGIN FUT INT %s = ASYNC %s; AWAIT %s END" % (v, self.async_clause(self.body_int(d, idx), v), v)
        if k == 14:   # a generator of a mode declared outside the body: its bounds are elaborated here and are the body's (X27)
            v = self.fresh("w"); mode = self.pick(["OUTERVEC", "OUTERREC"])
            row = v if mode == "OUTERVEC" else "(part OF %s)" % v
            return "BEGIN %s %s; %s[1] := %s; %s[outerbound] := %s; %s[1] + %s[outerbound] + UPB %s END" % (mode, v, row, sub(), row, sub(), row, row, row)
        # routine texts inside the body (X35): what they apply the body holds; a pure one freezes it when it is elaborated
        if k == 15 and inside:   # a pure text over what the body holds (a variable of the outside is a value here), called twice
            p, x = self.fresh("p"), self.fresh("x")
            return "BEGIN %s; %s (%s) + %s (1) END" % (self.pure_text(p, x, "(%s + %s) MOD 10007" % (x, sub())), p, sub(), p)
        if k == 15:   # outside a body a pure text applies values only: one of its block
            t, p, x = self.fresh("t"), self.fresh("p"), self.fresh("x")
            return "BEGIN INT %s = %s; %s; %s (%s) + %s (1) END" % (t, sub(), self.pure_text(p, x, "(%s + %s) MOD 10007" % (x, t)), p, sub(), p)
        if k == 16:   # an unqualified text in the body: it is the body's own
            q, x = self.fresh("q"), self.fresh("x")
            return "BEGIN PROC %s = (INT %s) INT: %s - %s; %s (%s) END" % (q, x, x, sub(), q, sub())
        if k == 17:   # a recursive group over a value of the block; one member goes to a future nobody awaits
            t, a, b, n, lost = self.fresh("t"), self.fresh("ga"), self.fresh("gb"), self.fresh("n"), self.fresh("lost")
            return ("BEGIN INT %s = %s MOD 97; PURE PROC (INT) INT %s = (INT %s) INT: (%s <= 0 | %s | %s (%s - 1) + 1), "
                    "%s = (INT %s) INT: (%s <= 0 | %s + 1 | %s (%s - 2) + 2); FUT INT %s = ASYNC (%s (7)); %s (3 + %s MOD 4) END"
                    % (t, sub(), a, n, n, t, b, n, b, n, n, t, a, n, lost, b, a, t))
        if k == 19:   # a pure text that is never a value (X40): called here and by an unqualified routine beside it
            t, p, x, q, y = self.fresh("t"), self.fresh("p"), self.fresh("x"), self.fresh("q"), self.fresh("y")
            return ("BEGIN INT %s = %s; PURE PROC %s = (INT %s) INT: (%s + %s) MOD 10007; PROC %s = (INT %s) INT: %s (%s) - %s (1); %s (%s) + %s (2) END"
                    % (t, sub(), p, x, x, t, q, y, p, y, p, q, sub(), p))
        if k == 18 and depth <= 1:   # a pure text handed to a future that is awaited, and to one that is left behind
            t, p, x, lost, kept = self.fresh("t"), self.fresh("p"), self.fresh("x"), self.fresh("lost"), self.fresh("kept")
            return ("BEGIN INT %s = %s; PURE PROC %s = (INT %s) INT: %s - %s%s; FUT INT %s = ASYNC (%s (%s (3))); FUT INT %s = ASYNC (%s (%s)); AWAIT %s END"
                    % (t, sub(), p, x, x, t, (" + " + idx if idx else ""), lost, p, p, kept, p, self.body_int(d, idx), kept))
        return leaf()

    @staticmethod
    def pure_text(p, x, body):
        """the declaration of the pure routine p of one INT, by the number in its name in one of four forms (X275): its text as the
        source itself, in parentheses, as the yield of a block, as a part of a choice whose other part is a text too: a text is
        pure in every strong position of a PURE PROC mode (Foundation 6.2)"""
        text = "(INT %s) INT: %s" % (x, body); form = int(re.search(r"\d+", p).group()) % 4
        if form == 0: return "PURE PROC %s = %s" % (p, text)
        return "PURE PROC (INT) INT %s = " % p + ("(%s)", "BEGIN INT %s = 2; %%s END" % (x + "q"), "(outerbound > 0 | %%s | (INT %s) INT: 0)" % x)[form - 1] % text

    def det_statement(self):
        """a deterministic body and the values it yields, on one line"""
        k = self.r.randint(0, 10); v = self.fresh("d")
        if k == 10:    # modes whose bounds declare, loop and hold a routine text, applied in a routine inside another (X42); not for Genie, which faults on them
            b, kk, ss, q, x, c, t = (self.fresh(n) for n in "bksqxct")
            size, inner, twice, first = self.fresh("size"), self.fresh("inner"), self.fresh("twice"), self.fresh("first")
            self.emit(("BEGIN INT %s := 1 + ABS (%s) MOD 4; "
                       "MODE CLAUSEVEC = [1 : (INT %s = %s + 1; INT %s := 0; FOR %s TO %s DO %s +:= %s OD; %s)] INT, TEXTVEC = [1 : (PROC %s = (INT %s) INT: 2 * %s; %s (%s))] INT; "
                       "PROC %s = INT: BEGIN PROC %s = INT: BEGIN CLAUSEVEC %s; TEXTVEC %s; UPB %s + UPB %s END; %s + UPB LOC CLAUSEVEC END; "
                       "INT %s = %s; %s +:= 1; %s; %s END;")
                      % (b, self.body_int(1, None, False), kk, b, ss, q, kk, ss, q, ss, twice, x, x, twice, b,
                         size, inner, c, t, c, t, inner, first, size, b, self.show(INT, first), self.show(INT, size)))
        elif k == 0:
            i, j, n = self.fresh("i"), self.fresh("j"), self.r.randint(1, 6)
            body = "nm%s (nq%s (%s))" % (v, v, self.lent_use(self.body_int(0, i), i))   # (X84) the routines named outside, called in the body: side by side among what the body holds
            self.emit("BEGIN %s%s%s[] INT %s = DPAR FOR %s TO %d DO %s OD; %sFOR %s TO %d DO %s OD%s%s END;"
                      % (self.named_text(v, n), self.mapper_text(v), self.reader_text(v), v, i, n, body, self.touch_row(n, body), j, n, self.show(INT, "%s[%s]" % (v, j)),
                         self.reader_call(v, n), self.mapper_call(v, n)))
        elif k == 1:
            es = [self.body_int(0, None) for _ in range(3)]
            es[0] = "nm%s (nq%s (%s))" % (v, v, es[0])   # (X84) the first unit calls routines named outside
            self.emit("BEGIN %s[] INT %s = DPAR (%s, %s, %s); %s; %s; %s END;" % ((self.named_text(v, 2), v) + tuple(es) + tuple(self.show(INT, "%s[%d]" % (v, q)) for q in (1, 2, 3))))
        elif k == 2 and self.counter % 2 == 1:   # (X225) formal declarers specify deflexed modes (RR 4.6.1.b; Foundation 2.13.1): each pair one mode; by the parity of the names, no draw
            self.emit(("BEGIN PURE PROC (STRING) STRING %stw = (STRING %sx) STRING: %sx + \"!\"; FUT STRING %s = ASYNC (%stw (whole (%s, 0))); "
                       "FUT [] CHAR %sw = %s; PURE PROC ([] CHAR) [] CHAR %sg = %stw; %s END;")
                      % (v, v, v, v, v, self.body_int(0, None), v, v, v, v, self.show(STRING, "%sg (AWAIT %sw)" % (v, v))))
        elif k == 2 and self.counter % 4 == 0:   # (Foundation 5.8) a row: a display, a DPAR, a DPAR FOR, a choice of displays
            self.emit("BEGIN FUT [] INT %s = ASYNC %s; %s END;" % (v, self.async_clause(self.body_int(0, None), v, self.ASYNC_ROWS), self.show(INT, "(AWAIT %s)[1] + (AWAIT %s)[UPB AWAIT %s]" % (v, v, v))))
        elif k == 2:
            self.emit("BEGIN FUT INT %s = ASYNC %s; %s END;" % (v, self.async_clause(self.body_int(0, None), v), self.show(INT, "AWAIT %s" % v)))
        elif k == 3:   # a future leaves the block that creates it: it holds values only (Foundation 2.13.8; X34)
            t = self.fresh("t")
            self.emit("BEGIN FUT INT %s = BEGIN INT %s = %s; ASYNC (%s + %s) END; %s END;" % (v, t, self.body_int(1, None, False), t, self.body_int(1, None), self.show(INT, "AWAIT %s" % v)))
        elif k == 4:   # the yield of a routine, begun when the routine is called and awaited after it has returned
            mk, q = self.fresh("mk"), self.fresh("q")
            self.emit("BEGIN PROC %s = (INT %s) FUT INT: ASYNC (%s + %s); FUT INT %s = %s (%s); %s END;"
                      % (mk, q, q, self.body_int(1, None), v, mk, self.body_int(1, None, False), self.show(INT, "AWAIT %s" % v)))
        elif k == 5:   # the bodies of a DPAR FOR yield futures, which hold the control value
            i, j, n = self.fresh("i"), self.fresh("j"), self.r.randint(1, 4)
            body = self.body_int(1, i); unit = "ASYNC (%s)" % body
            spare = [row for row in reversed(self.row_variables()) if not self.names(body, row)]
            if spare:   # (X82) an element of a row the future does not name, taken by the body itself: the body is lent that row
                t = self.fresh("t"); unit = "(INT %s = %s[1 + (%s MOD %d)]; ASYNC (%s + %s))" % (t, spare[0].name, i, spare[0].mode[1], body, t)
            self.emit("BEGIN %s[] FUT INT %s = DPAR FOR %s TO %d DO %s OD; %sFOR %s TO %d DO %s OD%s END;"
                      % (self.reader_text(v), v, i, n, unit, self.touch_row(n, unit), j, n, self.show(INT, "AWAIT %s[%s]" % (v, j)), self.reader_call(v, n)))
        elif k == 6:   # a pure routine over values of its block (X35): called here, by a future awaited here and by one left behind
            t, p, x, lost = self.fresh("t"), self.fresh("p"), self.fresh("x"), self.fresh("lost")
            self.emit("BEGIN INT %s = %s; PURE PROC %s = (INT %s) INT: (%s + %s) MOD 10007; FUT INT %s = ASYNC (%s (%s (3))); FUT INT %s = ASYNC (%s (%s)); %s; %s END;"
                      % (t, self.body_int(1, None, False), p, x, x, t, lost, p, p, v, p, self.body_int(1, None), self.show(INT, "%s (5)" % p), self.show(INT, "AWAIT %s" % v)))
            # (X275b) standard routines handed to a pure one by their names (Foundation 6.3), from here and from a loop's body; on the line
            # before, because other shapes are chosen by the number of the lines
            f = ("sqrt", "ln", "arctan", "sin")[int(re.search(r"\d+", p).group()) % 4]
            self.lines[-1] += (" BEGIN PURE PROC %ss = (PURE PROC (REAL) REAL f, INT x) INT: ENTIER (f (1 + x MOD 100) * 1000.0); PURE PROC (REAL) REAL %sf = %s; "
                      "[] INT %sr = DPAR FOR q TO 3 DO %ss ((q = 2 | %sf | cos), q) OD; %s; %s END;"
                      % (p, p, f, p, p, p, self.show(INT, "%ss ((outerbound > 1 | exp | %sf), 3)" % (p, p)), self.show(INT, "%sr[1] + %sr[2] + %sr[3]" % (p, p, p))))
        elif k == 7:   # a routine with a recursive group over its parameter; the routine has returned when the future it left runs
            mk, q, a, b, n, lost = self.fresh("mk"), self.fresh("q"), self.fresh("ga"), self.fresh("gb"), self.fresh("n"), self.fresh("lost")
            self.emit(("BEGIN PROC %s = (INT %s) INT: BEGIN PURE PROC (INT) INT %s = (INT %s) INT: (%s <= 0 | %s | %s (%s - 1) + 1), "
                       "%s = (INT %s) INT: (%s <= 0 | %s + 1 | %s (%s - 2) + 2); FUT INT %s = ASYNC (%s (40)); %s (%s MOD 5 + 2) END; %s END;")
                      % (mk, q, a, n, n, q, b, n, b, n, n, q, a, n, lost, a, a, q, self.show(INT, "%s (%s)" % (mk, self.body_int(1, None, False)))))
        elif k == 9:   # a pure routine made a value by a call: an unqualified routine starts a future with it (X40)
            t, p, x, run, g, y = self.fresh("t"), self.fresh("p"), self.fresh("x"), self.fresh("run"), self.fresh("g"), self.fresh("y")
            self.emit("BEGIN INT %s = %s; PURE PROC %s = (INT %s) INT: (%s - %s) MOD 10007; PROC %s = (PURE PROC (INT) INT %s, INT %s) FUT INT: ASYNC (%s (%s) + %s (1)); FUT INT %s = %s (%s, %s); %s; %s END;"
                      % (t, self.body_int(1, None, False), p, x, x, t, run, g, y, g, y, g, v, run, p, self.body_int(1, None, False), self.show(INT, "%s (4)" % p), self.show(INT, "AWAIT %s" % v)))
        else:          # a pure routine over a loop identifier, held by a row and a structure of the iteration
            i, t, p, x, r, n = self.fresh("i"), self.fresh("t"), self.fresh("p"), self.fresh("x"), self.fresh("r"), self.r.randint(1, 3)
            # (X275: the second unit of the display is the routine, or a choice with a text that a balanced operand's kind of position makes pure)
            second = p if int(re.search(r"\d+", p).group()) % 2 == 0 else "(%s MOD 2 = 0 | %s | (INT %s) INT: %s - %s)" % (i, p, x, x, t)
            self.emit("BEGIN INT %s = %s; FOR %s TO %d DO PURE PROC %s = (INT %s) INT: %s * %s + %s; [] PURE PROC (INT) INT %s = (%s, %s); %s OD END;"
                      % (t, self.body_int(1, None, False), i, n, p, x, x, i, t, r, p, second, self.show(INT, "%s[1] (%s) + %s[2] (2)" % (r, i, r))))

    def statement(self, depth):
        if self.wide and self.chance(0.1): self.det_statement(); return
        k = self.r.randint(0, 29)
        d = depth + 1
        if k <= 3:
            vs = self.visible(lambda dd: dd.var and dd.mode in SCALARS + [LONGINT, BITS])
            if vs:
                v = self.pick(vs); self.emit("%s := %s;" % (v.name, self.bounded(v.mode, self.expr(v.mode, 1)))); return
        if k == 4:
            mode = self.pick(SCALARS + ([LONGINT, BITS] if self.wide else [])) if self.reals else self.pick([INT, BOOL, CHAR, STRING])
            self.emit(self.show(mode, self.expr(mode, 1)) + ";" + self.unwritten() + self.afresh()); return
        if k == 5 and depth < 3:
            # what an enquiry declares is seen by every part after it, a later enquiry included (RR 3.4.2.a)
            opened = self.enquiry(); self.emit("IF %s%s THEN" % (opened, self.bool_expr(1))); self.block(d, declarations=bool(opened))
            if self.chance(0.4):
                again = self.enquiry(); self.emit("ELIF %s%s%s THEN" % (again, self.enquired(), self.bool_expr(1))); self.applied(); self.block(d, declarations=bool(again))
                if again: self.scopes.pop()
            if self.chance(0.6): self.emit("ELSE"); self.block(d, declarations=bool(opened))
            if opened: self.scopes.pop()
            self.emit("FI;"); return
        if k == 6 and depth < 3:   # the alternatives are units (RR 9.4.1.c): enclosed clauses here, the out part a serial clause
            opened = self.enquiry(); self.emit("CASE %s1 + (%s MOD 3) IN" % (opened, self.int_expr(1)))
            self.emit("BEGIN"); self.block(d, declarations=bool(opened)); self.emit("END,")
            self.emit("BEGIN"); self.block(d); self.emit("END")
            if self.chance(0.5): self.emit("OUT"); self.block(d, declarations=bool(opened))
            if opened: self.scopes.pop()
            self.emit("ESAC;"); return
        if k == 7 and depth < 3:
            i = self.fresh("i"); lo = self.int_expr(1); span = self.r.randint(0, 5)
            if self.chance(0.5): self.emit("FOR %s FROM %s TO %s + %d DO" % (i, lo, lo, span))
            else: self.emit("FOR %s FROM %s BY -1 TO %s - %d DO" % (i, lo, lo, span))
            self.scopes.append([Decl(i, INT)]); self.block(d, new_scope=False); self.scopes.pop(); self.emit("OD;"); return
        if k == 8 and depth < 3:
            c = self.fresh("w")
            self.emit("BEGIN INT %s := 0;" % c); self.indent += 1
            self.emit("WHILE %s < %d AND %s DO" % (c, self.r.randint(1, 5), self.bool_expr(1))); self.indent += 1
            self.emit("%s +:= 1;" % c); self.indent -= 1
            self.scopes.append([Decl(c, INT)]); self.block(d, new_scope=False); self.scopes.pop()   # the counter is read only inside: the loop ends
            self.emit("OD"); self.indent -= 1; self.emit("END;"); return
        if k == 9 and depth < 3:
            self.emit("BEGIN"); self.block(d, declarations=True); self.emit("END;"); return
        if k == 10:
            rows = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROW")
            if rows:
                row = self.pick(rows); n = row.mode[1]
                c = self.r.randint(0, 3)
                if c == 0: self.emit("%s[1 + (%s MOD %d)] := %s;" % (row.name, self.int_expr(1), n, self.int_expr(1)))
                elif c == 1: self.emit("%s := (%s);" % (row.name, ", ".join(self.int_expr(1) for _ in range(n))))
                elif c == 2:
                    i = self.fresh("i")
                    # (X171) behind it, on its line: the control taken off again, and a cascade (the row stored one element
                    # ahead of the row it reads), which the packed form must take one turn a step
                    cascade = (" BEGIN REF [] INT %sa = %s[2 : %d]; FOR %sm TO %d DO %sa[%sm] := %s[%sm] - 1 OD END;" % (i, row.name, n, i, n - 1, i, i, row.name, i)) if n >= 2 else ""
                    self.emit("FOR %s TO UPB %s DO %s[%s] := wrap (%s[%s] + %s) OD; FOR %sm TO UPB %s DO %s[%sm] := %s[%sm] - %sm OD;%s"
                              % (i, row.name, row.name, i, row.name, i, i, i, row.name, row.name, i, row.name, i, i, cascade))
                else:
                    i = self.fresh("i")
                    self.emit("FOR %s FROM LWB %s TO UPB %s DO show (whole (%s[%s], 0)) OD;" % (i, row.name, row.name, row.name, i))
                return
        if k == 11:
            ss = self.visible(lambda dd: dd.mode in STRUCTS and dd.var)
            if ss:
                s = self.pick(ss); f, m = self.pick(STRUCTS[s.mode])
                if self.chance(0.6): self.emit("%s OF %s := %s;" % (f, s.name, self.expr(m, 1)))
                else: self.emit(self.show(m, "%s OF %s" % (f, s.name)) + ";")
                return
        if k == 12:
            us = self.visible(lambda dd: dd.mode == "CHOICE")
            if us:
                u = self.pick(us)
                if self.chance(0.5): self.emit("%s := %s;" % (u.name, self.union_value(self.pick(self.union_alts())))); return
                self.emit("CASE %s IN" % u.name); self.indent += 1
                void_first = self.has_void() and self.chance(0.5); void_last = self.has_void() and not void_first
                if void_first: self.emit("(VOID): show (\"void\"),")
                self.emit("(INT ci): show (\"int \" + whole (ci, 0)),")
                self.emit("(BOOL cb): show ((cb | \"bool T\" | \"bool F\")),")
                self.emit("(STRING cs): show (\"string \" + cs)" + ("," if void_last else ""))
                if void_last: self.emit("(VOID): show (\"void\")")
                self.indent -= 1; self.emit("ESAC;"); return
        if k == 13:
            gs = self.visible(lambda dd: dd.extra is not None and dd.extra[1] == "VOID")
            vs = self.visible(lambda dd: dd.mode == INT and dd.var)
            if gs and vs:
                g, v = self.pick(gs).name, self.pick(vs).name
                self.emit("%s (%s, %s);" % (g, v, self.int_expr(1)))
                # the same routine once more with a name generated in the call (no further draw): it is local to the environ of
                # the parameters and gone behind the call (RR 5.4.3.2.a); the routine writes through it and nothing keeps it
                self.emit("%s (LOC INT := %s, %s);" % (g, v, v)); return
        if k == 14:
            hs = self.visible(lambda dd: dd.extra is not None and dd.extra[0] == ["PROC", INT])
            if hs: self.emit(self.show(INT, self.call(self.pick(hs), 1)) + ";"); return
        if k == 15:
            fls = self.visible(lambda dd: dd.mode == "FLEX")
            if fls:
                f = self.pick(fls); c = self.r.randint(0, 2)
                n, p = f.name, f.name + "p"   # (the row of pairs declared beside it)
                if c == 0:
                    self.emit("%s := (%s, %s, %s);" % (n, self.int_expr(1), self.int_expr(1), self.int_expr(1)))
                    self.emit("%s := ((%s[1], %s[2]), (%s[2], %s[3]));" % (p, n, n, n, n))
                elif c == 1:
                    self.emit("IF UPB %s > 1 THEN %s := %s[2 : UPB %s] FI;" % (n, n, n, n))
                    self.emit("IF UPB %s > 0 THEN %s := %s[2 : UPB %s] FI;" % (p, p, p, p))   # (to no element in the end: the ghost stays)
                else:
                    self.emit("show (whole (UPB %s, 0) + \":\" + whole ((UPB %s > 0 | %s[UPB %s] | -1), 0));" % (n, n, n, n))
                    self.emit("show (whole (UPB %s, 0) + \":\" + whole ((UPB %s > 0 | %s[UPB %s][2] | -1), 0));" % (p, p, p, p))
                return
        if k == 16:
            # the routine may not be newer than the name (RR 5.2.1.2.b): one declared no deeper than the variable
            pairs = [(pv, f) for i, scope in enumerate(self.scopes) for pv in scope if pv.mode == "PROC" and pv.var
                     for inner in self.scopes[: i + 1] for f in inner
                     if f.extra is not None and f.extra[0] == [INT] and f.extra[1] == INT and not f.var]
            if pairs: pv, f = self.pick(pairs); self.emit("%s := %s;" % (pv.name, f.name)); return
        if k == 17:
            vs = self.visible(lambda dd: dd.mode == STRING and dd.var)
            if vs: self.emit("%s +:= %s;" % (self.pick(vs).name, self.char_expr(1))); return
        if k == 18:   # a bounded backward jump: a counter, a label, the jump while the counter is low
            vs = self.visible(lambda dd: dd.mode == INT and dd.var)
            c = self.fresh("j"); lab = self.fresh("back")
            # (X129) two identities made before the label, an integer and a string, read after the label and in the block of
            # the jump back with values of their classes made behind the reading there: with the optimiser an identity is the
            # value of its declaration, which lives over the loop and in the block of the jump to its end (the review of
            # X129).  Their text is made of what is drawn already, and they are no part of the scopes: the program's other
            # text stays as the seed made it
            ix, sx, base = c + "x", c + "y", len(self.lines) % 89
            self.emit("BEGIN INT %s := 0; INT %s = wrap (%s * 7 + %d); STRING %s = whole (%s + %d, 0) + \"|\";" % (c, ix, c, base, sx, c, base)); self.indent += 1
            self.emit("%s:" % lab)
            self.emit("show (whole (%s, 0) + %s);" % (ix, sx))
            self.scopes.append([Decl(c, INT)]); self.block(d, new_scope=False); self.scopes.pop()
            self.emit("; %s +:= 1; IF %s < %d THEN show (whole (wrap (%s * 3 + %s), 0) + %s + \"/\"); GOTO %s FI" % (c, c, self.r.randint(1, 3), ix, c, sx, lab))
            self.indent -= 1; self.emit("END;")
            # (X129) a jump forward over the one assignation of a variable and one back behind it: the block between lies before
            # the assignation in the text, and with the optimiser the value assigned lives in it (one line: the reducer drops lines)
            g, h, a, m, w, t = c + "g", c + "h", c + "a", lab + "m", lab + "w", lab + "r"
            self.emit(("BEGIN INT %s; STRING %s; INT %s := %d; GOTO %s; %s: %s := wrap (%s * 31 + 17); show (whole (%s, 0) + \"~\"); GOTO %s; "
                       "%s: %s := wrap (%s * 7 + 1); %s := whole (%s, 0) + \"#\"; GOTO %s; %s: show (whole (%s, 0) + \" \" + %s) END;")
                      % (g, h, a, base, m, w, a, a, a, t, m, g, a, h, g, w, t, g, h)); return
        if k == 19:   # a forward jump over statements
            lab = self.fresh("fwd")
            self.emit("IF %s THEN GOTO %s FI;" % (self.bool_expr(1), lab))
            self.statement(d)
            self.emit("%s: SKIP;" % lab); return
        if k == 20:
            vs = self.visible(lambda dd: dd.mode == INT and dd.var)
            if vs:
                v = self.pick(vs); op = self.pick(["+:=", "-:=", "*:="])
                self.emit("%s %s (%s MOD %d);" % (v.name, op, self.int_expr(1), 7 if op == "*:=" else 1000)); self.emit("%s := wrap (%s);" % (v.name, v.name)); return
        if k == 21:
            ms = self.visible(lambda dd: dd.mode == MATRIX)
            if ms:
                m = self.pick(ms); c = self.r.randint(0, 2)
                if c == 0: self.emit("%s[1 + (%s MOD 2), 1 + (%s MOD 3)] := %s;" % (m.name, self.int_expr(1), self.int_expr(1), self.int_expr(1)))
                elif c == 1: self.emit("%s[%d, ] := (%s, %s, %s);" % (m.name, self.r.randint(1, 2), self.int_expr(1), self.int_expr(1), self.int_expr(1)))
                else:
                    i, j = self.fresh("i"), self.fresh("i")
                    self.emit("FOR %s TO 2 DO FOR %s TO 3 DO show (whole (%s[%s, %s], 0)) OD OD;" % (i, j, m.name, i, j))
                return
        if k == 22:
            rs = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROWS")
            if rs:
                r = self.pick(rs)
                if self.chance(0.5): self.emit("%s[1 + (%s MOD %d)] := %s;" % (r.name, self.int_expr(1), r.mode[1], self.bounded(STRING, self.string_expr(1))))
                else:
                    i = self.fresh("i"); self.emit("FOR %s TO UPB %s DO show (%s[%s]) OD;" % (i, r.name, r.name, i))
                return
        if k == 23:
            rows = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROW" and dd.mode[1] >= 3)
            if rows:
                row = self.pick(rows); self.emit("%s[2 : 3] := (%s, %s);" % (row.name, self.int_expr(1), self.int_expr(1))); return
        if k == 24 and depth < 3:   # loop forms: TO n, FOR i WHILE
            i = self.fresh("i")
            if self.chance(0.5): self.emit("TO %d DO" % self.r.randint(1, 4)); self.block(d); self.emit("OD;"); return
            self.emit("FOR %s WHILE %s < %d DO" % (i, i, self.r.randint(1, 5)))
            self.scopes.append([Decl(i, INT)]); self.block(d, new_scope=False); self.scopes.pop(); self.emit("OD;"); return
        if k == 25:
            rows = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROW")
            if rows: self.emit("bump (%s, %s MOD 100);" % (self.pick(rows).name, self.int_expr(1))); return
        if k == 26:
            zs = self.visible(lambda dd: dd.mode == "COMPL")
            if zs:
                z = self.pick(zs)
                if self.chance(0.5): self.emit("%s := %s I %s;" % (z.name, self.real_expr(1), self.real_expr(1)))
                else: self.emit("show (fixed (RE %s, 0, 6) + \" \" + fixed (IM %s, 0, 6));" % (z.name, z.name))
                return
        if k == 27:
            rp = self.visible(lambda dd: isinstance(dd.mode, tuple) and dd.mode[0] == "ROWP")
            if rp:
                r = self.pick(rp)
                if self.chance(0.5): self.emit("%s[1 + (%s MOD %d)] := (%s, %s);" % (r.name, self.int_expr(1), r.mode[1], self.int_expr(1), self.int_expr(1)))
                else: self.emit("x OF %s[1 + (%s MOD %d)] := %s;" % (r.name, self.int_expr(1), r.mode[1], self.int_expr(1)))
                return
        if k == 28 and depth < 3:   # a case chain with OUSE
            self.emit("CASE 1 + (%s MOD 3) IN" % self.int_expr(1)); self.emit("BEGIN"); self.block(d); self.emit("END,"); self.emit("BEGIN"); self.block(d); self.emit("END")
            self.emit("OUSE %s1 + (%s MOD 2) IN" % (self.enquired(), self.int_expr(1))); self.emit("BEGIN"); self.applied(); self.block(d); self.emit("END,"); self.emit("BEGIN"); self.block(d); self.emit("END")
            self.emit("OUT"); self.block(d); self.emit("ESAC;"); return
        if k == 29 and self.reals:
            self.emit("show (fixed (%s, %s, 3));" % (self.real_expr(1), self.pick(["12", "-12", "0"]))); return
        # the default: show something
        mode = self.pick([INT, BOOL, STRING])
        self.emit(self.show(mode, self.expr(mode, 1)) + ";" + self.unwritten() + self.afresh())

    def cargo(self):
        """(X244) united values with a long real among their constituents beside a name, a LONG INT and a COMPL, whose
        storage reaches beyond its ten bytes: routines that ask for the long real under a conformity clause and copy the
        value, whatever it holds (a parameter; a choice; a wider union and back; a field; a loop's value kept).  A C
        compiler has copied such a value through the long real.  The values come from the program's outer integers, the
        shapes in turn from what is declared; no draw"""
        ints = [d.name for d in self.scopes[0] if d.mode == INT and d.extra is None][-5:] + ["17", "(-5)"]
        turn = self.counter % 5
        self.emit("BEGIN"); self.indent += 1   # (a clause of its own: labels may stand before it)
        self.emit("MODE CARGO = UNION (LONG REAL, REF INT, LONG INT, COMPL), FREIGHT = UNION (CARGO, STRING, BOOL);")
        self.emit("LONG REAL weight := LONG 0.0; INT stops := 0; PROC stop = VOID: stops +:= 1;")
        self.emit("PROC loaded = (INT k, n) CARGO: CASE k IN CARGO (LENG REAL (n) / LONG 4.0), CARGO (HEAP INT := n), CARGO (LENG n * LONG 1000000007 * LONG 1000000009) "
                  "OUT COMPL z = n I (n + 1); CARGO (z) ESAC;")
        self.emit("PROC freight = (FREIGHT f) STRING: CASE f IN (LONG REAL r): \"R\" + whole (SHORTEN ENTIER (r * LONG 4.0), 0), (REF INT p): \"N\" + whole (p, 0), "
                  "(LONG INT n): \"I\" + whole (n, 0), (COMPL z): \"C\" + whole (ROUND RE z, 0) + \" \" + whole (ROUND IM z, 0), (STRING s): s, (BOOL b): (b | \"T\" | \"F\") ESAC;")
        self.emit("PROC heavier = (CARGO c) CARGO: (c | (LONG REAL r): CARGO (r * LONG 2.0) | c);")
        self.emit("[1 : 8] CARGO hold, dock; FOR k TO 8 DO hold[k] := dock[k] := loaded (4, 0) OD; STRUCT (INT gate, CARGO goods) van := (0, hold[1]);")
        move = ["BEGIN (c | (LONG REAL r): weight +:= r | SKIP); hold[k] := c; CARGO d := c; stop; dock[k] := d END",
                "BEGIN CARGO d = (k > 4 | heavier (c) | c); CASE d IN (LONG REAL r): weight +:= r OUT SKIP ESAC; CARGO e := d; stop; hold[k] := e; dock[k] := d END",
                "BEGIN FREIGHT f = c; weight +:= (f | (LONG REAL r): r | LONG 0.0); CARGO d = (f | (CARGO u): u | c); (c | (LONG REAL): stop | SKIP); hold[k] := d; dock[k] := c END",
                "BEGIN van := (k, c); CARGO d = goods OF van; IF (d | (LONG REAL): TRUE | FALSE) THEN LONG REAL x = (d | (LONG REAL r): r | LONG 0.0); weight +:= x FI; hold[k] := d; dock[k] := goods OF van END",
                "BEGIN CARGO d := hold[k]; FOR j TO 2 DO (j = 2 | d := heavier (c)) OD; weight +:= (d | (LONG REAL r): r | LONG 0.0); stop; hold[k] := d; dock[9 - k] := d END"]
        self.emit("PROC move = (INT k, CARGO c) VOID: %s;" % move[turn])
        self.emit("PROC moved = (INT k, CARGO c) VOID: %s;" % move[(turn + 1 + self.counter // 5 % 4) % 5])
        for k in range(8):
            self.emit("%s (%d, loaded (%d, %s));" % ("move" if k % 2 == 0 else "moved", k + 1, (k + turn) % 4 + 1, ints[k % len(ints)]))
        self.emit("FOR k TO 8 DO show (freight (hold[k]) + \", \" + freight (dock[k])) OD;")
        self.emit("show (whole (SHORTEN ENTIER (weight * LONG 4.0), 0) + \" \" + whole (stops, 0) + \" \" + freight (goods OF van));")
        self.emit("SKIP"); self.indent -= 1; self.emit("END;")

    def enquired(self):
        """(X220d) what the enquiry of an ELIF or OUSE part declares for the part behind it (RR 3.4.1.b, c, l): UPON at
        another priority with another meaning, NUM as another mode; `applied` applies them.  No draw"""
        return "PRIO UPON = 9; OP UPON = (INT a, b) INT: wrap (a * 10 + b); MODE NUM = INT; "

    def applied(self):
        """(X220d) the declarations of `enquired` applied in the part behind, and again behind the |: of a brief clause"""
        self.emit("show (whole (1 UPON 2 * 3 + NUM (4), 0));")
        self.emit("show (whole ((NUM (1) = 2 | 0 |: PRIO UPON = 5; OP UPON = (INT a, b) INT: wrap (a * 3 - b); MODE NUM = REF INT; TRUE "
                  "| NUM k = LOC INT := 2; 1 UPON 2 * k | 0), 0));")

    def enquiry(self):
        """now and then the declaration of a variable or a row that begins an enquiry; its scope is opened here and
        closed by the caller where the choice clause ends (the parts then declare too: their variables must not lie
        over the enquiry's)"""
        if not self.chance(0.3): return ""
        name = self.fresh("q"); self.scopes.append([])
        if self.chance(0.5):
            text = "INT %s := %s; " % (name, self.int_expr(1)); self.declare(Decl(name, INT, True))
        else:
            n = self.r.randint(2, 4)
            text = "[1 : %d] INT %s := (%s); " % (n, name, ", ".join(self.int_expr(1) for _ in range(n))); self.declare(Decl(name, ("ROW", n), True))
        return text

    def block(self, depth, declarations=False, new_scope=True):
        """a serial clause on its own lines: declarations first, then statements, SKIP last"""
        if new_scope: self.scopes.append([])
        self.indent += 1
        if declarations:
            for _ in range(self.r.randint(1, 3)): self.declaration()
        for _ in range(self.r.randint(1, 3 if depth > 1 else 4)): self.statement(depth)
        self.emit("SKIP")
        self.indent -= 1
        if new_scope: self.scopes.pop()

    def program(self):
        self.emit("PROC show = (STRING s) VOID: %s;" % ("puts (s + REPR 10)" if self.profile == "ga68" else "print ((s, newline))"))
        self.emit("PROC wrap = (INT x) INT: (x MOD 2000003) - 1000001;")
        self.emit("PROC trim = (STRING s) STRING: (UPB s > 40 | s[1 : 40] | s);")
        if self.reals: self.emit("PROC clamp = (REAL x) REAL: (ABS x > 1.0e6 | SIGN x * 1.0e6 | x);")
        self.emit("MODE PAIR = STRUCT (INT x, y), NAMED = STRUCT (STRING name, INT value), CHOICE = UNION (INT, BOOL, STRING%s);" % (", VOID" if self.has_void() else ""))
        self.emit("MODE NODE = STRUCT (INT v, REF NODE next);")
        self.emit("PRIO PLUSP = 6, MAXP = 7;")
        # (X220d) UPON and NUM are declared again in the enquiries of ELIF, OUSE and |: parts (`enquired`), with another priority
        self.emit("PRIO UPON = 1; OP UPON = (INT a, b) INT: wrap (a - b); MODE NUM = BOOL;")
        self.emit("MODE CRATE = STRUCT (PAIR p, INT tag);")
        self.emit("[] CRATE crates = (((3, 4), 5), ((60, 70), 8), ((900, 1000), 11));")
        self.emit("OP PLUSP = (PAIR a, b) PAIR: (wrap (x OF a + x OF b), wrap (y OF a + y OF b));")
        self.emit("OP MAXP = (PAIR a, b) PAIR: (x OF a > x OF b | a | b);")
        self.emit("OP NORM = (PAIR a) INT: wrap (ABS x OF a + ABS y OF a);")
        self.emit("PROC list = (INT n) REF NODE: BEGIN REF NODE h := NIL; FOR k FROM n BY -1 TO 1 DO h := HEAP NODE := (k, h) OD; h END;")
        self.emit("PROC sum = (REF NODE h) INT: BEGIN INT t := 0; REF NODE p := h; WHILE p ISNT REF NODE (NIL) DO t := wrap (t + v OF p); p := next OF p OD; t END;")
        self.emit("PROC rowsum = ([] INT a) INT: BEGIN INT t := 0; FOR k FROM LWB a TO UPB a DO t := wrap (t + a[k]) OD; t END;")
        self.emit("PROC bump = (REF [] INT a, INT k) VOID: FOR i FROM LWB a TO UPB a DO a[i] := wrap (a[i] + k) OD;")
        if self.wide:   # C functions through formal holes (WP F, spec/foreign_interface.md 2.2): called outside deterministic bodies and pure routines only,
            # but for the one that is marked PURE (5.2), which the bodies call
            self.emit('PROC (INT) INT c_labs = NEST C "labs"; PROC (SHORT INT) SHORT INT c_abs = NEST BLOCKING C "abs";')   # (F6b: one that may wait)
            self.emit('PURE PROC (INT) INT pure_labs = NEST PURE C "labs";')
            self.emit('PROC (REAL) REAL c_floor = NEST C "floor", c_fabs = NEST C "fabs";')
        if self.wide:   # routines that yield structures of twelve bytes whose eightbytes are of two classes: a real register and an integer one (X53)
            self.emit("MODE MIXED = STRUCT (SHORT REAL a, b, SHORT INT n), DEXIM = STRUCT (SHORT INT m, n, SHORT REAL a);")
            self.emit("PROC mixed_of = (INT k) MIXED: (SHORTEN (REAL (k MOD 1000) / 8.0), SHORTEN REAL (k MOD 77), SHORTEN (k MOD 1000));")
            self.emit("PROC dexim_of = (INT k) DEXIM: (SHORTEN (k MOD 1000), SHORTEN (k MOD 13), SHORTEN (REAL (k MOD 77) / 4.0));")
        if self.wide:   # modes whose bounds are a value of the program, for generators inside deterministic bodies (X27)
            self.emit("INT outerbound = %d;" % self.r.randint(2, 5))
            self.emit("MODE OUTERVEC = [1 : outerbound] INT, OUTERREC = STRUCT (OUTERVEC part, INT tag);")
        for _ in range(self.r.randint(3, 3 + self.size // 3)): self.declaration()
        for _ in range(self.size): self.statement(0)
        if self.profile == "pa68":   # (X212) SIGN of a SHORT REAL of either sign, at the end, where the outer reals are in scope (no draw)
            xs = [dd.name for dd in self.scopes[0] if dd.mode == REAL and dd.extra is None] + ["(%s / 7)" % dd.name for dd in self.scopes[0] if dd.mode == INT and dd.extra is None]
            for x in xs[:2]:
                self.emit("show (whole (SIGN SHORTEN %s - 2 * SIGN - SHORTEN %s, 0));" % (x, x))
        if self.reals: self.cargo()   # (X244) united values with a long real, copied by routines that ask for it (no draw)
        self.emit("SKIP")
        return "BEGIN\n" + "\n".join(self.lines) + "\nEND\n"

def generate(seed, profile="report", size=12):
    return Gen(seed, profile, size).program()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True); ap.add_argument("--profile", default="report", choices=["report", "ga68", "pa68", "vec"])
    ap.add_argument("--size", type=int, default=12)
    a = ap.parse_args()
    if a.profile == "vec":   # (V7e) a generator of its own: the other profiles draw nothing for it
        import vecgen
        sys.stdout.write(vecgen.generate(a.seed, a.size)); return
    sys.stdout.write(generate(a.seed, a.profile, a.size))

if __name__ == "__main__": main()
