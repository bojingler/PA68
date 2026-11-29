cc -O1 -shared -fPIC sepc.c -o libsepc.so
GOFLAGS="-L ."; export LD_LIBRARY_PATH="$PWD"
mod clib.a68
prog main.a68 -L .
go
echo "-- the libraries the program's text names, for a link by hand: the interface's"
case "$NC" in *pa68cc) N="";; *) N=--native;; esac
"$S0/pa68c" $N -L . -o linktext main.a68 > /dev/null 2>&1 || echo "status $?"
sed -n 's/^# pa68 link: \(.*\)$/\1/p; s/^\/\* pa68 link: \(.*\) \*\/$/\1/p' linktext
