# What a device needs to know

For whoever changes what a compilation says about `VEC` storage and about bodies that a device can run. How devices are
used is in `doc/vec.md`.

Both parts below read the IR that the emitters are given, behind the optimiser. They change no instruction.

## The table of sites

`VECSITES` (`src/ir/vecsites.a68`) works out what a program does with the storage of each `VEC` generator:

- which consumers take the row lent;
- which reads and writes of the host stand before and behind them;
- where the row escapes.

The emitters write it into the program
([Vector generators and the table of sites](../native/domains.md#vector-generators-and-the-table-of-sites)). It is a
hint for the scheduler of shared memory.

`pa68ir --vec-sites` prints it.

## Which bodies a device can run

`DEVSUBSET` (`src/ir/devsubset.a68`) decides which bodies of `DPAR FOR` loops a device can run with the same bits as the
host.

### The rule

A body is *eligible* where every instruction, every value and every slot it reads is of the subset below, and all loops
that make it capture the same modes.

The rule names what is fine. Whatever it does not name makes a body ineligible, also what is added to the IR later.

### Control

`nop`, `label`, the branches, `ret`, `void`, `relax`, `assert`, `fail`, `enter`, `leave`, the tests and steps of loops,
and `task-index`.

### Routines

A call of a pure routine whose parameters and value are plain, where the body captures it or finds it further out. Which
routine it is, the launch tells.

So the rule is applied to every pure routine that the program uses as a value, otherwise than by calling it where it is
declared. It has parameters and a value where a body has captures and a result.

What another object, or a later input of a session, may read of the program counts as used.

### Values

- `const` and `skip` (the zero pattern of the mode, a blank for a character);
- `widen` of an integer or a real to a real;
- arithmetic and comparisons of integers, reals, truth values, characters and bits;
- conversions between integers and reals and between their sizes, `ABS`, `BIN` and `REPR`;
- shifts of bits, their places by `ELEM`, and `SET`, `CLEAR` and `TEST` of the GNU prelude;
- `**` with an integral exponent, of integers and reals;
- `sqrt` and the constants of the environment.

Left out are `**` with a real exponent, the functions from `exp` to `arctan`, `bits pack`, strings, transput and complex
numbers.

### Storage

- slots of the body's own frame;
- a slot further out that holds a plain value, a row of them or a pure routine; it goes with the launch
  ([What a routine reads](../vec/bodies.md#what-a-routine-reads));
- of these a constant of the environment, where the whole program stores the slot once, is written into the text;
- a captured row of plain values, by subscripts and for its bounds; a row of structures is none, also where the body
  takes a field of an element: the row of the field, taken outside the loop, is one;
- the element of the result.

### Variables

A local variable of a plain mode, whose name is only dereferenced, assigned to, voided, or kept in a slot that holds
nothing else.

### Written before read

What the body reads of its own storage must be written before on every path from its beginning. A path is not told apart
by its condition. A name that may be one of several variables counts as unwritten.

Otherwise the host would read what an earlier turn left there, and a device something else.

A variable declared without a value is written by its first assignation. With `--opt` the zero pattern is stored where the
declaration stands, if a path needs it, so more bodies are eligible.

### Modes

| In a body | Modes |
|---|---|
| values | integers and bits of 8 to 128 bits, truth values, characters, `REAL`, `SHORT REAL` |
| captures | the same, and rows of them |

A captured value of another mode is allowed where the body never loads it. The optimiser leaves such captures behind, so
more bodies are eligible with `--opt`.

### What stands beside the verdict

- the first reason why a body is not eligible, and its instruction;
- the formats it needs, and the checks of all its operations;
- its captures, as the record of a piece of the loop holds them (`args_record`);
- the kind of the result;
- its *profile*: the operations of one pass by class, the bytes read and written, those operations of integers that a
  device does beyond the host's (of 128 bits, and every quotient), and whether it has a loop;
- what it reads further out: the links to follow, the slot, the kind;
- the calls it makes, each with the capture that holds the routine.

#### The profile

It is a mix of operations, not a cost. The layer of devices scales it.

A power whose exponent is a small denotation counts its products. With any other exponent it counts as a loop of the body.

### Where to see it

`pa68ir --vec-bodies` prints the verdicts, those of routines with the word `function`, and the emitters write them into the table of sites. A wrong one shows in no
value.

The verdict is for the checks in force at the places of the body's operations: from `--check=LIST` and the pragmats, and for
a routine of a module compiled for itself from that compilation.

## The text for a device

`OPENCLC` (`src/backend/openclc.a68`) writes OpenCL C for every eligible body, from the same IR, and `NVPTX`
(`src/backend/nvptx.a68`) writes PTX. `pa68ir --vec-texts` prints both.

An operation that may fail on the host gives the iteration up in the text, which
[marks it](../vec/bodies.md#an-iteration-that-the-device-would-not-give).

The text of a routine, and that of a body that calls one, has
[marks](../vec/bodies.md#the-marks) for what the launch puts in.

A form that a module cannot write leaves the body
without its text, and then no device that takes this text runs it.

Neither module decides what is eligible. That is `DEVSUBSET`'s alone.

## How this is checked

- `tests/vec/bodies.a68` has a body for every case, with its verdict beside it.
- `tests/tools/devtext-check.py`, in `make check-vec`, compares the verdicts with these and with a second reading of the
  rule, over the tests and the library.
- The same tool reads every PTX text by `tests/tools/ptxbody-check.py`: each form is one that is allowed, each real result
  is judged before it is used, and no element is read or written but behind the tests of its subscripts.
- `tests/vec/bodies/body_forms*.a68` have every operation in every size, computed by each kind of device.
- [Generated programs](../validation/generated.md#loops-on-devices) hold the verdict of every loop they contain.

### Texts put together

With `--hand`, `devtext-check.py` has the layer put bodies and routines together, in every way that fits, and reads the
whole texts: every name and every label once, every jump to a label that is there.

`tests/native/hand_texts.c` does it, the layer's own file without a program around it.
