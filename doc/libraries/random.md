# Random numbers

The generator of the module `RANDOM`, and the Report's generators in the standard prelude. Both give the same numbers on
every engine and every processor, and at any number of workers.

## Which one to use

| You want | Use |
|---|---|
| random numbers in a deterministic body or a pure routine text | `RANDOM`, or `next_random` of a variable of the body's own |
| a sequence that you can begin again | either, from the same start |
| a few numbers in a plain program | `random` |
| numbers of another size than `REAL` | the Report's generators |

## The module `RANDOM`

[The library](../libraries.md#random-random-numbers-from-a-seed) has its names and an example.

### The seed of an integer

Two integers have two seeds. The sequences of small integers, and of integers side by side, begin as differently as any
others.

One integer is an exception: `- max_int - 1` has the seed of 0.

### The generator: xorshift64*

`next_seed` combines the state by exclusive or with itself shifted 12 places to the right, then 25 to the left, then 27
to the right.

`random_value` multiplies the state by 2685821657736338717 modulo 2 ** 64. It takes the upper 53 bits of the product over 2
** 53.

A sequence passes all 2 ** 64 - 1 states that are not zero before one returns.

`seed_of (n)` is an output of SplitMix64: the n-th behind the state 2 ** 63, and for a negative `n` the one so many
before it.

### A seed of your own

A state of zero stays zero, with the value 0.0. `seed_of` yields none. A program that makes a `Seed` out of bits of its
own must avoid it.

## The Report's generators

They need no access clause. The standard prelude has them for every size of `INT` and `REAL` (RR 10.2.3.12.k, 10.5.1).
`L` is the size, as in `long_random`.

| Name | What it is |
|---|---|
| `L next_random (a)` | replaces the integer that `a` names by the next one of a sequence, and yields the real from 0 up to, not including, 1 that belongs to it |
| `L last_random` | a variable of the size |
| `L random` | `L next_random (L last_random)` |

The sizes are apart: `short_random` does not move `last_random`.

### Where a sequence begins

`L last_random` begins at half of `L max_int`, rounded to an integer.

Assign to it to begin a sequence of your own choice. The same assignation begins the same sequence again.

### In a deterministic body

`L random` and `L last_random` are shared by the whole program. A deterministic body or a pure routine text that applies
one is refused (`E-EFF-4`).

`L next_random` of an integer that the body declares itself is allowed.

### The reals

They lie at equal steps, and each is as likely as another. The greatest is one step below 1.

The step is the distance that values of the size have just below 1. So the smallest size has two different reals, 0 and
0.5, and the next has sixteen.

A `REAL` that is drawn and then shortened to such a size can round to 1.

### Take the upper places

The lowest places of a draw repeat early. A program that wants one of a few values takes them from the upper places:
`ENTIER (6 * random)`.

### The sequences

| Size | `L next_random (a)` makes `a` | The real |
|---|---|---|
| `SHORT SHORT SHORT` | `(a * 93 + 53) MOD 2 ** 7` | the upper bit over 2 |
| `SHORT SHORT` | `(a * 6349 + 23987) MOD 2 ** 15` | the upper 4 bits over 16 |
| `SHORT` | `(a * 1537436533 + 506952121) MOD 2 ** 31` | the upper 24 bits over 2 ** 24 |
| none | `(a * 6364136223846793005 + 1442695040888963407) MOD 2 ** 63` | the upper 53 bits over 2 ** 53 |
| `LONG` | `(a * 153768694881664918790288820067665170669 + 109868892285679042574255323937582682217) MOD 2 ** 127` | the upper 64 bits over 2 ** 64 |
| `LONG LONG` | `(a * 50141207163067146115882814002305138341 + 53870916543990694728593683146796803677) MOD 2 ** 127` | the upper 64 bits over 2 ** 64 |

- A sequence passes every integer from 0 to `L max_int` before one returns.
- Every size has numbers of its own, so the same integer given to two sizes begins different draws.
- No draw overflows. An integer below zero counts modulo `L max_int + 1`.

### Periods of the last bit

| Size | Period |
|---|---|
| `SHORT SHORT` | 4096 |
| `SHORT` | 256 |
| none | 2048 |

## How this is checked

`tests/tools/random-check.py`, in `make check-lib`, has every generator as a model in whole numbers.

- The model is asked first: the published outputs of SplitMix64, the whole period of the two smallest sizes, equal
  shares, neighbours and triples, the first draws of small seeds, and that no two sizes draw the same numbers.
- Then the engines are compared with it, from states and integers drawn at random and from the ends of every size.
