mod plain.a68
for p in inroutine inloop inpar; do echo "-- $p"; if [ -z "$REF" ]; then step "$NC" $p.a68 -o $p; else PROGFILE=$p.a68; go; fi; done
echo "-- a packet that invokes"; step "$NC" -c user.a68 -o user.o
echo "-- bounded"; step "$NC" -c bounded.a68 -o bounded.o
echo "-- outer"; step "$NC" -c outer.a68 -o outer.o
echo "-- the stroppings of a particular program"; step "$NC" --point -c plain.a68 -o plain2.o; step "$NC" --supper -c plain.a68 -o plain3.o
echo "-- fine"; prog fine.a68; go
