# PA/68 in gdb: the values of ALGOL 68 modes as the language has them, and the logical tasks of a program.
#
#   (gdb) source /usr/local/share/pa68/gdb/pa68-gdb.py
#
# It works on native programs that were compiled with -g (doc/native/debugging.md) and needs a gdb with Python.  What it adds:
#
#   pa68 print *column       any value; also a row whose elements lie apart in storage (a column of a matrix, a field of a row of
#                            structures), which the command print cannot read
#   print a                  the bounds of a row that does not begin at 1: [0 : 2] = {5, 6, 7}
#   print rows               rows inside the elements of a row, unions there with their values
#   print u                  a union by its constituent: INT (42)
#   print later              a future with what it has come to
#   print f                  a routine by its name
#   print $at (a, 2, 3)      an element of any row, by ALGOL 68's subscripts; a subscript out of bounds is refused
#   pa68 task path           the logical task that the selected thread or fiber runs
#   pa68 tasks               the threads of the pool, what each runs, the constituents that are halted, and the tasks that wait
#   pa68 futures             the futures that the pool knows or that a frame of the selected thread names
#   pa68 environ             the identifiers that are seen from the selected frame, environ by environ
#
# Expressions are typed in the syntax of C.  A value that the description has no place for is <no value>.  Of a row as many
# elements are written as `print elements` allows, those of all its dimensions and of the rows in it together; a text counts as one,
# and has as many characters at most.  What is behind them is "...".

import contextlib
import functools
import re

import gdb

WORD = 8
NO_PLACE = 0xA680 << 48   # the place of a row whose elements lie apart; the low 48 bits are the address of its descriptor
ROW = re.compile(r"^(?:FLEX )?\[(,*)\] (.*)$")
NO_VALUE = "<no value>"
NOT_THERE = ("Location address is not set", "optimized out")   # what gdb says of a place that the description gives no value


class NotKnown(Exception):
    """what is asked for cannot be read here: a core file without the storage of a thread, for one"""


def command(invoke):
    """a command or a function: whatever goes wrong is said in one line, and what it has set of gdb is as it was.  gdb takes the
    language of expressions from the frame, and the frame may be one of the runtime's in Rust"""

    @functools.wraps(invoke)
    def guarded(*arguments):
        try:
            with setting("language", "minimal"):
                return invoke(*arguments)
        except gdb.GdbError:
            raise
        except NotKnown as e:
            raise gdb.GdbError(str(e)) from None
        except Exception as e:   # (every one: a command never ends in a trace of this file)
            raise gdb.GdbError(" ".join(str(e).split()) or type(e).__name__) from None

    return guarded


@contextlib.contextmanager
def setting(name, value):
    """a parameter of gdb for the time of a question"""
    before = gdb.parameter(name)
    gdb.execute(f"set {name} {value}", to_string=True)
    try:
        yield
    finally:
        gdb.execute(f"set {name} {'unlimited' if before is None or before == -1 else before}", to_string=True)


def int_at(address, size=WORD):
    return int.from_bytes(bytes(gdb.selected_inferior().read_memory(address, size)), "little", signed=True)


MODES = {}   # by name, for the time of one value: a program that is loaded again has others


def is_ours(symbol):
    """whether a symbol is described by ALGOL 68 text: the C library has a FILE of its own"""
    return symbol is not None and symbol.symtab.filename.endswith((".a68", ".a68.md"))


def mode_named(name):
    """the type of the mode of that name; as a part of a row's elements it is the same storage"""
    if name not in MODES:
        domains = (getattr(gdb, "SYMBOL_TYPE_DOMAIN", gdb.SYMBOL_VAR_DOMAIN), gdb.SYMBOL_STRUCT_DOMAIN)
        found = next((s for d in domains for s in gdb.lookup_static_symbols(name, d) if is_ours(s)), None)
        if found is None:
            raise NotKnown(f"the mode {name} is not described in this program")
        MODES[name] = found.type
    return MODES[name]


def element_mode(name):
    """the mode of the elements of a row of the mode `name`, and how many dimensions it has"""
    m = ROW.match(name or "")
    return (m.group(2), len(m.group(1)) + 1) if m else (None, 0)


def mode_of(value):
    return value.type.name or value.type.unqualified().name or ""


def has_value(value):
    """whether the description has a place for the value"""
    if value.is_optimized_out:
        return False
    address = value.address
    return address is None or int(address) & 0xFFFF << 48 != NO_PLACE or int(address) & (1 << 48) - 1 != 0


class Row:
    """a row: where its elements begin, and for every dimension its bounds and its stride in bytes"""

    def __init__(self, name, start, lower, upper, stride):
        self.element, self.dims = element_mode(name)
        self.start, self.lower, self.upper, self.stride = start, lower, upper, stride

    @staticmethod
    def described(name, address):
        """the row whose descriptor lies at the address: the elements, an offset, the lower bounds, the upper ones, the strides"""
        dims = element_mode(name)[1]
        words = [int_at(address + WORD * k) for k in range(2 + 3 * dims)]
        return Row(name, words[0] + words[1], words[2:2 + dims], words[2 + dims:2 + 2 * dims], words[2 + 2 * dims:])

    @staticmethod
    def of(value):
        """of a value whose mode is a row, None if it is none; NotKnown where it has no value"""
        name, s = mode_of(value), value.type.strip_typedefs()
        if not ROW.match(name):
            return None
        if not has_value(value) or value.address is None:
            raise NotKnown("the row has no value here")
        address = int(value.address)
        if s.code == gdb.TYPE_CODE_STRUCT:   # (a part of the elements of a row: its descriptor)
            return Row.described(name, address)
        if address & 0xFFFF << 48 == NO_PLACE:
            return Row.described(name, address & (1 << 48) - 1)
        dims = element_mode(name)[1]
        if s.sizeof == 0:   # (gdb does not know the bounds of a row without elements)
            return Row(name, address, [1] * dims, [0] * dims, [0] * dims)
        lower, upper, sizes = [], [], []
        for _ in range(dims):
            l, u = s.range()
            s = s.target().strip_typedefs() if len(lower) + 1 < dims else s.target()
            lower.append(l), upper.append(u), sizes.append(s.sizeof)
        return Row(name, address, lower, upper, sizes)

    def flat(self):
        return any(u < l for l, u in zip(self.lower, self.upper))

    def place(self, subscripts):
        return self.start + sum((i - l) * s for i, l, s in zip(subscripts, self.lower, self.stride))

    def bounds(self):
        """said where one of them is not 1, once for all dimensions"""
        if all(l == 1 for l in self.lower):
            return ""
        return "[" + ", ".join(f"{l} : {u}" for l, u in zip(self.lower, self.upper)) + "] = "


class At:
    """a row that lies at an address, by its descriptor: gdb has no type for one whose elements lie apart"""

    def __init__(self, name, address):
        self.name, self.address = name, address


def value_at(name, address):
    if element_mode(name)[0]:
        return At(name, address)
    return gdb.Value(address).cast(mode_named(name).pointer()).dereference()


class Writer:
    """writes one value, by the print options in force, and no more of it than they allow"""

    def __init__(self, options):
        self.options = {k: v for k, v in options.items() if k in ("format", "repeat_threshold", "symbols", "nibbles")}
        self.limit = options.get("max_elements") or 1 << 62
        self.left = self.limit
        MODES.clear()
        self.repeats = options.get("repeat_threshold") or 1 << 62

    def write(self, value):
        """a value, also one whose storage gdb cannot read as it stands"""
        try:
            return self.text(value)
        except NotKnown:
            return NO_VALUE
        except gdb.MemoryError as e:
            return f"<error: {e}>"
        except gdb.error as e:
            return NO_VALUE if any(t in str(e) for t in NOT_THERE) else f"<error: {e}>"

    def text(self, value):
        if isinstance(value, At):
            return self.row(Row.described(value.name, value.address))
        if not has_value(value):
            return NO_VALUE
        row = Row.of(value)
        if row is not None:
            return self.row(row)
        name, s = mode_of(value), value.type.strip_typedefs()
        if name.startswith("UNION (") and s.code == gdb.TYPE_CODE_STRUCT:
            return self.union(value)
        if name.startswith(("PROC ", "PURE PROC ")) and s.code == gdb.TYPE_CODE_STRUCT and "format" not in self.options:
            return routine_text(int(value["routine"]))
        if name.startswith("FUT ") and "format" not in self.options:
            return self.future(value)
        if s.code == gdb.TYPE_CODE_STRUCT and not s.fields():
            return "<incomplete type>"
        if s.code == gdb.TYPE_CODE_STRUCT:
            return "{" + ", ".join(f"{f.name} = {self.write(value[f.name])}" for f in s.fields()) + "}"
        return self.leaf(value)

    def leaf(self, value):
        return value.format_string(raw=True, styling=False, max_elements=0, **self.options)

    def row(self, row):
        if row.flat():
            return "<not allocated>"
        return row.bounds() + self.lines(row, ())

    def lines(self, row, before):
        d = len(before)
        lower, count = row.lower[d], row.upper[d] - row.lower[d] + 1
        if d + 1 == row.dims and not self.composed(row.element):
            return self.leaves(row, before, count)
        items, n = [], 0
        while n < count and self.left > 0:
            if d + 1 == row.dims or row.element == "CHAR" and d + 2 == row.dims:
                self.left -= 1
            items.append(self.lines(row, before + (lower + n,)) if d + 1 < row.dims else self.write(value_at(row.element, row.place(before + (lower + n,)))))
            n += 1
        return "{" + ", ".join(self.gathered(items)) + ("..." if n < count else "") + "}"

    def gathered(self, items):
        """equal ones that follow one another once, as gdb has it"""
        out, k = [], 0
        while k < len(items):
            n = 1
            while k + n < len(items) and items[k + n] == items[k]:
                n += 1
            out += [f"{items[k]} <repeats {n} times>"] if n >= self.repeats else [items[k]] * n
            k += n
        return out

    @staticmethod
    def composed(name):
        return element_mode(name)[0] is not None or name.startswith(("UNION (", "STRUCT (", "PROC ", "PURE PROC ", "FUT "))\
            or mode_named(name).strip_typedefs().code not in (gdb.TYPE_CODE_INT, gdb.TYPE_CODE_FLT, gdb.TYPE_CODE_BOOL, gdb.TYPE_CODE_CHAR, gdb.TYPE_CODE_PTR, gdb.TYPE_CODE_RANGE)

    def leaves(self, row, before, count):
        """a line of plain elements: read into one buffer, which gdb writes as it writes any row or text"""
        letters = row.element == "CHAR"
        n = min(count, self.limit if letters else self.left)
        if not letters:   # (a text counts as one, where it is an element)
            self.left -= n
        if n == 0:
            return "{...}"
        element, size, stride = mode_named(row.element), mode_named(row.element).sizeof, row.stride[-1]
        start = row.place(before + (row.lower[-1],))
        read = gdb.selected_inferior().read_memory
        data = bytes(read(start, n * size)) if stride == size else b"".join(bytes(read(start + k * stride, size)) for k in range(n))
        room = gdb.parameter("max-value-size")
        with setting("max-value-size", "unlimited") if room is not None and 0 <= room < len(data) else contextlib.nullcontext():
            text = self.leaf(gdb.Value(data, element.array(0, n - 1)))
        if n == count:
            return text
        return text[:-1] + "...}" if text.endswith("}") else text + "..."

    def union(self, value):
        """by its constituent; as a part of a row's elements it is described without its value"""
        what = enumerated(value["holds"])
        if what == "undefined":
            return "<undefined>"
        if what == "VOID":
            return "EMPTY"
        s = value.type.strip_typedefs()
        if s["holds"].name is not None and "value" in [f.name for f in s.fields()]:
            part = s["value"]
            if part.type.strip_typedefs().name == "the value of a constituent":
                return f"{what} ({self.write(value_at(what, int(value.address) + part.bitpos // 8))})"
        return f"{what} ({self.write(value['value'])})"

    def future(self, value):
        if int(value) == 0:
            return "<undefined>"
        task = value.dereference()
        state = enumerated(task["state"])
        if state != "yielded":
            return state
        return f"yielded: {self.write(task['value'].dereference())}" if "value" in [f.name for f in task.type.strip_typedefs().fields()] else state


def enumerated(value):
    """the name of a number of the description, without its brackets"""
    n = int(value)
    return next((f.name for f in value.type.strip_typedefs().fields() if f.enumval == n), "undefined").strip("<>")


def writer():
    return Writer(gdb.print_options())


def routine_text(address):
    """the routine whose code begins there, by the name that declares it"""
    if address == 0:
        return "<undefined>"
    block = gdb.block_for_pc(address)
    while block is not None and block.function is None:
        block = block.superblock
    if block is None:
        return f"routine at {address:#x}"
    name = block.function.name
    return f"routine text of line {block.function.line}" if name == "routine text" else f"routine {name}"


class Printer:
    """writes a value when gdb asks for it: only then does gdb say in which format"""

    def __init__(self, value):
        self.value = value

    def to_string(self):
        try:
            return writer().write(self.value)
        except Exception:
            return NO_VALUE


def lookup(value):
    """the printer of a value of an ALGOL 68 mode, or None: gdb's own does it"""
    try:
        name, s = mode_of(value), value.type.strip_typedefs()
        if ROW.match(name) and s.code == gdb.TYPE_CODE_ARRAY:
            if value.is_optimized_out or value.address is None:
                return None
            apart = int(value.address) & 0xFFFF << 48 == NO_PLACE
            element, dims = element_mode(name)   # (a line of plain elements from 1 on is gdb's: it counts the elements of every line by itself)
            return Printer(value) if apart or s.sizeof == 0 or dims > 1 or Row.of(value).bounds() or Writer.composed(element) else None
        if s.code == gdb.TYPE_CODE_STRUCT and (ROW.match(name) or name.startswith(("UNION (", "PROC ", "PURE PROC "))) or name.startswith("FUT "):
            return Printer(value)
    except Exception:
        return Printer(value)
    return None


class Element(gdb.Function):
    """$at (row, subscript, ...): an element of a row by its subscripts, wherever the elements lie."""

    def __init__(self):
        super().__init__("at")

    @command
    def invoke(self, *arguments):
        if not arguments:
            raise gdb.GdbError("a row and its subscripts are due: $at (row, 2, 3)")
        value, *subscripts = arguments
        s = value.type.strip_typedefs()
        if s.code == gdb.TYPE_CODE_PTR and ROW.match(s.target().name or ""):   # a name of a row: the address of the descriptor
            if value.is_optimized_out:
                raise gdb.GdbError("the row has no value here")
            if int(value) == 0:
                raise gdb.GdbError("the name is NIL")
            row = Row.described(s.target().name, int(value))
        else:
            row = Row.of(value)
        if row is None:
            raise gdb.GdbError(f"{value.type} is no row")
        subs = [int(i) for i in subscripts]
        if len(subs) != row.dims:
            raise gdb.GdbError(f"{row.dims} subscripts are due" if row.dims > 1 else "one subscript is due")
        if row.flat():
            raise gdb.GdbError("the row has no elements")
        for i, l, u in zip(subs, row.lower, row.upper):
            if not l <= i <= u:
                raise gdb.GdbError(f"the subscript {i} is outside the bounds {l} : {u}")
        found = value_at(row.element, row.place(subs))
        if isinstance(found, At):   # (a row in a row: its descriptor, for which there is a printer)
            return gdb.Value(found.address).cast(mode_named(found.name).pointer()).dereference()
        return found


# ---- the logical tasks ----
STATES = {0: "pending", 1: "running", 2: "yielded", 3: "failed"}
HIDDEN = 1 << 63   # the runtime hides some links from its collector


def running():
    """a program is there to be asked: a process or a core file"""
    if gdb.selected_inferior().pid == 0:
        raise gdb.GdbError("no program runs")


def runtime(name):
    """a variable of the runtime, of the selected thread where each has its own.  It is looked for by itself: the program
    may have an identifier of the same name"""
    found = [s for s in [gdb.lookup_global_symbol(name)] + list(gdb.lookup_static_symbols(name)) if s is not None and "/pa68" in "/" + s.symtab.filename.rpartition("/")[2]
             or s is not None and s.symtab.filename.endswith("/rtcore.c")]
    if not found:
        raise NotKnown("this is no program of PA/68")
    try:
        value = found[0].value()
        value.fetch_lazy()
        return value
    except (gdb.error, gdb.MemoryError):
        raise NotKnown("the task of this thread is not known: its own storage cannot be read") from None


def is_first():
    return gdb.selected_thread().num == 1


def thread_task():
    """the path of the logical task of the selected thread, as a failure would write it, None where it runs none; and what it does,
    where that is not its own text"""
    helper = runtime("my_helper")
    if int(helper) != 0:   # (a thread that runs a constituent while it is inside a function that may wait)
        fiber = helper["job"]
        return (fiber["path"].string(errors="replace"), "inside a call of C") if int(fiber) != 0 else (None, "")
    if is_first():
        if int(runtime("cur_fiber")) == int(runtime("idle_fiber").address):
            return None, "waits until a constituent can run"
    elif int(runtime("pa_cur_task")) == 0:
        return None, ""
    base = int(runtime("pa_task_index_base"))
    text = runtime("pa_task_path").string(errors="replace")
    return f"{text[:base]}{int(runtime('pa_task_index'))}]" if base > 0 else text, ""


def of_program(frame):
    """whether a frame is one of ALGOL 68 text that is described: a routine of the runtime in C or Rust is none"""
    return is_ours(frame.function())


def source_place():
    """the innermost line of the program's own text in the selected thread"""
    f = gdb.newest_frame()
    while f is not None:
        sal = f.find_sal()
        if of_program(f) and sal.symtab is not None:
            return f"{sal.symtab.filename}:{sal.line} in {f.function().name}"
        f = f.older()
    return ""


def in_every_thread(do):
    """do for each thread of the program, with the selection as it was afterwards"""
    thread, frame = gdb.selected_thread(), gdb.selected_frame()
    try:
        for t in sorted(gdb.selected_inferior().threads(), key=lambda t: t.num):
            t.switch()
            do(t, t.num == thread.num)
    finally:
        thread.switch()
        frame.select()


def queued_tasks():
    """the tasks that wait in the queues of the pool"""
    queues, workers = runtime("queues"), int(runtime("nworkers"))
    if int(queues) == 0:
        return
    for w in range(workers):
        q = queues[w]
        for k in range(int(q["top"]), int(q["bottom"])):
            if int(q["buf"][k]) != 0:
                yield q["buf"][k].dereference()


def path_of(task):
    """of a task that does not run: a future has its path, a child that of its group and its index"""
    if int(task["path"]) != 0:
        return task["path"].string(errors="replace")
    group = task["group"]
    if int(group) == 0 or int(group["path"]) == 0:
        return "a future" if int(task["kind"]) == 0 else "a task"
    first, last = int(task["index"]), int(task["last"])
    return f"{group['path'].string(errors='replace')}/{group['kind'].string()}" + (f"[{first}]" if last <= first else f"[{first} : {last}]")


HALTED = {0: "ready", 1: "halted at DOWN", 2: "waits for its constituents", 4: "inside a call of C"}


def constituents():
    """the constituents of parallel clauses, the program's own text among them, each with what it does; None for the one that the
    first thread is in"""
    fiber, current = runtime("all_fibers"), int(runtime("cur_fiber"))
    while int(fiber) != 0:
        state = int(fiber["state"])
        if state in HALTED:
            yield fiber["path"].string(errors="replace"), None if int(fiber) == current and state == 0 else HALTED[state]
        fiber = fiber["next"]


class Pa68(gdb.Command):
    """The logical tasks and the environs of a PA/68 program."""

    def __init__(self):
        super().__init__("pa68", gdb.COMMAND_DATA, gdb.COMPLETE_NONE, True)


class Print(gdb.Command):
    """pa68 print EXPRESSION: write the value of an expression, also of a row whose elements lie apart in storage.
pa68 print/x EXPRESSION: its elements in a format of print."""

    def __init__(self):
        super().__init__("pa68 print", gdb.COMMAND_DATA, gdb.COMPLETE_EXPRESSION)

    @command
    def invoke(self, argument, from_tty):
        options = gdb.print_options()
        given = re.match(r"/(\w)\s*", argument)
        if given:
            options, argument = dict(options, format=given.group(1)), argument[given.end():]
        if not argument.strip():
            raise gdb.GdbError("an expression is due: pa68 print *column")
        try:
            value = gdb.parse_and_eval(argument)
        except gdb.error as e:
            if any(t in str(e) for t in NOT_THERE):
                print(NO_VALUE)
                return
            raise
        print(Writer(options).write(value))


class Task(gdb.Command):
    """The logical task that the selected thread runs."""

    def __init__(self):
        super().__init__("pa68 task", gdb.COMMAND_DATA, gdb.COMPLETE_NONE, True)


class TaskPath(gdb.Command):
    """Write the path of the logical task that the selected thread runs, as a diagnostic has it."""

    def __init__(self):
        super().__init__("pa68 task path", gdb.COMMAND_DATA)

    @command
    def invoke(self, argument, from_tty):
        running()
        path, what = thread_task()
        if path is None:
            raise gdb.GdbError("the selected thread " + (what or "runs no task"))
        print(path)


class Tasks(gdb.Command):
    """List the threads of the program with the logical task that each runs, the constituents of parallel clauses that are
halted, and the tasks that wait for a thread."""

    def __init__(self):
        super().__init__("pa68 tasks", gdb.COMMAND_DATA)

    @command
    def invoke(self, argument, from_tty):
        running()
        runtime("nworkers")
        told, first = set(), []

        def one(t, chosen):
            try:
                path, what = thread_task()
                own = path is not None or what or is_first() or 0 < int(runtime("pa_worker")) < int(runtime("nworkers"))
            except NotKnown:
                path, what, own = None, "its task is not known", True
            place = source_place()
            if not own and not place:
                return  # a thread of the runtime's own (one of these has the number behind the workers') or of a library
            told.add(path)
            if path is not None and is_first() and int(runtime("pa_cur_task")) != 0:
                first.append(path)
            print(f"{'*' if chosen else ' '} thread {t.num}: " + (", ".join(x for x in (path, place, what) if x) or "idle"))

        in_every_thread(one)
        for path, what in constituents():
            if what is None and first and not (first[0] + "/").startswith(path + "/"):
                what = "awaits a future"   # (the thread runs what it needs meanwhile)
            if what is not None and path not in told:
                print(f"  {path}: {what}")
        for task in queued_tasks():
            print(f"  waiting: {path_of(task)}")


class Futures(gdb.Command):
    """List the futures that the frames of the selected thread name, and those that the pool runs or has not begun."""

    def __init__(self):
        super().__init__("pa68 futures", gdb.COMMAND_DATA)

    @command
    def invoke(self, argument, from_tty):
        running()
        seen, lines = set(), []
        frame, chosen = gdb.newest_frame(), gdb.selected_frame()
        while frame is not None:
            if of_program(frame):
                for name, value in names_of(frame.block(), frame):
                    if isinstance(value, gdb.Value) and mode_of(value).startswith("FUT ") and int(value) not in seen:
                        seen.add(int(value))
                        lines.append(f"  {name}: {writer().write(value)}")
            frame = frame.older()
        chosen.select()

        def those_running(t, _):
            try:
                task = runtime("pa_cur_task")
            except NotKnown:
                return
            while int(task) != 0:
                r = task.dereference()
                if int(r["kind"]) == 0 and int(task) not in seen:
                    seen.add(int(task))
                    lines.append(f"  {path_of(r)}: {STATES.get(int(r['state']), '?')}")
                task = gdb.Value(int(r["below"]) & HIDDEN - 1).cast(task.type)

        in_every_thread(those_running)
        for task in queued_tasks():
            if int(task["kind"]) == 0 and int(task.address) not in seen:
                lines.append(f"  {path_of(task)}: pending")
        for line in lines:
            print(line)
        # with one worker a future that is not begun lies in no queue; a halted constituent names what it names on a stack of its own
        if int(runtime("nworkers")) <= 1 or int(runtime("cur_fiber")) != int(runtime("root_fiber").address):
            print("  others are not known: one that has not begun is known by its name alone")
        elif not lines:
            print("  none")


# ---- the environs ----
MADE = "<made at>"   # the label by which the description says where a routine stands: an instruction of the text around it


def function_block(block):
    while block is not None and block.function is None:
        block = block.superblock
    return block


def folded(name):
    return name.replace("_", "")


def names_of(block, frame):
    """the identifiers that a range and those around it in a routine declare or apply, the innermost first, with their values in that
    frame: None where there is none, and for all of them without a frame; a text where the name hides others and is no value.  A name in
    another spelling is the same one"""
    seen = set()
    while block is not None and not block.is_global and not block.is_static:
        for s in sorted(block, key=lambda s: (not s.is_argument, s.line, "" if s.is_argument else s.name)):
            if s.addr_class == gdb.SYMBOL_LOC_LABEL and not s.name.startswith("<") and folded(s.name) not in seen:
                seen.add(folded(s.name))
                yield s.name, "revealed, and not applied"
            elif (s.is_variable or s.is_argument) and folded(s.name) not in seen:
                seen.add(folded(s.name))
                value = None
                if frame is not None:
                    try:
                        value = s.value(frame)
                        value = value if has_value(value) else None
                    except (gdb.error, gdb.MemoryError):
                        value = None
                if s.type is None or s.type.name != "label":
                    yield s.name, value
                else:
                    yield s.name, "label"
        if block.function is not None:
            return
        block = block.superblock


def static_links(frame):
    """the addresses of the frames around that of a routine, by the static links: the first word of every frame.  None where the
    routine has no frame yet, or no more: then the register is its caller's"""
    here = int(frame.read_register("r12"))
    older = frame.older()
    if frame.level() == 0 and older is not None and not int(frame.read_register("rsp")) <= here < int(older.read_register("rsp")):
        return None
    out, address = [], int_at(here)
    while address != 0 and len(out) < 1000 and address not in out:
        out.append(address)
        try:
            address = int_at(address)
        except gdb.MemoryError:
            break
    return out


class Environ(gdb.Command):
    """Write the identifiers that are seen from the selected frame with their values: its own first, then those of each
environ around it."""

    def __init__(self):
        super().__init__("pa68 environ", gdb.COMMAND_DATA)

    @command
    def invoke(self, argument, from_tty):
        running()
        frame = gdb.selected_frame()
        if not of_program(frame):
            sal = frame.find_sal()
            if frame.function() is None and sal.symtab is not None and sal.symtab.filename.endswith((".a68", ".a68.md")):
                raise gdb.GdbError("the program is not described: compile it with -g")
            raise gdb.GdbError("the selected frame is none of ALGOL 68 text: select one with up")
        # the texts around, by the places where their routines are made
        levels, block = [], frame.block()
        while block is not None and len(levels) < 1000:
            f = function_block(block)
            if f is None:
                break
            levels.append((f, block))
            made = next((s for s in f if s.name == MADE), None)
            block = gdb.block_for_pc(int(made.value())) if made is not None else None
        # their frames, wherever they are
        links, frames = static_links(frame), {}

        def look(t, _):
            f = gdb.newest_frame()
            while f is not None:
                if of_program(f):
                    r12 = int(f.read_register("r12"))
                    if r12 in links and r12 not in frames:
                        frames[r12] = (t, f, function_block(f.block()).start)
                f = f.older()

        if links and len(levels) > 1:
            in_every_thread(look)
        chosen, seen, at = gdb.selected_thread(), set(), 0
        try:
            for k, (text, block) in enumerate(levels):
                there = frame if k == 0 else None
                if k > 0:
                    found = next((j for j in range(at, len(links or [])) if links[j] in frames and frames[links[j]][2] == text.start), None)
                    if found is not None:
                        t, there, _ = frames[links[found]]
                        at = found + 1
                        t.switch()
                names = []
                for name, value in names_of(block, there):
                    if folded(name) not in seen:
                        seen.add(folded(name))
                        if not isinstance(value, str):
                            names.append((name, value))
                if there is None:
                    print(f"{text.function.name}, not known from here: {', '.join(n for n, _ in names) or 'nothing'}")
                    continue
                print(f"{text.function.name}:")
                for name, value in names:
                    print(f"  {name} = {NO_VALUE if value is None else writer().write(value)}")
        finally:
            chosen.switch()
            frame.select()


def register():
    gdb.pretty_printers[:] = [p for p in gdb.pretty_printers if getattr(p, "__name__", "") != "pa68"]
    lookup.__name__ = "pa68"
    gdb.pretty_printers.insert(0, lookup)
    Element(), Pa68(), Print(), Task(), TaskPath(), Tasks(), Futures(), Environ()


register()
