# (X248) a module of a thousand pure holes and as many routines over them: what an accessor pays for the lines of its
# interface grows with them and not with their square (a pass asks at every hole and routine what a header says, an
# emitter at every routine of another module that a text names)
{ echo "MODULE MANY = DEF"
  for k in $(seq 1000); do
    echo "    PURE PROC (REAL) REAL c_$k = NEST PURE C \"floor\"; PUB PURE PROC over_$k = (REAL x) REAL: c_$k (x) + 1;"
  done
  echo "    SKIP"; echo "FED"; } > many.a68
mod many.a68
for m in trusted verified-over-trusted verified; do echo "$m $(grep -c "^pure @p[0-9]* $m " many.pa68i)"; done
{ echo "MODULE UPON ="; echo "ACCESS MANY"; echo "DEF"   # (twenty a routine: the C compiler takes half a minute over a routine of a thousand)
  for p in $(seq 0 49); do
    echo "    PURE PROC part_$p = (REAL x) REAL: 0$(for k in $(seq $((20 * p + 1)) $((20 * p + 20))); do printf ' + over_%d (x)' $k; done);"
  done
  echo "    PUB PURE PROC upon = (REAL x) REAL: 0$(for p in $(seq 0 49); do printf ' + part_%d (x)' $p; done);"
  echo "    SKIP"; echo "FED"; } > upon.a68
( ulimit -d 1150000; mod upon.a68 )
sed -n 's/^pure @p[0-9]* \(.* upon\)$/\1/p' upon.pa68i
prog main.a68
go
