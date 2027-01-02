# Vector Generators and Devices — Parallel ALGOL-68 ("PA/68")

## Companion document V — candidate chapter for Foundation Release 1.4

**Status:** Revision candidate. Every rule has been held against the engines, sentence by sentence; from here on a rule
changes only in the ways that [§1.5](#15-what-is-promised-and-what-may-change) names.

It stands beside companion F (`spec/foreign_interface.md`) and companion M (`spec/modules.md`). Everything here is
**[EXT]**.

Foundation §1.7 lists `VEC` among the reserved words of the extended profile, and Foundation §10.3.1 has `E-SYN-53`.

### What PA/68 provides

With no library of devices attached: the syntax (§2), the meaning (§3), what a program may observe (§4), and the
diagnostics (§9). `VEC` is then `HEAP` on every engine.

The compiler numbers every vector generator of a unit as its *site*, for the table of §6.4c.

Sections 5 to 8 say what the libraries of devices add. Each, and section 4, ends with what PA/68 provides of it.

### Reading conventions

As in the Foundation Specification:

- RR is the Revised Report.
- **shall** is required.
- Codes `E-…` are static diagnostics, `W-…` warnings, `F-…` run-time failure classes.
- Message wording is not normative.

An item of a section is cited by the two numbers: §6.4c is item 4c of section 6.

### Contents

| Section | Subject | Parts |
|---|---|---|
| [1](#1-principles) | one meaning, whatever computes, and what of this document is a promise | [1.1](#11-one-meaning), [1.2](#12-placement-is-not-meaning), [1.3](#13-exactness), [1.4](#14-configuration-not-text), [1.5](#15-what-is-promised-and-what-may-change) |
| [2](#2-syntax) | the vector symbol, the forms of a generator, the reserved word | [2.1](#21-the-vector-symbol), [2.2](#22-the-forms-of-a-vector-generator), [2.3](#23-the-reserved-word) |
| [3](#3-semantics) | the name a vector generator yields, and what the generator states | [3.1](#31-the-name-that-is-yielded), [3.2](#32-elaboration), [3.3](#33-what-a-vector-generator-states-pragmatics), [3.4](#34-modes-whose-values-hold-names) |
| [4](#4-what-a-program-may-observe) | values, failures, transput, and a device that is lost | [4.1](#41-yields), [4.2](#42-failures), [4.3](#43-transput), [4.4](#44-a-device-that-fails), [4.4a](#44a-where-storage-lies), [4.5](#45-the-hosts-resources) |
| [5](#5-execution-on-devices) | which work may run on a device, and in which order | [5.1](#51-eligible-work), [5.2](#52-fixed-orders), [5.3](#53-partial-capability), [5.4](#54-waiting), [5.5](#55-cancellation) |
| [6](#6-attaching-libraries) | the list of devices, their facts, budgets, the table of generators, device code | [6.1](#61-the-list-of-devices), [6.2](#62-without-a-library), [6.3](#63-a-library-that-offers-nothing), [6.4](#64-capabilities-and-facts), [6.4a](#64a-the-costs-that-steer-placement), [6.4b](#64b-the-memory-a-program-may-take), [6.4c](#64c-the-table-of-the-vector-generators), [6.5](#65-device-code-in-an-executable) |
| [7](#7-floating-point-and-integral-policy-on-devices) | arithmetic on devices | [7.1](#71-real-arithmetic), [7.2](#72-integral-arithmetic), [7.3](#73-formats) |
| [8](#8-manifest-additions) | what the manifest says of devices | |
| [9](#9-diagnostics) | `W-vec`, `E-SYN-53`, and no class of failure of its own | [9.1](#91-failures-and-usage-errors) |
| [10](#10-not-provided) | what is left out | |

---

## 1. Principles

### 1.1 One meaning

A program's meaning does not depend on whether a device library is attached, which one, how many devices it reaches, or
which device computed what.

Every yield, every failure and every effect on a file is that of the same program with each `VEC` symbol replaced by
`HEAP`. Of a failure that is its class, its position, and which element of a row it concerns.

### 1.2 Placement is not meaning

Where the storage of a value lies, and where an operation is performed, are implementation decisions. They are not
observable through the language.

The foreign interface (companion F) may observe addresses, which are not part of the meaning.

### 1.3 Exactness

An implementation shall perform on a device only operations whose results there are the results that the
implementation's reference engine yields, bit for bit. Foundation §5.12.3 applies unchanged.

### 1.4 Configuration, not text

Which libraries are attached and which devices are used is chosen outside the program's text (§6). No program text names
a device.

### 1.5 What is promised, and what may change

#### The promise

A program that is accepted keeps its meaning, with devices and without. Sections 1 to 5, 7 and 9 promise that for every
list of devices, every number of workers and every engine.

§4.4 names the one failure that devices add.

#### What binds of section 6

The words and selectors of a list (§6.1), the forms of an amount (§6.4b), and that a list or an amount which is refused
is told.

A capability that no verification found is never used (§6.4).

#### What may change

- Which work goes to a device, which device does it, and where storage lies.
- The report, the facts and their files, the table of the generators, and what `PA68_VEC_TUNE` takes.
- The passages “What PA/68 provides of section …”, which describe the engines of today.

A list may take more words and selectors. A device whose name is a new selector is then chosen by its ordinal or its
UUID.

#### A refusal may be lifted

What is refused today may be accepted later, since a refused program has no meaning to keep. A code keeps its meaning.

## 2. Syntax

### 2.1 The vector symbol

The metanotion LEAP of RR 4.4.1.B and 5.2.3.1 gains one value:

```text
LEAP :: local ; heap ; primal ; vector.
```

with the representation (RR 9.4.1) of the **vector symbol**:

| symbol | representation (upper stropping) |
|---|---|
| vector symbol | `VEC` |

### 2.2 The forms of a vector generator

By RR 5.2.3.1.a, b and RR 4.4.1.e, unchanged:

```algol68 fragment
REF [] REAL r = VEC [1 : n] REAL;           # a vector generator #
VEC [1 : n] REAL a, b;                      # a variable declaration with vector sample generators #
VEC FLEX [1 : 0] SHORT REAL s;              # any actual declarer #
REF Grid g = VEC Grid := zero_grid;         # a generator in an assignation's destination #
```

As with `HEAP`, the symbol is not omitted from a sample generator (RR 5.2.3.1.b: only `local` may be).

### 2.3 The reserved word

`VEC` is a reserved bold word of the extended profile. Foundation §1.7 has the list: `DPAR`, `ASYNC`, `AWAIT`,
`SNAPSHOT`, `FUT`, `PURE`, `VEC`. Bold words fold, so `Vec` is `VEC`.

A declaration of it, or of another word of that list, as a mode indication, an operator or a priority is `E-SYN-53`. A
word of the module facility there is `E-MOD-1`.

A program read in the Report profile may use `VEC` as a mode indication or an operator (Foundation §0.3). Every tool
reads a program in the Report profile when given `--report` (`spec/manifest.md`, section 5).

## 3. Semantics

### 3.1 The name that is yielded

RR 5.2.3.2.a gains a case:

> Case D: 'LEAP' is 'vector':
> • E1 is determined as in Case B.

That is, a vector generator yields a new name, endowed with subnames where it is stowed, whose scope is that of a heap
name.

### 3.2 Elaboration

The elaboration of a vector generator or vector sample generator is otherwise that of the corresponding heap generator:

- the same actual declarer is elaborated (RR 4.6.2), with the same bounds;
- the failures are the same;
- the initial value is the same, PA/68's documented fixed pattern (Foundation §5.12.2);
- the storage is the collector's, which gives it back as it gives back the heap's.

### 3.3 What a vector generator states (pragmatics)

A vector generator states that computations on the value may profitably run on a device.

Where a device is attached (§6), the implementation may place the parts of the value that hold nothing of what §3.4
names in storage that a device can reach. It may perform operations on them there (§5).

What such operations yield may lie there too, whatever generator made their operands.

By default that storage is memory which the host and the devices share, wherever a device's capabilities are verified.

Where no device is attached, a vector generator is a heap generator in every respect, including its cost.

### 3.4 Modes whose values hold names

A vector generator may be applied to any actual declarer.

Parts of a value that hold names, routines, formats, files, channels, semaphores, futures or row descriptors are never
placed in device storage. Where no part of a value of the mode can be so placed, the implementation should warn
(`W-vec`).

PA/68 places a block whole or not at all. A structure with a name beside a number stays on the heap, and no warning says
so.

## 4. What a program may observe

The following hold for every configuration, every number of devices and every number of workers.

### 4.1 Yields

The yields of all elaborations are equal, bit for bit, to those of the reference engine (Foundation §5.13, §10.9). That
includes the sign of zero.

For results of the `REAL` modes under `real exceptions ieee` it includes the bits of a NaN: a device's NaNs are given
the host's bits.

### 4.2 Failures

A failure has the class, the position and the logical task path it has without devices.

Where several elements of one construct fail, the failure is selected as without devices:

- for a `DPAR FOR`, by the least index (Foundation §5.11.2);
- for a routine of an extension library, by the routine's own documented order.

### 4.3 Transput

Transput, its text and its order are unaffected. No operation that performs transput runs on a device.

### 4.4 A device that fails

The exhaustion, failure or disappearance of a device is not a failure of the program. The implementation shall complete
the affected operation on the host or on another device.

#### The exception

There is one exception: a device is lost while it holds the only copy of values the program still holds. The elaboration
then fails with the class `resource exhaustion` ("the device that held these values was lost").

It fails at the operation that meets the loss, or at the first use of such a value by the host, whichever comes first.

The exception covers values of which the driver does not tell where they lay. So a program may end whose values were at
home.

#### A kernel that fails

A kernel may fail on a device that is not lost, or be ended by the system. The device is then not used any more.

That is no failure of the program: the host goes on from the rows in shared memory.

#### A loss that is told late

Where a driver tells of a loss only later, the program may have read a wrong value before it ends with that failure.

Whichever call of the driver tells of it, the loss is met before the host computes from what lay there.

A run does not end well behind such a loss. Before it ends, the driver is asked whether a device was lost in whose
shared memory the program has worked. If so the run fails, with the same class.

A run that has failed already keeps its failure, and one that names a status other than 0 itself keeps that. A loss of
which the driver knows nothing even then is not told.

### 4.4a Where storage lies

Where storage lies (host, a device, copies on several devices), when it moves, and which device computes what are not
observable, except through time and the failure of §4.4.

The implementation may

- keep the storage of vector generators in memory it shares with devices; it does so by default where a device's
  capabilities are verified;
- move it, and copy values to several devices;
- divide a computation between devices and the host by any rule that keeps §5's orders.

### 4.5 The host's resources

The exhaustion of the host's resources remains the failure `resource exhaustion` (manifest §10). Whether it comes, and
where, may depend on the configuration.

### What PA/68 provides of section 4

With copies every value is at home when an operation or a loop is done. So a lost device ends no program, and leaves it
no wrong value. That holds with `:copies`, and always through OpenCL.

In shared memory, as CUDA has it by default, a value may lie with the device alone. CUDA's driver does not tell where a
value lay, and may tell of a loss late (`doc/vec/backends.md`, "What a lost device held").

What a failed kernel leaves in shared memory NVIDIA does not promise. That the rows are whole rests on a trial with a
card (`doc/vec/backends.md`, "Who did it").

## 5. Execution on devices

### 5.1 Eligible work

An implementation may perform on a device:

- (a) operations of extension libraries on whole rows;
- (b) the bodies of `DPAR FOR` clauses that §5.1.1 describes;
- (c) loops that the implementation proves to have independent iterations, with the same restrictions.

#### 5.1.1 Bodies of `DPAR FOR`

A body of a `DPAR FOR` that a device takes satisfies the conservative eligibility of Foundation §5.0, and additionally

- contains only operations that the device performs exactly (§7);
- creates no rows or routines, and no names but those of local variables of plain modes, which stay in the body;
- performs no transput and starts no tasks;
- of what it captures uses only plain values, rows of plain values, and pure routines that keep to this list.

#### 5.1.2 What stays on the host

An implementation shall not perform on a device any part of a `PAR` clause's elaboration other than eligible work (§5.1)
started by a constituent.

It shall not perform there any action with an effect other than writing the elements of the operation's result.

### 5.2 Fixed orders

Reductions, scans and sorts shall be performed in the association of the library's documented tree (Foundation §5.12.3
item 7), whatever the division of the work between devices and the host.

### 5.3 Partial capability

Where a device cannot perform an operation on some element exactly, the implementation shall perform that element's work
on the host.

Such an operation yields a NaN, fails, is refused by a check, or yields what its mode cannot hold. A body with an
operation that the device does exactly for no operand, or not verifiably, stays on the host whole.

### 5.4 Waiting

A task that starts work on a device waits until that work is done, there or on the host in its place. It may do a part of
it itself meanwhile.

Within a `PAR` clause, the other constituents do not proceed on account of that wait.

### 5.5 Cancellation

Work on a device started by a task that is cancelled (Foundation §8.6) is completed or abandoned. Its results are not
published.

### What PA/68 provides of section 5

- §5.1 (a), for the operations of `ROWS` and the sums of `PARALLEL` (`doc/vec/offer.md`, "The offer of whole-row work"):
  each done whole on one side, in pieces, or divided between a device and the host as section 6 says.
- §5.1 (b), on simulated devices, on OpenCL's by a text in OpenCL C, and on CUDA's by one in PTX (`doc/vec/bodies.md`):
  for programs compiled natively and in the compiled session, not through C.
- §5.2 to §5.5, and §5.3 with one limit.

#### What the verification tries

The verification tries the library's operations, and every operation that the body of a loop may hold, in every size that
a device has it in.

For the latter it runs loops of its own, by the texts that the compiler writes (`doc/vec/backends.md`, "The loops that it
runs").

A program's loop is another text. What a driver's compiler makes of the operations when they stand together otherwise is
taken to be exact.

#### Where a loop goes

What is left of a loop behind the host's first iterations goes where it is expected to be done first: to the host's
workers, to one device whole, or to several devices that divide it.

The division of that rest between a device and the host is not provided, nor is §5.1 (c).

## 6. Attaching libraries

### 6.1 The list of devices

#### 6.1.1 Where a list is given

A library is attached

- by the command line of the tool that compiles or runs the program: `--vec=LIST`;
- by the environment of the run: `PA68_VEC=LIST`, which overrides the default recorded in an executable.

#### 6.1.2 What a list holds

LIST is `none`, or a list, separated by commas, of library words and of the word `verify` (§6.1.4). The library words
are `cuda`, `opencl` and `sim:FILE`, each with optional selectors.

#### 6.1.3 Selectors

| Selector | Selects |
|---|---|
| `:N` | a device by its ordinal |
| `:gpu`, `:cpu`, `:accelerator` | devices by kind |
| `:NAME` | devices by name |
| `:UUIDPREFIX` | a device by the beginning of its UUID |
| `:copies` | memory: the devices' own, with copies made around each computation, never shared memory |

#### 6.1.4 The word `verify`

`verify` is a debugging aid. With `verify` in the list, the host does again every computation, or part of one, that a
device has done.

The implementation compares what the device gave with the host's result, bit for bit, before the program takes the
result.

`verify` changes time, and what the implementation reports. The second computation is possible because work on a device
has no effect but the elements of its result (§5.1.2).

#### 6.1.5 A difference that `verify` finds

Where the two results differ, the host's result is the result of the computation, and the device is not used again in
that run. A value of the device where the host's computation fails is a difference too.

The implementation reports every difference when the program ends, also where no report is asked for (§6.3). The report
names the computation, the device, and the first element that differs.

Where `verify` is in the list, one line at the end of the program tells how many computations were compared, also where
there were none.

#### 6.1.6 The reserved selector `:hmm`

`:hmm` is reserved for memory of the host's own that a device reaches. No device is given such memory.

A list that holds the selector is refused (§9.1), and `:hmm` is never read as a name (§6.1.3).

### 6.2 Without a library

Without a library attached, an implementation shall load no device library and start no thread for devices.

### 6.3 A library that offers nothing

An attached library that cannot be loaded, or that offers no usable device, is not an error: the program runs as without
it.

`PA68_VEC_VERBOSE=1` makes the runtime report what it attached and why a device was not used.

### 6.4 Capabilities and facts

The capabilities of each device are discovered at attachment and verified before use. The installation's tool
`pa68devices` does that, run as a child process with a time limit.

A device that was not verified, or that failed, is not used. A capability that fails its verification is not used.

#### What a person gives

What a person gives for a capability, or for a device's memory, only takes away. A capability that the verification did
not find is not used, whatever is given.

What the facts are of, and what the verification said, nobody gives.

#### How long facts hold

The measured facts of a device are kept in a file, one for each library that reaches it. `PA68_VEC_CACHE=off` keeps
none.

They hold for the versions of the driver and of the implementation that the file names. For others they are measured
again, and what a person took away stays taken away.

### 6.4a The costs that steer placement

The costs that steer placement and offloading are facts of each device, measured and kept as in §6.4. They change time
only.

A cost is given by hand with `pa68devices --set`. What is weighed with the costs is set for a run by
`PA68_VEC_TUNE=ITEM=VALUE,...`. The items are listed in `doc/vec.md`, "PA68_VEC_TUNE". Among them are

- the margin by which a device must beat the host;
- the size below which results are returned to the host at once;
- the size below which a block is not placed in shared memory.

### 6.4b The memory a program may take

How much of each device's memory a program's vector storage may hold is given by `--vec-memory=AMOUNT` to the tools that
take `--vec`. The compiler records it as the executable's default. The reference interpreter accepts it and ignores it.

`PA68_VEC_MEMORY=AMOUNT` overrides it at run time.

| AMOUNT | Example | Meaning |
|---|---|---|
| a size | `18G` | that much |
| a share | `75%` | of the memory free when the device is attached; of all its memory where the driver does not tell what is free |
| `default` | `default` | that free memory less a tenth of it or 1 GiB, whichever is larger |
| a list of such, with selectors of `--vec` | `8G,cuda:1=20G` | an amount for the devices selected |

It changes time only: what does not fit is computed in pieces or on the host.

### 6.4c The table of the vector generators

A compiler describes every vector generator of a program in a table that the implementation reads at run time.

Whether the storage a vector generator makes lies in shared memory or on the heap is decided at run time from that
description and the device's facts, never at compile time.

A description holds the bytes of an element that may lie in device storage, the bounds where known, the operations that
may run on a device over the value, whether host code writes it, and where it is elaborated.

The table is a hint: a missing, unknown or wrong description changes time only. `PA68_VEC_SITES=off` makes the
implementation ignore the table: an aid for tests.

#### What PA/68's table holds

- the generator's position;
- the bytes of an element of the part that may lie in device storage, and natively the mode's descriptor;
- its dimensions, the bounds that are constants, and the loops around it;
- the operations of an extension library and the bodies of `DPAR FOR` that take its value in place, with their places
  against its loops;
- whether host code writes or reads the value before or after those operations and bodies;
- whether its name escapes where the compiler cannot follow it.

Reads are described beside writes, because a read moves storage as a write does.

### 6.5 Device code in an executable

A compiler given `--vec` may place in the executable device code for eligible work, as text in a portable intermediate
form (PTX, OpenCL C). The device's driver compiles it at run time.

An executable compiled without `--vec` uses devices only for the work of extension libraries.

### What PA/68 provides of section 6

`doc/vec.md` and `doc/vec/` have the details.

#### For every kind of device

The simulated devices have the following too:

- the list and its selectors, the facts and their files (`pa68devices`), and the budgets;
- the items `attach`, `min_shared`, `probe_limit`, `offload`, `margin`, `launch_limit`, `return`, `plan`, `piece`,
  `split` and `loops` of `PA68_VEC_TUNE`, and for tests `clock` and `place_wait`;
- `PA68_VEC_SITES`, and the table of §6.4c.

#### The word `verify`

The word compares the operations of the library and the bodies of loops (`doc/vec/verify.md`).

The report describes 64 differences, and counts further ones. Where there is no storage for a second result, the last line says
how many computations were not compared.

The lines come at every end that PA/68 makes itself. They do not come where a signal ends the process, or a C function
does so with `_exit`.

#### Who attaches

Programs compiled natively or through C, and `pa68i --native`. The reference interpreter, and a session that interprets,
read `--vec` and `--vec-memory`, attach nothing, and write no line for `verify`.

#### What a list and an amount may be

- The empty list is `none`, as is an empty `PA68_VEC`.
- A list has at most eight items. An item has at most six selectors of 63 bytes, and the name of a record file 255
  bytes.
- A name is a device's whole name, in capital or small letters.
- A prefix of a UUID has at least eight hexadecimal digits. Digits alone are an ordinal: such a prefix is written with
  its dash, as `1234-5678`.
- Of several amounts that select a device the last counts. An amount above a device's memory counts as that memory.

#### Several devices

- A program uses eight devices at the most, and looks at the first eight of a library's: an ordinal beyond them selects
  none. The report names what is passed over, or says how many it left out.
- `VEC` storage lies with one device of the list, chosen by exactness and its memory's speed.
- A loop may go to any device of the list, of any library: in place where its rows lie in that device's shared memory, by
  copies where they lie in other storage of the collector.
- An operation of the library may go to a device that does not hold the rows, by copies.
- Several devices may compute at once, for several tasks or for one loop.

#### The scheduler of shared memory, for one device

- The scheduler places storage by the table of §6.4c and by the history, makes a plan of every computation, and has a
  rule for the return of results.
- It cuts a computation beyond the budget into pieces, with a kept part.
- It divides one computation between the device and the host's idle workers, where the model says that it pays.

That division lies at the granule of a map and at a node of a sum's tree. The bits are those of the whole.

#### OpenCL and CUDA

- `opencl` attaches the devices of every OpenCL platform, the first eight in all, verified and measured by `pa68devices`
  (`doc/vec/backends.md`, "The OpenCL backend").
- `cuda` attaches CUDA's devices (`doc/vec/backends.md`, "The CUDA backend"). `pa68devices` verifies their managed
  memory and measures its terms.
- `VEC` storage lies in CUDA's managed memory by default. `cuda:copies` uses the device's own memory with copies.
- A device reached through both counts once, where both libraries tell the same UUID. The view that works is kept, and
  CUDA's where both do.

## 7. Floating-point and integral policy on devices

### 7.1 Real arithmetic

Foundation §5.12.3 applies to work on devices without change. In particular:

- no contraction into fused multiply-add unless written;
- no flush to zero;
- correctly rounded division and square root;
- no approximate functions;
- round to nearest even.

### 7.2 Integral arithmetic

Integral arithmetic wraps, and `overflow` is checked where the check set asks it.

### 7.3 Formats

The manifest's formats (manifest §2.3) are computed as on the host:

- `SHORT REAL` as binary32;
- the two smallest real modes rounded to their format after every operation;
- `LONG REAL` only where the device's format is the manifest's.

### What PA/68 provides of section 7

#### Operations of the library

The element functions of `ROWS` on `REAL` and `INT` rows and the sums of `PARALLEL` keep this section on OpenCL's
devices:

- no operation is contracted;
- the correctly rounded division of binary32 is asked of the driver;
- integers compute in unsigned forms;
- sums follow the library's tree.

They keep it on CUDA's devices too, by kernels in PTX's `.rn` forms.

Every device's kernels are verified against the host's, bit for bit, before they are used. So are the
square roots of both formats, and the rounding to `SHORT REAL`, which only the bodies of loops compute.

#### Values that are no numbers

A NaN is never taken from a device: its work goes to the host. So no NaN of a device needs the replacement that §4.1
names.

#### Bodies of `DPAR FOR`

The same holds for bodies of `DPAR FOR`, on both kinds of device.

Where an operation of a body gives a NaN, fails, or yields what the `real` check refuses, the host computes that
iteration, or fails there. The device's results of the others stay.

A launch names a bounded number of such iterations. Where there are more, the host computes the loop from the first of
them on.

## 8. Manifest additions

What `spec/manifest.md` is to say of devices, by its sections:

| Section | Text |
|---|---|
| manifest §9 Floating-point policy | "work on devices follows this section (companion V §7)"; and the NaN rule of §4.1 |
| manifest §10 Resource limits | "device memory: not a program resource; its exhaustion is handled by the implementation (§4.4 of companion V), whose collector reclaims vector storage as it reclaims the heap, with an allowance per device's memory; a device lost while it holds the only copy of values the program still holds: failure, class `resource exhaustion`, 'the device that held these values was lost'" |
| manifest §11 Dependencies | "the drivers' libraries of attached devices (`libcuda.so.1`, `libOpenCL.so.1` and the vendors' installable client drivers): loaded at run time when attached, never linked" |
| manifest §12 Implementation status | which libraries, which device kinds, which work is offloaded |

### What the manifest has of section 8

The manifest has a text for each of the four, for OpenCL and CUDA.

## 9. Diagnostics

| Code | Kind | Meaning |
|---|---|---|
| `W-vec` | warning | a vector generator whose mode has no part that can be placed in device storage: it is a heap generator in effect (the coercion pass; `tests/run/vec.a68`) |
| `E-SYN-53` | error | a reserved word of the extensions (`VEC`, and the others of Foundation §1.7) declared as a mode indication, an operator or a priority; the message names the Report profile's switch (the parser; `tests/run/fail_vec_reserved.a68`) |

### 9.1 Failures and usage errors

No new failure class is needed. Work on a device fails with the classes it has on the host (§4.2), and a lost device
with the only copy of values is `resource exhaustion` (§4.4).

A value given to `--vec` that is no LIST of §6.1.2, or that holds the reserved selector of §6.1.6, is a usage error of
the tool (status 2, `doc/options.md`), not a diagnostic.

A value of `PA68_VEC` that the tools would refuse attaches nothing, and the report says so (§6.3).

## 10. Not provided

#### In the language

- Program text that names, selects or enquires devices. An extension library of enquiries, whose values may change only
  time, may come later, as the platform record.
- Asynchronous transfers, streams, events, or explicit residency control in the language.
- Device code written by the programmer (kernels). The programmer's own use of a vendor library goes through the foreign
  interface (companion F), and may be given the storage of a `VEC` row.

#### Of work on devices

- `LONG REAL` work on devices, until a software format is provided.
- Work on devices with complex numbers of any size, with the two smallest real modes, with `**` whose
  exponent is a real, or with an elementary function other than `sqrt`: a loop that has one stays on the host.
- One shared memory over several devices.
- §5.1 (c), and bodies of loops in programs compiled through C.

#### Of libraries

- Libraries other than CUDA and OpenCL in release 1.0. The layer is written so that HIP, Level Zero and Metal (a Mac,
  behind a port of PA/68 to macOS) fit without changing it.
