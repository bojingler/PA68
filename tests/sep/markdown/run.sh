"$NC" $OPT -c tally.a68.md -o tally.o 2>&1 || echo "status $? (mod tally.a68.md)"
step test -f tally.pa68i
step sed -n 's/^module //p' tally.pa68i
rm tally.a68.md
prog main.a68
go
