mod arms.a68
for p in module_sets program_sets module_format; do
  echo "-- $p"; prog $p.a68; go | sed 's/[^ ]*standard.a68:[0-9]*:[0-9]*:/standard.a68:/'
done
