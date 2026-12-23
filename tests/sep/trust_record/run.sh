trusts () { readelf -p .pa68 "$1" | sed -n 's/^ *\[ *[0-9a-f]*\] *pa68 //p' | grep trusts; }
mod rounding.a68
prog main.a68
go
# (the reference engines make no object of a program: the native wrapper makes the ones that are read)
echo "-- the module's object"; trusts rounding.o
"$NC" $OPT main.a68 -o whole; "$NC" $OPT plain.a68 -o plain
echo "-- the program's object"; trusts whole.o | grep -v floor   # (floor too where the interface carries down_too's text, with --opt)
echo "-- the program"; trusts whole | sort -u
echo "-- a program that trusts nothing"; trusts plain || echo none
