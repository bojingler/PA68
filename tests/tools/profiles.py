"""The programs of the corpora that are read in the Report profile (X155; Foundation 0.3, decision D88).

A program of GCC's test suite or of the a68-mcts corpus is a program of GNU Algol 68's dialect or of the Report, which
reserve none of the words of PA/68's extensions: one that declares such a word is read with --report, as a Report
program is, by every tool that reads the corpora (run-check, diff-check, corpus-check, parse-check, lex-check).
structure-display-5.a68 declares MODE VEC (a reserved word of PA/68's extended profile since X156)."""
import os

REPORT_PROFILE = {"structure-display-5.a68"}

def corpus_flags(path):
    """the switches of the profile for a program of the corpora"""
    return ["--report"] if os.path.basename(path) in REPORT_PROFILE else []
