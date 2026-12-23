# The pool's questions about tasks

How the pool finds out whether a task is cancelled, what a blocked worker may run, and whom to wake, without walking a
long chain of tasks. What the pool does is in [Tasks](../cabi/tasks.md) and in [The pool](../cabi/pool.md).

## The questions

| Question | Asked |
|---|---|
| is this task cancelled? | at joins, awaits, starts and polls, while an outcome is outstanding |
| does this task lie below the one that a blocked worker waits for? (`needed_by`) | at every look of a blocked worker |
| which sleeping worker does a new task wake? (`wake_choice`) | at every spawn, while a worker sleeps |
| which futures that a worker runs in place must be given up? | at its looks |

A task record points to its parent. A chain is as long as the recursion is deep. A walk at every question would cost the
square of the depth, so `rt/c/pa68tasks.h` answers them otherwise.

## Ancestors

Every record keeps its depth and a pointer that jumps over many levels. So the ancestor at a depth is found in a
logarithm of steps (`ancestor_at`).

`needed_by (t, root)` holds where the root is t itself. It also holds where the root is an ancestor of t, and neither t
nor a task between them is a future.

## Waking a sleeper

A short chain is walked. Beyond that, the sleepers are asked instead: each names the task that it waits for
(`sleeping_on`).

- Woken is the deepest that is an ancestor of the new task, with no future between.
- If there is none, it is one that awaits that future.

So the same worker is woken as by a walk.

## Cancellation

### Notes

The test notes on each task it passes that it was not cancelled, and at which count of outcomes. It marks those that are
cancelled, and such a mark is for good.

### When an older note holds

Where every pass that marked something after it marked only deeper tasks. A log of the passes, with the least depth of
each, answers that. A ring of the newest passes answers finer cases (`note_holds`).

A walk looks at a bounded number of passes, and otherwise goes on up.

### At a poll

A task asks once for each count.

## Futures run in place

A worker keeps the futures that it runs in place in a list. It goes through the list only where something was marked
that could lie above them, and gives them up from the lowest upwards in one pass.

## What stays a walk

- A recursion that asks seldom, while very many outcomes are fixed in between.
- An `AWAIT` of a future that another worker runs (`in_dynamic_chain`).

## The size of a record

It must stay within its size class of the collector's allocator. A word more would take every task to the next one.

## How it is checked

- `tests/native/tasks_test.c` holds every answer against the walk that it replaces, on random trees, also while a pass
  marks.
- `make check-workers` bounds the steps a task over the programs of `tests/walks`, by the pool's own report.
- `tests/native/pool_test.c` holds who runs what.
