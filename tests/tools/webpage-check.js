// webpage-check.js --package FILE --tree DIR [--browser PROGRAM [--browser-switch SWITCH]... [--shots DIR]] [--limit SECONDS]
// (make check-webpage): the browser's page (web/, doc/web.md) as the package of a release holds it (make web-package), held
// to the files of the tree.
//   The package: its .sha256 is its sum, it unpacks into one directory, and it holds nothing but the page.
//   The files: the menu holds exactly the programs of web/examples; no example names a LONG or LONG LONG real or complex
//     mode, a LENG or the like; no file of the page names another host but in a link; everything the page and its worker
//     load is there.
//   The workflow that publishes the package: its shell step, with a `gh` of this tool's.
//   The runs: web/selftest.js, every example and what the page says of itself, through the page's own runner.js and
//     worker.js.  A browser's Worker, importScripts and fetch are stood in for by Node's worker threads, so that Stop
//     ends a thread in the middle of a run.  Then a server that lacks a file, that goes away, or that forbids a worker
//     made of a text.
//   The browser, where one is given (a Chromium; headless, with a directory of its own for its profile): the self-test
//     page, and the page itself worked with keys and clicks over the browser's debugging protocol; every request it
//     makes goes to this tool's server on 127.0.0.1.  Then the page under a server's troubles: a new release behind files
//     that the browser has kept, missing files, no server at all.  --shots DIR keeps pictures of the page.
"use strict";
const fs = require("fs"), path = require("path"), os = require("os"), vm = require("vm");
const threads = require("worker_threads"), http = require("http"), child = require("child_process");

if (!threads.isMainThread) {          // the inside of the stand-in for a browser's worker: a text, or a file by its address
  const { dir, text, address } = threads.workerData, file = (name) => fs.readFileSync(path.join(dir, name.split("?")[0]), "utf8");
  const load = (name) => vm.runInThisContext(file(name), { filename: name });
  globalThis.location = { search: address.includes("?") ? address.slice(address.indexOf("?")) : "" };
  globalThis.importScripts = (...names) => names.forEach((name) => { if (!name.endsWith(location.search) || location.search === "") throw new Error(name + " names no release"); load(name); });
  globalThis.onmessage = null;
  globalThis.postMessage = (m) => threads.parentPort.postMessage(m);
  if (text !== null) vm.runInThisContext(text, { filename: "worker" }); else load(address);
  threads.parentPort.on("message", (m) => globalThis.onmessage({ data: m }));
  return;
}

const options = { package: "", tree: ".", browser: "", switches: [], shots: "", limit: 600 };
for (let i = 2; i < process.argv.length; i += 2) {
  const [name, value] = [process.argv[i], process.argv[i + 1]];
  if (name === "--browser-switch") options.switches.push(value);
  else if (name.startsWith("--") && name.slice(2) in options && value !== undefined) options[name.slice(2)] = value;
  else { console.error("webpage-check: unknown argument " + name); process.exit(2); }
}
let failures = 0, cases = 0;
const say = (line) => { cases++; if (line.startsWith("FAIL")) { failures++; console.log("WEBPAGE " + line); } };
const judge = (what, wrong) => say((wrong ? "FAIL " : "ok   ") + what + (wrong ? ": " + wrong : ""));
let ending = () => {};
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => { ending(); process.exit(1); });   // (the browser goes with the check)
const timer = setTimeout(() => { console.log("WEBPAGE FAIL not done in " + options.limit + " s"); ending(); process.exit(1); }, options.limit * 1000);

// the package, unpacked as the workflow that publishes it does (.github/workflows/pages.yml)
if (!fs.existsSync(options.package)) { console.error("webpage-check: no package " + options.package); process.exit(2); }
const scratch = fs.mkdtempSync(path.join(os.tmpdir(), "webpage."));
process.on("exit", () => fs.rmSync(scratch, { recursive: true, force: true, maxRetries: 20, retryDelay: 100 }));
const top = path.basename(options.package, ".tar.gz");
judge("the package has its sum", child.spawnSync("sha256sum", ["--check", "--strict", path.basename(options.package) + ".sha256"], { cwd: path.dirname(options.package) }).status === 0 ? "" : "sha256sum refuses it");
const entries = String(child.spawnSync("tar", ["-tvzf", path.resolve(options.package)]).stdout).trim().split("\n").map((l) => [l.slice(0, 10), l.split(/\s+/).pop()]);
const places = new Set(entries.map(([, name]) => path.dirname(name) + "/").filter((d) => d !== "./"));
judge("everyone may read what is unpacked, the directories too", [...places].every((d) => entries.some(([mode, name]) => name === d && mode === "drwxr-xr-x"))
  && entries.every(([mode, name]) => mode === (name.endsWith("/") ? "drwxr-xr-x" : "-rw-r--r--")) ? "" : entries.map((x) => x.join(" ")).join(", "));
judge("it unpacks into one directory", child.spawnSync("tar", ["-xzf", path.resolve(options.package), "-C", scratch]).status === 0 && String(fs.readdirSync(scratch)) === top ? "" : String(fs.readdirSync(scratch)));
options.web = path.join(scratch, top);

const inWeb = (name) => path.join(options.web, name), read = (name) => fs.readFileSync(inWeb(name), "utf8");
class Worker {                        // the browser's Worker, as far as runner.js uses it
  constructor(address) {
    this.onmessage = this.onerror = null;
    this.ended = false;
    this.early = [];                  // (what is posted before the thread is there)
    const blob = address.startsWith("blob:") ? require("buffer").resolveObjectURL(address) : null;
    (blob ? blob.text() : Promise.resolve(null)).then((text) => {
      if (this.ended) return;
      if (blob && server.forbids) { this.onerror({ message: "" }); return; }
      this.thread = new threads.Worker(__filename, { workerData: { dir: server.dir, text: text, address: address } });
      this.thread.on("message", (m) => { if (this.onmessage) this.onmessage({ data: m }); });
      this.thread.on("error", (e) => { if (this.onerror) this.onerror({ message: String(e) }); });
      for (const m of this.early) this.thread.postMessage(m);
    });
  }
  postMessage(m) { if (this.thread) this.thread.postMessage(m); else this.early.push(m); }
  terminate() {                       // (what the worker had sent may still arrive: here it always does)
    this.ended = true;
    if (this.thread) this.thread.terminate();
    setImmediate(() => { if (this.onmessage) this.onmessage({ data: { fd: 1, text: "a late line\n" } }); });
  }
}
// the server of these runs: its directory; the file it lacks; whether it is away; whether its policy forbids a worker of a text
const server = { dir: path.resolve(options.web), lacks: "", away: false, forbids: false, asked: [] };
const fetched = globalThis.fetch;
globalThis.fetch = async (address, how) => {
  if (/^http:/.test(address)) return fetched(address, how);   // (this tool's own, to the browser)
  const [name, query] = address.split("?");
  server.asked.push(address);
  if (server.away) throw new TypeError("fetch failed");
  if (query !== "release=" + vm.runInThisContext("PA68_RELEASE")) throw new Error("no release in " + address);
  if (name === server.lacks || !fs.existsSync(path.join(server.dir, name))) return { ok: false, status: 404, statusText: "Not Found" };
  const b = fs.readFileSync(path.join(server.dir, name));
  return { ok: true, arrayBuffer: () => Promise.resolve(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)) };
};
globalThis.Worker = Worker;

function files() {
  const there = fs.readdirSync(path.join(options.tree, "web/examples")).filter((n) => n.endsWith(".a68")).map((n) => n.slice(0, -4)).sort();
  const menu = vm.runInThisContext("PA68_EXAMPLES");
  judge("the menu holds the programs of web/examples", JSON.stringify(menu.map((x) => x.name).sort()) === JSON.stringify(there) ? "" : "it has " + menu.map((x) => x.name));
  for (const x of menu) {
    const source = fs.readFileSync(path.join(options.tree, "web/examples", x.name + ".a68"), "utf8");
    judge("the menu's " + x.name + " is the file", x.source === source ? "" : "the texts differ");
    // LONG stands before INT and BITS only; LENG, SHORTEN and the prelude's long routines make or take a LONG value
    const long = source.match(/\bLONG\b(?!\s+(LONG\s+)?(INT|BITS)\b)|\bLENG\b|\blong_?\w+/);
    judge(x.name + " makes no LONG REAL", long ? "it has " + long[0] : "");
  }
  const page = ["index.html", "selftest.html", "page.css", "page.js", "runner.js", "worker.js", "selftest.js", "pa68.js", "files.js"];
  const made = ["examples.js", "expected.js", "pa68run.wasm", "LICENSE.txt", "THIRD-PARTY-NOTICES.txt", "share/pa68/lib/UNICODE-LICENSE.txt"];
  const held = fs.readdirSync(options.web, { recursive: true }).filter((n) => fs.statSync(inWeb(n)).isFile()).sort();
  judge("the package holds the page and nothing else", String(held) === String([...page, ...made, ...vm.runInThisContext("PA68_FILES")].sort()) ? "" : String(held));
  for (const name of page) {
    if (!fs.existsSync(inWeb(name))) { judge(name, "it is not there"); continue; }
    const hosts = read(name).replace(/<a href="https:\/\/[^"]*">[^<]*<\/a>/g, "").match(/\b(https?|wss?):\/\/\S*|(src|href)="\/\/\S*/g);
    judge(name + " names no other host", hosts ? hosts.join(" ") : "");
  }
  const release = vm.runInThisContext("PA68_RELEASE");
  for (const name of ["index.html", "selftest.html"]) {
    const inside = [...read(name).matchAll(/<script>([^]*?)<\/script>/g)].map((m) => m[1]);
    const sum = require("crypto").createHash("sha256").update(inside[0] || "").digest("base64");
    const policy = "default-src 'none'; script-src 'self' 'sha256-" + sum + "' 'wasm-unsafe-eval'; style-src 'self'; connect-src 'self'; worker-src 'self' blob:; img-src data:; base-uri 'none'; form-action 'none'";
    judge(name + " has the content security policy, with the sum of its one script", inside.length === 1 && read(name).includes('<meta http-equiv="Content-Security-Policy" content="' + policy + '">') ? "" : "it has none, or another");
    const loads = [...read(name).matchAll(/<(?:script|link rel="stylesheet")[^>]* (?:src|href)="([^"]+)"/g)].map((m) => m[1]);
    judge(name + " names the release in everything it loads", loads.length >= 5 && loads.every((a) => a.endsWith("?release=" + release)) ? "" : loads.join(" "));
  }
  const sha256 = (b) => require("crypto").createHash("sha256").update(b), sum = require("crypto").createHash("sha256");
  for (const name of ["page.css", "page.js", "runner.js", "worker.js", "selftest.js", "pa68.js", "examples.js", "expected.js", "pa68run.wasm", ...vm.runInThisContext("PA68_FILES")]) sum.update(sha256(fs.readFileSync(inWeb(name))).digest());
  for (const name of ["index.html", "selftest.html"]) sum.update(sha256(fs.readFileSync(path.join(options.tree, "web", name))).digest());
  judge("the release is the version and the sum of what the package holds", release === vm.runInThisContext("PA68_VERSION") + "." + sum.digest("hex").slice(0, 12) ? "" : release);
  for (const name of page) {          // nothing is stored, nothing is sent: the runner's fetch of the page's own files is all there is
    const way = read(name).match(/localStorage|sessionStorage|indexedDB|\bcaches\b|document\.cookie|sendBeacon|XMLHttpRequest|WebSocket|EventSource|method:\s*"/);
    judge(name + " stores and sends nothing", way ? "it has " + way[0] : name !== "runner.js" && /\bfetch\s*\(/.test(read(name)) ? "it fetches" : "");
  }
  for (const name of ["index.html", "selftest.html"])
    for (const [, target] of read(name).matchAll(/(?:src|href)="(?!https:|data:|#)([^"?]+)[^"]*"/g)) judge(name + ": " + target + " is there", fs.existsSync(inWeb(target)) ? "" : "it is not");
  for (const name of vm.runInThisContext("PA68_FILES")) {
    const origin = path.join(options.tree, name.replace("share/pa68/", "rt/"));
    judge(name + " is the tree's", fs.existsSync(inWeb(name)) && fs.readFileSync(inWeb(name)).equals(fs.readFileSync(origin)) ? "" : "it is not there, or another text");
  }
}

// a server's troubles, as the runner meets them
async function troubles() {
  const Runner = vm.runInThisContext("PA68Runner"), files = vm.runInThisContext("PA68_FILES");
  let heard, wanted;                  // the next event of the runner
  const next = (n) => Promise.race([new Promise((r) => { wanted = r; }), new Promise((r) => setTimeout(() => r("nothing in 60 s"), 60000).unref())]);
  const on = { ready: () => wanted("ready"), failed: (w) => wanted("failed: " + w), text: (fd, t) => { heard += t; }, ended: (status) => wanted("ended " + status) };
  const works = async (runner) => { heard = ""; const end = next(); return runner.run({ source: 'BEGIN print (("so", new_line)) END' }) && await end === "ended 0" && heard === "so\n" ? "" : heard; };
  for (const missing of ["pa68run.wasm", files[0], "pa68.js", "worker.js"]) {
    server.lacks = missing; server.asked = [];
    let event = next(); const runner = new Runner(on), why = await event;
    judge("a page without " + missing + " says so", why.startsWith("failed: ") && why.includes(missing) ? runner.run({ source: "" }) ? "a run is taken" : "" : why);
    server.lacks = ""; server.asked = []; event = next(); runner.load();
    judge("another try, with " + missing + " there", await event === "ready" ? await works(runner) : "it is not ready");
    judge("and it asks for no file that it has", server.asked.some((a) => a.startsWith(missing + "?")) && !server.asked.some((a) => a.startsWith("share/") && !a.startsWith(missing)) ? "" : server.asked.join(" "));
    runner.worker.terminate();
  }
  // a Stop asks the server for nothing: it may be away
  let event = next(); const runner = new Runner(on);
  await event; server.away = true; server.asked = [];
  for (const time of ["a Stop", "a second one"]) {
    runner.run({ source: "DO SKIP OD" }); event = next(); runner.stop();
    judge(time + " without the server", await event === "ready" && server.asked.length === 0 ? await works(runner) : "it asked for " + server.asked.join(" "));
  }
  runner.worker.terminate();
  server.away = false; server.forbids = true; event = next();
  const other = new Runner(on);
  judge("a server that forbids a worker made of a text", await event === "ready" ? await works(other) : "it is not ready");
  other.worker.terminate(); server.forbids = false;
}

// the workflow that publishes the page, as far as it can be tried here: its step of shell commands with a `gh` that takes
// the package from this directory, for a tag and for the latest release, and with a package that is not what its sum says
function workflow() {
  const text = fs.readFileSync(path.join(options.tree, ".github/workflows/pages.yml"), "utf8");
  const uses = [...text.matchAll(/uses: (\S+)/g)].map((m) => m[1]);
  judge("the workflow's actions are named by their commits", uses.length > 0 && uses.every((u) => /^[\w-]+\/[\w-]+@[0-9a-f]{40}$/.test(u)) ? "" : String(uses));
  judge("the workflow is started by hand alone", /^on:\n  workflow_dispatch:\n(    .*\n)*\n/m.test(text) ? "" : "it has another start");
  const block = text.match(/\n( +)run: \|\n((?:\1  .*\n|\n)+)/), script = block[2].split("\n").map((l) => l.slice(block[1].length + 2)).join("\n");
  const tag = "v" + top.slice("pa68-".length, -"-web".length), bin = path.join(scratch, "gh-bin"), release = path.join(scratch, "release");
  fs.mkdirSync(bin); fs.mkdirSync(release);
  for (const end of ["", ".sha256"]) fs.copyFileSync(options.package + end, path.join(release, top + ".tar.gz" + end));
  fs.writeFileSync(path.join(bin, "gh"), `#!/bin/bash
[ "$1 $2 $4 $5" = "release view owner/PA68 --json" ] && [ "$3" = --repo ] && { echo ${tag}; exit 0; }
[ "$1 $2 $3 $4 $5" = "release download ${tag} --repo owner/PA68" ] || { echo "gh: no such release or command: $*" >&2; exit 1; }
shift 5; while [ $# -gt 1 ]; do [ "$1" = --pattern ] && cp "${release}"/$2 . || exit 1; shift 2; done
`, { mode: 0o755 });
  const tried = (name, wanted) => {
    const cwd = path.join(scratch, name); fs.mkdirSync(cwd);
    const r = child.spawnSync("bash", ["-c", script], { cwd: cwd, encoding: "utf8", env: { PATH: bin + ":" + process.env.PATH, GITHUB_REPOSITORY: "owner/PA68", GH_TOKEN: "none", TAG: wanted } });
    return r.status === 0 ? String(fs.readdirSync(path.join(cwd, "page")).sort()) === String(fs.readdirSync(options.web).sort()) ? "taken" : "another page" : "status " + r.status + ": " + r.stderr;
  };
  judge("the workflow takes the package of a tag", tried("by tag", tag) === "taken" ? "" : tried("by tag again", tag));
  judge("and of the latest release", tried("latest", "") === "taken" ? "" : tried("latest again", ""));
  judge("and none of a release that is not there", tried("no tag", "v0.0.0").startsWith("status") ? "" : "it took one");
  // (a package that is sound but for its sum: a letter of a page changed)
  const zlib = require("zlib"), other = zlib.gunzipSync(fs.readFileSync(options.package)), at = other.indexOf("ALGOL 68 in the browser");
  other.write("ALGOL 60", at);
  fs.writeFileSync(path.join(release, top + ".tar.gz"), zlib.gzipSync(other));
  judge("and none that is not what its sum says", tried("changed", tag).startsWith("status") ? "" : "it took one");
}

// ---- the browser ----
// the server of the page: site may be changed while it serves
const site = { dir: path.resolve(options.web), lacks: "", away: false, headers: {} };
function serve() {
  const kinds = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".wasm": "application/wasm" };
  const server = http.createServer((q, a) => {
    if (site.away) { q.socket.destroy(); return; }
    const name = decodeURIComponent(new URL(q.url, "http://127.0.0.1").pathname).slice(1), at = path.resolve(site.dir, name);
    if (name === site.lacks || !at.startsWith(site.dir + path.sep) || !fs.existsSync(at) || !fs.statSync(at).isFile()) { a.writeHead(404, { "Cache-Control": "max-age=600" }); a.end(); return; }   // (kept, as GitHub Pages has it)
    a.writeHead(200, { "Content-Type": kinds[path.extname(at)] || "application/octet-stream", ...site.headers });
    fs.createReadStream(at).pipe(a);
  });
  return new Promise((r) => server.listen(0, "127.0.0.1", () => r(server)));
}
class Tab {                           // a page of the browser, over its debugging protocol
  constructor(socket) {
    this.socket = socket; this.count = 0; this.calls = new Map(); this.requests = []; this.complaints = [];
    this.asked = []; this.answer = true;   // the questions the page asked, and what they are answered
    socket.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.id) { const [yes, no] = this.calls.get(m.id); this.calls.delete(m.id); if (m.error) no(new Error(m.error.message)); else yes(m.result); }
      else if (m.method === "Network.requestWillBeSent") this.requests.push(m.params.request.url);
      else if (m.method === "Runtime.exceptionThrown") this.complaints.push(m.params.exceptionDetails.text + " " + ((m.params.exceptionDetails.exception || {}).description || ""));
      else if (m.method === "Page.javascriptDialogOpening") { this.asked.push(m.params.type); this.call("Page.handleJavaScriptDialog", { accept: this.answer }).catch(() => {}); }
      else if (m.method === "Log.entryAdded") this.complaints.push(m.params.entry.text + " " + (m.params.entry.url || ""));
    };
  }
  call(method, params) {
    return new Promise((yes, no) => { this.calls.set(++this.count, [yes, no]); this.socket.send(JSON.stringify({ id: this.count, method: method, params: params || {} })); });
  }
  async value(text) {
    const r = await this.call("Runtime.evaluate", { expression: text, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(text + ": " + r.exceptionDetails.exception.description);
    return r.result.value;
  }
  async until(text, seconds) {        // waits for a condition of the page; false where it does not come
    for (const end = Date.now() + 1000 * seconds; Date.now() < end; await new Promise((r) => setTimeout(r, 50))) if (await this.value(text)) return true;
    return false;
  }
  async key(key, modifiers, held) {    // held: how often the keyboard repeats it
    const code = { Enter: 13, Tab: 9, " ": 32, ArrowDown: 40 }[key], text = { Enter: "\r", " ": " " }[key];
    for (let i = 0; i <= (held || 0); i++) {
      if (i > 0) await new Promise((r) => setTimeout(r, 30));
      await this.call("Input.dispatchKeyEvent", { type: text && !modifiers ? "keyDown" : "rawKeyDown", key: key, code: key === " " ? "Space" : key, windowsVirtualKeyCode: code, modifiers: modifiers || 0, autoRepeat: i > 0, ...(text && !modifiers ? { text: text } : {}) });
    }
    await this.call("Input.dispatchKeyEvent", { type: "keyUp", key: key, code: key === " " ? "Space" : key, windowsVirtualKeyCode: code, modifiers: modifiers || 0 });
  }
  async picture(name) {
    if (!options.shots) return;
    const r = await this.call("Page.captureScreenshot", { format: "png" });
    fs.writeFileSync(path.join(options.shots, name), Buffer.from(r.data, "base64"));
  }
}
async function browser() {
  // the browser makes a socket in its TMPDIR, whose whole name the system holds to 108 characters
  const sockets = fs.mkdtempSync(path.join(scratch.length <= 50 ? scratch : "/tmp", "w."));
  process.on("exit", () => fs.rmSync(sockets, { recursive: true, force: true, maxRetries: 20, retryDelay: 100 }));
  const server = await serve(), home = "http://127.0.0.1:" + server.address().port + "/";
  const program = child.spawn(options.browser, ["--headless=new", "--no-first-run", "--no-default-browser-check", "--disable-gpu", "--disable-background-networking",
    "--disable-component-update", "--disable-sync", "--user-data-dir=" + path.join(scratch, "profile"), "--remote-debugging-port=0", ...options.switches, "about:blank"], { detached: true, stdio: ["ignore", "ignore", "pipe"], env: { ...process.env, HOME: scratch, TMPDIR: sockets } });   // (what it leaves goes with these directories)
  const gone = new Promise((r) => program.on("exit", r));
  ending = () => { try { process.kill(-program.pid, "SIGKILL"); } catch (e) { } };
  try {
    let heard = "";
    const port = await new Promise((yes, no) => {
      program.stderr.on("data", (d) => { heard += d; const m = heard.match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)/); if (m) yes(m[1]); });
      program.on("error", no); program.on("exit", (s) => no(new Error("the browser ended (" + s + "): " + heard.split("\n").filter((l) => /FATAL|ERROR/.test(l)).slice(0, 3).join("\n"))));
    });
    const list = await (await fetch("http://127.0.0.1:" + port + "/json/list")).json();
    const socket = new WebSocket(list.find((t) => t.type === "page").webSocketDebuggerUrl);
    await new Promise((yes, no) => { socket.onopen = yes; socket.onerror = no; });
    const tab = new Tab(socket);
    for (const domain of ["Page", "Runtime", "Network", "Log"]) await tab.call(domain + ".enable");
    await works(tab, home);
    await tab.call("Page.navigate", { url: home + "selftest.html?whole" });
    const done = await tab.until('document.readyState === "complete" && document.getElementById("verdict") !== null && document.getElementById("verdict").textContent !== "Running…"', 300);
    const verdict = done ? await tab.value('document.getElementById("verdict").textContent') : "no verdict in 300 s";
    judge("the self-test page in the browser", verdict.startsWith("ok:") ? "" : verdict + "\n" + await tab.value('document.getElementById("cases").textContent.split("\\n").filter((l) => l.startsWith("FAIL")).join("\\n")'));
    await tab.picture("selftest.png");
    const others = tab.requests.filter((u) => !u.startsWith(home) && !u.startsWith("blob:" + home) && !u.startsWith("data:") && u !== "about:blank");
    judge("every request goes to the page's own server (" + tab.requests.length + " requests)", others.length === 0 && tab.requests.length > 10 ? "" : others.join(" "));
    const bare = tab.requests.filter((u) => u.startsWith(home) && !/\.html(\?whole)?$/.test(u) && !u.endsWith("?release=" + vm.runInThisContext("PA68_RELEASE")));
    judge("and names the release, but for the pages", bare.join(" "));
    judge("the browser has nothing to complain of", tab.complaints.join("\n"));
    await endures(tab, home);
    console.log("webpage: " + await tab.value("navigator.userAgent"));
  } finally {
    ending(); await gone; server.close(); server.closeAllConnections();
  }
}
// the page worked as a visitor works it
async function works(tab, home) {
  const text = (id) => tab.value(`document.getElementById("${id}").textContent`), at = () => tab.value("document.activeElement.id");
  const hidden = (id) => tab.value(`document.getElementById("${id}").hidden`);
  const ended = (n) => tab.until(`document.getElementById("status").textContent.startsWith("Exit status ${n}")`, 60);
  const choose = (name) => tab.value(`(() => { const m = document.getElementById("example"); m.value = "${name}"; m.dispatchEvent(new Event("change")); })()`);
  const source = (program) => tab.value(`document.getElementById("source").value = ${JSON.stringify(program)}`);
  const size = (width, height, scale) => tab.call("Emulation.setDeviceMetricsOverride", { width: width, height: height, deviceScaleFactor: scale || 1, mobile: false });
  const light = (which) => tab.call("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: which }] });
  await size(1100, 1300); await light("light");
  await tab.call("Page.navigate", { url: home + "index.html" });
  judge("the page is ready", await tab.until('document.readyState === "complete" && document.getElementById("status").textContent === "Ready."', 60) ? "" : await text("status"));
  const menu = await tab.value('[...document.getElementById("example").options].map((o) => o.value)');
  judge("the menu shows every example", JSON.stringify(menu) === JSON.stringify(vm.runInThisContext("PA68_EXAMPLES").map((x) => x.name)) ? "" : String(menu));

  // by keyboard alone: from the top of the page to Run, which hands the place to Stop and takes it back
  await tab.value("document.activeElement.blur()");
  const way = [];
  for (let i = 0; i < 12 && way[way.length - 1] !== "run"; i++) { await tab.key("Tab"); way.push(await at()); }
  judge("Tab leads through the page", way.join(" ") === "example dialect overflow source input run" ? "" : way.join(" "));
  await tab.key("Enter");
  judge("Enter on Run runs the first example", await ended(0) && await text("output") === vm.runInThisContext("PA68_EXPECTED").hello.out ? "" : await text("status") + await text("output"));
  judge("and the keyboard is at Run again", await at() === "run" ? "" : await at());
  judge("a run without diagnostics shows none", await hidden("diagnostics-part") && await hidden("limit-reached") ? "" : "a part is shown");
  await tab.picture("page-light.png");

  await choose("failure");
  await tab.value('document.getElementById("source").focus()');
  await tab.key("Enter", 2);
  judge("Control and Enter run the program from its box", await ended(1) ? "" : await text("status"));
  judge("the diagnostics stand apart from the output", !await hidden("diagnostics-part") && await text("diagnostics") === vm.runInThisContext("PA68_EXPECTED").failure.err
    && await text("output") === vm.runInThisContext("PA68_EXPECTED").failure.out ? "" : await text("output") + await text("diagnostics"));
  await tab.value('document.querySelector("#diagnostics button").click()');
  const place = (await text("diagnostics")).match(/program\.a68:(\d+):(\d+)/), box = '(document.getElementById("source"))';
  const chosen = await tab.value(`[${box}.value.slice(0, ${box}.selectionStart).split("\\n").length, ${box}.selectionStart - ${box}.value.lastIndexOf("\\n", ${box}.selectionStart - 1)]`);
  judge("a position leads to its place in the program", chosen[0] === +place[1] && chosen[1] === +place[2] && await at() === "source" ? "" : chosen + " for " + place[0]);
  const marked = () => tab.value(`${box}.value.slice(${box}.selectionStart, ${box}.selectionEnd)`), press = () => tab.value(`${box}.setSelectionRange(0, 0); document.querySelector("#diagnostics button").click()`);
  await tab.value(`${box}.value = ${box}.value.replace(/\\n$/, "\\n{ more }\\n")`);
  await press();
  judge("also where another line has been changed since", await marked() !== "" && await text("place-gone") === "" ? "" : await text("place-gone"));
  await tab.value(`${box}.value = "{ a line before }\\n" + ${box}.value`);
  await press();
  judge("but not where its own line is another one", await marked() === "" && /has been changed/.test(await text("place-gone")) ? "" : "it marks " + await marked());
  await tab.value('document.querySelector("#diagnostics button").focus()');
  await tab.key("Enter", 2);
  judge("a run begun at a position's button leaves the keyboard its place", await ended(1) && await at() === "run" ? "" : "it is at " + JSON.stringify(await at()));

  tab.asked = [];
  await choose("statistics");
  judge("the status of a run goes with its output when an example is chosen", await text("status") === "Ready." && await text("output") === "" ? "" : await text("status"));
  await tab.value('document.getElementById("source").focus()');
  await tab.key("Enter", 2);
  judge("the example's input goes with it", await ended(0) && await text("output") === vm.runInThisContext("PA68_EXPECTED").statistics.out ? "" : await text("output"));
  await source('BEGIN INT k := max_int; k +:= 1; puts ("wrapped" + REPR 10) END');
  await tab.value('document.getElementById("dialect").value = "--gnu"; document.getElementById("overflow").click()');
  await tab.key("Enter", 2);
  judge("the two settings go to the interpreter", await ended(0) && await text("output") === "wrapped\n" ? "" : await text("diagnostics"));
  tab.answer = false; tab.asked = [];
  await tab.value('document.getElementById("example").focus()');
  await tab.key("ArrowDown");
  judge("an example does not take the place of a program that was changed, unasked", String(tab.asked) === "confirm" && /wrapped/.test(await tab.value(`${box}.value`)) && await tab.value('document.getElementById("example").value') === "statistics" ? "" : tab.asked + " " + await tab.value(`${box}.value`));
  tab.asked = []; await tab.call("Page.reload"); await tab.until('false', 0.5);
  judge("nor does the page go without a question", String(tab.asked) === "beforeunload" && /wrapped/.test(await tab.value(`${box}.value`)) ? "" : "asked: " + tab.asked);
  tab.answer = true;
  await tab.key("ArrowDown");
  judge("where it may, Undo brings the program back", !/wrapped/.test(await tab.value(`${box}.value`)) && await at() === "example" ? "" : "it did not take its place, or the keyboard is at " + await at());
  await tab.value(`${box}.focus()`);
  await tab.call("Input.dispatchKeyEvent", { type: "rawKeyDown", key: "z", code: "KeyZ", windowsVirtualKeyCode: 90, modifiers: 2, commands: ["undo"] });
  judge("(it is there again)", /wrapped/.test(await tab.value(`${box}.value`)) ? "" : await tab.value(`${box}.value`));
  await choose("sorting"); tab.asked = []; await choose("failure"); await choose("sorting");
  judge("an example that was not changed goes without a question", String(tab.asked) === "" ? "" : "asked: " + tab.asked);
  judge("an example is read as PA/68, with the check", await tab.value('document.getElementById("dialect").value === "" && document.getElementById("overflow").checked') ? "" : "the settings stay");

  await source('BEGIN print ("<b id=""made"">x</b>&amp;") END');
  await tab.key("Enter", 2);
  judge("what a program writes is text, not markup", await ended(0) && await text("output") === '<b id="made">x</b>&amp;' && await tab.value('document.getElementById("made") === null') ? "" : await text("output"));

  await source("BEGIN HEAP [1 : 2 ** 40] INT; SKIP END");
  await tab.value('document.getElementById("run").click()');
  judge("a run that ends by a limit is told where the limits are", await ended(71) && !await hidden("limit-reached") && await tab.value('document.querySelector("#limit-reached a").hash') === "#limits"
    && await tab.value('document.getElementById("limits") !== null') ? "" : await text("status"));

  await source('BEGIN print (("begun", new_line)); DO SKIP OD END');
  await tab.value('document.getElementById("run").focus()');
  await tab.key("Enter", 0, 20);
  judge("a key held down on Run begins one run and does not stop it", await text("status") === "Running…" ? "" : await text("status"));
  judge("what is written is shown while the program runs", await tab.until('document.getElementById("output").textContent === "begun\\n"', 30) ? "" : await text("status"));
  judge("the keyboard is at Stop, and the other remark is gone", await at() === "stop" && await hidden("limit-reached") ? "" : await at());
  await tab.key("Enter", 0, 20);
  judge("Stop ends the run, and the held key begins none", await tab.until('document.getElementById("status").textContent === "Stopped. Ready."', 60) && await text("output") === "begun\n" ? "" : await text("status"));
  judge("and the keyboard is at Run", await at() === "run" ? "" : await at());
  await source('BEGIN TO 200 DO print (("0123456789" * 600, new_line)) OD END');
  await tab.key("Enter");
  judge("an output beyond what the page shows is said", await ended(0) && (await text("output")).length === 1000000 && /longer than what is shown/.test(await text("status")) ? "" : await text("status") + (await text("output")).length);
  // (a character beyond U+FFFF is two units of a string: the limit counts characters, and cuts none in two)
  const long = async (n) => { await source(`BEGIN print ("a"); TO ${n} DO print (REPR 120143 * 50000) OD END`); await tab.value('document.getElementById("run").click()'); await ended(0); return [[...await text("output")].length, await tab.value('document.getElementById("output").textContent.isWellFormed()'), /longer/.test(await text("status"))].join(" "); };
  judge("the limit counts characters", await long(12) === "600001 true false" ? "" : await long(12));
  judge("and cuts none in two", await long(21) === "1000000 true true" ? "" : await long(21));
  await source('BEGIN STRING s = "program.a68:1:1 " * 50; TO 5 DO fputs (stderr, s + REPR 10) OD END');
  await tab.value('document.getElementById("dialect").value = "--gnu"; document.getElementById("run").click()');
  judge("the positions of a long list are buttons up to a bound, which is said", await ended(0) && await tab.value('document.querySelectorAll("#diagnostics button").length') === 100 && !await hidden("places-bound") && (await text("diagnostics")).length === 5 * (50 * 16 + 1) ? "" : String(await tab.value('document.querySelectorAll("#diagnostics button").length')));
  // (a column counts characters, a box units of UTF-16: two for each of these)
  await source('BEGIN STRING s = "\u{1D53F}\u{1D53F}\u{1D53F}"; print (missing) END');
  await tab.value('document.getElementById("run").click()'); await ended(3); await press();
  judge("a position behind characters beyond U+FFFF", (await marked()).startsWith("missing") ? "" : "it marks " + await marked());
  // (a position whose digits come in two writes, half a second apart, is one)
  await source('BEGIN fputs (stderr, "program.a68:1"); TO 3000000 DO SKIP OD; fputs (stderr, "2:3 is one" + REPR 10) END');
  await tab.value('document.getElementById("run").click()');
  judge("a position that comes in two parts", await ended(0) && await text("diagnostics") === "program.a68:12:3 is one\n" && await tab.value('document.querySelector("#diagnostics button").textContent') === "program.a68:12:3" ? "" : await text("status") + await text("diagnostics"));
  await tab.value("globalThis.begun = 0; { const run = runner.run.bind(runner); runner.run = (p) => { begun++; return run(p); }; }");
  await source("SKIP"); await tab.value('document.getElementById("source").focus()');
  await tab.key("Enter", 2, 40);
  judge("Control and Enter held down begin one run", await ended(0) && await tab.value("begun") === 1 ? "" : "they began " + await tab.value("begun"));
  // (the example chosen has the very line the position is of, and is another program all the same)
  await tab.value(`(() => { const s = document.getElementById("source"), m = document.getElementById("example"); s.value = PA68_EXAMPLES.find((x) => x.name === "failure").source + "{ mine }\\n"; document.getElementById("run").click(); m.value = "failure"; m.dispatchEvent(new Event("change")); })()`);
  await ended(1); await press();
  judge("a position of a run leads into no example chosen since", await marked() === "" && /has been changed/.test(await text("place-gone")) ? "" : "it marks " + await marked());
  await source('BEGIN print (("kept", new_line)); TO 3000000 DO SKIP OD; [1 : 1] INT a; INT i := 2; a[i] := 1 END');
  await tab.value('document.getElementById("run").click()');
  await tab.until('document.getElementById("output").textContent !== ""', 60);
  await choose("hello");
  judge("an example chosen in a run leaves the run alone", /^Running/.test(await text("status")) && await ended(1) && await text("output") === "kept\n" ? "" : await text("status") + await text("output"));
  await press();
  judge("and no position of it leads into the example", await marked() === "" && /has been changed/.test(await text("place-gone")) ? "" : "it marks " + await marked());

  await size(360, 740, 2); await light("dark");
  await choose("mandelbrot");
  await tab.value('document.getElementById("run").click()');
  judge("a narrow window", await ended(0) && await tab.value("document.documentElement.scrollWidth <= innerWidth") ? "" : "the page is " + await tab.value("document.documentElement.scrollWidth") + " wide in " + await tab.value("innerWidth"));
  await tab.picture("page-narrow-dark.png");
  await size(1100, 1300);
  await tab.picture("page-dark.png");
  await light("light");
}

// the page where the server has troubles, or there is none
async function endures(tab, home) {
  const status = () => tab.value('document.getElementById("status").textContent'), ready = () => tab.until('document.readyState === "complete" && /Ready\\.$/.test(document.getElementById("status").textContent)', 60);
  const settled = () => tab.until('document.readyState === "complete" && !/^Loading|^Running/.test(document.getElementById("status").textContent)', 60);
  const press = (id) => tab.value(`document.getElementById("${id}").click()`), run = async (source) => { await tab.value(`document.getElementById("source").value = ${JSON.stringify(source)}`); await press("run"); };
  const open = (address) => tab.call("Page.navigate", { url: address || home + "index.html" });
  // the next release behind files that the browser keeps for ten minutes
  const next = path.join(scratch, "next"), release = vm.runInThisContext("PA68_RELEASE");
  fs.cpSync(site.dir, next, { recursive: true });
  const change = (name, a, z) => fs.writeFileSync(path.join(next, name), fs.readFileSync(path.join(next, name), "utf8").replaceAll(a, z));
  change("index.html", "?release=" + release, "?release=9.9.9"); change("files.js", release, "9.9.9"); change("examples.js", 'PA68_VERSION = "', 'PA68_VERSION = "9.9.9 for ');
  change("page.js", '"the program ran to its end"', '"nine"');
  site.headers = { "Cache-Control": "max-age=600" };
  await open(); await ready();
  const first = site.dir; site.dir = next;
  await tab.call("Page.reload"); await tab.until("false", 0.5); await ready(); await run("SKIP"); await tab.until('/^Exit/.test(document.getElementById("status").textContent)', 60);
  judge("a new release takes the place of all the files the browser has kept", /9\.9\.9/.test(await tab.value('document.getElementById("version").textContent')) && /nine/.test(await status()) ? "" : await tab.value('document.getElementById("version").textContent') + "; " + await status());
  site.dir = first; site.headers = {}; await tab.call("Network.clearBrowserCache");
  // a Stop without the server
  await open(); await ready(); site.away = true;
  await run("DO SKIP OD"); await tab.until("false", 0.3); await press("stop");
  judge("a Stop needs no server", await ready() ? "" : await status());
  site.away = false;
  // (a worker made of a text has the policy of the page that makes it)
  const held = `new Promise((r) => { const w = new Worker(URL.createObjectURL(new Blob(['addEventListener("securitypolicyviolation", (e) => postMessage(e.effectiveDirective)); fetch("http://127.0.0.1:1/").catch(() => setTimeout(() => postMessage("not held"), 500))']))); w.onmessage = (e) => { w.terminate(); r(e.data); }; })`;
  judge("the page's policy holds its worker", await tab.value(held) === "connect-src" ? "" : "it does not");
  // a server whose own policy forbids a worker that is made of a text
  site.headers = { "Content-Security-Policy": "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'" };
  await open(); judge("a server's own policy", await ready() ? "" : await status());
  site.headers = {};
  for (const lacks of ["examples.js", "files.js", "runner.js", "page.js", "worker.js", "pa68run.wasm"]) {
    await tab.call("Network.clearBrowserCache"); site.lacks = lacks; await open(); await settled();
    judge("a page without " + lacks + " says so", /did not load: /.test(await status()) && (await status()).includes(lacks) ? "" : await status());
  }
  site.lacks = "";
  judge("where the interpreter lacks there is another try", await tab.value('!document.getElementById("retry").hidden') ? "" : "there is none");
  await press("retry"); judge("which loads it", await ready() && await tab.value('document.getElementById("retry").hidden') ? "" : await status());
  await open("file://" + path.join(site.dir, "index.html")); await settled();
  judge("the page opened as a file says so", /opened as a file/.test(await status()) ? "" : await status());
  await open("file://" + path.join(site.dir, "selftest.html")); await tab.until('document.readyState === "complete"', 20);
  judge("and so does the self-test", /opened as a file/.test(await tab.value('document.getElementById("verdict").textContent')) ? "" : await tab.value('document.getElementById("verdict").textContent'));
}

async function main() {
  for (const name of ["examples.js", "files.js", "expected.js", "runner.js", "selftest.js"]) vm.runInThisContext(read(name), { filename: name });
  files();
  workflow();
  await vm.runInThisContext("PA68SelfTest")(say, true);
  await troubles();
  if (options.browser) await browser(); else console.log("webpage: the page in a browser: not tried (WEB_BROWSER names none)");
}
main().then(() => {
  console.log("webpage: " + cases + " cases, " + failures + " failures");
  clearTimeout(timer);
  process.exitCode = failures === 0 ? 0 : 1;
}, (e) => { ending(); console.log("WEBPAGE FAIL " + (e && e.stack || e)); process.exit(1); });
