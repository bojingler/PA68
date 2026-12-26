mod holder.a68
prog main.a68
go
echo "-- the declarers in the interface: bounds where the variable has them, 1 : 0 whatever they are"
step sed -n 's/ := NEST PA68 .*//p' holder.pa68i
echo "-- the module with --opt, the program without, and the other way round"
KEPT=$OPT
OPT=--opt; mod holder.a68; OPT=; prog main.a68; go
mod holder.a68; OPT=--opt; prog main.a68; go
OPT=$KEPT
