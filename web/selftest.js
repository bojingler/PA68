// The self-test: programs run through runner.js and worker.js as the page runs them, and what each must come to.  One
// text for two hosts: selftest.html in a browser, and the check under Node (tests/tools/webpage-check.js), which has a
// Worker of its own.  PA68SelfTest (say, whole) calls say (line) for every case and yields the number of cases and of
// failures; whole adds the run that fills the 4 GiB a program may have, which a visitor's machine is spared.
"use strict";
async function PA68SelfTest(say, whole) {
  let cases = 0, failures = 0;
  const heard = [], wanted = [];      // the events of the runner, and who waits for one
  let written;                        // what the run wrote, by stream
  const tell = (event) => { if (wanted.length > 0) wanted.shift()(event); else heard.push(event); };
  const next = () => heard.length > 0 ? Promise.resolve(heard.shift()) : new Promise((r) => wanted.push(r));
  const runner = new PA68Runner({
    ready() { tell("ready"); }, failed(why) { tell("failed: " + why); },
    text(fd, text) { written[fd] += text; if (fd === 1 && written[1] === "begun\n") tell("begun"); },
    ended(status) { tell(status); }
  });
  const begin = (source, input, args) => { written = { 1: "", 2: "" }; return runner.run({ source: source, input: input, args: args }); };
  async function run(source, input, args) {
    begin(source, input, args);
    let status = await next(); if (status === "begun") status = await next();
    return { status: status, out: written[1], err: written[2] };
  }
  function judge(what, wrong) {       // wrong: "" or what is not as it must be
    cases++;
    if (wrong) failures++;
    say((wrong ? "FAIL " : "ok   ") + what + (wrong ? ": " + wrong : ""));
  }
  // the outcome of a run: the status, the whole output, and the whole of the diagnostics or a part of them
  function compare(got, status, out, err, part) {
    if (got.status !== status) return "status " + got.status + " for " + status + "; " + got.err;
    if (got.out !== out) return "the output is " + JSON.stringify(got.out);
    if (part ? !got.err.includes(err) : got.err !== err) return "the diagnostics are " + JSON.stringify(got.err);
    return "";
  }

  const loaded = await next();
  judge("the interpreter is loaded", loaded === "ready" ? "" : loaded);
  if (loaded !== "ready") return { cases: cases, failures: failures };

  for (const x of PA68_EXAMPLES) {
    const got = await run(x.source, x.input), must = PA68_EXPECTED[x.name];
    judge("example " + x.name, /not available here/.test(got.err) ? "it meets a refusal: " + got.err : compare(got, must.status, must.out, must.err));
  }

  const print = (list) => "BEGIN print ((" + list + ", new_line)) END";
  judge("the same program twice", compare(await run(print("whole (6 * 7, 0)")), 0, "42\n", "") || compare(await run(print("whole (6 * 7, 0)")), 0, "42\n", ""));
  judge("no input: its end comes at once", compare(await run(PA68_EXAMPLES.find((x) => x.name === "statistics").source, ""), 0, "no numbers\n", ""));
  judge("characters beyond ASCII", compare(await run(print('REPR 65279, "Grüße, 68 €", REPR 8364, REPR 120143'), ""), 0, "\ufeffGrüße, 68 €€\u{1d54f}\n", ""));
  judge("a line longer than one write, of characters of three bytes", compare(await run(print('"€" * 30000')), 0, "€".repeat(30000) + "\n", ""));
  judge("a program that is refused", compare(await run('BEGIN INT i = "a"; SKIP END'), 3, "", "program.a68:1:", true));

  const word = "BEGIN MODE PURE = INT; PURE x = 3; print ((whole (x, 0), new_line)) END";
  judge("PURE is a word of PA/68", compare(await run(word), 3, "", "error E-", true));
  judge("and none of the Report's (--report)", compare(await run(word, "", ["--report"]), 0, "3\n", ""));
  const gnu = 'BEGIN puts ("from GNU Algol 68\'\'s prelude\'n") END';
  judge("puts is no routine of PA/68", compare(await run(gnu), 3, "", "error E-", true));
  judge("but one of --gnu", compare(await run(gnu, "", ["--gnu"]), 0, "from GNU Algol 68's prelude\n", ""));
  const over = 'BEGIN INT k := max_int; k +:= 1; print (((k < 0 | "it wrapped" | "no"), new_line)) END';
  judge("integral overflow is a failure", compare(await run(over), 1, "", "F-integral-overflow", true));
  judge("or wraps (--check=no-overflow)", compare(await run(over, "", ["--check=no-overflow"]), 0, "it wrapped\n", ""));

  judge("LONG REAL is refused", compare(await run("BEGIN LONG REAL x = LONG 1.5; print (x) END"), 70, "", "LONG REAL is not available here", true));
  // (a program that shares the browser's process may have set the processor to take such numbers for 0: PA/68 does not)
  judge("the least numbers of REAL are kept, not taken for 0", compare(await run('BEGIN REAL x := 1; TO 1074 DO x /:= 2 OD; REAL y := x; TO 1074 DO y *:= 2 OD; print (((x > 0 | "kept" | "taken for 0"), (y = 1 | ", exact" | ""), new_line)) END'), 0, "kept, exact\n", ""));
  judge("LONG INT is there", compare(await run(print("whole (long_max_int, 0)")), 0, "170141183460469231731687303715884105727\n", ""));
  judge("a C function is not there", compare(await run('BEGIN PROC (INT32) INT32 c_abs = NEST C "abs"; print (c_abs (SHORT 1)) END'), 70, "", "is not among the symbols", true));
  const keep = 'BEGIN FILE f; IF open (f, "kept.txt", stand_in_channel) = 0 THEN print (("it is there", new_line)) ELSE print (("no such file", new_line)) FI;' +
    ' establish (f, "kept.txt", stand_out_channel, 1, max_int, max_int); put (f, ("a line", new_line)); close (f);' +
    ' STRING s; open (f, "kept.txt", stand_in_channel); get (f, s); close (f); print ((s, new_line)) END';
  judge("a file is written and read again", compare(await run(keep), 0, "no such file\na line\n", ""));
  judge("and is gone in the next run", compare(await run(keep), 0, "no such file\na line\n", ""));
  judge("TMPDIR names a directory that is there", compare(await run('BEGIN STRING d = getenv ("TMPDIR"); FILE f; puts (d + REPR 10); print ((whole (establish (f, d + "/x", stand_out_channel, 1, 1, 1), 0), new_line)) END', "", ["--gnu"]), 0, "/tmp\n0\n", ""));

  judge("200 brackets deep", compare(await run(print("whole (" + "(".repeat(200) + "7" + ")".repeat(200) + ", 0)")), 0, "7\n", ""));
  // (20000 brackets: whether the parser's limit or the stack's comes first is the engine's affair; the next run is not)
  const deep = await run(print("(".repeat(20000) + "7" + ")".repeat(20000)));
  judge("too deep is said", deep.status === 71 || deep.status === 3 ? "" : "status " + deep.status);
  judge("and the next run works", compare(await run(print("1 < 2")), 0, "T\n", ""));
  judge("a row that cannot be had", compare(await run("BEGIN HEAP [1 : 2 ** 40] INT; SKIP END"), 71, "", "F-resource-exhaustion", true));
  judge("a run that cannot begin is said", compare(await run(undefined), 70, "", "could not run the interpreter", true) || compare(await run(print("5 = 5")), 0, "T\n", ""));
  if (whole) {
    judge("memory that runs out", compare(await run("BEGIN [1 : 1000] REF [] INT r; INT k := 0; DO r[k +:= 1] := HEAP [1 : 1000000] INT OD END"), 71, "", "out of memory", true));
    judge("and the run behind it", compare(await run(print("whole (2 ** 10, 0)")), 0, "1024\n", ""));
  }

  // Stop: an endless loop is ended where it is, nothing more is heard of it, and the interpreter is there again
  const endless = 'BEGIN print (("begun", new_line)); INT k := 0; DO k := (k = 9 | 0 | k + 1) OD END';
  begin(endless);
  const first = await next();
  judge("an endless program begins", first === "begun" ? "" : "event " + first);
  judge("nothing runs beside it", runner.run({ source: print("1") }) === false ? "" : "a second run was taken");
  judge("Stop ends it", runner.stop() === true && runner.state === "loading" ? "" : "state " + runner.state);
  const again = await next();
  judge("and the interpreter is there again", again === "ready" && written[1] === "begun\n" && written[2] === "" ? "" : again + " " + written[1] + written[2]);
  judge("Stop where nothing runs", runner.stop() === false && runner.state === "ready" ? "" : "state " + runner.state);
  judge("a run after Stop", compare(await run(print("whole (68, 0)")), 0, "68\n", ""));
  begin(print("1")); runner.stop();
  const third = await next();
  judge("Stop right behind Run", third === "ready" && written[1] === "" ? compare(await run(print("whole (69, 0)")), 0, "69\n", "") : third + " " + written[1]);
  runner.worker.terminate();
  return { cases: cases, failures: failures };
}

if (typeof document !== "undefined" && (typeof notLoaded === "undefined" || !notLoaded.said)) {
  const line = (id, text) => { document.getElementById(id).append(text); };
  PA68SelfTest((text) => line("cases", text + "\n"), new URLSearchParams(location.search).has("whole")).then(
    (r) => { document.getElementById("verdict").textContent = r.failures === 0 ? "ok: " + r.cases + " cases" : "FAILED: " + r.failures + " of " + r.cases + " cases"; },
    (e) => { document.getElementById("verdict").textContent = "FAILED: " + e; });
}
