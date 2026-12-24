#!/bin/bash
# own_names.sh IN OUT: the system layer's archive (libpa68sys.a, as cargo makes it) with names of its own for Rust's copies of
# the C mathematics (floor, cbrt, fma, round and some seventy more, which its compiler support has for hosts without a
# libm).  A program's link reads this archive before the program's C libraries and libm, so a hole onto such a name was
# bound to Rust's function, natively and through C, where the engines that load the libraries bind it to the program's
# library or libm (cbrt has other last bits there).  Every symbol the archive defines that begins with a small letter
# and is neither the runtime's (pa68_, pa_) nor Rust's own (rust_) is renamed rust_NAME, in its definition and in the
# archive's references to it; tests/tools/exports-check.py holds the result against the C library's names.
set -e
names="$2.names"
nm -g --defined-only "$1" 2> /dev/null | awk 'NF == 3 && $3 ~ /^[a-z][a-z0-9_]*$/ && $3 !~ /^(pa68_|pa_|rust_)/ { print $3, "rust_" $3 }' | LC_ALL=C sort -u > "$names"
objcopy --redefine-syms="$names" "$1" "$2"
rm -f "$names"
