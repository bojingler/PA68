# PA/68 build. Stage 0 is compiled by GNU Algol 68 (ga68); artefacts go out of tree.
#
#   make              build stage 0 into $(O) (default ../build)
#   make check        run the test suites against stage 0
#   make O=/dir       choose another build directory
#
.RECIPEPREFIX := >
SHELL := /bin/bash

GA68      ?= ga68
GA68FLAGS ?= -fstropping=upper -std=gnu68 -O1 -g -fcheck=all
O         ?= $(abspath $(CURDIR)/../build)
PREREQ    ?= $(abspath $(CURDIR)/../tmp)
S0        := $(O)/stage0

# Modules (packets) in dependency order. A module indicant maps to its lowercase basename.
MODULES  := sysio lexer
PROGRAMS := pa68lex

vpath %.a68 src/sysio src/lex src/driver

.PHONY: all stage0 check check-lex clean
all: stage0
stage0: $(addprefix $(S0)/,$(PROGRAMS))

$(S0):
> mkdir -p $@

$(S0)/%.o: %.a68 | $(S0)
> $(GA68) $(GA68FLAGS) -I$(S0) -c $< -o $@

# module interface dependencies
$(S0)/lexer.o: $(S0)/sysio.o
$(S0)/pa68lex.o: $(S0)/lexer.o $(S0)/sysio.o

$(S0)/pa68lex: $(S0)/pa68lex.o $(S0)/lexer.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@

check: check-lex

check-lex: $(S0)/pa68lex
> python3 tests/tools/lex-check.py --lexer $(S0)/pa68lex --prereq $(PREREQ) tests/lex

clean:
> rm -rf $(S0)
