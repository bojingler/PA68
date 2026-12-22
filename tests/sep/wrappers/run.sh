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
step "$NC" prog_a.o kit.o clib.o -L . -lpa68nosuchlib -o prog_f3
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
echo "-- (i) a hole onto a symbol that only a program's own link defines: refused, and no program left"
step "$NC" $OPT own.a68 -o prog_i; if [ -e prog_i ]; then echo "prog_i left"; else echo "no prog_i"; fi
echo "-- (j) a C object given to the link: a hole onto its function is refused; what it gives a library still counts"
cc -O1 -c cobj.c -o cobj.o; cc -O1 -shared -fPIC needobj.c -o libneedobj.so
step "$NC" $OPT cobj_hole.a68 cobj.o -o prog_j; if [ -e prog_j ]; then echo "prog_j left"; fi
step "$NC" $OPT cobj_lib.a68 cobj.o -L . -o prog_j2; ./prog_j2
echo "-- (k) no C compiler, for a program with neither a hole nor a library"
PA68_LINK_CC=/nonexistent/cc step "$NC" $OPT plain.a68 -o prog_k
echo "-- (l) the list of the names of the runtime missing, or not the one of the runtime beside it"
step "$S0/pa68link" --tool WRAP --reserved nolist.txt -o prog_l -- prog_a.o
sed '$d' "$S0/../rt/pa68ffinames.txt" > stale.txt; step "$S0/pa68link" --tool WRAP --reserved stale.txt -o prog_l -- prog_a.o
for d in sum size rt word; do mkdir -p list_$d; ln -sf "$S0/../rt/libpa68rt.a" "$S0/../rt/libpa68sys.a" list_$d/; done
sed '$d' "$S0/../rt/pa68ffinames.txt" > list_sum/pa68ffinames.txt   # (the names' check sum alone differs)
step "$S0/pa68link" --tool WRAP --reserved list_sum/pa68ffinames.txt -o prog_l -- prog_a.o
cp "$S0/../rt/pa68ffinames.txt" list_size/; rm list_size/libpa68sys.a; printf 'x' > list_size/libpa68sys.a   # (an archive's size alone)
step "$S0/pa68link" --tool WRAP --reserved list_size/pa68ffinames.txt -o prog_l -- prog_a.o
cp "$S0/../rt/pa68ffinames.txt" list_rt/; rm list_rt/libpa68rt.a; printf 'x' > list_rt/libpa68rt.a   # (the other archive's size alone)
step "$S0/pa68link" --tool WRAP --reserved list_rt/pa68ffinames.txt -o prog_l -- prog_a.o
sed '1s/^pa68ffinames /pa68names /' "$S0/../rt/pa68ffinames.txt" > list_word/pa68ffinames.txt   # (the first word alone)
step "$S0/pa68link" --tool WRAP --reserved list_word/pa68ffinames.txt -o prog_l -- prog_a.o
echo "-- (m) an empty -L value in a link of objects alone (no compiler sees it)"
step "$NC" prog_a.o kit.o clib.o -L "" -o prog_m
echo "-- (n) a library that calls a function of the runtime (a plug-in)"
cc -O1 -shared -fPIC plugin.c -o libplugin.so; cc -O1 -shared -fPIC needy.c -o libneedy.so
step "$NC" $OPT plugin.a68 -L . -o prog_n; if [ -e prog_n ]; then echo "prog_n left"; fi
step "$NC" $OPT plugin_needy.a68 -L . -o prog_n2
echo "-- (o) a linker that runs out of descriptors (a stand-in that says what ld says then)"
printf '#!/bin/sh
echo "/usr/bin/ld: cannot find -lc: Too many open files" >&2
exit 1
' > fdcc; chmod +x fdcc
PA68_LINK_CC=$PWD/fdcc step "$NC" $OPT plugin.a68 -L . -o prog_o
