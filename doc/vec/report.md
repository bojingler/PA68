# What the report of devices says

`PA68_VEC_VERBOSE=1` makes a program report at its end what became of its devices ([The report](../vec.md#the-report)).
Here are the words of that report, and what you can do about each.

## How to read it

Every line begins with `pa68 vec:`.

| The line | What it has |
|---|---|
| `the list` | the devices that were asked for, and where the list came from |
| `device` | a device: `attached`, or `set aside` and why |
| `offers N:` | [what became of the library's operations](#operations-of-the-library) |
| `bodies N:` | [what became of the loops](#loops) |
| `done on device` | how many computations each device did |
| `no loop is given to it` | a device whose driver did not take [a text of the verification](backends.md#what-a-wrong-result-means): which text, and what the driver said. It does the library's operations alone |
| `the loop at` | why a loop that is handed a routine [stayed on the processor](bodies.md#when-the-host-keeps-the-loop) |
| `verify:` | what [the comparison with the processor](verify.md) found |
| `the offer's settings` | the settings, and where the rates of the processor came from |
| `site` | a `VEC` generator by its place in the program, [where its rows lay](#where-the-rows-lay), and who used them |
| `this process is the child of a fork` | [such a process](../vec.md#a-program-that-forks) has no device |

The other lines are counts for whoever works on PA/68.

### What is counted

An operation counts each time it is offered, and a loop each time it runs. Each has one outcome.

A loop that is over before it could be offered is not counted.

### What is no fault

`the model chose the host` is the usual answer for short rows and small loops: the processor is expected to be done
first.

No outcome changes what the program computes. Only a lost device may end it.

## Operations of the library

| The report says | What it means | What you can do |
|---|---|---|
| `done on a device` | the device computed it | |
| `divided between a device and the host` | [each computed a part](offer.md#co-execution) | |
| `the model chose the host` | the processor is expected to be done first, the moves counted | keep the rows on the device, or do more with each element; `offload=always` shows what the device takes |
| `no operand in VEC storage` | the rows lie on the heap: they were made there, or copied | [keep them in `VEC` storage](../vec.md#keeping-a-row-where-a-device-reaches-it) |
| `no device does it exactly` | the device lacks the format, or its verification found other values | `pa68devices LIST` shows what it has |
| `no device reaches the operands` | they lie in memory of the host, and the device takes no copies | make them with `VEC` |
| `beyond the budget` | the rows do not fit the memory that the program may use there, nor do pieces of them | raise `PA68_VEC_MEMORY` |
| `a rate not known` | the facts of the device or of the processor lack a figure that the choice needs | [measure again](../vec.md#measuring-again) |
| `a call that may wait ran beside` | a C function marked `BLOCKING` was running | |
| `offload=never` | the setting forbids it | |
| `an element the device would not give` | a value that is no number, or one that a check refuses: the processor did the whole operation | |
| `memory refused` | the driver or the system gave no memory for it, or the device has too much of what was [given up](offer.md#when-it-is-given-back) | see what else uses the device, or lower `PA68_VEC_MEMORY` |
| `a device failed` | a copy or a computation failed there. The device is set aside | look at its line, and into the system's log |
| `a device did not end in time` | it took longer than `launch_limit`, or [did not begin](offer.md#a-launch-that-does-not-begin). The device is set aside | raise `launch_limit` for a device that is only slow |
| `its device was set aside while it waited` | another computation failed or hung there, or that was found when this one was offered | look at the device's line |
| `a device was lost` | it disappeared. The program ends only where the last copy of a value was there | |
| `the host's result was another (verify)` | with the word `verify`: the device had computed something else, and is set aside. The program has the processor's result | [find out what is wrong](verify.md#where-a-device-was-wrong) with the device |

## Loops

| The report says | What it means | What you can do |
|---|---|---|
| `done on a device` | one device or several computed it | |
| `done but for marked iterations` | the processor computed the iterations that [the device would not give](bodies.md#an-iteration-that-the-device-would-not-give) | |
| `given back by the flag` | there were more such iterations than a launch can name: the processor computed all from the first of them on | look for what in the loop fails, or is no number |
| `the model chose the host` | the processor is expected to be done first, the copies counted, or the loop's text [is not worth building yet](place.md#a-text-that-is-not-built-yet) | do more in an iteration, or have more of them. A loop that runs often may go there later |
| `a row no device reaches` | the loop reads a row that lies on the stack | declare it with `VEC` or `HEAP` |
| `beyond the budget` | the rows and the result do not fit the memory that the program may use there | raise `PA68_VEC_MEMORY`, or divide the loop yourself |
| `longer than a launch may take there` | [the system would end it](backends.md#a-system-that-ends-long-kernels) | make several loops of it |
| `no device takes its text` | the loop has no text in the language of the device | `pa68ir --vec-bodies` says what is in the way |
| `no device does it exactly` | the loop computes in a format that the device lacks | |
| `no device runs bodies` | the list has only simulated devices that take no loops | |
| `more captures than a launch takes` | the loop uses too many constants, variables and rows from outside | put values that belong together into one row |
| `a rate not known` | the facts of the device or of the processor lack a figure that the choice needs | [measure again](../vec.md#measuring-again) |
| `offload=never` | the setting forbids it | |
| `a text not loaded on a busy device` | a driver loads a text only while nothing runs, and something ran for too long | nothing: a later turn of the loop asks again |
| `memory refused` | the driver or the system gave no memory for it, or the device has too much of what was [given up](offer.md#when-it-is-given-back) | see what else uses the device, or lower `PA68_VEC_MEMORY` |
| `a device failed` | a copy or a computation failed there. The device is set aside | look at its line, and into the system's log |
| `a device did not end in time` | it took longer than `launch_limit`, or [did not begin](offer.md#a-launch-that-does-not-begin). The device is set aside | raise `launch_limit` for a device that is only slow |
| `its device was set aside while it waited` | another computation failed or hung there, or that was found when this one was offered | look at the device's line |
| `a device was lost` | it disappeared. The program ends only where the last copy of a value was there | |
| `a text the driver did not take` | a defect of PA/68, or of the driver: the text should be valid | report it, with the loop |
| `places the layer refused` | a defect of PA/68: a row's description did not agree with its storage | report it, with the program |

## Where the rows lay

| The report says | What it means | What you can do |
|---|---|---|
| `shared memory` | the device and the processor both reach the row, and it moves between them | |
| `the host's memory` | no device shares memory, the row is short, or only the processor uses it | |
| `the host's memory (shared memory was refused)` | the driver gave no more shared memory | lower `PA68_VEC_MEMORY`: rows are then computed in pieces |

## How this is checked

`tests/tools/vecreport-check.py`, in `make check-codes`, compares these three tables with the runtime's (`rt/c/pa68vec.c`), both
ways.
