mod held.a68; mod above.a68
for m in held above; do echo "-- $m"; sed -n 's/^pure @p[0-9]* //p' $m.pa68i; done
prog main.a68
echo "-- the program"; go
