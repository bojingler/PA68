# How the checks themselves behave

For whoever writes a check, or wonders why a program was ended. These are the rules every check tool keeps. What each
target holds is in [Validation](../validation.md).

## Files

### The source tree

A check writes nothing into it, not even a file's own text: a new time stamp makes the next `make` build the compiler
again, under whatever runs beside it.

What a check generates lies in a temporary directory or in the build directory.

### Scratch files of programs

Every run has a `TMPDIR` of its own, which is removed afterwards. A test takes a scratch file's name from
`getenv ("TMPDIR")`, never a fixed one in `/tmp`.

### Files beside a test

| File | Content |
|---|---|
| `NAME.out` | the expected standard output |
| `NAME.diag` | the expected standard error |
| `NAME.status` | the expected status, where it is not 0 |
| `NAME.in` | the standard input |
| `NAME.flags` | switches |
| `NAME.env` | for a transcript of `tests/repl`: its environment, a `NAME=VALUE` a line |
| `NAME.left` | what the program, or the session of a transcript, leaves in its `TMPDIR`: a line `== NAME` for each file, and its text |

### Tests that the browser's engine refuses

A new test that [the browser's configuration](../web.md) cannot run gets a line in `tests/web/refused.txt`, with the
kind of its failure. `LONG REAL` and functions of C are the usual reasons.

## Running programs

### Time

Every run has a time limit, which ends the whole process group (`tests/tools/limited.py`). A program that does not end
is a failure of that program.

### Side by side

A tool that runs many programs runs them side by side (`--jobs`), each in a directory of its own, and reports in the
order of the names.

`CHECK_JOBS` is the number for the corpora, and `FIXPOINT_JOBS` that for the fixpoints, whose compilations are large.

### Parts of one recipe

A recipe that runs parts of a check side by side starts them through `tools/parts.sh`. Whatever ends the recipe, an
interrupt included, ends its parts and everything that they started.

`tests/tools/parts-check.py`, in `check-limits`, holds this, and that no recipe starts a part in another way.

### The two halves

`check-one` and `check-two` may run at once. That works because

- a target writes only files of its own in the build directory;
- what both need is made before they start (`make all`).

A new target goes into one of the lists `CHECKS_ONE` and `CHECKS_TWO` in the Makefile. The halves should take about the
same time.

A target that writes where another one or `make fuzz` writes goes into the same half as that one.

### Lists

- The Makefile's `ALL_MODULES` lists the compiler's modules (`make print-modules`). No tool keeps a copy.
- A program in an allow list is run, and its verdict is ignored. A line that begins with `!` names one that is not run
  at all.

## A tool that dies

A tool that ends on a fault of its own says nothing about the program. A harness runs it once more and prints a line
`FLAKE`. Whoever reads the log looks at such a line.

What counts as a fault of its own (`limited.tool_crashed`):

- the bootstrap compiler's own runtime check;
- an internal error of the C compiler;
- the assembler refusing the text of the C compiler, but never the native engine's text.

`tests/tools/flake-check.py` tries all of it with a `cc` made for the purpose.

## Stacks

### The limit of the recipes

Every program that a recipe starts has a stack limit, never an unlimited stack (`tools/limits.sh`, `PA68_STACK_KB`). So
a recursion without an end ends by itself and does not take the machine's memory.

### The tools' own limit

A tool of the bootstrap stage asks for the same limit when it starts (`src/sysio/ownstack.c`), or for the hard limit
where that is lower.

Where the limit had to grow, the program executes itself once more. The system lays out the address space from the limit
it finds then; a limit raised in place holds only by chance.

### Threads

The C library gives a thread that names no stack size the whole limit. So the thread pools of the check tools name a
small size, and the runtime's workers name theirs.

### What a user has

The checks run under a large limit, and a user's shell gives a small one. `tests/tools/byhand-check.py` therefore runs
the tools under a shell's limit, and the README's lines as they stand.

A new program of the bootstrap stage goes into `PROGRAMS`, and a line that a reader is told to type goes into that block
of the README or into the check.

## Memory

### The watcher

A tool that imports `limited` has a thread that looks at the resident memory of every program it started, with
everything below it. `make check-limits` refuses a tool that starts programs and does not import it.

A tool that starts whole checks (`matrix.py`) has no watcher.

### When a program is ended

| Rule | Variable |
|---|---|
| it holds more than the limit for one program | `PA68_CHECK_MEM_GIB`: 64 unless set, 0 for no limit |
| the memory left is below the reserve, and it is the largest one running | `PA68_CHECK_RESERVE_GIB`: a sixteenth of the memory unless set, 0 for none |

The next largest follows until the reserve is whole again. Small programs are never ended for the reserve.

The memory is that of the machine, or of the tightest control group around the tool.

### What is reported

The program is named with its size and the rule, and its outcome is `memory`. `PA68_CHECK_MEM_VERBOSE=1` lists the
largest programs that a tool saw.

### Why the system's data limit is no default

It counts address space, and the parallel runtime reserves much of that for each worker. `PA68_DATA_KB` sets one for a
run that wants it.

### What the watcher does not see

- Files in a temporary directory that is memory. They lower what is left, so the second rule acts.
- The compilers that a recipe starts itself.

## Checks that bound a cost

### Count what can be counted

Page faults, resident sets, allocations and instructions do not depend on what else the machine does. Where a count can
hold the property, use it.

Most costs are such: a copy at every call, a kernel that is not taken, a park at every callback.

| Figure | Where it comes from |
|---|---|
| the instructions of a stretch of a program, the locked ones among them, its calls of the system | `tests/tools/steps.py`: the processor stops behind every instruction |
| the work of a tool of the bootstrap stage | the tools of `make counted`, which count the basic blocks they pass (`tests/native/blocks.c`) |
| page faults and the largest resident set | `wait4`, as in `tests/tools/toolcost-check.py` |
| the processor time of each thread | `/proc/PID/task/TID/schedstat`, as in `tests/tools/sessionwait-check.py` |

A count does not see an instruction that has become slower. A time does, but it moves with every program that wants the
memory too.

### Checks that bound a time

Some costs are no count: whether two threads run at once, or what a start spends in the system. Such a check compares
two runs that see the same load, one behind the other.

It turns their order from round to round, and bounds the median of their ratio or difference over the rounds
(`tests/tools/timed.py`). The least time of either side, taken at different moments, moves with whatever runs beside the
check.

### Where a round is beyond the bound

A check is done where each of its first rounds is within the bound. Otherwise it makes all its further rounds, and
judges all of them together, the first ones too. It is never repeated until it passes.

### A figure that cannot be had

A check that cannot have its figure prints `NOT HAD name: why`. That is neither a pass nor a failure of the code. The
nightly's report counts such lines.

The reason never comes from the figure. The processor does not stop behind an instruction, or the program's threads
stood ready without a processor for a good part of their time.

Or the reference run beside it was itself far slower than at its best. Then only a miss close to the bound is excused.

### A bound must bite

The build without the improvement must fail the bound. Show that when the check is written: alone and beside other work,
with the mildest form of the defect that matters.

## Reading a resident set

### What the system tells

The largest resident set that `wait4` and `getrusage` give is counted for each processor in batches. It is short for
programs with many threads, and never long. It is never less than that of the process that started the program.

### What to use

- For one thread, the system's figure.
- For many, the collector's own count of its pages (`PA68_GC=resident`), or page faults, which are counted exactly.

A count that follows a program's schedule may only be bounded by what no schedule can bring a correct build to.

## Testing a check

A check tool has a `--self-test`, or a test of its own, that shows it texts with one fault each. So a check that has
stopped looking is seen.
