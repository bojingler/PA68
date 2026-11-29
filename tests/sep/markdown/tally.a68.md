# A module compiled separately from a Markdown document

The module `TALLY` of the test `markdown`: `pa68nc -c tally.a68.md -o tally.o` reads the code blocks as the
compiler reads the source, finds a module text, and writes the interface `tally.pa68i` beside the object.
The prose around the blocks is no part of the text.

```a68
**module** TALLY =
**def**
  **pub** **int** count := 0;
  **pub** **proc** bump = (**int** by) **int**: count +:= by;
  **skip**
**fed**
```

A line of prose behind the module.
