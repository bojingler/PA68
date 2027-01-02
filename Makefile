# PA/68 build. Stage 0 is compiled by GNU Algol 68 (ga68); artefacts go out of tree.
#
#   make              build stage 0 into $(O) (default ../build)
#   make check        run the test suites against stage 0
#   make check-self-run   the interpreted compiler against the compiled one (minutes)
#   make stage1       the compiler built by itself through the native backend (into $(O)/stage1); stage1-c the C path
#   make check-fixpoint   stage 1 compiles the compiler again; the texts must agree (check-fixpoint-c for the C path)
#   make O=/dir       choose another build directory
#
.RECIPEPREFIX := >
# every recipe runs under a stack limit, which whatever it starts inherits (tools/limits.sh): a program that
# recurses without an end fails there and does not take the machine's memory
SHELL := $(CURDIR)/tools/limits.sh

GA68      ?= ga68
GA68FLAGS ?= -fstropping=upper -std=gnu68 -O1 -g -fcheck=all -ffp-contract=off   # no fused multiply-add: the stage-0 engines' reals agree with PA/68's (L1)
# (X170b, D105) the processor level a build is made for, one for everything it compiles: the tools of the bootstrap
# stage (GA68FLAGS), the C objects of the runtime and of the tools and the programs of the C path (PA68_CFLAGS, which
# the wrappers take), the Rust system layer (its target-cpu) and the native emitter's default level, which the tools
# read from $(O)/share/pa68/level (installed beside the preludes).  x86-64-v4 (AVX-512 F, BW, CD, DQ and VL beside
# x86-64-v3's AVX, AVX2, BMI1, BMI2, FMA, F16C, LZCNT, MOVBE) by default and for every release package (D105, its
# second addendum); PA68_MARCH=x86-64-v3 or x86-64 makes a build for an older processor (README,
# "Building from source").  A program or a tool of a build started on a processor below its level ends with a message
# (the start check, rt/c/pa68start.c, compiled for the baseline in every build); the runtime's vector kernels choose
# their form by the processor at run time in either build.  The flags of the level are appended to GA68FLAGS and
# PA68_CFLAGS whatever they are given, so that no object of a build is made for another level
PA68_MARCH ?= x86-64-v4
ifeq ($(PA68_MARCH),x86-64-v4)
PA68_FLOOR := 3
else ifeq ($(PA68_MARCH),x86-64-v3)
PA68_FLOOR := 2
else ifeq ($(PA68_MARCH),x86-64)
PA68_FLOOR := 0
else
$(error PA68_MARCH is x86-64-v4 (the default), x86-64-v3 or x86-64, not $(PA68_MARCH))
endif
PA68_ARCH := -march=$(PA68_MARCH) -mtune=generic
# (ga68 gives the stage-0 tools AVX at x86-64-v3 and v4, and libga68 is legacy SSE: without vzeroupper a function
# that leaves the upper halves in use slows every SSE instruction behind it, X87; the review of X170 found 1138 such)
override GA68FLAGS += $(PA68_ARCH) -mvzeroupper
O         ?= $(abspath $(CURDIR)/../build)
override O := $(abspath $(O))
PREREQ    ?= $(abspath $(CURDIR)/../tmp)
PA68_TARGET ?= x86_64-linux-gnu   # the native backend's target (doc/native.md, D36); pa68nc assembles and links for it
# programs at once in the corpus sweeps of the front-end tools and in check-run (one process each)
CHECK_JOBS    ?= 32
S0        := $(O)/stage0
# the runtime (libraries, program units); defined here since pa68i's link rule names it
RT        := $(O)/rt

# Bootstrap base: modules and programs compiled by ga68 directly. They use no extension
# constructs and write their indicants in capitals (doc/bootstrap.md). Everything else is
# lowered by pa68neutralize first (extensions, capitalised type names, Markdown units).
BASE_UNITS   := hosttext sysio platform foreigncalls jit lexer neutralize pa68lex pa68neutralize pa68restyle
PROGRAMS     := pa68lex pa68neutralize pa68skel pa68parse pa68modes pa68ident pa68coerce pa68scope pa68effects pa68ir pa68run pa68i pa68c pa68restyle
SEMA_DEPS    := $(S0)/modes.o $(S0)/compilation.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o

vpath %.a68 src/sysio src/lex src/boot src/syntax src/sema src/ir src/engine src/backend src/driver rt/core

.PHONY: all stage0 runtime counted check-vec check-vec-device check-vec-sweep check-vec-kth check-vecfuzz check-cuda-tools check-maps check-level check-baseline check-simd check-operators check-install chartables realconsts version check-version check check-one check-two print-checks check-generated check-dispatch check-limits check-start check-options check-skill check-codes check-library check-docs check-writes check-repl check-sep check-septime check-jit check-jit-corpus check-math check-ffi fuzz-ffi fuzz-vec-device check-beside check-workers check-par fuzz-par check-modgen fuzz-mod check-modlife fuzz-modlife fuzz-publics fuzz-trims check-qualify fuzz-qualify check-mcts check-opt check-opt-corpus ab tune check-lex check-self check-self-run check-style restyle prelude check-native check-native-run check-native-corpus check-diff-native check-diff-engines check-gc check-dwarf check-debug fuzz-debug classification check-purity check-fp check-fp-stage1 check-lib web check-web web-toolchain web-package check-examples check-webpage check-interp-c clean
all: stage0 runtime
stage0: $(addprefix $(S0)/,$(PROGRAMS)) $(O)/share/pa68/level | $(O)/share/pa68/prelude $(O)/share/pa68/lib $(O)/share/pa68/gdb/pa68-gdb.py
# (X134) the build directory has an installation's layout where its tools look for their standard prelude: from
# $(S0) or a stage-1 directory, ../share/pa68/prelude, and the library beside it (links to the tree's rt/prelude
# and rt/lib: a build directory is made for one tree, as its wrappers say)
$(O)/share/pa68/prelude $(O)/share/pa68/lib: | $(O)/share/pa68
> ln -sfn $(CURDIR)/rt/$(notdir $@) $@
# (X266) the package for gdb where an installation has it
$(O)/share/pa68/gdb/pa68-gdb.py: | $(O)/share/pa68
> mkdir -p $(@D) && ln -sfn $(CURDIR)/tools/$(@F) $@
$(O)/share/pa68:
> mkdir -p $@
# (X170b) the level of the build, one line, for the tools (the native emitter's default level, X171): written where it
# differs from what the build had, at every make
$(O)/share/pa68/level: FORCE | $(O)/share/pa68
> @echo '$(PA68_MARCH)' | cmp -s - $@ || echo '$(PA68_MARCH)' > $@

$(S0):
> mkdir -p $@
# the compiler and the flags the stage-0 objects were made with (X170b): they are made again when either changes, as
# the runtime's objects are by $(RT)/flags (a build directory made again with another PA68_MARCH)
$(S0)/flags: FORCE | $(S0)
> @echo '$(GA68) $(GA68FLAGS)' | cmp -s - $@ || echo '$(GA68) $(GA68FLAGS)' > $@

# the base compiles from the source (a static pattern rule, which wins over the implicit one)
$(addprefix $(S0)/,$(addsuffix .o,$(BASE_UNITS))): $(S0)/%.o: %.a68 $(S0)/flags | $(S0)
> $(GA68) $(GA68FLAGS) -I$(S0) -c $< -o $@
# everything else is lowered into $(S0)/gen before ga68 sees it (column preserving: diagnostics point into the source)
$(S0)/%.o: $(S0)/gen/%.a68 $(S0)/flags | $(S0)
> $(GA68) $(GA68FLAGS) -I$(S0) -c $< -o $@
$(S0)/gen/%.a68: %.a68 $(S0)/pa68neutralize | $(S0)/gen
> $(S0)/pa68neutralize $< -o $@
$(S0)/gen:
> mkdir -p $@

# module interface dependencies
# the drivers' shared module (ST4): after the front end it reports for and the targets it selects
$(S0)/driver.o: $(S0)/targets.o $(S0)/compilation.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/sysio.o
DRIVER_DEPS  := $(S0)/driver.o $(S0)/targets.o $(S0)/compilation.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/sysio.o
$(S0)/sysio.o: $(S0)/hosttext.o
$(S0)/lexer.o: $(S0)/sysio.o
$(S0)/neutralize.o: $(S0)/lexer.o
$(S0)/pa68lex.o: $(S0)/lexer.o $(S0)/sysio.o
$(S0)/pa68neutralize.o: $(S0)/neutralize.o $(S0)/lexer.o $(S0)/sysio.o
$(S0)/skeleton.o: $(S0)/lexer.o
$(S0)/pa68skel.o: $(DRIVER_DEPS) $(S0)/skeleton.o $(S0)/lexer.o $(S0)/sysio.o
$(S0)/parser.o: $(S0)/skeleton.o $(S0)/lexer.o $(S0)/targets.o
$(S0)/pa68parse.o: $(DRIVER_DEPS)
$(S0)/compilation.o: $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o
$(S0)/modes.o: $(S0)/compilation.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o
$(S0)/pa68modes.o: $(DRIVER_DEPS) $(S0)/modes.o $(S0)/compilation.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/sysio.o
$(S0)/ident.o: $(SEMA_DEPS)
$(S0)/pa68ident.o: $(DRIVER_DEPS) $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/coerce.o: $(S0)/primitives.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/numtext.o $(S0)/bignum.o $(S0)/platform.o
$(S0)/pa68coerce.o: $(DRIVER_DEPS) $(S0)/coerce.o $(S0)/primitives.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/scope.o: $(S0)/coerce.o $(S0)/primitives.o $(S0)/ident.o $(SEMA_DEPS)
$(S0)/pa68scope.o: $(DRIVER_DEPS) $(S0)/scope.o $(S0)/coerce.o $(S0)/primitives.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/primitives.o:
$(S0)/effects.o: $(S0)/primitives.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS)
$(S0)/pa68effects.o: $(DRIVER_DEPS) $(S0)/effects.o $(S0)/primitives.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/ir.o: $(SEMA_DEPS)
$(S0)/lower.o: $(S0)/cabi.o $(S0)/ir.o $(S0)/effects.o $(S0)/primitives.o $(S0)/scope.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS)
$(S0)/opt.o: $(S0)/ir.o $(SEMA_DEPS) $(S0)/numtext.o $(S0)/bignum.o $(S0)/platform.o
$(S0)/devsubset.o: $(S0)/cabi.o $(S0)/ir.o $(SEMA_DEPS)
$(S0)/vecsites.o: $(S0)/ir.o $(SEMA_DEPS)
# (X175) the listing of the IR with its source, for pa68c and pa68ir
$(S0)/listing.o: $(DRIVER_DEPS) $(S0)/ir.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/pa68ir.o: $(DRIVER_DEPS) $(S0)/listing.o $(S0)/targets.o $(S0)/openclc.o $(S0)/nvptx.o $(S0)/devsubset.o $(S0)/vecsites.o $(S0)/opt.o $(S0)/cabi.o $(S0)/lower.o $(S0)/ir.o $(S0)/effects.o $(S0)/primitives.o $(S0)/scope.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/platform.o:
$(S0)/foreigncalls.o: $(S0)/platform.o
$(S0)/bignum.o:
$(S0)/numtext.o: $(S0)/platform.o $(S0)/bignum.o
$(S0)/widenum.o:
$(S0)/values.o: $(S0)/lexer.o $(S0)/modes.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/widenum.o
$(S0)/cheader.o:
$(S0)/cgen.o: $(S0)/devsubset.o $(S0)/vecsites.o $(S0)/cabi.o $(S0)/ir.o $(SEMA_DEPS) $(S0)/numtext.o $(S0)/bignum.o $(S0)/widenum.o $(S0)/cheader.o $(S0)/sysio.o $(S0)/targets.o
$(S0)/targets.o:
$(S0)/cabi.o: $(SEMA_DEPS)
$(S0)/amdmaps.o:
$(S0)/dwarf.o: $(S0)/cabi.o $(S0)/ir.o $(SEMA_DEPS)
$(S0)/openclc.o: $(S0)/devsubset.o $(S0)/cabi.o $(S0)/ir.o $(SEMA_DEPS) $(S0)/numtext.o $(S0)/bignum.o $(S0)/widenum.o
$(S0)/nvptx.o: $(S0)/devsubset.o $(S0)/cabi.o $(S0)/ir.o $(SEMA_DEPS) $(S0)/numtext.o $(S0)/bignum.o $(S0)/widenum.o
$(S0)/amdsysv.o: $(S0)/dwarf.o $(S0)/openclc.o $(S0)/nvptx.o $(S0)/devsubset.o $(S0)/vecsites.o $(S0)/amdmaps.o $(S0)/cabi.o $(S0)/targets.o $(S0)/ir.o $(SEMA_DEPS) $(S0)/numtext.o $(S0)/bignum.o $(S0)/widenum.o $(S0)/opt.o $(S0)/sysio.o
$(S0)/native.o: $(S0)/amdsysv.o $(S0)/cabi.o $(S0)/targets.o $(S0)/ir.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/interp.o: $(S0)/cabi.o $(S0)/values.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/platform.o $(S0)/foreigncalls.o $(S0)/widenum.o $(S0)/ir.o $(SEMA_DEPS) $(S0)/sysio.o $(S0)/realmath.o
FRONT_OBJS := $(S0)/devsubset.o $(S0)/vecsites.o $(S0)/opt.o $(S0)/lower.o $(S0)/ir.o $(S0)/effects.o $(S0)/primitives.o $(S0)/scope.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS)
$(S0)/realmath.o: $(S0)/platform.o $(S0)/bignum.o
$(S0)/pa68run.o: $(DRIVER_DEPS) $(S0)/targets.o $(S0)/cabi.o $(S0)/interp.o $(S0)/values.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/realmath.o $(FRONT_OBJS) $(S0)/sysio.o
$(S0)/pa68i.o: $(DRIVER_DEPS) $(S0)/native.o $(S0)/amdsysv.o $(S0)/cabi.o $(S0)/targets.o $(S0)/interp.o $(S0)/values.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/realmath.o $(FRONT_OBJS) $(S0)/jit.o $(S0)/sysio.o
$(S0)/interfaces.o: $(S0)/ir.o $(S0)/scope.o $(S0)/coerce.o $(S0)/primitives.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/sysio.o
$(S0)/pa68c.o: $(DRIVER_DEPS) $(S0)/listing.o $(S0)/interfaces.o $(S0)/cgen.o $(S0)/native.o $(S0)/amdsysv.o $(S0)/cabi.o $(S0)/targets.o $(S0)/cheader.o $(S0)/numtext.o $(S0)/bignum.o $(FRONT_OBJS) $(S0)/sysio.o

$(S0)/pa68lex: $(S0)/pa68lex.o $(S0)/lexer.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68restyle.o: $(S0)/lexer.o $(S0)/sysio.o
$(S0)/pa68restyle: $(S0)/pa68restyle.o $(S0)/lexer.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68neutralize: $(S0)/pa68neutralize.o $(S0)/neutralize.o $(S0)/lexer.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68skel: $(S0)/pa68skel.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/driver.o $(S0)/targets.o $(S0)/compilation.o $(S0)/parser.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68parse: $(S0)/pa68parse.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/driver.o $(S0)/targets.o $(S0)/compilation.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68modes: $(S0)/pa68modes.o $(S0)/modes.o $(S0)/compilation.o $(S0)/parser.o $(S0)/skeleton.o $(S0)/lexer.o $(S0)/driver.o $(S0)/targets.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68ident: $(S0)/pa68ident.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/driver.o $(S0)/targets.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68coerce: $(S0)/pa68coerce.o $(S0)/coerce.o $(S0)/primitives.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/driver.o $(S0)/targets.o $(S0)/sysio.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/platform.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68scope: $(S0)/pa68scope.o $(S0)/scope.o $(S0)/coerce.o $(S0)/primitives.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/driver.o $(S0)/targets.o $(S0)/sysio.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/platform.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68effects: $(S0)/pa68effects.o $(S0)/effects.o $(S0)/primitives.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/driver.o $(S0)/targets.o $(S0)/sysio.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/platform.o
> $(GA68) $(GA68FLAGS) $^ -o $@
$(S0)/pa68ir: $(S0)/pa68ir.o $(S0)/listing.o $(S0)/targets.o $(S0)/openclc.o $(S0)/nvptx.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/widenum.o $(S0)/platform.o $(S0)/devsubset.o $(S0)/vecsites.o $(S0)/opt.o $(S0)/cabi.o $(S0)/lower.o $(S0)/ir.o $(S0)/effects.o $(S0)/primitives.o $(S0)/scope.o $(S0)/coerce.o $(S0)/ident.o $(SEMA_DEPS) $(S0)/driver.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
# the reference interpreter calls C functions through the generic caller (rt/c/pa68ffi.c, WP F): it finds them among the
# symbols of the process, its own included; and it asks the runtime's reader of the platform record
# (rt/c/pa68platform.c, X96) as the compiled engines do
# what an engine that loads a program's C libraries exports: the names of the runtime (rt/c/pa68ffinames.h, which
# check-generated holds to the runtime's objects), which the objects of the JIT and the holes onto the runtime are bound
# to, and no other of its thousands of names, which a library's weak reference or its plug-in would find
# (tests/tools/exports-check.py); not main, the start of a program and of the engine, which no hole can name
ENGINE_EXPORTS := -Wl,--dynamic-list=$(RT)/pa68exports.list
$(RT)/pa68exports.list: rt/c/pa68ffinames.h Makefile | $(RT)
> { echo "{"; sed -n '/^  "main",$$/d; s/^  "\(.*\)",$$/  \1;/p' $<; echo "};"; } > $@
$(S0)/pa68run: $(S0)/pa68run.o $(S0)/targets.o $(S0)/cabi.o $(S0)/interp.o $(S0)/values.o $(S0)/widenum.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/realmath.o $(S0)/platform.o $(S0)/foreigncalls.o $(FRONT_OBJS) $(S0)/driver.o $(S0)/sysio.o $(RT)/pa68ffi.o $(RT)/pa68platform.o $(RT)/pa68exports.list
> $(GA68) $(GA68FLAGS) $(filter-out %.list,$^) -ldl $(ENGINE_EXPORTS) -o $@
# the interactive engine hosts the JIT (X6b): the runtime is linked in, its entry points and thread-local state exported to the loaded objects
$(S0)/pa68i: $(S0)/pa68i.o $(S0)/native.o $(S0)/amdsysv.o $(S0)/dwarf.o $(S0)/openclc.o $(S0)/nvptx.o $(S0)/amdmaps.o $(S0)/cabi.o $(S0)/targets.o $(S0)/interp.o $(S0)/values.o $(S0)/widenum.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/realmath.o $(S0)/platform.o $(S0)/foreigncalls.o $(FRONT_OBJS) $(S0)/jit.o $(S0)/driver.o $(S0)/sysio.o $(RT)/pa68host.o $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68exports.list
> $(GA68) $(GA68FLAGS) $(filter-out %.a %.list %/pa68start.o,$^) -Wl,--whole-archive $(RT)/libpa68rt.a -Wl,--no-whole-archive $(RT)/libpa68sys.a $(RT)/pa68start.o -lm -lpthread -ldl $(ENGINE_EXPORTS) -o $@
$(S0)/pa68c: $(S0)/pa68c.o $(S0)/listing.o $(S0)/interfaces.o $(S0)/cgen.o $(S0)/native.o $(S0)/amdsysv.o $(S0)/dwarf.o $(S0)/openclc.o $(S0)/nvptx.o $(S0)/amdmaps.o $(S0)/cabi.o $(S0)/targets.o $(S0)/cheader.o $(S0)/widenum.o $(S0)/numtext.o $(S0)/bignum.o $(S0)/platform.o $(FRONT_OBJS) $(S0)/driver.o $(S0)/sysio.o
> $(GA68) $(GA68FLAGS) $^ -o $@
# every program of the bootstrap stage gives itself the stack it needs when it starts (src/sysio/ownstack.c, X91): a tool
# started by hand has the 8 MiB of a shell, under which the compiled session ended before its first input and the
# compiler alone faulted on native text; the recipes and the wrappers had asked for more all along (tools/limits.sh).
# One line gives the object to every program: their link recipes take all prerequisites; and the start check of the
# build's level (X170b, rt/c/pa68start.c) the same way
$(S0)/ownstack.o: src/sysio/ownstack.c $(RT)/flags | $(S0)
> $(CC) $(PA68_RT_CFLAGS) -c $< -o $@
# and takes the text of a file in one block (X98): the bootstrap compiler's library reads a byte a system call, some
# 276 000 calls for the standard prelude in every compilation, which side by side cost up to a third of the compilations' time
# by how the prelude's file happened to be written.  SYSIO reads through the module HOSTTEXT (src/sysio/hosttext.a68),
# whose block comes from src/sysio/wholefile.c; the same line gives both objects to every program
# (X172c) the session's --vec and --vec-memory, handed to the layer of devices before it starts (src/sysio/vecsession.c)
$(S0)/vecsession.o: src/sysio/vecsession.c $(RT)/flags | $(S0)
> $(CC) $(PA68_RT_CFLAGS) -c $< -o $@
$(S0)/pa68i: $(S0)/vecsession.o
$(S0)/wholefile.o: src/sysio/wholefile.c $(RT)/flags | $(S0)
> $(CC) $(PA68_RT_CFLAGS) -c $< -o $@
$(addprefix $(S0)/,$(PROGRAMS)): $(S0)/ownstack.o $(S0)/hosttext.o $(S0)/wholefile.o $(RT)/pa68start.o

# ---- the C backend's runtime: the system layer (Rust, rt/sys) and the runtime core (PA/68, rt/core, compiled by pa68c) ----
CARGO       ?= cargo
CC          ?= gcc
# floating-point policy (manifest 9, D37): no fused contraction, no compile-time folding of the elementary functions (their bits come from libm at run time in every engine)
PA68_NO_BUILTINS := $(foreach f,exp log log10 sin cos tan asin acos atan atan2 pow,-fno-builtin-$(f) -fno-builtin-$(f)l -fno-builtin-$(f)f)
PA68_CFLAGS ?= -std=gnu11 -O2 -g -w -fno-strict-aliasing -fwrapv -ffp-contract=off $(PA68_NO_BUILTINS)
# the build's level (PA68_MARCH, above): before X170b the C compiler's default, which was x86-64-v3 here
override PA68_CFLAGS += $(PA68_ARCH)
# the runtime's objects are linked with the text the native emitter writes, which is legacy SSE.  A C compiler whose
# level is AVX (x86-64-v3 and x86-64-v4: PA68_MARCH) copies and clears structures through wide registers and, unless
# told, leaves their upper halves in use: every SSE instruction behind such a function then waits for the old value
# of its register (X87: a floating-point loop behind the end of a task took 4.5 times its time).  So the runtime's
# objects are compiled with -mvzeroupper where the compiler has the option; tests/tools/upper-check.py reads them.  The
# programs of the C path keep PA68_CFLAGS: their text is the C compiler's own from end to end
CLEAR_UPPER := $(shell $(CC) -mvzeroupper -E -x c /dev/null > /dev/null 2>&1 && echo -mvzeroupper)
PA68_RT_CFLAGS ?= $(PA68_CFLAGS) $(CLEAR_UPPER)
# (X199, D113) the CUDA Toolkit, a judge of the checks only (never read by the build): the directory of its bin and include
CUDA_TOOLKIT ?= $(or $(CUDA_HOME),/usr/local/cuda)
# the compiler and the flags the runtime's objects were made with: the objects are made again when either changes
# (X88: a build directory of before X87 kept its objects, and make called them up to date).  The rule runs at every
# make and writes the file only where its text differs, so nothing is made again otherwise
$(RT)/flags: FORCE | $(RT)
> @echo '$(CC) $(PA68_RT_CFLAGS)' | cmp -s - $@ || echo '$(CC) $(PA68_RT_CFLAGS)' > $@
FORCE:
RT_PRELUDES := --standard rt/prelude/standard.a68 --standard rt/prelude/ga68compat.a68 --prelude src/sysio/platform_pa68.a68 --prelude rt/core/bignum.a68 --prelude rt/core/realmath.a68 --prelude rt/core/realmathl.a68 --prelude rt/core/numtext.a68
runtime: $(RT)/libpa68sys.a $(RT)/libpa68rt.a $(RT)/pa68main.o $(RT)/pa68start.o $(O)/share/pa68/level $(RT)/pa68host.o $(S0)/pa68cc $(S0)/pa68crun $(S0)/pa68nc $(S0)/pa68nrun $(S0)/pa68jrun $(S0)/pa68tune $(S0)/pa68devices $(S0)/pa68link $(RT)/pa68ffinames.txt
$(RT):
> mkdir -p $@
# (X170b) for the build's level: Rust's standard library stays as it is shipped, for the baseline (what it takes beyond
# that it chooses by cpuid at run time: BASELINE_RULES); made again when the level changes ($(RT)/flags names it)
$(RT)/libpa68sys.a: rt/sys/Cargo.toml rt/sys/src/lib.rs rt/sys/src/gc.rs rt/sys/own_names.sh $(RT)/flags | $(RT)
> cd rt/sys && RUSTFLAGS='-C target-cpu=$(PA68_MARCH)' $(CARGO) build --release --offline --quiet --target-dir $(RT)/sys
> bash rt/sys/own_names.sh $(RT)/sys/release/libpa68sys.a $@
# The core holds and elaborates what the routines it exports need (X96, the liveness of src/backend/cgen.a68): the
# compiler decides which of the units given here are elaborated when a program starts, and says so in a line of the
# text.  RT_CORE_UNITS is what is expected: the modules of the core, and not the copy of the standard prelude and of
# the GNU layer (a program elaborates its own; a core that did so too cost every start 0.7 ms).  When the rule finds
# otherwise the build stops here and the text names, unit by unit, the place that needs it: either a routine of the
# core has come to apply something of the prelude (then every start pays for the prelude twice: write it otherwise),
# or a unit was added or is no longer reached (then say so in RT_CORE_UNITS).  A unit that nothing reaches is not
# elaborated whatever its elaboration would do: a module of the core is there for what it declares
RT_CORE_UNITS := elaborated: PLATFORM BIGNUM REALMATH REALMATHL NUMTEXT; not elaborated: STANDARD GA68
$(RT)/rtcore.c: rt/core/rtcore.a68 rt/core/numtext.a68 rt/core/bignum.a68 rt/core/realmath.a68 rt/core/realmathl.a68 src/sysio/platform_pa68.a68 rt/prelude/standard.a68 rt/prelude/ga68compat.a68 $(S0)/pa68c | $(RT)
> $(S0)/pa68c $(RT_PRELUDES) --runtime -o $@.new rt/core/rtcore.a68   # (the stage-0 compiler's stack grows with its input: REALMATH's tables need more than the system's default, which the recipe shell gives)
> grep -qxF '/* pa68 core: $(RT_CORE_UNITS) */' $@.new || { echo "the runtime core does not elaborate the units the Makefile expects (RT_CORE_UNITS: $(RT_CORE_UNITS)); its text says:"; grep -F -A 12 '/* pa68 core:' $@.new | grep '^/\*'; exit 1; }
> mv $@.new $@
# the reader of the platform record (X96): no dependency on the runtime either, the stage-0 interpreter links the object alone
$(RT)/pa68platform.o: rt/c/pa68platform.c rt/c/pa68isa.h $(RT)/flags | $(RT)
> $(CC) $(PA68_RT_CFLAGS) -c $< -o $@
# (X170b, D105) the start check: compiled for the baseline whatever the build's level, linked into every program the
# build makes and every program PA/68 compiles (the wrappers); it ends a run on a processor below the level with a
# message before anything that may use the level runs (rt/c/pa68start.c; its floor: 3 for x86-64-v4, 2 for
# x86-64-v3, 0 for a baseline build, where it passes every processor)
# (X172c) the installation's tool for devices (plan/x172_design.md 6.3): a C program with the record's and the sim's
# objects, which the libpa68rt.a recipe makes, at the build's level with the start check last (X170b)
# the loops that a device's verification runs (rt/c/vecloops.a68, in pa68devices alone): both texts of each as the compiler of this build writes them, once as they
# stand and once under the checks of overflow and of reals, and the same loops as C functions, which say what is right (rt/c/vecloops.awk, which stops the build at a
# loop that no device would run).  vecloops.sum is their hash and the verification's: the backends' versions have it, so facts that other texts or another
# verification have found are not taken.  The stage-0 compiler needs nothing of the runtime for it
$(RT)/vecloops.c: rt/c/vecloops.a68 rt/c/vecloops.awk rt/c/pa68vec_oclc.h rt/c/pa68vecverify.c rt/prelude/standard.a68 rt/prelude/ga68compat.a68 $(S0)/pa68ir | $(RT)
> $(S0)/pa68ir --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 --opt --vec-texts rt/c/vecloops.a68 > $(RT)/vecloops.txt
> sed 's/^  PR check none PR$$/  PR check overflow, real PR/' rt/c/vecloops.a68 > $(RT)/vecloops_checked.a68
> $(S0)/pa68ir --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 --opt --vec-texts $(RT)/vecloops_checked.a68 > $(RT)/vecloops_checked.txt
> awk -f rt/c/vecloops.awk rt/c/pa68vec_oclc.h rt/c/vecloops.a68 $(RT)/vecloops.txt $(RT)/vecloops_checked.txt > $@.new
> cat $(RT)/vecloops.txt $(RT)/vecloops_checked.txt rt/c/pa68vecverify.c | sha256sum | cut -c1-16 > $(RT)/vecloops.sum
> mv $@.new $@
# (X315) -fno-math-errno: a square root is the processor's instruction and no call of sqrtf beside it, which would ask for a newer C library (tests/tools/glibc-check.py)
$(RT)/vecloops.o: $(RT)/vecloops.c rt/c/pa68vecloops.h rt/c/pa68vec.h $(RT)/flags
> $(CC) $(PA68_RT_CFLAGS) -fno-math-errno -I rt/c -c $< -o $@
$(S0)/pa68devices: rt/c/pa68devices.c rt/c/pa68devhelp.c rt/c/pa68vec.h rt/c/pa68rt.h $(RT)/vecloops.o $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68start.o | $(S0)
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -DPA68_VERSION='"$(VERSION)"' -DPA68_SPECIFICATION='"$(SPECIFICATION)"' rt/c/pa68devices.c rt/c/pa68devhelp.c $(RT)/pa68vecrec.o $(RT)/pa68vec_sim.o $(RT)/pa68vec_opencl.o $(RT)/pa68vec_cuda.o $(RT)/pa68vec_kernels.o $(RT)/pa68vecverify.o $(RT)/vecloops.o $(RT)/pa68simd.o $(RT)/pa68platform.o $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68start.o -lpthread -ldl -lm -o $@
$(RT)/pa68start.o: rt/c/pa68start.c rt/c/pa68isa.h $(RT)/flags | $(RT)
> $(CC) $(PA68_RT_CFLAGS) -march=x86-64 -mtune=generic -DPA68_FLOOR=$(PA68_FLOOR) -DPA68_MARCH_NAME='"$(PA68_MARCH)"' -c $< -o $@
# the generic caller of C functions for the reference interpreter (WP F): no dependency on the runtime, so the stage-0
# interpreter links the object alone
$(RT)/pa68ffi.o: rt/c/pa68ffi.c rt/c/pa68ffinames.h $(RT)/flags | $(RT)
> $(CC) $(PA68_RT_CFLAGS) -c $< -o $@
# (X170c) the runtime's vector kernels: compiled at -O2 (their loops are the C compiler's to unroll; no flag changes a
# value: no fused multiply-add, no reassociation without -ffast-math, which PA/68 never gives) and for the baseline in
# every build, the forms for AVX2 and AVX-512 by target attributes: the C compiler takes the intrinsics of a lower
# level into a function of a higher one, never the other way round (rt/c/pa68simd.c)
$(RT)/pa68simd.o: rt/c/pa68simd.c $(RT)/flags | $(RT)
> $(CC) $(PA68_RT_CFLAGS) -O2 -march=x86-64 -mtune=generic -c $< -o $@
$(RT)/libpa68rt.a: $(RT)/rtcore.c $(RT)/vecloops.c rt/c/pa68vecloops.h rt/c/pa68desc.c rt/c/pa68entry.c rt/c/pa68native.c rt/c/pa68par.c rt/c/pa68par_look.h rt/c/pa68vec_learn.h rt/c/pa68jit.c rt/c/pa68vec.c rt/c/pa68vec_hand.c rt/c/pa68vec_sim.c rt/c/pa68vec_sched.c rt/c/pa68vecrec.c rt/c/pa68vec_opencl.c rt/c/pa68vec_cuda.c rt/c/pa68vec_kernels.c rt/c/pa68vecverify.c rt/c/pa68rt.h rt/c/pa68tasks.h rt/c/pa68desc.h rt/c/pa68vec.h rt/c/pa68veclist.h rt/c/pa68vec_told.h rt/c/pa68vec_look.h rt/c/pa68vec_look_loops.h rt/c/pa68vec_pool.h rt/c/pa68vec_steps.h rt/c/pa68vec_fork.h rt/c/pa68vec_oclc.h $(RT)/pa68ffi.o $(RT)/pa68platform.o $(RT)/pa68simd.o $(RT)/flags
> $(CC) $(PA68_RT_CFLAGS) -c $< -o $(RT)/rtcore.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68desc.c -o $(RT)/pa68desc.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68entry.c -o $(RT)/pa68entry.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68native.c -o $(RT)/pa68native.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68par.c -o $(RT)/pa68par.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68jit.c -o $(RT)/pa68jit.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -DPA68_VERSION='"$(VERSION)"' -c rt/c/pa68vec.c -o $(RT)/pa68vec.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68vec_hand.c -o $(RT)/pa68vec_hand.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68vec_sim.c -o $(RT)/pa68vec_sim.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68vec_sched.c -o $(RT)/pa68vec_sched.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68vecrec.c -o $(RT)/pa68vecrec.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -DPA_VEC_LOOPS="\"$$(cat $(RT)/vecloops.sum)\"" -c rt/c/pa68vec_opencl.c -o $(RT)/pa68vec_opencl.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -DPA_VEC_LOOPS="\"$$(cat $(RT)/vecloops.sum)\"" -c rt/c/pa68vec_cuda.c -o $(RT)/pa68vec_cuda.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68vec_kernels.c -o $(RT)/pa68vec_kernels.o
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c rt/c/pa68vecverify.c -o $(RT)/pa68vecverify.o
# what the C text of the runtime calls of the core, the core exports (X96): pa68entry.o has every helper of the ABI text
# as a function, so a helper that calls a routine the core does not hold stops the build here and not the link of
# the first program; and the text of the core names no routine or frame that it left out
> nm -u $(RT)/pa68desc.o $(RT)/pa68entry.o $(RT)/pa68native.o $(RT)/pa68par.o $(RT)/pa68jit.o $(RT)/pa68vec.o $(RT)/pa68vec_hand.o $(RT)/pa68vec_sim.o $(RT)/pa68vec_sched.o $(RT)/pa68vecrec.o $(RT)/pa68vec_opencl.o $(RT)/pa68vec_cuda.o $(RT)/pa68vec_kernels.o $(RT)/pa68vecverify.o $(RT)/pa68ffi.o $(RT)/pa68platform.o $(RT)/pa68simd.o | grep -o 'pa68rt_[A-Za-z0-9_]*' | sort -u > $(RT)/core.asked
> nm --defined-only $(RT)/rtcore.o | grep -o 'pa68rt_[A-Za-z0-9_]*' | sort -u > $(RT)/core.exported
> lacking=$$(comm -23 $(RT)/core.asked $(RT)/core.exported | tr '\n' ' '); [ -z "$$lacking" ] || { echo "the runtime's C text calls what the runtime core does not export: $$lacking"; exit 1; }
> left=$$(nm -u $(RT)/rtcore.o | grep -E ' (r|g|th|str)[0-9]+$$' | tr '\n' ' '); [ -z "$$left" ] || { echo "the text of the runtime core names what it does not hold: $$left"; exit 1; }
> ar rcs $@ $(RT)/rtcore.o $(RT)/pa68desc.o $(RT)/pa68entry.o $(RT)/pa68native.o $(RT)/pa68par.o $(RT)/pa68jit.o $(RT)/pa68ffi.o $(RT)/pa68platform.o $(RT)/pa68simd.o $(RT)/pa68vec.o $(RT)/pa68vec_hand.o $(RT)/pa68vec_sim.o $(RT)/pa68vec_sched.o $(RT)/pa68vecrec.o $(RT)/pa68vec_opencl.o $(RT)/pa68vec_cuda.o $(RT)/pa68vec_kernels.o $(RT)/pa68vecverify.o
# the program unit of a native program (state, positions, main): linked by pa68nc
$(RT)/pa68main.o: rt/c/pa68main.c rt/c/pa68rt.h $(RT)/flags | $(RT)
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -c $< -o $@
# the JIT host's program unit: the shared state without main (X6b), linked into pa68i
$(RT)/pa68host.o: rt/c/pa68main.c rt/c/pa68rt.h $(RT)/flags | $(RT)
> $(CC) $(PA68_RT_CFLAGS) -DPA_HOST -I rt/c -c $< -o $@
# the native backend (plan/e3_design.md, doc/native.md): the descriptor routines unit-tested from C, the own tests
# run natively (check-native-run, part of check), the corpora natively (check-native-corpus, on demand: ~10 minutes)
# the upper halves of the vector registers (X87): no function of the runtime's objects leaves them in use
check-native: $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68main.o $(RT)/pa68host.o $(RT)/pa68start.o $(S0)/wholefile.o $(S0)/ownstack.o $(S0)/pa68nc $(S0)/pa68cc
> python3 tests/tools/upper-check.py --cc "$(CC)" --self-test $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68main.o $(RT)/pa68host.o $(S0)/wholefile.o
# (X170d) the C the build compiles is at -O2 (the cost hunt of 2026-11-29: a print loop 8 % slower natively and 17 to 21 %
# through C at -O1), read from the debugging information of every unit; and the native backend blanks a new row's
# characters at the cost of a copy, not of a call an element
> python3 tests/tools/optlevel-check.py --self-test --cc "$(S0)/pa68cc --standard rt/prelude/standard.a68" $(RT)/libpa68rt.a $(RT)/pa68main.o $(RT)/pa68host.o $(RT)/pa68start.o $(S0)/wholefile.o $(S0)/ownstack.o
> python3 tests/tools/blankcost-check.py --nc "$(S0)/pa68nc --standard rt/prelude/standard.a68"
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/desc_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/desc_test && $(RT)/desc_test
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/gc_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/gc_test && $(RT)/gc_test
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/ds_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/ds_test && $(RT)/ds_test
# (X123, D74) the registry of the frames event routines were set over, driven directly (the programs cannot show it)
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/watch_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/watch_test && $(RT)/watch_test
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/watch_order_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/watch_order_test && $(RT)/watch_order_test
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/pad_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/pad_test && $(RT)/pad_test
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/pad_around_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/pad_around_test && $(RT)/pad_around_test
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/truth_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/truth_test && timeout 120 $(RT)/truth_test
# (X244) a long real inside a union (rt/c/pa68rt.h: pa_lreal_box, pa_lreal_unbox): its layout and its bits, with the processor's
# own load and in the form other machines take
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/box_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/box_test && $(RT)/box_test
> $(CC) $(PA68_CFLAGS) -DPA_PORTABLE_BOX -I rt/c tests/native/box_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/box_test_portable && $(RT)/box_test_portable
# (X187) ENTIER and ROUND as the C path does them, against a model in long double: with the processor's conversion, with the
# portable one (what other machines take), and -2^63 under the check; at -march=x86-64 the conversion's legacy form
# (below AVX: pa68cc --cpu=x86-64 compiles its C at the build's level, so only a build for the baseline takes it)
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/whole_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/whole_test && $(RT)/whole_test
> $(CC) $(PA68_CFLAGS) -march=x86-64 -I rt/c tests/native/whole_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/whole_test_sse && $(RT)/whole_test_sse
> $(CC) $(PA68_CFLAGS) -DPA_PORTABLE_CVT -I rt/c tests/native/whole_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/whole_test_portable && $(RT)/whole_test_portable
> $(CC) $(PA68_CFLAGS) -DWHOLE_CHECKED -I rt/c tests/native/whole_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/whole_test_checked && $(RT)/whole_test_checked
> $(CC) $(PA68_CFLAGS) tests/native/fresh_test.c $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/fresh_test && $(RT)/fresh_test && $(RT)/fresh_test rule && $(RT)/fresh_test pieces && PA68_GC=poison $(RT)/fresh_test && PA68_GC=poison $(RT)/fresh_test pieces
# (X172a) the collector's domains, against libraries of the test's own whose memory is guarded while the collector runs:
# the zero contract, models of four domains, the allowance and the reserve, whole arenas given back, the list of what is
# freed, a library that refuses, eight threads; with what is freed filled, and in stress mode; and in a process of their
# own (a process has 30 library domains) the parts for what the review of X172a found, plain and with what is freed filled
> $(CC) $(PA68_CFLAGS) tests/native/domain_test.c $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/domain_test && $(RT)/domain_test && PA68_GC=poison $(RT)/domain_test && PA68_GC=stress $(RT)/domain_test stress
> $(RT)/domain_test review && PA68_GC=poison $(RT)/domain_test review
# (X229) the caches of threads that end: refused threads, threads that end between collections, while another collects, inside
# a sweep and beside the allocator's lock, and 32 that end and start beside 300 collections; plain, with what is freed filled,
# and in stress mode
> $(CC) $(PA68_CFLAGS) tests/native/threadend_test.c $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/threadend_test && $(RT)/threadend_test && PA68_GC=poison $(RT)/threadend_test && PA68_GC=stress,poison $(RT)/threadend_test
# (X151) the reader of the system layer against the layer alone: lines, characters, pipes, files made anew, one descriptor read and written, fopen's modes
> $(CC) $(PA68_CFLAGS) tests/native/reader_test.c $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/reader_test && $(RT)/reader_test
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/rows_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/rows_test && $(RT)/rows_test
# C functions through formal holes (WP F, spec/foreign_interface.md): the reference interpreter's generic caller tried from
# C (arguments on the stack, every kind of result), and a function that does not exist on every engine; the calls
# themselves are in the run tests (tests/run/foreign.a68), which every engine passes alike
# its own library of C functions for what the C library lacks (tests/ffi/ffitest.c), which the programs of tests/ffi name
# in a link pragmat and find through -L: on the four engines, the compiled ones with the optimiser too; the long double
# values beyond binary64 on the engines that have the format (the reference engine from stage 1 on: check-fp-stage1)
$(RT)/libpa68ffitest.so: tests/ffi/ffitest.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
# (X235) its companions for tests/ffi/libs: a library that needs a function of the test library and is not linked with it,
# and a library whose constructor writes a line
$(RT)/libpa68ffineeds.so: tests/ffi/libs/needs.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffictor.so: tests/ffi/libs/ctor.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
# and a library linked with the test library, which it finds beside itself when it is loaded
$(RT)/libpa68ffiwrap.so: tests/ffi/libs/wrap.c $(RT)/libpa68ffitest.so $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -L$(RT) -lpa68ffitest -Wl,-rpath,'$$ORIGIN' -o $@
# two libraries that define one function, one whose functions begin as the runtime's names do, a script for the linker
# that names the test library, an archive (the linker's reading of a library's name on every engine; the archive's object
# in a directory of its own: check-level's floor takes every object of $(RT) for one that `make all` makes)
$(RT)/libpa68ffidup1.so: tests/ffi/libs/dup1.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffifaults.so: tests/ffi/libs/faults.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -lpthread -o $@
$(RT)/libpa68ffifaultsown.so: tests/ffi/libs/faults.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -DOWN -shared -fPIC $< -lpthread -o $@
$(RT)/libpa68ffifaultsonce.so: tests/ffi/libs/faults.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -DONCE -shared -fPIC $< -lpthread -o $@
$(RT)/libpa68ffierrno.so: tests/ffi/libs/errno.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -lpthread -o $@
$(RT)/libpa68ffidup2.so: tests/ffi/libs/dup2.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffiprefixed.so: tests/ffi/libs/prefixed.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffiscript.so: Makefile | $(RT)
> printf 'INPUT ( libpa68ffitest.so )\n' > $@
$(RT)/libpa68ffiarch.a: tests/ffi/libs/arch.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiarch && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -fPIC -c $< -o $(RT)/ffiarch/arch.o && rm -f $@ && ar rcs $@ $(RT)/ffiarch/arch.o
# a library whose function has a version and one linked with it; one in a directory whose path has a blank and a colon; one in a
# directory that tests/ffi/libs/idir.a68 gives with -I alone
$(RT)/libpa68ffiver.so: tests/ffi/libs/ver.c tests/ffi/libs/ver.map $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -Wl,--version-script=tests/ffi/libs/ver.map -o $@
$(RT)/libpa68ffiverwrap.so: tests/ffi/libs/verwrap.c $(RT)/libpa68ffiver.so $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -L$(RT) -lpa68ffiver -Wl,-rpath,'$$ORIGIN' -o $@
$(RT)/ffiblank.made: tests/ffi/libs/needs.c $(RT)/flags | $(RT)
> mkdir -p "$(RT)/ffi: blank" && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o "$(RT)/ffi: blank/libpa68ffiblank.so" && touch $@
$(RT)/ffiidir.made: tests/ffi/libs/ctor.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiidir && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $(RT)/ffiidir/libpa68ffiidir.so && touch $@
# (X235, round three) a member compiled -fPIE with a variable of its own (F1); a library whose dependency lies beside it
# with no run path, and another that defines what that dependency defines (F2, O3); a hidden member's function and a
# function in two versions (F4); a member with a constructor and a count (F5); a member that needs what no library has,
# and a shared object without .so that a script names (F6); a library's function named as one the stage-0 tools export
# (O1), one named as the runtime's (O2: the C unit test); data a library shares through the engine's copy of it.  The
# archives' objects lie in $(RT)/ffiarch (check-level's floor takes every object of $(RT) for one of `make all`)
$(RT)/libpa68ffipie.a: tests/ffi/libs/pie.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiarch && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -fPIE -c $< -o $(RT)/ffiarch/pie.o && rm -f $@ && ar rcs $@ $(RT)/ffiarch/pie.o
$(RT)/libpa68ffidepa.so: tests/ffi/libs/depa.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffidepb.so: tests/ffi/libs/depb.c $(RT)/libpa68ffidepa.so $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -L$(RT) -lpa68ffidepa -o $@
$(RT)/libpa68ffidepc.so: tests/ffi/libs/depc.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffihid.a: tests/ffi/libs/hid.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiarch && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -fPIC -c $< -o $(RT)/ffiarch/hid.o && rm -f $@ && ar rcs $@ $(RT)/ffiarch/hid.o
$(RT)/libpa68ffiver2.so: tests/ffi/libs/ver2.c tests/ffi/libs/ver2.map $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -Wl,--version-script=tests/ffi/libs/ver2.map -o $@
$(RT)/libpa68ffiarcd.a: tests/ffi/libs/arcd.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiarch && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -fPIC -c $< -o $(RT)/ffiarch/arcd.o && rm -f $@ && ar rcs $@ $(RT)/ffiarch/arcd.o
$(RT)/libpa68ffineedarc.a: tests/ffi/libs/needarc.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiarch && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -fPIC -c $< -o $(RT)/ffiarch/needarc.o && rm -f $@ && ar rcs $@ $(RT)/ffiarch/needarc.o
$(RT)/libpa68ffiscr2impl.bin: tests/ffi/libs/scrimpl.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffiscr2.so: $(RT)/libpa68ffiscr2impl.bin Makefile | $(RT)
> printf 'INPUT ( %s )\n' $(RT)/libpa68ffiscr2impl.bin > $@
$(RT)/libpa68ffiexport.so: tests/ffi/libs/export.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffireserved.so: tests/ffi/libs/reserved.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68fficopy.so: tests/ffi/libs/copy.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
# (X235, round four) a library that exports the name of a member's hidden function (F1); one the environment preloads and
# one a pragmat names, both defining one function (F2); one with the names of the engines' old table (F6); one that calls
# the runtime (F3); members compiled -fPIE that read the C library's data or have a thread-local variable (F5); a member
# whose call only a dependency of a named library meets, under a version; a C object of a library and the descriptors of
# a child (F10)
$(RT)/libpa68ffihidsh.so: tests/ffi/libs/hidsh.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffipre.so: tests/ffi/libs/pre.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffipreb.so: tests/ffi/libs/preb.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffion.so: tests/ffi/libs/on.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffiplug.so: tests/ffi/libs/plug.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffipied.a: tests/ffi/libs/piedata.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiarch && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -fPIE -c $< -o $(RT)/ffiarch/piedata.o && rm -f $@ && ar rcs $@ $(RT)/ffiarch/piedata.o
$(RT)/libpa68ffipiet.a: tests/ffi/libs/pietls.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiarch && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -fPIE -c $< -o $(RT)/ffiarch/pietls.o && rm -f $@ && ar rcs $@ $(RT)/ffiarch/pietls.o
$(RT)/libpa68ffidsob.so: tests/ffi/libs/dsob.c tests/ffi/libs/dsob.map $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -Wl,--version-script=tests/ffi/libs/dsob.map -o $@
$(RT)/libpa68ffidsoa.so: tests/ffi/libs/dsoa.c $(RT)/libpa68ffidsob.so $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -L$(RT) -lpa68ffidsob -o $@
$(RT)/libpa68ffidsom.a: tests/ffi/libs/dsom.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiarch && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -fPIC -c $< -o $(RT)/ffiarch/dsom.o && rm -f $@ && ar rcs $@ $(RT)/ffiarch/dsom.o
$(RT)/libpa68ffiobj.so: tests/ffi/libs/obj.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffipreexp.so: tests/ffi/libs/preexp.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffilabs.so: tests/ffi/libs/labs.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffihidd.a: tests/ffi/libs/hidd.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiarch && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -fPIC -c $< -o $(RT)/ffiarch/hidd.o && rm -f $@ && ar rcs $@ $(RT)/ffiarch/hidd.o
$(RT)/libpa68ffihiddsh.so: tests/ffi/libs/hiddsh.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffiglobal.so: tests/ffi/libs/global.c $(RT)/libpa68ffiglobplug.so $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
$(RT)/libpa68ffiglobplug.so: tests/ffi/libs/globplug.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC $< -o $@
# (round four, the third review's F7) libraries with a run path of their own and their dependencies, each set in
# directories of its own below $(RT): beside it (a), in a second -L directory ($$ORIGIN, b), another copy in the run path
# (c), an old run path to the second of two -L directories that hold it (d), outside every -L directory (e), nowhere a
# loader or the linker looks (f), two dependencies that define one function (g)
$(RT)/ffirp.made: tests/ffi/libs/rpdep.c tests/ffi/libs/rplib.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffirpa $(RT)/ffirpb $(RT)/ffirpb2 $(RT)/ffirpc/other $(RT)/ffirpd $(RT)/ffirpd1 $(RT)/ffirpd2 $(RT)/ffirpe/sub $(RT)/ffirpf/hidden $(RT)/ffirpg
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpad_val -DVAL=301 -DLABS tests/ffi/libs/rpdep.c -o $(RT)/ffirpa/libpa68ffirpad.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpa_val -DDEP=ffirpad_val tests/ffi/libs/rplib.c -L$(RT)/ffirpa -lpa68ffirpad -Wl,--enable-new-dtags -Wl,-rpath,/nonexistent-pa68 -o $(RT)/ffirpa/libpa68ffirpa.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpbd_val -DVAL=502 tests/ffi/libs/rpdep.c -o $(RT)/ffirpb2/libpa68ffirpbd.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpb_val -DDEP=ffirpbd_val tests/ffi/libs/rplib.c -L$(RT)/ffirpb2 -lpa68ffirpbd -Wl,--enable-new-dtags -Wl,-rpath,'$$ORIGIN' -o $(RT)/ffirpb/libpa68ffirpb.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpcd_val -DVAL=401 tests/ffi/libs/rpdep.c -o $(RT)/ffirpc/libpa68ffirpcd.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpcd_val -DVAL=402 tests/ffi/libs/rpdep.c -o $(RT)/ffirpc/other/libpa68ffirpcd.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpc_val -DDEP=ffirpcd_val tests/ffi/libs/rplib.c -L$(RT)/ffirpc -lpa68ffirpcd -Wl,--enable-new-dtags -Wl,-rpath,'$$ORIGIN/other' -o $(RT)/ffirpc/libpa68ffirpc.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpdd_val -DVAL=601 tests/ffi/libs/rpdep.c -o $(RT)/ffirpd1/libpa68ffirpdd.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpdd_val -DVAL=602 tests/ffi/libs/rpdep.c -o $(RT)/ffirpd2/libpa68ffirpdd.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpd_val -DDEP=ffirpdd_val tests/ffi/libs/rplib.c -L$(RT)/ffirpd1 -lpa68ffirpdd -Wl,--disable-new-dtags -Wl,-rpath,'$$ORIGIN/../ffirpd2' -o $(RT)/ffirpd/libpa68ffirpd.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirped_val -DVAL=701 tests/ffi/libs/rpdep.c -o $(RT)/ffirpe/sub/libpa68ffirped.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpe_val -DDEP=ffirped_val tests/ffi/libs/rplib.c -L$(RT)/ffirpe/sub -lpa68ffirped -Wl,--enable-new-dtags -Wl,-rpath,'$$ORIGIN/sub' -o $(RT)/ffirpe/libpa68ffirpe.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpfd_val -DVAL=801 tests/ffi/libs/rpdep.c -o $(RT)/ffirpf/hidden/libpa68ffirpfd.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpf_val -DDEP=ffirpfd_val tests/ffi/libs/rplib.c -L$(RT)/ffirpf/hidden -lpa68ffirpfd -Wl,--enable-new-dtags -Wl,-rpath,/nonexistent-pa68 -o $(RT)/ffirpf/libpa68ffirpf.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpg_which -DVAL=1 tests/ffi/libs/rpdep.c -o $(RT)/ffirpg/libpa68ffirpg1.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpg_which -DVAL=2 tests/ffi/libs/rpdep.c -o $(RT)/ffirpg/libpa68ffirpg2.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -DFN=ffirpg_val -DDEP=ffirpg_which tests/ffi/libs/rplib.c -L$(RT)/ffirpg -Wl,--no-as-needed -lpa68ffirpg1 -lpa68ffirpg2 -Wl,--enable-new-dtags -Wl,-rpath,/nonexistent-pa68 -o $(RT)/ffirpg/libpa68ffirpg.so
> touch $@
# (X256) libraries whose names other parts of the process have too: one that calls its own functions of such names (77), a second
# one with another value (55), one its linker binds to itself (33), a part of it to be preloaded (99; it needs the C library by name, whose
# functions stand behind the program's libraries all the same); one that asks for the
# names of another; one that asks for the engines' own names; libm's cbrt as a library finds it; an allocator and a library
# whose storage crosses to the C library's, that allocator in two libraries, in an archive, and with a strdup of its own and
# bound to itself; a library that calls libm and the compiler's runtime, one that needs a third with names of theirs;
# a library whose functions are called environ and stdout; a stand-in for the runtime of a sanitizer, which refuses a deep binding
$(RT)/libpa68ffiown.so: tests/ffi/libs/own.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin $< -o $@
$(RT)/libpa68ffiowntwo.so: tests/ffi/libs/own.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin -DV=55 -DNAMED=ffiowntwo_named $< -o $@
$(RT)/libpa68ffiownsym.so: tests/ffi/libs/own.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin -DV=33 -DNAMED=ffiownsym_named -Wl,-Bsymbolic $< -o $@
$(RT)/libpa68ffiownpre.so: tests/ffi/libs/own.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin -DV=99 -DFEW -Wl,--no-as-needed $< -o $@
$(RT)/libpa68ffiuses.so: tests/ffi/libs/uses.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin $< -o $@
$(RT)/libpa68ffiasks.so: tests/ffi/libs/asks.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin $< -o $@
$(RT)/libpa68ffirootm.so: tests/ffi/libs/rootm.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin $< -o $@
$(RT)/libpa68ffialloc.so: tests/ffi/libs/alloc.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin $< -o $@
$(RT)/libpa68ffiallocuse.so: tests/ffi/libs/allocuse.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin $< -o $@
$(RT)/libpa68ffinodeep.so: tests/ffi/libs/nodeep.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin $< -o $@
$(RT)/libpa68ffiallocself.so: tests/ffi/libs/alloc.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin -DDUP -Wl,-Bsymbolic $< -o $@
$(RT)/libpa68ffiallocpart.so: tests/ffi/libs/alloc.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin -DPART=1 $< -o $@
$(RT)/libpa68ffiallocrest.so: tests/ffi/libs/alloc.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin -DPART=2 $< -o $@
$(RT)/libpa68ffiallocusetwo.so: tests/ffi/libs/allocuse.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin -Dffialloc_crosses=ffialloc_others -Dffialloc_begun=ffialloc_began $< -o $@
$(RT)/libpa68ffienviron.so: tests/ffi/libs/ownenviron.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin $< -o $@
$(RT)/libpa68ffialloca.a: tests/ffi/libs/alloc.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffiarch && $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -fPIC -c -fno-builtin $< -o $(RT)/ffiarch/alloc.o && rm -f $@ && ar rcs $@ $(RT)/ffiarch/alloc.o
$(RT)/libpa68ffimcalls.so: tests/ffi/libs/mathcalls.c $(RT)/flags | $(RT)
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin $< -lm -lgcc_s -o $@
$(RT)/libpa68ffimuser.so: tests/ffi/libs/mathown.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/ffimown
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin $< -o $(RT)/ffimown/libpa68ffimown.so
> $(CC) -std=gnu11 -O1 -g $(PA68_ARCH) -shared -fPIC -fno-builtin -DUSES $< -L$(RT)/ffimown -lpa68ffimown -Wl,-rpath,'$$ORIGIN/ffimown' -o $@
FFI_LIBS := $(RT)/libpa68ffitest.so $(RT)/libpa68ffierrno.so $(RT)/libpa68ffifaults.so $(RT)/libpa68ffifaultsown.so $(RT)/libpa68ffifaultsonce.so $(RT)/libpa68ffialloca.a $(RT)/libpa68ffiown.so $(RT)/libpa68ffiowntwo.so $(RT)/libpa68ffiownsym.so $(RT)/libpa68ffiownpre.so $(RT)/libpa68ffiuses.so $(RT)/libpa68ffiasks.so $(RT)/libpa68ffirootm.so $(RT)/libpa68ffialloc.so $(RT)/libpa68ffiallocuse.so $(RT)/libpa68ffinodeep.so $(RT)/libpa68ffiallocself.so $(RT)/libpa68ffiallocpart.so $(RT)/libpa68ffiallocrest.so $(RT)/libpa68ffiallocusetwo.so $(RT)/libpa68ffienviron.so $(RT)/libpa68ffimcalls.so $(RT)/libpa68ffimuser.so $(RT)/libpa68ffineeds.so $(RT)/libpa68ffictor.so $(RT)/libpa68ffiwrap.so $(RT)/libpa68ffidup1.so $(RT)/libpa68ffidup2.so $(RT)/libpa68ffiprefixed.so $(RT)/libpa68ffiscript.so $(RT)/libpa68ffiarch.a $(RT)/libpa68ffiver.so $(RT)/libpa68ffiverwrap.so $(RT)/ffiblank.made $(RT)/ffiidir.made $(RT)/libpa68ffipie.a $(RT)/libpa68ffidepb.so $(RT)/libpa68ffidepc.so $(RT)/libpa68ffihid.a $(RT)/libpa68ffiver2.so $(RT)/libpa68ffiarcd.a $(RT)/libpa68ffineedarc.a $(RT)/libpa68ffiscr2.so $(RT)/libpa68ffiexport.so $(RT)/libpa68ffireserved.so $(RT)/libpa68fficopy.so $(RT)/libpa68ffihidsh.so $(RT)/libpa68ffipre.so $(RT)/libpa68ffipreb.so $(RT)/libpa68ffion.so $(RT)/libpa68ffiplug.so $(RT)/libpa68ffipied.a $(RT)/libpa68ffipiet.a $(RT)/libpa68ffidsoa.so $(RT)/libpa68ffidsom.a $(RT)/libpa68ffiobj.so $(RT)/libpa68ffipreexp.so $(RT)/libpa68ffilabs.so $(RT)/libpa68ffihidd.a $(RT)/libpa68ffihiddsh.so $(RT)/libpa68ffiglobal.so $(RT)/ffirp.made
LIBS_TESTS := tests/ffi/missing.a68 tests/ffi/nolibrary.a68 $(addprefix tests/ffi/libs/,own_calls.a68 one_another.a68 one_another_back.a68 first_named.a68 own_preloaded.a68 engine_names.a68 libm_hole.a68 allocator.a68 allocator_parts.a68 allocator_self.a68 allocator_archive.a68 libm_alone.a68 libm_dependency.a68 libm_dependency_back.a68 libm_dependency_dir.a68 own_environ.a68 no_deep.a68 environment.a68 rp_dir_first.a68 needs_before.a68 needs_after.a68 needs_alone.a68 ctor_uncalled.a68 ctor_order.a68 companions.a68 missing_two.a68 unresolved_never.a68 unresolved_object.a68 unresolved_ctor.a68 indirect.a68 wrap_both.a68 found_module.a68 relative.a68 dash_l.a68 runtime_hole.a68 dup_first.a68 dup_second.a68 user_prefixed.a68 tls_object.a68 script.a68 archive.a68 no_cc.a68 marked.a68 nonshared.a68 indirect_versioned.a68 blank_needs.a68 idir.a68 program_symbols.a68 pie_member.a68 dep_beside.a68 dep_named.a68 hidden_member.a68 versions.a68 member_need.a68 script_object.a68 module_named.a68 empty_L.a68 long_L.a68 copies.a68 engine_export.a68 indirect_two.a68 hidden_shadow.a68 hidden_shadow_after.a68 preloaded.a68 table_names.a68 needs_runtime.a68 pie_data.a68 pie_tls.a68 member_dso.a68 object_of_library.a68 child_fds.a68 preloaded_export.a68 libc_shadow.a68 hidden_object.a68 env_aliases.a68 global_scope.a68 rp_elsewhere.a68 rp_origin_two.a68 rp_other_copy.a68 rp_second_dir.a68 rp_outside.a68 rp_two_deps.a68 rp_missing.a68)
FFI_FLAGS := --standard rt/prelude/standard.a68 -L $(RT)
# (X215c, the second review's F11) a million durable trampolines in a loop, natively and through C, and the resident memory
# of the native one bounded (35 MB measured: the stubs are never given out again, two pages for every 256)
X215_MANY := tests/ffi/callbacks_durable_many.a68
# (X215) the tests of the first review of X215a and X215b (build/validation/x215/review/REPORT.md): on every engine, on the
# compiled engines (a constituent halted inside a callback; a constituent's fin held), at two, four and 128 workers (a future
# beside the call), on the reference engines (what they cannot hold: their documented F-implementation)
# (X271) what a program makes of a name C gave a callback, bytes that are no value among it, in a callback for the call, durable and for
# a thread of C's; two names of one storage, structures too; two calls that are out at once with one storage; truth values in storage that
# nothing can write; what is left of a NaN's bits (on the compiled engines all of them): on every engine
X215_R1_ALL := tests/ffi/callbacks_standard.a68 tests/ffi/callbacks_posix_exit.a68 tests/ffi/callbacks_regs.a68 tests/ffi/callbacks_regs_stack.a68 tests/ffi/callbacks_alias.a68 tests/ffi/callbacks_other_task.a68 tests/ffi/callbacks_quarantine.a68 tests/ffi/callbacks_truths.a68 tests/ffi/callbacks_fin.a68 tests/ffi/callbacks_stop_revoke.a68 tests/ffi/callbacks_pending_units.a68 tests/ffi/callbacks_name_kept.a68 tests/ffi/callbacks_name_own.a68 tests/ffi/callbacks_name_rowed.a68 tests/ffi/callbacks_name_element.a68 tests/ffi/callbacks_name_field.a68 tests/ffi/callbacks_names_bytes.a68 tests/ffi/callbacks_names_served.a68 tests/ffi/callbacks_names_one.a68 tests/ffi/calls_out_share.a68 tests/ffi/nan_kept.a68 tests/ffi/truths_constants.a68 tests/ffi/truths_anywhere.a68 tests/ffi/callbacks_names_write.a68 tests/ffi/callbacks_served_environs.a68 tests/ffi/fail_served_made.a68
X215_R1_COMPILED := tests/ffi/callbacks_stale_fiber.a68 tests/ffi/callbacks_other_fiber.a68 tests/ffi/callbacks_par_fin.a68 tests/ffi/nan_bits.a68 tests/ffi/truths_constants_waits.a68 tests/ffi/truths_loose.a68
X215_R1_WORKERS := tests/ffi/callbacks_other_worker.a68 tests/ffi/callbacks_cancel_values.a68
X215_R1_REF := tests/ffi/callbacks_par_fin_ref.a68
# (X215, the second review of X215c and X215d) the call on its way, the request that holds its record, the turns of served
# callbacks, the order of what they write: every engine; the served callback halted at a DOWN on the compiled engines, its
# documented failure on the reference engines; the cost of a request that waits while tasks run, at one worker
X215_R2_ALL := tests/ffi/callbacks_own.a68 tests/ffi/lend_own_large.a68 tests/ffi/callbacks_files.a68 tests/ffi/callbacks_let_go.a68 tests/ffi/fail_let_go_deadlock.a68 tests/ffi/callbacks_write.a68 tests/ffi/callbacks_on_its_way.a68 tests/ffi/callbacks_on_its_way_call.a68 tests/ffi/callbacks_retire_queued.a68 tests/ffi/callbacks_served_turns.a68 tests/ffi/callbacks_served_blocking.a68 tests/ffi/callbacks_order_out.a68
X215_R2_COMPILED := tests/ffi/callbacks_home.a68 tests/ffi/fail_let_go_halted.a68 tests/ffi/callbacks_served_down.a68 tests/ffi/callbacks_read_wait.a68
X215_R2_REF := tests/ffi/callbacks_served_down_ref.a68 tests/ffi/callbacks_nest_ref.a68
# (X297) callbacks of other threads beside parallel clauses: what a poll takes up, what a jump, a jump to fin and a stop wait for: the compiled engines
X297_COMPILED := tests/ffi/callbacks_leave_halted.a68 tests/ffi/callbacks_trees_down.a68 tests/ffi/callbacks_leave_join.a68 tests/ffi/callbacks_leave_fin.a68 tests/ffi/callbacks_fin_inner.a68 tests/ffi/callbacks_fin_clause.a68 tests/ffi/callbacks_left_kept_inside.a68 tests/ffi/fail_callbacks_left_deadlock.a68 tests/ffi/callbacks_many_callers.a68 tests/ffi/callbacks_environ_return.a68 tests/ffi/callbacks_environ_block.a68 tests/ffi/callbacks_environ_jump.a68 tests/ffi/callbacks_environ_call.a68 tests/ffi/callbacks_environ_early.a68 tests/ffi/callbacks_environ_lives.a68 tests/ffi/fail_callbacks_no_room.a68 tests/ffi/callbacks_returned_served.a68 tests/ffi/callbacks_returned_inside.a68 tests/ffi/callbacks_returned_goes_on.a68 tests/ffi/callbacks_returned_under_way.a68 tests/ffi/callbacks_out_home.a68 tests/ffi/callbacks_out_asked.a68 tests/ffi/callbacks_fin_module_halts.a68 tests/ffi/callbacks_fin_polls.a68 tests/ffi/callbacks_fin_polls_clause.a68 tests/ffi/callbacks_fin_inside.a68 tests/ffi/callbacks_left_storage.a68 tests/ffi/fail_fin_jump_clause.a68 tests/ffi/fork_gone_thread.a68 tests/ffi/fork_own_workers.a68 tests/ffi/callbacks_stand_home.a68 tests/ffi/callbacks_stand_thread.a68 tests/ffi/callbacks_stand_chain.a68 tests/ffi/callbacks_stand_inside.a68 tests/ffi/callbacks_stand_clause_home.a68 tests/ffi/callbacks_stand_clause_thread.a68 tests/ffi/callbacks_stand_late.a68 tests/ffi/callbacks_stand_label.a68 tests/ffi/callbacks_stand_leaves.a68 tests/ffi/callbacks_stand_outcome.a68 tests/ffi/callbacks_stand_place.a68 tests/ffi/callbacks_stand_place_released.a68
# every engine, and what the reference engine refuses
X297_REF := tests/ffi/callbacks_trees_down_ref.a68 tests/ffi/callbacks_fin_clause_ref.a68 tests/ffi/callbacks_many_callers.a68
X297_ALL := tests/ffi/callbacks_leave.a68 tests/ffi/callbacks_trees.a68 tests/ffi/callbacks_left_kept.a68 tests/ffi/callbacks_stand_left.a68 tests/ffi/callbacks_stop_inside.a68 tests/ffi/callbacks_stop_served.a68 tests/ffi/callbacks_stop_served_call.a68 tests/ffi/callbacks_stop_blocking.a68 tests/ffi/callbacks_order_file.a68 tests/ffi/callbacks_fin_file.a68 tests/ffi/callbacks_fin_later.a68 tests/ffi/callbacks_fin_waits.a68 tests/ffi/callbacks_fin_served.a68 tests/ffi/callbacks_returned_jump.a68 tests/ffi/callbacks_returned_outcome.a68 tests/ffi/callbacks_returned_fin.a68 tests/ffi/callbacks_returned_sibling.a68 tests/ffi/callbacks_returned_thread.a68 tests/ffi/callbacks_out_nested.a68 tests/ffi/callbacks_fin_calls.a68 tests/ffi/callbacks_fin_user_call.a68 tests/ffi/callbacks_fin_callback_call.a68 tests/ffi/callbacks_fin_module.a68 tests/ffi/callbacks_fin_packet.a68 tests/ffi/callbacks_fin_names.a68 tests/ffi/callbacks_fin_names_gone.a68 tests/ffi/callbacks_fin_module_again.a68 tests/ffi/callbacks_fin_second.a68 tests/ffi/callbacks_fin_once.a68 tests/ffi/fail_fin_deadlock.a68 tests/ffi/callbacks_fin_around.a68 tests/ffi/fail_fin_around.a68 tests/ffi/callbacks_fin_structure.a68 tests/ffi/callbacks_fin_recursion.a68 tests/ffi/callbacks_fin_asked.a68 tests/ffi/fail_fin_module.a68 tests/ffi/callbacks_fin_held.a68 tests/ffi/fail_fin_jump.a68 tests/ffi/fail_fin_jump_thread.a68 tests/ffi/fork_gone.a68 tests/ffi/callbacks_stop_served_revoke.a68 tests/ffi/callbacks_stop_served_book.a68 tests/ffi/callbacks_stale_call.a68 tests/ffi/callbacks_pending_durable.a68 tests/ffi/fork_calls_out.a68 tests/ffi/fork_blocking.a68 tests/ffi/fork_in_blocking.a68 tests/ffi/fork_in_callback.a68
X297_WORKERS := tests/ffi/callbacks_home_join.a68 tests/ffi/callbacks_left_join.a68 tests/ffi/callbacks_stand_loop.a68 tests/ffi/callbacks_fin_join.a68
check-ffi: runtime $(S0)/pa68run $(S0)/pa68i $(FFI_LIBS)
> $(CC) $(PA68_CFLAGS) tests/native/ffi_test.c $(RT)/pa68ffi.o -lm -ldl -lpthread -rdynamic -o $(RT)/ffi_test && $(RT)/ffi_test $(S0)/pa68link $(RT)/libpa68ffireserved.so
# (X267) faults inside C functions, the program tests/ffi/faults/faults.a68: E-RT-2 with the call's place behind the program's output, and the end by the
# signal, from every place a call can stand in, on every engine, with and without the optimiser, at one worker, four and 128;
# what is nobody's C function; both sessions; a hole in a module compiled for itself; the stores around the calls in the objects
> python3 tests/tools/faults-check.py --jobs 20 --lib $(RT) --flags "-L $(RT)" --compile nc=$(S0)/pa68nc --compile cc=$(S0)/pa68cc \
>   --engine run=$(S0)/pa68run --engine runi=$(S0)/pa68i --engine jit=$(S0)/pa68jrun --session "session=$(S0)/pa68i" --session "session-native=$(S0)/pa68i --native" \
>   --apart $(S0)/pa68nc --apart $(S0)/pa68cc --stores $(S0)/pa68nc --stores $(S0)/pa68cc
# (X267) C's errno read behind a call: the programs of tests/ffi/errno on every engine, plain and with functions of the C library that change
# errno where they succeed (tests/native/scribble.c); rows on a simulated device; the input behind the call's in both sessions
> $(CC) -std=gnu11 -O1 $(PA68_ARCH) -shared -fPIC tests/native/scribble.c -ldl -o $(RT)/libscribble.so
> python3 tests/tools/errno-check.py --lib $(RT) --scribble $(RT)/libscribble.so --flags "-L $(RT)" --compile nc=$(S0)/pa68nc --compile cc=$(S0)/pa68cc \
>   --engine run=$(S0)/pa68run --engine runi=$(S0)/pa68i --engine jit=$(S0)/pa68jrun --session "session=$(S0)/pa68i" --session "session-native=$(S0)/pa68i --native" \
>   --records tests/vec/records --devices $(S0)/pa68devices
# (X86) rows without elements whose bounds lie far apart, lent to C functions: the count is none; and rows that end at the largest
# integer, lent by their names: the truth values are made 0 or 1 again by a count (flat.a68, ends.a68: the bounds at the ends
# of 32 bits, on every engine; flat_far.a68, ends_far.a68: at the ends of the integers, on the compiled engines)
> for e in pa68run pa68i pa68crun pa68nrun pa68jrun; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/flat.a68 tests/ffi/ends.a68 --jobs 2 --timeout 600 || exit 1; done
> for e in pa68crun pa68nrun pa68jrun; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/flat_far.a68 tests/ffi/ends_far.a68 --jobs 2 --timeout 600 || exit 1; done
> for e in pa68crun pa68nrun; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) --opt" --own tests/ffi/flat.a68 tests/ffi/flat_far.a68 tests/ffi/ends.a68 tests/ffi/ends_far.a68 --jobs 2 --timeout 600 || exit 1; done
> for e in pa68run pa68i; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/library.a68 tests/ffi/borrowed.a68 tests/ffi/unwritten.a68 tests/ffi/structs.a68 tests/ffi/objects.a68 tests/ffi/constants.a68 tests/ffi/shared.a68 tests/ffi/deep.a68 tests/ffi/pure.a68 tests/ffi/padding.a68 tests/ffi/padding_rows.a68 tests/ffi/padding_owner.a68 tests/ffi/written.a68 tests/ffi/written_blocking.a68 tests/ffi/written_blocking_args.a68 tests/ffi/object_padding.a68 tests/ffi/values_kept.a68 tests/ffi/truths_row.a68 tests/ffi/callbacks.a68 tests/ffi/callbacks_pending.a68 tests/ffi/callbacks_kept.a68 tests/ffi/callbacks_task.a68 tests/ffi/callbacks_more.a68 tests/ffi/callbacks_scope.a68 tests/ffi/callbacks_stop.a68 tests/ffi/callbacks_failure.a68 tests/ffi/callbacks_failure_task.a68 tests/ffi/callbacks_par.a68 tests/ffi/callbacks_par_stop.a68 tests/ffi/callbacks_par_fail.a68 tests/ffi/callbacks_durable.a68 tests/ffi/callbacks_durable_ended.a68 tests/ffi/callbacks_durable_twice.a68 tests/ffi/callbacks_durable_called.a68 tests/ffi/callbacks_durable_task.a68 tests/ffi/callbacks_durable_bogus.a68 tests/ffi/callbacks_durable_self.a68 tests/ffi/callbacks_stale_release.a68 tests/ffi/callbacks_durable_many_ref.a68 tests/ffi/fail_fin_durable.a68 tests/ffi/fail_fin_in_callback.a68 tests/ffi/fail_par_jump_callback.a68 --jobs 3 --timeout 600 || exit 1; done
> for e in pa68crun pa68nrun pa68jrun; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/library.a68 tests/ffi/borrowed.a68 tests/ffi/unwritten.a68 tests/ffi/structs.a68 tests/ffi/objects.a68 tests/ffi/constants.a68 tests/ffi/shared.a68 tests/ffi/deep.a68 tests/ffi/pure.a68 tests/ffi/extended.a68 tests/ffi/padding.a68 tests/ffi/padding_union.a68 tests/ffi/padding_rows.a68 tests/ffi/padding_owner.a68 tests/ffi/written.a68 tests/ffi/written_blocking.a68 tests/ffi/written_blocking_args.a68 tests/ffi/object_padding.a68 tests/ffi/values_kept.a68 tests/ffi/truths_row.a68 tests/ffi/callbacks.a68 tests/ffi/callbacks_pending.a68 tests/ffi/callbacks_kept.a68 tests/ffi/callbacks_task.a68 tests/ffi/callbacks_more.a68 tests/ffi/callbacks_scope.a68 tests/ffi/callbacks_stop.a68 tests/ffi/callbacks_failure.a68 tests/ffi/callbacks_failure_task.a68 tests/ffi/callbacks_par.a68 tests/ffi/callbacks_par_stop.a68 tests/ffi/callbacks_par_fail.a68 tests/ffi/callbacks_durable.a68 tests/ffi/callbacks_durable_ended.a68 tests/ffi/callbacks_durable_twice.a68 tests/ffi/callbacks_durable_called.a68 tests/ffi/callbacks_durable_task.a68 tests/ffi/callbacks_durable_bogus.a68 tests/ffi/callbacks_durable_self.a68 tests/ffi/callbacks_stale_release.a68 tests/ffi/callbacks_durable_many_ref.a68 tests/ffi/fail_fin_durable.a68 tests/ffi/fail_fin_in_callback.a68 tests/ffi/fail_par_jump_callback.a68 --jobs 4 --timeout 600 || exit 1; done
> for e in pa68crun pa68nrun; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) --opt" --own tests/ffi/library.a68 tests/ffi/borrowed.a68 tests/ffi/unwritten.a68 tests/ffi/structs.a68 tests/ffi/objects.a68 tests/ffi/constants.a68 tests/ffi/shared.a68 tests/ffi/deep.a68 tests/ffi/pure.a68 tests/ffi/extended.a68 tests/ffi/padding.a68 tests/ffi/padding_union.a68 tests/ffi/padding_rows.a68 tests/ffi/padding_owner.a68 tests/ffi/written.a68 tests/ffi/written_blocking.a68 tests/ffi/written_blocking_args.a68 tests/ffi/object_padding.a68 tests/ffi/values_kept.a68 tests/ffi/truths_row.a68 tests/ffi/callbacks.a68 tests/ffi/callbacks_pending.a68 tests/ffi/callbacks_kept.a68 tests/ffi/callbacks_task.a68 tests/ffi/callbacks_more.a68 tests/ffi/callbacks_scope.a68 tests/ffi/callbacks_stop.a68 tests/ffi/callbacks_failure.a68 tests/ffi/callbacks_failure_task.a68 tests/ffi/callbacks_par.a68 tests/ffi/callbacks_par_stop.a68 tests/ffi/callbacks_par_fail.a68 tests/ffi/callbacks_durable.a68 tests/ffi/callbacks_durable_ended.a68 tests/ffi/callbacks_durable_twice.a68 tests/ffi/callbacks_durable_called.a68 tests/ffi/callbacks_durable_task.a68 tests/ffi/callbacks_durable_bogus.a68 tests/ffi/callbacks_durable_self.a68 tests/ffi/callbacks_stale_release.a68 tests/ffi/callbacks_durable_many_ref.a68 tests/ffi/fail_fin_durable.a68 tests/ffi/fail_fin_in_callback.a68 tests/ffi/fail_par_jump_callback.a68 --jobs 4 --timeout 600 || exit 1; done
# (X153, D83) a function marked BLOCKING given row values: their copies are made before the bracket and given back behind it,
# under the collector's stress mode at one worker and four, with and without the optimiser; and the call that lends the whole
# row behind the name of an element, decided by the lowering's mark, on the reference engines with and without the optimiser
# (what that test prints of the other calls is the reference engine's: a compiled program hands the element's place in the row)
> for w in 1 4; do for o in "" "--opt"; do PA68_GC=stress PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus \
>   --flags "$(FFI_FLAGS) $$o" --own tests/ffi/written_blocking.a68 tests/ffi/written_blocking_args.a68 --jobs 2 --timeout 600 || exit 1; done; done
> for o in "" "--opt"; do python3 tests/tools/run-check.py --engine $(S0)/pa68run --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) $$o" --own tests/ffi/lend_reference.a68 tests/ffi/callbacks_names_one.a68 tests/ffi/calls_out_share.a68 --jobs 3 --timeout 600 || exit 1; done
# (X215) routines given to C functions (for the call, and durable: X215c) under the collector's stress mode at one worker and four,
# with and without the optimiser (what a collection frees is poisoned: a durable routine whose frozen environment only its
# trampoline holds reads poison where the collector does not mark the trampolines' routines),
# and one given to a function marked BLOCKING that the main thread calls in place while the pool's threads run (the thread
# rejoins the count for the callback); a task inside a routine that a pure C function calls back, whose sibling fails meanwhile:
# it is not cancelled before the call returns (two workers or more: the units meet through flags); jumps out of callbacks with
# large local rows, many times over, which the data stack holds only where every landing gives back what the callback took; the stubs and the reference
# engine's generic entry against what they promise, from C;
# and what a callback costs (tests/tools/cbcost-check.py)
> for w in 1 4; do for o in "" "--opt"; do PA68_GC=stress,poison PA68_WORKERS=$$w PA68_MEASURE_NS=0 PA68_CHUNK_NS=0 python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus \
>   --flags "$(FFI_FLAGS) $$o" --own tests/ffi/callbacks.a68 tests/ffi/callbacks_pending.a68 tests/ffi/callbacks_task.a68 tests/ffi/callbacks_blocking.a68 tests/ffi/callbacks_durable.a68 --jobs 2 --timeout 600 || exit 1; done; done
> for e in pa68run pa68i pa68crun pa68nrun pa68jrun; do \
>   PA68_WORKERS=4 PA68_MEASURE_NS=0 PA68_CHUNK_NS=0 python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/callbacks_blocking.a68 --jobs 1 --timeout 600 || exit 1; done
> for e in pa68crun pa68nrun; do for o in "" "--opt"; do \
>   PA68_WORKERS=4 python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) $$o" --own tests/ffi/callbacks_cancel.a68 tests/ffi/callbacks_jumps.a68 --jobs 2 --timeout 600 || exit 1; done; done
> python3 tests/tools/run-check.py --engine $(S0)/pa68jrun --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/callbacks_jumps.a68 --jobs 1 --timeout 600
> $(CC) $(PA68_CFLAGS) tests/native/cb_test.c $(RT)/pa68ffi.o -lm -ldl -lpthread -rdynamic -o $(RT)/cb_test && $(RT)/cb_test
# (X215d) callbacks that C calls on threads of its own, which the main thread serves; callbacks that come home from a helper; a
# constituent inside a callback that a sibling's jump ends: on the compiled engines at one worker, four and 128, with and without
# the optimiser, and under the stress mode with what a collection frees poisoned (a held outcome while a future collects and
# the C function works deep where the callback's frames were: the chain of frames given back at the landing)
> for e in pa68crun pa68nrun pa68jrun; do for w in 1 4 128; do \
>   PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/callbacks_threads.a68 tests/ffi/callbacks_threads_held.a68 tests/ffi/callbacks_threads_par.a68 tests/ffi/callbacks_ticker.a68 tests/ffi/callbacks_threads_release.a68 tests/ffi/callbacks_threads_release_ended.a68 tests/ffi/callbacks_served_fail.a68 tests/ffi/callbacks_served_jump.a68 tests/ffi/fail_served_par_jump.a68 --jobs 4 --timeout 600 || exit 1; done; done
> for e in pa68crun pa68nrun; do PA68_GC=stress,poison PA68_WORKERS=4 python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) --opt" \
>   --own tests/ffi/callbacks_threads.a68 tests/ffi/callbacks_threads_par.a68 tests/ffi/callbacks_ticker.a68 tests/ffi/callbacks_threads_release.a68 tests/ffi/callbacks_threads_release_ended.a68 tests/ffi/callbacks_threads_deep.a68 --jobs 2 --timeout 600 || exit 1; done
> for e in pa68run pa68i; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/callbacks_threads.a68 tests/ffi/callbacks_threads_held.a68 tests/ffi/callbacks_ticker.a68 tests/ffi/callbacks_threads_release.a68 tests/ffi/callbacks_threads_release_ended.a68 tests/ffi/callbacks_served_fail.a68 tests/ffi/callbacks_served_jump.a68 tests/ffi/fail_served_par_jump.a68 --jobs 4 --timeout 600 || exit 1; done
> python3 tests/tools/cbcost-check.py --nc "$(S0)/pa68nc --standard rt/prelude/standard.a68" --cc "$(S0)/pa68cc --standard rt/prelude/standard.a68" --lib $(RT)
> for e in pa68run pa68i pa68crun pa68nrun pa68jrun; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_R1_ALL) --jobs 4 --timeout 600 || exit 1; done
> for e in pa68crun pa68nrun; do for o in "" "--opt"; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) $$o" --own $(X215_R1_ALL) $(X215_R1_COMPILED) --jobs 4 --timeout 600 || exit 1; done; done
> python3 tests/tools/run-check.py --engine $(S0)/pa68jrun --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_R1_COMPILED) --jobs 2 --timeout 600
> for e in pa68run pa68i; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_R1_REF) --jobs 1 --timeout 600 || exit 1; done
> for e in pa68nrun pa68crun pa68jrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_MANY) --jobs 1 --timeout 600 || exit 1; done
> mkdir -p $(O)/durable_many && $(S0)/pa68nc $(FFI_FLAGS) -o $(O)/durable_many/prog tests/ffi/callbacks_durable_many.a68 && LD_LIBRARY_PATH=$(RT) python3 -W ignore tests/tools/cost.py --measure $(O)/durable_many/kb $(O)/durable_many/prog > $(O)/durable_many/out && cmp -s $(O)/durable_many/out tests/ffi/callbacks_durable_many.out && awk '{ if ($$1 > 65536) { print "DURABLE STUBS: " $$1 " KB resident for a million durable trampolines, at most 65536"; exit 1 } }' $(O)/durable_many/kb
> for e in pa68run pa68i pa68nrun pa68crun pa68jrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_R2_ALL) --jobs 4 --timeout 600 || exit 1; done
> for e in pa68nrun pa68crun; do for o in "" "--opt"; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) $$o" --own $(X215_R2_ALL) $(X215_R2_COMPILED) --jobs 4 --timeout 600 || exit 1; done; done
> python3 tests/tools/run-check.py --engine $(S0)/pa68jrun --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_R2_COMPILED) --jobs 2 --timeout 600
> for e in pa68run pa68i; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_R2_REF) --jobs 1 --timeout 600 || exit 1; done
> for w in 4 128; do PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_R2_ALL) $(X215_R2_COMPILED) --jobs 2 --timeout 600 || exit 1; done
> for e in pa68run pa68i; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X297_ALL) $(X297_REF) --jobs 4 --timeout 300 || exit 1; done
# (X297) at one worker, four and 64; with the optimiser; and natively under the stress mode with what a collection frees poisoned
> for e in pa68nrun pa68crun pa68jrun; do for w in 1 4 64; do PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X297_ALL) $(X297_COMPILED) --jobs 4 --timeout 300 || exit 1; done; done
> for e in pa68nrun pa68crun pa68jrun; do for w in 4 64; do PA68_TASK_STACK=256K PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X297_WORKERS) --jobs 1 --timeout 300 || exit 1; done; done
> for e in pa68nrun pa68crun; do PA68_WORKERS=4 python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) --opt" --own $(X297_ALL) $(X297_COMPILED) --jobs 4 --timeout 300 || exit 1; done
> for w in 1 4; do e=pa68nrun; PA68_GC=stress,poison PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) --opt" --own $(X297_ALL) $(X297_COMPILED) --jobs 4 --timeout 300 || exit 1; done
> PA68_WORKERS=1 python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "$(FFI_FLAGS)" --max-collections 0 tests/ffi/callbacks_task_wait.a68
# (X229) threads of a C library that call allocating routines back and end, beside workers that allocate: such a thread runs
# no PA/68 code, so it takes no cache of the collector and leaves none behind; on the compiled engines at one worker, four and
# 128, under the stress mode with what is freed poisoned, and natively the collector's count of caches
> for e in pa68crun pa68nrun pa68jrun; do for w in 1 4 128; do \
>   PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/callbacks_threads_end.a68 --jobs 1 --timeout 600 || exit 1; done; done
> PA68_GC=stress,poison PA68_WORKERS=4 python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/callbacks_threads_end.a68 --jobs 1 --timeout 600
> for w in 4 128; do PA68_WORKERS=$$w python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "$(FFI_FLAGS)" --thread-caches $$(($$w + 1)) tests/ffi/callbacks_threads_end.a68 || exit 1; done
# (X294) calls of a library's threads that all wait for their tasks, while a collection waits for the main thread, which serves them
> for e in pa68nrun pa68crun pa68jrun; do for w in 1 4 64; do \
>   PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/callbacks_collect.a68 --jobs 1 --timeout 300 || exit 1; done; done
# (X293) a durable callback that is released: rows are lent to loops again, not copied
> for o in "" "--opt"; do python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "$$o $(FFI_FLAGS)" --max-total-kib 4000 tests/ffi/callbacks_released.a68 || exit 1; done
> for o in "" "--opt"; do python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "$$o $(FFI_FLAGS)" --max-total-kib 8000 tests/ffi/callbacks_own.a68 || exit 1; done
# (X229) and a thread of the library's own that allocates from the program's collector by naming its entry: a program compiled
# natively, through C or run by the reference engine exports no entry of the collector to its libraries (-1); the interactive
# engine does, and the collector refuses the thread there (status 70)
> for e in pa68run pa68crun pa68nrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/thread_allocates.a68 --jobs 1 --timeout 600 || exit 1; done
> PA68_WORKERS=4 python3 tests/tools/run-check.py --engine $(S0)/pa68jrun --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/thread_allocates_jit.a68 --jobs 1 --timeout 600
> for e in pa68crun pa68nrun; do for w in 2 4 128; do \
>   PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_R1_WORKERS) --jobs 2 --timeout 600 || exit 1; done; done
> PA68_WORKERS=4 python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) --opt" --own $(X215_R1_WORKERS) --jobs 2 --timeout 600
# (X153; D72 as the owner decided it) an assignation to an object of C's by its identifier leaves zeros in its bytes that are no
# value: on the reference engine with --opt too, and natively under the stress mode
> python3 tests/tools/run-check.py --engine $(S0)/pa68run --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) --opt" --own tests/ffi/object_padding.a68 tests/ffi/values_kept.a68 tests/ffi/truths_row.a68 --jobs 1 --timeout 600
> for o in "" "--opt"; do PA68_GC=stress python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS) $$o" --own tests/ffi/object_padding.a68 tests/ffi/values_kept.a68 tests/ffi/truths_row.a68 --jobs 1 --timeout 600 || exit 1; done
# and in a session, interpreted and compiled: the object declared by one input, assigned by a later one (tests/ffi/sessions)
> for n in "" "--native"; do python3 tests/tools/repl-check.py --jobs 6 --tool $(S0)/pa68i --flags "$(FFI_FLAGS) --gnu $$n" tests/ffi/sessions || exit 1; done
> python3 tests/tools/run-check.py --engine $(S0)/pa68i --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/lend_reference.a68 --jobs 1 --timeout 600
# (X100) the bytes of a C function's arguments that are no value are zeros for it: what the emitted texts write for that, and
# that they write nothing for a call without such bytes (tests/tools/cpad-check.py reads the native and the C text)
> python3 tests/tools/cpad-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68 --gnu" tests/ffi/padtext.a68
# the row behind the name of one of its elements (C's array through its first element): the pass over the whole row before the
# call in the texts; counted and bounded, with its way out (a name through an identity is one element), on the two compilers; no
# place of an element in the frame of such a call (read from the native text, and a recursion under a shell's stack limit);
# and whose the storage is asked without a lock: the locked instructions of a call with a name of the heap
> python3 tests/tools/cpad-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68 --gnu" --rows tests/ffi/padtext_rows.a68
> LD_LIBRARY_PATH=$(RT) python3 tests/tools/rowpass-check.py --compile "$(S0)/pa68nc --standard rt/prelude/standard.a68 --gnu -L $(RT)" \
>   --compile "$(S0)/pa68nc --opt --standard rt/prelude/standard.a68 --gnu -L $(RT)" --compile "$(S0)/pa68cc --standard rt/prelude/standard.a68 --gnu -L $(RT)" \
>   --text "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --gnu"
# (X235) the libraries of link pragmats and the C symbols of holes: every engine gives one outcome and one line (the tool's
# name masked), at 1 and 4 workers, the reference and the compiled engines with the optimiser too
> python3 tests/tools/libs-check.py --build $(S0) --flags "$(FFI_FLAGS)" --workers 1,4 --jobs 20 $(LIBS_TESTS)
# (X256) and what those libraries can see of the engines, of the runtime and of a linked program, from the symbol tables
> python3 tests/tools/exports-check.py --names rt/c/pa68ffinames.h --engine $(S0)/pa68run --host $(S0)/pa68i --runtime $(RT)/libpa68rt.a --runtime $(RT)/libpa68sys.a \
>   $(foreach c,pa68nc pa68cc,--compile "$(S0)/$(c) $(FFI_FLAGS)" --compile "$(S0)/$(c) --opt $(FFI_FLAGS)") --program tests/ffi/libs/own_calls.a68
> python3 tests/tools/ffi-check.py --build $(S0) --flags "$(FFI_FLAGS)" --character tests/ffi/badchar.a68
> python3 tests/tools/ffi-check.py --build $(S0) --flags "$(FFI_FLAGS)" --character tests/ffi/badchar_struct.a68
> python3 tests/tools/ffi-check.py --build $(S0) --flags "$(FFI_FLAGS)" --character tests/ffi/badchar_object.a68
> python3 tests/tools/ffi-check.py --build $(S0) --flags "$(FFI_FLAGS)" --reference-fails "two modes" tests/ffi/twomodes.a68
> python3 tests/tools/ffi-gen.py --build $(S0) --seed 1 --count 24 --jobs 24
# (X171c) REAL homes across the calls of a C function compiled at the build's level that leaves all ones in every vector register
# it may take (%xmm16 to %xmm31 where the processor has AVX-512): natively at the baseline, at x86-64-v3 and at the build's
# level, with and without the optimiser, against the reference engine; and that the program has homes there
> python3 tests/tools/run-check.py --engine $(S0)/pa68run --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/homes.a68 --jobs 1 --timeout 600
> for c in x86-64 x86-64-v3 generic; do for o in "" "--opt"; do python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus \
>   --flags "$(FFI_FLAGS) --cpu=$$c $$o" --own tests/ffi/homes.a68 --jobs 1 --timeout 600 || exit 1; done; done
> for c in x86-64 x86-64-v3 generic; do python3 tests/tools/homes-check.py --expect tests/ffi/homes.homes \
>   --compiler "$(S0)/pa68c --native $(FFI_FLAGS) --cpu=$$c --opt" tests/ffi/homes.a68 || exit 1; done
# (X171, the review of X171a) a packed loop in one constituent while the other's group fails: the pool holds the collector's
# flag up for the cancellation, and the packed loop's poll calls the collector at most once a turn, so it ends within its
# time (a poll that called it at every look took the twenty seconds of the other member's limit), at 4 and 128 workers
> for w in 4 128; do for o in "" "--opt"; do PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus \
>   --flags "$(FFI_FLAGS) $$o" --own tests/ffi/fail_maps_stall.a68 --jobs 1 --timeout 10 || exit 1; done; done
# generated calls of C functions (tests/tools/ffi-gen.py, V4): for every seed a C library of functions with random signatures, a
# program that calls them and a C program that makes the same calls, whose output every engine must print; a
# disagreement is kept under $(FUZZ_OUT)/ffi. check-ffi runs 24 seeds, a validation 60, `make fuzz-ffi SEED=n COUNT=n` any
fuzz-ffi: runtime $(S0)/pa68run $(S0)/pa68i $(S0)/pa68jrun
> mkdir -p $(FUZZ_OUT)/ffi
> python3 tests/tools/ffi-gen.py --build $(S0) --seed $(SEED) --count $(COUNT) --jobs 16 --out $(FUZZ_OUT)/ffi
# (X264) values of a mebibyte to two gibibytes: laid out as their sizes say, or refused by name (E-MODE-148); the programs hold a
# page or two of such a value, whatever its size
check-native-run: runtime $(S0)/pa68run $(S0)/pa68jrun $(S0)/pa68ir
> python3 tests/tools/sizes-check.py --tools $(S0) --jobs 8
> python3 tests/tools/names-check.py --engine "$(S0)/pa68run --standard rt/prelude/standard.a68" --engine "$(S0)/pa68crun --standard rt/prelude/standard.a68" \
>   --engine "$(S0)/pa68nrun --standard rt/prelude/standard.a68" --engine "$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" --engine "$(S0)/pa68jrun --standard rt/prelude/standard.a68" \
>   --session "$(S0)/pa68i --standard rt/prelude/standard.a68" --session "$(S0)/pa68i --native --standard rt/prelude/standard.a68"
> python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 --jobs 32 --timeout 300
check-native-corpus: runtime
> python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/c/corpus-allow.txt --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 --jobs 32 --timeout 300
# the debugging information of native programs (doc/native.md, S5): line table, frame entries, a gdb breakpoint by source line
# (X266) what gdb shows of a program compiled with -g: the value, or that there is none
DEBUG_FLAGS := --standard $(CURDIR)/rt/prelude/standard.a68 -I $(CURDIR)/rt/lib
fuzz-debug: runtime
> python3 tests/tools/debug-check.py --nc $(S0)/pa68nc --flags "$(DEBUG_FLAGS)" --jobs 16 --generate $(SEED) $(COUNT) --keep $(FUZZ_OUT)/debug
> python3 tests/tools/debug-check.py --nc $(S0)/pa68nc --flags "$(DEBUG_FLAGS)" --jobs 16 --opt --generate $(SEED) $(COUNT) --keep $(FUZZ_OUT)/debug
check-debug: runtime | $(O)/share/pa68/gdb/pa68-gdb.py
> python3 tests/tools/debug-check.py --nc $(S0)/pa68nc --cc $(S0)/pa68cc --flags "$(DEBUG_FLAGS)" --jobs 8 --missing 0 --generate 1 12 $(sort $(wildcard tests/debug/*.a68))
> python3 tests/tools/debug-check.py --nc $(S0)/pa68nc --flags "$(DEBUG_FLAGS)" --jobs 8 --opt --generate 1 12 $(sort $(wildcard tests/debug/*.a68))
> python3 tests/tools/debug-check.py --nc $(S0)/pa68nc --flags "$(DEBUG_FLAGS)" --jobs 8 --env PA68_WORKERS=4 --env PA68_GC=stress tests/debug/bodies.a68 tests/debug/blocks.a68 tests/debug/rows.a68 tests/debug/nested.a68 \
>   tests/debug/given.a68 tests/debug/outer.a68 tests/debug/reals.a68 tests/debug/united.a68
> python3 tests/tools/debug-check.py --nc $(S0)/pa68nc --flags "$(DEBUG_FLAGS)" --jobs 8 --env PA68_WORKERS=4 --package $(O)/share/pa68/gdb/pa68-gdb.py $(sort $(wildcard tests/debug/package/*.a68))
check-dwarf: runtime
> python3 tests/tools/dwarf-check.py --nc $(S0)/pa68nc --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --file tests/gc/closures.a68 --line 14 --symbol work
# the collector (plan/g_design.md): the memory tests of spec 10.6 natively with a collection after every allocation
# (PA68_GC=stress), then the churn program's peak heap against its bound (tests/tools/gc-check.py).  In the stress runs
# a collection fills what it frees and what it gives back to the system (PA68_GC=stress,poison, X97): a block handed
# out again without being cleared, and storage taken for given back that the system did not take, is a wrong result
# or a fault there (tests/gc/reused.a68: rows where rows of other sizes lay; tests/gc/locked.a68: rows where rows
# with pages lay that a C function had locked); tests/tools/heapcost-check.py bounds the page faults and the resident
# set of programs whose rows are hardly touched, whose tasks allocate, whose many workers allocate a little each, and
# the resident set where free storage lies in pieces (tests/native/pieces.c, linked with the system layer)
# the floating-point determinism suite (Foundation 10.9, plan/d_design.md D4): bitwise agreement of the engines on
# arithmetic, functions, conversions; the stage-0 reference engine computes LONG reals in binary64 and skips extended.a68
check-fp: runtime $(S0)/pa68run
> python3 tests/tools/run-check.py --engine $(S0)/pa68crun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/fp/*.a68 --jobs 8 --timeout 600
> python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/fp/*.a68 --jobs 8 --timeout 600
> for e in pa68crun pa68nrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/fp/union_long_bits.a68 --jobs 1 --timeout 600 || exit 1; done
> python3 tests/tools/run-check.py --engine $(S0)/pa68run --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/fp/binary64.a68 tests/fp/binary32.a68 tests/fp/conversions.a68 tests/fp/slowconsts.a68 tests/fp/worst_real.a68 --jobs 8 --timeout 600
> python3 tests/tools/nanrule-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68"
# (X303) powers and arctangents that lie in the middle between two values, or beside it, in every size, and what an exact power costs
> python3 tests/tools/middles-check.py --engine "native=$(S0)/pa68nrun --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --again 200 --seconds 5
> python3 tests/tools/middles-check.py --engine "C=$(S0)/pa68crun --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68"
> python3 tests/tools/middles-check.py --engine "interpreter=$(S0)/pa68run --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --formats 24,53
# (X306) how far the functions' own values lie from the true ones before they are rounded, against what the rounding test trusts, path by path; (X309) the rounding tests
# themselves on made pairs of words, and every shortcut at the head of a function at its border; check-math has it at length
> python3 tests/tools/mathbound-check.py --engine $(S0)/pa68nrun --count 50 --slow 2
# the extension libraries (doc/libraries.md) and the modules found by their names (X22, spec/modules.md 6): the library
# tests name no library file; tests/mod has modules beside a program, in a directory of -I and of PA68_LIB, a Markdown
# module, a missing one and a cycle; the three engines against shared goldens
MOD_TESTS := tests/mod/fail_before_module.a68 tests/mod/prelude_jump_par.a68 tests/mod/fail_hidden_mode.a68 tests/mod/fail_hidden_operator.a68 tests/mod/fail_hidden_priority.a68 tests/mod/fail_hidden_packet.a68 tests/mod/module_hides_mode.a68 tests/mod/fail_given_standard.a68 tests/mod/fail_standard_given.a68 tests/mod/fail_program_standard.a68 tests/mod/prog.a68 tests/mod/away.a68 tests/mod/missing.a68 tests/mod/cycle.a68 tests/mod/purity.a68 tests/mod/bodytext.a68 tests/mod/boundmode.a68 tests/mod/accessclause.a68 tests/mod/accessskip.a68 \
             tests/mod/visible.a68 tests/mod/hidden.a68 tests/mod/hidden_mode.a68 tests/mod/hidden_priority.a68 tests/mod/unaccessed.a68 tests/mod/revealed_twice.a68 tests/mod/public_access.a68 tests/mod/declared_twice.a68 tests/mod/hidden_standard.a68 tests/mod/hidden_standard_priority.a68 \
             tests/mod/body_values.a68 tests/mod/fail_body_variable.a68 tests/mod/fail_body_constant.a68 tests/mod/fail_body_routine.a68 tests/mod/fail_body_nested.a68 \
             tests/mod/invoked.a68 tests/mod/fin_ends.a68 tests/mod/stop_ends.a68 tests/mod/stop_revokes.a68 tests/mod/jump_out.a68 tests/mod/fail_invoked.a68 \
             tests/mod/stack_loop.a68 tests/mod/stack_modules.a68 tests/mod/stack_values.a68 tests/mod/stack_jump.a68 tests/mod/stack_fin.a68 tests/mod/fail_stack_yield.a68 tests/mod/stack_nest.a68 tests/mod/stack_mixed.a68 tests/mod/stack_bounds.a68 tests/mod/stack_bound_refused.a68 tests/mod/stack_bound_handed.a68 tests/mod/stack_bound_bodies.a68 tests/mod/stack_inner.a68 tests/mod/stack_bodies.a68 tests/mod/fail_stack_future.a68 tests/mod/stack_inside.a68 tests/mod/stack_labels.a68 tests/mod/stack_between.a68 tests/mod/fail_stack_between.a68 tests/mod/fail_stack_borrower.a68 \
            tests/mod/stack_imports.a68 tests/mod/stack_static_inside.a68 tests/mod/stack_program.a68 tests/mod/stack_par.a68 tests/mod/stack_par_fin.a68 tests/mod/stack_par_static.a68 tests/mod/stack_in_hand.a68 \
             tests/mod/invoke_refused.a68 tests/mod/invoke_behind.a68 tests/mod/static_scope.a68 tests/mod/fail_static_yield.a68 tests/mod/fail_static_assign.a68 tests/mod/fail_static_heap.a68 tests/mod/fail_static_vec.a68 tests/mod/text_scope.a68 tests/mod/text_scope_static.a68 tests/mod/fail_text_scope_newer.a68 tests/mod/text_scope_reach.a68 tests/mod/text_in_bodies.a68 tests/mod/text_plain_bound.a68 tests/mod/static_head.a68 tests/mod/static_head_own.a68 tests/mod/static_head_nested.a68 tests/mod/static_one_scope.a68 tests/mod/fail_stack_one_scope.a68 tests/mod/static_format.a68 tests/mod/invoke_behind_module.a68 tests/mod/invoked_inside.a68 tests/mod/invoke_in_module.a68 tests/mod/format_texts.a68 tests/mod/format_texts_stack.a68 tests/mod/stray_pragmat.a68 tests/mod/fin_later.a68 tests/mod/fin_in_pure.a68 tests/mod/standard_named.a68 \
             tests/mod/bookfin.a68 tests/mod/bookend.a68 tests/mod/known_module.a68 tests/mod/given_module.a68 \
             tests/mod/local_module.a68 tests/mod/local_recursion.a68 tests/mod/local_behind.a68 tests/mod/local_hides.a68 tests/mod/local_par.a68 tests/mod/local_inner.a68 \
             tests/mod/local_scope.a68 tests/mod/local_reveals.a68 tests/mod/local_in_packet.a68 tests/mod/fail_local_yield.a68 tests/mod/fail_local_leaves.a68 tests/mod/local_refused.a68 tests/mod/local_beside.a68 \
             tests/mod/local_enquiry.a68 tests/mod/local_postlude.a68 tests/mod/local_cycle.a68 tests/mod/local_within.a68 tests/mod/local_own_text.a68 tests/mod/local_unused.a68 tests/mod/local_reach.a68 tests/mod/local_clash.a68 tests/mod/local_plan.a68 tests/mod/jump_keeps.a68 \
             tests/mod/pub_module.a68 tests/mod/pub_module_head.a68 tests/mod/pub_module_static.a68 tests/mod/pub_module_stack.a68 tests/mod/pub_module_scope.a68 tests/mod/pub_module_hidden.a68 tests/mod/pub_module_modes.a68 tests/mod/pub_module_chain.a68 tests/mod/pub_module_found.a68 tests/mod/pub_module_levels.a68 tests/mod/pub_module_private_head.a68 tests/mod/pub_module_deep.a68 tests/mod/pub_module_clash.a68 tests/mod/pub_module_packet.a68 tests/mod/pub_module_pragmat.a68 tests/mod/pub_module_private.a68 tests/mod/pub_module_cycle.a68 tests/mod/fail_pub_module_leaves.a68 tests/mod/access_loop.a68 tests/mod/access_no_clause.a68 \
             tests/mod/fail_before_module_static.a68 tests/mod/before_module_publicized.a68 tests/mod/before_module_publicized_stack.a68
# (X165) the hints of an identifier or a mode indication that is not declared, from the index of a library of its own and
# from the installation's; the libraries the first two find are in subdirectories (tests/mod/ownlib, handmade, shadow)
MOD_TESTS += tests/mod/fail_hint_own.a68 tests/mod/fail_hint_shadowed.a68 tests/mod/hint_own_taken.a68
# (X171, the review of X171a) loops over a module's rows that read its variable once, which one row holds as well
MOD_TESTS += tests/mod/maps_rowed.a68
# (X252a) modules invoked by clauses of their own: what a newer one makes over an older one alone, over both, over two others;
# a module whose prelude has an access clause of its own
MOD_TESTS += tests/mod/scope_around.a68 tests/mod/scope_between.a68 tests/mod/fail_scope_between.a68 tests/mod/fail_scope_between_own.a68 tests/mod/fail_scope_between_format.a68 tests/mod/fail_scope_two_others.a68
MOD_TESTS += tests/mod/scope_two_others.a68 tests/mod/scope_two_orders.a68 tests/mod/fail_scope_two_orders.a68
MOD_TESTS += tests/mod/scope_three_others.a68 tests/mod/fail_scope_three_others.a68 tests/mod/scope_range_module.a68 tests/mod/scope_not_invoked.a68 tests/mod/fail_yield_over_another.a68 tests/mod/fail_scope_within.a68
# (X252c) yields judged in the enclosed clause of an access clause that declares nothing
MOD_TESTS += tests/mod/yield_in_access.a68 tests/mod/clause_yield_in_access.a68 tests/mod/fail_yield_in_access.a68
# (X171c) a module's variable its elaboration works on in a loop and a routine of the module reads later: no home
MOD_TESTS += tests/mod/homes_module.a68
# (X259b) variables declared without a value in a module's prelude, postlude and routines (tests/mod/meter.a68), with --opt
MOD_TESTS += tests/mod/afresh_module.a68
# (X186, the review of X186c) a mode of a packet's module on the stack, which its own text may apply early, applied
# behind the module's prelude
MOD_TESTS += tests/mod/before_bound_packet.a68
# (X202, X220f) a jump of a clause of a module's prelude that passes over no declaration: nothing is said (a label of the
# prelude's own series is refused since D123: E-MOD-6, below)
MOD_TESTS += tests/mod/skipped_none.a68
# (X283) W-hidden: a name of the library that hides one that a module of the program's publicizes, and none where the
# program has a file of the library module's name
MOD_TESTS += tests/mod/library_hides_module.a68 tests/mod/library_hides_shadow.a68
# (X201) DPAR FOR loops at the outermost level of modules on the stack (tests/mod/stackbodies.a68, invoked in a loop, and
# a module declared in a range): a bound in a body that applies the loop's control (it was exported: E-IR-7)
MOD_TESTS += tests/mod/stack_dpar_for.a68
# (X210) a module's stack is a requirement: the program that asks for less is told (W-stack), its largest is compared
MOD_TESTS += tests/mod/stack_below.a68 tests/mod/stack_largest.a68 tests/mod/stack_largest_inner.a68 tests/mod/stack_largest_range.a68
# (X208) an access clause that invokes a module through the head of the module it names, where the module's routine
# is a parameter of the invocation of the module whose text holds the clause (it was E-IR-7), and a routine with such a
# clause is of that invocation (fail_head_invoked_kept); where the module's declaration is of a packet laid out for the
# run nothing is handed on and nothing changes (static_kept, static_two, static_yield); packets head*, hs*, ht* beside
MOD_TESTS += tests/mod/head_invoked.a68 tests/mod/head_invoked_unused.a68 tests/mod/head_invoked_clauses.a68 tests/mod/head_invoked_places.a68 tests/mod/head_invoked_chain.a68 tests/mod/head_invoked_inside.a68 tests/mod/head_invoked_nest.a68 tests/mod/head_invoked_private.a68 tests/mod/head_invoked_static.a68 tests/mod/head_invoked_revealed.a68 tests/mod/head_invoked_plain.a68 tests/mod/fail_head_invoked_kept.a68 tests/mod/head_invoked_static_kept.a68 tests/mod/head_invoked_static_two.a68 tests/mod/fail_head_invoked_static_yield.a68
# (X218) a module that a module of a revelation publicizes takes the calls of its indication in that revelation's range,
# so a revelation further in may name other modules than its words suggest, and then reveals no clash (the legal shape
# of mod-gen's seed 3071, program 30), also where the call sees that module through a head with PUB; where nothing
# between takes the call, E-MOD-3
MOD_TESTS += tests/mod/pub_module_retaken.a68 tests/mod/pub_module_retaken_clash.a68 tests/mod/pub_module_retaken_heads.a68
# (X220a) a declaration, a label or a completer in a module's postlude (E-MOD-6, Lindsey and Boom 4.9.1.f), and a
# particular program given with --prelude (E-MOD-11; tests/mod/second_program.a68 is the one given)
MOD_TESTS += tests/mod/fail_postlude_series.a68 tests/mod/fail_given_program.a68 tests/mod/fail_standard_program.a68
# (X220b) D80 at an access clause in Lindsey and Boom's order (3.6.2.b): a call is tested where the search for the
# first uninvoked module takes it, behind the modules invoked before it and before those of its own module's head
MOD_TESTS += tests/mod/fail_access_order.a68 tests/mod/access_order_jump.a68 tests/mod/fail_access_order_head.a68 tests/mod/fail_access_order_first.a68
# (X220c) a revelation reveals into the range of its own clause, around which a mode of that clause or one the
# revelation reveals hides a module (E-MOD-19, the identification's), also where the clause is a parallel one
MOD_TESTS += tests/mod/fail_hidden_inside.a68 tests/mod/access_parallel_reveals.a68 tests/mod/fail_access_par_leak.a68 tests/mod/access_parallel_modules.a68 tests/mod/fail_revealed_hider.a68 tests/mod/revealed_not_hider.a68
# (X220d) what the enquiry of an ELIF, OUSE or |: part declares is seen by the tokens in the parts behind it
MOD_TESTS += tests/mod/enquiry_elif_module.a68 tests/mod/enquiry_elif_else_module.a68 tests/mod/enquiry_ouse_module.a68 tests/mod/enquiry_brief_module.a68 tests/mod/enquiry_module_alone.a68 tests/mod/enquiry_module_mode.a68 tests/mod/enquiry_module_values.a68 tests/mod/enquiry_module_hidden.a68 tests/mod/fail_enquiry_hider.a68
# (X220e) pragmats in the places the scans of the tokens read (tests/mod/pragmatic.a68 is a module they give and find)
# (X220f; D123, D124) a label or a completer directly in a module's prelude or postlude (E-SYN-54, Foundation 4.10), and
# those of the clauses and routine texts inside them, which are taken (tests/mod/jumper.a68 is a module the first finds),
# and a unit of the standard environment, which keeps its labels and says E-SYN-35 (tests/mod/jit_label_order.a68)
MOD_TESTS += tests/mod/fail_module_labels.a68 tests/mod/module_clause_labels.a68 tests/mod/fail_standard_label_order.a68
MOD_TESTS += tests/mod/access_pragmat_clause.a68 tests/mod/access_pragmat_call.a68 tests/mod/access_pragmat_comma.a68 tests/mod/access_pragmat_head.a68 tests/mod/access_pragmat_def.a68 tests/mod/access_pragmat_par.a68 tests/mod/access_pragmat_chain.a68 tests/mod/access_pragmat_name.a68 tests/mod/access_pragmat_given.a68 tests/mod/access_pragmat_found.a68 tests/mod/access_pragmat_found_call.a68 tests/mod/access_pragmat_regress.a68 tests/mod/access_comments.a68 tests/mod/pragmats_everywhere.a68 tests/mod/fail_pub_pragmat_packet.a68
# (X227) a module of a packet (static storage) publicizes a FUT variable nobody assigned: AWAIT of it is F-undefined-value
MOD_TESTS += tests/mod/fail_await_static.a68
# (X251) the priority a module publicizes for an operator under a word of --gnu wins over that of --gnu (setter.a68, ranker.a68),
# and a module found by a program under --gnu declares its own (unranked.a68)
MOD_TESTS += tests/mod/gnu_word_module.a68 tests/mod/fail_gnu_word_module.a68
# (X249) a module that declares the reserved words of the extensions (reserves.a68), found by a program that applies one and by
# one that applies none: E-SYN-53 in the module's text (Foundation 1.7, 10.3)
MOD_TESTS += tests/mod/fail_reserved_applied.a68 tests/mod/fail_reserved_unapplied.a68
# (X280) a module whose head calls the module itself, in a range and as the module of a packet (selfheaded.a68), and heads and an
# access clause with the name of a module missing
MOD_TESTS += tests/mod/fail_own_head.a68 tests/mod/fail_own_head_packet.a68 tests/mod/fail_head_unnamed.a68
# (X242) the revocation by a jump to fin or a stop that revokes: what has ended, what lives on, the constituents
MOD_TESTS += tests/mod/fail_fin_par_hook.a68 tests/mod/fail_fin_event.a68 tests/mod/fail_fin_event_block.a68 tests/mod/fail_stop_revokes_event.a68 tests/mod/fail_fin_from_event.a68 tests/mod/fail_fin_range_event.a68 tests/mod/fail_fin_range_hook.a68 tests/mod/fail_fin_siblings.a68 tests/mod/fail_fin_siblings_halted.a68 tests/mod/fail_fin_revoked_module.a68 tests/mod/fail_revoked_module_end.a68 tests/mod/fin_kept.a68 tests/mod/fin_par_postlude.a68
# (X258) an access clause as the clause of a cast, wherever a cast may stand, and in the bold style as the clause of a
# format's replicator, format pattern or width (tests/mod/caster.a68 and castparts.a68 are the modules): what the declarer in front sees, what
# the revelation brings, what the rules of invocation refuse there as anywhere
MOD_TESTS += tests/mod/access_cast.a68 tests/mod/access_cast_words.a68 tests/mod/access_cast_stack.a68 tests/mod/access_format_units.a68 tests/mod/fail_access_cast.a68 tests/mod/fail_access_cast_mode.a68 tests/mod/fail_access_cast_place.a68 tests/mod/fail_access_cast_yield.a68
# (X297) event routines that a packet's module sets in its prelude, over the module's environ and over a block of the prelude (tests/mod/evkeeper.a68)
MOD_TESTS += tests/mod/events_prelude.a68 tests/mod/fail_events_prelude_block.a68
# (X258) a routine text that is called where it stands applies what an invocation on the stack hands on
MOD_TESTS += tests/mod/called_text_stack.a68
# (X258) an access clause around a display or a DPAR FOR takes the mode of its position as an alternative and as the last unit
# of a range too
MOD_TESTS += tests/mod/access_display.a68 tests/mod/fail_access_display.a68
# (X258) the rules of pure texts and bodies look through an access clause as through parentheses
MOD_TESTS += tests/mod/access_purity.a68 tests/mod/fail_access_purity.a68 tests/mod/fail_access_captured.a68 tests/mod/fail_access_early.a68
# (X274) a module's row beside a routine text at a call (tests/mod/textrows.a68 is the module)
MOD_TESTS += tests/mod/lend_module_text.a68
# the tables of the characters (rt/lib/chartables.a68, the module CHARTABLES) are generated from the Unicode Character
# Database of the version UCD_VERSION in the prerequisite cache (contrib/download_prerequisites --only ucd);
# check-lib verifies the text is the generated one and compares what the modules say of every code point with the
# database and, for the version of this Python's unicodedata, with Python (tests/tools/chars-check.py)
UCD_VERSION ?= 18.0.0
# the constants of REALMATH's slow path (pi to 1400 bits, two logarithms to 408) are written into rt/core/realmath.a68
# by rt/core/gen_realconsts.py, which sums the series the module summed at every start until X96; check-generated
# compares, tests/tools/realconsts-check.py (check-start) asks with other formulas whether they are the numbers meant
realconsts:
> python3 rt/core/gen_realconsts.py rt/core/realmath.a68
# (X165) the index of the library's modules (rt/lib/modules.index): what each publicizes, by the compiler's identification
# (rt/lib/gen_index.py); the tools read it for the hint of E-ID-1 and E-ID-2, check-generated compares it, install
# puts it beside the modules
.PHONY: libindex
libindex: $(S0)/pa68lex $(S0)/pa68ident
> python3 rt/lib/gen_index.py --lex $(S0)/pa68lex --ident $(S0)/pa68ident --out rt/lib/modules.index rt/lib
chartables: $(S0)/pa68restyle
> python3 rt/lib/gen_chartables.py --ucd $(PREREQ)/ucd/$(UCD_VERSION) --out rt/lib/chartables.a68
> $(S0)/pa68restyle --modes tools/restyle-modes.txt rt/lib/chartables.a68
check-lib: runtime $(S0)/pa68run $(S0)/pa68restyle
> if [ -d $(PREREQ)/ucd/$(UCD_VERSION) ]; then \
>   python3 rt/lib/gen_chartables.py --ucd $(PREREQ)/ucd/$(UCD_VERSION) --out $(S0)/chartables.check.a68 && \
>   $(S0)/pa68restyle --modes tools/restyle-modes.txt $(S0)/chartables.check.a68 > /dev/null; \
>   cmp -s $(S0)/chartables.check.a68 rt/lib/chartables.a68 || { echo "check-lib: rt/lib/chartables.a68 is not the generated text, run make chartables"; exit 1; }; \
>   echo "check-lib: rt/lib/chartables.a68 is current"; \
> else echo "check-lib: no Unicode Character Database $(UCD_VERSION) in the cache: rt/lib/chartables.a68 is not compared with its source"; fi
> python3 tests/tools/chars-check.py --engine "$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" --prereq $(PREREQ)
> python3 tests/tools/utf8-check.py --engine "$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68"
> python3 tests/tools/realread-check.py --engine "$(S0)/pa68run --standard rt/prelude/standard.a68" --count 500
> python3 tests/tools/realread-check.py --engine "$(S0)/pa68crun --standard rt/prelude/standard.a68" --long
> python3 tests/tools/realread-check.py --engine "$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" --long
# binary transput: generated operations on one book of every kind against a model of the book
> python3 tests/tools/bookops-check.py --engine "$(S0)/pa68run --standard rt/prelude/standard.a68" --count 400
> python3 tests/tools/bookops-check.py --engine "$(S0)/pa68crun --standard rt/prelude/standard.a68" --count 1600 --batch 200 --alone 8
> python3 tests/tools/bookops-check.py --engine "$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" --count 6000 --batch 100 --alone 60
> python3 tests/tools/realwrite-check.py --engine "$(S0)/pa68run --standard rt/prelude/standard.a68" --count 500
> python3 tests/tools/realwrite-check.py --engine "$(S0)/pa68crun --standard rt/prelude/standard.a68" --long
> python3 tests/tools/realwrite-check.py --engine "$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" --long
# the generators of pseudo-random numbers of every size and the module RANDOM: a model in whole numbers, asked itself first
> python3 tests/tools/random-check.py --self-test
> python3 tests/tools/random-check.py --library --engine "$(S0)/pa68run --standard rt/prelude/standard.a68"
> python3 tests/tools/random-check.py --library --engine "$(S0)/pa68crun --standard rt/prelude/standard.a68" --long
> python3 tests/tools/random-check.py --library --engine "$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" --long
> python3 tests/tools/realcost-check.py --cc "$(S0)/pa68cc --standard rt/prelude/standard.a68"
> python3 tests/tools/putcost-check.py --cc "$(S0)/pa68cc --standard rt/prelude/standard.a68"
> python3 tests/tools/piccost-check.py --nc "$(S0)/pa68nc --standard rt/prelude/standard.a68"
> python3 tests/tools/watchcost-check.py --nc "$(S0)/pa68nc --standard rt/prelude/standard.a68"
# (X242, the review's F3) a jump out of a call of a kept routine forgets the call: a loop of such jumps costs in proportion
> python3 tests/tools/keptcost-check.py --nc "$(S0)/pa68nc --standard rt/prelude/standard.a68" --cc "$(S0)/pa68cc --standard rt/prelude/standard.a68"
> python3 tests/tools/getcost-check.py --cc "$(S0)/pa68cc --standard rt/prelude/standard.a68"
> python3 tests/tools/treecost-check.py --reference "$(S0)/pa68run --standard rt/prelude/standard.a68" --native "$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" --text "$(S0)/pa68c --native --opt --standard rt/prelude/standard.a68" --c "$(S0)/pa68crun --standard rt/prelude/standard.a68"
> python3 tests/tools/scancost-check.py --reference "$(S0)/pa68run --standard rt/prelude/standard.a68" --native "$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" --c "$(S0)/pa68crun --standard rt/prelude/standard.a68" --effects "$(S0)/pa68effects --standard rt/prelude/standard.a68"
> for e in pa68run pa68crun pa68nrun; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/lib/*.a68 $(MOD_TESTS) --jobs 24 --timeout 600 || exit 1; \
>   PA68_LIB=/nonexistent:tests/mod/inc python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/mod/envpath.a68 --jobs 1 --timeout 600 || exit 1; \
> done
# rows at the ends of the integers (tests/lib/compiled): the compiled engines and the interactive one; the reference
# interpreter of the first stage has no row beyond the integers of its host
> for e in pa68crun pa68nrun pa68jrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/lib/compiled/*.a68 --jobs 4 --timeout 600 || exit 1; done
# the module tests on the JIT engine too: it compiles the preludes given as an attempt of their own, before the program's
> python3 tests/tools/run-check.py --engine $(S0)/pa68jrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own $(MOD_TESTS) --jobs 24 --timeout 600
# (X228b) the place of a failure in the library is the same on every engine: the real sums that leave the reals, whose
# standard error diff-check compares whole (run-check compares a place in the library by the file alone), at 1, 4 and
# 128 workers; the session engine takes no --opt
> for w in 1 4 128; do \
>   PA68_WORKERS=$$w python3 tests/tools/diff-check.py --engines $(S0)/pa68run $(S0)/pa68crun $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>     --gnu-prelude rt/prelude/ga68compat.a68 --own tests/lib/sum_real_leaf.a68 tests/lib/sum_real_leaves.a68 "--variant=--opt" --jobs 6 --timeout 600 || exit 1; \
>   PA68_WORKERS=$$w python3 tests/tools/diff-check.py --engines $(S0)/pa68run $(S0)/pa68jrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>     --gnu-prelude rt/prelude/ga68compat.a68 --own tests/lib/sum_real_leaf.a68 tests/lib/sum_real_leaves.a68 --jobs 2 --timeout 600 || exit 1; \
> done
# the determinism suite under the stage-1 reference engine (compiled by PA/68: the x87 host): the one configuration of
# Foundation 10.7 that stage 0 cannot represent (on demand: builds stage 1)
check-fp-stage1: stage1 $(FFI_LIBS)
> python3 tests/tools/middles-check.py --engine "interpreter=$(S1)/pa68run --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68"
> python3 tests/tools/random-check.py --library --engine "$(S1)/pa68run --standard rt/prelude/standard.a68" --long
> python3 tests/tools/libs-check.py --build $(S1) --stage1 --flags "$(FFI_FLAGS)" --workers 1,4 --jobs 20 $(LIBS_TESTS)
# (X267) a fault in a C function under the interpreter and the session that PA/68 built, whose runtime has handlers of its own
> python3 tests/tools/faults-check.py --quick --lib $(RT) --flags "-L $(RT)" --engine run=$(S1)/pa68run --session "session=$(S1)/pa68i" --session "session-native=$(S1)/pa68i --native"
# and C's errno behind a call there
> $(CC) -std=gnu11 -O1 $(PA68_ARCH) -shared -fPIC tests/native/scribble.c -ldl -o $(RT)/libscribble_s1.so
> python3 tests/tools/errno-check.py --lib $(RT) --scribble $(RT)/libscribble_s1.so --flags "-L $(RT)" --engine run=$(S1)/pa68run --session "session=$(S1)/pa68i" --session "session-native=$(S1)/pa68i --native"
> python3 tests/tools/exports-check.py --names rt/c/pa68ffinames.h --engine $(S1)/pa68run --host $(S1)/pa68i
> python3 tests/tools/run-check.py --engine $(S1)/pa68run --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/fp/binary64.a68 tests/fp/binary32.a68 tests/fp/worst_real.a68 tests/fp/worst_long.a68 tests/fp/extended.a68 tests/fp/conversions.a68 tests/fp/slowconsts.a68 tests/fp/fail_shorten_long_real.a68 tests/fp/random_long.a68 tests/fp/round_extended.a68 tests/fp/long_nan.a68 tests/fp/long_den_tie.a68 tests/fp/long_denotations.a68 tests/fp/pow_zero_long.a68 tests/fp/compl_long_ieee.a68 tests/fp/compl_long_ints.a68 tests/fp/fail_compl_long_overflow.a68 tests/fp/fail_compl_long_pow_overflow.a68 tests/fp/fail_compl_long_pow_zero.a68 tests/fp/fail_compl_long_div_zero.a68 tests/fp/fail_compl_long_neg_nan.a68 tests/fp/fail_compl_long_re_nan.a68 tests/fp/fail_compl_long_unnormal.a68 tests/fp/fail_compl_long_im_only.a68 tests/run/sign_sizes.a68 tests/run/nan_rule.a68 tests/run/compl_rule.a68 tests/run/compl_short.a68 tests/run/fail_dimension_elems.a68 tests/run/fail_real_check_short.a68 tests/run/fail_real_check_plus.a68 tests/run/fail_real_check_long_leng.a68 tests/run/compl_check_nan.a68 tests/run/compl_nan_ieee.a68 tests/run/compl_nan_equal.a68 tests/run/long_int_widen.a68 tests/run/long_int_divide.a68 tests/run/real_int_compare.a68 tests/run/compl_fp8.a68 tests/run/compl_fp4.a68 tests/run/compl_mini_ieee.a68 tests/run/widen_reals.a68 tests/run/short_mixed_real.a68 tests/run/short_mixed_compl.a68 tests/run/mixed_real_int.a68 tests/run/mixed_fp8_fp4.a68 tests/run/widen_integral_example.a68 tests/run/fail_widen_integral_cast.a68 tests/run/fail_widen_cast_fp4.a68 tests/run/fail_mixed_fp8_beyond.a68 tests/run/fail_mixed_fp4_beyond.a68 tests/fp/mixed_long_ints.a68 tests/run/fail_compl_fp8_order.a68 tests/run/fail_compl_fp8_ints.a68 tests/run/fail_widen_fp8.a68 --jobs 4 --timeout 900
> python3 tests/tools/run-check.py --engine $(S1)/pa68run --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own tests/ffi/library.a68 tests/ffi/borrowed.a68 tests/ffi/unwritten.a68 tests/ffi/structs.a68 tests/ffi/objects.a68 tests/ffi/constants.a68 tests/ffi/shared.a68 tests/ffi/pure.a68 tests/ffi/extended.a68 tests/ffi/padding.a68 tests/ffi/padding_union.a68 tests/ffi/padding_rows.a68 tests/ffi/padding_owner.a68 tests/ffi/written.a68 tests/ffi/callbacks.a68 tests/ffi/callbacks_pending.a68 tests/ffi/callbacks_kept.a68 tests/ffi/callbacks_task.a68 tests/ffi/callbacks_more.a68 tests/ffi/callbacks_scope.a68 tests/ffi/callbacks_stop.a68 tests/ffi/callbacks_failure.a68 tests/ffi/callbacks_failure_task.a68 tests/ffi/callbacks_par.a68 tests/ffi/callbacks_par_stop.a68 tests/ffi/callbacks_par_fail.a68 tests/ffi/callbacks_durable.a68 tests/ffi/callbacks_durable_ended.a68 tests/ffi/callbacks_durable_twice.a68 tests/ffi/callbacks_durable_called.a68 tests/ffi/callbacks_durable_task.a68 tests/ffi/callbacks_durable_bogus.a68 tests/ffi/callbacks_durable_self.a68 tests/ffi/callbacks_stale_release.a68 tests/ffi/callbacks_durable_many_ref.a68 tests/ffi/fail_fin_durable.a68 tests/ffi/fail_fin_in_callback.a68 tests/ffi/fail_par_jump_callback.a68 tests/ffi/callbacks_threads.a68 tests/ffi/callbacks_threads_held.a68 tests/ffi/callbacks_ticker.a68 tests/ffi/callbacks_threads_release.a68 tests/ffi/callbacks_threads_release_ended.a68 tests/ffi/callbacks_served_fail.a68 tests/ffi/callbacks_served_jump.a68 tests/ffi/fail_served_par_jump.a68 --jobs 4 --timeout 900
# (X215, the first review's F6) the interpreter PA/68 built makes trampolines of its own at its C calls: the program's quarantine
> python3 tests/tools/run-check.py --engine $(S1)/pa68run --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_R1_ALL) $(X215_R1_REF) --jobs 4 --timeout 900
> python3 tests/tools/run-check.py --engine $(S1)/pa68run --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" --own $(X215_R2_ALL) $(X215_R2_REF) $(X297_ALL) $(X297_REF) --jobs 4 --timeout 900
> for n in "" "--native"; do python3 tests/tools/repl-check.py --jobs 6 --tool $(S1)/pa68i --flags "$(FFI_FLAGS) --gnu $$n" tests/ffi/sessions || exit 1; done
# (F6b-2) the calls of constituents that may wait: at stage 1 the interpreter is a PA/68 program that starts C threads for them
> python3 tests/tools/run-check.py --engine $(S1)/pa68run --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/foreign_blocking.a68 tests/run/foreign_blocking_par.a68 tests/run/foreign_blocking_left.a68 tests/run/fail_blocking_par.a68 tests/run/fail_blocking_deadlock.a68 --jobs 4 --timeout 900
# (X99) a file that the system does not take: the interpreter that PA/68 built says at the close what every engine says
# there, and the compiler that PA/68 built says that it cannot write its text, as the compiler of the bootstrap stage does
# (the shim once more, under a name of this target's own: the limits check makes its own beside the other checks)
> python3 tests/tools/run-check.py --engine $(S1)/pa68run --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/device_full.a68
> $(CC) -std=gnu11 -O1 $(PA68_ARCH) -shared -fPIC tests/native/shapewrites.c -o $(RT)/libshapewrites1.so
> python3 tests/tools/cannotwrite-check.py --build $(O) --stage1 $(S1) --shim $(RT)/libshapewrites1.so
# (X114) the tools that PA/68 built on files that tell no size and on a directory, as at the bootstrap stage
> python3 tests/tools/unsized-check.py --build $(O) --stage1 $(S1)
# (X151) the interpreter that PA/68 built reads named pipes line by line: its reads go through the runtime's reader
> python3 tests/tools/pipes-check.py --build $(O) --stage1 $(S1)
> python3 tests/tools/mended-check.py --build $(O) --stage1 $(S1)
# (X134) the standard environment beside a tool that PA/68 built (the PA/68 variant of HOSTTEXT's own_program)
> python3 tests/tools/installed-check.py --tool $(S1)/pa68run --repo .
# (X121, D73) a program whose standard output is a device without space fails with the system's error: the interpreter
# that PA/68 built, and a tool that PA/68 built, whose output goes through its runtime
> python3 tests/tools/fullout-check.py --build $(O) --stage1 $(S1)
# (X101) the frames of what the interpreter enters for every instruction and for every hole of the interpreted program,
# read from the native text of the interpreter that PA/68 has just built (a hole's alternative is a routine of its own)
> python3 tests/tools/interpframes-check.py --text $(S1)/pa68run.s
# (X104) a denotation costs the reference interpreter what an identity costs, once its instruction has run: the
# interpreter of the bootstrap stage and the one PA/68 has just built (their instructions, counted)
> python3 tests/tools/constcost-check.py "$(S0)/pa68run --standard $(CURDIR)/rt/prelude/standard.a68" "$(S1)/pa68run --standard $(CURDIR)/rt/prelude/standard.a68"
check-gc: runtime
> PA68_GC=stress,poison python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/gc/*.a68 tests/run/frozen_orphans.a68 tests/run/frozen_values.a68 tests/run/frozen_dpar.a68 tests/run/dpar_matrix.a68 --jobs 24 --timeout 600
# (X129) the places that values share, with the optimiser too (its values live longer: identities read where they stand)
> PA68_GC=stress,poison python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/gc/places_rows.a68 tests/gc/places_classes.a68 tests/run/places_loops.a68 tests/run/places_fields.a68 tests/run/places_jumps.a68 tests/run/places_own_loop.a68 tests/run/places_jumps_body.a68 --jobs 4 --timeout 600
> python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --max-peak-kib 65536 tests/gc/churn.a68
# (X240) the collector's own count of its arenas' resident pages (PA68_GC=resident), proven by tests/native/resident.c,
# judges 128 threads at the collector's interface page for page (tests/native/workers.c: what they make is the test's,
# not the scheduler's) and bounds the program of 128 workers only by what no load can bring a correct build to
> python3 tests/tools/heapcost-check.py --nc "$(S0)/pa68nc --standard rt/prelude/standard.a68" --cc "$(S0)/pa68cc --standard rt/prelude/standard.a68" \
>   --pieces "$(CC) $(PA68_CFLAGS) tests/native/pieces.c $(RT)/libpa68sys.a -lm -lpthread -ldl" \
>   --look "$(CC) $(PA68_CFLAGS) tests/native/resident.c $(RT)/libpa68sys.a -lm -lpthread -ldl" \
>   --workers "$(CC) $(PA68_CFLAGS) tests/native/workers.c $(RT)/libpa68sys.a -lm -lpthread -ldl"
> python3 tests/tools/frames-check.py --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68" \
>   --bare pop,swap,push,second_value,third,weigh,mix,is_last,pure_mix,pure_third --framed framed,pop_noting tests/gc/bare.a68
> python3 tests/tools/frames-check.py --compiler "$(S0)/pa68c --native --opt --standard rt/prelude/standard.a68" \
>   --bare pure_mix,pure_third --absent pop,swap,push,second_value,third,weigh,mix,is_last,framed,pop_noting tests/gc/bare.a68
# (M3b) frames that are no activation by their name, an activation by the chain: read from the native and the C text
> python3 tests/tools/byname-check.py --native "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" \
>   --c "$(S0)/pa68c --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --by-name deep,jumper,@23:26 --walks sum tests/run/frames_by_name.a68
# (X95) what every prologue clears, read from the native text and compared with the frame maps of the same text; the
# counts are those the texts have (a routine that the tool cannot read is a failure, and so is one that is gone).
# (X150) A view has a field more (whether its line-end routine is the program's): pa68_add_view's frame is a cell
# longer, and in each of the five texts one cell is written out behind its loop (198 before); with the optimiser
# pa68_good_file's frame is a cell longer (the failure where the guard of the physical end runs out: 169 before)
# (X213, with the repair round of its review) the judgment of an event routine that yields TRUE (pa68_event_mended,
# pa68_shot, pa68_unchanged, pa68_same_pos, pa68_same_view, pa68_same_witness, pa68_not_mended, pa68_not_mended_text,
# pa68_char_unmended and the routines of the holes; pa68_mended_of and pa68_good_page_once gone): eight routines more
# in each text, three of them bare, four loops more, three more with stores left of a turn; with the optimiser five
# routines more and five loops more, three more with stores left (426, 104, 255, 203 and 277, 34, 215, 174 before)
# (X214, with the repair round of its review) the layout routines ask the mood in place (pa68_reading_of, bare, gone;
# pa68_no_mood, which fails, and the optimiser does not copy it), and the frames of pa68_new_file, newline, newpage and
# put's item change by a cell or two, which leaves stores of a turn behind one loop fewer in each text (119, 218 before;
# 302, 189 with the optimiser, where pa68_no_mood is a routine more)
# (X225a) a formal declarer's node has the deflexed mode: a STRING identity's slot is of the mode [] CHAR and shares
# places with the [] CHAR values (X129), and five frames of the prelude are two or three cells shorter
# (pa68_compl_text, pa68_newpage_of, pa68_not_mended_text, pa68_unwritten_text, put), which leaves stores of a turn
# behind eleven loops fewer in the five texts (213 before), and with the optimiser behind five more (184 before)
# (X242, D127) a witness has a word more (the place of its setter's call) and the prelude brackets the calls of a file's kept
# routines: pa68_kept_done (a hole called through its own routine) and pa68_kept_yield are routines more in each text, the
# frames of pa68_add_view, pa68_default_view, pa68_mended, pa68_same_view and pa68_same_witness grow, and two loops of each
# text have no stores left of a turn now (466 routines, 202 such loops before); with the optimiser pa68_kept_done and
# pa68_default_view (no longer put in place: its body is longer) are routines more, the second with a loop that leaves
# stores of a turn (307, 240, 189 before)
> python3 tests/tools/clears-check.py --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" \
>   --routines 541 --bare 124 --loops 325 --left 247 --strings 2 tests/gc/bare.a68 tests/gc/far_rows.a68 tests/gc/long_frame.a68 tests/run/frame_values.a68 tests/run/known_given.a68
> python3 tests/tools/clears-check.py --compiler "$(S0)/pa68c --native --opt --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" \
>   --routines 347 --bare 49 --loops 260 --left 199 --strings 1 tests/gc/bare.a68 tests/gc/far_rows.a68 tests/gc/long_frame.a68 tests/run/frame_values.a68 tests/run/known_given.a68
> for o in "" "--opt"; do python3 tests/tools/waits-check.py --compiler "$(S0)/pa68c --native $$o --standard rt/prelude/standard.a68 --gnu" \
>   --waits usleep,labs,frexp,read --plain pipe,write,close --min 9 tests/run/foreign_blocking.a68 || exit 1; done
> for o in "" "--opt"; do python3 tests/tools/waits-check.py --compiler "$(S0)/pa68c --native $$o --standard rt/prelude/standard.a68 --gnu" \
>   --waits usleep,read,write,gettid --plain pipe,close,getpid,pthread_self --min 8 tests/run/foreign_blocking_par.a68 || exit 1; done
# (X153) a call marked BLOCKING given row values: their copies are made before the bracket, nothing but the call stands in it
> for o in "" "--opt"; do python3 tests/tools/waits-check.py --compiler "$(S0)/pa68c --native $$o --standard rt/prelude/standard.a68 --gnu" \
>   --c-compiler "$(S0)/pa68c $$o --standard rt/prelude/standard.a68 --gnu" --waits ffitest_scribble --min 6 tests/ffi/written_blocking.a68 || exit 1; done
> for o in "" "--opt"; do python3 tests/tools/waits-check.py --compiler "$(S0)/pa68c --native $$o --standard rt/prelude/standard.a68 --gnu" \
>   --c-compiler "$(S0)/pa68c $$o --standard rt/prelude/standard.a68 --gnu" --waits ffitest_many_rows,ffitest_two_rows --min 5 tests/ffi/written_blocking_args.a68 || exit 1; done
# (X153) through C the copies of values with bytes that are no value (pa_x_c_value) stand before the bracket too (the C text alone:
# the same functions are called without the mark beside these calls)
> for o in "" "--opt"; do python3 tests/tools/waits-check.py --c-compiler "$(S0)/pa68c $$o --standard rt/prelude/standard.a68 --gnu" \
>   --waits ffitest_p_first --min 6 tests/ffi/padding.a68 || exit 1; done
> python3 tests/tools/needs-check.py --ratio 1.5 --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --gnu" --cc "$(S0)/pa68c --standard rt/prelude/standard.a68 --gnu" \
>   --with called,passed,stored,inarowone,inarowtwo,inafield,yielded,throughreaches,reaches,apply,choose,inabody \
>   --without never,onlyfromnever,callernever,itselfalone,pingalone,pongalone tests/run/needs.a68
> python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --max-peak-kib 204800 --max-walked 10000 tests/gc/large.a68
> python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --max-peak-kib 65536 --max-stack-words 10000 tests/gc/far_large.a68
> for o in "" "--opt"; do python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "$$o --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --max-peak-kib 65536 --max-total-kib 40000 tests/gc/lend_large.a68 || exit 1; done
> for o in "" "--opt"; do python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "$$o --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --max-peak-kib 65536 --max-total-kib 40000 tests/gc/lend_call_large.a68 || exit 1; done
> for o in "" "--opt"; do python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "$$o --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --max-peak-kib 65536 --max-total-kib 48000 tests/gc/lend_text_large.a68 || exit 1; done
> python3 tests/tools/lendcost-check.py --cc "$(S0)/pa68cc --standard rt/prelude/standard.a68"
> python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --max-peak-kib 65536 --max-total-kib 40000 tests/gc/lend_after.a68
# a format that begins again for every value: what is noted of its end is kept in storage that is given back
> python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --max-peak-kib 65536 --max-total-kib 2400 tests/gc/format_restarts.a68
# a picture that waits holds the state of its format, and no longer than it waits
> python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --max-peak-kib 65536 --max-total-kib 2400 tests/gc/format_waits.a68
> PA68_WORKERS=2 python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --max-peak-kib 32768 tests/run/futqueue.a68
> python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --max-peak-kib 32768 tests/gc/frozen.a68
# the differential beyond the goldens (spec 10.7; the corpora carry none): every program under the C backend and the
# native backend with the same options, status, stdout and stderr compared, once more with the overflow check
# (check-diff-native, ~15 minutes); check-diff-engines adds the reference interpreter as the first engine
# the worker matrix (WP R0, plan/r0_design.md): the programs with tasks (the own run tests, the memory tests, the libraries)
# under 1, 4 and 128 workers on both compiled engines; results and diagnostics must not depend on the worker count
# the long copy (X13): the lengths that count as long are forced low for those programs, so that their rows take its paths;
# tests/gc/longrows.a68 then runs with the lengths as they are (the number of participants measured in) and with the
# number fixed and small slabs (every copy by several workers, thousands of slabs each)
# the queues (X16): tests/gc/pool.a68 with the pool's report read (tests/tools/pool-check.py): its tasks were run by the
# worker that queued them, by idle workers and by workers blocked above them, and workers slept and were woken; the two
# programs whose tasks end before the join of a group they began likewise (groups were left); and tests/native/pool_test.c,
# random trees of groups, loops and futures with every outcome computed apart, over seeds and worker counts (a hang is
# its timeout), also under the collector's stress mode; tests/gc/helpfut.a68 at two workers (the waiting task ran pieces
# that lay under futures in the other worker's queue); check-gc bounds the heap of tests/run/futqueue.a68 at two workers
# (the queue entries of futures run by their awaiters go); tests/gc/cancelfut.a68 with the report read: cancelled work
# below futures has stopped, no other worker is at work when the program ends; tests/gc/futfirst.a68: a future created
# before a tree of pairs is taken by an idle worker (idle workers take by age, not the children of groups first)
# the size of a chunk (X17): tests/gc/loops.a68 with the report read: loops were left whole and loops were cut;
# the library's kernels (KERNELS, TEXTS): their tests with the report read: the long ranges were searched by tasks
WORKER_TESTS := tests/run/ext1.a68 tests/run/compl_fp8.a68 tests/run/capture.a68 tests/run/longcopy.a68 tests/run/fail_dpar.a68 tests/run/fail_dparfor.a68 tests/run/fail_await.a68 tests/run/fail_path.a68 tests/run/fail_cancel.a68 tests/run/fail_chunks.a68 tests/run/fail_cancel_loop.a68 tests/run/fail_cancel_future.a68 tests/run/fail_cancel_await.a68 tests/run/futqueue.a68 tests/run/fail_order.a68 tests/run/unobserved.a68 tests/run/abandon_fail.a68 tests/run/abandon_cancel.a68 tests/run/par_pingpong.a68 tests/run/par_jump.a68 tests/gc/par.a68 tests/gc/futures.a68 tests/gc/closures.a68 tests/gc/workers.a68 tests/gc/pool.a68 tests/gc/helpfut.a68 tests/gc/futfirst.a68 tests/gc/cancelfut.a68 tests/gc/loops.a68 tests/gc/bare.a68 tests/lib/parallel.a68 tests/lib/bounds.a68 tests/lib/reductions.a68 tests/lib/reduction_order.a68 tests/lib/reduction_trees.a68 tests/lib/scans.a68 tests/lib/sorts.a68 tests/lib/wild_rows.a68 tests/lib/scan_order.a68 tests/lib/scan_given.a68 tests/lib/told_by_bits.a68 tests/lib/rows.a68 tests/lib/kernels.a68 tests/lib/texts.a68 tests/mod/orphan.a68 tests/run/outerbounds.a68 tests/run/fail_cancel_rec.a68 tests/gc/recpoll.a68 \
                tests/run/frozen.a68 tests/run/frozen_orphans.a68 tests/run/frozen_shapes.a68 tests/run/frozen_scopes.a68 tests/run/frozen_values.a68 tests/gc/frozen.a68 tests/mod/bodytext.a68 tests/run/foreign_pure.a68 tests/run/foreign_blocking.a68 tests/run/foreign_blocking_par.a68 tests/run/foreign_blocking_left.a68 \
                tests/gc/cancel_outstanding.a68 tests/gc/given_back.a68 tests/gc/reached.a68 tests/gc/unreached.a68 tests/gc/dropped_storage.a68 tests/gc/chain_inplace.a68 \
                tests/gc/loops_split.a68 tests/gc/loops_even.a68 tests/run/bounds_generated.a68 tests/run/bounds_nested.a68 tests/run/bounds_handed_nested.a68 \
                tests/run/fail_split.a68 tests/run/unawaited_failure.a68
# (X258f) a routine text that is called as a unit of a DPAR takes what the body around holds, on whatever worker
WORKER_TESTS += tests/run/dpar_called_held.a68
# (X280) a DPAR that builds a matrix, and the failure that is told of several and before the bounds are compared
WORKER_TESTS += tests/run/dpar_matrix.a68 tests/run/fail_dpar_matrix_unit.a68 tests/run/fail_dpar_matrix_bounds.a68
# parallel clauses, generated (tests/tools/par-gen.py): the reference interpreter and the runtime of the compiled engines have
# the same discipline for the constituents of every nesting level, each written once; what a program prints, its deadlock
# failure and its status must agree.  make fuzz-par SEED=n COUNT=n for more
check-par: runtime $(S0)/pa68run $(S0)/pa68jrun
> python3 tests/tools/par-gen.py --build $(S0) --seed 1 --count 60 --engines e2,e3,e3opt,e4 --jobs 24
fuzz-par: runtime $(S0)/pa68run $(S0)/pa68jrun
> python3 tests/tools/par-gen.py --build $(S0) --seed $(SEED) --count $(COUNT) --engines e2,e2opt,e3,e3opt,e4 --jobs 16 --out $(FUZZ_OUT)/par
# programs with modules, generated (tests/tools/mod-gen.py): modules declared in ranges and in packets, accessed wherever a
# program likes, with heads, postludes, jumps out of access clauses, fin and stop.  What a program prints is worked out by a
# model of the facility in the tool, and every engine is compared with that, the reference interpreter too.
# The second kind (tests/tools/modpub.py): modules that publicize modules to four levels, hiding among them, modes that
# come through revelations; and of a program a text that must be refused.  make fuzz-mod SEED=n COUNT=n for more
check-modgen: runtime $(S0)/pa68run $(S0)/pa68jrun
> python3 tests/tools/mod-gen.py --build $(S0) --seed 1 --count 60 --engines e2,e3,e3opt,e4 --jobs 24
> python3 tests/tools/mod-gen.py --kind publicized --build $(S0) --seed 1 --count 60 --engines e2,e3,e3opt,e4 --jobs 24
# (M3) the programs inside an access clause of the packet modules, which are compiled separately, against the model
> python3 tests/tools/mod-gen.py --sep --build $(S0) --seed 1 --count 30 --engines e2,e3,e3opt --jobs 24
# (X136) the front end on many module calls in many ranges (a generated text to be refused), under a limit of 2 GiB a
# program: a row of the skeleton taken out at every step of a call made it 14.5 GB at stage 0; it holds 0.3 GB
> PA68_CHECK_MEM_GIB=2 python3 tests/tools/run-check.py --engine $(S0)/pa68run --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --own tests/mod/many_calls.a68 --jobs 1
# (V10) the generators and their models alone on the seed whose program 32 ended the tool (a candidate whose model
# recursed deeper than the interpreter goes, before its steps ran out), and on another: no engine, three seconds
> python3 tests/tools/mod-gen.py --build $(S0) --seed 2561 --count 120 --model-only
> python3 tests/tools/mod-gen.py --kind publicized --build $(S0) --seed 2561 --count 120 --model-only
# (X269c) a program whose first 200 candidates are none: it is made all the same, and the tool says so of it alone
> python3 tests/tools/mod-gen.py --kind publicized --build $(S0) --seed 3591 --count 2 --model-only | grep -F 'programs that took more than 200 candidates: 1 (program 0: 202)'
fuzz-mod: runtime $(S0)/pa68run $(S0)/pa68jrun
> python3 tests/tools/mod-gen.py --build $(S0) --seed $(SEED) --count $(COUNT) --engines e2,e2opt,e3,e3opt,e4 --jobs 32 --out $(FUZZ_OUT)/mod
> python3 tests/tools/mod-gen.py --kind publicized --build $(S0) --seed $(SEED) --count $(COUNT) --engines e2,e2opt,e3,e3opt,e4 --jobs 32 --out $(FUZZ_OUT)/modpub
# (V12) lifetimes of what modules declare (tests/tools/mod-life.py, the generators of the reviews of M2c-2 and M2d-1): what
# may leave an access clause and the range that declares the module, crossed with the ways out; a leak ends with F-scope on
# every engine, a plain value comes out the same everywhere.  1484 programs; the check takes 60 of them, make fuzz-modlife
# SEED=n COUNT=n others (COUNT=0: every one)
check-modlife: runtime $(S0)/pa68run $(S0)/pa68jrun
> python3 tests/tools/mod-life.py --build $(S0) --seed 1 --count 60 --engines e2,e3,e3opt,e4 --jobs 24
fuzz-modlife: runtime $(S0)/pa68run $(S0)/pa68jrun
> python3 tests/tools/mod-life.py --build $(S0) --seed $(SEED) --count $(COUNT) --engines e2,e2opt,e3,e3opt,e4,e3stress --jobs 32 --out $(FUZZ_OUT)/modlife
# the MC ALGOL 68 Test Set (D. Grune, version 3.1; 190 programs), where the workspace has it beside the prerequisite cache: every
# program on the reference engine and both compiled ones against the table tests/mcts/expect.txt (outcome, hash of the output,
# engines known to differ).  The file is available through https://www.algol68.org and is not part of the repository: nothing is checked
# without it.  make check-mcts MCTS_SET=file MCTS_ENGINES=e1,e2,e2opt,e3,e3opt,e4 for another place or more engines
MCTS_SET ?= $(abspath $(PREREQ)/..)/test/The MC Revised ALGOL 68 Test Set.a68
MCTS_ENGINES ?= e1,e2,e3
check-mcts: runtime $(S0)/pa68run $(S0)/pa68jrun
> python3 tests/tools/mcts-check.py --set "$(MCTS_SET)" --build $(S0) --out $(O)/mcts --expect tests/mcts/expect.txt --inputs tests/mcts --engines $(MCTS_ENGINES) --jobs 16 --timeout 300
check-workers: runtime
# (X206) the pool's walks over chains of task records grow with a recursion's depth, not with its square: the answers of
# rt/c/pa68tasks.h against the walks they replace, then recursions through DPAR clauses, DPAR FOR bodies, awaited
# futures and both that succeed, fail at the bottom or are cancelled (tests/walks), with the steps the pool's report
# counts bounded at 4 and 16 workers by a thousand a task queued: 10 to 300 here (the searches of workers blocked at a
# join ask needed_by, a logarithm of steps, as often as they look), thousands on the build before where a walk went to
# the root at every level; tests/walks/await_unrelated.a68 at two workers too, where the thread that awaits a future beside
# it is the main thread (a blocked worker takes what its wait needs only); pool_test (below) holds the place of every
# task it runs and wakes a sleeper forty levels above a task queued
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/tasks_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/tasks_test
> for s in 1 2 3; do $(RT)/tasks_test $$s 6 > $(RT)/tasks_test.out 2>&1 && grep -q "^tasks_test ok" $(RT)/tasks_test.out || { cat $(RT)/tasks_test.out; exit 1; }; done
> for w in 1 4 128; do for e in pa68crun pa68nrun; do PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus \
>   --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/walks/*.a68 --jobs 8 --timeout 300 || exit 1; done; done
> for w in 4 16; do for e in pa68crun pa68nrun; do python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers $$w --need none --per-task walked=1000 tests/walks/*.a68 || exit 1; done; done
> for e in pa68crun pa68nrun; do PA68_WORKERS=2 python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus \
>   --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/walks/await_unrelated.a68 --jobs 1 --timeout 300 || exit 1; done
> for w in 1 4 128; do for e in pa68crun pa68nrun; do echo "== $$e, PA68_WORKERS=$$w"; \
>   PA68_WORKERS=$$w PA68_MEM_LONG=65536 PA68_MEM_SLAB=8192 python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --prelude rt/lib/parallel.a68 --prelude rt/lib/rows.a68" \
>     --gnu-prelude rt/prelude/ga68compat.a68 --own $(WORKER_TESTS) --jobs 8 --timeout 600 || exit 1; done; done
# (X129) a loop that a jump closes in the body of a DPAR FOR, with the optimiser: the body's identities are the values of
# their declarations and live over the loop, behind their last reading in the block of the jump too
> for w in 1 4 128; do for e in pa68crun pa68nrun; do PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus \
>   --flags "--standard rt/prelude/standard.a68 --opt" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/places_jumps_body.a68 --jobs 1 --timeout 300 || exit 1; done; done
> for s in "PA68_WORKERS=4" "PA68_WORKERS=128" "PA68_WORKERS=16 PA68_MEM_WORKERS=8 PA68_MEM_SLAB=8192" "PA68_WORKERS=128 PA68_MEM_WORKERS=32 PA68_MEM_SLAB=65536"; do for e in pa68crun pa68nrun; do echo "== $$e, long rows, $$s"; \
>   env $$s python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/gc/longrows.a68 --jobs 1 --timeout 600 || exit 1; done; done
> for w in 2 4 128; do for e in pa68crun pa68nrun; do python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers $$w tests/gc/pool.a68 || exit 1; done; done
> for w in 4 128; do python3 tests/tools/pool-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --workers $$w --need own,left tests/run/abandon_fail.a68 tests/run/abandon_cancel.a68 || exit 1; done
> for e in pa68crun pa68nrun; do python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers 2 --need own,below tests/gc/helpfut.a68 || exit 1; done
> for w in 2 4; do for e in pa68crun pa68nrun; do python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers $$w --need own,futidle tests/gc/futfirst.a68 || exit 1; done; done
# (X160) settled is what cancelfut shows; whether the worker that queued one of its nine tasks runs one itself is a
# race that idle workers win in a quarter of the runs at any count (1 to 4 of 12 single runs at 4, 16 and 128 workers,
# on the build before as on this one): with "own" asked too, the line of three attempts failed three of five runs of
# check-workers
> for w in 4 16 128; do for e in pa68crun pa68nrun; do python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers $$w --need settled tests/gc/cancelfut.a68 || exit 1; done; done
> for w in 2 4 128; do for e in pa68crun pa68nrun; do python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers $$w --need own,idle,whole,cut tests/gc/loops.a68 || exit 1; done; done
> for w in 4 128; do for e in pa68crun pa68nrun; do python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers $$w --need own,idle tests/lib/texts.a68 tests/lib/kernels.a68 tests/lib/pieces.a68 tests/lib/chars.a68 tests/lib/encodings.a68 || exit 1; done; done
# (X198, D114) a failing future nobody awaits changes nothing the program can see: idle workers did start the futures
> for w in 4 128; do for e in pa68crun pa68nrun; do python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers $$w --need futidle tests/run/unawaited_failure.a68 || exit 1; done; done
# (X160) a cancellation outstanding under the collector's stress mode: a collection is due after an allocation, not at every poll (minutes before)
> for w in 4 128; do PA68_GC=stress python3 tests/tools/pool-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --workers $$w --need own --timeout 20 --attempts 1 tests/gc/cancel_outstanding.a68 || exit 1; done
# (X160) a run in place given up, by a program: at five workers the part's future is made behind an older one
> for e in pa68crun pa68nrun; do python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers 5 --need givenback tests/gc/given_back.a68 || exit 1; done
# (X158) futures nothing reaches are stopped (no worker at work at the end), those something reaches kept while the pool asks for collections
> python3 tests/tools/pool-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --workers 4 --need own,settled,stopped,dropped tests/gc/unreached.a68
# (X273: with 128 workers idle ones begin every iteration behind the first, so that the creator may find none left: "own" is not asked; and the loop is
# over in 20 ms, so the pool may ask for collections every tenth of a millisecond: the line shows that futures idle workers have begun are stopped)
> PA68_REACH_NS=100000 python3 tests/tools/pool-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --workers 128 --need futidle,settled,stopped tests/gc/unreached.a68
> for w in 4 128; do python3 tests/tools/pool-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --workers $$w --need own,asked,kept tests/gc/reached.a68 || exit 1; done
> for w in 4 16; do PA68_WORKERS=$$w python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --max-peak-kib 131072 tests/gc/dropped_storage.a68 || exit 1; done
> python3 tests/tools/sessionwait-check.py --session "$(S0)/pa68i --native --standard rt/prelude/standard.a68"
# (X158) a chain of futures run in place on the main thread is the user task's: no collection takes it apart
> python3 tests/tools/pool-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --workers 1 --need settled --most parts=0 tests/gc/chain_inplace.a68 || exit 1
# (X159) the chunks of a loop whose last iterations are dear are split again (by their own workers: PA68_LATE_NS)
> for w in 2 4 16; do for e in pa68crun pa68nrun; do PA68_LATE_NS=0 python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers $$w --need own,cut,split tests/gc/loops_split.a68 || exit 1; done; done
# (X273a: with 128 workers this loop, the program's first, may be over before one of its chunks is worth splitting and none lies queued)
> for e in pa68crun pa68nrun; do PA68_LATE_NS=0 python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" --workers 128 --need own,cut tests/gc/loops_split.a68 || exit 1; done
# (X159) loops of cheap and even iterations, each with a fresh row of results: a chunk is split only once it has run as
# long as a chunk should (split from its first parts on, every loop filled its task tables: some 15 000 splits here;
# a few hundred on a quiet machine, up to 7 200 with a whole check beside: a chunk that loses its processor is dear)
> python3 tests/tools/pool-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --workers 128 --need own,cut --most split=10000 tests/gc/loops_even.a68 || exit 1
# (X273a) nor while the loop has chunks queued: at a loop's start the tables were filled so, and at its end nothing could be split
# (7600 splits here; 500 now)
> python3 tests/tools/pool-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --workers 128 --need own,cut --most split=3000 tests/gc/loops_full.a68 || exit 1
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/pool_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/pool_test
> for w in 2 3 4 16 128; do for s in 1 2 3 4 5 6 7 8; do PA68_WORKERS=$$w timeout 300 $(RT)/pool_test $$s 300 > $(RT)/pool_test.out 2>&1 && grep -q "^pool_test ok" $(RT)/pool_test.out || { echo "POOL TEST FAIL: $$w workers, seed $$s"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done; echo "pool_test: $$w workers, 8 seeds of 300 rounds"; done
# (X273a) the join of a loop runs the least of its queued chunks, also where parts split from others were queued later; and what is
# split from a chunk and begun by nobody is run by the chunk's worker, with every other worker in a task that waits for the
# cancellation which that part's failure brings (nobody but the chunks' own workers splits them here: PA68_LATE_NS)
> for i in 1 2 3; do { PA68_WORKERS=5 PA68_LATE_NS=1000000000 HARNESS_LEAST=1 timeout 120 $(RT)/pool_test && PA68_WORKERS=6 PA68_LATE_NS=1000000000 PA68_CHUNK_NS=2000000 HARNESS_LEAST=2 timeout 120 $(RT)/pool_test && PA68_WORKERS=5 PA68_LATE_NS=1000000000 HARNESS_LEAST=4 timeout 120 $(RT)/pool_test; } > $(RT)/pool_test.out 2>&1 || { echo "POOL TEST FAIL: the parts split from chunks"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done; echo "pool_test: the parts split from chunks are run"
> for i in 3 5 3 5; do PA68_WORKERS=5 HARNESS_LEAST=$$i timeout 120 $(RT)/pool_test > $(RT)/pool_test.out 2>&1 || { echo "POOL TEST FAIL: the parts of chunks cut beside the first iteration"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done
# (X273b) the rest behind every part taken by others as soon as it may be (PA68_LATE_NS=1; 1000: the taker seldom sleeps): the same
# trees, with a device attached that takes nothing and one that computes, and under the collector's stress mode; the count of
# what was taken must not be 0
> for l in 1 1000; do for w in 2 3 4 16 128; do for s in 1 2 3; do PA68_LATE_NS=$$l PA68_WORKERS=$$w PA68_POOL_VERBOSE=1 HARNESS_NO_REACH=1 timeout 300 $(RT)/pool_test $$s 300 > $(RT)/pool_test.out 2>&1 && grep -q "^pool_test ok" $(RT)/pool_test.out && grep -q "beside their first iterations [1-9]" $(RT)/pool_test.out || { echo "POOL TEST FAIL: $$w workers, seed $$s, PA68_LATE_NS=$$l"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done; done; echo "pool_test: PA68_LATE_NS=$$l, 3 seeds of 300 rounds at 2 to 128 workers"; done
> for w in 1 2 4 16; do for s in 1 2 3; do PA68_LATE_NS=1000 PA68_WORKERS=$$w HARNESS_NO_REACH=1 HARNESS_DEVICE=1 timeout 300 $(RT)/pool_test $$s 300 > $(RT)/pool_test.out 2>&1 && grep -q "^pool_test ok.* device-asked [1-9]" $(RT)/pool_test.out \
>   && PA68_LATE_NS=1000 PA68_CHUNK_NS=1 PA68_MEASURE_NS=1 PA68_WORKERS=$$w HARNESS_NO_ORDER=1 HARNESS_NO_REACH=1 HARNESS_DEVICE=3 timeout 300 $(RT)/pool_test $$s 300 > $(RT)/pool_test.out 2>&1 && grep -q "^pool_test ok" $(RT)/pool_test.out || { echo "POOL TEST FAIL: $$w workers, seed $$s, PA68_LATE_NS=1000, a device attached"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done; done
> for w in 2 4 16; do PA68_LATE_NS=1 PA68_WORKERS=$$w PA68_GC=stress,poison HARNESS_NO_REACH=1 timeout 600 $(RT)/pool_test 9 8 > $(RT)/pool_test.out 2>&1 && grep -q "^pool_test ok" $(RT)/pool_test.out || { echo "POOL TEST FAIL: $$w workers, PA68_LATE_NS=1, the collector's stress mode"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done
> for w in 4 16; do for e in pa68crun pa68nrun; do echo "== $$e, PA68_WORKERS=$$w, PA68_LATE_NS=1000"; PA68_LATE_NS=1000 PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus \
>   --flags "--standard rt/prelude/standard.a68 --prelude rt/lib/parallel.a68 --prelude rt/lib/rows.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own $(WORKER_TESTS) --jobs 8 --timeout 600 || exit 1; done; done
# (V7b) the loops with an entry and a device attached that never takes a body: the first chunk measured also with one
# worker, the layer asked only behind it (the double in pool_test.c holds that), the rest the host's (one chunk in place
# with one worker); the count of the asks must not be 0
> for w in 1 2 4 128; do for s in 1 2 3; do PA68_WORKERS=$$w HARNESS_DEVICE=1 timeout 300 $(RT)/pool_test $$s 300 > $(RT)/pool_test.out 2>&1 && grep -q "^pool_test ok.* device-asked [1-9]" $(RT)/pool_test.out || { echo "POOL TEST FAIL: $$w workers, seed $$s, a device attached"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done; echo "pool_test: $$w workers, 3 seeds of 300 rounds, a device attached"; done
# (V8a) and a device that computes: all of the rest, all but the iterations it marks, a part, nothing, or it is lost; with the
# pool's own chunks, and with as many as there may be (the rounds alone: the harness's cases of one shape have no loops)
> for c in 1 ""; do for w in 1 2 4 128; do for s in 1 2 3; do PA68_CHUNK_NS=$$c PA68_MEASURE_NS=$$c PA68_WORKERS=$$w HARNESS_NO_ORDER=1 HARNESS_NO_REACH=1 HARNESS_DEVICE=3 timeout 300 $(RT)/pool_test $$s 300 > $(RT)/pool_test.out 2>&1 && grep -q "^pool_test ok" $(RT)/pool_test.out && grep -q "marked [1-9]" $(RT)/pool_test.out || { echo "POOL TEST FAIL: $$w workers, seed $$s, a device that computes"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done; done; echo "pool_test: 4 numbers of workers, 3 seeds of 300 rounds, a device that computes"; done
# (V7b) the loops with an entry and no device attached: the layer is never asked (the default path stays as it was)
> for w in 1 4; do PA68_WORKERS=$$w HARNESS_DEVICE=2 timeout 300 $(RT)/pool_test 1 300 > $(RT)/pool_test.out 2>&1 && grep -q "^pool_test ok.* device-asked 0$$" $(RT)/pool_test.out || { echo "POOL TEST FAIL: $$w workers, an entry and no device"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done
> for w in 2 4 16; do PA68_WORKERS=$$w PA68_GC=stress timeout 600 $(RT)/pool_test 9 8 > $(RT)/pool_test.out 2>&1 && grep -q "^pool_test ok" $(RT)/pool_test.out || { echo "POOL TEST FAIL: $$w workers, the collector's stress mode"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done
# (X158) with no collection asked for: a future nothing reaches that the worker which collects runs stops all the same
> for w in 2 4; do PA68_WORKERS=$$w PA68_REACH_NS=0 timeout 300 $(RT)/pool_test 4 50 > $(RT)/pool_test.out 2>&1 && grep -q "^pool_test ok" $(RT)/pool_test.out || { echo "POOL TEST FAIL: $$w workers, PA68_REACH_NS=0"; tail -n 3 $(RT)/pool_test.out; exit 1; }; done
# (X177f) the pool's helped computation (tests/native/help_test.c): every slab once, a refusal, one at a time, a collection
# waiting for the caller when it calls (the time limit is the failure) and one asked for while helpers work; a worker
# still looking for a task called and come (help_test ROUNDS looking: its search two seconds long); a task pushed while
# a looking worker is called taken during the run (swallow); a task a called worker finds first run unbound (bound); then the
# programs of a division with a record attached at 1, 4 and 128 workers, the share given
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/help_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/help_test
> for w in 2 3 4 16 128; do PA68_WORKERS=$$w timeout 300 $(RT)/help_test 60 > $(RT)/help_test.out 2>&1 && grep -q "^help_test ok" $(RT)/help_test.out || { echo "HELP TEST FAIL: $$w workers"; tail -n 3 $(RT)/help_test.out; exit 1; }; done
> for w in 2 4; do PA68_WORKERS=$$w timeout 120 $(RT)/help_test 20 looking > $(RT)/help_test.out 2>&1 && grep -q "^help_test ok" $(RT)/help_test.out || { echo "HELP TEST FAIL: a worker looking for a task, $$w workers"; tail -n 3 $(RT)/help_test.out; exit 1; }; done
> PA68_WORKERS=5 timeout 300 $(RT)/help_test 200 swallow > $(RT)/help_test.out 2>&1 && grep -q "^help_test ok" $(RT)/help_test.out || { echo "HELP TEST FAIL: a task pushed while a looking worker is called, 5 workers"; tail -n 3 $(RT)/help_test.out; exit 1; }
> PA68_WORKERS=5 timeout 300 $(RT)/help_test 300 bound > $(RT)/help_test.out 2>&1 && grep -q "^help_test ok" $(RT)/help_test.out || { echo "HELP TEST FAIL: a task a worker called to the long copy found first, 5 workers"; tail -n 3 $(RT)/help_test.out; exit 1; }
> for w in 1 4 128; do PA68_WORKERS=$$w PA68_VEC=sim:tests/vec/records/split.rec PA68_VEC_MEMORY=128M PA68_VEC_TUNE=attach=wait,offload=always,split=0.5 PA68_VEC_CACHE=off \
>   PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/vec/split/*.a68 --jobs 2 --timeout 600 || exit 1; done
# a call that may wait and a collection beside it (tests/native/block_test.c, F6b): the time limit is the failure
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/block_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/block_test
> for w in 2 4 128; do for g in verbose stress; do PA68_WORKERS=$$w PA68_GC=$$g timeout 120 $(RT)/block_test 20 > $(RT)/block_test.out 2>&1 && grep -q "^block_test ok" $(RT)/block_test.out || { echo "BLOCK TEST FAIL: $$w workers, PA68_GC=$$g"; tail -n 3 $(RT)/block_test.out; exit 1; }; done; done
> for w in 4 128; do PA68_WORKERS=$$w PA68_GC=stress,poison PA68_MEM_LONG=65536 PA68_MEM_SLAB=8192 python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/gc/*.a68 tests/gc/workers/*.a68 tests/run/longcopy.a68 tests/run/foreign_blocking.a68 tests/run/foreign_blocking_par.a68 tests/run/foreign_blocking_left.a68 --jobs 8 --timeout 900 || exit 1; done
check-diff-native: runtime
> python3 tests/tools/diff-check.py --engines $(S0)/pa68crun $(S0)/pa68nrun --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/c/corpus-allow.txt tests/c/diff-allow.txt \
>   --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 "--variant=--check=overflow" --jobs 32 --timeout 300
# the optimiser (plan/x_design.md, WP X): the optimised dumps against their goldens, then every own test
# under --opt on the three engines with the goldens of the unoptimised runs
check-opt: runtime $(S0)/pa68run $(S0)/pa68ir
> python3 tests/tools/golden-check.py --tool $(S0)/pa68ir --ext .ir --flags "--standard rt/prelude/standard.a68 --opt" tests/opt
> $(S0)/pa68c --standard rt/prelude/standard.a68 --explain-opt -o /dev/null tests/opt/inline.a68 2>&1 | grep -q "call of halve inlined" && echo "explain-opt: the account names the inlined call"
# (X259b) a variable that takes a slot starts afresh at every elaboration of its declaration: no load of the optimised dumps reads
# a slot that some way reaches with nothing stored (the dumps' own walk, apart from the optimiser's)
> python3 tests/tools/slots-check.py --self-test
> python3 tests/tools/slots-check.py --tool $(S0)/pa68ir --flags "--standard rt/prelude/standard.a68 --opt" --long-way
> python3 tests/tools/slots-check.py --tool $(S0)/pa68ir --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 --opt" --jobs $(CHECK_JOBS) tests/run/*.a68 tests/opt/*.a68 tests/vec/bodies/*.a68 $(MOD_TESTS)
# (X84) a routine known where a deterministic body takes it: the calls of routine values left in the bodies of the native
# text (no more: the cost is back; no less: a routine variable, a long routine, a frozen one were resolved), the copy of a
# routine for the routine a call gives it in the account, and a module's routines copied for routines of the program
> python3 tests/tools/inbody-check.py --compiler "$(S0)/pa68c --native --opt --standard rt/prelude/standard.a68" --bodies 13 --calls 4 tests/opt/known.a68
# (X121) a routine that fails on its only path is not copied into its callers: the routines that write a character call
# the prelude's message for a refused write, the routines that look for a good line call pa68_undefined (native text)
> python3 tests/tools/cold-check.py --compiler "$(S0)/pa68c --native --opt --standard rt/prelude/standard.a68"
# (X122) the record of a file is looked up where a routine of the formatless output is entered and behind a call of the
# program's routines, and handed on elsewhere: the lookups of every routine of the path, read from the native text
> python3 tests/tools/lookups-check.py --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68"
# (X123) a frame leaves the registry of event routines where its routine returns (the home of a routine text) and where a
# jump arrives above it: the hooks read from the native text and the C text
> python3 tests/tools/hooks-check.py --native "$(S0)/pa68c --native --standard rt/prelude/standard.a68" --c "$(S0)/pa68c --standard rt/prelude/standard.a68"
> $(S0)/pa68c --standard rt/prelude/standard.a68 --explain-opt -o /dev/null tests/opt/known.a68 2>&1 | grep -Eq "call of mapped in the program: a copy of the routine made for the routines it is given \([1-9][0-9]* instructions\)" && echo "explain-opt: the account names the routine copied for a call and what the copy weighs"
# (X84) the copies of a routine have a budget: generated programs that ask for a copy for every word over their routines
# or for forty copies of a long routine, bounded by counts of copies and instructions; the account names the call that
# got no copy (the decisions are the dumps of tests/opt/budget.a68 and sites.a68, under a smaller bound by their flags)
> python3 tests/tools/copycost-check.py --ir "$(S0)/pa68ir --opt --standard rt/prelude/standard.a68"
# (X90) the library's reductions with routines known at the call: a chain of copies with the routine in place, counted in
# the dump (three simple routines for reals and one for integers: twenty copies, none for the routine with a row of
# its own; seven calls of a routine value in them, those of the larger of two in the copy of the tree).  The loop
# above runs every module test with the optimiser since X90: a module on the stack calls its continuation through a
# routine parameter, and where its routine is put in place the continuation is known and stands in place too
> python3 tests/tools/given-check.py --ir "$(S0)/pa68ir --opt --standard rt/prelude/standard.a68" --copies 20 --value-calls 7 tests/tools/reduced.a68
> $(S0)/pa68c --standard rt/prelude/standard.a68 --tune=inline-growth=154 --explain-opt -o /dev/null tests/opt/budget.a68 2>&1 | grep -Eq "call of spread in the program: no copy of the routine for the routines it is given \([1-9][0-9]* instructions more" && echo "explain-opt: the account names the call that got no copy"
> for e in pa68run pa68crun pa68nrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own $(MOD_TESTS) --jobs 16 --timeout 300 || exit 1; done
# (X95) what a bare routine reads from a slot before its declaration: with the optimiser the native text reads the slot
# as the prologue left it (the run tests take the program without the optimiser, where it tells nothing)
> for e in pa68run pa68crun pa68nrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/early_slots.a68 --jobs 1 --timeout 300 || exit 1; done
# (X129) values that share places in a frame: with the optimiser an identity read in a loop is the value of its
# declaration, which lives over the loop, and a value read through another's place lives to that reading
> for e in pa68run pa68crun pa68nrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/places_loops.a68 tests/run/places_fields.a68 tests/run/places_jumps.a68 tests/run/places_own_loop.a68 tests/run/places_jumps_body.a68 --jobs 2 --timeout 300 || exit 1; done
# (X84) the library with the optimiser, which check-lib runs without it: the bodies of its modules call routines of the
# modules, which are known there, and its kernels and maps are copied for the routines their tests give them
> for e in pa68run pa68crun pa68nrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/lib/*.a68 --jobs 8 --timeout 600 || exit 1; done
> python3 tests/tools/run-check.py --engine $(S0)/pa68run --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 tests/opt/*.a68 --jobs 32 --timeout 300
> python3 tests/tools/run-check.py --engine $(S0)/pa68crun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 tests/opt/*.a68 --jobs 32 --timeout 300
> python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 tests/opt/*.a68 --jobs 32 --timeout 300
# an A/B measurement of code generation settings (plan/x_design.md X7): AB_PROGRAM, AB_ARGS and AB_CONFIGS name the
# workload and the --cpu/--tune settings, e.g. make ab AB_CONFIGS='base= prefetch=--tune=prefetch'
# measuring the processor's settings in (doc/native.md): the tuning workloads, plus the compiler itself with TUNE_BIG=1
TUNE_ARGS ?=
tune: runtime
> $(S0)/pa68tune $(TUNE_ARGS) $(if $(TUNE_BIG),--program src/driver/pa68c.a68 --build-flags "$(ALL_PRELUDES)" --args "$(ALL_PRELUDES) -o $(S0)/tune_skel.c src/driver/pa68skel.a68")
AB_PROGRAM ?= tests/opt/basics.a68
AB_ARGS ?=
AB_CONFIGS ?= base= prefetch=--tune=prefetch
ab: runtime
> python3 tests/tools/ab-check.py --nc $(S0)/pa68nc --flags "--standard rt/prelude/standard.a68 --opt" --program $(AB_PROGRAM) --args "$(AB_ARGS)" $(AB_CONFIGS)
# the corpora and the differential with the optimiser as the variant (minutes)
check-opt-corpus: runtime $(S0)/pa68run
> python3 tests/tools/diff-check.py --engines $(S0)/pa68run $(S0)/pa68crun $(S0)/pa68nrun --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/run/corpus-allow.txt tests/c/corpus-allow.txt tests/c/diff-allow.txt \
>   --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 "--variant=--opt" --jobs 32 --timeout 600
check-diff-engines: runtime $(S0)/pa68run
> python3 tests/tools/diff-check.py --engines $(S0)/pa68run $(S0)/pa68crun $(S0)/pa68nrun --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/run/corpus-allow.txt tests/c/corpus-allow.txt tests/c/diff-allow.txt \
>   --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 --jobs 32 --timeout 600
# ---- stage 1: the compiler compiled by itself, natively (the default toolchain since L1, plan/l_design.md); the fixpoint
#      check compiles the compiler once more with stage 1 and compares the texts (the First Outcome's criterion) ----
S1          := $(O)/stage1
ALL_MODULES := rt/prelude/standard.a68 rt/prelude/ga68compat.a68 src/sysio/hosttext_pa68.a68 src/sysio/sysio.a68 src/lex/lexer.a68 src/boot/neutralize.a68 \
               src/backend/targets.a68 src/syntax/skeleton.a68 src/syntax/parser.a68 src/syntax/compilation.a68 src/sema/modes.a68 src/sema/ident.a68 \
               src/sysio/platform_pa68.a68 rt/core/bignum.a68 rt/core/numtext.a68 \
               src/sema/primitives.a68 src/sema/coerce.a68 src/sema/scope.a68 src/sema/effects.a68 src/ir/ir.a68 src/backend/cabi.a68 src/ir/lower.a68 src/ir/opt.a68 src/ir/devsubset.a68 src/ir/vecsites.a68 src/sysio/foreigncalls.a68 rt/prelude/jit_pa68.a68 rt/core/realmath.a68 rt/core/realmathl.a68 \
               src/engine/widenum.a68 src/engine/values.a68 src/engine/interp.a68 src/backend/cheader.a68 src/backend/cgen.a68 \
               src/backend/openclc.a68 src/backend/nvptx.a68 src/backend/amdmaps.a68 src/backend/dwarf.a68 src/backend/amdsysv.a68 src/backend/native.a68 src/backend/interfaces.a68 src/driver/driver.a68 src/ir/listing.a68
# (X134) the units of the standard environment among them, given with --standard where they stand
STANDARD_UNITS := rt/prelude/standard.a68 rt/prelude/ga68compat.a68 rt/prelude/jit_pa68.a68
ALL_PRELUDES := $(foreach m,$(ALL_MODULES),$(if $(filter $(m),$(STANDARD_UNITS)),--standard,--prelude) $(m))
# the one list of the compiler's modules: scripts and check tools ask for it instead of keeping a copy
# (X135) make install PREFIX=DIR: the tools under DIR/bin (the programs of the bootstrap stage, the interpreter and the
# interactive engine PA/68 builds (D108), and the wrappers, made for an installation: the runtime at ../lib/pa68 from them), the runtime under DIR/lib/pa68, the standard environment and
# the library under DIR/share/pa68 (where a tool looks for its standard prelude: ../share/pa68/prelude beside its
# directory), the skill under DIR/share/pa68/skills, the documents under DIR/share/doc/pa68.  Nothing in it names the
# build directory or the tree: the installation may move as a whole (make check-install moves one).  cpu.tune, where
# pa68tune has measured this machine in, goes beside the tools.
PREFIX ?= /usr/local
INSTALL_WRAPPERS := pa68nc pa68cc pa68nrun pa68crun pa68jrun pa68tune pa68link
.PHONY: install
install: all $(addprefix $(S1)/,$(SHIPPED_S1))
> @test -n "$(PREFIX)" || { echo "make install: PREFIX names no directory"; exit 2; }
> install -d $(PREFIX)/bin $(PREFIX)/lib/pa68 $(PREFIX)/share/pa68/prelude $(PREFIX)/share/pa68/lib $(PREFIX)/share/pa68/gdb $(PREFIX)/share/pa68/skills/pa68/reference \
>   $(PREFIX)/share/doc/pa68
> install -m 755 $(addprefix $(S0)/,$(filter-out $(SHIPPED_S1),$(PROGRAMS))) $(addprefix $(S1)/,$(SHIPPED_S1)) $(S0)/pa68devices $(PREFIX)/bin/
> for w in $(INSTALL_WRAPPERS); do \
>   sed $(RECORD_WORDS) -e 's|@RTREL@|../lib/pa68|g' -e 's|@CC@|$(CC)|g' -e 's|@TARGET@|$(PA68_TARGET)|g' -e 's|@CFLAGS@|$(PA68_CFLAGS)|g' tools/$$w.in > $(PREFIX)/bin/$$w.new \
>   && chmod 755 $(PREFIX)/bin/$$w.new && mv $(PREFIX)/bin/$$w.new $(PREFIX)/bin/$$w || exit 1; done
> if [ -f $(S0)/cpu.tune ]; then install -m 644 $(S0)/cpu.tune $(PREFIX)/bin/; fi
> install -m 644 $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68main.o $(RT)/pa68start.o $(RT)/pa68ffinames.txt $(PREFIX)/lib/pa68/
> install -m 644 rt/prelude/standard.a68 rt/prelude/ga68compat.a68 $(PREFIX)/share/pa68/prelude/
> install -m 644 $(O)/share/pa68/level $(PREFIX)/share/pa68/
> install -m 644 $(wildcard rt/lib/*.a68 rt/lib/*.a68.md) rt/lib/modules.index rt/lib/UNICODE-LICENSE.txt $(PREFIX)/share/pa68/lib/
> install -m 644 tools/pa68-gdb.py $(PREFIX)/share/pa68/gdb/
> install -m 644 skills/README.md $(PREFIX)/share/pa68/skills/
> install -m 644 skills/pa68/SKILL.md $(PREFIX)/share/pa68/skills/pa68/
> install -m 644 $(wildcard skills/pa68/reference/*.md) $(PREFIX)/share/pa68/skills/pa68/reference/
> install -m 644 README.md LICENSE THIRD-PARTY-NOTICES CHANGELOG.md ROADMAP.md $(PREFIX)/share/doc/pa68/
> for f in $$(find doc spec -name '*.md'); do install -D -m 644 $$f $(PREFIX)/share/doc/pa68/$$f || exit 1; done
.PHONY: print-modules print-standard
print-modules:
> @echo $(ALL_MODULES)
# (X134) which of them are units of the standard environment, given with --standard
print-standard:
> @echo $(STANDARD_UNITS)
# (X170b) the build's level, PA68_MARCH (the release packer asserts x86-64-v4)
.PHONY: print-march
print-march:
> @echo $(PA68_MARCH)
# sources compiled at once by a fixpoint check (six compiles each, the largest about 30 GiB)
FIXPOINT_JOBS ?= 5
STAGE1_PROGRAMS := pa68c pa68run pa68lex pa68ir
# (D108) the reference interpreter and the interactive engine that an installation ships are the ones PA/68 builds: they
# collect their storage (the bootstrap compiler's never give anything back: a kilobyte a turn of an interpreted loop).
# `make` builds them, `make install` installs them, check-shipped runs the run tests and the transcripts on them
SHIPPED_S1 := pa68run pa68i
# the stage-1 builds take the optimised IR (four clean differential runs and the fixpoints, 2026-11-07); PA68_OPT= turns it off
PA68_OPT ?= --opt
.PHONY: stage1 check-fixpoint stage1-c check-fixpoint-c
stage1: $(addprefix $(S1)/,$(STAGE1_PROGRAMS))
$(S1):
> mkdir -p $@
# (D108) a stage-1 program asks for its stack as a tool of the bootstrap stage does (src/sysio/ownstack.c): its parser
# recurses on the machine stack, and brackets nested a thousand deep take more than the 8 MiB of a shell
$(S1)/%: src/driver/%.a68 $(ALL_MODULES) $(S0)/pa68c $(S0)/pa68nc $(S0)/ownstack.o $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68main.o $(RT)/pa68start.o | $(S1)
> $(S0)/pa68nc $(ALL_PRELUDES) $(PA68_OPT) $< $(S0)/ownstack.o -o $@
# (D108) the interactive engine PA/68 builds hosts the JIT as the bootstrap one does: the runtime linked in whole and its
# symbols exported to the objects it loads (pa68nc links it first as any program; the second link makes the host from
# the object pa68nc keeps); the session's --vec switches as at stage 0 (src/sysio/vecsession.c)
$(S1)/pa68i: src/driver/pa68i.a68 $(ALL_MODULES) $(S0)/pa68c $(S0)/pa68nc $(S0)/ownstack.o $(S0)/vecsession.o $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68main.o $(RT)/pa68start.o $(RT)/pa68exports.list | $(S1)
> $(S0)/pa68nc $(ALL_PRELUDES) $(PA68_OPT) $< $(S0)/ownstack.o $(S0)/vecsession.o -o $@
> $(CC) $@.o $(S0)/ownstack.o $(S0)/vecsession.o $(RT)/pa68main.o -Wl,--whole-archive $(RT)/libpa68rt.a -Wl,--no-whole-archive $(RT)/libpa68sys.a $(RT)/pa68start.o -lm -lpthread -ldl $(ENGINE_EXPORTS) -o $@
all: $(addprefix $(S1)/,$(SHIPPED_S1)) $(S1)/pa68link
check-fixpoint: $(S1)/pa68c $(S1)/pa68ir
> python3 tests/tools/fixpoint-check.py --stage0 $(S0) --stage1 $(S1) --out $(S1)/fixpoint --jobs $(FIXPOINT_JOBS) --modules $(ALL_MODULES)
# the C path (the second compiled engine of the differential, needs a C compiler): the same programs through pa68cc,
# and the fixpoint over the C texts and IR dumps against stage 0
S1C         := $(O)/stage1-c
$(S1C):
> mkdir -p $@
$(S1C)/%: src/driver/%.a68 $(ALL_MODULES) $(S0)/pa68c $(S0)/pa68cc $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68start.o | $(S1C)
> $(S0)/pa68cc $(ALL_PRELUDES) $(PA68_OPT) $< -o $@
stage1-c: $(addprefix $(S1C)/,$(STAGE1_PROGRAMS))
check-fixpoint-c: $(S1C)/pa68c $(S1C)/pa68ir
> python3 tests/tools/fixpoint-check.py --stage0 $(S0) --stage1 $(S1C) --out $(S1C)/fixpoint --jobs $(FIXPOINT_JOBS) --modules $(ALL_MODULES)
# ---- (W1, D128) the reference interpreter for WebAssembly, the engine of the browser's page (doc/web.md) ----
# The stage-1 pa68run through C, written for the target wasm32-wasip1 (pa68c --target=wasm32-wasip1: no statement of
# x86's in the text), with the runtime core written so too, the runtime in its browser configuration (rt/c/pa68web.c in
# the place of pa68par.c, pa68ffi.c and pa68platform.c: one thread, no signal, no loader) and the system layer built for
# wasm32-wasip1, compiled and linked by wasi-sdk's clang.  web/pa68.js answers WASI from a file system in memory, in a page
# and under Node (pa68wrun, the engine of check-web).  The toolchain lies under $(WASM_DIR) (contrib/download_prerequisites
# --only wasm); `make all` and the other checks do not need it
WASM_DIR    ?= $(PREREQ)/wasm
WASI_SDK    ?= $(WASM_DIR)/wasi-sdk-35.0-x86_64-linux
WASM_CARGO  ?= RUSTUP_HOME=$(WASM_DIR)/rustup CARGO_HOME=$(WASM_DIR)/cargo $(WASM_DIR)/cargo/bin/cargo
NODE        ?= $(PREREQ)/node/node-v26.13.0-linux-x64/bin/node
WEB         := $(O)/web
WASM_CC     := $(WASI_SDK)/bin/clang --target=wasm32-wasip1
# the floating-point policy of the C path (PA68_CFLAGS: no fused contraction, no folding of the elementary functions) at
# -O2; setjmp and longjmp through WebAssembly's exceptions (wasi-sdk's libsetjmp)
WASM_CFLAGS := -std=gnu11 -O2 -w -fno-strict-aliasing -fwrapv -ffp-contract=off $(PA68_NO_BUILTINS) -mllvm -wasm-enable-sjlj
# the frames of the C text lie on a stack in the linear memory, 64 MiB; the memory grows to the 4 GiB of wasm32 at the most;
# the glue reads the stack pointer to tell that stack's end from another fault (web/pa68.js)
WASM_LDFLAGS := -Wl,-z,stack-size=67108864 -Wl,--max-memory=4294967296 -Wl,--export=__stack_pointer -Wl,--strip-debug -lsetjmp
web: $(WEB)/pa68run.wasm $(WEB)/pa68run.map $(WEB)/pa68.js $(WEB)/node-run.js $(WEB)/pa68wrun $(WEB)/page.stamp
$(WEB):
> mkdir -p $@
web-toolchain:
> @test -x $(WASI_SDK)/bin/clang || { echo "make web: no wasi-sdk in $(WASI_SDK) (contrib/download_prerequisites --only wasm)"; exit 2; }
> @test -x $(WASM_DIR)/cargo/bin/cargo || { echo "make web: no Rust toolchain in $(WASM_DIR) (contrib/download_prerequisites --only wasm)"; exit 2; }
$(WEB)/pa68run.c: src/driver/pa68run.a68 $(ALL_MODULES) $(S0)/pa68c | $(WEB)
> $(S0)/pa68c $(ALL_PRELUDES) $(PA68_OPT) --target=wasm32-wasip1 -o $@ $<
$(WEB)/rtcore.c: rt/core/rtcore.a68 rt/core/numtext.a68 rt/core/bignum.a68 rt/core/realmath.a68 rt/core/realmathl.a68 src/sysio/platform_pa68.a68 rt/prelude/standard.a68 rt/prelude/ga68compat.a68 $(S0)/pa68c | $(WEB)
> $(S0)/pa68c $(RT_PRELUDES) --runtime --target=wasm32-wasip1 -o $@.new rt/core/rtcore.a68
> grep -qxF '/* pa68 core: $(RT_CORE_UNITS) */' $@.new || { echo "the runtime core for WebAssembly does not elaborate the units the Makefile expects (RT_CORE_UNITS)"; exit 1; }
> mv $@.new $@
$(WEB)/pa68run.o: $(WEB)/pa68run.c | web-toolchain
> $(WASM_CC) $(WASM_CFLAGS) -c $< -o $@
$(WEB)/rtcore.o: $(WEB)/rtcore.c | web-toolchain
> $(WASM_CC) $(WASM_CFLAGS) -c $< -o $@
$(WEB)/pa68web.o: rt/c/pa68web.c rt/c/pa68rt.h | $(WEB) web-toolchain
> $(WASM_CC) $(WASM_CFLAGS) -I rt/c -c $< -o $@
$(WEB)/libpa68sys.a: rt/sys/Cargo.toml rt/sys/src/lib.rs rt/sys/src/gc.rs | $(WEB) web-toolchain
> cd rt/sys && $(WASM_CARGO) build --release --offline --quiet --target wasm32-wasip1 --target-dir $(WEB)/sys
> cp $(WEB)/sys/wasm32-wasip1/release/libpa68sys.a $@
# a function the C text declares with other types than its definition has links, and traps where it is called: the link
# says so in a warning, which stops the build here
$(WEB)/pa68run.wasm $(WEB)/pa68run.map &: $(WEB)/pa68run.o $(WEB)/rtcore.o $(WEB)/pa68web.o $(WEB)/libpa68sys.a
> $(WASM_CC) -O2 $^ $(WASM_LDFLAGS) -Wl,-Map=$(WEB)/pa68run.map -o $(WEB)/pa68run.wasm.new 2> $(WEB)/pa68run.wasm.log || { cat $(WEB)/pa68run.wasm.log; exit 1; }
> if grep -q "signature mismatch" $(WEB)/pa68run.wasm.log; then cat $(WEB)/pa68run.wasm.log; echo "make web: a C function is declared with other types than it has"; rm -f $(WEB)/pa68run.wasm.new; exit 1; fi
> mv $(WEB)/pa68run.wasm.new $(WEB)/pa68run.wasm
$(WEB)/pa68.js: web/pa68.js | $(WEB)
> cp $< $@
$(WEB)/node-run.js: web/node-run.js | $(WEB)
> cp $< $@
$(WEB)/pa68wrun: tools/pa68wrun.in Makefile | $(WEB)
> sed -e 's|@NODE@|$(NODE)|g' $< > $@.new && chmod 755 $@.new && mv $@.new $@
# (W1) the browser's engine under Node: the run tests, the transput tests, the library and module tests and the corpora
# as check-shipped gives them to the stage-1 interpreter, and tests/web; what the browser's configuration refuses is in
# tests/web/refused.txt, each test failing as its kind says (run-check.py --refused), and a test that passes there is said
# (W1) the check needs the WebAssembly toolchain (contrib/download_prerequisites --only wasm): where wasi-sdk's clang or
# the Rust toolchain is not there it says so and ends with 0, so that make check needs none of it (make web itself stops
# with 2); a toolchain that is there and fails fails the check
WEB_TOOLCHAIN := $(and $(wildcard $(WASI_SDK)/bin/clang),$(wildcard $(WASM_DIR)/cargo/bin/cargo))
ifeq ($(WEB_TOOLCHAIN),)
check-web:
> @echo "check-web: not tried: no WebAssembly toolchain (contrib/download_prerequisites --only wasm)"
else
check-web: web
# (X244) a long real inside a union where a long double is a binary128: all its sixteen bytes
> $(WASM_CC) $(WASM_CFLAGS) -I rt/c tests/native/box_test.c -o $(WEB)/box_test.wasm && $(NODE) $(WEB)/node-run.js $(WEB)/box_test.wasm < /dev/null
> python3 tests/tools/run-check.py --engine $(WEB)/pa68wrun --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/run/corpus-allow.txt --refused tests/web/refused.txt \
>   --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 tests/lib/*.a68 $(MOD_TESTS) tests/web/*.a68 --jobs $(CHECK_JOBS) --timeout 300
# and with the optimiser, whose map over the routines is the one DPAR FOR of the interpreter's own text (rt/c/pa68web.c runs it);
# not the refusals of a LONG COMPL and of a variable, whose first instruction of the mode the optimiser moves (forwarding)
> python3 tests/tools/run-check.py --engine $(WEB)/pa68wrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --refused tests/web/refused.txt --own tests/transput/*.a68 tests/run/real_shorter.a68 \
>   tests/web/fail_long_real.a68 tests/web/fail_long_long_real.a68 tests/web/fail_long_real_leng.a68 \
>   tests/web/fail_long_real_prelude.a68 tests/web/fail_long_real_field.a68 tests/web/fail_long_real_row.a68 \
>   tests/web/long_real_untaken.a68 --jobs $(CHECK_JOBS) --timeout 300
# every routine, operator and constant of the prelude whose modes hold a LONG real or complex, applied by a program,
# refused at the program's line with the optimiser and without it (the review of W1: LENG of a COMPL put in place)
> python3 tests/tools/weblong-check.py --engine $(WEB)/pa68wrun --jobs $(CHECK_JOBS)
# a program that uses up the engine's 4 GiB ends with status 71, whatever the length of what it makes
> python3 tests/tools/webfull-check.py --engine $(WEB)/pa68wrun --jobs $(CHECK_JOBS)
# the generators of pseudo-random numbers against the model, without the sizes that yield a LONG REAL
> python3 tests/tools/random-check.py --library --engine "$(WEB)/pa68wrun --standard rt/prelude/standard.a68" --short
endif
# ---- (W2, D128) the page in the browser (web/, doc/web.md) ----
# The page beside the engine in $(WEB), which a web server can serve as it stands: its own texts, what web/gen_page.py makes
# (the menu from web/examples, the list of the files the page loads, what every example must come to, the two pages with the
# release in every address), the standard environment and the library in an installation's places, the licence and the notices
WEB_PAGE     := page.css page.js runner.js worker.js selftest.js
WEB_HTML     := index.html selftest.html
WEB_EXAMPLES := $(wildcard web/examples/*.a68)
WEB_LIBRARY  := $(wildcard rt/lib/*.a68) rt/lib/modules.index
$(WEB)/page.stamp: $(addprefix web/,$(WEB_PAGE) $(WEB_HTML)) $(WEB)/pa68run.wasm $(WEB)/pa68.js web/gen_page.py $(wildcard web/examples/*) rt/prelude/standard.a68 rt/prelude/ga68compat.a68 $(WEB_LIBRARY) LICENSE THIRD-PARTY-NOTICES Makefile | $(WEB)
> cp $(addprefix web/,$(WEB_PAGE)) $(WEB)/
> cp LICENSE $(WEB)/LICENSE.txt && cp THIRD-PARTY-NOTICES $(WEB)/THIRD-PARTY-NOTICES.txt
> mkdir -p $(WEB)/share/pa68/prelude $(WEB)/share/pa68/lib
> cp rt/prelude/standard.a68 rt/prelude/ga68compat.a68 $(WEB)/share/pa68/prelude/
> cp $(WEB_LIBRARY) $(WEB)/share/pa68/lib/
> python3 web/gen_page.py --version $(VERSION) --out $(WEB)
> touch $@
# the page as a release carries it, $(O)/web-package/pa68-VERSION-web.tar.gz and its .sha256: the notices are held to what
# the linker put into the module; the time of its files is the commit's
web-package: web
> python3 web/pack_page.py --web $(WEB) --map $(WEB)/pa68run.map --sdk $(WASI_SDK) --version $(VERSION) --time $$(git log -1 --format=%ct 2>/dev/null || echo 0) --out $(O)/web-package
# the page's examples on the engines of the command line, as a user runs them (no --gnu), against their .out, .diag and
# .status: the same files that the page's check compares the browser's engine with
check-examples: runtime $(S0)/pa68run $(S0)/pa68jrun $(S1)/pa68run
> for e in $(S0)/pa68run $(S1)/pa68run $(S0)/pa68nrun $(S0)/pa68crun; do for f in "" " --opt"; do \
>   python3 tests/tools/run-check.py --engine $$e --prereq $(PREREQ) --no-corpus --no-gnu --flags "--standard rt/prelude/standard.a68$$f" --own $(WEB_EXAMPLES) --jobs 12 --timeout 300 || exit 1; done; done
> python3 tests/tools/run-check.py --engine $(S0)/pa68jrun --prereq $(PREREQ) --no-corpus --no-gnu --flags "--standard rt/prelude/standard.a68" --own $(WEB_EXAMPLES) --jobs 12 --timeout 300
# the page itself, as the package holds it: the files, the worker's runs and Stop under Node, and the page in a headless
# browser where WEB_BROWSER names one (a Chromium; WEB_BROWSER_SWITCHES what it needs on this machine, WEB_SHOTS a
# directory for pictures of the page)
WEB_BROWSER          ?=
WEB_BROWSER_SWITCHES ?=
WEB_SHOTS            ?=
ifneq ($(and $(WEB_TOOLCHAIN),$(wildcard $(NODE))),)
check-webpage: web-package
> $(NODE) tests/tools/webpage-check.js --package $(O)/web-package/pa68-$(VERSION)-web.tar.gz --tree . $(if $(WEB_BROWSER),--browser "$(WEB_BROWSER)") $(foreach s,$(WEB_BROWSER_SWITCHES),--browser-switch "$(s)") $(if $(WEB_SHOTS),--shots "$(WEB_SHOTS)")
else
check-webpage:
> @echo "check-webpage: not tried: no WebAssembly toolchain (contrib/download_prerequisites --only wasm), or no Node.js at $(NODE)"
endif
# (the stage-0 tools need a stack that grows with their input: the recipe shell gives it, tools/limits.sh)

# (X135) the runtime from the tools of the build directory (the wrappers name no directory: they find theirs)
RTREL := ../rt
# the compile-and-link driver and the compile-run-remove engine wrapper, instantiated from tools/*.in
# (X268) what the wrappers hold the objects of a link to: the manifest and the memory model of this build (MANIFEST and MEMORY_MODEL, below)
RECORD_WORDS = -e 's|@MANIFEST@|$(MANIFEST)|g' -e 's|@MEMORY@|$(MEMORY_MODEL)|g'
$(S0)/pa68cc: tools/pa68cc.in Makefile src/syntax/compilation.a68 | $(S0)
> sed $(RECORD_WORDS) -e 's|@RTREL@|$(RTREL)|g' -e 's|@CC@|$(CC)|g' -e 's|@TARGET@|$(PA68_TARGET)|g' -e 's|@CFLAGS@|$(PA68_CFLAGS)|g' $< > $@
> chmod +x $@
$(S0)/pa68nc: tools/pa68nc.in Makefile src/syntax/compilation.a68 | $(S0)
> sed $(RECORD_WORDS) -e 's|@RTREL@|$(RTREL)|g' -e 's|@CC@|$(CC)|g' -e 's|@TARGET@|$(PA68_TARGET)|g' -e 's|@CFLAGS@|$(PA68_CFLAGS)|g' $< > $@
> chmod +x $@
$(S0)/pa68nrun: tools/pa68nrun.in Makefile | $(S0)
> sed -e 's|@RTREL@|$(RTREL)|g' $< > $@
> chmod +x $@
# (X235) the one link of the engines with the libraries of a program (the wrappers, and the reference interpreter and the
# interactive engine for the object of a program's holes), beside the tools of both stages
$(S0)/pa68link: tools/pa68link.in Makefile | $(S0)
> sed -e 's|@CC@|$(CC)|g' -e 's|@RTREL@|../rt|g' $< > $@
> chmod +x $@
$(S1)/pa68link: tools/pa68link.in Makefile | $(S1)
> sed -e 's|@CC@|$(CC)|g' -e 's|@RTREL@|../rt|g' $< > $@
> chmod +x $@
# (X235) the names the runtime exports, which the engines that load give no linker (rt/c/pa68ffinames.h; check-generated)
.PHONY: ffinames
ffinames: $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68main.o $(RT)/pa68start.o
> python3 rt/c/gen_ffinames.py $(RT) > rt/c/pa68ffinames.h
# (X235, h15) the same names a line each, beside the runtime, for the question a compiled program's link asks: its first
# line names what it was made for (the check sum of the names, the sizes of the two archives beside it), which pa68link
# holds it to (a list that is missing or not the runtime's is told: the second review's F8)
$(RT)/pa68ffinames.txt: rt/c/pa68ffinames.h $(RT)/libpa68rt.a $(RT)/libpa68sys.a Makefile | $(RT)
> sed -n 's/^  "\(.*\)",$$/\1/p' $< > $@.names
> { echo "pa68ffinames $$(cksum < $@.names | cut -d ' ' -f 1) $$(stat -c %s $(RT)/libpa68rt.a) $$(stat -c %s $(RT)/libpa68sys.a)"; cat $@.names; } > $@
> rm -f $@.names
$(S0)/pa68jrun: tools/pa68jrun.in Makefile | $(S0)
> sed -e 's|@RTREL@|$(RTREL)|g' $< > $@
> chmod +x $@
$(S0)/pa68tune: tools/pa68tune.in Makefile | $(S0)
> sed -e 's|@RTREL@|$(RTREL)|g' $< > $@
> chmod +x $@
$(S0)/pa68crun: tools/pa68crun.in Makefile | $(S0)
> sed -e 's|@RTREL@|$(RTREL)|g' $< > $@
> chmod +x $@

# the version (ROADMAP.md, "Releases and version numbers"): written once, in src/sysio/sysio.a68; every tool and
# wrapper answers --version with its own name, that version and the release of the specification it implements
VERSION := $(shell sed -n 's/.*PUB STRING pa68_version = "\([^"]*\)".*/\1/p' src/sysio/sysio.a68)
SPECIFICATION := $(shell sed -n 's/.*PUB STRING pa68_specification = "\([^"]*\)".*/\1/p' src/sysio/sysio.a68)
# (X268) the manifest's version and the memory model, which every record names (spec/observability.md O-4.2)
MANIFEST := $(shell sed -n 's/.*PUB STRING pa68_manifest = "\([^"]*\)".*/\1/p' src/syntax/compilation.a68)
MEMORY_MODEL := $(shell sed -n 's/.*PUB STRING pa68_memory_model = "\([^"]*\)".*/\1/p' src/syntax/compilation.a68)
version:
> @echo $(VERSION)
check-version: stage0 runtime
> test -n "$(VERSION)" && grep -q "^## Release $(SPECIFICATION) " spec/foundation_specification.md
> test -n "$(MANIFEST)" && grep -q '^\*\*Manifest version:\*\* $(MANIFEST) ' spec/manifest.md || { echo "VERSION FAIL: the records say manifest $(MANIFEST), and spec/manifest.md is of another version"; exit 1; }
> test -n "$(MEMORY_MODEL)" && sed -n '/^### 8.2 /,/^### 8.3 /p' spec/manifest.md | grep -q '^The default mode is $(MEMORY_MODEL) ' || { echo "VERSION FAIL: the records say memory model $(MEMORY_MODEL), and section 8.2 of spec/manifest.md has another"; exit 1; }
> for t in $(PROGRAMS) pa68cc pa68nc pa68crun pa68nrun pa68jrun pa68tune pa68devices; do \
>   got=$$($(S0)/$$t --version); [ "$$got" = "$$t (PA/68) $(VERSION), Foundation Specification $(SPECIFICATION)" ] || { echo "VERSION FAIL: $$t says: $$got"; exit 1; }; done
> echo "version: $(VERSION), every tool says so"
# The whole check, in two halves that may run side by side (`make check-one` and `make check-two` at once: the lanes of a
# validation, doc/validation.md).  What makes that right: every target writes only files of its own in the build
# directory, the tools give every program a directory of its own, and what both halves need (stage 0, the runtime)
# is built before either starts.  check-fuzz stands in the first half: the generated programs of a validation
# (`make fuzz`), which write beside it, follow that half in its lane.  The halves are to take about the same time: a
# target is placed by what the halves take (V11: in a validation the first took 12 minutes and the second 6 until
# check-lib went to the second).
CHECKS_ONE := check-style check-version check-prelude check-generated check-dispatch check-limits check-start check-level check-baseline check-simd check-options check-skill check-codes check-library check-docs check-testlists check-writes check-ffi check-repl check-shipped check-jit check-mcts check-dwarf check-debug check-purity check-fuzz
CHECKS_TWO := check-vec check-vecfuzz check-cuda-tools check-coexec check-beside check-install check-lex check-boot check-syntax check-modes check-ident check-coerce check-qualify check-operators check-scope check-effects check-ir check-run check-self check-c check-native check-native-run check-maps check-par check-modgen check-modlife check-sep check-gc check-fp check-opt check-lib check-web check-examples check-webpage
check: $(CHECKS_ONE) $(CHECKS_TWO)
check-one: $(CHECKS_ONE)
check-two: $(CHECKS_TWO)
# the targets of the whole check, for the scripts and tools that take them one by one
print-checks:
> @echo $(CHECKS_ONE) $(CHECKS_TWO)

# ---- the house style (decision D30): every source but the lexer's regime tests is in the form pa68restyle writes ----
STYLED_SOURCES := $(wildcard src/*/*.a68 rt/prelude/transput.a68 rt/prelude/formats.a68 rt/prelude/binary.a68 rt/prelude/platform.a68 rt/prelude/modules.a68 rt/prelude/ga68compat.a68 rt/prelude/jit_pa68.a68 rt/core/*.a68 rt/c/*.a68 rt/lib/*.a68 tests/lib/*.a68 tests/lib/compiled/*.a68 tests/mod/*.a68 tests/mod/inc/*.a68 tests/mod/inc/*.a68.md tests/core/*.a68 tests/fp/*.a68 tests/opt/*.a68 tests/tune/*.a68 \
                  tests/boot/*.a68 tests/boot/*.a68.md tests/syntax/*.a68 tests/modes/*.a68 tests/ident/*.a68 tests/coerce/*.a68 tests/scope/*.a68 \
                  tests/effects/*.a68 tests/ir/*.a68 tests/ir/listing/*.a68 tests/ir/listing/*.a68.md tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 tests/web/*.a68 web/examples/*.a68 tests/c/*.a68 tests/limits/*.a68 tests/stackend/*.a68 tests/walks/*.a68 \
                  tests/sep/*/*.a68 tests/septime/*/*.a68 tests/vec/*.a68 tests/vec/mod/*.a68 tests/vec/devices/*.a68 tests/vec/offer/*.a68 tests/vec/bodies/*.a68 tests/vec/late/*.a68 tests/vec/cpath/*.a68)
check-style: $(S0)/pa68restyle
> $(S0)/pa68restyle --modes tools/restyle-modes.txt --check $(STYLED_SOURCES)
restyle: $(S0)/pa68restyle
> $(S0)/pa68restyle --modes tools/restyle-modes.txt $(STYLED_SOURCES)
# the generated prelude is what every check compiles: it must be the regeneration of its sources (2026-11-10)
check-prelude: $(S0)/pa68restyle
> python3 rt/prelude/gen_standard.py > $(S0)/standard.check.a68
> $(S0)/pa68restyle --modes tools/restyle-modes.txt $(S0)/standard.check.a68 > /dev/null
> cmp -s $(S0)/standard.check.a68 rt/prelude/standard.a68 || { echo "check-prelude: rt/prelude/standard.a68 is not the generated prelude, run make prelude"; exit 1; }
> echo "check-prelude: rt/prelude/standard.a68 is current"
# the two texts generated from the ABI text rt/c/pa68rt.h (the C backend's copy of it, the entry points of the native
# backend) are those of the header as it stands: an edit of the header that skips a generator is caught here
check-generated: $(S0)/pa68lex $(S0)/pa68ident $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68main.o $(RT)/pa68start.o
> python3 rt/c/gen_ffinames.py $(RT) > $(S0)/ffinames.check.h
> cmp -s $(S0)/ffinames.check.h rt/c/pa68ffinames.h || { echo "check-generated: rt/c/pa68ffinames.h is not what the runtime exports, run make ffinames"; exit 1; }
> python3 rt/c/gen_cheader.py $(S0)/cheader.check.a68 > /dev/null
> cmp -s $(S0)/cheader.check.a68 src/backend/cheader.a68 || { echo "check-generated: src/backend/cheader.a68 is not generated from rt/c/pa68rt.h, run rt/c/gen_cheader.py"; exit 1; }
> python3 rt/c/gen_entry.py $(S0)/pa68entry.check.c > /dev/null
> cmp -s $(S0)/pa68entry.check.c rt/c/pa68entry.c || { echo "check-generated: rt/c/pa68entry.c is not generated from rt/c/pa68rt.h, run rt/c/gen_entry.py"; exit 1; }
> echo "check-generated: the texts generated from rt/c/pa68rt.h are current"
> python3 rt/core/gen_realconsts.py --check rt/core/realmath.a68
> python3 rt/lib/gen_index.py --lex $(S0)/pa68lex --ident $(S0)/pa68ident --out $(S0)/modules.check.index rt/lib
> cmp -s $(S0)/modules.check.index rt/lib/modules.index || { echo "check-generated: rt/lib/modules.index is not what the library's modules publicize, run make libindex"; exit 1; }
> echo "check-generated: rt/lib/modules.index is current"
> python3 rt/lib/gen_index.py --lex $(S0)/pa68lex --ident $(S0)/pa68ident --out $(S0)/ownlib.check.index tests/mod/ownlib
> cmp -s $(S0)/ownlib.check.index tests/mod/ownlib/modules.index || { echo "check-generated: tests/mod/ownlib/modules.index is not what the generator writes for it"; exit 1; }
# the standard prelude is generated, then written in house style
prelude: $(S0)/pa68restyle
> python3 rt/prelude/gen_standard.py > rt/prelude/standard.a68
> $(S0)/pa68restyle --modes tools/restyle-modes.txt rt/prelude/standard.a68
# the purity classification (Foundation 9.3, plan/d_design.md D2): the artifact doc/purity.md and the module PRIMITIVES
# the effects pass consults, both generated from the prelude texts; check-purity verifies them and the verdicts
classification:
> python3 rt/prelude/gen_classification.py
check-purity: $(S0)/pa68effects
> python3 tests/tools/purity-check.py --tool $(S0)/pa68effects --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68"

# the C backend as an engine over the execute corpora (differential against the reference engine's expectations)
# (X244) no long double in a union of a C text: a C compiler may copy whatever the union holds through it, ten bytes of
# sixteen (doc/cabi.md, "A long real inside a union"); and beside the corpora, because it waits for one C compilation of two
# minutes, a large program of the C path at work: the reference interpreter PA/68 compiles through C (check-interp-c;
# named here so that make does not take the line for a make of its own, which `make -n` would run)
INTERP_C = $(MAKE) --no-print-directory check-interp-c
check-c: runtime $(S0)/ownstack.o
> python3 tests/tools/unions-check.py --self-test --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68" --need 20 --text $(RT)/rtcore.c tests/run/union_long_copies.a68 tests/run/union_long_parts.a68
> python3 tests/tools/unions-check.py --compiler "$(S0)/pa68c --opt --standard rt/prelude/standard.a68" --need 20 tests/run/union_long_copies.a68 tests/run/union_long_parts.a68
> . tools/parts.sh; part $(INTERP_C) > $(S0)/interp-c.log 2>&1; interp=$$!; \
>   part python3 tests/tools/run-check.py --engine $(S0)/pa68crun --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/c/corpus-allow.txt --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 --jobs 32 --timeout 300; corpora=$$!; \
>   wait $$corpora; corpora=$$?; wait $$interp; interp=$$?; cat $(S0)/interp-c.log; [ $$corpora = 0 ] && [ $$interp = 0 ]
> python3 tests/tools/run-check.py --engine $(S0)/pa68crun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/gc/flex_unchecked.a68 --jobs 1 --timeout 300
> python3 tests/tools/held-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68 --gnu" --need 20 tests/run/jump_in_hand.a68
> python3 tests/tools/held-check.py --compiler "$(S0)/pa68c --opt --standard rt/prelude/standard.a68 --gnu" --need 20 tests/run/jump_in_hand.a68

# (X244) the reference interpreter compiled by PA/68 through C, on the run tests: its values are united ones that hold long
# reals, names and routines, and a C compiler that carries one wrongly makes it fail at its first instructions.  Without
# debugging information the C compiler needs half the time (two minutes).  The helper that links the libraries of a
# program's holes stands beside the interpreter, as beside the tools of both stages
$(S1C)/pa68link: $(S0)/pa68link | $(S1C)
> cp $< $@
check-interp-c: $(S0)/pa68c $(S0)/ownstack.o $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68start.o $(S1C)/pa68link | $(S1C)
> $(S0)/pa68c $(ALL_PRELUDES) $(PA68_OPT) -o $(S1C)/interp.c src/driver/pa68run.a68
> python3 tests/tools/unions-check.py --need 10 --text $(S1C)/interp.c
> $(CC) $(PA68_CFLAGS) -g0 $(S1C)/interp.c $(S0)/ownstack.o $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68start.o -lm -lpthread -ldl -o $(S1C)/interp
> python3 tests/tools/run-check.py --engine $(S1C)/interp --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/*.a68 --jobs 12 --timeout 300

# self-application: the compiler's own sources through its front end, the interpreted parser
check-self: $(S0)/pa68ir $(S0)/pa68run $(S0)/pa68parse
> python3 tests/tools/self-check.py --build $(S0) --modules $(ALL_MODULES)
# the interpreted compiler and engine against the compiled tools (minutes)
check-self-run: $(S0)/pa68ir $(S0)/pa68run $(S0)/pa68parse
> python3 tests/tools/self-check.py --build $(S0) --run --modules $(ALL_MODULES)

# (X171) maps: FOR loops whose turns are independent (OPT.map_classes), written packed by the native emitter (AMDMAPS) at
# every level: which loops of tests/simd/maps.a68 are packed and in which form (packs-check), what instructions a level's
# texts hold (levels-check, over the programs of tests/simd and tests/run), the programs of tests/simd on every engine and
# at every level with and without the optimiser, the parallel loop of maps under the collector's stress mode at 1, 4 and
# 128 workers, the level of a build (a copy of the compiler beside a share/pa68/level of its own: generic is that level),
# x86-64-v4 where the file is missing (D105, its second addendum: the floor is then v4, and a compilation for zen5 has no
# start check), the start check of a program compiled for a level above the build's (the copy at x86-64-v3, linked
# without the build's own floor check, which runs first and would answer for a build of v4; PA68_ISA lowers the
# processor's level, x170), and what a map gains against its scalar twin (mapcost-check).  The AVX-512 forms run where
# the processor has x86-64-v4 (the start check says so otherwise).  Its programs are made in $(O)/maps: an object in
# stage0 or rt is the build's (x170's floor-check makes them again for the other level)
check-maps: $(S0)/pa68c $(S0)/pa68run $(S0)/pa68i runtime
> mkdir -p $(O)/maps
> python3 tests/tools/levels-check.py --self-test --compiler x --level x86-64
> for c in x86-64:SSE2 x86-64-v3:AVX2 x86-64-v4:AVX2 zen5:AVX-512; do for o in "" "--opt"; do \
>   python3 tests/tools/packs-check.py --form $${c#*:} --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --cpu=$${c%%:*} $$o" tests/simd/maps.a68 || exit 1; done; done
> mkdir -p $(O)/maps/lvl/bin $(O)/maps/lvl/share/pa68 && cp $(S0)/pa68c $(O)/maps/lvl/bin/pa68c && ln -sfn $(CURDIR)/rt/prelude $(O)/maps/lvl/share/pa68/prelude
> printf 'x86-64\n' > $(O)/maps/lvl/share/pa68/level && python3 tests/tools/packs-check.py --form SSE2 --compiler "$(O)/maps/lvl/bin/pa68c --native" tests/simd/maps.a68
> printf 'x86-64-v4\n' > $(O)/maps/lvl/share/pa68/level && python3 tests/tools/packs-check.py --form AVX2 --compiler "$(O)/maps/lvl/bin/pa68c --native" tests/simd/maps.a68
> rm -f $(O)/maps/lvl/share/pa68/level && $(O)/maps/lvl/bin/pa68c --native --cpu=zen5 tests/simd/maps_par.a68 -o $(O)/maps/nolevel.s < /dev/null \
>   && if grep -q level_check $(O)/maps/nolevel.s; then echo "check-maps: without a level file the build is taken below x86-64-v4"; exit 1; fi
> printf 'x86-64-v3\n' > $(O)/maps/lvl/share/pa68/level && python3 tests/tools/packs-check.py --form AVX2 --compiler "$(O)/maps/lvl/bin/pa68c --native" tests/simd/maps.a68
> python3 tests/tools/levels-check.py --jobs 16 --level x86-64 --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --cpu=x86-64" tests/simd/*.a68 tests/run/*.a68
> python3 tests/tools/levels-check.py --jobs 16 --level x86-64-v3 --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --cpu=x86-64-v3" tests/simd/*.a68 tests/run/*.a68
> for c in x86-64-v4 zen5; do python3 tests/tools/levels-check.py --jobs 16 --level x86-64-v4 --no-legacy --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --cpu=$$c" tests/simd/*.a68 tests/run/*.a68 || exit 1; done
> $(O)/maps/lvl/bin/pa68c --native --cpu=zen5 tests/simd/maps_par.a68 -o $(O)/maps/v4.s < /dev/null && grep -q level_check $(O)/maps/v4.s \
>   && $(CC) -c $(O)/maps/v4.s -o $(O)/maps/v4.o && $(CC) $(O)/maps/v4.o $(RT)/pa68main.o $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(O)/maps/v4
> PA68_ISA=avx2 $(O)/maps/v4 > $(O)/maps/v4.out 2> $(O)/maps/v4.err < /dev/null; st=$$?; \
>   if [ $$st = 70 ] && grep -qx "pa68: error F-implementation: the program was compiled for x86-64-v4 and the processor has x86-64-v3" $(O)/maps/v4.err && [ ! -s $(O)/maps/v4.out ]; \
>   then echo "check-maps: a program for x86-64-v4 on a processor of x86-64-v3 ends with status 70 and says why"; \
>   else echo "check-maps: the start check of a program for x86-64-v4 failed (status $$st)"; cat $(O)/maps/v4.err; exit 1; fi
> for e in pa68run pa68i pa68crun pa68jrun; do \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 \
>     --own tests/simd/*.a68 --jobs 4 --timeout 600 || exit 1; done
> levels="x86-64 x86-64-v3"; if $(O)/maps/v4 > /dev/null 2>&1 < /dev/null; then levels="$$levels zen5"; else echo "check-maps: this processor has no x86-64-v4: the AVX-512 forms are not run"; fi; \
>   for c in $$levels; do for o in "" "--opt"; do \
>     python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --cpu=$$c $$o" \
>       --gnu-prelude rt/prelude/ga68compat.a68 --own tests/simd/*.a68 --jobs 4 --timeout 600 || exit 1; done; done
> for w in 1 4 128; do for o in "" "--opt"; do PA68_GC=stress PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus \
>   --flags "--standard rt/prelude/standard.a68 $$o" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/simd/maps_par.a68 --jobs 1 --timeout 600 || exit 1; done; done
> python3 tests/tools/mapcost-check.py --nc "$(S0)/pa68nc --standard rt/prelude/standard.a68" --pa68c "$(S0)/pa68c --native --standard rt/prelude/standard.a68"
# (X171c) REAL homes: stored before every call and taken again behind it, in their slots while a map runs, their slots named
# nowhere else (homes-check, from the native text at the build's level and at x86-64-v3, with and without the optimiser);
# the routines of tests/simd/homes.a68 that are about homes have them; the run tests with the GNU names as run-check gives them (a refusal that its test does not
# expect fails the check)
> for c in generic x86-64-v3; do for o in "" "--opt"; do python3 tests/tools/homes-check.py --jobs 16 \
>   --compiler "$(S0)/pa68c --native --gnu --standard rt/prelude/standard.a68 --standard rt/prelude/ga68compat.a68 --cpu=$$c $$o" \
>   tests/simd/*.a68 tests/run/*.a68 || exit 1; done; done
> for c in generic x86-64-v3; do python3 tests/tools/homes-check.py --expect tests/simd/homes.homes \
>   --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --cpu=$$c --opt" tests/simd/homes.a68 tests/simd/homes_calls.a68 tests/simd/homes_rare.a68 tests/simd/homes_beyond.a68 || exit 1; done
# (X187) ENTIER and ROUND in place call nothing that returns: the loops of homes_whole.a68 keep their variables in homes,
# with the overflow check (its failure leaves the routine for good) and without it
> for c in generic x86-64-v3; do for k in none,bounds none,bounds,overflow; do python3 tests/tools/homes-check.py --expect tests/simd/homes.homes \
>   --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --cpu=$$c --opt --check=$$k" tests/simd/homes_whole.a68 || exit 1; done; done
# uses that do not run at every turn of a loop with a call at every turn (a rare branch, an inner loop of no turns, one
# read a turn) get no home, with the optimiser and without it (parameters are slots there): the review's F1 and F2
> for c in generic x86-64-v3; do python3 tests/tools/homes-check.py --expect tests/simd/homes_noopt.homes \
>   --compiler "$(S0)/pa68c --native --standard rt/prelude/standard.a68 --cpu=$$c" tests/simd/homes_rare.a68 || exit 1; done
# a module's variable that its elaboration works on in a loop, read later by a routine of the module: no home, with the
# optimiser (homes come only with it; the module test of check-lib runs without it, also on the session, which takes no --opt)
> for c in generic x86-64-v3; do python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus \
>   --flags "--standard rt/prelude/standard.a68 --cpu=$$c --opt" --own tests/mod/homes_module.a68 --jobs 1 --timeout 600 || exit 1; done
check-run: $(S0)/pa68run
> python3 tests/tools/run-check.py --engine $(S0)/pa68run --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/run/corpus-allow.txt --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 --jobs $(CHECK_JOBS)

# (X253) five tools of the bootstrap stage in a build of their own that counts the basic blocks they pass (tests/native/blocks.c), for
# the checks that bound how much work a tool does: a count is the same beside any load, a time is not.  The rules are
# this Makefile's, with a directory and flags of their own; check-limits alone makes it, so that no two targets that run
# side by side write there
COUNTED := pa68coerce pa68scope pa68effects pa68ir pa68c
counted: $(O)/counted/blocks.o
> $(MAKE) -j8 O=$(O)/counted PREREQ=$(PREREQ) GA68FLAGS="$(GA68FLAGS) -fsanitize-coverage=trace-pc -Wl,$(O)/counted/blocks.o -Wl,--wrap=memcpy,--wrap=memmove,--wrap=memset" $(addprefix $(O)/counted/stage0/,$(COUNTED))
$(O)/counted/blocks.o: tests/native/blocks.c
> mkdir -p $(O)/counted
> rm -f $(addprefix $(O)/counted/stage0/,$(COUNTED))
> $(CC) -std=gnu11 -O1 $(PA68_ARCH) -c tests/native/blocks.c -o $(O)/counted/blocks.o

# the interactive engine (X6, plan/x6_design.md): transcripts of sessions
# (the stage-0 engine's stack grows with the session it compiles: the limit is raised as the wrappers do)
# the limits themselves: a recursion without an end under a small stack, and an allocation without an end under a
# small data limit (one worker: the limit counts the address space the workers reserve), end by themselves on every
# engine (tools/limits.sh), on the engines with the runtime as the failure `resource exhaustion` with the text
# beside the program (manifest 10; also a recursion in a parallel constituent and in the units of a DPAR, and memory
# refused to the system layer itself: tests/native/exhaust_test.c); the watcher of the check tools ends a program by
# the memory it has in use, tried on programs that hold memory and then on the allocation without an end, four
# workers, no data limit, on every engine (tests/tools/limited.py); it comes before every check that compiles the
# run tests
# (X76) how often a program asks the system to write: the finished lines of an output that is no terminal wait for a block
check-writes: runtime $(S0)/pa68run $(S0)/pa68i $(S0)/pa68jrun
> $(CC) -std=gnu11 -O1 $(PA68_ARCH) -shared -fPIC tests/native/countwrites.c -o $(RT)/libcountwrites.so
> for c in pa68nc pa68cc; do python3 tests/tools/writes-check.py --compiler "$(S0)/$$c --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --shim $(RT)/libcountwrites.so || exit 1; done
# (X260) the end of a program while another thread writes its lines out: every end of the system layer alone, beside a thread
# that a full pipe keeps in its write; and programs on every engine whose workers' writes are made slow
> $(CC) $(PA68_CFLAGS) tests/native/ends_test.c $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/ends_test && $(RT)/ends_test
> $(CC) -std=gnu11 -O1 $(PA68_ARCH) -shared -fPIC tests/native/slowwrites.c -o $(RT)/libslowwrites.so
> python3 tests/tools/ends-check.py --build $(O) --shim $(RT)/libslowwrites.so
# (X151) and when it reads: a named pipe and the standard input by its name read line by line on every engine, a constituent beside a read that waits, a long file read in a window
> python3 tests/tools/pipes-check.py --build $(O)
# (X213, D118) a routine for the end of a stream that yields TRUE: the end is asked of the descriptor again, a pipe and a
# terminal whose input comes while the routine runs are read on, and where nothing came the program fails
> python3 tests/tools/mended-check.py --build $(O)
# (X86) the engines of the rows check (tests/tools/rows-check.py); and trims drawn without quotas, where the model of the
# generator says what each must do: make fuzz-trims SEED=n COUNT=n
ROWS_NATIVE = --compiler e3="$(S0)/pa68nc --standard rt/prelude/standard.a68" --compiler e3opt="$(S0)/pa68nc --opt --standard rt/prelude/standard.a68" \
  --runner e4="$(S0)/pa68jrun --standard rt/prelude/standard.a68"
ROWS_ENGINES = --interpreter e1="$(S0)/pa68run --standard rt/prelude/standard.a68" \
  --compiler e2="$(S0)/pa68cc --standard rt/prelude/standard.a68" --compiler e2opt="$(S0)/pa68cc --opt --standard rt/prelude/standard.a68" $(ROWS_NATIVE)
fuzz-trims: $(S0)/pa68run $(S0)/pa68i $(S0)/pa68jrun runtime
> mkdir -p $(FUZZ_OUT)
> python3 tests/tools/trims-gen.py tests/rows/trims.a68 --random $(COUNT) --seed $(SEED) > $(FUZZ_OUT)/trims.cases
> python3 tests/tools/rows-check.py --jobs 24 $(ROWS_ENGINES) tests/rows/trims.a68 $(FUZZ_OUT)/trims.cases
# what the start of a program costs (X96, doc/native.md): the constants of the mathematical routines are the numbers
# meant; the compiler's rule for what a runtime core holds and elaborates, on small cores (tests/core) and on the
# core itself; the runtime's reader of the platform record against a model on generated systems; and the page
# faults, the storage and the time of a program that does nothing, prints a line, accesses a library module, is made of
# modules compiled apart, natively and through C
check-start: runtime $(S0)/pa68run
> python3 tests/tools/realconsts-check.py --self-test
> python3 tests/tools/realconsts-check.py rt/core/realmath.a68
> python3 tests/tools/core-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68" --cc "$(CC) $(PA68_RT_CFLAGS)" --rt $(RT) --include rt/c --core $(RT)/rtcore.c --units "$(RT_CORE_UNITS)" tests/core
> $(CC) $(PA68_CFLAGS) tests/native/platform_test.c -o $(RT)/platform_test
> python3 tests/tools/platform-check.py --reader $(RT)/platform_test --count 400 --system --program tests/run/platform_values.a68 --engine "$(S0)/pa68run --standard rt/prelude/standard.a68" --engine "$(S0)/pa68crun --standard rt/prelude/standard.a68" --engine "$(S0)/pa68nrun --standard rt/prelude/standard.a68" --engine "$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" --engine "$(S0)/pa68jrun --standard rt/prelude/standard.a68"
> python3 tests/tools/startcost-check.py --nc "$(S0)/pa68nc --standard rt/prelude/standard.a68" --cc "$(S0)/pa68cc --standard rt/prelude/standard.a68" --trivial-cc "$(CC)"
# (X135) make install into a scratch prefix, the installation moved, the README's first program by every tool from
# there; nothing of the build or the tree opened (tests/tools/install-check.py; its scratch lies outside both).
# PA68_GLIBC: a build for the system it is made on alone may name that system's version
PA68_GLIBC ?= 2.39
check-install: stage0 runtime $(addprefix $(S1)/,$(SHIPPED_S1))
> python3 tests/tools/install-check.py --build $(O) --make $(MAKE) --programs "$(PROGRAMS)" --shipped "$(SHIPPED_S1)"
# (X315) the oldest GNU C Library that what is installed runs with and links with
> python3 tests/tools/glibc-check.py --most $(PA68_GLIBC) --self-test --cc "$(CC)" $(addprefix $(S0)/,$(filter-out $(SHIPPED_S1),$(PROGRAMS))) $(addprefix $(S1)/,$(SHIPPED_S1)) $(S0)/pa68devices \
>   --archives $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68main.o $(RT)/pa68start.o
# (X194) the library where it is named through links: compiled through a link to the build's library, found with -I,
# PA68_LIB and in a session through one, in the build reached through a link, beside a prelude given through a link,
# under a name that is no UTF-8; a module outside it that applies a kernel refused through a link, through a path that
# begins with the library's directory, in a session among links named like its inputs, and through a link swapped when
# its text is closed (tests/native/swaplink.c); both stages' HOSTTEXT
> $(CC) -std=gnu11 -O1 $(PA68_ARCH) -shared -fPIC tests/native/swaplink.c -o $(RT)/libswaplink.so
> python3 tests/tools/liblink-check.py --build $(O) --stage1 $(S1) --shim $(RT)/libswaplink.so
# (X194) how the bootstrap stage decides it over bytes (wholefile.c), every block of the C library filled
> rm -rf $(S0)/library_test.d && mkdir -p $(S0)/library_test.d && $(CC) $(PA68_CFLAGS) tests/native/library_test.c $(S0)/wholefile.o -o $(S0)/library_test && $(S0)/library_test $(S0)/library_test.d
STACKEND_PROGRAMS = recursion_frame recursion_frame_args recursion_frame_thunk
STACKEND_ALL = tests/stackend/future_awaited.a68 tests/stackend/dpar_for.a68 tests/stackend/notes.a68 tests/stackend/dpar_both.a68 tests/stackend/path_cut.a68
# (X210, D117) the stacks a program asks for: on the reference interpreter (its depth of calls) and the compiled engines
STACKEND_ALL += tests/stackend/main_pragmat.a68 tests/stackend/fail_main_pragmat.a68 tests/stackend/task_pragmat.a68 tests/stackend/fail_task_pragmat.a68 tests/stackend/floor.a68
STACKEND_COMPILED = tests/stackend/future_lost.a68 tests/stackend/dpar_select.a68 tests/stackend/lost_text.a68
STACKEND_ONE = tests/stackend/nested_end.a68
check-limits: stage0 runtime $(addprefix $(S1)/,$(SHIPPED_S1)) counted
> python3 tests/tools/limited.py --self-test
# (X253) and what the checks that bound a cost stand on: the counter of instructions on stretches of known length (tests/native/steps.c,
# tests/tools/steps.py), and the rule for a figure that only a clock can give (tests/tools/timed.py)
> python3 tests/tools/steps.py --self-test
> python3 tests/tools/timed.py --self-test
# (X137) the matrix ends a step with its whole group at its limit (the nightly once left a checker running)
> python3 tests/tools/matrix.py --self-test
# (X244) a recipe that runs parts side by side and is interrupted ends them, and what they started (tools/parts.sh)
> python3 tests/tools/parts-check.py
# (V12) a harness runs a tool once more where the system's assembler refused the C compiler's text, as where the tool died on
# itself, and never where the native engine's own text is refused (a `cc` that refuses first on the PATH)
> python3 tests/tools/flake-check.py --build $(S0) --prereq $(PREREQ)
> $(CC) $(PA68_CFLAGS) tests/native/exhaust_test.c $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/exhaust_test
> $(RT)/exhaust_test 2> $(RT)/exhaust_test.err; st=$$?; if [ $$st = 71 ] && grep -q "F-resource-exhaustion: out of memory" $(RT)/exhaust_test.err; then echo "limits: memory refused to the system layer: the failure resource exhaustion"; \
>   else echo "LIMITS FAIL memory refused to the system layer: status $$st"; cat $(RT)/exhaust_test.err; exit 1; fi
# (X203) where a stack ends: a fault is the end of a stack only in the guard of the stack in use, every other fault is
# the system's (tests/native/stackend_test.c), and native frames, task frames and stack arguments of more than 64 KiB
# are taken page by page from the top down: their text, and runs under 32 stack limits that put the end of the stack
# at every place of the pattern their frames make (tests/tools/stackend-check.py).  The programs with stack arguments
# and task frames of 2 MiB are compiled here alone: the stage-0 compiler takes 5 and 10 GB for them, and more than
# 256 MiB of stack for the second, as main's did (it writes a copy of such a value a word a line); into a directory of
# their own, which check-level's floor does not take for the build's objects
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/stackend_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/stackend_test
> mkdir -p $(RT)/stackend && for p in $(STACKEND_PROGRAMS); do $(S0)/pa68nc --standard rt/prelude/standard.a68 tests/limits/$$p.a68 -o $(RT)/stackend/$$p || exit 1; done
> python3 tests/tools/stackend-check.py $(RT)/stackend_test $(foreach p,$(STACKEND_PROGRAMS),--native $(RT)/stackend/$(p))
# (X203b, D115) the end of a stack in a task is the task's failure: the programs of tests/stackend under a stack of
# 128 MiB (a soft limit, and PA68_STACK_KB for the tools: the main thread's recursions end there) on the reference
# interpreter (those whose loops are short) and on the compiled engines at 1, 4 and 128 workers; the recursion through
# DPAR clauses to the end (nested_end) at one worker only (at four a deep recursion through DPAR clauses takes minutes:
# ROADMAP); stress.a68 under the collector's stress mode; and the pool's report asks that an idle worker ran the lost
# future to the end of its stack
> ulimit -S -s 131072; PA68_STACK_KB=131072 python3 tests/tools/run-check.py --engine $(S0)/pa68run --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>   --own $(STACKEND_ALL) $(STACKEND_ONE) --jobs 4 --timeout 600
> ulimit -S -s 131072; for e in pa68crun pa68nrun pa68jrun; do PA68_WORKERS=1 PA68_STACK_KB=131072 python3 tests/tools/run-check.py \
>   --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --own $(STACKEND_ONE) --jobs 1 --timeout 600 || exit 1; done
> ulimit -S -s 131072; for w in 1 4 128; do for e in pa68crun pa68nrun pa68jrun; do echo "== $$e, PA68_WORKERS=$$w"; PA68_WORKERS=$$w PA68_STACK_KB=131072 python3 tests/tools/run-check.py \
>   --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --own $(STACKEND_ALL) $(STACKEND_COMPILED) --jobs 5 --timeout 600 || exit 1; done; done
> ulimit -S -s 131072; for w in 1 4 128; do for e in pa68crun pa68nrun; do echo "== $$e, PA68_WORKERS=$$w, PA68_GC=stress,poison"; PA68_GC=stress,poison PA68_WORKERS=$$w PA68_STACK_KB=131072 \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --own tests/stackend/stress.a68 --jobs 1 --timeout 600 || exit 1; done; done
> ulimit -S -s 131072; for w in 4 128; do for e in pa68crun pa68nrun; do PA68_STACK_KB=131072 python3 tests/tools/pool-check.py --engine $(S0)/$$e --flags "--standard rt/prelude/standard.a68" \
>   --workers $$w --need ended tests/stackend/future_lost.a68 || exit 1; done; done
> python3 tests/tools/limits-check.py --engine e1="$(S0)/pa68run --standard rt/prelude/standard.a68" --engine e2="$(S0)/pa68crun --standard rt/prelude/standard.a68" \
>   --engine e3="$(S0)/pa68nrun --standard rt/prelude/standard.a68" --engine e3opt="$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" \
>   --engine e4="$(S0)/pa68jrun --standard rt/prelude/standard.a68" --watch tests/limits/allocation.a68 --watch-gib 2 \
>   --exhaustion e2,e3,e3opt,e4 --tasks tests/limits/recursion_par.a68 --tasks tests/limits/recursion_task.a68 \
>   --tasks tests/limits/recursion_frame.a68 --tasks tests/limits/recursion_frame_task.a68 --tasks tests/limits/recursion_frame_par.a68 \
>   --exhaustion-on e1=tests/limits/recursion.a68 --exhaustion-on e1=tests/limits/recursion_vec.a68 --exhaustion-on e1=tests/limits/recursion_par.a68 \
>   tests/limits/recursion.a68 tests/limits/allocation.a68 tests/limits/recursion_vec.a68
# (X188) the reference interpreter's depth of calls: PA68_CALL_DEPTH, a constituent's line, an input of a session that fails
> python3 tests/tools/calldepth-check.py --interp $(S0)/pa68run --session $(S0)/pa68i --standard rt/prelude/standard.a68
# (X210, D117) the sizes of the stacks: one rule of a size for the compiler and the runtime, the shell's limit, the size as
# the code's (the guard not counted), the variables over the pragmats, the workers' stacks, the sessions, the
# interpreter's depth only raised, the tools reading neither variable for themselves (tests/tools/stacks-check.py)
> python3 tests/tools/stacks-check.py --build $(S0) --stage1 $(S1) --standard rt/prelude/standard.a68
# (X210, the review's F1) jumps between stacks of every size: the programs that jump out of constituents and stop in
# them, with the user task on a stack of its own and constituents' stacks small enough to lie above it or in holes
# below it (the checked longjmp of the fortified sources ended them with status 134; 1M happened not to)
> for t in 256K 512K 2M; do for e in pa68nrun pa68crun pa68jrun; do PA68_MAIN_STACK=64M PA68_TASK_STACK=$$t python3 tests/tools/run-check.py \
>   --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 \
>   --own tests/run/par_jump.a68 tests/run/par_stop.a68 tests/run/foreign_blocking_left.a68 tests/run/foreign_blocking_par.a68 tests/run/stack_par_jump.a68 \
>   tests/run/par_jump_reap.a68 --jobs 6 --timeout 300 || exit 1; done; done
# (X172c) the layer of devices asks first at a fault, and must leave the end of the stack to the runtime also with a device attached
> PA68_VEC=sim:tests/vec/records/m2.rec PA68_VEC_MEMORY=8M PA68_VEC_TUNE=attach=wait PA68_VEC_CACHE=off PA68_DEVICES=$(S0)/pa68devices \
>   python3 tests/tools/limits-check.py --engine e3="$(S0)/pa68nrun --standard rt/prelude/standard.a68" --engine e3opt="$(S0)/pa68nrun --opt --standard rt/prelude/standard.a68" \
>   --engine e4="$(S0)/pa68jrun --standard rt/prelude/standard.a68" --exhaustion e3,e3opt,e4 tests/limits/recursion_vec.a68
# (X86) rows that cannot be had, and rows without elements whose bounds lie far apart: every maker that takes bounds or a count
# from the program, every form of a trim, such rows through whatever forms a length, and rows with elements that end at the
# largest integer, walked whole, on every engine (tests/tools/rows-check.py; the table of the rows without elements again
# under the collector's stress mode); the table of the trims is what the model of its generator says
# (tests/tools/trims-gen.py); and in the texts of the runtime core, the prelude and the library no number of elements is
# formed as UPB x - LWB x and no row is trimmed whole or to another lower bound without a comparison first
# (tests/tools/lengths-check.py)
> python3 tests/tools/lengths-check.py --self-test
> python3 tests/tools/lengths-check.py --allow tests/tools/lengths-allow.txt rt/core rt/prelude rt/lib
> python3 tests/tools/trims-gen.py tests/rows/trims.a68 --verify tests/rows/trims.cases
> python3 tests/tools/rows-check.py --jobs 24 $(ROWS_ENGINES) tests/rows/beyond.a68 tests/rows/beyond.cases tests/rows/trims.a68 tests/rows/trims.cases tests/rows/flat.a68 tests/rows/flat.cases \
>   tests/rows/ends.a68 tests/rows/ends.cases
> PA68_GC=stress,poison python3 tests/tools/rows-check.py --jobs 24 $(ROWS_NATIVE) tests/rows/flat.a68 tests/rows/flat.cases
# (X251) ELEM of bits is a subscript (RR 10.2.3.8.k): a place outside the width fails at the formula, at every size, on every
# engine; so does ELEM of bytes, and bytes pack and bits pack of more than the width (RR 10.2.3.9.b, c, 10.2.3.8.l)
> python3 tests/tools/rows-check.py --jobs 24 $(ROWS_ENGINES) tests/rows/elem.a68 tests/rows/elem.cases tests/rows/bytes.a68 tests/rows/bytes.cases tests/rows/bits.a68 tests/rows/bits.cases \
>   tests/rows/nil.a68 tests/rows/nil.cases
# (X91) the tools as a user starts them, under the stack limit of a shell and not of these recipes: the rule of
# src/sysio/ownstack.c on a program linked with that object, the object in every program of the stage, the compiler
# alone on native text, and the lines of the README's first program as they stand there
> $(CC) $(PA68_CFLAGS) tests/native/ownstack_test.c $(S0)/ownstack.o -o $(RT)/ownstack_test
> python3 tests/tools/byhand-check.py --build $(O) --programs "$(PROGRAMS)" --shipped "$(SHIPPED_S1)" --unit $(RT)/ownstack_test --readme README.md
# (X134) the standard environment beside the tool: none there, a directory beyond ASCII, a link, the library, --gnu
> python3 tests/tools/installed-check.py --tool $(S0)/pa68run --repo .
# (X98) how the tools of the stage read their texts: the module HOSTTEXT against the bootstrap compiler's library on
# files made for it (tests/native/hosttext_probe.a68, compiled by the bootstrap compiler with the module's objects),
# and the calls of read of every program of the stage, counted before the C library (tests/native/countreads.c): no
# text a byte a system call
> $(CC) -std=gnu11 -O1 $(PA68_ARCH) -shared -fPIC tests/native/countreads.c -o $(RT)/libcountreads.so
> $(GA68) $(GA68FLAGS) -I$(S0) tests/native/hosttext_probe.a68 $(S0)/hosttext.o $(S0)/wholefile.o -o $(RT)/hosttext_probe
> python3 tests/tools/reads-check.py --build $(O) --programs "$(PROGRAMS)" --probe $(RT)/hosttext_probe --shim $(RT)/libcountreads.so
# (X114) a file that tells no size is read to its end and a directory is refused: every tool of the stage on the
# standard input given by its name (a pipe), a named pipe, a long text through a pipe, a file of /proc, an empty file
# and a directory, and the module finder beside a directory of a module's file name (tests/tools/unsized-check.py)
> python3 tests/tools/unsized-check.py --build $(O)
# (X121, D73) a program whose output cannot be written receives the system's error: its standard output a device
# without space, on every engine, at the end of the run and at a write (more than the 64 KiB the compiled engines hold,
# a read, a call of a C function in between), through the Report's transput and the POSIX layer; and once more where
# the output can be written (tests/tools/fullout-check.py; a book and a file on such a device: tests/run/fail_*_full.a68)
> python3 tests/tools/fullout-check.py --build $(O)
# (X99) what a tool of the stage asks of the system for a compilation: the page faults and the largest resident set of
# every tool against bounds a kibibyte of the texts given, on a program of one line, on one of three hundred, with
# modules found, in a session and on the runtime core (tests/tools/toolcost-check.py: a program of the bootstrap
# compiler copies what it hands on and gives nothing back, and the system time of a check is these faults); a text
# written from where it stands, against the bootstrap compiler's library on texts made for it, every character
# there is among them (tests/native/hosttext_put_probe.a68, tests/tools/heldtext-check.py); every tool that writes a
# text file where the text cannot be written, and where the system takes it in pieces: it says so, or goes on until
# the text is whole (tests/tools/cannotwrite-check.py, with the answers of the system made to order by
# tests/native/shapewrites.c; the block itself asked directly by tests/native/wholefile_test.c); and the unit of a
# position where a text ends (tests/tools/positions-check.py)
> python3 tests/tools/toolcost-check.py --build $(O) --core "$(RT_PRELUDES) --runtime rt/core/rtcore.a68"
# (X173) what the front end's lookups cost as a program grows: four times the text in less than six times the work
# (tests/tools/lookupcost-check.py; a scan of every entry, as the lookups were until X173, grows with its square)
> python3 tests/tools/lookupcost-check.py --counted $(O)/counted/stage0
# (X175) what the listing adds to a compilation of the compiler: page faults, resident set, work, against bounds
> python3 tests/tools/listcost-check.py --counted $(O)/counted/stage0
# (X188) what a mode built of 2 ** 28 parts costs where it is spelled, and what a refused program costs behind its error
> python3 tests/tools/spellcost-check.py --build $(O) --tree $(CURDIR)
> $(CC) -std=gnu11 -O1 $(PA68_ARCH) -shared -fPIC tests/native/shapewrites.c -o $(RT)/libshapewrites.so
> $(CC) -std=gnu11 -O1 tests/native/wholefile_test.c $(S0)/wholefile.o -o $(RT)/wholefile_test
> mkdir -p $(RT)/wholefile_test.d && $(RT)/wholefile_test $(RT)/wholefile_test.d
> $(GA68) $(GA68FLAGS) -I$(S0) tests/native/hosttext_put_probe.a68 $(S0)/hosttext.o $(S0)/wholefile.o -o $(RT)/hosttext_put_probe
> python3 tests/tools/heldtext-check.py --probe $(RT)/hosttext_put_probe --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68" --shim $(RT)/libshapewrites.so
> python3 tests/tools/cannotwrite-check.py --build $(O) --shim $(RT)/libshapewrites.so
> python3 tests/tools/positions-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68
# (X92) the overview of the switches (doc/options.md) against the drivers: which tool takes which switch, the names of
# the checks, the tuning items, the processors and targets, both ways; and the document's command lines run as they stand
# (X170, X170b) the processor's level: its decision from cpuid's words and XCR0, this machine against /proc/cpuinfo,
# PA68_ISA lowering it (tests/native/isa_test.c); the instructions of every object and program of the build and of an
# installation made from it against the build's level, function by function, but where a rule of BASELINE_RULES
# says why (tests/tools/baseline-check.py, first on objects compiled here for each level); and the start check of
# every program under PA68_ISA (tests/tools/floor-check.py)
# Where a function of a build may hold instructions beyond the build's level, or must stay below it, and why (the first
# rule a name matches decides):
#   pa_start_...: the start check (rt/c/pa68start.c), which runs on any processor: level 0 in every build;
#   compiler_builtins' fma_with_fma4 and fmaf_with_fma4: Rust's standard library, shipped for the baseline, takes
#     AMD's FMA4 forms of fma and fmaf only where cpuid announces FMA4 (select_once in libm's arch/x86/fma.rs), an
#     extension of no level;
# and in a baseline build
#   memchr's AVX2 searches (memchr::arch::x86_64::avx2, in the standard library's backtraces) and compiler_builtins'
#     fma_with_fma and fmaf_with_fma: the same library takes them only where cpuid announces AVX2 or FMA
#   and the functions of the C toolchains' own static libraries (libgcc, the start files) in a linked program are the
#     system's, made for the system's level, and are counted apart (Ubuntu 26.04 builds them, as its C library, for
#     x86-64-v3: a build for a lower level is made on the system it is for)
#   XGETBV (x86-64-v3's: the system's word OSXSAVE) in the functions that test the processor with cpuid before they
#     ask it, in every build: the start check, the decision of the platform record (rt/c/pa68isa.h, inlined into
#     pa_isa_fill) and Rust's _xgetbv, which std_detect calls only behind its own test (the review of X170, F4)
#   pa_vec_..._v4 (and pa_vec_..._v3 in a baseline build): the forms of the runtime's vector kernels for AVX-512 and
#     AVX2 (rt/c/pa68simd.c), taken only where pa_x_isa_level says the processor has them;
# the levels below this processor's at which check-simd runs the library's tests natively (a build refuses to start
# below its own level: none in a build for x86-64-v4)
SIMD_ISAS := $(if $(filter 2,$(PA68_FLOOR)),avx2,)
BASELINE_RULES := --level '0=^pa_start_' --level '4=compiler_builtins.*fmaf?_with_fma4$$' --level '3=^pa_vec_\w*_v4\b'
BASELINE_RULES += --guard '^pa_start_check$$' --guard '^pa_isa_fill$$' --guard 'core_arch3x865xsave7__xgetbv'
BASELINE_TOOLCHAIN := --toolchain "$(CC)" --toolchain "$(GA68)"
ifeq ($(PA68_FLOOR),0)
SIMD_ISAS := sse2 sse4 avx2
BASELINE_RULES += --level '2=6memchr4arch6x86_644avx2' --level '2=compiler_builtins.*fmaf?_with_fma$$' --level '2=^pa_vec_\w*_v3\b'
endif
check-level: runtime stage0 $(RT)/libpa68ffitest.so
> $(CC) $(PA68_CFLAGS) tests/native/isa_test.c -o $(RT)/isa_test
> $(RT)/isa_test
> python3 tests/tools/baseline-check.py --self-test --cc "$(CC)" --floor $(PA68_FLOOR) $(BASELINE_RULES) $(BASELINE_TOOLCHAIN) \
>   --object $(RT)/libpa68rt.a --object $(RT)/libpa68sys.a --object $(RT)/pa68main.o --object $(RT)/pa68host.o --object $(RT)/pa68start.o \
>   --object $(S0)/ownstack.o --object $(S0)/wholefile.o --object $(S0)/vecsession.o --object $(S0)/pa68devices --object $(RT)/libpa68ffitest.so $(addprefix --object $(S0)/,$(PROGRAMS))
> python3 tests/tools/baseline-check.py --floor $(PA68_FLOOR) $(BASELINE_RULES) $(BASELINE_TOOLCHAIN) --install "$(MAKE)" --build $(O)
> python3 tests/tools/opscan.py --self-test --floor $(PA68_FLOOR) $(BASELINE_RULES) $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(RT)/pa68main.o \
>   $(RT)/pa68host.o $(RT)/pa68start.o $(S0)/ownstack.o $(S0)/wholefile.o $(wildcard $(S0)/*.o)
> grep -qxF '$(PA68_MARCH)' $(O)/share/pa68/level || { echo "$(O)/share/pa68/level does not say $(PA68_MARCH)"; exit 1; }
> python3 tests/tools/floor-check.py --build $(O) --floor $(PA68_FLOOR) --programs "$(PROGRAMS)" --keep $(RT)/floor --remake "$(MAKE)"
> python3 tests/tools/baseline-check.py --floor $(PA68_FLOOR) $(BASELINE_RULES) $(BASELINE_TOOLCHAIN) --object $(RT)/floor/hello.n --object $(RT)/floor/hello.c
# (X170c) the runtime's vector kernels: every form against plain loops (tests/native/simd_test.c), nothing read
# behind a row (tests/native/simd_guard_test.c: rows that end at a page that cannot be read), the library's
# routines as programs see them, on every engine and at every level the build can run, against the reference
# interpreter's loops (tests/tools/simd-check.py), what the kernels must save (tests/tools/simdcost-check.py), and
# the library's tests natively at the levels below this processor's that the build can run (SIMD_ISAS)
check-simd: runtime stage0
> $(CC) $(PA68_CFLAGS) tests/native/simd_test.c $(RT)/pa68simd.o $(RT)/pa68platform.o -lm -lpthread -o $(RT)/simd_test
> $(RT)/simd_test
> $(CC) $(PA68_CFLAGS) tests/native/simd_guard_test.c $(RT)/pa68simd.o $(RT)/pa68platform.o -lm -lpthread -o $(RT)/simd_guard_test
> $(RT)/simd_guard_test
> n=$$($(S0)/pa68effects --standard rt/prelude/standard.a68 tests/lib/vec_lend.a68 | grep -c 'a row lent to the call'); \
>   [ "$$n" = 2 ] || { echo "SIMD FAIL tests/lib/vec_lend.a68: $$n row variables lent to the sums of PARALLEL, not 2 (the effects pass)"; exit 1; }
> python3 tests/tools/simd-check.py --build $(O) --floor $(PA68_FLOOR) --jobs 8
> python3 tests/tools/simdcost-check.py --nc $(S0)/pa68nc
> for isa in $(SIMD_ISAS); do PA68_ISA=$$isa python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/lib/*.a68 --jobs 8 --timeout 600 || exit 1; done
# (X170b) a build of the tree for every level below this one's, beside it (PA68_MARCH=x86-64-v3 in $(O)/x86-64-v3,
# x86-64 in $(O)/x86-64), side by side, and its check-level: no instruction beyond its level but where BASELINE_RULES
# says why, its start check passes its own level.  Programs run here say nothing of an older processor: the scan is
# the judge; floor-check.py says first whether the list is every level below this one.  The lower builds' whole
# checks are configurations of the nightly matrix
LOWER_LEVELS := $(if $(filter 3,$(PA68_FLOOR)),x86-64-v3 x86-64,$(if $(filter 2,$(PA68_FLOOR)),x86-64,))
check-baseline:
> python3 tests/tools/floor-check.py --floor $(PA68_FLOOR) --lower "$(LOWER_LEVELS)"
> @[ -n "$(LOWER_LEVELS)" ] || echo "check-baseline: this build is made for the baseline; its check-level is the check"
> @. tools/parts.sh; ps=(); for m in $(LOWER_LEVELS); do part $(MAKE) -j8 O=$(O)/$$m PREREQ=$(PREREQ) PA68_MARCH=$$m check-level > $(O)/check-level-$$m.log 2>&1; ps+=($$!); done; st=0; n=0; \
>   for m in $(LOWER_LEVELS); do wait $${ps[n]}; s=$$?; n=$$((n + 1)); grep -E '^(isa|baseline|floor):|FAIL' $(O)/check-level-$$m.log; \
>   echo "check-baseline: the build for $$m: status $$s ($(O)/check-level-$$m.log)"; [ "$$s" = 0 ] || st=1; done; exit $$st
check-options: stage0 runtime
> python3 tests/tools/options-check.py --build $(O) --doc doc/options.md
# (X133, D84) the published skill for Claude sessions that write ALGOL 68 with PA/68 (skills/pa68, skills/README.md): its
# complete programs on the reference interpreter and natively, with the output each shows; its refused texts and
# failing programs with the codes they name; its command lines as they stand; its examples in the house style; and
# first the checker itself on texts made to fail (tests/tools/skill-check.py); and the examples of doc/differences.md
check-skill: stage0 runtime
> python3 tests/tools/skill-check.py --self-test --tools $(S0) --standard rt/prelude/standard.a68 --gnu-prelude rt/prelude/ga68compat.a68 --jobs 8 skills/pa68 doc/differences.md
# (X152) the catalogue of the diagnostic codes (doc/diagnostics.md) against what the sources can write, what the goldens
# show, what the documents and the check tools name, and the statuses of the failures against the runtimes and
# doc/options.md, both ways; first the checker itself on texts with one defect each (tests/tools/codes-check.py)
check-codes:
> python3 tests/tools/codes-check.py --self-test --doc doc/diagnostics.md --options doc/options.md --frozen tests/codes.frozen
# (V10) and the words of the report of devices against their page
> python3 tests/tools/vecreport-check.py --self-test
# (X283) the names that the modules of the library publicize, with their modes as the compiler finds them, against the
# frozen list (tests/library.frozen), and that no two modules and no declaration of the standard environment share one;
# first the check itself on lists, facts and copies of the library with one defect each (tests/tools/library-check.py)
check-library: stage0
> python3 tests/tools/library-check.py --self-test --tools $(S0) --standard rt/prelude/standard.a68 --jobs 8
# the documents of doc/ and spec/: every reference to a document or to a section of one leads somewhere, and the documents that
# are done keep their rules (tests/tools/docs-check.py; tests/tools/docs-allow.txt lists those still to do); then their
# examples on the reference interpreter and natively, as the skill's; those of the chapter on calling C on every engine (X271)
DOCS_ALLOW := tests/tools/docs-allow.txt
check-docs: stage0 runtime $(S0)/pa68jrun
> python3 tests/tools/docs-check.py --self-test --allow $(DOCS_ALLOW)
> python3 tests/tools/skill-check.py --tools $(S0) --standard rt/prelude/standard.a68 --gnu-prelude rt/prelude/ga68compat.a68 --jobs 8 --every-engine spec/foreign_interface.md $$(python3 tests/tools/docs-check.py --print-held --allow $(DOCS_ALLOW))
# (X238) the record of the Foundation's test lists (doc/testlists.md: Foundation 1.3.1 section 10.3's lists for Amendments 2
# to 9, Amendment 1's rule of section 4.3, section 10.4's category 4) against the tree: every row quotes words of the
# Foundation, names tests that a target of the whole check named in the row runs, in the configurations of section 10.7 it
# claims; first the checker on texts with one defect each (tests/tools/testlists-check.py).  Then what the lists ask for
# and no other target runs: the transput events, the operators that widen an integral operand and the parallel clauses
# at four workers with and without the optimiser, the parallel clauses at 128; deadlock with durable callbacks on every
# engine, the compiled ones at 1, 4 and 128 workers with and without the optimiser; the forms at LONG and LONG LONG
# on the interactive engine, with the optimiser, at four workers and on the interpreter that PA/68 built
TESTLISTS_EVENTS := tests/transput/event_turns.a68 tests/transput/event_mended.a68 tests/transput/event_paths.a68 tests/transput/event_view.a68 \
                    tests/transput/event_written.a68 tests/transput/event_given_other.a68 tests/transput/event_places.a68 tests/transput/format_end_given.a68 \
                    tests/transput/fail_format_end_moved.a68 tests/transput/fail_format_end_read.a68 \
                    $(wildcard tests/transput/fail_not_mended_*.a68) $(wildcard tests/transput/fail_origin_*.a68) \
                    tests/transput/fail_pages_true.a68 tests/transput/fail_pages_true_formatted.a68 \
                    tests/transput/fail_format_exhausted.a68 tests/transput/fail_format_restart.a68 tests/transput/fail_format_no_picture.a68 \
                    $(wildcard tests/transput/fail_char_unexpected*.a68) tests/transput/fail_char_suggestion.a68 tests/transput/fail_char_mood.a68 tests/transput/pages.a68 tests/transput/establish_pages.a68 \
                    tests/transput/format_restarts.a68 tests/transput/format_end_changes.a68 tests/transput/format_end_left.a68 \
                    $(wildcard tests/transput/fail_format_restart_*.a68) $(wildcard tests/transput/fail_format_empty*.a68) \
                    tests/transput/fail_format_end_nested.a68 tests/transput/fail_format_end_left.a68
TESTLISTS_WIDEN := tests/run/mixed_forms.a68 tests/run/mixed_fp8_fp4.a68 tests/run/short_mixed_real.a68 tests/run/short_mixed_compl.a68 \
                   tests/run/mixed_real_int.a68 tests/run/long_int_widen.a68 tests/run/widen_integral_example.a68 tests/run/real_int_compare.a68 \
                   tests/run/fail_widen_integral_cast.a68 tests/run/fail_widen_cast_fp4.a68 tests/run/fail_mixed_fp8_beyond.a68 \
                   tests/run/fail_mixed_fp4_beyond.a68 $(wildcard tests/run/fail_beyond_fp*.a68) $(wildcard tests/run/fail_cast_fp*.a68)
TESTLISTS_PAR := tests/run/fail_par_two_fail.a68 tests/run/fail_par_two_clauses.a68 tests/run/fail_par_dpar_index.a68 tests/run/fail_par_fail_halted.a68 \
                 tests/run/fail_await_in_par.a68 tests/run/par_l4.a68 tests/run/fail_par_nested.a68 tests/run/fail_down_alone.a68 tests/run/fail_deadlock_none.a68
TESTLISTS_DURABLE := tests/ffi/deadlock_durable_waits.a68 tests/ffi/fail_deadlock_released.a68 tests/ffi/fail_deadlock_released_waiting.a68
TESTLISTS_LONG := tests/fp/mixed_forms_long.a68 tests/fp/mixed_long_ints.a68
# (X257) what Companion F's lists of callback tests (its section 10.2) ask for and no other target runs: a jump through two
# foreign calls, the first of two outcomes, a book that a stop writes, the pending values of several routines, a group that
# fails inside a callback; on every engine, the compiled ones at 1 and 4 workers with and without the optimiser
TESTLISTS_CALLBACKS := tests/ffi/callbacks_two_calls.a68 tests/ffi/callbacks_first_outcome.a68 tests/ffi/callbacks_stop_book.a68 \
                       tests/ffi/callbacks_pending_each.a68 tests/ffi/callbacks_group_fails.a68
check-testlists: runtime $(S0)/pa68run $(S0)/pa68i $(S0)/pa68jrun $(S1)/pa68run $(RT)/libpa68ffitest.so
> python3 tests/tools/testlists-check.py --self-test --doc doc/testlists.md --spec spec/foundation_specification.md
> for e in pa68crun pa68nrun; do for o in "" "--opt"; do PA68_WORKERS=4 python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus \
>   --flags "--standard rt/prelude/standard.a68 $$o" --gnu-prelude rt/prelude/ga68compat.a68 --own $(TESTLISTS_EVENTS) $(TESTLISTS_WIDEN) $(TESTLISTS_PAR) --jobs 8 --timeout 900 || exit 1; done; done
> for e in pa68crun pa68nrun pa68jrun; do PA68_WORKERS=128 python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus \
>   --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own $(TESTLISTS_PAR) --jobs 4 --timeout 600 || exit 1; done
> for e in pa68run pa68i; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" \
>   --own $(TESTLISTS_DURABLE) --jobs 3 --timeout 600 || exit 1; done
> for e in pa68crun pa68nrun pa68jrun; do for w in 1 4 128; do PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus \
>   --flags "$(FFI_FLAGS)" --own $(TESTLISTS_DURABLE) --jobs 2 --timeout 600 || exit 1; done; done
> for e in pa68crun pa68nrun; do for w in 1 4; do PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus \
>   --flags "$(FFI_FLAGS) --opt" --own $(TESTLISTS_DURABLE) --jobs 2 --timeout 600 || exit 1; done; done
> for e in pa68run pa68i pa68jrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "$(FFI_FLAGS)" \
>   --own $(TESTLISTS_CALLBACKS) --jobs 5 --timeout 600 || exit 1; done
> for e in pa68crun pa68nrun; do for w in 1 4; do for o in "" "--opt"; do PA68_WORKERS=$$w python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus \
>   --flags "$(FFI_FLAGS) $$o" --own $(TESTLISTS_CALLBACKS) --jobs 5 --timeout 600 || exit 1; done; done; done
> python3 tests/tools/run-check.py --engine $(S0)/pa68jrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own $(TESTLISTS_LONG) --jobs 2 --timeout 900
> for e in pa68crun pa68nrun; do PA68_WORKERS=4 python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus \
>   --flags "--standard rt/prelude/standard.a68 --opt" --gnu-prelude rt/prelude/ga68compat.a68 --own $(TESTLISTS_LONG) --jobs 2 --timeout 900 || exit 1; done
> python3 tests/tools/run-check.py --engine $(S1)/pa68run --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own $(TESTLISTS_LONG) --jobs 2 --timeout 900
.PHONY: check-testlists
# (M3) separate compilation: the hand tests on every engine (each in a directory of its own), and what a program's
# compilation does against interfaces against what it does against the sources (the optimiser's account, the diagnostics)
# (X172) the layer of devices (plan/x172_design.md): the vec tests on the four engines (the native one with the optimiser too)
# and the tables of sites of tests/vec/sites.a68 read out of the native and the C text (no run shows a table)
check-vec: runtime $(S0)/pa68run $(S0)/pa68i $(S0)/pa68ir $(RT)/hand_texts $(RT)/fake/opencl/libOpenCL.so.1 $(RT)/fake/cuda/libcuda.so.1 $(RT)/fake/nvml/libnvidia-ml.so.1 $(RT)/fake/cuda_old/libcuda.so.1 $(RT)/fake/cuda_ancient/libcuda.so.1 $(RT)/libpa68ffitest.so
> for e in pa68run pa68crun pa68nrun pa68jrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/vec/*.a68 --jobs 8 --timeout 600 || exit 1; done
> python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68 --opt" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/vec/*.a68 --jobs 8 --timeout 600
> python3 tests/tools/vecsites-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --opt-expect tests/vec/sites.opt.sites tests/vec/sites.a68
> python3 tests/tools/vecsites-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 -I tests/vec/mod" tests/vec/sites_mod.a68
> python3 tests/tools/vecsites-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" --opt-expect tests/vec/sites_used.opt.sites tests/vec/sites_used.a68
> python3 tests/tools/vecsites-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 -I tests/vec/mod" --opt-expect tests/vec/sites_pub.opt.sites tests/vec/sites_pub.a68
> python3 tests/tools/vecsites-check.py --compiler "$(S0)/pa68c --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 --module" tests/vec/mod/vecspub.a68
# (V7a) which bodies of DPAR FOR loops a device can run (src/ir/devsubset.a68): pa68ir --vec-bodies held to the expectations of
# tests/vec/bodies.a68 and to devtext-check.py's own predicate, without the optimiser and with it; the predicate alone over
# every body of the tests with such loops or access clauses (the library's bodies with them)
> python3 tests/tools/devtext-check.py --self-test --jobs $(CHECK_JOBS) --hand $(RT)/hand_texts --pa68ir "$(S0)/pa68ir --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" \
>   $$(grep -l -E 'DPAR FOR|ACCESS' tests/vec/*.a68 tests/run/*.a68 tests/lib/*.a68 tests/gc/*.a68) tests/vec/bodies/body_forms.a68 tests/vec/bodies/body_forms_checked.a68 tests/vec/bodies/body_forms_wide.a68 tests/vec/bodies/body_forms_wide_checked.a68 tests/vec/bodies/body_powers.a68 tests/vec/bodies/body_powers_checked.a68 tests/vec/bodies/body_powers_marks.a68 tests/vec/bodies/body_names.a68 tests/vec/bodies/body_blank.a68 tests/vec/bodies/body_afresh.a68 tests/vec/bodies/body_detour.a68 tests/vec/bodies/body_handed*.a68
# (V8b) and the profile that a loop's entry carries in the native text, by which the model chooses, is the dump's
> python3 tests/tools/devtext-check.py --entries "$(S0)/pa68c --native --vec=sim:/dev/null --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" \
>   --pa68ir "$(S0)/pa68ir --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" tests/vec/bodies/body_wide_model.a68 tests/vec/bodies/body_forms.a68 tests/vec/bodies/body_marks_unseen.a68 tests/vec/bodies/body_powers_checked.a68
# (V8b) the functions of bits and of 128-bit values in the texts, by themselves: OpenCL C's compiled as C, PTX's by the double's
# interpreter, held to the processor's 128-bit integers over the ends of the words, made dividends, every distance of a shift
> python3 tests/tools/devwide-check.py --self-test --pa68ir "$(S0)/pa68ir --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68"
# (the review of X177a, F8) a module compiled for linking against the interfaces of PARALLEL that each engine made: the
# consumer the optimiser puts in place from the interface stands where the library's text has it, and the object holds it;
# (F6) what the pass costs a compilation, against the same program without sites
> mkdir -p $(S0)/vecslink/native $(S0)/vecslink/c
> cd $(S0)/vecslink/native && $(S0)/pa68nc -c $(O)/share/pa68/lib/parallel.a68 -o parallel.o
> cd $(S0)/vecslink/c && $(S0)/pa68cc -c $(O)/share/pa68/lib/parallel.a68 -o parallel.o
> python3 tests/tools/vecsites-check.py --compiler "$(S0)/pa68c --module -I $(S0)/vecslink/native" --c-compiler "$(S0)/pa68c --module --opt -I $(S0)/vecslink/c" \
>   --opt-expect tests/vec/mod/vecslink.opt.sites --c-expect tests/vec/mod/vecslink.opt.sites tests/vec/mod/vecslink.a68
> python3 tests/tools/vecsitescost-check.py --build $(S0)
# (F9) a table of a format the runtime does not know is no data: its block is placed as one without a table
> python3 tests/tools/vecformat-check.py --build $(O) --record tests/vec/records/m2.rec
# (the layer's object comes into a program only with a table of sites: a program that writes no VEC links none of it)
# what a loop pays that every device of the list declines, in instructions
> python3 tests/tools/declinecost-check.py --build $(S0)
> python3 tests/tools/veclink-check.py --nc "$(S0)/pa68nc --standard rt/prelude/standard.a68" --cc "$(S0)/pa68cc --standard rt/prelude/standard.a68" --without tests/vec/nolayer.a68 --with tests/vec/sites.a68
# (X172c) the simulated device by itself; then pa68devices, attaching, the facts' files, budgets and placement read from the
# layer's report; then VEC rows in a device's shared memory under the collector's stress and poison at 1, 4 and 128 workers,
# with a device whose fresh shared memory is not zero and one whose memory lies on the device until the host touches it,
# and the shared domain bounded by its budget.  The tests never write the user's facts' files (PA68_VEC_CACHE=off, or a
# cache of their own)
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/vec_sim_test.c $(RT)/pa68vec_sim.o $(RT)/pa68vecrec.o $(RT)/pa68simd.o $(RT)/pa68platform.o $(RT)/libpa68sys.a -lpthread -ldl -lm -o $(RT)/vec_sim_test
> $(RT)/vec_sim_test
# (X272) how the host's rates, the helpers' and a division's cost come out of times, and which of its two files the record goes to: the tool's own text on
# a planted clock, with a planted account of what other programs do (the objects of the tool's recipe but the start check)
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/hostfacts_test.c $(RT)/pa68vecrec.o $(RT)/pa68vec_sim.o $(RT)/pa68vec_opencl.o $(RT)/pa68vec_cuda.o $(RT)/pa68vec_kernels.o $(RT)/pa68vecverify.o $(RT)/vecloops.o $(RT)/pa68simd.o $(RT)/pa68platform.o $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lpthread -ldl -lm -o $(RT)/hostfacts_test
> $(RT)/hostfacts_test
# (X281) how a wait for a launch looks for its end: the rule against a table, waits on a made clock, the thread's timer slack behind a nap
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/nap_test.c -lm -o $(RT)/nap_test && $(RT)/nap_test
# (the review of X177d, O1, O2) the scheduler's lines of a loss: two losses at once, one block each; none for a device it does not plan
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/sched_lost_test.c $(RT)/pa68vec_sched.o $(RT)/pa68vecrec.o -lpthread -lm -o $(RT)/sched_lost_test
> $(RT)/sched_lost_test $(RT)/sched_lost_test.log
# (X226) a move that meets the lost device ends the work it belongs to (the rules behind a computation, its result not returned;
# the host's work; a division's host part), which the judge must take; a working set that changes under the scheduler (in its
# plan, or between the plan and the end: before X198 a stop on a worker wrote over an offer's on the main thread's stack) the
# judge must name as the caller's defect, not as a rule broken; a sum's value handed over behind its lost move, a piece's line
# behind it named, a body's working set of eighteen ranges named whole, a working set of no range (the review's F1) and a stream
# that a lost move ends before a read copy's range (O2) the judge takes, one the line cannot hold it refuses.
# The scheduler alone, a backend of the test's
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/sched_lostmove_test.c $(RT)/pa68vec_sched.o $(RT)/pa68vecrec.o -lpthread -lm -o $(RT)/sched_lostmove_test
> for k in rules sum host part piece wide empty advice unlisted neighbour own stays dead unseen seen told unsettled settled again renew w plan overwide; do $(RT)/sched_lostmove_test $(RT)/sched_lostmove_$$k.log $$k || exit 1; \
>   python3 tests/tools/sched-check.py $(RT)/sched_lostmove_$$k.log > $(RT)/sched_lostmove_$$k.out; st=$$?; \
>   case $$k in w) want="given at its end";; plan) want="of its plan line";; overwide) want="could not name whole";; *) want="";; esac; \
>   if [ -z "$$want" ]; then [ $$st = 0 ]; else [ $$st = 1 ] && grep -q "$$want" $(RT)/sched_lostmove_$$k.out; fi \
>   || { echo "SCHED LOSTMOVE $$k: the judge says: $$(cat $(RT)/sched_lostmove_$$k.out)"; exit 1; }; done
# (the review of X226, O1) a log whose after lines name no working set (a runtime's before X226) is told so
> sed 's/^\(pa68 sched: after k=[0-9]* ok=[0-9]*\) w=.*$$/\1/' $(RT)/sched_lostmove_rules.log > $(RT)/sched_lostmove_old.log; \
>   python3 tests/tools/sched-check.py $(RT)/sched_lostmove_old.log | grep -q 'names no working set' \
>   || { echo "SCHED LOSTMOVE old: the judge says: $$(python3 tests/tools/sched-check.py $(RT)/sched_lostmove_old.log)"; exit 1; }
# (X196) the scheduler's log is whole: an end of the run (the runtime's exit, the layer's end by a lost device's values, the
# collector's abort, the scheduler's) while a line is held half written waits for it and writes the log's last line behind it
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/vec_log_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/vec_log_test
> mkdir -p $(RT)/vec_log_test.d && $(RT)/vec_log_test $(RT)/vec_log_test.d
# (the review of X172c) the runtime's handler asks the layer first at a fault: a device's arena just above a thread's small stack
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/vechook_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/vechook_test
> PA68_VEC=sim:tests/vec/records/resident.rec PA68_VEC_TUNE=attach=wait PA68_VEC_CACHE=off PA68_DEVICES=/nonexistent $(RT)/vechook_test
> python3 tests/tools/devices-check.py --build $(S0) --fake $(RT)/fake/opencl:$(RT)/fake/cuda --jobs 8
# (V11) the word `verify': what a program says of it at its end, whichever way it ends, by the runtime alone; and programs whose devices are right, wrong by
# one bit, or lost: every computation of a device is compared, every wrong value told and none of it in an output, and the word moves no work
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/told_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/told_test && PA68_VEC=verify $(RT)/told_test
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/second_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/second_test && for w in 1 2 4 16; do PA68_WORKERS=$$w timeout 300 $(RT)/second_test || exit 1; done
> python3 tests/tools/apart-check.py --build $(S0) --fakes $(RT)/fake --jobs 8   # (X310: the checks of a body that has operations of two compilations)
> python3 tests/tools/verify-check.py --build $(S0) --fake $(RT)/fake/opencl:$(RT)/fake/cuda --jobs 8
# (X289) a fork in a program that has devices: the child ends, computes with the host alone, and has no row that lay in shared memory; the parent does not notice
> python3 tests/tools/fork-check.py --build $(S0) --fake $(RT)/fake/opencl:$(RT)/fake/cuda --jobs 8
# (X285) a device lost behind every call of the driver, for each way that work goes to a device; and by the source, that no answer of a driver's passes unheard
> python3 tests/tools/heard-check.py --self-test rt/c/pa68vec_cuda.c rt/c/pa68vec_opencl.c
> python3 tests/tools/losses-check.py --build $(S0) --cuda $(RT)/fake/cuda --opencl $(RT)/fake/opencl --jobs 8 tests/vec/losses/losses.a68
# (X176a) the OpenCL backend through the driver double (tests/native/fakeocl.c, found before the system's ICD loader):
# every offer program natively and through C, with and without the optimiser, and what a driver does now and then
# (no device, no binary64, a program that does not build, refused memory, a broken launch, one that never ends, wrong
# arithmetic the verification finds); no GPU is needed, none is touched
> python3 tests/tools/vecdriver-check.py --build $(S0) --library opencl --fake $(RT)/fake/opencl --jobs 8
# (X176b) the CUDA backend through its double (tests/native/fakecuda.c): managed memory verified and measured, the offers
# in it natively and in copies through C, the injections, a lost device; one device reached through both libraries; and
# the collector's managed domain (the double's managed memory is the host's) under stress and poison at 1 and 4 workers
# (V7d) and first the double's interpreter of a body's PTX: a right text gives the right values, a wrong text or launch ends the run
# (V8a) the marks of a body's launch as the layer takes them, over launches of more than 2^32 iterations and heads no launch writes
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/vecmarks_test.c -o $(RT)/vecmarks_test
> $(RT)/vecmarks_test
# how far a device has come with what was queued on it: the table of its events against a model
# (and what each backend counts, through its double: a copy, a move, a launch, one refused behind its kernel, one that nobody waits for)
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/devsteps_test.c $(RT)/pa68vec_cuda.o $(RT)/pa68vec_opencl.o $(RT)/pa68vec_kernels.o $(RT)/pa68vecverify.o \
>   $(RT)/pa68vec_sim.o $(RT)/pa68vecrec.o $(RT)/pa68simd.o $(RT)/pa68platform.o $(RT)/libpa68sys.a -lpthread -ldl -lm -o $(RT)/devsteps_test
> $(RT)/devsteps_test
> LD_LIBRARY_PATH=$(RT)/fake/cuda PA68_VEC_CACHE=off PA68_FAKE_DRIVER=end:2,home_takes:300 $(RT)/devsteps_test cuda
> LD_LIBRARY_PATH=$(RT)/fake/opencl PA68_VEC_CACHE=off PA68_FAKE_DRIVER=read:2 $(RT)/devsteps_test opencl
# (V8h) what the choice of a place learns from whole turns of a loop, played over tables of true times without a clock
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/learn_test.c -o $(RT)/learn_test -lm -lpthread
> $(RT)/learn_test
# (V8g) the texts kept for loops that are handed routines, asked for by eight threads at once beyond every bound
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/hand_lists_test.c -o $(RT)/hand_lists_test -lpthread
> $(RT)/hand_lists_test
> $(CC) $(PA68_RT_CFLAGS) tests/native/ptxbody_test.c $(RT)/fake/cuda/libcuda.so.1 -o $(RT)/ptxbody_test
> LD_LIBRARY_PATH=$(RT)/fake/cuda $(RT)/ptxbody_test
> python3 tests/tools/vecdriver-check.py --build $(S0) --library cuda --fake $(RT)/fake/cuda --jobs 8
# (X176e) the double's managed memory against what the 4090 was measured to do (doc/vec/backends.md, "The CUDA backend")
> $(CC) $(PA68_RT_CFLAGS) -I rt/c tests/native/fakecuda_test.c $(RT)/pa68vec_cuda.o $(RT)/pa68vec_opencl.o $(RT)/pa68vec_kernels.o $(RT)/pa68vecverify.o $(RT)/vecloops.o \
>   $(RT)/pa68vec_sim.o $(RT)/pa68vecrec.o $(RT)/pa68simd.o $(RT)/pa68platform.o $(RT)/libpa68sys.a -lpthread -ldl -lm -o $(RT)/fakecuda_test
> LD_LIBRARY_PATH=$(RT)/fake/cuda PA68_VEC_CACHE=off $(RT)/fakecuda_test
> LD_LIBRARY_PATH=$(RT)/fake/cuda PA68_VEC_CACHE=off PA68_FAKE_DRIVER=advise:2 $(RT)/fakecuda_test
> LD_LIBRARY_PATH=$(RT)/fake/cuda PA68_VEC_CACHE=off PA68_FAKE_DRIVER=ecc:1 $(RT)/fakecuda_test
# (V9a) and OpenCL's: nothing runs before a flush, and what a launch may not do to another's buffers
> $(CC) $(PA68_CFLAGS) tests/native/fakeocl_test.c -ldl -o $(RT)/fakeocl_test && LD_LIBRARY_PATH=$(RT)/fake/opencl $(RT)/fakeocl_test && LD_LIBRARY_PATH=$(RT)/fake/opencl PA68_FAKE_DRIVER=flush:1 $(RT)/fakeocl_test && LD_LIBRARY_PATH=$(RT)/fake/opencl PA68_FAKE_DRIVER=late_transfers $(RT)/fakeocl_test
> python3 tests/tools/vecdriver-check.py --build $(S0) --library both --fake $(RT)/fake/opencl:$(RT)/fake/cuda --jobs 8
# the loops that a verification runs (rt/c/vecloops.a68): the whole list of what a device may do, each right on every engine and by both texts; and a device that does
# one form of an instruction wrongly, one form after the other, is told and not used for it
> python3 tests/tools/vecloops-check.py --build $(O) --fakes $(RT)/fake --self-test
> python3 tests/tools/wrongdev-check.py --build $(O) --fakes $(RT)/fake --jobs 8
# (V7d) the operations of a body whose operands leave what the host computes plainly, a program each: the iteration is
# marked, the host computes it alone, and the failure is the host's
> python3 tests/tools/bodyfail-check.py --build $(S0) --fakes $(RT)/fake --jobs 8
> for w in 1 4; do LD_LIBRARY_PATH=$(RT)/fake/cuda PA68_WORKERS=$$w PA68_GC=stress,poison PA68_VEC=cuda PA68_VEC_MEMORY=2M \
>   PA68_VEC_TUNE=attach=wait,min_shared=0 PA68_VEC_CACHE=off PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/run-check.py --engine $(S0)/pa68nrun \
>   --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/gc/vec_shared.a68 \
>   tests/gc/vec_rows.a68 tests/vec/place.a68 --jobs 3 --timeout 600 || exit 1; done
# (X172d) the offers: the programs of tests/vec/offer on every engine with nothing attached (their outputs are the
# reference engine's), then natively and through C, with and without the optimiser, under the records of the offer and
# the tuning items, read from the layer's report (tests/tools/vec-check.py); computations offered from many tasks under
# the collector's stress and poison at 1, 4 and 128 workers
# (waits.a68 allocates 1.9 GB of rows in a future: natively only, where they are collected; lost_late.a68 turns 10^9 times
# through a loop to give a device's loss time to come: not on the reference interpreter, which keeps what every turn allocates)
> for e in pa68run pa68crun pa68nrun pa68jrun; do case $$e in pa68nrun|pa68jrun) f="$(wildcard tests/vec/offer/*.a68)";; \
>   pa68crun) f="$(filter-out tests/vec/offer/waits.a68,$(wildcard tests/vec/offer/*.a68))";; \
>   *) f="$(filter-out tests/vec/offer/waits.a68 tests/vec/offer/lost_late.a68,$(wildcard tests/vec/offer/*.a68))";; esac; \
>   python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own $$f --jobs 8 --timeout 900 || exit 1; done
> for e in pa68run pa68crun pa68nrun pa68jrun; do python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --own tests/vec/sched/*.a68 tests/vec/split/*.a68 tests/vec/bodies/*.a68 --jobs 8 --timeout 900 || exit 1; done
> python3 tests/tools/vec-check.py --build $(S0) --jobs 8
# (V7b) a body run as a device runs it (the sim's host form), on a thread that is no worker, while a future's allocations
# ask for a collection at every allocation: the device's thread polls and takes part in none (it would publish its roots
# as worker 0's, the waiting creator's), the creator's block keeps its contents, a failed iteration comes back with its index
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/devthread_test.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(RT)/devthread_test
> for w in 4 16; do PA68_WORKERS=$$w PA68_GC=stress,poison timeout 300 $(RT)/devthread_test 20 50 > $(RT)/devthread_test.out 2>&1 && grep -q "^devthread_test ok" $(RT)/devthread_test.out || { echo "DEVTHREAD TEST FAIL: $$w workers"; tail -n 3 $(RT)/devthread_test.out; exit 1; }; done
# (V7b) the native session writes the entries of its attempts: the loops of tests/repl/vecbody.in run on the device, at four
# workers under the collector's stress (the transcript itself, in check-repl, holds the values in both modes)
> env $$(cat tests/repl/vecbody.env) PA68_VEC_VERBOSE=1 PA68_DEVICES=$(S0)/pa68devices $(S0)/pa68i --native --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 \
>   $$(cat tests/repl/vecbody.flags) < tests/repl/vecbody.in 2>&1 >/dev/null | grep -E 'pa68 vec: bodies [0-9]+: [1-9][0-9]* done on a device' > /dev/null \
>   || { echo "VEC SESSION: the loops of tests/repl/vecbody.in did not run on the device"; exit 1; }
# (V7d) and by their PTX, through the stand-in of CUDA's library, in managed memory and with copies
> for v in cuda cuda:copies; do env $$(cat tests/repl/vecbody.env) PA68_VEC=$$v LD_LIBRARY_PATH=$(RT)/fake/cuda PA68_VEC_TUNE=attach=wait,offload=always,min_shared=0 PA68_VEC_VERBOSE=1 \
>   PA68_DEVICES=$(S0)/pa68devices $(S0)/pa68i --native --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 $$(cat tests/repl/vecbody.flags) \
>   < tests/repl/vecbody.in > $(RT)/vecbody_cuda.out 2>&1; grep -v -e '^pa68 vec: ' -e '^pa68: vector kernels ' $(RT)/vecbody_cuda.out | cmp -s - tests/repl/vecbody.out \
>   && grep -qE 'pa68 vec: bodies 4: 4 done on a device' $(RT)/vecbody_cuda.out \
>   || { echo "VEC SESSION: the loops of tests/repl/vecbody.in on $$v: not the transcript, or not done on the device"; tail -n 5 $(RT)/vecbody_cuda.out; exit 1; }; done
# (V8g) a loop and the routines that it is handed in objects compiled apart, with --vec and without it on either side
> python3 tests/tools/hand-check.py --build $(S0)
# (V8g) loops of a session that are handed routines of other inputs, declared again and of an input that failed: ten loops, all on the device
> for v in sim:tests/vec/records/body_oclc.rec cuda; do env $$(cat tests/repl/vecbody_handed.env) PA68_VEC=$$v LD_LIBRARY_PATH=$(RT)/fake/cuda PA68_VEC_VERBOSE=1 PA68_DEVICES=$(S0)/pa68devices \
>   $(S0)/pa68i --native --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 $$(cat tests/repl/vecbody_handed.flags) < tests/repl/vecbody_handed.in > $(RT)/vecbody_handed.out 2>&1; \
>   grep -v -e '^pa68 vec: ' -e '^pa68: vector kernels ' $(RT)/vecbody_handed.out | cmp -s - tests/repl/vecbody_handed.out && grep -q 'pa68 vec: bodies 10: 9 done on a device; 1 done but for marked iterations;' $(RT)/vecbody_handed.out \
>   && grep -q 'loops with routines: texts put together 8; loops the host kept for what they were handed 0' $(RT)/vecbody_handed.out \
>   || { echo "VEC SESSION: the loops of tests/repl/vecbody_handed.in on $$v: not the transcript, or not done on the device"; tail -n 5 $(RT)/vecbody_handed.out; exit 1; }; done
# (the review of V7b, F1) the device's data stack ends in a session's loop (tests/repl/vecbody_ds.in under a record with a
# data stack of 256 KiB): the iteration is marked, the device goes on behind it, and the session has its transcript
> env $$(cat tests/repl/vecbody_ds.env) PA68_VEC_VERBOSE=1 PA68_DEVICES=$(S0)/pa68devices $(S0)/pa68i --native --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 \
>   $$(cat tests/repl/vecbody_ds.flags) < tests/repl/vecbody_ds.in > $(RT)/vecbody_ds.out 2>&1; st=$$?; [ $$st = 0 ] && grep -v -e '^pa68 vec: ' -e '^pa68: vector kernels ' $(RT)/vecbody_ds.out | cmp -s - tests/repl/vecbody_ds.out \
>   && grep -qE 'pa68 vec: bodies [0-9]+:.* [1-9][0-9]* done but for marked iterations' $(RT)/vecbody_ds.out \
>   || { echo "VEC SESSION: the device's data stack ended a session's loop otherwise than by a mark (status $$st)"; tail -n 5 $(RT)/vecbody_ds.out; exit 1; }
# (V8h) an input that ends while its loop is waited for: the loop is no more counted on the host, so the next choice sees none there
> env LD_LIBRARY_PATH=$(RT) PA68_VEC=sim:tests/vec/records/body_true_time.rec PA68_VEC_TUNE=attach=wait,offload=model,margin=1e9 PA68_VEC_CACHE=off PA68_VEC_VERBOSE=2 PA68_VEC_LOG=$(RT)/vec_left.log \
>   PA68_VEC_MEMORY=64M PA68_WORKERS=4 PA68_DEVICES=$(S0)/pa68devices timeout 300 $(S0)/pa68i --native --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68 --vec=sim:/dev/null -L $(RT) \
>   < tests/vec/session/left.in > $(RT)/vec_left.out 2>&1; grep -v -e '^pa68 vec: ' $(RT)/vec_left.out | cmp -s - tests/vec/session/left.out && [ "$$(grep -c '^pa68 sched: left .* loops=1$$' $(RT)/vec_left.log)" = 1 ] \
>   && [ "$$(grep -c '^pa68 sched: choose .* loops=0 ' $(RT)/vec_left.log)" = 3 ] && python3 tests/tools/sched-check.py $(RT)/vec_left.log \
>   || { echo "VEC SESSION: an input that ends while its loop is waited for: not the transcript, or the loop is counted on"; tail -n 8 $(RT)/vec_left.out; exit 1; }
# (the review of V7b, F7) a program through C linked with rt/pa68entry.o, which brings rt/c/pa68native.o and its pa_x_collect
# in: the layer collects only where native code collects (pa_native_collects), and the values under the collector's stress
# are the values without a device (the layer collected there before, and freed rows in use); in a directory of its own (the
# compiler through C leaves the program's object beside it, and check-level's floor takes an object in $(RT) for the build's)
> mkdir -p $(RT)/vec_entry_linked
> $(S0)/pa68cc --vec=sim:/dev/null tests/vec/cpath/entry_linked.a68 $(RT)/pa68entry.o -o $(RT)/vec_entry_linked/program > $(RT)/vec_entry_linked/cc.log 2>&1 \
>   || { echo "VEC ENTRY LINKED: the compilation failed"; tail -n 5 $(RT)/vec_entry_linked/cc.log; exit 1; }
> for g in normal stress stress,poison; do \
>   PA68_GC=$$g PA68_WORKERS=4 PA68_VEC=sim:tests/vec/records/body.rec PA68_VEC_TUNE=attach=wait,offload=always PA68_VEC_CACHE=off PA68_VEC_MEMORY=64M \
>   PA68_DEVICES=$(S0)/pa68devices timeout 120 $(RT)/vec_entry_linked/program < /dev/null > $(RT)/vec_entry_linked/out 2> $(RT)/vec_entry_linked/err; st=$$?; \
>   [ $$st = 0 ] && cmp -s $(RT)/vec_entry_linked/out tests/vec/cpath/entry_linked.out \
>   || { echo "VEC ENTRY LINKED: PA68_GC=$$g, status $$st, output $$(head -c 80 $(RT)/vec_entry_linked/out)"; exit 1; }; done
# (the review of V7b, F7) the same through a module compiled apart through C (its object registers through rt/c/pa68native.c,
# which brings pa_x_collect in without rt/pa68entry.o): the old test of the layer let it collect there too (main before V7b:
# 14799172.0 for 7999790.0 under the stress mode, a fault under poison)
> mkdir -p $(RT)/vec_apart && cp tests/vec/cpath/keep.a68 tests/vec/cpath/apart.a68 $(RT)/vec_apart/
> cd $(RT)/vec_apart && $(S0)/pa68cc -c keep.a68 -o keep.o > cc.log 2>&1 && $(S0)/pa68cc --vec=sim:/dev/null apart.a68 keep.o -o apart >> cc.log 2>&1 \
>   && nm apart | grep -q ' T pa_x_collect$$' || { echo "VEC APART: the compilation failed, or the program has no pa_x_collect to test with"; tail -n 5 cc.log; exit 1; }
> for g in normal stress stress,poison; do \
>   PA68_GC=$$g PA68_WORKERS=4 PA68_VEC=sim:$(CURDIR)/tests/vec/records/body.rec PA68_VEC_TUNE=attach=wait,offload=always PA68_VEC_CACHE=off PA68_VEC_MEMORY=64M \
>   PA68_DEVICES=$(S0)/pa68devices timeout 120 $(RT)/vec_apart/apart < /dev/null > $(RT)/vec_apart/out 2> $(RT)/vec_apart/err; st=$$?; \
>   [ $$st = 0 ] && cmp -s $(RT)/vec_apart/out tests/vec/cpath/apart.out \
>   || { echo "VEC APART: PA68_GC=$$g, status $$st, output $$(head -c 80 $(RT)/vec_apart/out)"; exit 1; }; done
# ---- (X273b) what lies behind an iteration that goes on is begun by others meanwhile ----
# tests/native/offer_test.c: the race between a chunk's worker and the thread that takes the rest, every order of it held at points that
# only the pool compiled for this test has; beside-check.py: programs whose iterations wait for one another, which no machine is too busy
# for; shortloop-check.py: the instructions that a short loop pays for it
check-beside: runtime $(S0)/pa68i
> mkdir -p $(O)/beside
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -DPA_OFFER_AT=offer_at -c rt/c/pa68par.c -o $(O)/beside/pa68par_points.o
> $(CC) $(PA68_CFLAGS) -I rt/c tests/native/offer_test.c $(O)/beside/pa68par_points.o $(RT)/libpa68rt.a $(RT)/libpa68sys.a -lm -lpthread -ldl -o $(O)/beside/offer_test
> timeout 900 $(O)/beside/offer_test > $(O)/beside/offer_test.out 2>&1 < /dev/null && tail -n 1 $(O)/beside/offer_test.out || { grep FAIL $(O)/beside/offer_test.out; tail -n 3 $(O)/beside/offer_test.out; exit 1; }
> python3 tests/tools/beside-check.py --compile "natively=$(S0)/pa68nc" --compile "through C=$(S0)/pa68cc" --session "$(S0)/pa68i --native"
> python3 tests/tools/shortloop-check.py --nc $(S0)/pa68nc
# (X177f) co-execution: what no program can time read from the source (the claim of the pool's helped computation behind
# a division's moves home and plan, the layer's collections no cancellation points: tests/tools/claims-check.py, with
# its planted defects), then by the clock on records made from what the host took a moment before (tests/tools/coexec-check.py)
check-coexec: runtime
> python3 tests/tools/claims-check.py --self-test
> python3 tests/tools/coexec-check.py --build $(S0)
# (X177c) what the scheduler saves on the sim's modelled clock, against the driver alone (plan=driver)
> python3 tests/tools/schedcost-check.py --build $(S0)
# (the review of X177b+c) what the scheduler's work costs grows with the work, not with the units it holds
> python3 tests/tools/schedscale-check.py --build $(S0)
# (what an operation of ROWS and a sum of PARALLEL cost with nothing attached: a call in elements of a plain loop, natively,
# plainly and with the optimiser: tests/tools/readycost-check.py)
> python3 tests/tools/readycost-check.py --nc $(S0)/pa68nc
> for w in 1 4 128; do PA68_WORKERS=$$w PA68_GC=stress,poison PA68_VEC=sim:tests/vec/records/exact.rec PA68_VEC_MEMORY=64M \
>   PA68_VEC_TUNE=attach=wait,offload=always PA68_VEC_CACHE=off PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/run-check.py --engine $(S0)/pa68nrun \
>   --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/gc/vec_offer.a68 \
>   --jobs 1 --timeout 900 || exit 1; done
# (X172d) a fresh VEC row that lies on the device given to read(2): brought home before the C function is called, on every engine
> for w in 1 4; do for e in pa68run pa68crun pa68nrun pa68jrun; do PA68_WORKERS=$$w PA68_VEC=sim:tests/vec/records/resident.rec PA68_VEC_MEMORY=16M \
>   PA68_VEC_TUNE=attach=wait PA68_VEC_CACHE=off PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/run-check.py --engine $(S0)/$$e --prereq $(PREREQ) \
>   --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/vec/devices/home.a68 \
>   tests/vec/devices/home_waits.a68 --jobs 2 --timeout 600 || exit 1; done; done
> for w in 1 4 128; do for r in m2 zero_no resident; do PA68_WORKERS=$$w PA68_GC=stress,poison PA68_VEC=sim:tests/vec/records/$$r.rec PA68_VEC_MEMORY=2M \
>   PA68_VEC_TUNE=attach=wait,plan=driver PA68_VEC_CACHE=off PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/run-check.py --engine $(S0)/pa68nrun --prereq $(PREREQ) \
>   --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/gc/vec_shared.a68 tests/gc/vec_rows.a68 \
>   tests/vec/place.a68 --jobs 3 --timeout 600 || exit 1; done; done
> PA68_VEC=sim:tests/vec/records/m2.rec PA68_VEC_MEMORY=1M PA68_VEC_TUNE=attach=wait,plan=driver PA68_VEC_CACHE=off PA68_DEVICES=$(S0)/pa68devices \
>   python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" --max-domain-kib 2=1024 tests/gc/vec_shared.a68
# (X176) the layer's backends on the machine's devices (tests/tools/vecdriver-check.py --device: the verification op by op,
# then the offer programs with each library attached); "not tried" where nothing attaches.  On demand and in the
# nightly, never in a validation: a check must not depend on a GPU driver that one bad call can hang until a restart
check-vec-device: runtime $(S0)/pa68run $(RT)/ptxkernels
> python3 tests/tools/vecdriver-check.py --build $(S0) --library opencl --device --jobs 8
> python3 tests/tools/vecdriver-check.py --build $(S0) --library cuda --device --jobs 8
# (X199, D113) the CUDA Toolkit's compute-sanitizer on the device: every kernel of the PTX over buffers of exactly its elements
# (memcheck; racecheck and synccheck over the trees), and the device's programs again under memcheck; not tried without the
# toolkit or a device
> python3 tests/tools/sanitizer-check.py --build $(S0) --tool $(RT)/ptxkernels --cuda $(CUDA_TOOLKIT)
> if [ -x $(CUDA_TOOLKIT)/bin/compute-sanitizer ] && $(S0)/pa68devices cuda | grep -q '^uuid = '; then python3 tests/tools/vecdriver-check.py --build $(S0) \
>   --library cuda --device --jobs 8 --sanitizer $(CUDA_TOOLKIT)/bin/compute-sanitizer; else echo "vecdriver: memcheck over the device's programs: not tried (no compute-sanitizer or no CUDA device)"; fi
> python3 tests/tools/vecdriver-check.py --build $(S0) --library both --device --jobs 8
# (X176b) the collector's managed domain on the device: VEC rows in CUDA's managed memory under stress and poison
> if $(S0)/pa68devices cuda | grep -q '^uuid = '; then for w in 1 4; do PA68_WORKERS=$$w PA68_GC=stress,poison PA68_VEC=cuda PA68_VEC_MEMORY=64M \
>   PA68_VEC_TUNE=attach=wait,min_shared=0 PA68_VEC_CACHE=off PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/run-check.py --engine $(S0)/pa68nrun \
>   --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --own tests/gc/vec_shared.a68 \
>   tests/gc/vec_rows.a68 tests/vec/place.a68 --jobs 3 --timeout 600 || exit 1; done; else echo "vecdriver: the managed domain on a device: not tried (no CUDA device)"; fi
# (X177g) the collector's budget on the device: VEC rows in CUDA's managed memory, the domain's peak bounded by its budget (the
# table of sites off: it gives this program's rows, which no device consumes, to the heap)
> if $(S0)/pa68devices cuda | grep -q '^uuid = '; then PA68_VEC=cuda PA68_VEC_SITES=off PA68_VEC_MEMORY=1M PA68_VEC_TUNE=attach=wait,min_shared=0 PA68_VEC_CACHE=off \
>   PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/gc-check.py --engine $(S0)/pa68nrun --flags "--standard rt/prelude/standard.a68" \
>   --max-domain-kib 2=1024 tests/gc/vec_shared.a68 || exit 1; else echo "gc-check: the collector's budget on a device: not tried (no CUDA device)"; fi
# (X177g) the scheduler on the device by the wall clock against the driver alone, and P9's table there (co-execution)
> python3 tests/tools/devcost-check.py --build $(S0)
> python3 tests/tools/coexec-check.py --build $(S0) --cuda
# (X199, D113) the CUDA Toolkit as a judge where it is installed (CUDA_TOOLKIT, else $CUDA_HOME or /usr/local/cuda), never at
# run time: the runtime's PTX (ptxkernels: the build's pa68vec_kernels.o) through ptxas and nvdisasm without a device (valid
# PTX, nothing contracted), our declarations of the driver's entries held against cuda.h; each with its planted defects; the
# parts that need the toolkit say "not tried" without it
check-cuda-tools: runtime $(S0)/pa68ir $(RT)/ptxkernels $(RT)/hand_texts
> python3 tests/tools/ptx-check.py --tool $(RT)/ptxkernels --cuda $(CUDA_TOOLKIT) --self-test
> python3 tests/tools/cudah-check.py --source rt/c/pa68vec_cuda.c --source tests/native/ptxkernels.c --cuda $(CUDA_TOOLKIT) --self-test
# (V7d) and the PTX texts of the bodies of the tests' DPAR FOR loops (devtext-check.py in check-vec reads every one without it);
# (V8g) of a loop that is handed a routine, as the layer puts the two texts together
> python3 tests/tools/ptxbody-check.py --self-test --cuda $(CUDA_TOOLKIT) --jobs 8 --hand $(RT)/hand_texts --pa68ir "$(S0)/pa68ir --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" \
>   tests/vec/bodies.a68 tests/vec/handed.a68 tests/vec/handed_calls.a68 tests/vec/bodies/*.a68
# (V8g) the layer's own file that puts the texts of loops with routines together, without a program
$(RT)/hand_texts: tests/native/hand_texts.c rt/c/pa68vec_hand.c rt/c/pa68vec.h rt/c/pa68rt.h $(RT)/flags | $(RT)
> $(CC) $(PA68_RT_CFLAGS) $< -lm -o $@
$(RT)/ptxkernels: tests/native/ptxkernels.c $(RT)/libpa68rt.a $(RT)/flags | $(RT)
> $(CC) $(PA68_RT_CFLAGS) $< $(RT)/pa68vec_kernels.o -ldl -o $@
# (X176b) the driver double of CUDA: a libcuda.so.1 of its own for the checks
$(RT)/fake/cuda/libcuda.so.1: tests/native/fakecuda.c tests/native/ptxrun.h $(RT)/flags | $(RT)
> mkdir -p $(RT)/fake/cuda
> $(CC) $(PA68_RT_CFLAGS) -fPIC -shared $< -o $@ -lm -lpthread
# (the review of X176b, finding 9) a driver with only the older entries of CUDA 11 and 12, and one without cuDeviceGetUuid
# (V9a) the management library that lies beside libcuda under WSL, for the driver's release
$(RT)/fake/nvml/libnvidia-ml.so.1: tests/native/fakenvml.c $(RT)/flags | $(RT)
> mkdir -p $(RT)/fake/nvml
> $(CC) $(PA68_RT_CFLAGS) -fPIC -shared $< -o $@
$(RT)/fake/cuda_old/libcuda.so.1: tests/native/fakecuda.c tests/native/ptxrun.h $(RT)/flags | $(RT)
> mkdir -p $(RT)/fake/cuda_old
> $(CC) $(PA68_RT_CFLAGS) -DPA68_FAKE_OLD -fPIC -shared $< -o $@ -lm -lpthread
$(RT)/fake/cuda_ancient/libcuda.so.1: tests/native/fakecuda.c tests/native/ptxrun.h $(RT)/flags | $(RT)
> mkdir -p $(RT)/fake/cuda_ancient
> $(CC) $(PA68_RT_CFLAGS) -DPA68_FAKE_ANCIENT -fPIC -shared $< -o $@ -lm -lpthread
# (X176a) the driver double of OpenCL: a libOpenCL.so.1 of its own for the checks (vecdriver-check.py, devices-check.py)
$(RT)/fake/opencl/libOpenCL.so.1: tests/native/fakeocl.c rt/c/pa68vec_oclc.h $(RT)/flags | $(RT)
> mkdir -p $(RT)/fake/opencl
> $(CC) $(PA68_RT_CFLAGS) -I rt/c -fPIC -shared $< -o $@ -lm -lpthread -ldl
check-sep: runtime $(S0)/pa68run $(S0)/pa68i $(S0)/pa68jrun
> python3 tests/tools/sep-check.py --jobs 12 $(O) tests/sep
> PA68_GC=stress python3 tests/tools/sep-check.py --jobs 12 --engines native,c $(O) tests/sep   # (the frames and maps an object registers)
> python3 tests/tools/interface-check.py --jobs 12 $(O) tests/sep tests/septime
> python3 tests/tools/septime-check.py --show-flags $(O) tests/septime   # (the timing check runs on demand: that it still finds the C path's switches)
# (X252) generated programs whose modules publicize values that are or hold routines, compiled whole and apart, with and
# without the optimiser on either side, against the generator's model.  make fuzz-publics SEED=n COUNT=n for more
> python3 tests/tools/publics-gen.py --build $(S0) --seed 1 --count 40 --jobs 24
fuzz-publics: runtime $(S0)/pa68run $(S0)/pa68jrun
> python3 tests/tools/publics-gen.py --build $(S0) --seed $(SEED) --count $(COUNT) --jobs 32 --out $(FUZZ_OUT)/publics
# (M3, D99) a program of separately compiled modules runs as fast as compiled whole: timed (about an hour), so a step of the nightly matrix (under the heavy lock) and on demand, never in a half of the check
# (natively and through C, with the optimiser and without; the programs and the modules' code moved over a grid)
check-septime: runtime
> python3 tests/tools/septime-check.py $(O) tests/septime
> python3 tests/tools/septime-check.py --switches "" $(O) tests/septime
> python3 tests/tools/septime-check.py --engine c $(O) tests/septime
> python3 tests/tools/septime-check.py --engine c --switches "" $(O) tests/septime
check-repl: $(S0)/pa68i runtime
> PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/repl-check.py --jobs 6 --tool $(S0)/pa68i --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" tests/repl
> PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/repl-check.py --jobs 6 --tool $(S0)/pa68i --flags "--native --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" tests/repl
# (D108) the interpreter and the interactive engine that an installation ships (PA/68 builds them): the run tests and the
# corpora as check-run runs them, the transcripts in both modes as check-repl (without a transcript's mode of the
# collector: the stress mode collects at every allocation of a session that PA/68 built itself, which then does not end
# in ten minutes; check-repl stresses the loaded programs on the bootstrap stage's session), the session's --vec
# switches as check-vec
check-shipped: $(addprefix $(S1)/,$(SHIPPED_S1)) runtime
> python3 tests/tools/run-check.py --engine $(S1)/pa68run --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/run/corpus-allow.txt --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 --jobs $(CHECK_JOBS) --timeout 300
> PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/repl-check.py --jobs 6 --drop-env PA68_GC --tool $(S1)/pa68i --flags "--standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" tests/repl
> PA68_DEVICES=$(S0)/pa68devices python3 tests/tools/repl-check.py --jobs 6 --drop-env PA68_GC --tool $(S1)/pa68i --flags "--native --standard rt/prelude/standard.a68 --gnu --standard rt/prelude/ga68compat.a68" tests/repl
> python3 tests/tools/devices-check.py --build $(S0) --session $(S1)/pa68i --session-only
# (X179) what that interpreter allocates for an interpreted operator and an interpreted call (the collector's account)
> python3 tests/tools/interpalloc-check.py "$(S1)/pa68run --standard $(CURDIR)/rt/prelude/standard.a68"
# (X188) the depth of calls of that interpreter and its session
> python3 tests/tools/calldepth-check.py --interp $(S1)/pa68run --session $(S1)/pa68i --standard rt/prelude/standard.a68
# the JIT as an engine (X6b): every own test as one input of pa68i --native, against the goldens of the other engines
check-jit: $(S0)/pa68i $(S0)/pa68jrun runtime
> python3 tests/tools/run-check.py --engine $(S0)/pa68jrun --prereq $(PREREQ) --no-corpus --flags "--standard rt/prelude/standard.a68" \
>     --gnu-prelude rt/prelude/ga68compat.a68 --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 --jobs 16 --timeout 900
# the elementary functions against MPFR (WP L2, plan/l_design.md): needs MPFR and GMP; MPFR_CFLAGS and MPFR_LIBS say where
MPFR_CFLAGS ?= -I $(HOME)/dev/mpfr/src -I $(HOME)/dev/gmp
MPFR_LIBS   ?= /usr/lib/x86_64-linux-gnu/libmpfr.so.6 /usr/lib/x86_64-linux-gnu/libgmp.so.10
MATH_PRELUDES := --check=no-real --standard rt/prelude/standard.a68 --standard rt/prelude/ga68compat.a68 --prelude src/sysio/platform_pa68.a68 --prelude rt/core/bignum.a68 --prelude rt/core/realmath.a68 --prelude rt/core/realmathl.a68
$(RT)/oracle: tests/math/oracle.c | $(RT)
> $(CC) $(MPFR_CFLAGS) $< $(MPFR_LIBS) -lm -o $@
# (X306) the functions of an angle next to every multiple of pi / 2 (some minutes on eight processors)
$(RT)/multiples: tests/math/multiples.c $(RT)/libpa68rt.a $(RT)/libpa68sys.a | $(RT)
> $(CC) -O2 -w -Irt/c $(MPFR_CFLAGS) $< $(RT)/libpa68rt.a $(RT)/libpa68sys.a $(MPFR_LIBS) -lm -lpthread -ldl -o $@
# (X303) which powers end within a format's bits and one more: every pair of small formats, and SHORT REAL (a minute on eight processors)
$(RT)/powers: tests/math/powers.c | $(RT)
> $(CC) -O2 -fopenmp $(MPFR_CFLAGS) $< $(MPFR_LIBS) -lm -o $@
check-math: $(RT)/oracle $(RT)/powers $(RT)/multiples runtime
> $(RT)/powers toy 5 6 && $(RT)/powers toy 6 5 && $(RT)/powers short
> python3 tests/tools/mathbound-check.py --engine $(S0)/pa68nrun --count 1500 --slow 40 --table
> $(RT)/multiples 8
> python3 tests/tools/math-check.py --oracle $(RT)/oracle --engine $(S0)/pa68nrun --preludes "$(MATH_PRELUDES)" --count 300 --seed 1
> python3 tests/tools/math-check.py --oracle $(RT)/oracle --engine $(S0)/pa68nrun --preludes "$(MATH_PRELUDES)" --count 200 --format 32 --seed 2
> python3 tests/tools/math-check.py --oracle $(RT)/oracle --engine $(S0)/pa68nrun --preludes "$(MATH_PRELUDES)" --count 60 --slow --seed 3
> python3 tests/tools/math-check.py --oracle $(RT)/oracle --engine $(S0)/pa68run --preludes "$(MATH_PRELUDES)" --count 40 --seed 4
> python3 tests/tools/math-check.py --oracle $(RT)/oracle --engine $(S0)/pa68nrun --preludes "$(MATH_PRELUDES)" --count 150 --format 80 --seed 5
> python3 tests/tools/math-check.py --oracle $(RT)/oracle --engine $(S0)/pa68crun --preludes "$(MATH_PRELUDES)" --count 40 --format 80 --seed 6
> python3 tests/tools/math-check.py --oracle $(RT)/oracle --engine $(S0)/pa68nrun --preludes "--check=no-real --standard rt/prelude/standard.a68 --standard rt/prelude/ga68compat.a68" --count 60 --prelude --seed 7
> python3 tests/tools/math-check.py --oracle $(RT)/oracle --engine $(S0)/pa68crun --preludes "--check=no-real --standard rt/prelude/standard.a68 --standard rt/prelude/ga68compat.a68" --count 40 --prelude --seed 8
check-jit-corpus: $(S0)/pa68i $(S0)/pa68jrun runtime
> python3 tests/tools/run-check.py --engine $(S0)/pa68jrun --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>     --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/c/corpus-allow.txt --own tests/run/*.a68 tests/run/*.a68.md tests/transput/*.a68 --jobs 16 --timeout 900
# generated programs across the engines and the external oracles (WP V, plan/v_design.md, doc/validation.md):
# check-fuzz is the quick slice in make check; fuzz runs SEED/COUNT/PROFILE/SIZE across every engine, the worker counts and Genie
A68G ?= $(firstword $(wildcard $(PREREQ)/a68g/bin/a68g) $(shell which a68g 2>/dev/null))
FUZZ_P = --standard rt/prelude/standard.a68 $(if $(filter ga68,$(PROFILE)),--standard rt/prelude/ga68compat.a68,)
FUZZ_A68G = $(if $(A68G),--a68g $(A68G),)
check-fuzz: runtime $(S0)/pa68run
> python3 tests/tools/fuzz-check.py --seed 1 --count 40 --engine e1="$(S0)/pa68run $(FUZZ_P)" --engine e2="$(S0)/pa68crun $(FUZZ_P)" \
>   --engine e3="$(S0)/pa68nrun $(FUZZ_P)" --engine e3opt="$(S0)/pa68nrun --opt $(FUZZ_P)" $(FUZZ_A68G) --out $(O)/fuzz --reduce --jobs 16
# (X137) the GNU profile makes no routine that yields a routine text (GNU's executables call it through a trampoline on a
# stack that later calls have written over: 37 of 300 programs of a nightly died so)
> python3 -c "import sys; sys.path.insert(0, 'tests/tools'); import a68gen; n = sum('PROC (INT) INT: (INT a) INT:' in a68gen.generate(s, 'ga68', 12) for s in range(1, 201)); sys.exit(n and 'a68gen: %d of 200 programs of the GNU profile make a routine that yields a routine text' % n)"
# (X137) a disagreement in which every engine agrees and an oracle alone dies by a signal is not reduced
> python3 tests/tools/fuzz-check.py --seed 1 --count 2 --engine e1="$(S0)/pa68run $(FUZZ_P)" --a68g tests/tools/oracle-dies.sh \
>   --out $(O)/fuzz-oracle --reduce --jobs 2 > $(O)/fuzz-oracle.log || true
> test "$$(grep -c 'not reduced: the engines agree and an oracle alone died by a signal' $(O)/fuzz-oracle.log)" = 2 || \
>   { echo "FUZZ FAIL an oracle that dies by a signal: the disagreement was reduced (or not seen)"; cat $(O)/fuzz-oracle.log; exit 1; }
# (V7e) thirty programs with bodies on simulated devices and the drivers' doubles; the seed is one
# that has a failure of every check behind the first iteration, which the host computes; every program also runs on the
# device that enters the host's code while the collector is at work (the host's threads collect, its own must not)
VECFUZZ_NEEDS = runtime $(S0)/pa68run $(S0)/pa68ir $(RT)/fake/opencl/libOpenCL.so.1 $(RT)/fake/cuda/libcuda.so.1
check-vecfuzz: $(VECFUZZ_NEEDS)
> python3 tests/tools/vecfuzz-check.py --build $(O) --targets
> python3 tests/tools/vecfuzz-check.py --build $(O) --seed 2373584 --count 30 --every-check --also "sim's host entry collecting" --quiet --out $(O)/fuzz-vec --jobs 8
SEED ?= 7
COUNT ?= 200
PROFILE ?= report
SIZE ?= 12
FUZZ_OUT ?= $(O)/fuzz
# (V7e) the profile vec: programs whose DPAR FOR bodies run on devices, with a judge of its own that also counts where each
# body went (tests/tools/vecfuzz-check.py; doc/validation/generated.md), on simulated devices and the stand-ins for the drivers
ifeq ($(PROFILE),vec)
fuzz: $(VECFUZZ_NEEDS)
> python3 tests/tools/vecfuzz-check.py --build $(O) --seed "$(SEED)" --count "$(COUNT)" --size "$(SIZE)" --out "$(FUZZ_OUT)" --reduce --jobs 24 $(if $(VECFUZZ_ALL),--all-configs,)
else
fuzz: runtime $(S0)/pa68run $(S0)/pa68i $(S0)/pa68jrun
> python3 tests/tools/fuzz-check.py --seed $(SEED) --count $(COUNT) --profile $(PROFILE) --size $(SIZE) \
>   --engine e1="$(S0)/pa68run $(FUZZ_P)" --engine e2="$(S0)/pa68crun $(FUZZ_P)" --engine e3="$(S0)/pa68nrun $(FUZZ_P)" \
>   --engine e2opt="$(S0)/pa68crun --opt $(FUZZ_P)" --engine e3opt="$(S0)/pa68nrun --opt $(FUZZ_P)" --engine e4="$(S0)/pa68jrun $(FUZZ_P)" \
>   --engine e3w4="env PA68_WORKERS=4 $(S0)/pa68nrun $(FUZZ_P)" --engine e3w128="env PA68_WORKERS=128 $(S0)/pa68nrun --opt $(FUZZ_P)" \
>   $(if $(filter report,$(PROFILE)),$(FUZZ_A68G),) $(if $(filter ga68,$(PROFILE)),--ga68,) \
>   --out $(FUZZ_OUT) --reduce --reduce-rounds 1 --jobs 24
endif
# (V10) steps of the nightly beyond check-vec: the tests that leave the choice to the model, with loops that look cheap and with loops that look dear, where no
# verdict may change; and loops on two devices of which the k-th call of a kind goes wrong
check-vec-sweep: $(VECFUZZ_NEEDS)
> python3 tests/tools/vec-check.py --build $(S0) --jobs 8 --sweep
> python3 tests/tools/vecdriver-check.py --build $(S0) --library opencl --fake $(RT)/fake/opencl --jobs 8 --sweep
> python3 tests/tools/vecdriver-check.py --build $(S0) --library cuda --fake $(RT)/fake/cuda --jobs 8 --sweep
> python3 tests/tools/vecdriver-check.py --build $(S0) --library both --fake $(RT)/fake/opencl:$(RT)/fake/cuda --jobs 8 --sweep
KTH ?= 8
check-vec-kth: $(VECFUZZ_NEEDS)
> python3 tests/tools/vecdriver-check.py --build $(S0) --library cuda --fake $(RT)/fake/cuda --jobs 8 --kth $(KTH)
> python3 tests/tools/vecdriver-check.py --build $(S0) --library both --fake $(RT)/fake/opencl:$(RT)/fake/cuda --jobs 8 --kth $(KTH)
# the same, and behind a batch in which nothing disagreed its programs that end on the machine's own devices: on demand and
# attended, in no check and in no nightly (doc/validation/generated.md, "The devices of the machine").  No variable of make
# names a device, so that nothing in the environment can: check-vecfuzz reads what the other targets would run
fuzz-vec-device: $(VECFUZZ_NEEDS)
> python3 tests/tools/vecfuzz-check.py --build $(O) --seed "$(SEED)" --count "$(COUNT)" --size "$(SIZE)" --out "$(FUZZ_OUT)" --reduce --jobs 8 --device cuda,cuda:copies,opencl
# the whole validation matrix with a report (doc/validation.md): the check suites, the long differentials, the worker matrix,
# MPFR, both fixpoints, the stage-1 determinism suite and the generated programs of the three profiles with the date's seed
NIGHTLY_FLAGS ?=
nightly:
> python3 tests/tools/matrix.py --out $(O)/nightly --build $(O) $(NIGHTLY_FLAGS)
# the dispatch tables of the three engines (X10): every opcode has a handler, every table entry names a known opcode or hole
check-dispatch:
> python3 tests/tools/dispatch-check.py
# (which pure texts are values is a decision a program's output does not show: asserted from the IR dump, X40)
check-ir: $(S0)/pa68ir $(S0)/pa68c
> python3 tests/tools/golden-check.py --tool $(S0)/pa68ir --ext .ir --flags "--standard rt/prelude/standard.a68" tests/ir
# (X175, D109) the listing of the IR with its source: goldens of pa68ir --source as the lowering made the IR and after
# the optimiser, and its rule read a second time (tests/tools/listing-check.py) over the run tests, the listing's texts
# and two sources of the compiler, with twelve defects planted into right listings first
> python3 tests/tools/golden-check.py --markdown --tool $(S0)/pa68ir --ext .lst --flags "--standard rt/prelude/standard.a68 --source" tests/ir/listing
> python3 tests/tools/golden-check.py --markdown --tool $(S0)/pa68ir --ext .opt.lst --flags "--standard rt/prelude/standard.a68 --source --opt" tests/ir/listing
> python3 tests/tools/listing-check.py --build $(O) --flags "--standard rt/prelude/standard.a68" --gnu-prelude rt/prelude/ga68compat.a68 --self-test \
>   --jobs $(CHECK_JOBS) --modules $(ALL_MODULES) --compiler src/driver/pa68c.a68 src/ir/opt.a68 -- tests/run/*.a68 tests/run/*.a68.md tests/ir/listing/*.a68 tests/ir/listing/*.a68.md
# (X157) a module with a postlude, with a standard prelude that has not the routines for the postludes pending: E-IR-6
> $(S0)/pa68ir --standard tests/ir/standard/bare.a68 tests/ir/standard/postlude.a68 2>&1 >/dev/null | grep -q "error E-IR-6: a module has a postlude" || \
>   { echo "IR FAIL tests/ir/standard/postlude.a68 with a bare standard environment: E-IR-6 is expected"; exit 1; }
# (F6b) a hole marked BLOCKING with a standard prelude that has not the routines of the bracket: refused, not called without
> $(S0)/pa68ir --standard tests/ir/standard/bare.a68 tests/ir/foreign_blocking.a68 2>&1 >/dev/null | grep -c "error E-FFI-11: a hole marked BLOCKING needs the routine pa68_blocking_" | grep -qx 4 || \
>   { echo "IR FAIL foreign_blocking.a68 with a bare standard environment: E-FFI-11 is expected for both routines at both places"; exit 1; }
> python3 tests/tools/captures-check.py --tool $(S0)/pa68ir --flags "--standard rt/prelude/standard.a68" \
>   --frozen f_passed,f_kept,f_unit,f_text,g_text,h_text,g_down,g_up,f_bound,f_alias,f_round,f_renamed --plain f_called,g_called,slow tests/run/frozen_values.a68
# (M2e) a text that a unit of a DPAR or the body of a DPAR FOR only calls stays plain: its creator waits for them
> python3 tests/tools/captures-check.py --tool $(S0)/pa68ir --flags "--standard rt/prelude/standard.a68" \
>   --frozen f_async_in_unit,f_handed --plain f_in_units,f_in_loop,f_nested tests/run/frozen_dpar.a68
> python3 tests/tools/corpus-check.py --tool $(S0)/pa68ir --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/ir/corpus-allow.txt --jobs $(CHECK_JOBS)

check-effects: $(S0)/pa68effects
> python3 tests/tools/golden-check.py --tool $(S0)/pa68effects --ext .effects --flags "--standard rt/prelude/standard.a68" tests/effects
> python3 tests/tools/corpus-check.py --tool $(S0)/pa68effects --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/effects/corpus-allow.txt --jobs $(CHECK_JOBS)

check-scope: $(S0)/pa68scope
> python3 tests/tools/golden-check.py --tool $(S0)/pa68scope --ext .scope --flags "--standard rt/prelude/standard.a68" tests/scope
> python3 tests/tools/corpus-check.py --tool $(S0)/pa68scope --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/scope/corpus-allow.txt --jobs $(CHECK_JOBS)

# (X275) what stands where a PURE PROC is required, and what an operator with a balanced operand is identified as: generated cases
# against a model of Foundation 6.2, 6.3 and 2.13.4.1, the cases that are taken run.  make fuzz-qualify SEED=n COUNT=n for more
QUALIFY := python3 tests/tools/qualify-gen.py --tool $(S0)/pa68effects --flags "--standard rt/prelude/standard.a68"
check-qualify: runtime $(S0)/pa68effects $(S0)/pa68run
> $(QUALIFY) --engines $(S0)/pa68run $(S0)/pa68nrun --seed 1 --count 3000
> $(QUALIFY) --engines $(S0)/pa68nrun $(S0)/pa68crun --opt --seed 2 --count 1500
fuzz-qualify: runtime $(S0)/pa68effects $(S0)/pa68run
> $(QUALIFY) --engines $(S0)/pa68run $(S0)/pa68nrun $(S0)/pa68jrun --seed $(SEED) --count $(COUNT) --jobs 24
> $(QUALIFY) --engines $(S0)/pa68nrun $(S0)/pa68crun --opt --seed $(SEED) --count $(COUNT) --jobs 24

check-coerce: runtime $(S0)/pa68coerce $(S0)/pa68run
> python3 tests/tools/golden-check.py --tool $(S0)/pa68coerce --ext .coerce --flags "--standard rt/prelude/standard.a68" tests/coerce
# (X264) nothing is dropped because a table is full: the steps of a coercion, modes behind many names, a union's modes, an error
# behind many warnings; and every question about a mode is asked once: modes that lead to themselves, modes that name another twice
> python3 tests/tools/room-check.py --interpreter "$(S0)/pa68run" --compiler "$(S0)/pa68nrun" --jobs 12
# (X280) what a message shows to write instead is right in its place
> python3 tests/tools/shown-check.py --tool "$(S0)/pa68effects --count --standard rt/prelude/standard.a68" --self-test tests/run/jump_made.a68 tests/run/fail_source_texts.a68
> python3 tests/tools/corpus-check.py --tool $(S0)/pa68coerce --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/coerce/corpus-allow.txt --jobs $(CHECK_JOBS)

# (X166) the operators of the Report's standard prelude (RR 10.2.3, 10.2.4, 10.2.1.n, o) and its constants and functions
# (10.2.1, 10.2.3.12), at every length in every representation PA/68 has: each with the Report's operand modes, yield
# and priority, through the front end; first the checker on copies of the prelude with one defect each
check-operators: $(S0)/pa68coerce
> python3 tests/tools/operators-check.py --self-test --tool $(S0)/pa68coerce --standard rt/prelude/standard.a68 --out $(S0)/operators

check-ident: $(S0)/pa68ident
> python3 tests/tools/golden-check.py --tool $(S0)/pa68ident --ext .ident --flags "--standard rt/prelude/standard.a68" tests/ident
> python3 tests/tools/corpus-check.py --tool $(S0)/pa68ident --prereq $(PREREQ) --flags "--standard rt/prelude/standard.a68" \
>   --gnu-prelude rt/prelude/ga68compat.a68 --allow tests/ident/corpus-allow.txt --jobs $(CHECK_JOBS)

check-modes: $(S0)/pa68modes
> python3 tests/tools/golden-check.py --tool $(S0)/pa68modes --ext .modes --flags "--standard rt/prelude/standard.a68" tests/modes

check-syntax: $(S0)/pa68parse
> python3 tests/tools/parse-check.py --parser $(S0)/pa68parse --prereq $(PREREQ) \
>   --own src/*/*.a68 tests/boot/*.a68 -- tests/syntax

check-lex: $(S0)/pa68lex
> python3 tests/tools/lex-check.py --lexer $(S0)/pa68lex --prereq $(PREREQ) tests/lex

check-boot: $(S0)/pa68neutralize
> python3 tests/tools/boot-check.py --neutralizer $(S0)/pa68neutralize \
>   --identity src/sysio/sysio.a68 src/lex/lexer.a68 src/boot/neutralize.a68 -- tests/boot
# (X157) a text the neutralizer refuses: E-BOOT-1 and the status 3
> $(S0)/pa68neutralize tests/boot/refused/dpar_for.a68 2>&1 >/dev/null | grep -q "error E-BOOT-1: bootstrap style: DPAR FOR must appear directly under a declarer" && \
>   { $(S0)/pa68neutralize tests/boot/refused/dpar_for.a68 > /dev/null 2>&1; test $$? -eq 3; } || \
>   { echo "BOOT FAIL tests/boot/refused/dpar_for.a68: E-BOOT-1 and the status 3 are expected"; exit 1; }

clean:
> rm -rf $(S0)
