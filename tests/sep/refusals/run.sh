mod plain.a68
for p in inroutine inloop inpar; do echo "-- $p"; if [ -z "$REF" ]; then step "$NC" $p.a68 -o $p; else PROGFILE=$p.a68; go; fi; done
echo "-- a packet that invokes"; step "$NC" -c user.a68 -o user.o
echo "-- bounded"; step "$NC" -c bounded.a68 -o bounded.o
echo "-- shelf (a bound that names its mode in a branch never taken)"; step "$NC" -c shelf.a68 -o shelf.o
echo "-- towers (bounds that generate their own modes again)"; step "$NC" -c towers.a68 -o towers.o
echo "-- outer"; step "$NC" -c outer.a68 -o outer.o
echo "-- passed (a jump of the prelude passes over a publicized declaration)"; step "$NC" -c passed.a68 -o passed.o
echo "-- carried (a jump of the prelude passes over a declaration that a publicized routine applies)"; step "$NC" -c carried.a68 -o carried.o
echo "-- carriedop (a private operator a publicized routine applies, by the formula's identification)"; step "$NC" -c carriedop.a68 -o carriedop.o
echo "-- carriedmode (a private declaration the bound of a private mode applies, which a publicized routine applies)"; step "$NC" -c carriedmode.a68 -o carriedmode.o
echo "-- the stroppings of a particular program"; step "$NC" --point -c plain.a68 -o plain2.o; step "$NC" --supper -c plain.a68 -o plain3.o
echo "-- a particular program given beside a packet compiled for linking"; step "$NC" -c --prelude program_given.a68 plain.a68 -o plain4.o
echo "-- fine"; prog fine.a68; go
