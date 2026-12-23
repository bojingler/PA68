mod base.a68
mod upper.a68
echo "-- BASE"; sed -n 's/^pure @p[0-9]* //p' base.pa68i
echo "-- UPPER"; sed -n 's/^pure @p[0-9]* //p' upper.pa68i
prog main.a68
echo "-- the program"; go
# a line names the place its declaration has: a hole of the interface stands at the place its line names
echo "-- places"; for n in chosen table; do p=$(sed -n "s/^pure \(@p[0-9]*\) .* $n\$/\1/p" base.pa68i); grep -c "$n = NEST PA68 \"$p " base.pa68i; done
# a place without a line is trusted: nothing vouches for it (clean_table, which has a hole; its line taken out)
echo "-- without its line"; sed -i '/^pure .* clean_table$/d' base.pa68i; mod upper.a68; sed -n 's/^pure @p[0-9]* \(.*clean_table\)$/\1/p' upper.pa68i
# the mark belongs to the interface's digest: what was compiled against the one is not linked with the other
mod floors.a68; one=$(sed -n 's/^digest //p' floors.pa68i); sed -n 's/^pure //p' floors.pa68i
cp floors_too.a68 floors.a68; mod floors.a68; other=$(sed -n 's/^digest //p' floors.pa68i); sed -n 's/^pure //p' floors.pa68i
[ -n "$one" ] && [ -n "$other" ] && [ "$one" != "$other" ] && echo "two digests"
