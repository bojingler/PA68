cc -O1 -shared -fPIC sepcb.c -o libsepcb.so
GOFLAGS="-L ."; export LD_LIBRARY_PATH="$PWD"
mod sepcalls.a68
mod sepplain.a68
mod sepwaits.a68
prog main.a68 -L .
go
