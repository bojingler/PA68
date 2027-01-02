# Refused modules and calls of C, case by case

The codes of [the tables](../diagnostics.md) about modules and C functions whose condition has several cases.
[Modules](../modules.md) and [C libraries](../foreign.md) say how each works.

## Modules

### `E-MOD-1`

The words of the module facility are `MODULE`, `DEF`, `FED`, `POSTLUDE`, `ACCESS`, `PUB` and `NEST`. While the facility
is enabled no mode, operator or priority has such a name.

With `--report` the facility is disabled, and the words are free. `pa68lex` has `--no-modules` for it too.

### `E-MOD-2`

| Told | What is missing |
|---|---|
| by the compiler | a module that no range around the access clause declares, no revelation there reveals, no packet declares and no file defines; the message names the directories |
| at the link, by `pa68nc` or `pa68cc` | the object of a module that was compiled apart |

### `E-MOD-6`

A prelude is declarations and units, a postlude is units, and each is separated by semicolons. So there is no
declaration directly in a postlude, and no comma between units in either.

A label or a completer there is `E-SYN-54`.

### `E-MOD-9`

| Told | What does not fit |
|---|---|
| by the compiler | an interface requires a module whose interface was found with another content |
| by the compiler | no interface is found for a module that a packet compiled for linking names, or an interface requires |
| at the link | an object was compiled against another interface of a module than the object given has |
| at the link | a module's object is given to a program that was not compiled against its interface |

Compile the modules again, those first that others access.

### `E-MOD-14`

An access clause invokes a module where PA/68 cannot do it. No rule of the module facility says so; the message has the
reason.

| Where it is refused | What to do |
|---|---|
| in the text of a parallel constituent | access the module around the parallel clause |
| in a format text or a bound, with no routine text, loop or label between | access the module around it |

A bound of a mode of a [module on the stack](../ir/modules.md) that is a routine of its own is refused too, where the
mode is applied in the text of another module on the stack.

#### Modules compiled apart

Only an access clause of the particular program that is elaborated once invokes such a module. So it is refused

- in a routine, in a loop, behind a label;
- in a module's text, and together with a module on the stack;
- in a packet that is compiled for linking.

### `E-MOD-15`

No access clause invokes a module of a range in a session's input, or in a module that is compiled for itself. No rule
of the module facility says so.

In a packet compiled for linking such modules are taken: the program's access clause invokes the packet.

### `E-MOD-20`

| Reason | What to do |
|---|---|
| the interface was written by another compiler | compile the module again |
| its object is of another engine or for another target | the same |
| its key or its digest is not as the compiler wrote it | the same |
| it was compiled against another standard environment | the same |
| the module's key, its name in small letters, gives the same number as another's; positions in objects are told apart by it | rename one |

### `E-MOD-21`

A packet that is compiled apart is one module text. What its interface cannot describe is refused:

- a mode with a bound that is a routine of its own (as for [`E-EFF-100`](bodies.md#e-eff-100));
- a module that the module publicizes;
- a second name for a routine whose mode cannot be written as a declarer, because it holds itself;
- more nodes than the positions in an object can tell apart.

### `E-MOD-23`

Every object says under which version of the baseline manifest it was made, and under which memory model. The objects of a
program and the runtime they are linked with must agree on both.

| Told | What does not fit |
|---|---|
| by the compiler | the interface of a module, whose object the program would be linked with |
| at the link | an object, or one that has no record: an earlier compiler made it |

Compile it again. [`--pa68-record`](../options/programs.md#under-what-a-program-was-made) shows what an object says.

## C functions

### `E-FFI-2`

- The mode required is none a C function or a C object can have, or a parameter or the result is of such a mode.
- An object's value is asked for where its address is meant (`&`), or the other way round.

### `E-FFI-15`

`callback` and `release callback` are routines that you declare in one shape: an identity declaration, no operation, of
a routine text with one parameter.

| Intrinsic | Its parameter | It yields |
|---|---|---|
| `callback` | a routine that C may call | `FOREIGN` |
| `release callback` | a `FOREIGN` | `VOID` |

### `E-FFI-16`

A pending part has at most one unit for each routine parameter of a C function, or one for that of the intrinsic
`callback`. Refused are

- a pending part on any other hole, and more units than routine parameters;
- a unit that needs an environ;
- a unit for a routine that yields `VOID` or a structure.

### `E-FFI-17`

A C symbol of one of these forms would meet a routine or a table of the program itself. `1` stands for any number.

| Written by | Behind | The forms |
|---|---|---|
| the native backend | `pa_`, or `pa_a1_` in a session | `r1`, `r1_tag`, `g`, `g1`, `s1_2`, `th1`, `map1`, `cba1`, `cbi1`, `vb1` |
| the same | the same | `desc_1`, `fields_1`, `offsets_1`, `name_1`, `vecsites_1`, `vecuses_1`, `vecprofiles_1`, `digest_1` |
| the same | the same | `entry`, `level_check`, `globals`, `npos`, `npos_count`, `unit_name`, `native_entry`, `native_globals`, `native_global_count`, `native_checks`, `program`, `pos`, `unit_checks_of` |
| the C backend | nothing | `r1`, `th1`, `g1`, `str1`, `str_1_2n`, `str_1_2v`, `copy_1`, `assign_1`, `init_1`, `variant_1`, `scope_1` |
| a module compiled apart | | whatever begins with `pa68m_`, `pa68d_` or `pa68n_` |
| both backends | | `main`, where a compiled program starts |

A C function of your own that has such a name: rename it, or call it through another one.
