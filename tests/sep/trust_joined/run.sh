mod joined.a68; mod over.a68
for m in joined over; do echo "-- $m"; sed -n 's/^pure @p[0-9]* //p' $m.pa68i; done
prog use.a68
echo "-- the program"; go
