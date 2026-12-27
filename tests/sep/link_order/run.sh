for who in a b c; do cc -O1 -shared -fPIC -DWHO=\"$who\" order.c -o liborder_$who.so; done
GOFLAGS="-L ."; export LD_LIBRARY_PATH="$PWD"
echo "-- a module's library stands before the program's"
mod first.a68; prog main_one.a68 -L .; go
echo "-- two modules, in the order in which the program accesses them"
mod second.a68; prog main_two.a68 -L .; go
echo "-- a module that accesses the other: the one it accesses stands before it"
mod third.a68; prog main_chain.a68 -L .; go
if [ -z "$REF" ]; then
  echo "-- the link alone, whatever the order of the objects given"
  step "$NC" -L . third.o prog.o first.o -o alone; ./alone
  prog main_two.a68 -L .; step "$NC" -L . first.o prog.o second.o -o alone_two; ./alone_two
  echo "-- a library given with -lNAME stands behind those named"
  step "$NC" -L . -lorder_c main_one.a68 -o given; ./given
fi
