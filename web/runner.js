// The runs of the page: it loads the interpreter and the files of the standard environment and of the library once, starts a
// worker (worker.js) with them, passes on what the worker sends, and ends the worker for Stop, also in the middle of a
// run.  What it has loaded it keeps: the worker behind a Stop is made from it, and nothing is loaded again.  Nothing here
// knows the page's elements: page.js, the self-test page and the check under Node (tests/tools/webpage-check.js) all run
// programs through this text.
//
//   const runner = new PA68Runner({ ready, failed, text, ended });
//     ready ()             the interpreter is there: a program may be run (also after Stop)
//     failed (why)         it could not be loaded: no program can be run
//     text (fd, text)      the program wrote text to the standard output (1) or the standard error (2)
//     ended (status, ms)   the run is over, with its exit status and its time in milliseconds
//   runner.run ({ source, input, args })   starts a run; false where one is going on or the interpreter is not there
//   runner.stop ()                         ends the run; nothing more is heard of it.  false where none is going on
//   runner.load ()                         behind a failure: loads what is still lacking
//   runner.state                           "loading", "ready", "running" or "failed"
//
// Every address it loads from has the release in it (PA68_RELEASE, files.js), as those of index.html have: a browser that
// kept the files of another release does not mix them with these.
"use strict";
class PA68Runner {
  constructor(on) {
    this.on = on;
    this.interpreter = null;          // the compiled module
    this.files = {};                  // name (PA68_FILES) -> bytes
    this.script = "";                 // the worker's address: a text the browser holds, or worker.js itself
    this.load();
  }
  address(name) { return name + "?release=" + PA68_RELEASE; }
  load() {
    const again = this.state === "failed";
    const bytes = async (name) => {
      try {
        const r = await fetch(this.address(name), again ? { cache: "reload" } : {});
        if (!r.ok) throw new Error(r.status + " " + r.statusText);
        return await r.arrayBuffer();
      } catch (e) { throw new Error(name + ": " + e.message); }
    };
    const script = async () => {
      const parts = await Promise.all(["pa68.js", "worker.js"].map(bytes));
      this.script = URL.createObjectURL(new Blob([parts[0], "\n", parts[1]], { type: "text/javascript" }));
    };
    const interpreter = async () => { this.interpreter = await WebAssembly.compile(await bytes("pa68run.wasm")); };
    const file = async (name) => { this.files[name] = new Uint8Array(await bytes(name)); };
    this.state = "loading";
    Promise.all([this.script || script(), this.interpreter || interpreter(), ...PA68_FILES.map((name) => this.files[name] || file(name))])
      .then(() => this.start(), (e) => this.fail(e.message));
  }
  start() {
    this.state = "loading";
    let worker;
    const lost = (why) => {           // (a server may forbid, by a policy of its own, a worker made of a text: then it is loaded by its name)
      if (worker !== this.worker) return;
      if (this.state === "loading" && this.script !== this.address("worker.js")) { this.script = this.address("worker.js"); this.start(); }
      else this.fail(why || "the worker did not start");
    };
    try { worker = this.worker = new Worker(this.script); } catch (e) { worker = this.worker = null; lost(e.message); return; }
    worker.onmessage = (e) => { if (worker === this.worker) this.heard(e.data); };   // (a message of a worker that was ended is late)
    worker.onerror = (e) => lost(e.message);
    worker.postMessage({ interpreter: this.interpreter, files: this.files });
  }
  heard(m) {
    if ("ready" in m) {
      this.state = "ready";
      this.on.ready();
    } else if ("status" in m) {
      this.state = "ready";
      this.on.ended(m.status, m.ms);
    } else {
      this.on.text(m.fd, m.text);
    }
  }
  fail(why) {
    this.state = "failed";
    if (this.worker) this.worker.terminate();
    this.on.failed(why);
  }
  run(program) {
    if (this.state !== "ready") return false;
    this.state = "running";
    this.worker.postMessage({ source: program.source, input: program.input || "", args: program.args || [] });
    return true;
  }
  stop() {
    if (this.state !== "running") return false;
    this.worker.terminate();
    this.start();
    return true;
  }
}
