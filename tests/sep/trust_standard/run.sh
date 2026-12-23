given="--standard $S0/../share/pa68/prelude/standard.a68 --standard rounding.a68 --standard second.a68"
"$NC" $OPT $given -c upper.a68 -o upper.o || echo refused
sed -n 's/^pure @p[0-9]* //p' upper.pa68i
echo "-- the object's record"; readelf -p .pa68 upper.o | sed -n 's/.*pa68 trusts/trusts/p'
GOFLAGS="$given"; prog use.a68 $given
echo "-- the program"; go
# with the standard environment alone there is nothing on trust: none of its texts takes a C function for pure
echo "-- the standard environment alone"
printf 'MODULE PLAIN = DEF PUB PURE PROC root = (REAL x) REAL: sqrt (x) + sin (x), by_max = (INT n) INT: n + max int; SKIP FED\n' > plain.a68
mod plain.a68; sed -n 's/^pure @p[0-9]* //p' plain.pa68i; readelf -p .pa68 plain.o | grep -c 'pa68 trusts' || true
