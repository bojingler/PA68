#!/usr/bin/env python3
"""pack_page.py --web DIR --map FILE --sdk DIR --version V --time SECONDS --out DIR (run from the repository's directory; make
web-package): packs the browser's page as `make web` made it in DIR into OUT/pa68-V-web.tar.gz, with OUT/pa68-V-web.tar.gz.sha256
beside it (what `sha256sum -c` reads).  The package is one directory, pa68-V-web, that any web server can serve: the page,
its worker and self-test, the glue, the interpreter, the standard environment, the library, the licence and the notices.
Everyone may read what is unpacked, its directories too.  The same files give the same bytes: names sorted, owner 0, the
time given (a commit's).

Before it packs, it holds the notices to what the module contains: THIRD-PARTY-NOTICES names every library the linker took
a member from (its map, FILE), every crate among the members of Rust's, and the versions of Rust and of the C library (which
wasi-sdk's directory names).  It takes every such name out of the notices in turn and asks that it be missed.  And no file may name the home directory or
the repository's."""
import argparse, gzip, hashlib, io, json, os, re, sys, tarfile

PAGE = ["index.html", "selftest.html", "page.css", "page.js", "runner.js", "worker.js", "selftest.js", "examples.js", "expected.js",
        "files.js", "pa68.js", "pa68run.wasm"]
TEXTS = {"LICENSE.txt": "LICENSE", "THIRD-PARTY-NOTICES.txt": "THIRD-PARTY-NOTICES", "share/pa68/lib/UNICODE-LICENSE.txt": "rt/lib/UNICODE-LICENSE.txt"}
# the libraries the linker may take from, and the name each needs in the notices (any other library stops the packing: it
# has no notice); the parts of the C library that have authors of their own, each told by a member; the system layer's
# archive is its crates
LIBRARIES = {"libc.a": "wasi-libc", "libsetjmp.a": "libsetjmp", "crt1-command.o": "wasi-libc"}
PARTS = {"dlmalloc.c.obj": "dlmalloc", "CLOCK_REALTIME.c.obj": "cloudlibc", "__lctrans.c.obj": "musl"}
RUST_ITSELF = ["std", "core", "alloc", "panic_abort", "unwind", "std_detect"]   # (one entry of the notices names them)
OURS = ["pa68run.o", "rtcore.o", "pa68web.o", "libpa68sys.a"]

def stop(text): sys.exit("pack_page: " + text)

def section(notices, title):
    """the text of the section of the notices whose heading holds title"""
    parts = re.split(r"^=+\n(\d+\. .*)\n=+\n", notices, flags=re.M)
    for heading, body in zip(parts[1::2], parts[2::2]):
        if title in heading: return body
    stop("THIRD-PARTY-NOTICES has no section about " + title)

def linked(mapfile):
    """what the linker took: { file or archive: set of members }"""
    taken = {}
    for l in open(mapfile, encoding="utf-8", errors="replace"):
        m = re.search(r"(\S+\.(?:a|o|rlib))(?:\(([^)]*)\))?:\(", l)
        if m: taken.setdefault(os.path.basename(m.group(1)), set()).add(m.group(2) or "")
    return taken

def missed(notices, mapfile, wasm, sdk):
    """what the module contains and the notices do not name, and every name that was looked for"""
    body = " ".join(section(notices, "WebAssembly").split())
    taken = linked(mapfile)
    if "libc.a" not in taken or "libpa68sys.a" not in taken: stop("%s is no map of the module's link: %s" % (mapfile, sorted(taken)))
    crates = {re.match(r"(\w+?)-[0-9a-f]+\.", m).group(1) for m in taken["libpa68sys.a"] if re.match(r"(\w+?)-[0-9a-f]+\.", m)}
    if "std" not in crates or "pa68sys" not in crates: stop("the members of libpa68sys.a are not named as crates: %s" % sorted(taken["libpa68sys.a"])[:5])
    missing, names_found = [], []
    def look(what, pattern):
        m = re.search(pattern, body)
        if m: names_found.append(m.group(0))
        else: missing.append(what)
    for name in sorted(taken):
        if name in OURS: continue
        if name not in LIBRARIES: missing.append("the library " + name)
        else: look(LIBRARIES[name] + " (" + name + ")", re.escape(LIBRARIES[name]))
    for member, name in PARTS.items():
        if member in taken["libc.a"]: look(name + " (" + member + ")", r"\b" + name + r"\b")
    libc = re.search(r"^wasi-libc: (\w+)", open(os.path.join(sdk, "VERSION")).read(), re.M)
    look("wasi-libc " + libc.group(1), "wasi-libc " + libc.group(1))
    for c in sorted(crates - {"pa68sys", "rustc_std_workspace_core", "rustc_std_workspace_alloc"}):
        look("the crate " + c, r"(?<![\w-])(%s|%s)%s" % (c, c.replace("_", "-"), r"[,;]" if c in RUST_ITSELF else r" \d+\.\d+"))
    rust = re.search(rb"rustc.(\d+\.\d+\.\d+)", wasm[wasm.rfind(b"producers"):])   # (the module's own account of its tools)
    if not rust: stop("the module does not say which Rust it has")
    look("Rust " + rust.group(1).decode(), r"\bRust " + re.escape(rust.group(1).decode()) + r"\b")
    return missing, names_found

def hold_notices(notices, mapfile, wasm, sdk):
    missing, names = missed(notices, mapfile, wasm, sdk)
    if missing: stop("not named in the WebAssembly section of THIRD-PARTY-NOTICES: " + "; ".join(missing))
    body = section(notices, "WebAssembly")
    for name in names:   # (the check itself: a name taken out is missed)
        without = re.sub(r"\s+".join(map(re.escape, name.split())), "...", body)
        if without == body or not missed(notices.replace(body, without), mapfile, wasm, sdk)[0]: stop("the notices without %r are taken" % name)
    print("notices: %s of the module are named" % ", ".join(sorted({n.rstrip(",;") for n in names})))

def named(held):
    """the first file that names the home directory or the repository's, or an empty text"""
    places = [p for p in (os.path.expanduser("~"), os.getcwd()) if p != "/"]
    return next(("%s names %s" % (name, p) for name, text_ in held.items() for p in places if p.encode() in text_), "")

def main():
    ap = argparse.ArgumentParser()
    for name in ("web", "map", "sdk", "version", "time", "out"): ap.add_argument("--" + name, required=True)
    a = ap.parse_args()
    if not re.fullmatch(r"[0-9A-Za-z.-]+", a.version): stop("a strange version: " + a.version)
    def data(path): return open(path, "rb").read()
    listed = json.loads(re.search(r"PA68_FILES = (\[.*?\]);", open(os.path.join(a.web, "files.js"), encoding="utf-8").read(), re.S).group(1))
    held = {name: data(os.path.join(a.web, name)) for name in PAGE + listed}
    held.update({name: data(origin) for name, origin in TEXTS.items()})
    hold_notices(held["THIRD-PARTY-NOTICES.txt"].decode(), a.map, held["pa68run.wasm"], a.sdk)
    if named({"this": b"in " + os.getcwd().encode() + b"/web"}) == "": stop("the search for the names of directories finds none")   # (the check itself)
    if named(held): stop(named(held))
    top = "pa68-%s-web" % a.version
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        # (the directories too: without them they get the mode that the one who unpacks gives to what he makes himself)
        directories = {top} | {top + "/" + "/".join(name.split("/")[:k]) for name in held for k in range(1, name.count("/") + 1)}
        for name in sorted(directories | {top + "/" + n for n in held}):
            entry = tarfile.TarInfo(name); entry.mtime = int(a.time)
            if name in directories: entry.type = tarfile.DIRTYPE; entry.mode = 0o755; tar.addfile(entry); continue
            content = held[name[len(top) + 1:]]
            entry.size = len(content); entry.mode = 0o644; tar.addfile(entry, io.BytesIO(content))
    packed = io.BytesIO()
    with gzip.GzipFile(filename="", fileobj=packed, mode="wb", compresslevel=9, mtime=0) as z: z.write(raw.getvalue())
    os.makedirs(a.out, exist_ok=True)
    package = top + ".tar.gz"
    with open(os.path.join(a.out, package), "wb") as f: f.write(packed.getvalue())
    with open(os.path.join(a.out, package + ".sha256"), "w") as f: f.write("%s  %s\n" % (hashlib.sha256(packed.getvalue()).hexdigest(), package))
    print("%s: %d files, %d bytes" % (os.path.join(a.out, package), len(held), len(packed.getvalue())))

if __name__ == "__main__":
    main()
