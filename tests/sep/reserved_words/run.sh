# the words the extensions reserve, declared by a module (Foundation 1.7, 10.3): refused in the module's own text, compiled
# for itself; and in the interface of a module compiled before a word was reserved (the interface, which holds the
# module's text, edited to declare VEC and AWAIT where it declared other words), whether or not the program applies one
echo "-- a module that declares them, compiled for itself"; step "$NC" -c reserves.a68 -o reserves.o
echo "-- an older module"; mod older.a68; prog unapplied.a68 older.o; go; prog applied.a68 older.o; go
sed -e 's/Pair/Vec/g' -e 's/HOLD/AWAIT/g' older.pa68i > edited; mv edited older.pa68i; rm older.a68
sed -e 's/HOLD/AWAIT/g' applied.a68 > edited; mv edited applied.a68
for p in unapplied applied; do echo "-- its interface with words reserved since, $p"; if [ -z "$REF" ]; then step "$NC" $p.a68 older.o -o prog; else PROGFILE=$p.a68; go; fi; done
