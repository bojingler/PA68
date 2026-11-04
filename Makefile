# PA/68 build. Stage 0 is compiled by GNU Algol 68 (ga68); artefacts go out of tree.
#
#   make              build stage 0 into $(O) (default ../build)
#   make check        run the test suites against stage 0
#   make check-self-run   the interpreted compiler against the compiled one (minutes)
#   make O=/dir       choose another build directory
#
.RECIPEPREFIX := >
SHELL := /bin/bash

GA68      ?= ga68
GA68FLAGS ?= -fstropping=upper -std=gnu68 -O1 -g -fcheck=all
O         ?= $(abspath $(CURDIR)/../build)
PREREQ    ?= $(abspath $(CURDIR)/../tmp)
S0        := $(O)/stage0

# Bootstrap base: modules and programs compiled by ga68 directly. They use no extension
# constructs. Everything else is lowered by pa68neutralize first (see doc/bootstrap.md).
BASE_MODULES := sysio lexer neutralize skeleton parser compilation modes ident coerce scope effects ir lower values interp
PROGRAMS     := pa68lex pa68neutralize pa68skel pa68parse pa68modes pa68ident pa68coerce pa68scope pa68effects pa68ir pa68run
SEMA_DEPS    := $(S0)/modes.o $(S0)/compilation.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o

vpath %.a68 src/sysio src/lex src/boot src/syntax src/sema src/ir src/engine src/driver

.PHONY: all stage0 check check-lex check-self check-self-run clean
all: stage0
stage0: $(addprefix $(S0)/,$(PROGRAMS))

$(S0):
> mkdir -p $@

$(S0)/%.o: %.a68 | $(S0)
> $(GA68) $(GA68FLAGS) -I$(S0) -c $< -o $@

# Sources that use extension constructs are lowered into $(S0)/gen before ga68 sees them.
$(S0)/gen/%.a68: %.a68 $(S0)/pa68neutralize | $(S0)/gen
> $(S0)/pa68neutralize $< -o $@
$(S0)/gen:
> mkdir -p $@

# module interface dependencies
$(S0)/lexer.o: $(S0)/sysio.o
$(S0)/neutralize.o: $(S0)/lexer.o
$(S0)/pa68lex.o: $(S0)/lexer.o $(S0)/sysio.o
$(S0)/pa68neutralize.o: $(S0)/neutralize.o $(S0)/lexer.o $(S0)/sysio.o
$(S0)/skeleton.o: $(S0)/lexer.o
$(S0)/pa68skel.o: $(S0)/skeleton.o $(S0)/lexer.o $(S0)/sysio.o
$(S0)/parser.o: $(S0)/skeleton.o $(S0)/lexer.o
$(S0)/pa68parse.o: $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/sysio.o
$(S0)/compilation.o: $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o
$(S0)/modes.o: $(S0)/compilation.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o
$(S0)/pa68modes.o: $(S0)/modes.o $(S0)/compilation.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/sysio.o
$(S0)/ident.o: $(SEMA_DEPS)
$(S0)/pa68ident.o: $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/coerce.o: $(S0)/ident.o $(SEMA_DEPS)
$(S0)/pa68coerce.o: $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/scope.o: $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS)
$(S0)/pa68scope.o: $(S0)/scope.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/effects.o: $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS)
$(S0)/pa68effects.o: $(S0)/effects.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/ir.o: $(SEMA_DEPS)
$(S0)/lower.o: $(S0)/ir.o $(S0)/effects.o $(S0)/scope.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS)
$(S0)/pa68ir.o: $(S0)/lower.o $(S0)/ir.o $(S0)/effects.o $(S0)/scope.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/values.o: $(S0)/lexer.o $(S0)/modes.o
$(S0)/interp.o: $(S0)/values.o $(S0)/ir.o $(SEMA_DEPS) $(S0)/sysio.o
FRONT_OBJS := $(S0)/lower.o $(S0)/ir.o $(S0)/effects.o $(S0)/scope.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS)
$(S0)/pa68run.o: $(S0)/interp.o $(S0)/values.o $(FRONT_OBJS) $(S0)/sysio.o

$(S0)/pa68lex: $(S0)/pa68lex.o $(S0)/lexer.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68neutralize: $(S0)/pa68neutralize.o $(S0)/neutralize.o $(S0)/lexer.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68skel: $(S0)/pa68skel.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68parse: $(S0)/pa68parse.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68modes: $(S0)/pa68modes.o $(S0)/modes.o $(S0)/compilation.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68ident: $(S0)/pa68ident.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68coerce: $(S0)/pa68coerce.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68scope: $(S0)/pa68scope.o $(S0)/scope.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68effects: $(S0)/pa68effects.o $(S0)/effects.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68ir: $(S0)/pa68ir.o $(S0)/lower.o $(S0)/ir.o $(S0)/effects.o $(S0)/scope.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68run: $(S0)/pa68run.o $(S0)/interp.o $(S0)/values.o $(FRONT_OBJS) $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@

check: check-lex check-boot check-syntax check-modes check-ident check-coerce check-scope check-effects check-ir check-run check-self

# self-application: the compiler's own sources through its front end, the interpreted parser
check-self: $(S0)/pa68ir $(S0)/pa68run $(S0)/pa68parse
> python3 tests/tools/self-check.py --build $(S0)
# the interpreted compiler and engine against the compiled tools (minutes)
check-self-run: $(S0)/pa68ir $(S0)/pa68run $(S0)/pa68parse
> python3 tests/tools/self-check.py --build $(S0) --run

check-run: $(S0)/pa68run
> python3 tests/tools/run-check.py --engine $(S0)/pa68run --prereq $(PREREQ) --flags "--prelude rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/run/corpus-allow.txt --own tests/run/*.a68

check-ir: $(S0)/pa68ir
> python3 tests/tools/golden-check.py --tool $(S0)/pa68ir --ext .ir --flags "--prelude rt/prelude/standard.a68" tests/ir
> python3 tests/tools/corpus-check.py --tool $(S0)/pa68ir --prereq $(PREREQ) --flags "--prelude rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/ir/corpus-allow.txt

check-effects: $(S0)/pa68effects
> python3 tests/tools/golden-check.py --tool $(S0)/pa68effects --ext .effects --flags "--prelude rt/prelude/standard.a68" tests/effects
> python3 tests/tools/corpus-check.py --tool $(S0)/pa68effects --prereq $(PREREQ) --flags "--prelude rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/effects/corpus-allow.txt

check-scope: $(S0)/pa68scope
> python3 tests/tools/golden-check.py --tool $(S0)/pa68scope --ext .scope --flags "--prelude rt/prelude/standard.a68" tests/scope
> python3 tests/tools/corpus-check.py --tool $(S0)/pa68scope --prereq $(PREREQ) --flags "--prelude rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/scope/corpus-allow.txt

check-coerce: $(S0)/pa68coerce
> python3 tests/tools/golden-check.py --tool $(S0)/pa68coerce --ext .coerce --flags "--prelude rt/prelude/standard.a68" tests/coerce
> python3 tests/tools/corpus-check.py --tool $(S0)/pa68coerce --prereq $(PREREQ) --flags "--prelude rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/coerce/corpus-allow.txt

check-ident: $(S0)/pa68ident
> python3 tests/tools/golden-check.py --tool $(S0)/pa68ident --ext .ident --flags "--prelude rt/prelude/standard.a68" tests/ident
> python3 tests/tools/corpus-check.py --tool $(S0)/pa68ident --prereq $(PREREQ) --flags "--prelude rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/ident/corpus-allow.txt

check-modes: $(S0)/pa68modes
> python3 tests/tools/golden-check.py --tool $(S0)/pa68modes --ext .modes --flags "--prelude rt/prelude/standard.a68" tests/modes

check-syntax: $(S0)/pa68parse
> python3 tests/tools/parse-check.py --parser $(S0)/pa68parse --prereq $(PREREQ) \
>   --own src/*/*.a68 tests/boot/*.a68 -- tests/syntax

check-lex: $(S0)/pa68lex
> python3 tests/tools/lex-check.py --lexer $(S0)/pa68lex --prereq $(PREREQ) tests/lex

check-boot: $(S0)/pa68neutralize
> python3 tests/tools/boot-check.py --neutralizer $(S0)/pa68neutralize \
>   --identity src/sysio/sysio.a68 src/lex/lexer.a68 src/boot/neutralize.a68 -- tests/boot

clean:
> rm -rf $(S0)
