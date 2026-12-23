mod ways.a68; mod setters.a68; mod above.a68
for m in ways setters above; do echo "-- $m"; sed -n 's/^pure @p[0-9]* //p' $m.pa68i; done
prog main.a68
echo "-- the program"; go
# a name is written without its layout: a tag over two lines, the second of which looks like the header's end
echo "-- a tag over two lines"
printf 'MODULE ODD = DEF PUB PURE PROC over\ndeclarations 3 = (REAL x) REAL: x + 0.25; PUB PURE OP (STRUCT (REAL re\nmainder)) REAL PART = (STRUCT (REAL re\nmainder) s) REAL: remainder OF s; SKIP FED\n' > odd.a68
printf 'ACCESS ODD BEGIN STRUCT (REAL remainder) s; remainder OF s := 1.5; print ((fixed (over declarations 3 (PART s), 0, 2), newline)) END\n' > odd_main.a68
mod odd.a68; sed -n 's/^pure @p[0-9]* //p' odd.pa68i
prog odd_main.a68; go
# and so are the names of files: a header has a line for each fact
echo "-- the names of files over two lines"
printf 'MODULE EVEN = DEF PUB PURE PROC half = (REAL x) REAL: x / 2; SKIP FED\n' > $'ev\ndeclarations 3.a68'
printf 'ACCESS EVEN BEGIN print ((fixed (half (1.5), 0, 2), newline)) END\n' > even_main.a68
"$NC" $OPT -c $'ev\ndeclarations 3.a68' -o $'even\ndeclarations 3.o' || echo "refused"
sed -n '/^declarations/q;s/^file //p;s/^object //p;s/^pure @p[0-9]* //p' even.pa68i
cp $'even\ndeclarations 3.o' 'even declarations 3.o'; prog even_main.a68; go
# the directory an interface is found in stands in no line of its own either: a second line would be a mark
echo "-- the name of a directory over two lines"
dir=$'odd\npure @p1 verified\nplace'; mkdir "$dir"
printf 'MODULE LOW = DEF PUB PURE PROC (REAL) REAL low = NEST PURE C "floor"; SKIP FED\n' > "$dir/low.a68"; mod "$dir/low.a68"
printf 'MODULE HIGH = ACCESS LOW DEF PUB PURE PROC high = (REAL x) REAL: low (x); PUB PURE PROC (REAL) REAL same = low; SKIP FED\n' > high.a68
"$NC" $OPT -I "$dir" -c high.a68 -o high.o || echo "refused"; sed -n 's/^pure //p' high.pa68i
nm high.o | sed -n 's/.* U \(pa68m_low_[a-z0-9_]*\)$/\1/p'   # (nor does it hide the facts behind it: the module's key is in the symbols)
# a carriage return ends no line: the name of a file keeps it
printf 'MODULE RETURNED = DEF PUB PURE PROC third = (REAL x) REAL: x / 3; SKIP FED\n' > $'re\rturned.a68'
"$NC" $OPT -c $'re\rturned.a68' -o returned.o || echo "refused"; sed -n 's/^file //p' returned.pa68i | cat -v
# an interface whose key or digest is not what the compiler wrote is refused by its reader, not by an assembler
echo "-- a changed interface"
cp even.pa68i even.whole
sed 's/^key even$/key even 1 ("/' even.whole > even.pa68i; step "$NC" $OPT even_main.a68 -o even_prog
sed 's/^\(digest .\{8\}\)./\1(/' even.whole > even.pa68i; step "$NC" $OPT even_main.a68 -o even_prog
sed 's/^digest .*/digest/' even.whole > even.pa68i; step "$NC" $OPT even_main.a68 -o even_prog
cp even.whole even.pa68i
# a mark is worked out once: forty second names, each a choice of the one before; and two in terms of each other
echo "-- a chain of choices"
{ echo 'MODULE CHAIN = DEF MODE Fn = PURE PROC (REAL) REAL; Fn trunk = NEST PURE C "trunc"; INT one = 1; Fn x0 = (REAL x) REAL: trunk (x) + 1;'
  for i in $(seq 1 40); do echo "PUB Fn x$i = (one > 0 | x$((i - 1)) | x$((i - 1)));"; done; echo 'PUB Fn m1 = (one > 1 | m2 | x0), m2 = (one > 1 | m1 | x0); SKIP FED'; } > chain.a68
mod chain.a68; sed -n 's/^pure @p[0-9]* \(.* [xm][124]0*\)$/\1/p' chain.pa68i
