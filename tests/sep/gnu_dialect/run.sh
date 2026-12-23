# a module compiled apart with --gnu and used by a program read with --gnu, and one compiled without it and used by a program read
# without: each interface is read in the dialect its module was compiled in (the two do not mix: E-MOD-20);
# the program is not called main.a68, because interface-check.py compiles without --gnu
OPT="$OPT --gnu"; GOFLAGS="--gnu"
mod words.a68
prog twelve.a68
go
OPT="${OPT% --gnu}"; GOFLAGS=""
mod notes.a68
prog plain.a68
go
