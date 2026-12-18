# A malformed UTF-8 sequence in the prose of a literate source (X219)

The prose is part of the source, which is UTF-8 (spec/manifest.md 3.3): a byte that begins nothing, ÿ        here,
is E-LEX-100 as it is in the code.

```algol68
**begin** print (("ok", newline)) **end**
```
