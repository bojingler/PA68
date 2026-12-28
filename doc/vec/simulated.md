# The simulated device

`sim:FILE` attaches devices that exist only in a record file. They are for tests of PA/68 and of programs, on any
machine (`rt/c/pa68vec_sim.c`).

## The idea

Wherever its record says that a real device would behave otherwise than the host, the simulated one does. A layer that
ignores the record then gives wrong values, loses them, or waits.

## Record files

They are in `tests/vec/records`. This one has a device with shared memory:

```text
pa68 device record 1
[device]
name = an example
uuid = 5049a000-0000-0000-0000-0000000000ff
memory.kinds = M0,M2
memory.total = 256M
binary64 = native
sim.sleep = yes
```

### The form

- The first line is as above.
- One to four `[device]` sections follow, and optionally a `[host]` section.
- A line is `KEY = VALUE [STATE]`. Without a state, the value is what the device announces.
- `#` begins a comment. An unknown key is passed over.

`pa68devices --show FILE` writes a file in its canonical form.

## Keys that only it has

### Faults

| Key | Effect |
|---|---|
| `sim.attach = fail` | attaching fails |
| `sim.library = NAME` | the device is there only where the system can load that library |
| `sim.verify = fail`, `hang` | the verification fails, or does not end |
| `sim.map_fail`, `sim.alloc_fail`, `sim.copy_fail`, `sim.launch_fail` | that call fails at the k-th time |
| `sim.renew_fail` | the k-th call for pages without their contents can neither be done nor undone, and the next launch fails |
| `sim.lost_at`, `sim.lost_at_move`, `sim.lost_at_home` | the device is lost at the k-th launch, move to it, or move home |
| `sim.lost_at_look` | it is lost at the k-th copy that [`verify`](verify.md) makes of a result where it lies |
| `sim.late` | a launch never ends |

### Wrong values

| Key | Effect |
|---|---|
| `sim.wrong` | the k-th launch gives a wrong value: its last bit is another |
| `sim.wrong_times` | so many launches from there on do |
| `sim.wrong_at = first`, `middle`, `last`, `all` | which element of the launch it is, or every one: the middle one unless set |
| `sim.wrong_how = given` | the launch gives a value for each element that it should not give, and says nothing of it |

The verification of the device is not touched. [`verify`](verify.md) finds such a value.

### Behaviour

| Key | Effect |
|---|---|
| `sim.zero = no` | fresh shared memory holds a pattern |
| `sim.resident = device` | fresh shared memory lies on the device |
| `sim.where = no` | it does not tell where a granule lies |
| `sim.lost_exact = no` | at a loss it does not say what it held |
| `sim.shared_limit` | bounds the shared memory |
| `sim.lie.KEY = VALUE` | it announces VALUE, and behaves by the record |

### Time

| Key | Effect |
|---|---|
| `sim.sleep = yes` | it takes the time that its rates give |
| `sim.hold = FILE` | a loop's body begins when the program has made that file, and the device removes it behind the launch |
| `sim.attach_delay`, `sim.busy`, `sim.lag` | seconds more, for attaching, for every launch, before a loop's body |
| `sim.body_each`, `sim.mark_each` | what an iteration of a loop's body takes, whatever the rates say, and a marked one more |
| `rate.build`, `sim.build` | what the build of a loop's text is thought to cost, by its length in units of 1024 bytes, and with `clock=sim` what it does |
| `sim.host_each`, `sim.host_mark`, `sim.first_each` | with [`clock=sim`](place.md#a-clock-for-the-tests): what an iteration takes a thread of the host, what a marked one does, and what the host's first iterations say |
| `sim.first_behind` | with `clock=sim`: what they say [behind a wait for a device](place.md#behind-a-wait-for-a-device) |

### Bodies of loops

`sim.bodies` says how they run
([Where the simulated device runs a body](bodies.md#where-the-simulated-device-runs-a-body)). `sim.stack` and
`sim.data_stack` are the stacks of its thread.

## Arithmetic

Where the record says that the device is exact, a launch uses the runtime's own kernels. Otherwise it computes as the
record says, so that an offer to such a device shows in the bits:

| Fact | Behaviour |
|---|---|
| `binary64 = none` | binary32 instead |
| `binary32.denormals = no` | values below the normal range become 0 |
| `binary32.div = approximate` | a quotient by a reciprocal |

## Shared memory

### Two views

It is one memory mapped twice, as the program sees it and as the device does. A table says for every granule where it
lies.

A granule on the device is protected in the program's view. When the host touches it, the runtime's handler brings it
home, and the instruction runs again.

So no value goes stale. What is modelled is where a granule lies, and what a move costs.

### What it charges for

Moves by prefetch and by faults, both ways, read copies, and what a full device sends home. Two engines let a move and a
launch overlap where they use different granules.

### System calls

A system call that is given a protected page fails, where a real driver would move the page. So everything comes home
before a C function is called ([Calls of C functions](offer.md#calls-of-c-functions)).

### What it cannot model

A C function that is given storage while another thread's computation moves it. The order of the two is the threads'
own.

## Its report

The simulated device lets its queue run before it counts, so that its figures are of one moment. It does not wait for a
launch that never ends.
