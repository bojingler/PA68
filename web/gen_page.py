#!/usr/bin/env python3
"""gen_page.py --version V --out DIR (run from the repository's directory; make web): writes the texts of the browser's page
that are made from files of the repository, into the directory where its other files stand already:
  examples.js   PA68_VERSION and PA68_EXAMPLES, the page's menu: the programs of web/examples with their input, in the
                order and under the titles of web/examples/menu.txt, which names every one of them once
  files.js      PA68_FILES, what the page loads beside the interpreter: the standard environment and the library; and
                PA68_RELEASE, the version with the first letters of the sum of everything the page holds
  expected.js   PA68_EXPECTED, what every example must come to, for the self-test page and the check: the standard
                output (NAME.out), the diagnostics (NAME.diag) and the exit status (NAME.status, 0 without one)
  index.html, selftest.html   web/'s own, with the release in every address they load from (a browser that has kept files
                of another release loads this one's) and the sum of the script they hold in their security policy
What is written as a script is written as JSON, so that no character of a program can end a string of it."""
import argparse, base64, glob, hashlib, json, os, re, sys

EXAMPLES = "web/examples"
STANDARD = ["rt/prelude/standard.a68", "rt/prelude/ga68compat.a68"]   # (the second one for --gnu)

def text(path, default=None):
    if default is not None and not os.path.exists(path): return default
    return open(path, encoding="utf-8").read()

def menu():
    """[(name, title)] of menu.txt, held to the programs that are there"""
    rows = [l.split(None, 1) for l in text(EXAMPLES + "/menu.txt").splitlines() if l.strip()]
    names, there = [r[0] for r in rows], sorted(os.path.basename(f)[:-4] for f in glob.glob(EXAMPLES + "/*.a68"))
    if sorted(names) != there or any(len(r) != 2 for r in rows):
        sys.exit("gen_page: %s/menu.txt names %s; the programs are %s" % (EXAMPLES, sorted(names), there))
    return [(n, t.strip()) for n, t in rows]

def installed(path):   # a file's place in an installation, which the interpreter looks for from its own (doc/options.md)
    return path.replace("rt/", "share/pa68/", 1)

PAGES = ["index.html", "selftest.html"]
def page(name, release):
    """a page of web/ with the release and the sum of its own script"""
    html = text("web/" + name)
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    if len(scripts) != 1 or html.count("'sha256-INLINE'") != 1: sys.exit("gen_page: web/%s has %d scripts of its own" % (name, len(scripts)))
    bare = [a for a in re.findall(r'<(?:script|link)[^>]* (?:src|href)="([^"]+)"', html) if not a.endswith("?release=RELEASE") and not a.startswith("data:")]
    if bare: sys.exit("gen_page: web/%s loads %s without ?release=RELEASE" % (name, ", ".join(bare)))
    sum_ = base64.b64encode(hashlib.sha256(scripts[0].encode()).digest()).decode()
    return html.replace("sha256-INLINE", "sha256-" + sum_).replace("?release=RELEASE", "?release=" + release)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--version", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    library = sorted(glob.glob("rt/lib/*.a68")) + ["rt/lib/modules.index"]
    rows = menu()
    def write(name, *lines):
        with open(os.path.join(a.out, name), "w", encoding="utf-8") as f:
            f.write("// written by web/gen_page.py (make web)\n" + "\n".join(lines) + "\n")
    def const(name, value): return "const %s = %s;" % (name, json.dumps(value, ensure_ascii=False, indent=1))
    write("examples.js", const("PA68_VERSION", a.version), const("PA68_EXAMPLES", [
        {"name": n, "title": t, "source": text(f"{EXAMPLES}/{n}.a68"), "input": text(f"{EXAMPLES}/{n}.in", "")} for n, t in rows]))
    write("expected.js", const("PA68_EXPECTED", {n: {
        "out": text(f"{EXAMPLES}/{n}.out"), "err": text(f"{EXAMPLES}/{n}.diag", "").replace(n + ".a68", "program.a68"),
        "status": int(text(f"{EXAMPLES}/{n}.status", "0"))} for n, _ in rows}))
    files, sum_ = [installed(f) for f in STANDARD + library], hashlib.sha256()
    for name in ["page.css", "page.js", "runner.js", "worker.js", "selftest.js", "pa68.js", "examples.js", "expected.js", "pa68run.wasm"] + files:
        sum_.update(hashlib.sha256(open(os.path.join(a.out, name), "rb").read()).digest())
    for name in PAGES: sum_.update(hashlib.sha256(text("web/" + name).encode()).digest())
    release = a.version + "." + sum_.hexdigest()[:12]
    write("files.js", const("PA68_RELEASE", release), const("PA68_FILES", files))
    for name in PAGES:
        with open(os.path.join(a.out, name), "w", encoding="utf-8") as f: f.write(page(name, release))

if __name__ == "__main__":
    main()
