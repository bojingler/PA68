mod lamp.a68
prog main.a68
go
if [ -z "$REF" ]; then
  echo "-- the module compiled again with another interface; the old program object linked with it"
  cp lamp.a68 lamp1.a68; cp lamp2.a68 lamp.a68; mod lamp.a68
  step "$NC" prog.o lamp.o -o prog2
  echo "-- the program object linked without the module's object"
  step "$NC" prog.o -o prog3
  echo "-- an interface of the other engine"
  if [ "$NC" = "${NC%pa68nc}pa68nc" ]; then OTHER="${NC%pa68nc}pa68cc"; else OTHER="${NC%pa68cc}pa68nc"; fi
  cp lamp1.a68 lamp.a68; "$OTHER" -c lamp.a68 -o lamp.o > /dev/null 2>&1
  step "$NC" main.a68 -o prog4 | sed "s/made by [a-z]* x86/made by OTHER x86/; s/makes [a-z]* x86/makes THIS x86/"   # (the engines' names)
fi
if [ -z "$REF" ]; then
  echo "-- interfaces that this compilation cannot use: another format, another compiler, another standard environment"
  mod lamp.a68; cp lamp.pa68i lamp.good
  echo "-- the abi: a hash of the format, the compiler's version and the runtime's header"
  sed -n 's/^abi //p' lamp.good | grep -c '^[0-9a-f]\{16\}$' || true
  sed '1s/.*/PA68 INTERFACE 0/' lamp.good > lamp.pa68i; step "$NC" main.a68 -o prog5
  sed 's/^abi .*/abi 0.0.0-other/' lamp.good > lamp.pa68i; step "$NC" main.a68 -o prog6 | sed "s/this one is [^)]*)/this one is VERSION)/"   # (the compiler's version)
  sed 's/^standard .*/standard 0123456789abcdef/' lamp.good > lamp.pa68i; step "$NC" main.a68 -o prog7
  cp lamp.good lamp.pa68i; step "$NC" main.a68 -o prog8; ./prog8
fi
