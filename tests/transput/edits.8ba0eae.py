# X127: the cost check of a picture read again runs in check-lib beside the other transput costs
EDITS = [
("Makefile",
 """> python3 tests/tools/putcost-check.py --cc "$(S0)/pa68cc --prelude rt/prelude/standard.a68"
""",
 """> python3 tests/tools/putcost-check.py --cc "$(S0)/pa68cc --prelude rt/prelude/standard.a68"
> python3 tests/tools/piccost-check.py --nc "$(S0)/pa68nc --prelude rt/prelude/standard.a68"
"""),
("Makefile",
 """>   --routines 421 --bare 104 --loops 285 --left 216 --strings 2 tests/gc/bare.a68""",
 """>   --routines 426 --bare 104 --loops 285 --left 216 --strings 2 tests/gc/bare.a68"""),
("Makefile",
 """>   --routines 272 --bare 34 --loops 279 --left 225 --strings 1 tests/gc/bare.a68""",
 """>   --routines 277 --bare 34 --loops 279 --left 225 --strings 1 tests/gc/bare.a68"""),
]
