// The page's own part (index.html): the menu of examples, the two boxes, Run and Stop, and what a run shows.  The runs
// themselves are runner.js; what is said where a script lacks is in index.html itself.
"use strict";
const $ = (id) => document.getElementById(id);
const MOST_SHOWN = 1000000;         // the characters of an output that the page shows: beyond, it only says so
const MOST_PLACES = 100;            // the positions of a run's diagnostics that are buttons: the others are text, and the page says so
const MEANING = {
  0: "the program ran to its end", 1: "the program failed", 3: "the program was refused",
  70: "something the program used is not available here", 71: "the program ran out of memory or of stack", 72: "a deadlock"
};

let runner = null, loaded = null;        // the example in the boxes, as it was before a change of the visitor's
let shown, waiting, cut, places, timer = null;   // by stream: the characters taken, the text not shown yet
let ran = null;                          // the lines of the program that was run: a position is one of theirs
let stopped = false, toRun = false;      // the last run was stopped; the keyboard was on a button that went with the run

function begin() {
  clear();
  for (const x of PA68_EXAMPLES) $("example").append(new Option(x.title, x.name));
  $("version").textContent = PA68_VERSION;
  load(PA68_EXAMPLES[0].name);
  $("example").onchange = () => {
    if (changed() && !confirm("The example replaces the program and the input that you have changed.")) $("example").value = loaded.name;
    else load($("example").value);
  };
  $("run").onclick = run;
  $("stop").onclick = stop;
  $("retry").onclick = () => { say("Loading the interpreter…"); allow("loading"); runner.load(); };
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" && e.key !== " ") return;
    const start = e.key === "Enter" && (e.ctrlKey || e.metaKey), again = e.repeat && e.target.tagName === "BUTTON";
    if (start || again) e.preventDefault();   // (a key held down repeats: Run would hand its place to Stop, and Stop to Run)
    if (start && !e.repeat) run();
  });
  addEventListener("beforeunload", (e) => { if (changed()) { e.preventDefault(); e.returnValue = true; } });   // (the browser asks: nothing is kept)
  runner = new PA68Runner({
    ready() { say(stopped ? "Stopped. Ready." : "Ready."); allow("ready"); },
    failed(why) { say("The interpreter did not load: " + why); allow("failed"); },
    text(fd, text) {                // what is written is shown ten times a second at most
      const room = MOST_SHOWN - shown[fd], n = characters(text);
      if (n > room) { cut = true; text = first(text, room); }
      shown[fd] += Math.min(n, room);
      waiting[fd] += text;
      if (timer === null) timer = setTimeout(show, 100);
    },
    ended(status, ms) {
      show("whole");
      say("Exit status " + status + (MEANING[status] ? ": " + MEANING[status] : "") + " (" + (ms / 1000).toFixed(1) + " s)." +
          (cut ? " The output is longer than what is shown." : ""));
      $("limit-reached").hidden = status !== 71;
      allow("ready");
    }
  });
}

function say(text) { $("status").textContent = text; }

// how many characters text has, and its first n (one beyond U+FFFF is two units of a string)
function characters(text) { return text.length - (text.match(/[\ud800-\udbff][\udc00-\udfff]/g) || []).length; }
function first(text, n) {
  let at = 0;
  for (; n > 0; n--) at += text.codePointAt(at) > 0xffff ? 2 : 1;
  return text.slice(0, at);
}

// which buttons there are; the keyboard's place goes from Run to Stop and back (a button that is disabled loses it)
function allow(state) {
  const at = document.activeElement;
  if (at === $("stop")) toRun = true;
  $("run").disabled = state !== "ready";
  $("stop").disabled = state !== "running";
  $("retry").hidden = state !== "failed";
  if (state === "running" && at === $("run")) $("stop").focus();
  if (state === "ready" && toRun) { toRun = false; if (at === document.body || at === $("stop")) $("run").focus(); }
}

function show(whole) {
  if (timer !== null) { clearTimeout(timer); timer = null; }
  for (const fd of [1, 2]) {
    let text = waiting[fd];
    // (a position whose digits may go on with the next text waits for it)
    const open = fd === 2 && whole !== "whole" ? text.search(/program\.a68[:\d]*$/) : -1;
    waiting[fd] = open < 0 ? "" : text.slice(open);
    if (open >= 0) text = text.slice(0, open);
    if (text === "") continue;
    if (fd === 1) $("output").append(text); else { $("diagnostics-part").hidden = false; $("diagnostics").append(...withPlaces(text)); }
  }
}

function clear() {
  if (timer !== null) { clearTimeout(timer); timer = null; }
  shown = { 1: 0, 2: 0 }; waiting = { 1: "", 2: "" }; cut = false; places = 0;
  $("output").textContent = $("diagnostics").textContent = $("place-gone").textContent = "";
  $("diagnostics-part").hidden = $("places-bound").hidden = $("limit-reached").hidden = true;
}

// a diagnostic, with the positions in the program (program.a68:LINE:COLUMN) as buttons that lead there, up to MOST_PLACES
function withPlaces(text) {
  const parts = [], position = /program\.a68:(\d+):(\d+)/g;
  let from = 0;
  for (let m; (m = position.exec(text)) !== null; from = position.lastIndex) {
    if (places === MOST_PLACES) { $("places-bound").hidden = false; break; }
    places++;
    const button = document.createElement("button"), line = +m[1], column = +m[2];
    button.type = "button"; button.className = "place"; button.textContent = m[0];
    button.onclick = () => goTo(line, column);
    parts.push(text.slice(from, m.index), button);
  }
  parts.push(text.slice(from));
  return parts;
}
// (a line that has been changed since the run, or another example's, is not the one the diagnostic means)
function goTo(line, column) {
  const box = $("source"), lines = box.value.split("\n"), text = lines[line - 1] || "";
  const there = ran !== null && ran[line - 1] === lines[line - 1];
  $("place-gone").textContent = there ? "" : "The program has been changed since this run: line " + line + " is another one now.";
  if (!there) return;
  const begin = lines.slice(0, line - 1).reduce((n, l) => n + l.length + 1, 0);
  // (a column counts characters; the box counts in units of UTF-16)
  const from = begin + first(text, Math.min(column - 1, characters(text))).length;
  box.focus();
  box.setSelectionRange(from, begin + text.length);
  box.scrollTop = Math.max(0, (line - 5) * parseFloat(getComputedStyle(box).lineHeight));
}

function run() {
  if (runner.state !== "ready") return;
  const results = [$("diagnostics-part"), $("limit-reached")], lost = results.some((part) => part.contains(document.activeElement));
  if (lost) $("run").focus();       // (what the keyboard is at goes with the last run's results)
  clear();
  stopped = false;
  say("Running…");
  const args = [$("dialect").value, $("overflow").checked ? "" : "--check=no-overflow"].filter((a) => a !== "");
  ran = $("source").value.split("\n");
  runner.run({ source: $("source").value, input: $("input").value, args: args });
  allow("running");
}
function stop() {
  if (!runner.stop()) return;
  show("whole");
  stopped = true;
  say("Stopped.");
  allow("loading");
}

// whether the visitor has changed what the example brought
function changed() { return $("source").value !== loaded.source || $("input").value !== loaded.input; }

// the menu holds the files of web/examples in the order of its menu.txt (examples.js, written by gen_page.py)
function load(name) {
  const mine = loaded !== null && changed();
  loaded = PA68_EXAMPLES.find((x) => x.name === name);
  $("example").value = name;        // (a browser may restore the menu alone on a reload)
  put($("input"), loaded.input, mine);
  put($("source"), loaded.source, mine);   // (the last change is what Undo takes back first)
  $("dialect").value = "";
  $("overflow").checked = true;
  $("source").scrollTop = 0;
  ran = null;                       // (a run that still goes on is another program's)
  if (runner !== null && runner.state !== "running") clear();
  if (runner !== null && runner.state === "ready") say("Ready.");
}
// a new text for a box; where the old one was the visitor's own, the browser's Undo brings it back
function put(box, text, undo) {
  const at = document.activeElement;
  if (undo) { box.focus(); box.select(); document.execCommand(text === "" ? "delete" : "insertText", false, text); at.focus(); }
  if (box.value !== text) box.value = text;
}

// (index.html's own script has said it where a script lacks; a server's policy may forbid that one: then nothing lacks)
if (typeof notLoaded === "undefined" || !notLoaded.said) begin();
