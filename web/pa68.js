// The glue between a page (or Node) and the WebAssembly build of PA/68's reference interpreter, pa68run.wasm (made by
// `make web`: doc/web.md).  The module is the stage-1 pa68run compiled through C for wasm32-wasip1; it asks the system
// for what WASI preview 1 offers, and this file answers from a file system held in memory: no file of the machine, no
// network, no clock but the page's.
//
//   PA68.compile(bytes)            a promise of the compiled module (WebAssembly.compile)
//   PA68.run(module, options)      runs the interpreter once, in a fresh instance, and yields
//                                  { status, stdout, stderr, files }:
//     options.args    the command line behind the program's name: ["--standard", "/pa68/share/pa68/prelude/standard.a68", "/work/program.a68"]
//     options.files   { path: Uint8Array or string }, the file system before the run (absolute paths, "/" separated)
//     options.dirs    [path], directories the file system has before the run beside those of its files (TMPDIR)
//     options.stdin   the standard input, a string or bytes (its end is the end of the input)
//     options.env     { NAME: value } (none by default)
//   The working directory is the root of the file system (WASI's C library starts there): a relative name is taken from
//   "/", so a program put at /program.a68 is named program.a68 on the command line and in its diagnostics.
//     options.exe     the name /proc/self/exe stands for (the interpreter's own file: its standard prelude lies at
//                     ../share/pa68/prelude/standard.a68 from its directory)
//     options.write   function (fd, bytes) called at every write to the standard output (1) or error (2), if given
//     options.missing function (path) yielding the bytes of a file the file system does not hold, or null (the Node
//                     runner's, for the files beside a program; a page gives none)
//   files is the file system after the run, as { path: Uint8Array }.
//
// The standard output and the standard error are terminals to the interpreter (it writes each line as it ends), the
// standard input is a pipe.  A run that exhausts a stack of the engine (a recursion of the interpreter itself) or its
// memory ends with status 71 and the line every engine writes; an internal fault with status 70.  The instance is not
// used again after a run: every run starts from the module.
var PA68 = (function () {
  "use strict";

  var E = { SUCCESS: 0, ACCES: 2, BADF: 8, EXIST: 20, FBIG: 22, INVAL: 28, IO: 29, ISDIR: 31, NOENT: 44, NOSYS: 52, NOTDIR: 54, SPIPE: 70 };
  var MAX_FILE = 2147483647;   // the largest file the memory holds (a place beyond it is EINVAL, a write beyond EFBIG, as Linux has them at its own limit)
  var FILETYPE = { CHAR: 2, DIR: 3, FILE: 4 };
  var RIGHT_READ = 1 << 1, RIGHT_SEEK = 1 << 2, RIGHT_TELL = 1 << 5, RIGHT_WRITE = 1 << 6;
  var ALL_RIGHTS = 0x1fffffff;

  function utf8(text) {
    if (typeof text !== "string") return text;
    return new TextEncoder().encode(text);
  }
  function decode(bytes) { return new TextDecoder("utf-8", { ignoreBOM: true }).decode(bytes); }   // (a text's own U+FEFF at its head stays)

  // the file system: a node per path, a file (its bytes, which grow by doubling) or a directory
  function FileSystem(files) {
    this.nodes = Object.create(null);
    this.nextIno = 1;
    this.dir("/");
    for (var p in files) this.put(p, utf8(files[p]));
  }
  FileSystem.prototype.normal = function (path) {
    var parts = [];
    path.split("/").forEach(function (s) {
      if (s === "" || s === ".") return;
      if (s === "..") parts.pop(); else parts.push(s);
    });
    return "/" + parts.join("/");
  };
  FileSystem.prototype.parent = function (path) {
    var k = path.lastIndexOf("/");
    return k <= 0 ? "/" : path.slice(0, k);
  };
  FileSystem.prototype.dir = function (path) {
    path = this.normal(path);
    if (!this.nodes[path]) {
      if (path !== "/") this.dir(this.parent(path));
      this.nodes[path] = { kind: FILETYPE.DIR, ino: this.nextIno++ };
    }
    return this.nodes[path];
  };
  FileSystem.prototype.put = function (path, bytes) {
    path = this.normal(path);
    this.dir(this.parent(path));
    var n = { kind: FILETYPE.FILE, ino: this.nextIno++, data: new Uint8Array(bytes), size: bytes.length };
    this.nodes[path] = n;
    return n;
  };
  FileSystem.prototype.find = function (path) {   // the node of a path; one the hook brings where there is none (the Node runner's)
    if (!this.nodes[path] && this.missing) { var b = this.missing(path); if (b) this.put(path, b); }
    return this.nodes[path];
  };
  FileSystem.prototype.files = function () {
    var out = {};
    for (var p in this.nodes) { var n = this.nodes[p]; if (n.kind === FILETYPE.FILE) out[p] = n.data.slice(0, n.size); }
    return out;
  };

  function Exit(status) { this.status = status; }

  function run(module, options) {
    options = options || {};
    var fs = new FileSystem(options.files || {});
    fs.missing = options.missing || null;
    (options.dirs || []).forEach(function (d) { fs.dir(d); });
    var args = ["pa68run"].concat(options.args || []).map(utf8);
    var env = Object.keys(options.env || {}).map(function (k) { return utf8(k + "=" + options.env[k]); });
    var stdin = utf8(options.stdin || ""), stdinAt = 0;
    var out = [[], [], []];
    var write = options.write || null;
    var exe = options.exe || "/pa68/bin/pa68run";
    // the descriptors: 0 to 2 the standard ones, 3 the root directory (WASI's preopened directory: WASI's C library finds
    // it by asking from 3 upwards), from 4 on the opened files, where Linux gives a program 3 first
    var fds = [
      { std: 0, kind: 0, rights: RIGHT_READ, flags: 0 },   // (a pipe: no terminal, no place)
      { std: 1, kind: FILETYPE.CHAR, rights: RIGHT_WRITE, flags: 0 },
      { std: 2, kind: FILETYPE.CHAR, rights: RIGHT_WRITE, flags: 0 },
      { path: "/", node: fs.nodes["/"], kind: FILETYPE.DIR, rights: ALL_RIGHTS, flags: 0, preopen: true }
    ];
    var memory = null;
    function view() { return new DataView(memory.buffer); }
    function bytes() { return new Uint8Array(memory.buffer); }
    function str(ptr, len) { return decode(bytes().slice(ptr, ptr + len)); }
    function fd(k) { return k >= 0 && k < fds.length ? fds[k] : null; }

    function iovs(ptr, n) {
      var v = view(), list = [];
      for (var i = 0; i < n; i++) list.push([v.getUint32(ptr + 8 * i, true), v.getUint32(ptr + 8 * i + 4, true)]);
      return list;
    }
    function grow(node, need) {
      if (need <= node.data.length) return;
      var cap = Math.max(need, 2 * node.data.length, 64), d = new Uint8Array(cap);
      d.set(node.data.subarray(0, node.size)); node.data = d;
    }
    function filestat(ptr, node, kind, std) {   // (a standard descriptor has no node: each is a file of its own)
      var v = view();
      for (var i = 0; i < 64; i++) v.setUint8(ptr + i, 0);
      v.setBigUint64(ptr, 1n, true);
      v.setBigUint64(ptr + 8, BigInt(node ? node.ino : std !== undefined ? 0x100000000 + std : 0), true);
      v.setUint8(ptr + 16, kind);
      v.setBigUint64(ptr + 24, 1n, true);
      v.setBigUint64(ptr + 32, BigInt(node && node.kind === FILETYPE.FILE ? node.size : 0), true);
    }
    function resolve(dirfd, ptr, len) {   // a path given relative to a directory descriptor: its normal absolute form
      var d = fd(dirfd); if (!d || d.kind !== FILETYPE.DIR) return null;
      var p = str(ptr, len);
      return fs.normal(p.charAt(0) === "/" ? p : d.path + "/" + p);
    }
    // a path walked as Linux walks it: every name but the last must be a directory that exists (ENOENT where it does not,
    // ENOTDIR where it is a file), ".." goes up from the directory reached, the empty name is ENOENT.  Yields { path,
    // node } (node null where only the last name is missing) or { err }
    function walk(dirfd, ptr, len) {
      var d = fd(dirfd); if (!d || d.kind !== FILETYPE.DIR) return { err: E.BADF };
      var p = str(ptr, len); if (p === "") return { err: E.NOENT };
      var whole = p.charAt(0) === "/" ? p : d.path + "/" + p;
      fs.find(fs.normal(whole));   // (the hook brings a file beside the program, with its directories, before the walk)
      var names = whole.split("/"), at = "/";
      for (var i = 0; i < names.length; i++) {
        var s = names[i], last = names.slice(i + 1).every(function (x) { return x === "" || x === "."; });
        if (s === "" || s === ".") continue;
        if (s === "..") { at = fs.parent(at); continue; }
        var next = at === "/" ? "/" + s : at + "/" + s, node = fs.find(next);
        if (!node) return last ? { path: next, node: null } : { err: E.NOENT };
        if (node.kind !== FILETYPE.DIR && !last) return { err: E.NOTDIR };
        at = next;
      }
      return { path: at, node: fs.nodes[at] };
    }
    function argsOrEnv(list) {
      return {
        sizes: function (countPtr, sizePtr) {
          var v = view(); v.setUint32(countPtr, list.length, true);
          v.setUint32(sizePtr, list.reduce(function (s, a) { return s + a.length + 1; }, 0), true);
          return E.SUCCESS;
        },
        get: function (ptrs, buf) {
          var v = view(), b = bytes();
          list.forEach(function (a, i) { v.setUint32(ptrs + 4 * i, buf, true); b.set(a, buf); b[buf + a.length] = 0; buf += a.length + 1; });
          return E.SUCCESS;
        }
      };
    }
    var argv = argsOrEnv(args), environ = argsOrEnv(env);

    var wasi = {
      args_sizes_get: argv.sizes, args_get: argv.get,
      environ_sizes_get: environ.sizes, environ_get: environ.get,
      random_get: function (ptr, len) {
        var b = bytes().subarray(ptr, ptr + len);
        if (typeof crypto !== "undefined" && crypto.getRandomValues) {
          for (var at = 0; at < len; at += 65536) crypto.getRandomValues(b.subarray(at, Math.min(len, at + 65536)));
        } else for (var i = 0; i < len; i++) b[i] = (Math.random() * 256) | 0;
        return E.SUCCESS;
      },
      clock_time_get: function (id, precision, ptr) {
        var ns = BigInt(Math.round((typeof performance !== "undefined" ? performance.now() : Date.now()) * 1e6));
        if (id === 0) ns = BigInt(Date.now()) * 1000000n;
        view().setBigUint64(ptr, ns, true); return E.SUCCESS;
      },
      fd_close: function (k) {
        var d = fd(k); if (!d || k < 3) return E.BADF;
        fds[k] = null; return E.SUCCESS;
      },
      fd_fdstat_get: function (k, ptr) {
        var d = fd(k); if (!d) return E.BADF;
        var v = view();
        v.setUint8(ptr, d.kind); v.setUint8(ptr + 1, 0); v.setUint16(ptr + 2, d.flags, true);
        for (var i = 4; i < 8; i++) v.setUint8(ptr + i, 0);
        var r = d.rights; if (d.kind === FILETYPE.FILE) r |= RIGHT_SEEK | RIGHT_TELL;
        v.setBigUint64(ptr + 8, BigInt(r), true); v.setBigUint64(ptr + 16, BigInt(d.preopen ? ALL_RIGHTS : 0), true);
        return E.SUCCESS;
      },
      fd_fdstat_set_flags: function (k, flags) { var d = fd(k); if (!d) return E.BADF; d.flags = flags; return E.SUCCESS; },
      fd_filestat_get: function (k, ptr) { var d = fd(k); if (!d) return E.BADF; filestat(ptr, d.node, d.kind, d.std); return E.SUCCESS; },
      fd_prestat_get: function (k, ptr) {
        var d = fd(k); if (!d || !d.preopen) return E.BADF;
        var v = view(); v.setUint8(ptr, 0); v.setUint32(ptr + 4, utf8(d.path).length, true); return E.SUCCESS;
      },
      fd_prestat_dir_name: function (k, ptr, len) {
        var d = fd(k); if (!d || !d.preopen) return E.BADF;
        bytes().set(utf8(d.path).subarray(0, len), ptr); return E.SUCCESS;
      },
      fd_read: function (k, iov, n, nreadPtr) {
        var d = fd(k); if (!d) return E.BADF;
        if (!(d.rights & RIGHT_READ)) return E.BADF;
        if (d.kind === FILETYPE.DIR) return E.ISDIR;
        var total = 0, b = bytes();
        iovs(iov, n).forEach(function (io) {
          var want = io[1], got;
          if (d.std === 0) { got = Math.min(want, stdin.length - stdinAt); b.set(stdin.subarray(stdinAt, stdinAt + got), io[0]); stdinAt += got; }
          else { got = Math.max(0, Math.min(want, d.node.size - d.pos)); b.set(d.node.data.subarray(d.pos, d.pos + got), io[0]); d.pos += got; }
          total += got;
        });
        view().setUint32(nreadPtr, total, true); return E.SUCCESS;
      },
      fd_write: function (k, iov, n, nwrittenPtr) {
        var d = fd(k); if (!d) return E.BADF;
        if (!(d.rights & RIGHT_WRITE)) return E.BADF;
        var total = 0, b = bytes();
        iovs(iov, n).forEach(function (io) {
          if (total < 0) return;
          var chunk = b.slice(io[0], io[0] + io[1]);
          if (d.std === 1 || d.std === 2) { out[d.std].push(chunk); if (write) write(d.std, chunk); }
          else {
            if (d.pos + chunk.length > MAX_FILE) { total = -1; return; }
            grow(d.node, d.pos + chunk.length);   // (a gap reads as zeros: what lies behind the end is zero, a file made empty included)
            d.node.data.set(chunk, d.pos); d.pos += chunk.length;
            if (d.pos > d.node.size) d.node.size = d.pos;
          }
          if (total >= 0) total += chunk.length;
        });
        if (total < 0) return E.FBIG;
        view().setUint32(nwrittenPtr, total, true); return E.SUCCESS;
      },
      fd_seek: function (k, offset, whence, ptr) {
        var d = fd(k); if (!d) return E.BADF;
        if (d.kind !== FILETYPE.FILE) return E.SPIPE;
        var base = whence === 0 ? 0 : whence === 1 ? d.pos : d.node.size, to = base + Number(offset);
        if (to < 0 || to > MAX_FILE) return E.INVAL;
        d.pos = to; view().setBigUint64(ptr, BigInt(to), true); return E.SUCCESS;
      },
      fd_tell: function (k, ptr) { var d = fd(k); if (!d) return E.BADF; if (d.kind !== FILETYPE.FILE) return E.SPIPE; view().setBigUint64(ptr, BigInt(d.pos), true); return E.SUCCESS; },
      fd_sync: function (k) { return fd(k) ? E.SUCCESS : E.BADF; },
      fd_datasync: function (k) { return fd(k) ? E.SUCCESS : E.BADF; },
      path_open: function (dirfd, dirflags, ptr, len, oflags, rightsBase, rightsInh, fdflags, fdPtr) {
        var w = walk(dirfd, ptr, len); if (w.err) return w.err;
        var path = w.path, node = w.node;
        var creat = oflags & 1, directory = oflags & 2, excl = oflags & 4, trunc = oflags & 8;
        if (node && creat && excl) return E.EXIST;
        if (!node) {
          if (!creat) return E.NOENT;
          var up = fs.nodes[fs.parent(path)]; if (!up || up.kind !== FILETYPE.DIR) return E.NOENT;
          node = fs.put(path, new Uint8Array(0));
        }
        if (directory && node.kind !== FILETYPE.DIR) return E.NOTDIR;
        var rights = Number(BigInt.asUintN(32, BigInt(rightsBase)));
        if (node.kind === FILETYPE.DIR && (rights & RIGHT_WRITE)) return E.ISDIR;
        if (trunc && node.kind === FILETYPE.FILE) { node.size = 0; node.data = new Uint8Array(0); }   // (its old bytes go)
        var d = { path: path, node: node, kind: node.kind, rights: rights & (RIGHT_READ | RIGHT_WRITE) | (node.kind === FILETYPE.DIR ? ALL_RIGHTS : 0), flags: fdflags, pos: 0 };
        var k = fds.indexOf(null, 4); if (k < 0) k = fds.length;
        fds[k] = d; view().setUint32(fdPtr, k, true); return E.SUCCESS;
      },
      path_filestat_get: function (dirfd, flags, ptr, len, statPtr) {
        var w = walk(dirfd, ptr, len); if (w.err) return w.err;
        var node = w.node; if (!node) return E.NOENT;
        filestat(statPtr, node, node.kind); return E.SUCCESS;
      },
      // the links of /proc that the interpreter reads: its own file, and the path of an open descriptor
      path_readlink: function (dirfd, ptr, len, buf, bufLen, nPtr) {
        var path = resolve(dirfd, ptr, len); if (path === null) return E.BADF;
        var target = null, m = /^\/proc\/self\/fd\/(\d+)$/.exec(path);
        if (path === "/proc/self/exe") target = exe;
        else if (m && fd(+m[1]) && fd(+m[1]).path) target = fd(+m[1]).path;
        if (target === null) return fs.nodes[path] ? E.INVAL : E.NOENT;
        var t = utf8(target), k = Math.min(t.length, bufLen);
        bytes().set(t.subarray(0, k), buf); view().setUint32(nPtr, k, true); return E.SUCCESS;
      },
      path_unlink_file: function (dirfd, ptr, len) {
        var w = walk(dirfd, ptr, len); if (w.err) return w.err;
        var path = w.path, node = w.node; if (!node) return E.NOENT; if (node.kind === FILETYPE.DIR) return E.ISDIR;
        delete fs.nodes[path]; return E.SUCCESS;
      },
      poll_oneoff: function (inPtr, outPtr, n, neventsPtr) {   // every subscription happens at once: nothing here waits
        var v = view();
        for (var i = 0; i < n; i++) {
          var s = inPtr + 48 * i, e = outPtr + 32 * i;
          v.setBigUint64(e, v.getBigUint64(s, true), true); v.setUint16(e + 8, 0, true); v.setUint8(e + 10, v.getUint8(s + 8));
          for (var j = 11; j < 32; j++) v.setUint8(e + j, 0);
        }
        v.setUint32(neventsPtr, n, true); return E.SUCCESS;
      },
      sched_yield: function () { return E.SUCCESS; },
      proc_exit: function (code) { throw new Exit(code); }
    };
    // every integer WASI passes is unsigned (pointers, lengths, descriptors, flags), and JavaScript sees an i32 as signed:
    // an address of the upper half of the 4 GiB would be negative, so each function takes them as unsigned
    function unsigned(f) {
      return function () {
        var a = Array.prototype.map.call(arguments, function (x) { return typeof x === "number" ? x >>> 0 : x; });
        return f.apply(null, a);
      };
    }
    var imports = { wasi_snapshot_preview1: new Proxy(wasi, {
      get: function (t, name) { return name in t ? unsigned(t[name]) : function () { return E.NOSYS; }; }
    }) };

    var instance = new WebAssembly.Instance(module, imports);
    memory = instance.exports.memory;
    var status = 0;
    function line(fdNumber, text) { var b = utf8(text); out[fdNumber].push(b); if (write) write(fdNumber, b); }
    try {
      instance.exports._start();
    } catch (e) {
      if (e instanceof Exit) status = e.status;
      else if ((e instanceof RangeError && /call stack/i.test(e.message)) || (e instanceof WebAssembly.RuntimeError && /out of bounds|stack/i.test(e.message) && stackLow(instance))) {
        status = 71; line(2, "pa68: error F-resource-exhaustion: the stack is exhausted (the browser's stack is smaller than the command line's)\n");
      } else if (e instanceof RangeError) {   // the engine refused the glue memory (a file's bytes): not the stack
        status = 71; line(2, "pa68: error F-resource-exhaustion: the browser refused memory: " + e.message + "\n");
      } else if (e instanceof WebAssembly.RuntimeError) {
        status = 70; line(2, "pa68: error F-implementation: the WebAssembly engine stopped the interpreter: " + e.message + "\n");
      } else throw e;
    }
    function joined(list) {
      var n = list.reduce(function (s, c) { return s + c.length; }, 0), r = new Uint8Array(n), at = 0;
      list.forEach(function (c) { r.set(c, at); at += c.length; });
      return r;
    }
    return { status: status, stdout: decode(joined(out[1])), stderr: decode(joined(out[2])), files: fs.files() };
  }
  // whether the shadow stack of the C text (its frames, in the linear memory below __stack_pointer's start) has run
  // out: the module exports the pointer; one far below where it starts, near the bottom of the memory, has
  function stackLow(instance) {
    var sp = instance.exports.__stack_pointer;
    return !sp || sp.value < 65536;
  }

  function compile(bytes) { return WebAssembly.compile(bytes); }
  return { compile: compile, run: run, FileSystem: FileSystem };
})();
if (typeof module !== "undefined" && module.exports) module.exports = PA68;
