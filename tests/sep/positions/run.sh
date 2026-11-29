if [ -n "$REF" ]; then echo "(objects linked again: the compiled engines only)"; exit 0; fi
cp edge1.a68 edge.a68; mod edge.a68
prog use.a68; go
echo "-- comments beside the carried text, blanks at the end of its line: the old program object links with the new object"
cp edge_comment.a68 edge.a68; mod edge.a68
step "$NC" prog.o edge.o -o prog2; ./prog2 2>&1 || echo "status $?"
echo "-- a blank before a carried token: it has moved, and the old program object is refused"
cp edge_shifted.a68 edge.a68; mod edge.a68
step "$NC" prog.o edge.o -o prog3
echo "-- lines inserted above the carried text: the old program object is refused"
cp edge_moved.a68 edge.a68; mod edge.a68
step "$NC" prog.o edge.o -o prog4
echo "-- the program compiled again: the new line"
prog use.a68; go
echo "-- the module compiled inside its directory: named as the whole program names it"
mkdir "lib dir" whole "whole/lib dir"; cp edge1.a68 "lib dir/edge.a68"; cp edge1.a68 "whole/lib dir/edge.a68"; cp use.a68 whole/
rm edge.a68 edge.o edge.pa68i
(cd "lib dir" && "$NC" $OPT -c edge.a68 -o edge.o 2>&1) || echo "status $?"
prog use.a68 -I "lib dir"; go
(cd whole && "$NC" $OPT use.a68 -I "lib dir" -o prog 2>&1 && ./prog 2>&1) || echo "status $? (whole)"
echo "-- the module compiled from outside its directory"
rm "lib dir/edge.o" "lib dir/edge.pa68i"
"$NC" $OPT -c "lib dir/edge.a68" -o "lib dir/edge.o" 2>&1 || echo "status $?"
prog use.a68 -I "lib dir"; go
