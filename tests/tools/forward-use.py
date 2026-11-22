#!/usr/bin/env python3
"""forward-use.py STAGE0_DIR FILE [--standard F | --prelude F]...: the applications in FILE that are elaborated before the
declaration they identify: a routine called, directly or through the routines it calls, from a phrase that stands
before the routine's declaration in the same serial clause; likewise a value or a variable.  Such a use is undefined
(the yield of a declaration that has not been elaborated).  GNU Algol 68 and the native backend tolerate a routine
called early, the C backend and the reference engine fail at run time ("undefined value"): the emitter called two
routines of its own that way, and a compiler built by the C backend could emit no native code (X23).
Read from the dumps of pa68parse (the tree) and pa68ident (what every applied identifier identifies).  A mention of a
routine counts as a call when the identifier is called, is an argument, or has a mode without parameters; a routine
that is only stored (the source of an assignation) does not.  The declarations of a called routine's own text are a
new activation's and elaborated in their order.  Prints a line per place and "FILE: count" last; the status is 1 when
the count is not 0.  make check-self runs it over the compiler's modules, the drivers and the libraries."""
import re, subprocess, sys
import limited   # (the watcher on the memory in use of the programs this tool starts)

def main():
    s0, f = sys.argv[1], sys.argv[2]
    pre = sys.argv[3:]
    pt = subprocess.run([s0 + "/pa68parse", f], capture_output=True, text=True)
    pi = subprocess.run([s0 + "/pa68ident"] + pre + [f], capture_output=True, text=True)
    if pt.returncode != 0 or pi.returncode != 0:   # no dump, no verdict
        print(f"{f}: the dumps could not be made: " + (pt.stderr + pi.stderr).strip()[:300]); sys.exit(2)
    tree, ident = pt.stdout.split("\n"), pi.stdout.split("\n")
    use = {}   # (line, col) -> (def line, def col, name, mode)
    for l in ident:
        m = re.match(r"^(\d+):(\d+) (\S+) -> (\d+):(\d+) (value|name) (.*)$", l)
        if m: use[(int(m[1]), int(m[2]))] = (int(m[4]), int(m[5]), m[3], m[7])
    # the tree
    nodes = []   # dicts: kind, name, pos, kids, parent
    stack = []
    for l in tree:
        if not l.strip(): continue
        depth = (len(l) - len(l.lstrip(" "))) // 2
        m = re.search(r"@(\d+):(\d+)$", l)
        if not m: continue
        words = l.strip().split()
        n = {"kind": words[0], "name": words[1] if len(words) > 2 and not words[1].startswith(("#", "@")) else "", "pos": (int(m[1]), int(m[2])), "kids": [], "parent": None}
        while len(stack) > depth: stack.pop()
        if stack: n["parent"] = stack[-1]; stack[-1]["kids"].append(n)
        stack.append(n); nodes.append(n)
    decl_at = {}
    for n in nodes:
        if n["kind"] in ("identity-decl", "variable-decl"): decl_at[n["pos"]] = n
    def is_routine_decl(d): return d["kind"] == "identity-decl" and d["kids"] and d["kids"][0]["kind"] == "routine"
    def elaborated_ids(n, out, role="plain"):
        """the identifiers under n that are elaborated when n is, with how each is used: not those inside routine texts"""
        if n["kind"] == "routine": return
        if n["kind"] == "id": out.append((n, role)); return
        for k, c in enumerate(n["kids"]):
            r = "plain"
            if n["kind"] == "apply": r = "called" if k == 0 else "argument"
            elif n["kind"] == "assign" and k == 1 and c["kind"] == "id": r = "stored"
            elaborated_ids(c, out, r)
    body_cache = {}
    def body_ids(d):
        if id(d) not in body_cache:
            out = []
            for c in d["kids"][0]["kids"]: elaborated_ids(c, out)
            body_cache[id(d)] = out
        return body_cache[id(d)]
    def counts_as_call(mode, role):
        return role in ("called", "argument") or (role == "plain" and re.match(r"^(PURE )?PROC [^(]", mode) is not None)
    def inside(n, anc):
        while n is not None:
            if n is anc: return True
            n = n["parent"]
        return False
    found = []
    for s in nodes:
        if s["kind"] != "serial": continue
        order = {}; phrases = []
        for c in s["kids"]:
            if c["kind"] == "declarations":
                for d in c["kids"]:
                    phrases.append(d)
                    if d["kind"] in ("identity-decl", "variable-decl"): order[id(d)] = len(phrases) - 1
            else: phrases.append(c)
        if not order: continue
        last_decl = max(order.values())
        for i, p in enumerate(phrases):
            if i >= last_decl: break
            start = []
            if p["kind"] in ("identity-decl", "variable-decl"):
                for c in p["kids"]: elaborated_ids(c, start)
            else: elaborated_ids(p, start)
            seen = set(); work = [(n, role, None, None) for n, role in start]
            while work:
                n, role, via, body = work.pop()   # body: the routine text the identifier stands in, when it was reached through a call
                u = use.get(n["pos"])
                if not u: continue
                d = decl_at.get((u[0], u[1]))
                if not d or d["name"].replace("_", "") != u[2].replace("_", ""): continue
                routine = is_routine_decl(d)
                fresh = body is not None and inside(d, body)   # declared in the called routine's own text: a new activation elaborates it in its order
                if not fresh and id(d) in order and order[id(d)] > i and (not routine or counts_as_call(u[3], role)):
                    found.append((n["pos"], d["name"], d["pos"], "routine" if routine else "value", via, phrases[i]["pos"]))
                if routine and counts_as_call(u[3], role) and id(d) not in seen:
                    seen.add(id(d))
                    for m2, r2 in body_ids(d): work.append((m2, r2, via or (d["name"], n["pos"]), d["kids"][0]))
    uniq = sorted(set(found))
    for pos, name, dpos, kind, via, ppos in uniq:
        print(f"{f}:{pos[0]}:{pos[1]}: {kind} {name} (declared at {dpos[0]}:{dpos[1]}) is applied before its declaration" + (f", through {via[0]} called at {via[1][0]}:{via[1][1]}" if via else "") + f" (phrase at {ppos[0]}:{ppos[1]})")
    print(f"{f}: {len(uniq)}")
    sys.exit(1 if uniq else 0)

if __name__ == "__main__":
    main()
