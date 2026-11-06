# A literate PA/68 unit (D25)

Prose outside the fences is comment. The first fenced block declares a type:

```a68
**mode** Point = **struct** (**real** x, y);
```

Text between the blocks is comment too, even `**begin**` or ```fences``` inline.

```
**proc** norm = (Point p) **real**: sqrt (x **of** p ** 2 + y **of** p ** 2);
Point origin = (0.0, 0.0);
**real** r = (norm (origin))**2;     { a ** after a bracket is the operator }
```

```sh
echo "this block is in another language and stays comment"
```

```pa68
print ((r, newline))
```
