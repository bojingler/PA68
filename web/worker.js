// The interpreter off the page's thread, so that a long run does not freeze the page.  runner.js starts this worker with pa68.js
// before it in one text, and ends it for Stop; every program runs in a fresh instance (pa68.js).
//   in:   { interpreter, files } once: the compiled module, and the standard environment and the library (name -> bytes);
//         { source, input, args } for a run; args are switches of pa68run (doc/options.md)
//   out:  { ready: true } once: a program may come;
//         { fd, text } for every write of the program to the standard output (1) or error (2);
//         { status, ms } when the run is over.
"use strict";
if (typeof PA68 === "undefined") importScripts("pa68.js" + location.search);   // (started by its own name: see runner.js)

const HOME = "/pa68/";              // where the installation stands in the interpreter's file system
let interpreter = null;
const files = {};                   // the standard environment and the library: name in that file system -> bytes
// (every write holds whole characters: the interpreter writes characters, not bytes; a mark U+FEFF is one like any other)
const decoder = new TextDecoder("utf-8", { ignoreBOM: true });

onmessage = (e) => {
  const m = e.data;
  if ("interpreter" in m) {
    interpreter = m.interpreter;
    for (const name in m.files) files[HOME + name] = m.files[name];
    postMessage({ ready: true });
    return;
  }
  const begun = performance.now();
  let status;
  try {
    status = PA68.run(interpreter, {
      exe: HOME + "bin/pa68run",
      args: [...m.args, "program.a68"],
      files: { ...files, "/program.a68": m.source },
      dirs: ["/tmp"], env: { TMPDIR: "/tmp" },
      stdin: m.input,
      write: (fd, bytes) => { postMessage({ fd: fd, text: decoder.decode(bytes) }); }
    }).status;
  } catch (error) {                 // a fault of the glue or of the browser: the page says it, and the next run may work
    postMessage({ fd: 2, text: "pa68: the browser could not run the interpreter: " + error + "\n" });
    status = 70;
  }
  postMessage({ status: status, ms: performance.now() - begun });
};
