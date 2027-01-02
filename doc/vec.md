# Vector storage and devices

`VEC` is the third generator of PA/68, beside `LOC` and `HEAP`. It means what `HEAP` means, and says that a device, such
as a graphics processor, may compute with the rows. `spec/vec.md` has the rules.

## Where to look

| You want to know | Document |
|---|---|
| how to use a device | this one |
| what the report of a program's devices says | [The words of the report](vec/report.md) |
| how a computation is offered to a device | [The offer of whole-row work](vec/offer.md#the-offer-of-whole-row-work) |
| how loops run on a device | [The bodies of DPAR FOR loops](vec/bodies.md#the-bodies-of-dpar-for-loops) |
| how a loop is given to a device or kept, and what it learns | [Where a loop runs](vec/place.md) |
| how a device and the processor share one computation | [Co-execution](vec/offer.md#co-execution) |
| where storage lies and when it moves | [The scheduler of shared memory](vec/scheduler.md) |
| how the drivers are used | [The OpenCL backend](vec/backends.md#the-opencl-backend), [The CUDA backend](vec/backends.md#the-cuda-backend) |
| how the processor checks what a device computes | [Checking a device](vec/verify.md) |
| how devices are simulated for the tests | [The simulated device](vec/simulated.md) |

## A first program

```algol68 program
ACCESS ROWS, PARALLEL
BEGIN
  INT n = 1000;
  VEC [1 : n] REAL a, b;
  FOR i TO n DO a[i] := i; b[i] := 0.5 OD;
  [] REAL c = a * 2.0 + b;
  print ((fixed (sum_real (c), 0, 1), newline))
END
```

```output
1001500.0
```

Without a device the program runs on the processor. With one, the text is the same:

```sh fragment
pa68nc --vec=cuda prog.a68 -o prog     # CUDA's devices, recorded in the program
PA68_VEC_VERBOSE=1 ./prog              # with a report at the end
PA68_VEC=none ./prog                   # on the processor alone
```

## What a program sees

### Values

Nothing but time. The values, the failures and the output are the same with every device and without one, to the bit.

### When a device is not usable

A device that cannot be loaded, was not verified, fails its verification or refuses memory is not used. The program does
not notice.
`PA68_VEC_VERBOSE=1` says why.

### The one failure of its own

A device can disappear while it holds the only copy of values that the program still holds. The program then ends with
`F-resource-exhaustion`, "the device that held these values was lost", and status 71.

#### A loss that is told late

CUDA's driver does not tell where a value lay, and may tell of a loss late. So a program may end though its values were
at home, and it may have read a wrong value before it ends.

#### The end of such a run

A run asks once more before it ends well. If a device was lost in whose shared memory it has worked, it ends with the
same class and status.

The message is then "a device on which this program computed was lost: what it has written may be wrong".

A run that has failed, or that names a status other than 0 itself, keeps its status.

With `cuda:copies` neither happens: every value is at home when its operation or loop is done. It costs the copies.

### Where devices are used

| Program | Devices |
|---|---|
| compiled natively (`pa68nc`), and the compiled session | with shared memory or with copies |
| compiled through C (`pa68cc`) | with copies, or directly where a device works on the host's own memory |
| on the reference interpreter | none: `VEC` is `HEAP` |

### Under WSL

Under WSL, the Linux inside Windows, a CUDA device has memory of its own alone. `VEC` storage stays in the processor's
memory, and the device gets copies.

Windows ends a computation that runs too long. So a loop that is expected to run longer there
[stays on the processor](vec/backends.md#a-system-that-ends-long-kernels).

## What a device computes

### Operations of the library

- The elementwise operations of `ROWS` on `[] REAL` and `[] INT`, also with a scalar, monadic `-` and `ABS`, `WIDEN`,
  `ENTIER` and `ROUND`.
- `sum_real` and `sum_int` of `PARALLEL`.

### Loops

The body of a `DPAR FOR`, in a program compiled natively with `--vec` or in a compiled session started with it, where
every operation in it gives the same bits on a device.

`pa68ir --vec-bodies` says of each loop whether it qualifies, and why not. The devices of `opencl` and of `cuda` run such
bodies.

### Loops that are handed a routine

A loop may call a pure routine that it is handed. So the maps of the library run on a device for a routine of yours:

    [] REAL r = map_real (a, (REAL x) REAL: sqrt (x) + 1.0)

The routine takes and yields plain values, does what a loop's body may do, and may read constants and rows around it. It
may call others, up to four deep.

### Routines of the environment and of the library

A standard routine handed by its name (`map_real (a, sqrt)`) has no text for a device. With `--opt` its operation stands
in the loop. Without, the loop stays on the processor: write `(REAL x) REAL: sqrt (x)`.

`(REAL x) REAL: sin (x)` has a text, but no device computes `sin` exactly. The loop stays on the processor, and the
report names both.

`first_where` and the other [kernels](libraries/kernels.md) hand their routine long pieces of a row, and a device computes
each with one of its threads. A few pieces stay on the processor, whose threads are faster. Many may go to a device.

`reduce_real` and the scans have no such loop.

### When a device is chosen

- An operand of an operation lies in `VEC` storage.
- The device does the operation exactly.
- The rows fit the memory that the program may use there. An operation of the library on longer rows is computed in
  pieces that fit; a loop is not.
- The device is faster by the measured facts, with the moves counted.

Short rows therefore stay on the processor, unless a loop does much work on them.

### Several devices

Each loop goes to the device that is expected to have it done first, with what that device has to do already.

So the loops of several tasks run on several devices, and a second device goes on when the first one fails.

A long loop is [divided](vec/bodies.md#a-loop-divided) among devices where they have it done sooner together than the best
of them alone. Each of them is given all the rows that the loop reads.

#### `VEC` storage

It lies with one device: one that computes reals exactly, and of these the fastest.

An operation of the library goes to the device that is expected to be done with it first: the one that holds the rows,
as a rule, or another that gets copies.

### When none is chosen

While a C function marked `BLOCKING` runs beside the program, no operation is offered. The function may hold any storage
of the program.

## Keeping a row where a device reaches it

| Form | Where it can be computed |
|---|---|
| a `VEC` variable, or an identity of a `VEC` generator | on a device |
| the result of an operation that a device did | on a device |
| a parameter of a `PURE PROC` that only reads it in place | on a device |
| a parameter of any other routine | on the processor: it is a copy |
| a trim, `a[1 : n]` | on the processor: it is a copy |

A loop is less strict: it may read rows of the heap, and copies, too. The device then gets a copy of them, which the
estimate of its time counts.

Only a local row, declared without `HEAP` or `VEC`, is out of its reach.

A row assigned to a flexible name takes a new place, and that is on the heap, also where the name came from a vector
generator. A row of fixed bounds keeps its place.

### While a durable callback lives

A thread of a C library may [call the program](cabi/callbacks.md#calls-from-other-threads) at any wait then, and the
routine may assign to a row. A `VEC` variable that its own block alone assigns to is computed on a device as ever.

A variable whose name the program hands on is [copied for what reads it](ir/captures.md#where-nobody-else-can-write): a
name goes to a routine, to an identity declaration or to `read`, for instance.

| What reads such a copy | Where it is computed |
|---|---|
| an operation of the library | on the processor |
| a loop | on a device that takes copies; one with shared memory alone declines it |

`PA68_VEC_VERBOSE` says so: `no operand in VEC storage`, `a row no device reaches`.

## Attaching devices

### The list

A list of devices is `none`, or items separated by commas.

| Item | Devices |
|---|---|
| `cuda` | those of CUDA's driver, of CUDA 9.2 or later |
| `opencl` | those of every OpenCL library that the system knows |
| `sim:FILE` | the simulated devices of a record file, for tests; the name of the file ends at the first colon |

The word `verify` may stand among them: the processor then [does the work of the devices again](vec/verify.md) and compares.
It attaches no device by itself.

### Selectors

Selectors follow an item, each behind a colon, as in `cuda:0`. A device must satisfy all of them.

| Selector | Selects |
|---|---|
| digits | the device's place in its library, from 0 |
| `gpu`, `cpu`, `accelerator` | by kind |
| eight or more hexadecimal digits | by the beginning of its UUID, dashes left out of account |
| `copies` | nothing: the device is used with memory of its own, never shared |
| `hmm` | nothing: the word is reserved, and a list that has it is refused |
| anything else | by name, in capital or small letters |

### Limits of a list

At most eight items and 4095 bytes. A longer list is refused, never cut.

A program uses at most eight devices, the first of the list. The report names those that are passed over.

### Where the list comes from

1. `PA68_VEC`, where it is set.
2. Otherwise what `--vec=LIST` recorded in the executable, or gave the session.

`PA68_VEC=none` attaches nothing. A value of `--vec` that is no list ends the tool with status 2. One of `PA68_VEC` is
told in the report, and nothing is attached.

### Which programs attach

Only one that has a vector generator, or one compiled with `--vec` that has a loop which a device may run. Any other
program attaches nothing and starts no thread for devices, whatever `PA68_VEC` says.

`pa68i` attaches devices with `--native` alone. A session that interprets opens no driver's library, and neither does a
tool that only answers `--help` or `--version`.

### When devices are ready

They are attached while the program already runs. Until then `VEC` storage is ordinary heap storage.
`PA68_VEC_TUNE=attach=wait` attaches them before the program starts.

#### The first use of a device

It takes some seconds, in which the device is verified and the processor does the work. A program that is over sooner
leaves no facts, and the next one begins again.

`pa68devices --measure ITEM --uuid UUID` verifies a device beforehand. So does one run with `attach=wait`.

### One device in two libraries

It counts once. Where both ways to it work, CUDA's is used.

## The facts of a device

### What is kept

The first program that meets a device has `pa68devices` verify and measure it, and the facts go into a file:

| File in `$XDG_CACHE_HOME/pa68/devices` (or `$HOME/.cache/pa68/devices`) | Facts of |
|---|---|
| `UUID-LIBRARY.record` | a device, as one library shows it |
| `UUID.record` | a simulated device |
| `host.record` | the processor: its rates with one thread and with more |
| `host.preliminary` | the processor, while other programs kept it busy |

They are measured again when the driver or PA/68 changes. `PA68_VEC_CACHE=off` keeps no file.

### Where `pa68devices` is found

`PA68_DEVICES` names it, and the run wrappers set it to the tool beside them. Otherwise it is looked for on the `PATH`.

Without the tool, a device is used only as far as nothing needs a verification.

### A device that does not answer

A verification has a limit of time (`PA68_VEC_TUNE=probe_limit=SECONDS`). A device that has not finished by then is not
used in that run.

### Measuring again

What a device takes depends on what else the machine does at that moment. Remove its file to have it measured again.

### The processor on a busy machine

Beside programs that keep the machine busy, the processor comes out slower than it is, and work would go to a device
that is slower. So `host.record` is written only where hardly another program ran meanwhile.

Otherwise the figures go to `host.preliminary`. The programs that start next take them from there, for a minute at first
and for a day at most. Behind that the processor is measured again.

`PA68_HOST_QUIET=NUMBER` sets how many processors others may keep busy. With a large one, whatever is measured is kept.

`pa68devices --measure host`, once on a quiet machine, is the best way to a good record. A program that computes on every
processor from its start disturbs its own measurement.

## Budgets

A program's `VEC` storage may take a part of a device's memory: `PA68_VEC_MEMORY=AMOUNT`, or else `--vec-memory=AMOUNT`.

| Amount | Meaning |
|---|---|
| `64M`, `1.5G` | a size, with K, M, G or T |
| `75%` | a share of the memory free when the device was attached |
| `default` | that memory less a tenth of it or 1 GiB, whichever is larger |
| `8M,sim:1=4M` | several: an item with selectors is for those devices, one without for all others |

- A budget of 0 gives the device no shared memory, and one above its memory counts as its memory.
- OpenCL does not tell what is free. There a share and the default are of the whole memory.
- Of several amounts that select a device the last counts.
- A list of amounts has at most eight items and 255 bytes.

### Several programs on one device

Each program takes its budget from what was free when it attached the device, and knows nothing of what the others do
there.

Where they ask for more than there is, the driver refuses memory, and the processor computes. `PA68_VEC_MEMORY` gives
each its share.

A device that [does not come to a computation](vec/offer.md#a-launch-that-does-not-begin) within `launch_limit`, since another
program has it, is set aside.

## The tool `pa68devices`

| Command | What it does |
|---|---|
| `pa68devices LIST` | lists the devices, their records, and the facts kept; without LIST those of `PA68_VEC` |
| `pa68devices --verify ITEM` | compares the library's operations, and [every operation of a loop](vec/backends.md#the-loops-that-it-runs), with the processor on many values, and says what differs, with the first operands |
| `pa68devices --measure host` | measures the processor, and says where it was too busy for the record to be kept |
| `pa68devices --measure ITEM --uuid UUID` | verifies and measures one device, and keeps its facts; `--limit SECONDS` ends it there |
| `pa68devices --set UUID KEY=VALUE` | writes a value into the facts as given |
| `pa68devices --show FILE` | writes a record file in its canonical form |

### Status

- `--verify` ends with 0 where every device passed, has binary64, takes the texts of loops, and nothing differed.
- `--measure` ends with 1 where the verification fails.
- A wrong command line ends with 2.

Only one process measures the processor at a time. Another one that starts meanwhile measures nothing.

### A value given by hand

It counts for rates and for the bound on a launch's time. For a capability, and for the device's memory, it only takes
away: `binary64=none` keeps work with reals from the device, and `binary64=native` adds nothing.

A value that would add is noted and not used. `pa68devices --set` says so, and so does the report of every run.

A value that takes away is named by the report, with the command that takes it back: `pa68devices --set UUID KEY=VALUE`,
the value being the one that was found.

#### When the facts are found anew

That happens where the file of facts is another version's, of another format or cut off, and with `--measure`. What was
taken away in the old file goes on counting, and the report says that it was carried over.

A rate is measured again, and one that was given goes with the old file. A key that this version does not know is passed
over, with a line in the report.

#### What nobody gives

The tool's own are the lines that say which device, which driver and which versions the facts are of, and what the
verification said. `--set` refuses these keys, and those that are there to be read alone, `memory.largest` say.

A line that gives one all the same is passed over, with a line in the report. What a person writes into the part of a file
that was found cannot be told from the tool's own.

## The report

`PA68_VEC_VERBOSE=1` writes lines that begin with `pa68 vec:` to the standard error when the program ends.

- The list, where it came from, and what of it was not understood.
- For every device: attached or not and why, its facts, its memory, its budget, and what the driver was asked to do.
- What became of every operation offered, and why one stayed on the processor.
- The same for loops.
- For each `VEC` generator: its blocks and bytes, and where they lay.

[What the report of devices says](vec/report.md) explains its words, with what you can do about each.

### With every decision

`PA68_VEC_VERBOSE=2` adds every decision about where storage lies, a line each, to the standard error or to the file
that `PA68_VEC_LOG` names.

Name a file, or a pipe that somebody reads: the program waits while nobody takes its lines.

## The switches

| Where | What |
|---|---|
| `--vec=LIST` | the devices: recorded by `pa68c` and the wrappers, used by `pa68i --native`, ignored where a program is interpreted |
| `--vec-memory=AMOUNT` | the budgets, likewise |
| `PA68_VEC`, `PA68_VEC_MEMORY` | both for one run, over what was recorded |

[Environment variables](options/variables.md#devices) has the others.

### `PA68_VEC_TUNE`

| Item | Effect |
|---|---|
| `attach=wait`, `attach=async` | before the program starts, or beside it (the default) |
| `offload=model`, `always`, `never` | when a computation is given to a device: where it is expected to be faster (the default), wherever it can be, or not |
| `margin=X` | how many times faster the device must be, 1.5 unless set |
| `launch_limit=SECONDS` | how long one computation may take on a device, and how long the device may [stand still](vec/offer.md#a-launch-that-does-not-begin) before it; 10 unless set |
| `probe_limit=SECONDS` | how long a verification may take, 20 unless set |
| `min_shared=BYTES` | the smallest block that lies in shared memory |
| `return=BYTES` | results below this size come back behind the computation, 1M unless set |
| `piece=BYTES` | the size of the pieces of a computation beyond the budget |
| `split=model`, `never`, `SHARE` | whether a computation is divided between a device and the processor |
| `loops=model`, `whole`, `divided` | whether a loop is divided among devices: where that is expected to be faster (the default), never, or wherever two can take it |
| `plan=model`, `driver` | whether PA/68 plans the moves, or leaves them to the driver |
| `clock=sim` | for tests: the turns of loops take what a simulated device's record says |
| `verify_room=BYTES` | for tests: with `verify`, there is no storage for a longer second result of a loop |

Another item is told in the report and ignored.

## A program that forks

A C function may fork the program. The child has no device and computes with the processor alone. The devices stay with the
parent, which notices nothing.

### What the child has

- Every row of the heap and of the stack, as it was at the fork.
- New rows. `VEC` is `HEAP` there.

It does not have what lay in a device's shared memory at the fork. Where it reads or writes there, also in a C function that was
lent such a row, it ends with status 71 and a message.

A result may lie there without the program asking for it: that of an operation or a loop on `VEC` rows.

### What to do

Copy what the child needs before the fork, into a variable that is no `VEC` row, or into storage of C. Or run the program without
devices, with `PA68_VEC=none`.

A child that only starts another program needs nothing.

Wait for the child by its number, with `waitpid`. At the first use of a device the runtime has a child of its own, which
measures the machine. C's `wait` returns whichever child ends first.

### The reports

The parent's report is as without the fork. With `PA68_VEC_VERBOSE` the child says in one line that it had no device.

## What a user can rely on about cost

### Where it pays

One operation an element over rows that must first be moved to the device seldom pays. Rows that stay on the device, and
loops with much work an element, do.

### What it costs otherwise

- A program that has no vector generator and is compiled without `--vec` pays nothing.
- With nothing attached, an operation of the library asks one word whether a device is there.
- A program that attaches devices starts a little later. The first one that meets a device also has it verified.
- `--vec` makes the executable larger by the texts of each loop that a device can run, and of each pure routine that is
  used as a value.

### The first use of a text

A driver compiles a text at its first use, which takes the longer the more the body does. So a loop goes to a device only when
what its turns gain there [pays for that](vec/place.md#a-text-that-is-not-built-yet).

A program with a few short loops may therefore end before a device has done any.

A loop that calls routines has a text for every list of them that it is handed.

### Finding out

To see what happened, read the report, and time the program with and without `PA68_VEC=none`.

## How this is checked

`make check-vec` and `make check-coexec` run programs with simulated devices and with stand-ins for the drivers'
libraries, so that they need no device. Every output is that of the reference interpreter.

`make check-vec-device` does the same with the devices of the machine.

[How devices are checked](vec/checks.md) has the details, and
[The scheduler on a device](vec/checks.md#the-scheduler-on-a-device) says what is timed there.
