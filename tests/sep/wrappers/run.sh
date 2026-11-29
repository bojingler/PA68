if [ -n "$REF" ]; then echo "(the wrappers' links: the compiled engines only)"; exit 0; fi
cc -O1 -shared -fPIC wrapc.c -o libwrapc.so; export LD_LIBRARY_PATH="$PWD"
mod kit.a68
mod clib.a68
echo "-- (a) the program with the object of a module it accesses: linked once"
step "$NC" $OPT main.a68 kit.o -L . -o prog_a; ./prog_a
echo "-- (b) the link alone, an object given twice"
step "$NC" prog_a.o kit.o kit.o clib.o -L . -o prog_b; ./prog_b
echo "-- (c) the objects of modules alone"
step "$NC" kit.o clib.o -o prog_c
echo "-- (d) the object an interface names, moved away; an object given that is not there"
mv kit.o kit.away; step "$NC" $OPT main.a68 -L . -o prog_d; mv kit.away kit.o
step "$NC" prog_a.o nothere.o -o prog_d2
echo "-- (e) -c with an output that is no object"
step "$NC" $OPT -c kit.a68 -o kitobj
echo "-- (f) the link alone of a module whose link pragmat names a C library; -L, and -l for the linker"
step "$NC" prog_a.o kit.o clib.o -o prog_f0
step "$NC" prog_a.o kit.o clib.o -L . -o prog_f; ./prog_f
step "$NC" prog_a.o kit.o clib.o -L . -lm -o prog_f2; ./prog_f2
echo "-- (g) an object of the other engine"
if [ "$NC" = "${NC%pa68nc}pa68nc" ]; then OTHER="${NC%pa68nc}pa68cc"; else OTHER="${NC%pa68cc}pa68nc"; fi
mkdir other; cp kit.a68 other/; (cd other && "$OTHER" -c kit.a68 -o kit.o > /dev/null 2>&1)
step "$NC" prog_a.o other/kit.o clib.o -L . -o prog_g | sed -E 's/(through C \(pa68cc\)|natively \(pa68nc\)): link it with pa68[nc]c/by the other engine: link it with the other wrapper/'
echo "-- the object of a module given to the link of a program not compiled against its interface"
"$NC" $OPT plain.a68 -o prog_p 2>&1 || echo "status $?"
step "$NC" prog_p.o kit.o -o prog_p2
echo "-- (h) an object or an interface given where a program text is wanted"
step "$S0/pa68run" kit.o
step "$S0/pa68run" kit.pa68i
cp kit.o kit_renamed; step "$S0/pa68run" kit_renamed
step "$S0/pa68c" -o x.s kit.o
step "$S0/pa68i" --native kit.o
