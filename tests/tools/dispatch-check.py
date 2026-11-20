#!/usr/bin/env python3
"""The dispatch tables of the three engines (X10): every opcode of src/ir/ir.a68 has a handler in the native emitter,
the C backend and the reference interpreter (emit_op / exec_op), every handler names a known opcode, and every hole
name a table assigns is in the catalogue hole_names.  Catalogue names an engine leaves to its default are listed
for information (the preludes implement most of them in PA/68 text).
Usage: dispatch-check.py [--verbose]"""
import re, sys

def main():
    verbose = "--verbose" in sys.argv
    ir = open("src/ir/ir.a68").read()
    ops = [o for o, n in re.findall(r"\b(io_[a-z_]+) = (\d+)", ir) if o != "io_count"]
    catalogue = re.findall(r'"([^"]+)"', re.search(r"PUB \[\] STRING hole_names = \((.*?)\);", ir, re.S).group(1))
    opnum = {o: int(n) for o, n in re.findall(r"\b(io_[a-z_]+) = (\d+)", ir) if o != "io_count"}
    engines = (("src/backend/amdsysv.a68", "emit_op"), ("src/backend/cgen.a68", "emit_op"), ("src/engine/interp.a68", "exec_op"))
    bad = 0
    for path, table in engines:
        text = open(path).read()
        # the interpreter fills a row; the emitters (pure texts) dispatch with a case clause in opcode order
        handled = []   # a line fills one or several codes with one handler: a chained assignation (the house rule)
        for line in text.split("\n"):
            m = re.search(r"\b" + table + r"\[io_\w+\](?: := " + table + r"\[io_\w+\])* := (op_\w+);", line)
            if m: handled += [(code, m.group(1)) for code in re.findall(r"\b" + table + r"\[(io_\w+)\]", line)]
        m = re.search(r"PROC " + table + r" = \(INT (?:r, INT )?i\) VOID:\s*CASE op OF instrs\[i\] \+ 1 IN(.*?)OUT op_unexpected", text, re.S)
        if m:
            alts = [a.strip().split(" ")[0] for a in re.split(r",\s*\n", m.group(1).strip())]
            byname = {n: k for n, k in opnum.items()}
            handled = [(o, alts[k]) for o, k in byname.items() if k < len(alts) and alts[k] != "op_unexpected"]
        names = {o for o, h in handled}
        for o in ops:
            if o not in names: print(f"DISPATCH FAIL {path}: opcode {o} has no handler in {table}"); bad += 1
        for o in names:
            if o not in ops: print(f"DISPATCH FAIL {path}: {table} names an unknown opcode {o}"); bad += 1
        grouped = set()
        for m in re.finditer(r'hole_grp1? \((\(?)([^;]*?)\)?, (\d+)\);', text):
            for nm in re.findall(r'"([^"]+)"', m.group(2)):
                if nm not in catalogue: print(f"DISPATCH FAIL {path}: hole {nm!r} is not in the catalogue"); bad += 1
                grouped.add(nm)
        left = [n for n in catalogue if n not in grouped]
        if table == "exec_op":   # (X101) the interpreter's alternatives are routines: one for every group, named after the group's first hole
            first = {}
            for m in re.finditer(r'hole_grp1? \(\(?"([^"]+)"[^;]*?, (\d+)\);', text): first.setdefault(int(m.group(2)), m.group(1))
            filled = {int(g): h for g, h in re.findall(r"^ *hole_op\[(\d+)\] := (hole_\w+);$", text, re.M)}
            bound = re.search(r"\[1 : (\d+)\] PROC \([^)]*\) VOID hole_op;", text)
            if not bound or int(bound.group(1)) != len(first) or sorted(first) != list(range(1, len(first) + 1)):
                print(f"DISPATCH FAIL {path}: the table hole_op is expected to be declared for the groups 1 to {len(first)} of the hole table"); bad += 1
            for g, nm in sorted(first.items()):
                want = "hole_" + nm.replace(" ", "_")
                if filled.get(g) != want: print(f"DISPATCH FAIL {path}: group {g} ({nm}) is expected to have the handler {want} in hole_op; it has {filled.get(g)}"); bad += 1
                elif not re.search(r"^ *PROC " + want + r" = \(", text, re.M): print(f"DISPATCH FAIL {path}: the handler {want} of group {g} is not declared"); bad += 1
            for g in sorted(set(filled) - set(first)): print(f"DISPATCH FAIL {path}: hole_op[{g}] is filled and the hole table has no group {g}"); bad += 1
            print(f"dispatch: {path}: {len(filled)} hole handlers for {len(first)} groups")
        print(f"dispatch: {path}: {len(names)} of {len(ops)} opcodes, {len(grouped)} of {len(catalogue)} holes" + (f"; left to the default: {', '.join(left)}" if verbose and left else ""))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
