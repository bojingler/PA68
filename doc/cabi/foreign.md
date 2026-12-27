# Calls of C functions

What the engines make of a formal hole onto C, of the arguments it is given, and of a C object. The rules a program may
rely on are in `spec/foreign_interface.md`; how libraries are found is in [C libraries](../foreign.md).

## The call

A hole `NEST C "symbol"` of a routine's mode is a routine of the program, with the primal scope. Its body is one
instruction, `foreign`, on its parameters.

A call of an identifier that is declared as such a hole is that instruction in place.

An interface carries such a declaration as it is written. So the same holds for the identifiers of a module that is
compiled for itself.

A function's hole in parentheses or in a cast is a routine value, and a call of it is a call of that value.

### In C

The values of the mappable modes have their C representation already, so the instruction is a plain call:

```c
extern double pa_f_27341(double, int32_t) __asm__("ldexp");
double v27341 = pa_f_27341(v27339, v27340);
```

The declaration stands where the call is, under a name of its own. The assembler label binds it to the symbol. So

- it cannot clash with a declaration in a header;
- the compiler knows no builtin of that name, and the call is the library's function, never a constant folded at compile
  time.

### In native text

It is the same call with the backend's own calling sequence. The layout of structures and their classes are one text for
the native emitter and the interpreter, the module `CABI` (`src/backend/cabi.a68`: `c_size_of`, `c_align_of`,
`field_offset`, `classify`).

### The word around it

Both texts store the call's node in a word of the thread before the call, and 0 behind it, for [the message at a fault
in the function](failures.md#a-fault-inside-a-c-function).

Natively and through C these are the same two instructions, which address the word through the thread's register.

Through C they are statements of the assembler. So the C compiler carries no address of the thread's over the switch in a
call marked `BLOCKING`, and leaves no store out.

### C's `errno`

What a function leaves in `errno` is the program's until its next call of one ([how long](../foreign.md#how-long-the-number-holds)).
The runtime works in between, and its own calls of the system may change the value. So every such place keeps it:

- in C, `KEEP_ERRNO` at the head of a block (`rt/c/pa68par.c`, `rt/c/pa68vec.c`);
- in the system layer, a `KeptErrno` (`rt/sys/src/gc.rs`);
- in the interpreter, `ffi_errno`, which goes with a call that is out.

The kept value lies on the stack in use. So it goes with a constituent whose call ran on another thread.

The root of a negative number is made without the C library, whose `sqrt` would change it.

A new place that asks the system keeps it too.

### In the interpreter

It has neither declaration nor sequence, and goes through the generic caller `rt/c/pa68ffi.c`:

1. The function is found by `dlsym`.
2. The arguments are handed over one by one: six integer registers, eight for reals, thirty-two words of the stack.
3. The call is made through one function type that takes them all.

The interpreter reaches the caller through holes of its own (`src/sysio/foreigncalls.a68`), which have the modes of the
platform's word and of binary64 only.

A `long double` that no `double` holds crosses as its sign, the halves of its significand and its exponent, so exactly.

## Arguments by value

| Value | How it goes |
|---|---|
| an integer narrower than a register | extended to the whole register, or to its whole word on the stack, on every engine |
| `LONG INT`, `LONG BITS` | `__int128`: two registers, or whole on the stack |
| `LONG REAL` | `long double`, on the stack |
| a structure whose fields all have C types | the C `struct` of them, by the System V classification |

On the stack a 128-bit integer, a `long double` and a structure that holds one are aligned at sixteen bytes. After an
odd number of words, one is left out before them.

The native backend keeps to this in its own routines too.

### Results

- A `BOOL` is what the C value is `!= 0`.
- The second eightbyte of a structure comes in the next register of its own class. So an integer behind a real is in
  `%rax`, and a real behind an integer in `%xmm0`.
- A structure that is one `long double`, however deep, is a result on the x87 stack. As an argument it lies in memory.

### Truth values

The compiled engines make 0 or 1 of what C may have written as a truth value, behind the call: a result, a field of one,
storage behind a name, the elements of a row behind a name.

Behind a name it does not matter whose the storage is. A byte that is neither 0 nor 1 becomes 1, if it can be written, and
a constant of C's stays as it is.

## Names and rows

They lend storage to the function for the call (`spec/foreign_interface.md`, section 4.1).

| Actual parameter | What C is given |
|---|---|
| a name | its pointer |
| a row | three arguments: the first element, the number of elements, the stride in elements |
| a row behind a name | the same, read through the name |
| a row behind `NIL` | a null pointer, 0 and the stride 1 |

### A row that is a value

A copy is handed over, unless the value was made for this call alone (`fresh_for_call` in `src/ir/ir.a68`). So C cannot
write into a value that the program still has.

### The row behind an element

`c (row[1], n)` is C's way to hand on an array. The lowering writes `lend-row` before such a call ([the IR](../ir.md)),
and the engine treats the whole row as lent.

That costs a walk over the row at every call:

| Engine | Where the row is walked |
|---|---|
| native, C | where the elements have [bytes that are no value](#bytes-that-are-no-value), or truth values; not for `[] INT` |
| the interpreter | always, because it lays the whole row out |

A name through an identity is one element: `REF S e = row[i]; c (e)`. A loop that hands on every element of a long row
should name them this way.

### In the interpreter

It lays names and rows out in storage of the generic caller, and takes them back after the call (`pa_x_ffi_storage`).
What a call lends is a list of things, each a run of cells of one mode.

- The largest is lent first, and a structure before a field that is as large.
- A thing whose cells all lie in lent storage at equal distances gets no storage of its own.

Section 12 of the specification says which cells share a place there.

## Bytes that are no value

A structure may have padding, and a `long double` has six bytes behind its ten. A C function sees zeros there, in
everything a call gives it. The one exception is storage of a C library:
[Whose storage is written](#whose-storage-is-written).

`c_value_bytes` in `src/backend/cabi.a68` is the one rule for which bytes these are. Both emitters make a table of them
for the modes that their text gives to C.

### Where the zeros are written

| What the function is given | Natively | Through C |
|---|---|---|
| a structure in registers | a mask, as each eightbyte is loaded | a cleared copy of the runtime (`pa_x_c_value`) |
| a structure in memory, a long real | in the copy on the stack | the same copy |
| what lies behind a name | in place, `pa_x_c_pad` | the same |
| a row, element by element | in place, `pa_x_c_pad_row` | the same |
| the whole row behind an element | in place, `pa_x_c_pad_around` | the same |
| a C object that was assigned by its identifier or a selection from it | in place, `c-clean` | the same |

The passes in place look first, and write only a byte that is not zero. Clean storage may be read by others at that
moment.

### Whose storage is written

Only the program's own:

- a name of a newer scope than the primal one refers to a variable of the program;
- a name of the primal scope does where it lies in a block of the collector, or on the data stack that holds the
  variables of modules elaborated once or of a session's inputs.

An object of a C library may be a constant, and is not written. Nor is storage that a C function handed out, also behind
a row made of such a name. The collector is asked without a lock (`pa68_gc_in_use`).

### Why the C text does not clear the copy itself

No C standard says that a compiler hands a variable over as it lies. The system's compiler, with the optimiser, was seen
to take a structure from the variable the copy was made from.

So the runtime makes the copy. The text hands over a large structure as an array of bytes, and a `long double` as a
structure of itself.

### What it costs

A pass over what is lent, at every call, and through C a call of the runtime for each such value. A program without such
parameters has the text it would have without the rule.

## A call that may wait

A hole marked `BLOCKING` has the call between `blocking begin` and `blocking end`. Between the two the text has the one
call and nothing of the runtime.

So whatever is made for the call stands before the first: the passes above, copies of rows and of values. The copies are
given back behind the second.

Where the call then runs is in [Parallel clauses](tasks.md#a-c-function-that-waits).

## C objects

A hole of a mode that is no routine is one instruction, `foreign-object`: the object's name, or its value now.

| Engine | How it reaches the object |
|---|---|
| C | `extern M pa_o_N __asm__ ("symbol")`, and the name is its address with the primal scope |
| native | the global offset table, also for an input of a session |
| the interpreter | a table of the objects that the process has taken |

A truth value that is read is made 0 or 1.

### The interpreter's table

A cell cannot lie in C's memory. So every scalar of an object is written before a call of a C function, where the
program changed it, and read back behind the call.

The table is the process's and not a run's: a session runs the interpreter anew for every input. So it holds the kinds
and sizes of the C types, and no mode of a compilation.

## Libraries

`PR link "name" PR` becomes a line at the head of the compiler's text: `# pa68 link: name` in assembly, a comment in C.
`pa68nc` and `pa68cc` read these lines and hand the libraries to the linker.

The interpreter and the interactive engine load the libraries before the program runs (`load_foreign_libraries`).

## How this is checked

- `tests/tools/errno-check.py`, with `tests/ffi/errno`: C's `errno` behind a call, with functions of the C library that
  change it whenever they succeed.
- `make check-ffi`: the programs of `tests/ffi` on every engine, and generated calls whose C driver gives the expected
  output.
- `tests/native/ffi_test.c`: the generic caller.
- `tests/ffi/padding.a68` fails where a byte that is no value comes through; `tests/tools/cpad-check.py` reads the text
  of the calls.
- `tests/tools/waits-check.py`: what stands between the two holes of a call that may wait.
- `tests/tools/rowpass-check.py` bounds what the pass over a row costs.
