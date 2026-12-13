mod deep.a68
mod via.a68
prog main.a68
go
if [ -z "$REF" ]; then
  echo "-- the interface holds the requirement of the packet's own pragmats"
  grep '^stack ' deep.pa68i; grep -c '^stack ' via.pa68i
  echo "-- a program with --vec-memory links the objects of its modules (the records stand behind the lines of the objects)"
  step "$NC" --vec-memory=8M main.a68 -o prog3
  echo "-- DEEP compiled again with another stack: its interface's digest changes, and the program's object is refused"
  sed 's/PR main stack 1M PR/PR main stack 2M PR/' deep.a68 > deep2.txt; mv deep2.txt deep.a68; mod deep.a68
  step "$NC" prog.o via.o deep.o -o prog2
fi
