# (X222, the review's F1) the library module PARALLEL compiled for itself under --check=overflow,real (its object and its
# interface here), programs under the other set: its sums are its operations (the + of its tree), so its checks decide,
# also where the runtime's vector kernel does the work and where a device is offered it (device.rec: a sim device, a
# copy of tests/vec/records/exact.rec, with a budget); the kernels' helpers are given the node of their hole.  Places in
# parallel.a68 are masked: the C path names another place for the real sums (ROADMAP)
"$NC" $OPT --check=overflow,real -c "$(dirname "$S0")/share/pa68/lib/parallel.a68" -o parallel.o 2>&1 || echo "status $? (mod parallel)"
under () { PROGFILE="$2"; GOFLAGS="$1 -I ."; [ -n "$REF" ] || "$NC" $OPT "$1" -I . "$2" -o prog 2>&1 || echo "status $? (prog $2)"; }
masked () { sed 's/parallel\.a68:[0-9]*:[0-9]*/parallel.a68/g'; }
echo "-- an integral sum: the module checks overflow, the program does not"; under --check=no-overflow psum.a68; go | masked
echo "-- a real sum: the module checks reals, the program does not"; under --check=no-real prsum.a68; go | masked
echo "-- a real sum of one call of the kernel"; under --check=no-real prshort.a68; go | masked
echo "-- an integral sum in VEC storage offered to a device with a budget"; under --check=no-overflow vsum.a68
PA68_VEC="sim:$PWD/device.rec" PA68_VEC_TUNE=attach=wait,offload=always PA68_VEC_CACHE=off PA68_VEC_MEMORY=64M PA68_DEVICES="$S0/pa68devices" go | masked
