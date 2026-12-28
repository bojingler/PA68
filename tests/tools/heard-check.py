#!/usr/bin/env python3
"""heard-check.py [--self-test] BACKEND.c...: no answer of a driver's passes unheard.

A driver tells of a lost device at the next call, whatever that is.  Where the caller makes a NULL or a refusal of the answer, or
drops it, nobody learns of the loss, and the host computes from rows that lay with the device alone.  So in a backend each name of
the driver's calls is a macro that hands the call's answer to `heard' (or `heard_at': the calls that answer through their last
argument), which notes a loss for the device named.  This reads the source and refuses:
  an entry of the driver's that is loaded and has no such macro, but for the few of UNHEARD, each with its reason;
  a macro that does otherwise than hand its own call's answer on;
  behind the macros, an entry's name that is no call and no test whether the library has it (!name): handed on as a routine,
  taken with parentheses around it, or undefined again;
  before them, a call of an entry that is not among UNHEARD."""
import re, sys

UNHEARD = {
    "cuInit": "the library's beginning: no device is known",
    "cuDriverGetVersion": "the library's own: no device is asked",
    "cuDeviceGetCount": "no device is known",
    "clGetPlatformIDs": "no device is known",
    "clGetPlatformInfo": "a platform's: no device is asked",
    "clGetDeviceIDs": "no device is known",
    "clGetDeviceInfo": "asked while the devices are looked for, before any of them has work",
    "clSetKernelArg": "it writes an argument down on the host",
}

def bare(text):
    """the text without comments, strings and characters, line for line"""
    def blank(m): return re.sub(r"[^\n]", " ", m.group(0))
    return re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', blank, text, flags=re.S)

def problems(text):
    t = bare(text); out = []
    entries = list(dict.fromkeys(re.findall(r"\(\*((?:cu|cl)[A-Z]\w*)\)\s*\(", t)))
    if len(entries) < 20: return ["only %d entries of a driver's are declared: this is no backend, or its table has another form" % len(entries)]
    line = lambda at: t.count("\n", 0, at) + 1
    macro = {}; last = first = None
    for m in re.finditer(r"^#define ((?:cu|cl)[A-Z]\w*)\(([^)]*)\) (.*)$", t, re.M):
        name, params, body = m.group(1), m.group(2), m.group(3).strip(); macro[name] = m.start(); last = m.end(); first = first if first is not None else m.start()
        whole = params == "..." and re.fullmatch(r"heard\((\w+), \(%s\)\(__VA_ARGS__\)\)" % name, body)
        ps = [p.strip() for p in params.split(",")]
        placed = params != "..." and re.fullmatch(r"heard_at\((\w+), \(%s\)\(%s\), %s\)" % (name, re.escape(", ".join(ps)), ps[-1]), body)
        if not (whole or placed): out.append("line %d: the macro %s does not hand its call's answer to `heard'" % (line(m.start()), name))
    if last is None: return ["no macro hands an answer to `heard'"]
    for e in entries:
        if e in UNHEARD and e in macro: out.append("%s has a macro and stands among those without one" % e)
        if e not in UNHEARD and e not in macro: out.append("%s is called without its answer being heard" % e)
    for e in entries:
        for m in re.finditer(r"\b%s\b" % e, t):
            at = m.start(); after = t[m.end():m.end() + 1]
            if first <= at < last: continue
            if at > last:
                if after != "(" and e not in UNHEARD and t[at - 1] != "!": out.append("line %d: %s is named and not called: whoever is given it hears nothing" % (line(at), e))
                if re.match(r"#undef", t[t.rfind("\n", 0, at) + 1:at]): out.append("line %d: %s is undefined again" % (line(at), e))
            elif after == "(" and e not in UNHEARD and not re.search(r"\bS2?\($", t[:at]): out.append("line %d: %s is called before its macro" % (line(at), e))
    if not re.search(r"\bheard\((?:\w+ \*)?\w+, \w+ e\) \{", t): out.append("there is no routine `heard'")
    return out

def self_test(path):
    good = open(path).read(); bad = problems(good)
    if bad: print("heard: self-test: the backend itself is refused: %s" % bad[0]); return 1
    names = re.findall(r"^#define ((?:cu|cl)[A-Z]\w*)\(", good, re.M); n = names[len(names) // 2]; end = good.rindex("#define " + names[-1]); end = good.index("\n", end) + 1
    def planted(t): return good[:end] + t + good[end:]
    wrong = [("a macro taken out", re.sub(r"^#define %s\(.*\n" % n, "", good, flags=re.M)),
             ("a macro that keeps the answer", re.sub(r"^#define (%s\([^)]*\)) heard(?:_at)?\(.*$" % n, r"#define \1 (%s)(__VA_ARGS__)" % n, good, flags=re.M)),
             ("a macro of another call's", re.sub(r"^(#define %s\([^)]*\) .*)\(%s\)" % (n, n), r"\1(%s)" % names[0], good, flags=re.M)),
             ("a call around the macro", planted("static int past(void *x) { return (int)(%s)(x); }\n" % n)),
             ("a call handed on", planted("static void *handed(void) { return (void *)%s; }\n" % n)),
             ("a macro undefined", planted("#undef %s\n" % n)),
             ("a call before the macros", good.replace("#define " + names[0], "static int early(void *x) { return %s(x); }\n#define %s" % (n, names[0]), 1))]
    missed = [w for w, t in wrong if not problems(t)]
    if missed: print("heard: self-test: not found: %s" % ", ".join(missed)); return 1
    print("heard: self-test: %d of %d wrong sources found" % (len(wrong), len(wrong))); return 0

def main():
    args = sys.argv[1:]; test = "--self-test" in args; files = [a for a in args if a != "--self-test"]
    if not files: print(__doc__); return 2
    if test and any(self_test(f) for f in files): return 1
    failures = ["%s: %s" % (f, p) for f in files for p in problems(open(f).read())]
    if failures: print("\n".join(failures)); print("heard: %d failures" % len(failures)); return 1
    print("heard: %s: every call of a driver's has its answer heard" % ", ".join(f.split("/")[-1] for f in files)); return 0
sys.exit(main())
