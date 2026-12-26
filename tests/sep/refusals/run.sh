mod plain.a68
for p in inroutine inloop inpar; do echo "-- $p"; if [ -z "$REF" ]; then step "$NC" $p.a68 -o $p; else PROGFILE=$p.a68; go; fi; done
echo "-- a packet that invokes"; step "$NC" -c user.a68 -o user.o
echo "-- bounded"; step "$NC" -c bounded.a68 -o bounded.o
echo "-- shelf (a bound that names its mode in a branch never taken)"; step "$NC" -c shelf.a68 -o shelf.o
echo "-- towers (bounds that generate their own modes again)"; step "$NC" -c towers.a68 -o towers.o
echo "-- outer"; step "$NC" -c outer.a68 -o outer.o
echo "-- labelled (a label and a completer directly in the prelude: E-SYN-54, D123, D124)"; step "$NC" -c labelled.a68 -o labelled.o
echo "-- the stroppings of a particular program"; step "$NC" --point -c plain.a68 -o plain2.o; step "$NC" --supper -c plain.a68 -o plain3.o
echo "-- a module text written in them (X264: it was compiled as a program, to an object without an interface)"
printf 'module Low =\ndef pub int three = 3; skip fed\n' > low.a68   # (written here: the house style knows no small reserved words)
step "$NC" --point -c pointed.a68 -o pointed.o; step "$NC" --supper -c low.a68 -o low.o
for o in pointed.o low.o; do [ ! -e $o ] || echo "$o is there"; done
echo "-- a particular program given beside a packet compiled for linking"; step "$NC" -c --prelude program_given.a68 plain.a68 -o plain4.o
echo "-- fine"; prog fine.a68; go
