# parts.sh - for a recipe that runs parts of itself side by side:  . tools/parts.sh; part COMMAND... > LOG 2>&1; n=$!; ... wait $n
# A shell that is no terminal's starts such a part with the interrupt ignored, and make tells the recipe's shell alone that it
# is to end: without this a part went on, with every program below it.  Here whatever ends the recipe (the terminal's
# interrupt, make's own end, the recipe's exit) ends the parts that still run, and everything below them: a check tool starts
# each program in a session of its own, so the processes are found by their parents.  Every part runs in the background, the
# recipe waits for it: a shell that has a part in the foreground hears a signal when that part has ended.
# The parts share a directory for their temporary files, which goes with the recipe (tests/tools/parts-check.py)
parts_tmp=$(mktemp -d "${TMPDIR:-/tmp}/pa68parts.XXXXXX") || exit 1
part () { TMPDIR=$parts_tmp "$@" & }
end_tree () { # a process and everything below it: each is halted before its children are read, so none is started behind the look
  local child
  kill -STOP "$1" 2> /dev/null || return 0
  for child in $(pgrep -P "$1"); do end_tree "$child"; done
  kill -TERM "$1" 2> /dev/null; kill -CONT "$1" 2> /dev/null
}
end_parts () {
  local p
  trap '' HUP INT TERM
  for p in $(jobs -pr); do end_tree "$p"; done
  wait
  rm -rf "$parts_tmp"
}
trap end_parts EXIT
trap 'exit 143' HUP INT TERM   # (bash does what the EXIT trap says at such an end too, but its manual does not promise it)
