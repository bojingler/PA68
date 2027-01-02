# How devices are checked

For whoever changes the layer of devices. [Validation](../validation.md) has the other checks.

## Without a device: `make check-vec`

| Tool | What it holds |
|---|---|
| `tests/native/vec_sim_test.c` | the simulated device by itself |
| `tests/native/sched_lost_test.c`, `sched_lostmove_test.c` | the scheduler at a loss, and at a move that meets one |
| `tests/native/devthread_test.c` | a loop's body on the thread of the simulated device |
| `tests/native/hand_lists_test.c` | the texts of loops that are handed routines, asked for by eight threads at once and beyond every bound: one text for a list, the bounds met exactly, every refusal counted |
| `tests/native/learn_test.c` | what a loop learns from its turns (`rt/c/pa68vec_learn.h`): the sum of all is held to the better side's, over tables of true times; and the bounds of its first iterations (`rt/c/pa68par_look.h`) |
| `tests/native/devsteps_test.c` | [how far a device has come](backends.md#how-far-a-device-has-come): the table of events against a model, and what each driver's backend counts through its stand-in, whoever waits |
| `tests/native/vecmarks_test.c` | what the layer takes from a launch's marks, over more iterations than a program of the tests has |
| `tests/native/vec_log_test.c` | that the log has whole lines and its last one |
| `tests/native/nap_test.c` | [the naps of whoever waits](backends.md#waiting-for-a-launch), and the thread's timer slack behind them |
| `tests/native/vechook_test.c` | the handler for faults: it asks the layer first, and a fault of nobody's still ends the program |
| `tests/native/ptxbody_test.c` | the stand-in's interpreter of PTX: each form against the value it has on a device, and a form it does not know |
| `tests/tools/vecformat-check.py` | a table of generators in an older or an unknown format |
| `tests/native/told_test.c` | the lines of [`verify`](verify.md) at the end of a program: once, whichever way it ends, and without waiting for a lock or asking for storage |
| `tests/native/second_test.c` | the second computation of a loop under `verify`: which iterations, into which row, and that an outer loop's cost has none of its time |
| `tests/tools/devices-check.py` | attaching, selectors, facts' files, budgets, placement, refusals, lies; the proof of CUDA's call for pages without their contents; no process is left behind, and no driver's library is opened |
| `tests/tools/vec-check.py` | the programs of `tests/vec` under many records and settings: the output of the reference interpreter, and the report says where the work went |
| `tests/tools/fork-check.py` | a fork: every child ends, calls no driver, and has no row that lay in shared memory. With `fork_held=yes` in `PA68_VEC_TUNE` the child finds the layer's locks taken |
| `tests/tools/vecdriver-check.py` | the same as `vec-check.py` with [the stand-ins for the drivers](backends.md#drivers-for-the-tests) |
| `tests/tools/losses-check.py` | a device lost, or its context ended by a kernel, behind every call of the driver: a run ends as without the device, or says that it was lost, and no loss that a call told is passed over |
| `tests/tools/vecloops-check.py` | [the loops of the verification](backends.md#the-loops-that-it-runs): nothing that a loop's text may have is missing from them; their list is `tests/vec/vecloops.txt`; as a program they are right on every engine |
| `tests/tools/wrongdev-check.py` | [a device that does one thing wrongly](backends.md#one-wrong-operation), for every form of an instruction: the verification tells it, and takes away what is not exact and no more |
| `tests/tools/heard-check.py` | the source of the two backends: no answer of a driver's passes [unheard](backends.md#every-answer-is-heard) |
| `tests/tools/verify-check.py` | [`verify`](verify.md): right devices, one wrong bit in every launch in turn, the last line at every end, lost devices; and that the word moves no work: the log is the same with it and without |
| `tests/tools/devtext-check.py` | the texts of loops' bodies; what a loop needs of a device, read from its two texts alone; and the profile that a loop's entry carries in the native text |
| `tests/tools/hand-check.py` | loops and the routines they are handed in objects compiled apart, with `--vec` and without it, and with checks of their own on either side |
| `tests/tools/apart-check.py` | bodies that have operations of a module compiled apart beside the program's own, each with other checks: a device's run ends as the host's |
| `tests/native/hand_texts.c` | puts texts of loops and routines together for `devtext-check.py` and `ptxbody-check.py`, and compares the longer record with what was captured, value by value |
| `tests/tools/vecreport-check.py` | that [the words of the report](report.md) are explained; it is in `make check-codes` |
| `tests/tools/devwide-check.py` | the texts' functions of bits, of 128-bit values and of powers, by themselves, against the processor's: the ends of the words, made dividends, every distance of a shift, exponents on both sides of 0. Every instruction of the PTX runs |
| `tests/tools/bodyfail-check.py` | the operations of a body that fail on the host for some operand: the device marks that iteration and no other, and the failure is the host's |
| `tests/tools/sched-check.py` | [every decision of the scheduler](scheduler.md#the-judge-of-the-log), made again from the log |
| `tests/tools/schedscale-check.py`, `schedcost-check.py` | the scheduler's own work, and what it gains on the simulated clock |
| `tests/tools/readycost-check.py` | what an operation pays with nothing attached |
| `tests/tools/declinecost-check.py` | what a loop pays that every device declines |

### Generated programs

`make check-vecfuzz` runs programs with loops of every kind on the simulated devices and on the stand-ins, and holds
where each body went ([Loops on devices](../validation/generated.md#loops-on-devices)). `make fuzz PROFILE=vec` makes
others.

### Losses

`vec-check.py` loses the device at every move and every launch of the programs in `tests/vec/plans`, with a backend that
knows what it held and with the belief alone. The outcome must be the same.

### Whether a loop is offered

A loop is offered where its first chunk, which the host computes, leaves enough work. That depends on how fast the host is at
the moment. A test that waits for an offer therefore fixes what decides it: `PA68_MEASURE_NS`, `PA68_CHUNK_NS`.

In `vec-check.py` and `vecdriver-check.py` every program with a `DPAR FOR` has fixed times, unless its configuration gives
the reason why not (`times=`).

`--sweep` holds what has none: each run is made with loops that look cheap and with loops that look dear, and no verdict
may change. `make check-vec-sweep`, a step of the nightly matrix, makes it.

### A call that goes wrong

`make check-vec-kth`, a step of the nightly matrix too, has the stand-ins refuse, fail, lose or never end the first call
of a kind, then the second, and so on.

The loops run on two devices with memory of their own. The host has every row then. So the output is the
host's whatever goes wrong, and the judge of the log holds every decision.

### What the model decides

How many turns of a loop each side gets is asked with [a modelled clock](place.md#a-clock-for-the-tests), and the count is
exact.

With the real clock the answer depends on what the host measured. A fresh page, or a processor lost for a moment, makes a
cheap loop look dear.

A test of that answer has a first chunk in which such a thing is little, and a `margin=` that keeps the two answers far apart.

### The programs

| Directory in `tests/vec` | What it has |
|---|---|
| `offer` | operations of the library, and their failures |
| `plans`, `sched` | many computations beside each other, losses, budgets |
| `split` | divided computations |
| `bodies`, `late` | loops, on one device and on two, and launches that are given up |
| `verify` | ends of every kind, results of every width, loops and operations in turn |
| `devices` | for `devices-check.py`: rows that come home before a C function is called, structures with files, arenas taken and given back, an end at once |
| `mod` | modules with generators, for the tables of sites |
| `records` | [the simulated devices](simulated.md#record-files) |
| `cpath` | programs through C |
| `fork` | programs that fork, or whose C library does |

### Others

- `tests/gc/vec_*.a68` run under the collector's stress and poison modes, with few and with many workers.
- `tests/repl/vec*` keep rows across the inputs of a session.
- `tests/effects/lend_formula.a68` holds which operands reach an operation as they lie.
- `tests/limits/recursion_vec.a68` recurses without an end, with a device attached and without: the end of a stack stays
  one.
- `PA68_VEC_SITES=scramble` reads the table of sites wrongly on purpose: the table is a hint, so no value may change.

## Co-execution: `make check-coexec`

`tests/tools/coexec-check.py` times divided computations on a simulated device that sleeps the time of its record. Where
neither side is far slower than the other, the divided run must gain.

The model must divide most of the offers, and the idle workers must be called and come. An offer that it keeps whole
because the division before it was late is not counted.

An offer during which its threads waited for a processor gives no time.

Where the device is far slower, everything goes to the host, and the instructions of that decision are counted.

`tests/native/help_test.c` holds the pool's helped computation (`make check-workers`).

### What a division costs

`pa68devices` says it, for the device's record. Where other programs hold the processors, the figure can come out too large,
and with it the model rightly divides nothing.

So the check asks for the figure again, and bounds it in the record. Where it stays beyond the bound, the check says
[NOT HAD](../validation/rules.md#a-figure-that-cannot-be-had).

## With the devices of the machine: `make check-vec-device`

It is no part of the whole check, because one call that a driver does not end can stop a machine's work. Where no device
attaches, it says "not tried".

- `vecdriver-check.py` runs the programs with the real drivers.
- The kernels and programs run under `compute-sanitizer`
  ([The CUDA Toolkit as a judge](backends.md#the-cuda-toolkit-as-a-judge)).
- `coexec-check.py --cuda` holds that the model's choice is not worse than the faster side.

`make fuzz-vec-device` runs generated programs there, one at a time, and is started by hand only
([The devices of the machine](../validation/generated.md#the-devices-of-the-machine)).

### The scheduler on a device

`tests/tools/devcost-check.py` compares runs with the scheduler and with the driver alone:

- a row that is summed again and again;
- operations whose results the host reads in part;
- a `VEC` row that only the host uses, against the same row on the heap.

## Rules for work on a device

- A device's facts are measured, never assumed. After a new driver, measure them again.
- A probe of a capability runs in a child with a time limit.
- What a stand-in does must have been seen on a device first.
- Shapes that go beyond a buffer are tried on the stand-ins only.
