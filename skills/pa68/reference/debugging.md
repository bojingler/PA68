# Looking at a program in gdb

`pa68nc -g` describes a native program to a debugger. Compile without `--opt` for this: the optimiser leaves most
variables no place. Expressions are typed in the syntax of C.

```algol68 program shop.a68
BEGIN
  MODE Item = STRUCT (STRING name, INT count);
  [1 : 2] Item shelf := (("nut", 3), ("bolt", 12));
  PROC total = ([] Item items) INT:
    BEGIN INT sum := 0;
          FOR k TO UPB items DO
            sum := sum + count OF items[k]
          OD;
          sum
    END;
  print ((whole (total (shelf), 0), newline))
END
```
```output
15
```

```sh run
"$PA68"/pa68nc -g shop.a68 -o shop
gdb -nx -batch -ex "break shop.a68:9" -ex run -ex "print sum" -ex "print k" -ex up -ex "print shelf[2].count" ./shop 2>/dev/null | grep '^\$'
```
```output
$1 = 15
$2 = <optimized out>
$3 = 12
```

- `break FILE:LINE`, `break ROUTINE`, `start`, `next`, `step`, `up`, `backtrace`, `info locals` work as for C.
- `<optimized out>` says that a variable has no value there: it is not declared yet, its range has ended, or a jump may
  have passed over its declaration. A value that is shown is right.
- `print name` of a `REF` writes an address, `print *name` what it refers to.
- `gdb` does not check subscripts.
- `finish` does not show the value that a routine yields; the variable that receives it does.

## The package

A package for `gdb` writes unions, rows inside rows, routines and futures as the language has them, and knows the logical
tasks. `DIR` is the prefix of an installation or a build directory; `source` with the same path loads it in a session:

```sh fragment
gdb -x DIR/share/pa68/gdb/pa68-gdb.py ./prog
```

| Command | Writes |
|---|---|
| `pa68 print *column` | any value, also a row whose elements lie apart in storage |
| `print $at (a, 2, 3)` | an element, with its subscripts checked |
| `pa68 environ` | the identifiers that are seen from the selected frame |
| `pa68 tasks`, `pa68 task path` | what each thread runs; the path as diagnostics have it |
| `pa68 futures` | the futures and what they have come to |

A native program without `-g` has lines and routines in `gdb`, and no variables. Through C (`pa68cc -g`) `gdb` stops at
the lines of the source and shows the variables of the C text.
