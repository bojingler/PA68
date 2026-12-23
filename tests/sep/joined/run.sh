mod chain.a68
prog use_chain.a68
go
echo "-- the module with --opt, the program without, and the other way round"
KEPT=$OPT
OPT=--opt; mod chain.a68; OPT=; prog use_chain.a68; go
mod chain.a68; OPT=--opt; prog use_chain.a68; go
OPT=$KEPT
echo "-- the operator ="
mod equals.a68
prog use_equals.a68
go
echo "-- modules of the prelude"
mod inner.a68
prog use_inner.a68
go
mod pairs.a68
mod same_word.a68
prog use_same_word.a68
go
echo "-- a comma followed by a new declaration, of the same kind and of another, publicized and hidden"
for m in alike varied hidden listed mixed; do mod $m.a68; done
prog use_commas.a68
go
