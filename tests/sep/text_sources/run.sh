mod sources.a68
mod again.a68
prog use.a68
go
prog only.a68
go
echo "-- the modules with --opt, the program without"
OPT=--opt
mod sources.a68
mod again.a68
OPT=
prog use.a68
go
prog only.a68
go
echo "-- the modules without --opt, the program with it"
mod sources.a68
mod again.a68
OPT=--opt
prog use.a68
go
prog only.a68
go
