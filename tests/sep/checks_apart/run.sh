# (X222) the checks of a module compiled for itself are its compilation's wherever its code runs: in its own object, in
# the runtime's helpers it calls (LONG INT, SHORTEN), where the optimiser puts its routine or operator in place, in a
# bound of a mode it declares, on every engine; the program is compiled under the other set
"$NC" $OPT --check=overflow -c chkon.a68 -o chkon.o 2>&1 || echo "status $? (mod chkon.a68)"
"$NC" $OPT --check=no-overflow -c chkoff.a68 -o chkoff.o 2>&1 || echo "status $? (mod chkoff.a68)"
"$NC" $OPT --check=overflow -c chkprag.a68 -o chkprag.o 2>&1 || echo "status $? (mod chkprag.a68)"
"$NC" $OPT --check=overflow -c chktwo.a68 -o chktwo.o 2>&1 || echo "status $? (mod chktwo.a68)"
under () { PROGFILE="$2"; GOFLAGS="$1"; [ -n "$REF" ] || "$NC" $OPT "$1" "$2" -o prog 2>&1 || echo "status $? (prog $2)"; }
for k in add addl short op bound var loop map; do
  echo "-- on $k"; under --check=no-overflow on_$k.a68; go
  echo "-- off $k"; under --check=overflow off_$k.a68; go
done
# two modules apart under the other set: the program's object registers the ranges of both units (the review of X222,
# F3: found by halving), and an operation of the second, put in place with --opt, takes its checks
echo "-- on two"; under --check=no-overflow on_two.a68; go
# the pragmat of a module compiled for itself is its own compilation's: the program keeps its overflow check
echo "-- prag"; under --check=overflow prag.a68; go
# the checks are in the module's digest: a program that put a routine of it in place under the checks of its interface is
# compiled again when the module is compiled under others (E-MOD-9 at the link)
if [ -z "$REF" ]; then
  echo "-- the module compiled again under the other set"
  "$NC" $OPT --check=no-overflow on_add.a68 -o prog > /dev/null 2>&1 || echo "status $? (prog on_add.a68)"
  "$NC" $OPT --check=no-overflow -c chkon.a68 -o chkon.o 2>&1 || echo "status $? (mod chkon.a68)"
  step "$NC" $OPT prog.o chkon.o -o prog2
fi
