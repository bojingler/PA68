# (X221, the review's F1) a module compiled for itself under the real check, a program under --check=no-real: the complex
# results of the module are checked by the module's checks on every engine (natively the check's helper is given the node
# with the module's key, X222).  Natively the part a failing check tests is moved into xmm0 for the helper: where the helper
# returned (it asked the program's checks before X222) the imaginary part was stored as the real one (sq gave (inf, inf)
# for the formula's (0, inf)); the failing path keeps both parts across the call now
"$NC" $OPT -c cmod.a68 -o cmod.o 2>&1 || echo "status $? (mod cmod.a68)"
under () { PROGFILE="$2"; GOFLAGS="$1"; [ -n "$REF" ] || "$NC" $OPT "$1" "$2" -o prog 2>&1 || echo "status $? (prog $2)"; }
for p in sq ssq neg; do echo "-- $p: the module checked, the program --check=no-real"; under --check=no-real $p.a68; go; done
