// Runs the WebAssembly build of the reference interpreter under Node as an engine of tests/tools/run-check.py
// (`make web` writes $(O)/web/pa68wrun, which calls this): node node-run.js MODULE ARG...  The arguments are pa68run's.
// The interpreter's working directory is the root of the file system in memory (WASI's libc starts there), which
// stands for Node's working directory: a file below it lies at its name relative to it, any other at its own absolute
// name.  The file system (web/pa68.js) holds what the page would give the interpreter: the files the command line
// names, the library (rt/lib beside the standard prelude's directory) and the standard input; the files of the
// program's directory and of the directories of -I and -L are read from the machine when the interpreter asks for
// them (modules beside a program, as tests/mod has them).  TMPDIR is a directory in memory, and what the program left
// there is written into the machine's TMPDIR at the end (FILE.left).  The status, the standard output and the
// standard error are the interpreter's.
"use strict";
var fs = require("fs"), path = require("path"), vm = require("vm");
vm.runInThisContext(fs.readFileSync(path.join(__dirname, "pa68.js"), "utf8"));
var wasmFile = process.argv[2], args = process.argv.slice(3);
var cwd = process.cwd();
function abs(p) { return path.resolve(cwd, p); }
function inMemory(h) { var r = path.relative(cwd, h); return r !== "" && !r.startsWith("..") && !path.isAbsolute(r) ? "/" + r : h; }   // a machine's name, in memory
var files = {}, dirs = {};
function load(p) { try { var st = fs.statSync(p); if (st.isFile()) files[inMemory(p)] = fs.readFileSync(p); } catch (e) { } }
// the files the command line names, and the directories modules are looked for in
var program = null;
for (var i = 0; i < args.length; i++) {
  var a = args[i];
  if ((a === "-I" || a === "-L") && i + 1 < args.length) { dirs[abs(args[i + 1])] = true; i++; continue; }
  if (a === "--standard" || a === "--prelude") { load(abs(args[i + 1])); dirs[path.dirname(abs(args[i + 1]))] = true; i++; continue; }
  if (a.charAt(0) === "-") continue;
  if (fs.existsSync(abs(a))) { load(abs(a)); if (program === null) program = abs(a); }
}
if (program) dirs[path.dirname(program)] = true;
// the library beside every prelude's directory (the module finder looks there: doc/options.md, -L)
Object.keys(dirs).forEach(function (d) {
  var lib = path.join(path.dirname(d), "lib");
  try { fs.readdirSync(lib).forEach(function (n) { if (/\.a68(\.md)?$|\.index$/.test(n)) load(path.join(lib, n)); }); } catch (e) { }
});
var stdin = Buffer.alloc(0);
try { stdin = fs.readFileSync(0); } catch (e) { }
var tmp = abs(process.env.TMPDIR || "/tmp");
var env = { TMPDIR: inMemory(tmp) };
var t0 = Date.now();
var module = new WebAssembly.Module(fs.readFileSync(wasmFile));
var memDirs = {}; Object.keys(dirs).forEach(function (d) { memDirs[inMemory(d)] = d; });
var r = PA68.run(module, {
  args: args, files: files, dirs: [inMemory(tmp)], stdin: stdin, env: env, exe: inMemory(path.resolve(path.dirname(wasmFile), "pa68run")),
  missing: function (m) {   // a file of a directory modules are looked for in, read from the machine when asked for
    var d = memDirs[path.posix.dirname(m)]; if (!d) return null;
    var h = path.join(d, path.posix.basename(m));
    try { return fs.statSync(h).isFile() ? fs.readFileSync(h) : null; } catch (e) { return null; }
  }
});
// what the program left in TMPDIR
var memTmp = inMemory(tmp);
Object.keys(r.files).forEach(function (m) {
  if (m.indexOf(memTmp + "/") === 0) { var h = path.join(tmp, m.slice(memTmp.length + 1)); try { fs.mkdirSync(path.dirname(h), { recursive: true }); fs.writeFileSync(h, r.files[m]); } catch (e) { } }
});
process.stdout.write(r.stdout);
process.stderr.write(r.stderr);
if (process.env.PA68_WEB_TIME) process.stderr.write("[pa68wrun " + (Date.now() - t0) + " ms]\n");
process.exitCode = r.status;
