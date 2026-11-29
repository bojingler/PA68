mkdir src obj; mv ma.a68 mb.a68 main.a68 src/
echo "-- a packet compiled for linking whose module has no interface on the search path"
step "$NC" $OPT -c src/mb.a68 -o mb_alone.o
echo "-- the modules into obj/, the program against them"
"$NC" $OPT -I obj -c src/ma.a68 -o obj/ma.o 2>&1 || echo "status $? (ma)"
"$NC" $OPT -I obj -c src/mb.a68 -o obj/mb.o 2>&1 || echo "status $? (mb)"
GOFLAGS="-I obj"
prog src/main.a68 -I obj
go
