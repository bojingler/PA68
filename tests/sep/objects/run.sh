mod rows.a68
echo "-- the object holds no more than 16 KB of relocated read-only data and 64 KB of read-only data"
size -A rows.o | awk '$1 == ".data.rel.ro" && $2 > 16384 { print "too large: " $1 " " $2 } $1 == ".rodata" && $2 > 65536 { print "too large: " $1 " " $2 }'
echo "-- the descriptors its text names and it does not hold: none"
nm -u rows.o | grep -c 'pa_desc_\|pa_fields_\|pa_offsets_\|pa_name_' || true
prog main.a68
go
