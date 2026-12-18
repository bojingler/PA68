#!/usr/bin/env python3
"""Lifetimes of what modules declare, generated: what may leave an access clause and the range that declares the
module, with a judge of the outcome on every engine (V12, from the generators of the reviews of M2c-2 and M2d-1).

Two sets, each a cross product of what is taken out of an access clause with how it is taken out:
  ranges  a module Lmod declared in a range R (M2d-1, Companion M 3.4 (5)).  What belongs to the invocation (its names,
          routines that apply them, texts that hold them, formats, local names) may not leave the access clause; what
          needs only R (a routine of the module that applies only what R declares, a name of R, a text with an access
          clause of Lmod) gives its value while it stays in R and may not leave R; what needs nothing that ends gives its
          value everywhere.  Ways: declarations, routines, choices, structures, parameters, variables, stores through a
          routine, serial clauses, nested access clauses, loops, other modules, recursion; leaving R by blocks,
          routines, loops, stores, the heap, other modules.
  stack   packet modules invoked on the stack (M2c-2: Rvcount, Rvrow, Rvpure, Rvhook, Rvkeep, written beside every
          program): what belongs to an invocation (names, rows, fields, unions, routines, pure routines, futures,
          formats, rows of names and routines) crossed with twelve ways out; plain values that leave freely; values
          older than the invocation that come by the clause.
Judge (the reviews' rules): a program leak_* ends with status 1 and F-scope on every engine and never writes the line
'bad'; a program plain_* ends with status 0 on every engine, with the reference interpreter's output, in which its
wanted line stands.  No engine may crash, read storage that has ended or print a wrong value.  A program *_in_behind
of the set ranges invokes Lmod before its definition is elaborated (the review of X153, h63; D80): it ends with status
1 and F-undefined-value naming the module on every engine, whatever it takes out, and never writes the line 'bad'.

Usage: mod-life.py --build STAGE0 [--set ranges|stack|all] [--seed N] [--count N] [--engines e2,e3,e3opt,e4] [--jobs N]
                   [--out DIR] [--timeout S] [--list] [--only TEXT,...]
--count 0 takes every program of the set; otherwise COUNT programs chosen by the seed (the programs are the same for
every seed: the seed chooses).  A failure leaves its program, its packet modules and what is wanted in DIR (a temporary
directory unless given, removed when nothing failed).  --list prints the names of the programs a run would take."""
import argparse, os, random, re, shutil, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from limited import run_limited
import limited

threading.stack_size(16 << 20)   # (under a stack limit the system gives every thread the whole limit unless it names a size)
ENGINES = {"e2": ("pa68crun", [], {}), "e3": ("pa68nrun", [], {}), "e2opt": ("pa68crun", ["--opt"], {}), "e3opt": ("pa68nrun", ["--opt"], {}),
           "e4": ("pa68jrun", [], {}), "e1opt": ("pa68run", ["--opt"], {}), "e3stress": ("pa68nrun", [], {"PA68_GC": "stress"})}

# ---------------------------------------------------------------- the first set (the review of M2d-1, its gen_l.py)
MOD = '''MODULE Lmod = DEF
    PUB INT n := 3; PUB INT c = 4;
    PUB [1 : 4] INT cells := (1, 2, 3, 4);
    PUB STRUCT (INT x, y) origin := (7, 8);
    PUB STRING text := "abcdef";
    PUB PROC get = INT: n;
    PUB PROC getc = INT: c;
    PUB PROC viaget = INT: get + 1;
    PUB PROC cell = REF INT: n;
    PUB PROC both = INT: base + n;
    PUB OP GETN = (INT a) INT: a + n;
    PUB PROC of_range = INT: base;
    PUB PROC range_name = REF INT: base;
    PUB PROC maker = PROC INT: (INT: base * 2);
    PUB PROC five = INT: 5;
    PUB REF INT heapcell = HEAP INT := 9;
    SKIP
  FED,
  Other = DEF PUB INT ov := 3 FED'''
HOLDER = "MODE Holder = STRUCT (REF INT r, INT k);"; REC = "MODE Rec = STRUCT (INT k, PROC INT f);"; UN = "MODE Un = UNION (REF INT, BOOL);"
# (name, class, mode outside the clause, the unit that yields it, declarations, how a value v is shown, the line wanted)
WHATS = [
 ("name",        "INV", "REF INT",        "n", "", "", ""),
 ("routine",     "INV", "PROC INT",       "get", "", "", ""),
 ("constrout",   "INV", "PROC INT",       "getc", "", "", ""),
 ("viaroutine",  "INV", "PROC INT",       "viaget", "", "", ""),
 ("both",        "INV", "PROC INT",       "both", "", "", ""),
 ("namer",       "INV", "PROC REF INT",   "cell", "", "", ""),
 ("slice",       "INV", "REF [] INT",     "cells[2 : 3]", "", "", ""),
 ("element",     "INV", "REF INT",        "cells[1]", "", "", ""),
 ("field",       "INV", "REF INT",        "y OF origin", "", "", ""),
 ("strname",     "INV", "REF STRING",     "text", "", "", ""),
 ("holder",      "INV", "Holder",         "Holder (n, 3)", HOLDER, "", ""),
 ("rechold",     "INV", "Rec",            "Rec (1, get)", REC, "", ""),
 ("union",       "INV", "Un",             "Un (n)", UN, "", ""),
 ("text",        "INV", "PROC INT",       "(INT: n + 1)", "", "", ""),
 ("optext",      "INV", "PROC (INT) INT", "((INT a) INT: GETN a)", "", "", ""),
 ("rowprocs",    "INV", "[] PROC INT",    "([1 : 2] PROC INT fs; fs[1] := five; fs[2] := get; fs)", "", "", ""),
 ("format",      "INV", "FORMAT",         "$ n (get) d $", "", "", ""),
 ("localname",   "INV", "REF INT",        "(INT loc := n; loc)", "", "", ""),
 ("localtext",   "INV", "PROC INT",       "(INT loc := 4; PROC q = INT: loc + 1; q)", "", "", ""),
 ("ofrange",     "RANGE", "PROC INT",     "of_range", "", "whole (v, 0)", "6"),
 ("rangenamer",  "RANGE", "PROC REF INT", "range_name", "", "whole (v, 0)", "6"),
 ("rangename",   "RANGE", "REF INT",      "(n +:= 1; base)", "", "whole (v, 0)", "6"),
 ("made",        "RANGE", "PROC INT",     "maker", "", "whole (v, 0)", "12"),
 ("acctext",     "RANGE", "PROC INT",     "(INT: ACCESS Other (ov + base))", "", "whole (v, 0)", "9"),
 ("rangerec",    "RANGE", "Rec",          "Rec (1, of_range)", REC, "whole (f OF v, 0)", "6"),
 ("rangetext",   "RANGE", "PROC INT",     "(INT: base + 10)", "", "whole (v, 0)", "16"),
 ("sharetext",   "INV", "PROC INT",       "(INT: ACCESS Lmod (n + base))", "", "", ""),   # (the access clause inside shares the invocation: the text applies n of it)
 ("five",        "PRIMAL", "PROC INT",    "five", "", "whole (v, 0)", "5"),
 ("int",         "PRIMAL", "INT",         "(n +:= 1; n + base)", "", "whole (v, 0)", "9"),
 ("heap",        "PRIMAL", "REF INT",     "heapcell", "", "whole (v, 0)", "9"),
 ("string",      "PRIMAL", "STRING",      "text", "", "v", "abcdef"),
 ("row",         "PRIMAL", "[] INT",      "cells", "", "whole (v[1] + v[4], 0)", "5"),
 ("primaltext",  "PRIMAL", "PROC (INT) INT", "((INT a) INT: a + 1)", "", "whole (v (41), 0)", "42"),
 ("rowstr",      "PRIMAL", "[] STRING",   "(text, text + \"!\")", "", "v[1] + v[2]", "abcdefabcdef!"),
]
def vir(T): return "FLEX " + T if T.startswith("[]") else T
def act(T): return "FLEX [1 : 0]" + T[2:] if T.startswith("[]") else T
HOOK = "MODULE Hook = DEF PUB INT calls := 0 FED;"
# staying in R: (T, U, D, use) -> program; the use is elaborated in R after base has been changed
def in_decl(T, U, D, use):    return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  {T} v = ACCESS Lmod ({U});\n  base +:= 1;\n  {use}\nEND\n"
def in_routine(T, U, D, use): return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  PROC p = {T}: ACCESS Lmod ({U});\n  {T} v = p;\n  base +:= 1;\n  {use}\nEND\n"
def in_behind(T, U, D, use):  return f"BEGIN {D}\n  INT base := 5;\n  PROC p = {T}: ACCESS Lmod ({U});\n  {T} v = p;\n  base +:= 1;\n  {use};\n  {MOD};\n  SKIP\nEND\n"
def in_cond(T, U, D, use):    return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  PROC p = (BOOL b) {T}: ACCESS Lmod (IF b THEN {U} ELSE {U} FI);\n  {T} v = p (TRUE);\n  base +:= 1;\n  {use}\nEND\n"
def in_case(T, U, D, use):    return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  PROC p = (INT k) {T}: ACCESS Lmod CASE k IN {U}, {U} OUT {U} ESAC;\n  {T} v = p (5);\n  base +:= 1;\n  {use}\nEND\n"
def in_wrapped(T, U, D, use): return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  MODE Wrap = STRUCT ({act(T)} f, INT k);\n  Wrap w = ACCESS Lmod (Wrap ({U}, 1));\n  {T} v = f OF w;\n  base +:= 1;\n  {use}\nEND\n"
def in_param(T, U, D, use):   return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  PROC take = ({T} v) VOID: (base +:= 1; {use});\n  take (ACCESS Lmod ({U}))\nEND\n"
def in_var(T, U, D, use):     return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  {act(T)} hold;\n  hold := ACCESS Lmod ({U});\n  {T} v = hold;\n  base +:= 1;\n  {use}\nEND\n"
def in_store(T, U, D, use):   return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  {act(T)} hold;\n  ACCESS Lmod (hold := {U});\n  {T} v = hold;\n  base +:= 1;\n  {use}\nEND\n"
def in_pstore(T, U, D, use):  return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  {act(T)} hold;\n  PROC store = (REF {vir(T)} where, {T} what) VOID: where := what;\n  ACCESS Lmod (store (hold, {U}));\n  {T} v = hold;\n  base +:= 1;\n  {use}\nEND\n"
def in_serial(T, U, D, use):  return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  PROC p = {T}: (INT z := 0; z +:= 1; ACCESS Lmod (z +:= 1; {U}));\n  {T} v = p;\n  base +:= 1;\n  {use}\nEND\n"
def in_nested(T, U, D, use):  return f"BEGIN {D}\n  INT base := 5;\n  {HOOK}\n  {MOD};\n  PROC p = {T}: ACCESS Lmod (ACCESS Hook (calls +:= 1; {U}));\n  {T} v = p;\n  base +:= 1;\n  {use}\nEND\n"
def in_inner(T, U, D, use):   return f"BEGIN {D}\n  INT base := 5;\n  {HOOK}\n  {MOD};\n  PROC p = {T}: ACCESS Hook (calls +:= 1; ACCESS Lmod ({U}));\n  {T} v = p;\n  base +:= 1;\n  {use}\nEND\n"
def in_two(T, U, D, use):     return f"BEGIN {D}\n  INT base := 5;\n  {HOOK}\n  {MOD};\n  {T} v = ACCESS Hook, Lmod (calls +:= 1; {U});\n  base +:= 1;\n  {use}\nEND\n"
def in_loop(T, U, D, use):    return f"BEGIN {D}\n  INT base := 5;\n  {MOD};\n  {act(T)} hold;\n  FOR i TO 2 DO\n    ACCESS Lmod (IF i = 1 THEN hold := {U} ELSE {T} v = hold; base +:= 1; {use} FI)\n  OD\nEND\n"
def in_outer(T, U, D, use):   return (f"BEGIN {D}\n  MODULE Outer = DEF INT base := 5;\n  {MOD};\n  PUB PROC grab = {T}: ACCESS Lmod ({U}); PUB PROC bumpbase = VOID: base +:= 1; SKIP FED;\n"
                                      f"  ACCESS Outer ({T} v = grab; bumpbase; {use})\nEND\n")
def in_outerv(T, U, D, use):  return (f"BEGIN {D}\n  MODULE Outer = DEF INT base := 5;\n  {MOD};\n  {act(T)} hold; PUB PROC grab = VOID: hold := ACCESS Lmod ({U});\n"
                                      f"  PUB PROC show = VOID: ({T} v = hold; base +:= 1; {use}); SKIP FED;\n  ACCESS Outer (grab; show)\nEND\n")
def in_rec(T, U, D, use):     return (f"BEGIN {D}\n  PROC p = (INT k) VOID:\n    BEGIN INT base := 5;\n  {MOD};\n      PROC q = (INT j) {T}: (j > 0 | q (j - 1) | ACCESS Lmod ({U}));\n"
                                      f"      {T} v = q (k);\n      base +:= 1;\n      (k > 0 | p (k - 1) | {use})\n    END;\n  p (2)\nEND\n")
INS = [("decl", in_decl), ("routine", in_routine), ("behind", in_behind), ("cond", in_cond), ("case", in_case), ("wrapped", in_wrapped), ("param", in_param), ("var", in_var), ("store", in_store),
       ("pstore", in_pstore), ("serial", in_serial), ("nested", in_nested), ("inner", in_inner), ("two", in_two), ("loop", in_loop), ("outer", in_outer), ("outerv", in_outerv), ("rec", in_rec)]
# leaving R as well
def out_block(T, U, D, use):   return f"BEGIN {D}\n  {T} v = BEGIN INT base := 5;\n  {MOD};\n  ACCESS Lmod ({U}) END;\n  {use}\nEND\n"
def out_routine(T, U, D, use): return f"BEGIN {D}\n  PROC p = {T}: BEGIN INT base := 5;\n  {MOD};\n  ACCESS Lmod ({U}) END;\n  {T} v = p;\n  {use}\nEND\n"
def out_loop(T, U, D, use):    return f"BEGIN {D}\n  {act(T)} hold;\n  FOR i TO 1 DO INT base := 5;\n  {MOD};\n  hold := ACCESS Lmod ({U}) OD;\n  {T} v = hold;\n  {use}\nEND\n"
def out_store(T, U, D, use):   return f"BEGIN {D}\n  {act(T)} hold;\n  BEGIN INT base := 5;\n  {MOD};\n  ACCESS Lmod (hold := {U}) END;\n  {T} v = hold;\n  {use}\nEND\n"
def out_heap(T, U, D, use):    return f"BEGIN {D}\n  REF {vir(T)} hc = HEAP {act(T)};\n  BEGIN INT base := 5;\n  {MOD};\n  hc := ACCESS Lmod ({U}) END;\n  {T} v = hc;\n  {use}\nEND\n"
def out_twostep(T, U, D, use): return f"BEGIN {D}\n  {T} v = BEGIN INT base := 5;\n  {MOD};\n  {T} w = ACCESS Lmod ({U}); w END;\n  {use}\nEND\n"
def out_viap(T, U, D, use):    return f"BEGIN {D}\n  {T} v = BEGIN INT base := 5;\n  {MOD};\n  PROC p = {T}: ACCESS Lmod ({U}); p END;\n  {use}\nEND\n"
def out_rec(T, U, D, use):     return f"BEGIN {D}\n  PROC p = (INT k) {T}: BEGIN INT base := 5;\n  {MOD};\n  (k > 0 | p (k - 1) | ACCESS Lmod ({U})) END;\n  {T} v = p (2);\n  {use}\nEND\n"
def out_outer(T, U, D, use):   return (f"BEGIN {D}\n  MODULE Outer = DEF INT base := 5;\n  {MOD};\n  PUB PROC grab = {T}: ACCESS Lmod ({U}); SKIP FED;\n"
                                       f"  {T} v = ACCESS Outer (grab);\n  {use}\nEND\n")
def out_outerv(T, U, D, use):  return (f"BEGIN {D}\n  {act(T)} hold;\n  MODULE Outer = DEF INT base := 5;\n  {MOD};\n  PUB PROC grab = VOID: hold := ACCESS Lmod ({U}); SKIP FED;\n"
                                       f"  ACCESS Outer (grab);\n  {T} v = hold;\n  {use}\nEND\n")
def out_cond(T, U, D, use):    return f"BEGIN {D}\n  {T} v = IF INT base := 5; base > 0 THEN\n  {MOD};\n  ACCESS Lmod ({U}) ELSE SKIP FI;\n  {use}\nEND\n"
def out_param(T, U, D, use):   return f"BEGIN {D}\n  PROC take = ({T} v) VOID: ({use});\n  PROC p = VOID: BEGIN INT base := 5;\n  {MOD};\n  {T} w = ACCESS Lmod ({U}); take (w) END;\n  p\nEND\n"
OUTS = [("block", out_block), ("routine", out_routine), ("loop", out_loop), ("store", out_store), ("heap", out_heap), ("twostep", out_twostep), ("viap", out_viap), ("rec", out_rec),
        ("outer", out_outer), ("outerv", out_outerv), ("cond", out_cond)]
# (out_param hands the value down, not out: it stays inside R while it is used; it belongs to the in-set for RANGE)

# ---------------------------------------------------------------- the second set (the review of M2c-2, its gen_b.py)
# what belongs to an invocation: (name, module list, mode outside the clause, the unit that yields it, declarations the program needs)
LEAKS = [
 ("name",       "Rvcount", "REF INT",              "n", ""),
 ("routine",    "Rvcount", "PROC INT",             "get", ""),
 ("namer",      "Rvcount", "PROC REF INT",         "cell", ""),
 ("slice",      "Rvrow",   "REF [] INT",           "cells[2 : 3]", ""),
 ("element",    "Rvrow",   "REF INT",              "cells[1]", ""),
 ("field",      "Rvrow",   "REF INT",              "y OF origin", ""),
 ("strname",    "Rvrow",   "REF STRING",           "text", ""),
 ("structname", "Rvrow",   "REF STRUCT (INT x, y)", "origin", ""),
 ("holder",     "Rvcount", "Holder",               "Holder (n, 3)", "MODE Holder = STRUCT (REF INT r, INT k);"),
 ("rechold",    "Rvcount", "Rec",                  "Rec (1, get)", "MODE Rec = STRUCT (INT k, PROC INT f);"),
 ("union",      "Rvcount", "Un",                   "Un (n)", "MODE Un = UNION (REF INT, BOOL);"),
 ("uproc",      "Rvpure",  "Up",                   "Up (scaled)", "MODE Up = UNION (PURE PROC (INT) INT, INT);"),
 ("text",       "Rvcount", "PROC INT",             "(INT: n + 1)", ""),
 ("optext",     "Rvrow",   "PROC (INT) INT",       "((INT a) INT: a WITH 1)", ""),
 ("pure",       "Rvpure",  "PURE PROC (INT) INT",  "scaled", ""),
 ("future",     "Rvpure",  "FUT INT",              "(FUT INT ff = ASYNC (scaled (2)); ff)", ""),
 ("format",     "Rvcount", "FORMAT",               "$ n (get) d $", ""),
 ("rowprocs",   "Rvcount", "[] PROC INT",          "([1 : 2] PROC INT fs; fs[1] := get; fs[2] := get; fs)", ""),
 ("rownames",   "Rvcount", "[] REF INT",           "([1 : 2] REF INT rs; rs[1] := n; rs[2] := cell; rs)", ""),
 ("localname",  "Rvcount", "REF INT",              "(INT loc := n; loc)", ""),   # a name of the enclosed clause itself
 ("localtext",  "Rvcount", "PROC INT",             "(INT loc := 4; PROC q = INT: loc + 1; q)", ""),
]
# plain values that leave freely: (name, module, mode, unit, what is printed of a value v)
PLAINS = [
 ("int",    "Rvcount", "INT",                  "(bump; bump; get)", "whole (v, 0)", "2"),
 ("row",    "Rvrow",   "[] INT",               "cells", "whole (v[1] + v[4], 0)", "5"),
 ("trim",   "Rvrow",   "[] INT",               "cells[2 : 3]", "whole (v[1] * 10 + v[2], 0)", "23"),
 ("string", "Rvrow",   "STRING",               "text", "v", "abcdef"),
 ("struct", "Rvrow",   "STRUCT (INT x, y)",    "origin", "whole (x OF v * 10 + y OF v, 0)", "78"),
 ("heap",   "Rvcount", "REF INT",              "(HEAP INT := n + 5)", "whole (v, 0)", "5"),
 ("strrow", "Rvrow",   "[] STRING",            "(text, text + \"!\", \"q\")", "v[1] + v[2] + v[3]", "abcdefabcdef!q"),
 ("primal", "Rvcount", "PROC (INT) INT",       "((INT a) INT: a + 1)", "whole (v (41), 0)", "42"),
 ("bool",   "Rvcount", "BOOL",                 "(bump; n = 1)", "(v | \"T\" | \"F\")", "T"),
 ("real",   "Rvrow",   "REAL",                 "(cells[2] / 4)", "fixed (v, 0, 2)", ".50"),   # (V12: fixed of width 0 writes no digit before the point; the review wanted 0.50)
 ("union",  "Rvrow",   "UNION (INT, STRING)",  "text", "CASE v IN (STRING s): s, (INT i): \"int\" ESAC", "abcdef"),
]
# how it gets out: a function of (mode T, module list M, unit U, declarations D, the action on the value named v) -> program text
def how_routine(T, M, U, D, use):      return f"BEGIN {D}\n  PROC p = {T}: ACCESS {M} ({U});\n  {T} v = p;\n  {use}\nEND\n"
def how_decl(T, M, U, D, use):         return f"BEGIN {D}\n  FOR i TO 1 DO\n    {T} v = ACCESS {M} ({U});\n    {use}\n  OD\nEND\n"
def how_heapcell(T, M, U, D, use):     return f"BEGIN {D}\n  REF {vir(T)} hc = HEAP {act(T)};\n  PROC p = VOID: ACCESS {M} (hc := {U});\n  p;\n  {T} v = hc;\n  {use}\nEND\n"
def how_store(T, M, U, D, use):        return f"BEGIN {D}\n  REF {vir(T)} hc = HEAP {act(T)};\n  PROC store = (REF {vir(T)} where, {T} what) VOID: where := what;\n  PROC p = VOID: ACCESS {M} (store (hc, {U}));\n  p;\n  {T} v = hc;\n  {use}\nEND\n"
def how_cond(T, M, U, D, use):         return f"BEGIN {D}\n  PROC p = (BOOL b) {T}: ACCESS {M} (IF b THEN {U} ELSE {U} FI);\n  {T} v = p (TRUE);\n  {use}\nEND\n"
def how_nested(T, M, U, D, use):       return f"BEGIN {D}\n  PROC p = {T}: ACCESS {M} (ACCESS Rvhook (calls +:= 1; {U}));\n  {T} v = p;\n  {use}\nEND\n"
def how_inner(T, M, U, D, use):        return f"BEGIN {D}\n  PROC p = {T}: ACCESS Rvhook (calls +:= 1; ACCESS {M} ({U}));\n  {T} v = p;\n  {use}\nEND\n"
def how_wrapped(T, M, U, D, use):      return f"BEGIN {D}\n  MODE Wrap = STRUCT ({act(T)} f, INT k);\n  PROC p = Wrap: ACCESS {M} (Wrap ({U}, 1));\n  Wrap w = p;\n  {T} v = f OF w;\n  {use}\nEND\n"
def how_param(T, M, U, D, use):        return f"BEGIN {D}\n  PROC take = ({T} v) VOID: ({use});\n  FOR i TO 1 DO take (ACCESS {M} ({U})) OD\nEND\n"
def how_loopvar(T, M, U, D, use):      return f"BEGIN {D}\n  REF {vir(T)} hc = HEAP {act(T)};\n  FOR i TO 2 DO\n    ACCESS {M} (IF i = 1 THEN hc := {U} ELSE {T} v = hc; {use} FI)\n  OD\nEND\n"
def how_serial(T, M, U, D, use):       return f"BEGIN {D}\n  PROC p = {T}: (INT z := 0; z +:= 1; ACCESS {M} (z +:= 1; {U}));\n  {T} v = p;\n  {use}\nEND\n"
def how_caseout(T, M, U, D, use):      return f"BEGIN {D}\n  PROC p = (INT k) {T}: ACCESS {M} CASE k IN {U}, {U} OUT {U} ESAC;\n  {T} v = p (5);\n  {use}\nEND\n"
HOWS = [("routine", how_routine), ("decl", how_decl), ("heapcell", how_heapcell), ("store", how_store), ("cond", how_cond), ("nested", how_nested), ("inner", how_inner),
        ("wrapped", how_wrapped), ("param", how_param), ("loopvar", how_loopvar), ("serial", how_serial), ("caseout", how_caseout)]

# values that are older than the invocation although they come by the clause: they leave freely too (the third part of the set) (name, module, mode, unit, shown, wanted, declarations)
OLDER = [
 ("outername", "Rvcount", "REF INT",         "(bump; outer)", "whole (v, 0)", "5", "INT outer := 5;"),
 ("outerproc", "Rvcount", "PROC INT",        "(bump; outerp)", "whole (v, 0)", "6", "PROC outerp = INT: 6;"),
 ("heapinmod", "Rvkeep",  "REF INT",         "(keepref := HEAP INT := 3; keepref)", "whole (v, 0)", "3", ""),
 ("modheap",   "Rvkeep",  "REF INT",         "cellh", "whole (v, 0)", "7", ""),
 ("plainproc", "Rvkeep",  "PROC (INT) INT",  "plain", "whole (v (4), 0)", "5", ""),
 ("outerfmt",  "Rvcount", "FORMAT",          "(bump; outerf)", "(printf ((v, 7)); \"fmt\")", "7fmt", "FORMAT outerf = $ d $;"),
 ("nilname",   "Rvcount", "REF INT",         "(bump; NIL)", "(v IS REF INT (NIL) | \"nil\" | \"not\")", "nil", ""),
]

PACKETS = {'Rvcount': 'COMMENT a packet module of the lifetime programs (tests/tools/mod-life.py): a counter whose prelude and postlude speak COMMENT\nMODULE Rvcount =\nDEF\n  PUB INT n := 0;\n  PUB PROC bump = VOID: n +:= 1;\n  PUB PROC get = INT: n;\n  PUB PROC cell = REF INT: n;\n  print (("c+", new_line))\nPOSTLUDE\n  print (("c- ", whole (n, 0), new_line))\nFED\n', 'Rvrow': 'COMMENT a packet module of the lifetime programs (tests/tools/mod-life.py): rows, a string, a structure, a flexible row, operators; the postlude changes them all COMMENT\nMODULE Rvrow =\nDEF\n  PUB [1 : 4] INT cells := (1, 2, 3, 4);\n  PUB STRING text := "abcdef";\n  PUB MODE Pt = STRUCT (INT x, y);\n  PUB Pt origin := (7, 8);\n  PUB FLEX [1 : 0] INT grown;\n  PUB PROC sum = INT: (INT s := 0; FOR i TO UPB cells DO s +:= cells[i] OD; s);\n  PUB PRIO WITH = 5;\n  PUB OP WITH = (INT a, INT b) INT: a * cells[2] + b;\n  PUB OP TOP = (INT a) INT: a + cells[1];\n  print (("r+", new_line))\nPOSTLUDE\n  cells[1] := 99; text := "ZZZZZZ"; x OF origin := -1; grown := (9, 9, 9);\n  print (("r- ", whole (sum, 0), new_line))\nFED\n', 'Rvpure': 'COMMENT a packet module of the lifetime programs (tests/tools/mod-life.py): constants, a row constant, pure routines that call one another, a pure operator, a variable COMMENT\nMODULE Rvpure =\nDEF\n  PUB INT base = 10;\n  PUB [] INT table = (3, 1, 4, 1, 5);\n  PUB PURE PROC scaled = (INT k) INT: k * base;\n  PUB PURE PROC pick = (INT i) INT: table[1 + i MOD 5] + scaled (i);\n  PUB PURE OP SQ = (INT a) INT: a * a + base;\n  PUB INT counter := 0;\n  print (("pu+", new_line))\nPOSTLUDE\n  print (("pu- ", whole (counter, 0), new_line))\nFED\n', 'Rvhook': 'COMMENT a packet module of the lifetime programs (tests/tools/mod-life.py): a routine variable that others call; the postlude says so COMMENT\nMODULE Rvhook =\nDEF\n  PUB PROC VOID hook := VOID: SKIP;\n  PUB INT calls := 0;\n  print (("h+", new_line))\nPOSTLUDE\n  print (("h- ", whole (calls, 0), new_line))\nFED\n', 'Rvkeep': 'COMMENT a packet module of the lifetime programs (tests/tools/mod-life.py): places in which a name or a routine can be kept COMMENT\nMODULE Rvkeep =\nDEF\n  PUB REF INT keepref := NIL;\n  PUB PROC INT keepproc := INT: -1;\n  PUB REF INT cellh = HEAP INT := 7;\n  PUB PROC plain = (INT x) INT: x + 1;\n  PUB PROC show = VOID: print (("kept ", whole (keepproc, 0), new_line));\n  SKIP\nPOSTLUDE\n  print (("k- ", whole (keepproc, 0), new_line))\nFED\n'}

EARLY = "F-undefined-value naming LMOD"   # (X153, D80) what a program *_in_behind of the set ranges is judged by: no line wanted

def programs(which):
    """(name, text, wanted output or None for a leak, set) of every program of the set, in the order of the names"""
    out = []
    if which in ("ranges", "all"):
        progs = []
        for name, cls, T, U, D, show, want in WHATS:
            for hname, how in INS + [("down", out_param)]:
                leak = cls == "INV"
                if hname == "loop" and name.startswith("local"): continue
                use = 'print (("bad", new_line))' if leak else f'print (({show}, new_line))'
                w = want
                if hname == "down" and cls == "RANGE": w = {"6": "5", "12": "10", "9": "8", "16": "15"}[want]   # (base is not changed there)
                stem = ("leak_" if leak else "plain_") + f"{name}_in_{hname}"
                # (X153, D80) behind: the access clause is elaborated before the module's definition, an application before
                #  the declaration (the review's h63): F-undefined-value on every engine; the name stays, so a seed chooses as before
                progs.append((stem, how(T, U, D, use), EARLY if hname == "behind" else None if leak else w + "\n"))
            for hname, how in OUTS:
                leak = cls != "PRIMAL"
                use = 'print (("bad", new_line))' if leak else f'print (({show}, new_line))'
                stem = ("leak_" if leak else "plain_") + f"{name}_out_{hname}"
                progs.append((stem, how(T, U, D, use), None if leak else want + "\n"))
        out += [(s, t, w, "ranges") for s, t, w in progs]
    if which in ("stack", "all"):
        progs = []
        for name, M, T, U, D in LEAKS:
            for hname, how in HOWS:
                if hname == "loopvar" and name.startswith("local"): continue
                text = how(T, M, U, D, 'print (("bad", new_line))')
                progs.append((f"leak_{name}_{hname}", text, None))
        for name, M, T, U, show, want in PLAINS:
            for hname, how in HOWS:
                text = how(T, M, U, "", f'print (({show}, new_line))')
                progs.append((f"plain_{name}_{hname}", text, want + "\n"))
        for name, M, T, U, show, want, D in OLDER:
            for hname, how in HOWS:
                # (V12) D63: a heap name is older than the outermost range, so the name of the program's variable may not be
                #  stored into one (F-scope on every engine; the review's own run had these three so): leaks, under that name
                heap = name == "outername" and hname in ("heapcell", "loopvar", "store")
                progs.append((f"{'leak' if heap else 'plain'}_{name}_{hname}", how(T, M, U, D, f'print (({show}, new_line))'), None if heap else want + "\n"))
        out += [(s, t, w, "stack") for s, t, w in progs]
    names = [p[0] + p[3] for p in out]
    assert len(set(names)) == len(names), "two programs of one name"
    return sorted(out, key=lambda p: (p[3], p[0]))

def fault(status, err):
    """what shows that an engine broke rather than judged (the reviews' rule): a signal, an internal fault, a runtime error"""
    if status == "timeout": return "timeout"
    if isinstance(status, int) and (status < 0 or status >= 124) and status != 3: return f"status {status}"
    m = re.search(r".*(E-IR-|IR fault|runtime error:|Segmentation|internal|Aborted|undefined routine|not at hand).*", err)
    return "internal: " + m.group(0)[:160] if m else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--set", default="all", choices=["ranges", "stack", "all"])
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--count", type=int, default=60)
    ap.add_argument("--engines", default="e2,e3,e3opt,e4"); ap.add_argument("--jobs", type=int, default=16); ap.add_argument("--out", default=None)
    ap.add_argument("--timeout", type=int, default=300); ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", default=None, help="only the programs whose names hold one of these texts (comma separated)")
    a = ap.parse_args()
    every = [p for p in programs(a.set) if a.only is None or any(w in p[0] for w in a.only.split(","))]
    chosen = every if a.count <= 0 or a.count >= len(every) else sorted(random.Random(a.seed).sample(every, a.count), key=lambda p: (p[3], p[0]))
    if a.list:
        for p in chosen: print(p[3], p[0])
        return
    out = a.out or tempfile.mkdtemp(prefix="pa68life."); os.makedirs(out, exist_ok=True)
    build = os.path.abspath(a.build); engines = [e for e in a.engines.split(",") if e]
    for e in engines:
        if e not in ENGINES: sys.exit(f"mod-life: no engine {e} (known: {', '.join(sorted(ENGINES))})")

    def run(d, tool, more, env):
        cmd = [os.path.join(build, tool)] + more + ["prog.a68"]
        p = run_limited(cmd, a.timeout, mem_gib=8, cwd=d, env=dict(os.environ, TMPDIR=d, **env))
        if p.returncode != 0 and limited.tool_crashed(p.stderr, p.returncode):   # (the tool on itself, not the program: once more)
            limited.flake(f"mod-life {os.path.basename(d)}, {tool} {' '.join(more)}", p.stderr)
            p = run_limited(cmd, a.timeout, mem_gib=8, cwd=d, env=dict(os.environ, TMPDIR=d, **env))
        return p.returncode, p.stdout, p.stderr

    def one(prog):
        stem, text, want, which = prog
        d = os.path.join(out, which + "_" + stem); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "prog.a68"), "w").write(text)
        if want is not None: open(os.path.join(d, "prog.want"), "w").write(want)
        if which == "stack":
            for name, t in PACKETS.items(): open(os.path.join(d, name.lower() + ".a68"), "w").write(t)
        names = ["e1"] + engines
        res = [run(d, *(("pa68run", [], {}) if n == "e1" else ENGINES[n])) for n in names]
        ref = res[0]; bad = []
        if ref[0] == 3: bad.append("e1 refuses the program: " + " // ".join(l for l in ref[2].splitlines() if "error" in l)[:300])
        else:
            for n, (status, so, se) in zip(names, res):
                fl = fault(status, se)
                if want == EARLY:
                    named = "F-undefined-value" in se and "LMOD" in se
                    if not (status == 1 and named and "bad\n" not in so and not fl):
                        bad.append(f"{n}: status {status}" + (", wrote bad" if "bad\n" in so else "") + ("" if named else ", no F-undefined-value naming LMOD: " + " // ".join(l for l in se.splitlines() if "error" in l)[:160]) + (f" [{fl}]" if fl else ""))
                elif want is None:
                    if not (status == 1 and "F-scope" in se and "bad\n" not in so and not fl):
                        bad.append(f"{n}: status {status}" + (", wrote bad" if "bad\n" in so else "") + ("" if "F-scope" in se else ", no F-scope: " + " // ".join(l for l in se.splitlines() if "error" in l)[:160]) + (f" [{fl}]" if fl else ""))
                elif not (status == 0 and want in so and so == ref[1] and not fl):
                    bad.append(f"{n}: status {status}" + ("" if want in so else ", the wanted line is missing") + ("" if so == ref[1] else ", the output differs from e1's") + (f" [{fl}]" if fl else "") + " " + " // ".join(l for l in se.splitlines() if "error" in l)[:200])
        if not bad: shutil.rmtree(d, ignore_errors=True)
        return prog, bad

    tally = {"leak": 0, "plain": 0, "early": 0}; failed = 0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for (stem, text, want, which), bad in ex.map(one, chosen):
            tally["early" if want == EARLY else "leak" if want is None else "plain"] += 1
            if bad:
                failed += 1
                print(f"MOD FAIL life {which} {stem} ({out}/{which}_{stem}/prog.a68): " + "; ".join(bad)[:900], flush=True)
    if not failed and not a.out: shutil.rmtree(out, ignore_errors=True)
    limited.report_flakes()
    print(f"mod-life: {len(chosen)} lifetime programs ({a.set}, {len(every)} in the set) from seed {a.seed} on e1, {', '.join(engines)}: "
          f"{failed} failed ({tally['leak']} that must end with F-scope everywhere, {tally['plain']} whose value must come out, {tally['early']} that must end with F-undefined-value everywhere)")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
