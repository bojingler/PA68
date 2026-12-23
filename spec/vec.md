# Vector Generators and Devices — Parallel ALGOL-68 ("PA/68")

## Companion document V, Draft 3 (2026-11-28) — candidate chapter for Foundation Release 1.4

**Status:** Draft 3, beside companion F (`spec/foreign_interface.md`) and companion M (`spec/modules.md`). It takes in
the owner's decisions D87 to D90 (a third generator before Beta 1; failures; shared memory by default, with a
scheduler; the memory a program may take of a device; placement decided by the scheduler at run time, from what the
compiler describes). The Foundation's §1.7 lists `VEC` among the reserved words of the extended profile, and its
§10.3.1 has `E-SYN-53`. Everything here is **[EXT]**. What is built (X156, release 0.3.0): the syntax (§2), the meaning
(§3) and what a program may observe (§4) with no library attached, and the diagnostics (§9): `VEC` is `HEAP` on every
engine, and the compiler numbers every vector generator of a unit as its *site* for the table of §6.4c. The sections
5 to 8 say what the libraries of devices add; release 0.4.0 builds sections 5 and 6 with simulated devices (the
collector's domains, the table of sites, attaching, the library's whole-row work offered to a device); release 0.5.0
adds the backends of OpenCL and CUDA (X176a, X176b: sections 5 to 7 for their devices, CUDA's managed memory as D89's
default), and the scheduler of shared memory for one device with computations beyond the budget in pieces and
co-execution with the processor's idle workers (X177b to X177f, `doc/vec.md`). Behind it the bodies of pure `DPAR FOR`
loops run on simulated devices, OpenCL's and CUDA's (V7a to V7d, `doc/vec/bodies.md`).

### Reading conventions

As in the Foundation Specification: RR is the Revised Report; **shall** is required; codes `E-…` are static
diagnostics, `W-…` warnings, `F-…` run-time failure classes; message wording is not normative.

---

## 1. Principles

1. **One meaning.** A program's meaning does not depend on whether a device library is attached, which one, how
   many devices it reaches, or which device computed what. Every yield, every failure (its class, its position, and
   which element of a row it concerns), and every effect on a file is that of the same program with each `VEC` symbol
   replaced by `HEAP`.
2. **Placement is not meaning.** Where the storage of a value lies, and where an operation is performed, are
   implementation decisions. They are not observable through the language; the foreign interface (companion F)
   may observe addresses, which are not part of the meaning.
3. **Exactness.** An implementation shall perform on a device only operations whose results there are the results
   that the implementation's reference engine yields, bit for bit (Foundation §5.12.3 applies unchanged).
4. **Configuration, not text.** Which libraries are attached and which devices are used is chosen outside the
   program's text (§6). No program text names a device.

## 2. Syntax

The metanotion LEAP of RR 4.4.1.B and 5.2.3.1 gains one value:

```text
LEAP :: local ; heap ; primal ; vector.
```

with the representation (RR 9.4.1) of the **vector symbol**:

| symbol | representation (upper stropping) |
|---|---|
| vector symbol | `VEC` |

Hence, by RR 5.2.3.1.a, b and RR 4.4.1.e unchanged:

```algol68
REF [] REAL r = VEC [1 : n] REAL;            # a vector generator #
VEC [1 : n] REAL a, b;                      # a variable declaration with vector sample generators #
VEC FLEX [1 : 0] SHORT REAL s;              # any actual declarer #
REF Grid g = VEC Grid := zero grid;         # a generator in an assignation's destination #
```

As with `HEAP`, the symbol is not omitted from a sample generator (RR 5.2.3.1.b: only `local` may be).

`VEC` is a reserved bold word of the extended profile (Foundation §1.7: the list is `DPAR`, `ASYNC`, `AWAIT`,
`SNAPSHOT`, `FUT`, `PURE`, `VEC`); bold words fold, so `Vec` is `VEC`. A declaration of it, or of another word of that
list, as a mode indication, an operator or a priority is `E-SYN-53` (a word of the module facility there is `E-MOD-1`).
A program read in the Report profile may use `VEC` as a mode indication or an operator (Foundation §0.3); every tool
reads a program in the Report profile when given `--report` (decision D88, Q1; `spec/manifest.md` section 5).

## 3. Semantics

RR 5.2.3.2.a gains a case:

> Case D: 'LEAP' is 'vector':
> • E1 is determined as in Case B.

That is, a vector generator yields a new name, endowed with subnames where it is stowed, whose scope is that of a
heap name. The elaboration of a vector generator or vector sample generator is otherwise that of the corresponding
heap generator: the same actual declarer is elaborated (RR 4.6.2), with the same bounds, the same failures, the same
initial value (PA/68's documented fixed pattern, Foundation §5.12.2), and the same effects on the collector's
accounting of the heap.

**Pragmatics.** A vector generator states that computations on the value may profitably run on a device. Where a
device is attached (§6), the implementation may place the parts of the value that hold no name, routine, format,
file or row descriptor in storage that a device can reach (by default, decision D89, in memory the host and the
devices share wherever a device's capabilities are verified), and may perform operations on them there (§5). Where none
is attached, a vector generator is a heap generator in every respect, including its cost.

**Modes whose values hold names.** A vector generator may be applied to any actual declarer. Parts of a value that
hold names, routines, formats, files, channels, semaphores or row descriptors are never placed in device storage. Where
no part of a value of the mode can be so placed, the implementation should warn (`W-vec`).

## 4. What a program may observe

The following hold for every configuration, every number of devices and every number of workers:

1. The yields of all elaborations are equal, bit for bit, to those of the reference engine (Foundation §5.13, §10.9),
   including the sign of zero and, for results of the `REAL` modes under `real exceptions ieee`, the bits of a NaN
   (decision D88, Q2: a device's NaNs are given the host's bits).
2. A failure has the class, the position and the logical task path it has without devices. Where several elements of
   one construct fail, the failure is selected as without devices: for a `DPAR FOR`, by the least index (Foundation
   §5.11.2); for a routine of an extension library, by the routine's own documented order.
3. Transput, its text and its order are unaffected; no operation that performs transput runs on a device.
4. The exhaustion, failure or disappearance of a device is not a failure of the program. The implementation shall
   complete the affected operation on the host or on another device (D88). The one exception (D89): where a device is
   lost while it holds the only copy of values the program still holds, the elaboration fails with the class
   `resource exhaustion` ("the device that held these values was lost"), at the operation that meets the loss or at
   the first use of such a value by the host, whichever comes first.
4a. Where storage lies (host, a device, copies on several devices), when it moves, and which device computes what are
   not observable, except through time and item 4's failure. The implementation may keep the storage of vector
   generators in memory it shares with devices (it does so by default where a device's capabilities are verified),
   move it, copy values to several devices, and divide a computation between devices and the host by any rule that
   keeps §5's orders.
5. The exhaustion of the host's resources remains the failure `resource exhaustion` (manifest §10); its position may
   depend on the configuration.

## 5. Execution on devices

**Built for the library's whole-row work with simulated devices** (release 0.4.0, `doc/vec/offer.md`, "The offer of
whole-row work"): item 1 (a) for the operations of `ROWS` and the sums of `PARALLEL`, each done whole on one side; items 2 to 5.
**Built for the bodies of `DPAR FOR`** (V7a to V7d, `doc/vec/bodies.md`): item 1 (b), on simulated devices, on OpenCL's
by a text in OpenCL C and on CUDA's by one in PTX; what is left of a loop behind the host's first iterations goes to one
device whole. Item 1 (c), and the division of that rest between devices and the host, come with later releases.

1. **Eligible work.** An implementation may perform on a device: (a) operations of extension libraries on whole rows,
   (b) the bodies of `DPAR FOR` clauses that satisfy §5.0's conservative eligibility and additionally contain only
   operations that the device performs exactly (§7), create no rows or routines and no names but those of local
   variables of plain modes, which stay in the body, perform no transput, start no tasks and capture only rows whose
   elements hold no names, and (c) loops that the implementation proves to have
   independent iterations with the same restrictions. It shall not perform on a device any part of a `PAR` clause's
   elaboration other than such work started by a constituent, nor any action with an effect other than writing the
   elements of the operation's result.
2. **Fixed orders.** Reductions, scans and sorts shall be performed in the association of the library's documented
   tree (Foundation §5.12.3 item 7), whatever the division of the work between devices and the host.
3. **Partial capability.** Where a device cannot perform an operation on some element exactly (an elementary function
   whose rounding cannot be decided by its fast path; an operation of a format the device lacks), the implementation
   shall perform that element's work on the host.
4. **Waiting.** A task that starts work on a device waits for its completion. Within a `PAR` clause, the other
   constituents do not proceed on account of that wait.
5. **Cancellation.** Work on a device started by a task that is cancelled (Foundation §8.6) is completed or abandoned;
   its results are not published.

## 6. Attaching libraries

**Built with simulated devices** (release 0.4.0, `doc/vec.md`): the list and its selectors, the facts and their files
(`pa68devices`), the budgets, the tuning items `attach`, `min_shared`, `probe_limit`, `offload`, `margin` and
`launch_limit` (and since X177c `return` and `plan`, since X177d `piece`, since X177f `split`), `PA68_VEC_SITES`, and the
scheduler of shared memory for one device (X177b, X177c: placement by the table of sites and the history, the plan of
every computation, the return rule; X177d: a computation beyond the budget in pieces, with a kept part; X177f: one
computation divided between the device and the host's idle workers where the model says it pays, at the granule of a
map and at a node of a sum's tree, the bits the whole's); the words
`any` and `verify` are recognised and do nothing. **Built for OpenCL** (release 0.5.0, X176a, `doc/vec/backends.md`,
"The OpenCL backend"): `opencl` attaches the devices of every OpenCL platform, verified and measured by `pa68devices`;
**built for CUDA** (X176b, "The CUDA backend"): `cuda` attaches CUDA's devices, their managed memory verified and its
terms measured by `pa68devices`, `VEC` storage in it by default, `cuda:copies` for the device's own memory with copies;
a device reached through both counts once, the view that works kept (CUDA's where both do).

1. A library is attached by the command line of the tool that compiles or runs the program (`--vec=LIST`) or by the
   environment of the run (`PA68_VEC=LIST`, which overrides the default recorded in an executable). LIST is `none` or a
   list, separated by commas, of library words (`cuda`, `opencl`, `sim:FILE`), each with optional selectors of devices
   (`:N` an ordinal, `:gpu`, `:cpu`, `:accelerator`, `:NAME`, `:UUIDPREFIX`) and of memory (`:copies`: the devices' own
   memory with copies made around each computation, never shared memory; `:hmm`: the host's own pages reached by the
   device, only after a verification, decision D88 Q5), and the words `any` (work on rows outside vector storage may
   be offered too, D88 Q3) and `verify` (every offered computation is done on the host as well and the two compared:
   a debugging aid).
2. Without a library attached, an implementation shall load no device library and start no thread for devices.
3. An attached library that cannot be loaded, or that offers no usable device, is not an error: the program runs as
   without it. `PA68_VEC_VERBOSE=1` makes the runtime report what it attached and why a device was not used.
4. The capabilities of each device are discovered at attachment and verified before use, by the
   installation's tool `pa68devices` run as a child process with a time limit; a device that fails a verification is
   not used, and a capability that fails one is not used. The measured facts of a device are kept in a file per device,
   driver and implementation version (`PA68_VEC_CACHE=off` keeps none, D88 Q4).
4a. The costs that steer placement and offloading are facts of each device, measured and kept as in item 4, and may be
   set for a run by `PA68_VEC_TUNE=ITEM=VALUE,...` (the margin by which a device must beat the host, the size below
   which results are returned to the host at once, the size below which a block is not placed in shared memory, ...;
   the list is `pa68devices --help`'s). They change time only.
4b. How much of each device's memory a program's vector storage may hold is given by `--vec-memory=AMOUNT` to the tools
   that take `--vec` (the compiler records it as the executable's default; the reference interpreter accepts it and
   ignores it) and overridden at run time by `PA68_VEC_MEMORY=AMOUNT` (decision D90). AMOUNT is a size (`18G`), a share
   of the memory free when the device is attached (`75%`), `default` (that free memory less a tenth of it or 1 GiB,
   whichever is larger), or a list of such with selectors of `--vec` (`8G,cuda:1=20G`). It changes time only: what
   does not fit is computed in pieces or on the host.
4c. A compiler describes every vector generator of a program in a table the implementation reads at run time (its mode,
   its bounds where known, the operations that may run on a device over its value, whether host code writes it, where
   it is elaborated). Whether the storage a vector generator makes lies in shared memory or on the heap is decided at
   run time from that description and the device's facts, never at compile time (decision D90). The table is a hint:
   a missing, unknown or wrong description changes time only. `PA68_VEC_SITES=off` makes the implementation ignore the
   table (an aid for tests). (Its full form is built, X177a: each site's position, the bytes of an element of the part
   that may lie in device storage, its dimensions, the bounds that are constants and the loops around it, the
   operations of an extension library and the bodies of `DPAR FOR` that take its value in place, with their places
   against its loops, whether host code writes or reads it before or after them, and whether its name escapes where
   the compiler cannot follow it; reads are described beside writes, because a read moves storage as a write does.
   The scheduler of shared memory decides by it: X177b to X177d, `doc/vec.md`.)
5. A compiler given `--vec` may place in the executable device code as text in a portable intermediate form (PTX,
   OpenCL C) for eligible work, compiled by the device's driver at run time. An executable compiled without it uses
   devices only for the work of extension libraries.

## 7. Floating-point and integral policy on devices

**Built for OpenCL** (release 0.5.0, X176a): the element functions of `ROWS` on `REAL` and `INT` rows and the sums of
`PARALLEL` on OpenCL's devices keep this section (no contraction, the correctly rounded binary32 division asked of the
driver, integers in unsigned forms, the library's tree), and every device's kernels are verified against the host's
bit for bit before they are used; a NaN is never taken from a device (its work goes to the host), so §4 item 1's NaN
rule needs no replacement yet. The same holds on CUDA's devices (X176b), their kernels in PTX's `.rn` forms, and for the
bodies of `DPAR FOR` on both (V7c, V7d): where an operation of a body gives a NaN, fails, or yields what the `real` check
refuses, the loop's rest goes to the host, which computes it or fails there.

Foundation §5.12.3 applies to work on devices without change; in particular: no contraction into fused multiply-add
unless written, no flush to zero, correctly rounded division and square root, no approximate functions, round to
nearest even. Integral arithmetic wraps (decision D27) and `overflow` is checked where the check set asks it. The
manifest's formats (§2.3) are computed as on the host: `SHORT REAL` as binary32, the two smallest real modes rounded
to their format after every operation, `LONG REAL` only where the device's format is the manifest's.

## 8. Manifest additions

**In the manifest** for OpenCL and CUDA (release 0.5.0, X176a, X176b: §11, the drivers' libraries); the lines of §9
and §10 come with the scheduler (`ROADMAP.md`).

- §11 Dependencies: "the drivers' libraries of attached devices (`libcuda.so.1`, `libOpenCL.so.1` and the vendors'
  installable client drivers): loaded at run time when attached, never linked".
- §10 Resource limits: "device memory: not a program resource; its exhaustion is handled by the implementation (§4
  item 4 of companion V), whose collector reclaims vector storage as it reclaims the heap, with an allowance per
  device's memory; a device lost while it holds the only copy of values the program still holds: failure,
  class `resource exhaustion`, 'the device that held these values was lost' (decision D89)".
- §9 Floating-point policy: "work on devices follows this section (companion V §7)"; and the NaN rule of §4 item 1.
- §12 Implementation status: which libraries, which device kinds, which work is offloaded.

## 9. Diagnostics

| Code | Kind | Meaning |
|---|---|---|
| `W-vec` | warning | a vector generator whose mode has no part that can be placed in device storage: it is a heap generator in effect (the coercion pass; `tests/run/vec.a68`) |
| `E-SYN-53` | error | a reserved word of the extensions (`VEC`, and the others of Foundation §1.7) where a mode indication, an operator or a priority is declared; the message names the Report profile's switch (the parser; `tests/run/fail_vec_reserved.a68`) |

No new failure class is needed: work on a device fails with the classes it has on the host (§4 item 2), and a lost
device with the only copy of values is `resource exhaustion` (§4 item 4). A list given to `--vec` that names no known
library is a usage error of the tool (status 2, `doc/options.md`), not a diagnostic.

## 10. Not provided

- Program text that names, selects or enquires devices (an extension library of enquiries, whose values may change
  only time, may come later, as the platform record).
- Asynchronous transfers, streams, events, or explicit residency control in the language.
- Device code written by the programmer (kernels); the programmer's own use of a vendor library goes through the
  foreign interface (companion F), and may be given the storage of a `VEC` row.
- `LONG REAL` and `LONG COMPL` work on devices (until a software format is provided).
- Libraries other than CUDA and OpenCL before 1.0.0 (D88, Q10); the layer is written so that HIP, Level Zero and Metal
  (a Mac, behind a port of PA/68 to macOS) fit without changing it.
