mod lib.a68
mod between.a68
rm lib.a68   # (the interface has the texts, and names the file they are of)
for p in first loops tasks kept through talks; do
  echo "-- $p"; mod $p.a68; prog main_$p.a68; go
  # (an object has the places of the foreign texts in its code, not those of the whole standard environment) #
  [ "$(stat -c %s $p.o)" -lt 200000 ] || echo "$p.o: $(stat -c %s $p.o) bytes"
done
