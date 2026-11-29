mod store.a68
prog main.a68
go
grep '^digest' store.pa68i > first.digest
cp store2.a68 store.a68
mod store.a68
grep '^digest' store.pa68i > second.digest
step cmp first.digest second.digest && echo "the interface stays"
if [ -z "$REF" ]; then step "$NC" prog.o store.o -o prog2 && ./prog2; else go; fi
