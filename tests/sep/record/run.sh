# the record of an artifact (spec/observability.md O-4.2): the same lines in an object, its interface and the program; a program's
# answer; what a link and a compilation refuse.  The engine and the optimiser are held to what was asked, and named alike
case "$NC" in *pa68cc) E=c;; *) E=native;; esac
case "$OPT" in --opt) O=yes;; *) O=no;; esac
alike () { sed -e "s/^record engine $E x86_64-linux-gnu\$/record engine AS-ASKED/" -e "s/^record optimised $O\$/record optimised AS-ASKED/"; }
bytes () { objcopy -O binary --only-section=pa68_record --set-section-flags pa68_record=alloc,contents "$1" "$2"; }
# planted WHAT OTHER OBJECT NEW: OBJECT with another word behind `record WHAT`
planted () {
  objcopy --dump-section pa68_record=lines "$3" /dev/null; LC_ALL=C sed -z "s/^record $1 .*/record $1 $2/" lines > other
  objcopy --update-section pa68_record=other "$3" "$4"
}
mod lamp.a68
"$NC" $OPT --check=none -c shade.a68 -o shade.o
if [ -z "$REF" ]; then
  echo "-- an object, and its interface"
  "$NC" --pa68-record shade.o > said; alike < said
  "$NC" --pa68-record shade.pa68i | cmp - said && "$NC" --pa68-record lamp.o > said && "$NC" --pa68-record lamp.pa68i | cmp - said && echo "the interface says the same"
  echo "-- a program of three units, one of other checks"
  "$NC" $OPT main.a68 -o whole; ./whole; ./whole --pa68-record > said; echo "status $?"; alike < said
  "$NC" --pa68-record whole | cmp - said && echo "read from the file, the same"
  strip whole; ./whole --pa68-record | cmp - said && echo "stripped, the same"
  echo "-- the word is the program's own beside another word, and in every other spelling"
  for words in "--pa68-record x" "x --pa68-record" "--pa68-records" "--pa68"; do ./whole $words; done
  echo "-- an answer that cannot be written"
  ./whole --pa68-record 2>&1 > /dev/full; echo "status $?"
  echo "-- the link alone, in another order: the units in the order of the link; units of the same checks say nothing of them"
  "$NC" lamp.o whole.o shade.o -o other; ./other --pa68-record | sed -n 's/^record unit //p'
  "$NC" $OPT -c above.a68 -o above.o; printf 'ACCESS Above BEGIN print ((whole (twice, 0), newline)) END\n' > one.a68
  "$NC" $OPT one.a68 -o one; ./one; ./one --pa68-record | grep -v "^record [mpdeo]"
  echo "-- the profile, and a program without a check"
  echo 'BEGIN MODE MODULE = INT; MODULE n = 3; print ((whole (n, 0), newline)) END' > report.a68   # (MODULE: an ordinary indication there)
  "$NC" --report $OPT --check=none report.a68 -o report; ./report; ./report --pa68-record | alike
  echo "-- two builds in two directories: the same bytes, and no name of a place"
  for d in one.d two.d; do mkdir $d; cp lamp.a68 main.a68 shade.a68 $d; (cd $d; "$NC" $OPT -c lamp.a68 -o lamp.o; "$NC" $OPT -c shade.a68 -o shade.o; "$NC" $OPT main.a68 -o main; bytes main main.record); done
  cmp one.d/main.record two.d/main.record && cmp one.d/lamp.pa68i two.d/lamp.pa68i && echo "the same"
  tr '\0' '\n' < one.d/main.record | grep -c "[/~]\|$(id -un)\|a68"
  echo "-- files that have no record"
  step "$NC" --pa68-record main.a68; step "$NC" --pa68-record not_there
  { step "$NC" --pa68-record; step "$NC" --pa68-record lamp.o shade.o; } | sed 's/(pa68[nc]c --help/(WRAP --help/'
  echo "-- the link refuses an object of another manifest, of another memory model, and one without a record"
  planted manifest 9.9 lamp.o lamp9.o; planted memory-model relaxed shade.o shade9.o; planted manifest 9.9 whole.o whole9.o
  objcopy --rename-section pa68_record=no_record lamp.o bare.o
  step "$NC" whole.o lamp9.o shade.o -o refused; step "$NC" whole.o bare.o shade9.o -o refused; step "$NC" whole9.o lamp.o shade.o -o refused
  [ -e refused ] || echo "nothing is linked"
  echo "-- an object of C has no record, and is linked"
  echo 'int of_c (void) { return 7; }' > of_c.c; cc -c of_c.c -o of_c.o; step "$NC" whole.o lamp.o shade.o of_c.o -o with_c; ./with_c
fi
echo "-- a compilation refuses an interface of another manifest or memory model, before it asks for the compiler's version"
cp lamp.pa68i lamp.good
sed 's/^record manifest .*/record manifest 9.9/' lamp.good > lamp.pa68i; step "$NC" main.a68 -o refused; step "$NC" -c above.a68 -o above.o
sed -e 's/^record memory-model .*/record memory-model relaxed/' -e 's/^abi .*/abi 0123456789abcdef/' lamp.good > lamp.pa68i; step "$NC" main.a68 -o refused
echo "-- an engine that runs the source the interface holds links nothing of the other manifest"
prog main.a68; go
