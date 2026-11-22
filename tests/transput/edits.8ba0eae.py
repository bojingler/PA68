# X130: a cost case of putcost for a picture with a routine, the format in the call (the count of readers on a state
# that is taken back: a count that stays makes a new state at every association)
EDITS = [
("tests/tools/putcost.a68",
 """  two pictures, the format in the call (the picture taken ahead is dropped); 10 two digits under a collection. COMMENT""",
 """  two pictures, the format in the call (the picture taken ahead is dropped); 10 two digits under a collection; 11 a
  digit under a picture with a dynamic replicator, the format in the call (X130: a picture with a routine is read
  twice, and the state it is read from is busy meanwhile). COMMENT"""),
("tests/tools/putcost.a68",
 """      printf (($ 2 (d x) l $, i MOD 10, i MOD 7))
    ESAC;""",
 """      printf (($ 2 (d x) l $, i MOD 10, i MOD 7)),
      printf (($ n (1) d l $, i MOD 10))
    ESAC;"""),
("tests/tools/putcost-check.py",
 """             ("100000 pairs of digits under a collection", "100000 10\\n", lines(100000, 4), 60, 128)]""",
 """             ("100000 pairs of digits under a collection", "100000 10\\n", lines(100000, 4), 60, 128),
             ("200000 digits under a picture with a dynamic replicator, the format in the call", "200000 11\\n", lines(200000, 1), 60, 128)]"""),
("tests/tools/putcost-check.py",
 """  picture that is not given back, or a store of literals that is not emptied, is beyond them.""",
 """  picture that is not given back, or a store of literals that is not emptied, is beyond them; and (X130) a picture
  with a dynamic replicator, the format in the call: a state that stayed busy behind the picture would be made anew
  at every call."""),
]
# X130: pa68_new_file makes the record of the file's format too: its frame grows from 1680 to 2080 bytes, cleared by
# three loops where two did (one more a file of the five; with --opt five fewer runs with stores left of a turn)
EDITS += [
("Makefile",
 """>   --routines 421 --bare 104 --loops 280 --left 216 --strings 2 tests/gc/bare.a68""",
 """>   --routines 421 --bare 104 --loops 285 --left 216 --strings 2 tests/gc/bare.a68"""),
("Makefile",
 """>   --routines 272 --bare 34 --loops 279 --left 230 --strings 1 tests/gc/bare.a68""",
 """>   --routines 272 --bare 34 --loops 279 --left 225 --strings 1 tests/gc/bare.a68"""),
]
# X130 after the review: a choice literal with a routine is staticized where it is chosen, and the record looked up again
# behind its routine (X126's rule): pa68_put_choice and pa68_get_choice look it up once
EDITS += [
("tests/tools/lookups-check.py",
 """  pa68_edit_string, pa68_copy_run_of, pa68_copy_char_of, pa68_put_insertion_of, pa68_put_choice, pa68_indit_string,
  pa68_get_choice, pa68_get_edited
                      0
""",
 """  pa68_edit_string, pa68_copy_run_of, pa68_copy_char_of, pa68_put_insertion_of, pa68_indit_string, pa68_get_edited
                      0
  pa68_put_choice,    1   (X130) behind the routine of a choice literal, which is staticized where the value chooses it
  pa68_get_choice         (on input where it is tried)
"""),
("tests/tools/lookups-check.py",
 """"pa68putchoice": 0, "pa68inditstring": 0, "pa68getchoice": 0,""",
 """"pa68putchoice": 1, "pa68inditstring": 0, "pa68getchoice": 1,"""),
]
