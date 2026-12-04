# The IR listing of a Markdown document

The listing (X175) shows the code lines of a forward run and leaves the prose out.  This block declares a counter:

```a68
**begin**
  **int** count := 0;
```

A block of another language is no code, and neither is its text:

```sh
count=7
```

Behind it, the loop; a blank line inside a code block is a line of the program:

```
  **to** 3 **do**

    count +:= 2
  **od**;
  print ((whole (count, 0), new_line))
**end**
```
