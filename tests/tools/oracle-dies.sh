#!/bin/sh
# oracle-dies.sh: an oracle that dies by a signal whatever it is given (X137: tests/tools/fuzz-check.py does not reduce
# a disagreement in which every engine agrees and an oracle alone died so; make check-fuzz)
kill -SEGV $$
