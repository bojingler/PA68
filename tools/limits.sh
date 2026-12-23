#!/bin/bash
# limits.sh - the shell of the Makefile's recipes. Every program a recipe starts (a compiler, an engine, a test
# program, a check tool and whatever that starts) inherits a stack limit from here, so that one that recurses
# without an end fails where it does no harm instead of taking the machine's memory:
#   PA68_STACK_KB   the stack, 8 GiB unless set (the largest legitimate run, the stage-0 compiler on the compiler,
#                   needs 0.36 GiB; the tools used to run with no limit at all, and a recursion without an end then
#                   fills the machine: 120 GiB in half a minute, measured)
#   PA68_DATA_KB    a data limit (heap and private mappings), only when set. It cannot be a default: the system
#                   counts address space, not memory in use, and a program of the parallel runtime reserves 1.25 GiB
#                   of it for every worker (256 MiB of stack, 1 GiB of data stack, touched as needed): 160 GiB at
#                   128 workers. An allocation without an end is ended by the watcher of the check tools, which
#                   adds up the memory a program has in use (tests/tools/limited.py; doc/validation.md)
# A limit the system does not let this shell set stays as it is. doc/validation/rules.md, "How the checks themselves behave".
ulimit -s "${PA68_STACK_KB:-8388608}" 2>/dev/null
[ -n "$PA68_DATA_KB" ] && ulimit -d "$PA68_DATA_KB" 2>/dev/null
exec /bin/bash "$@"
