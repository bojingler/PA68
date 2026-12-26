# Frames by name, modules for linking, attempts of a session

How a text reaches storage and routines that are not its own. [The emitter](emitter.md) has the rest.

## Frames by name

A static frame belongs to the program or to a module that is elaborated at most once. It is taken by its symbol,
`pa_gN`. Only frames of activations are reached along the chain of static links (`frame_into`).

Above a static frame there are static frames only. So the static link of one is read by nothing, which separately
compiled modules rely on.

`tests/tools/byname-check.py` reads the decision from the native and the C text.

## Objects of modules compiled for linking

A packet compiled with `pa68c --module` writes its own routines only, under the *key* of its module, which is its name
in small letters.

### Symbols

| Symbol | What it is |
|---|---|
| `pa68m_KEY_module`, `pa68m_KEY_postlude` | the routines of the module |
| `pa68m_KEY_g` | its frame |
| `pa68m_KEY_sK`, `pa68m_KEY_pK` | the slot, and the routine, of the declaration at place K of the interface |
| `pa68m_KEY_register` | the routine that makes the object known to the runtime |
| `pa68n_KEY` | the name of its file, which the program defines |
| `pa68d_KEY_DIGEST` | the digest: a program built against another interface does not link |

### Facts for the link

The section `.pa68` is not loaded. It says whether the object is a program or a module, of which engine, with which
libraries, and which C functions its text takes for pure. The wrappers read it at the link.

### The record

The section `pa68_record` has the record of the unit (`spec/observability.md` O-4.2). `artifact_record` in
`src/syntax/compilation.a68` makes its lines once a compilation, for the text and for the interface.

The linker puts the records of all units behind one another. It names both ends of the section, `__start_pa68_record` and
`__stop_pa68_record`.

The constructor in `rt/c/pa68start.c` answers `--pa68-record` from there, before anything of the runtime begins. Another
start pays one comparison.

`pa68link --record` reads the section of a file. The wrappers hand their `--pa68-record` to it.

The compiler, for an interface, and the wrappers, for every object of a link, compare the manifest version and the memory
model with the installation's (`E-MOD-23`). `make check-version` holds the installation's to `spec/manifest.md`.

### Places

The definitions of the module's outermost range are ranked by position, in the object as in the interface. They are the
first slots of the module's routine.

### The standard environment

It is the program's. The object reaches it by the program's names, and its slots by `pa_sN_K`, which a program with
external units defines.

### The program's side

A program with external units

- reaches their slots through the aliases, in one instruction;
- calls their routines by symbol, with the module's frame as static link;
- gives each external module the frame that it takes its age from (Lindsey and Boom, 3.6.2.c);
- registers every object before anything else;
- refers to every digest.

### Positions

They carry the key beside the node, so that every object has its own.

An object has the positions of its own unit, and those of other units' texts that its code names. So another module's
routine, put in place there by the optimiser, fails at its own line.

### Checks

An object registers its checks by its key. Code of a unit that was compiled under other checks than its own, as a
routine put in place, is registered by its nodes.

The runtime asks by node only where some code has other checks than the program, and only where a value would fail.

### Descriptors

An object holds those of the modes that its own text names. A whole program holds every mode's.

### The C emitter

It does the same with aliases of functions and variables.

## Position-independent mode

`generate_native_pic` emits one *attempt* of a session (`doc/repl.md`): the units from `first_unit` on.

### Prefixes

Every attempt has a prefix for its symbols (`pa_aK_`). Routine numbers and the layout of frames stay the same from
attempt to attempt. So an earlier declaration is reached by its attempt's prefix and the same number.

### What is exported

The routines, and the frames of modules. Thunks, frame maps, descriptors, constants and positions are local to the
object.

### How things are addressed

| Thing | Address |
|---|---|
| a call | as in a program |
| a routine or frame of another attempt, a variable of the runtime | through the global offset table |
| the attempt's own symbols | relative to the program counter |
| the state of a thread | the model `initial-exec`, through a register that is free at that place |

### The entry

`PREFIXentry` registers the object's globals, positions and names with the runtime, and runs the attempt's modules and
its program. The host (`rt/c/pa68jit.c`) builds, loads and runs it.

A failure sets the status and comes back to the host.
