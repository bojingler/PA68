mod scan.a68
prog main.a68
go
echo "-- what the effects pass lends"
step "$S0/pa68effects" main.a68 | grep "lent to the call"
