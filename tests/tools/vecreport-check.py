#!/usr/bin/env python3
"""vecreport-check.py [--self-test]: the words of the report of devices (rt/c/pa68vec.c) against the page that explains them (doc/vec/report.md),
both ways: every phrase of the runtime's tables has a row under its heading, every row is a phrase of that table, none stands twice, and
every row says what it means.

A table of phrases in the source is an array of strings, given here by its name; one that is not found, or that has no string, fails.  With --self-test the
checker is run first on copies of the two texts with one defect each, and every one must be told."""
import re, sys
SOURCE, PAGE = "rt/c/pa68vec.c", "doc/vec/report.md"
TABLES = (("outcome_names", "Operations of the library"), ("body_names", "Loops"), ("which", "Where the rows lay"))

def phrases(source, name):
    m = re.search(r"\b%s\[\w*\] = \{(.*?)\};" % name, source, re.S)
    return re.findall(r'"((?:[^"\\\\]|\\\\.)*)"', m.group(1)) if m else []

def rows(page, title):
    m = re.search(r"^## %s\n(.*?)(?=^## |\Z)" % re.escape(title), page, re.S | re.M)
    return [[c.strip() for c in line.strip().strip("|").split("|")] for line in m.group(1).split("\n") if line.startswith("| `")] if m else []

def compare(source, page):
    said = []
    for name, title in TABLES:
        have, told = phrases(source, name), rows(page, title)
        if not have: said.append("%s: no table `%s' of phrases" % (SOURCE, name)); continue
        keys = [r[0].strip("`") for r in told]
        said += ["%s, \"%s\": no row for `%s'" % (PAGE, title, p) for p in have if p not in keys]
        said += ["%s, \"%s\": the report never says `%s'" % (PAGE, title, k) for k in keys if k not in have]
        said += ["%s, \"%s\": two rows for `%s'" % (PAGE, title, k) for k in sorted(set(keys)) if keys.count(k) > 1]
        said += ["%s, \"%s\": `%s' has no meaning, or not three cells" % (PAGE, title, r[0].strip("`")) for r in told if len(r) != 3 or not r[1]]
    return said

def self_test(source, page):
    lines = page.split("\n"); bad = 0
    row = lambda key: next(k for k, l in enumerate(lines) if l.startswith("| `%s` |" % key))
    without = lambda k: "\n".join(lines[:k] + lines[k + 1:])
    k = row("beyond the budget"); m = row("places the layer refused"); w = row("shared memory")
    cases = [("a row taken out", source, without(k), "no row for `beyond the budget'"), ("a loop's row taken out", source, without(m), "no row for `places the layer refused'"),
             ("a place's row taken out", source, without(w), "no row for `shared memory'"),
             ("a phrase new in the runtime", source.replace('"longer than a launch may take there" }', '"longer than a launch may take there", "of late a loser" }'), page, "no row for `of late a loser'"),
             ("a phrase spelled otherwise there", source.replace('"beyond the budget", "a rate', '"over the budget", "a rate'), page, "never says `beyond the budget'"),
             ("a row twice", source, "\n".join(lines[:m] + [lines[m]] + lines[m:]), "two rows for `places the layer refused'"),
             ("a row without a meaning", source, "\n".join(lines[:m] + ["| `places the layer refused` | | |"] + lines[m + 1:]), "`places the layer refused' has no meaning"),
             ("a row under the other heading", source, "\n".join(l for l in lines[:k] + [lines[m]] + lines[k:m] + lines[m + 1:]), "no row for `places the layer refused'"),
             ("the runtime's table under another name", source.replace("body_names[", "loop_names["), page, "no table `body_names'")]
    for what, s, p, want in cases:
        if s == source and p == page: print("vecreport: self-test, %s: nothing was changed" % what); bad += 1
        elif not any(want in line for line in compare(s, p)): print("vecreport: self-test, %s: not told" % what); bad += 1
    return bad, len(cases)

def main():
    source, page = open(SOURCE, encoding="utf-8").read(), open(PAGE, encoding="utf-8").read(); bad = 0
    if "--self-test" in sys.argv[1:]:
        bad, n = self_test(source, page); print("vecreport: self-test, %d defects, %d not told" % (n, bad))
    said = compare(source, page)
    for line in said: print("vecreport: " + line)
    print("vecreport: %d phrases, %d findings" % (sum(len(phrases(source, n)) for n, _ in TABLES), len(said)))
    return 1 if said or bad else 0
if __name__ == "__main__": sys.exit(main())
