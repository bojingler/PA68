# A Markdown unit through the neutralizer (D25)

The neutralizer blanks the prose and folds `**begin**` to `BEGIN` for ga68.

```a68
**begin**
  **mode** Pair = **struct** (**int** lo, hi);
  Pair p = (3, 4);
  **int** sum_of_pair = lo **of** p + hi **of** p;
  puts ("sum " + whole (sum_of_pair, 0) + "'n")
**end**
```
