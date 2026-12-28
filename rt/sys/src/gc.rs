//! gc.rs: the collector (plan/g_design.md, decision D34). A nonmoving mark-sweep heap behind
//! `pa_heap`. Every block carries a 16-byte header naming its layout: raw bytes, conservative words,
//! or `count` values of a mode descriptor (`rt/c/pa68desc.h`). Spans of 256 KiB hold blocks of one
//! size class, larger blocks have a span of their own, and a two-level span map finds the block of any
//! interior address. The allocator never collects: it raises `pa_gc_pending` when the bytes allocated
//! since the last collection reach the threshold: `growth` live heaps, two unless `PA68_GC=growth=N` says otherwise (in stress mode
//! after every allocation), and compiled code collects at its next safepoint
//! through `pa68_gc_begin`, the mark entry points and `pa68_gc_end`. Once the parallel runtime starts worker threads
//! (`pa68_gc_multi`, R0) every thread allocates small blocks from its own cache of free blocks per size class, refilled
//! from the global free lists under a lock (R0.2); marking and sweeping stay with the collecting thread while the
//! runtime holds every other worker at a safepoint (R0.3), and the sweep empties the caches.
//!
//! Where the memory comes from (X97).  Spans and large blocks below MAP_MIN lie in arenas that are mapped from the
//! system and are its zero pages: a page exists once it is written, and nothing here writes a page before a block
//! on it is handed out.  An arena is cut into granules of SPAN_SIZE; a span is one granule, a large block a run of
//! them.  A span is carved as its blocks are asked for (`fresh`), and a block is cleared at its handing out only
//! where it has been used before: a block is free and zero (0), in use (1) or free and used (2), and on a span
//! whose granule has been used before (`dirty`) every block counts as used.  A block that nobody has had is
//! written to at its handing out, a zero a page, as far as it was asked for, where it is of a size class or where
//! its layout holds pointers and a collection has run (a page of zero that is read before it is written costs
//! two page faults, and a collector reads such a block); a large block of plain values is left as the system gave
//! it.  What a collection
//! finds empty goes to the free runs (joined with their neighbours, taken again by the best fit, by any class, a
//! run with used granules before a run of zero pages).  Of the used granules kept there, half of what nobody took
//! in the time of the last IDLE_CYCLES collections, and all that is more than twice of what the program is to take
//! until the next collection, is given back to the system (the pages: `madvise`, granule by granule; the addresses
//! stay), and so is as much as the program takes of zero pages while used granules lie free (free storage in
//! pieces that hold nothing of what is asked for).  A granule is zero pages again only where the system says that
//! it has taken it; where it does not (a page that foreign code has locked, a system that refuses the call) it
//! stays a used one.  Once there are worker threads, a thread gets blocks that nobody has had as the rest of a
//! span, into which nothing is written under the lock.  The contract towards everything above: every byte of a new
//! block, as far as it was asked for, is zero when it is handed out, whichever way its memory came
//! (tests/native/fresh_test.c).
//!
//! The domains (X172a, plan/x172_design.md section 4).  A block's memory comes from one of several domains, each
//! with its own lists of free blocks, its own account and allowance, and a source of granules: domain 0 is the heap
//! (everything above); domain 1 is `VEC` storage on the host, spans of its own whose granules come from the heap's
//! arenas and go back to them (its bytes count toward the heap's allowance); domains 2 and up are the shared memory
//! of a library of devices, whose arenas the library maps (`PaGcDomainOps`), registered by the layer
//! (`pa68_gc_domain_new`).  The span map is one for all of them: a span knows its domain, `lookup` is unchanged.
//! A library domain holds blocks whose layout holds no pointer, and the collector neither reads nor writes inside
//! them: no header is written, they are marked without being scanned, their free lists are kept here (not in the
//! blocks), and what is cleared or poisoned there is written by the library's `fill` (in shared memory the first
//! touch decides where a page lies, and the host must not decide it).  Where a library's fresh memory is not zero,
//! every granule it gives counts as used.  A library domain gives no granule back to the library; it gives a whole
//! arena back once nothing has lain on it through IDLE_CYCLES collections (never its first, never its newest), its
//! free runs are never joined across two arenas, a mapping the library refuses to take back is kept for the next
//! block of its own, and the blocks a collection frees there are listed for the layer (`pa68_gc_take_freed`) and put
//! to no other use until the layer has taken them or the next collection takes what it left.  A collection is due when any domain reaches its allowance (a
//! library domain's: the smaller of `growth` times its live bytes and half of what its devices' budgets leave beside
//! them, at least the smaller of MIN_THRESHOLD and a quarter of the budgets, at least a granule), when a library
//! domain maps anything beyond its first arena (its reserve: the next poll collects before the library is asked for
//! more), and when the layer asks (`pa68_gc_want`).  The contract holds in every domain (tests/native/domain_test.c).

//!
//! The threads (X229).  A thread allocates from the collector only where the runtime knows that it takes part in the
//! collections (it stops wherever the world is stopped, or it is the thread that collects): the thread that makes the
//! collector (the program's main thread: `pa_init`, which also starts the workers) and every thread that says so
//! (`pa68_gc_thread_known`: the pool's workers).  Any other thread is refused where it first takes a cache, where it
//! asks for a large block or for a block of another domain, with F-implementation (status 70): a collection would run
//! beside it.  On the path of one thread (no worker started) nothing is asked: a thread the runtime does not know is not
//! detected there (it takes no cache, so its end leaves nothing, and a test at every allocation costs: doc/native.md,
//! "The threads of the collector").  (A C
//! library's own thread can come here only by naming the collector's entries in foreign code: a callback it calls runs
//! on the program's main thread, spec/foreign_interface.md 4.5, D120.)  Where a thread becomes known it sets the value
//! of a key of the threads' library, whose destructor the C library runs in the first round where the thread ends
//! (behind its routine, at `pthread_exit`, at a cancellation; never for the main thread at `exit`).  It marks the thread
//! ended; where the thread registered a cache at a refill it takes the lock, waits behind a collection that runs
//! (`pa68_gc_begin` to `pa68_gc_end`, which say so under the lock), takes the cache off the registry and gives back what
//! it holds, the blocks of its lists to the class's free list and the rest of a range to its span, as a sweep does it,
//! and what was charged for them off the account.  So no collection reads or writes the cache of a thread that has
//! ended, and a thread that allocates after that (in a later destructor of its thread-local storage) is refused as
//! well.  The child of a fork has the forking thread alone: its registry keeps that thread's cache only.
//!
//! What is resident of the arenas (X240).  Under `PA68_GC=resident` the collector counts the pages of the heap's arenas
//! that the system has resident, one by one (`mincore`, from the page tables), and keeps the most it has seen: it looks
//! before it gives granules back (the only place where that count falls: no other pages of an arena go) and at the end
//! (`pa68_gc_report`, `pa68_gc_resident`); between two looks pages are only added.  Where it gives back with the world
//! stopped (a collection: the surplus beyond twice what the program is to take, half of what was idle) nothing is added
//! while it looks, so the most it saw is the most there was.  Where it gives back in the allocator (the owe rule: zero
//! pages taken while used granules lie free) the other threads go on handing out blocks from their caches while it
//! looks, and what they write between the look and the giving back is in neither: the most may be short there by what
//! they write in the time of a look (about 50 microseconds over 224 MiB of arenas).  It is not made exact there: that
//! would stop the threads in the allocator for a mode of tests, and the checks that read the count give back only at
//! collections where threads run (tests/tools/heapcost-check.py's program, tests/native/workers.c) or by the owe rule
//! with one thread (tests/native/resident.c).  The system's own count of a process's resident set (`getrusage`,
//! `wait4`) is kept per processor and read without what has not been carried over yet: with many threads, or one
//! thread that moves from processor to processor, it is short by megabytes, by how much depends on where they ran, so
//! it rises with the machine's load; and the high-water mark of /proc (VmHWM) is taken from that count where pages go,
//! so it is short as well once anything is given back (doc/native/heap.md "Where the heap's memory comes from").  The
//! count is exact: a page the system made resident on its own (a huge page around a touched one) is counted, and so is
//! a page that was read and never written (the system's page of zeros is mapped there).  The report also names the most
//! the collector found live at a collection: for a program whose blocks are of the classes and written whole the count
//! can never be below half of it (a block's bytes lie on resident pages while it lives, and a class rounds a block up
//! by less than twice), the floor heapcost-check applies (a large block of plain values may be left untouched: no floor).

use std::collections::{BTreeMap, BTreeSet};
use std::io::Write;
use std::ptr;
use std::cell::UnsafeCell;
use std::os::raw::c_void;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::Mutex;

/// (X267, D140) C's `errno` as the program's last call of a C function left it, over work of the runtime's own that may
/// change it: read where the value is made, written back where it goes (`KEEP_ERRNO` in rt/c/pa68par.c is the same for C).
pub struct KeptErrno(i32);
#[cfg(target_os = "linux")]
extern "C" { fn __errno_location() -> *mut i32; }
impl KeptErrno {
    #[cfg(target_os = "linux")]
    pub fn here() -> KeptErrno { KeptErrno(unsafe { *__errno_location() }) }
    #[cfg(not(target_os = "linux"))]
    pub fn here() -> KeptErrno { KeptErrno(0) }
}
impl Drop for KeptErrno {
    #[cfg(target_os = "linux")]
    fn drop(&mut self) { unsafe { *__errno_location() = self.0; } }
    #[cfg(not(target_os = "linux"))]
    fn drop(&mut self) {}
}

const SPAN_SHIFT: usize = 18;
const SPAN_SIZE: usize = 1 << SPAN_SHIFT;
const HEADER: usize = 16;
#[cfg(target_pointer_width = "64")]
const L2_BITS: usize = 16;
#[cfg(target_pointer_width = "64")]
const ADDRESS_BITS: usize = 48;   // the user address space of x86-64 and AArch64 Linux; a target constant
#[cfg(target_pointer_width = "64")]
const ADDRESS_END: usize = 1 << ADDRESS_BITS;
#[cfg(target_pointer_width = "32")]
const L2_BITS: usize = 13;   // (W1) WebAssembly: a 32-bit address space, two tables of the first level
#[cfg(target_pointer_width = "32")]
const ADDRESS_BITS: usize = 32;
#[cfg(target_pointer_width = "32")]
const ADDRESS_END: usize = usize::MAX;   // (no address lies beyond it: the last byte is not the collector's)
const PAGE: usize = 4096;
const L1_BITS: usize = ADDRESS_BITS - SPAN_SHIFT - L2_BITS;
const CLASSES: [usize; 22] = [16, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048, 3072, 4096, 6144, 8192, 12288, 16384, 24576, 32768];
const LARGE: usize = usize::MAX;
const MIN_THRESHOLD: usize = 16 << 20;
// A block of MAP_MIN bytes or more is mapped from the system directly (X14): its pages come zeroed and exist only once
// they are touched, by whoever writes them first (the participants of a long copy, the workers of a DPAR FOR), where
// the allocator's own zeroing was one thread writing every byte before the program did.  It starts at a multiple of
// HUGE and asks for huge pages, which the system gives where it is set up to.  The constants are Linux's.
const MAP_MIN: usize = 4 << 20;
const HUGE: usize = 2 << 20;
const PROT_READ: i32 = 1;
const PROT_WRITE: i32 = 2;
const MAP_PRIVATE: i32 = 2;
const MAP_ANONYMOUS: i32 = 0x20;
const MADV_DONTNEED: i32 = 4;
const MADV_HUGEPAGE: i32 = 14;
const MADV_NOHUGEPAGE: i32 = 15;
#[cfg(unix)]
extern "C" {
    fn mmap(addr: *mut u8, len: usize, prot: i32, flags: i32, fd: i32, offset: i64) -> *mut u8;
    fn munmap(addr: *mut u8, len: usize) -> i32;
    fn madvise(addr: *mut u8, len: usize, advice: i32) -> i32;
    fn mincore(addr: *mut u8, len: usize, vec: *mut u8) -> i32;
}
// (W1) WebAssembly: memory comes from memory.grow, fresh pages of zeros at the end of the linear memory, and none goes back
// (the C path never collects: doc/cabi.md).  The three calls in the system's form, so that the callers stay as they are:
// a mapping is a growth of the memory, an unmapping and an advice to give pages back are refused (the callers keep what
// they could not give back: `give`).  No mapping reaches into the last TOP bytes of the address space: a sum of an address
// and a length up to there (`tail + bytes` in `take_run`: a run beyond the arena's end) would be 2^32 or more, which is a
// small number in 32 bits, and a run that does not fit would be taken for one that does.  A mapping that would reach
// there is refused, as where the memory has its largest size.  (The C library's allocator may still take those pages:
// what the collector keeps beside its blocks lies there.)
#[cfg(target_os = "wasi")]
const TOP: usize = 16 << 20;
#[cfg(target_os = "wasi")]
const _: () = assert!(TOP >= MAP_MIN + HUGE);   // (the longest run of an arena, and what a mapping is rounded by)
#[cfg(target_os = "wasi")]
unsafe fn mmap(_addr: *mut u8, len: usize, _prot: i32, _flags: i32, _fd: i32, _offset: i64) -> *mut u8 {
    let pages = (len + 65535) / 65536;
    if core::arch::wasm32::memory_size(0) + pages > (usize::MAX - TOP) / 65536 + 1 { return usize::MAX as *mut u8; }
    let before = core::arch::wasm32::memory_grow(0, pages);
    if before == usize::MAX { usize::MAX as *mut u8 } else { (before * 65536) as *mut u8 }
}
#[cfg(target_os = "wasi")]
unsafe fn munmap(_addr: *mut u8, _len: usize) -> i32 { -1 }
#[cfg(target_os = "wasi")]
unsafe fn madvise(_addr: *mut u8, _len: usize, _advice: i32) -> i32 { -1 }
#[cfg(target_os = "wasi")]   // (X240's count of resident pages: a look the system refuses, and the report says so)
unsafe fn mincore(_addr: *mut u8, _len: usize, _vec: *mut u8) -> i32 { -1 }
/// `bytes` (a multiple of the page size) of zero pages at a multiple of HUGE, or None when the system refuses; with
/// `huge` the system is asked for huge pages there, without it for none.  A block of its own asks; an arena asks
/// for none, also where the system would give them unasked: what is resident of it is then what the program has
/// touched, where a huge page is resident whole at its first touch (128 workers that allocate a little each held
/// twelve times as much with huge pages in the arenas: doc/native/heap.md, "Where the heap's memory comes from"), and
/// a granule that is given back is given back, where a part of a huge page stays with the system's account
/// until the system splits the page, and may be made a huge page again behind the collector's back.
fn map_pages(bytes: usize, huge: bool) -> Option<usize> {
    let len = bytes + HUGE;
    let p = unsafe { mmap(ptr::null_mut(), len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0) } as usize;
    if p == usize::MAX { return None; }
    let base = (p + HUGE - 1) & !(HUGE - 1);
    let end = base + bytes;
    unsafe {
        if base > p { munmap(p as *mut u8, base - p); }
        if p + len > end { munmap(end as *mut u8, p + len - end); }
        madvise(base as *mut u8, bytes, if huge { MADV_HUGEPAGE } else { MADV_NOHUGEPAGE });   // (advice: nothing leans on its answer)
    }
    Some(base)
}
// The arenas: the first has ARENA_FIRST bytes, each later one twice the one before up to ARENA_LAST (addresses cost
// nothing; a mapping is a call of the system).  Where the system refuses one, a smaller one is asked for.  (A library
// domain's first arena is the size the layer gives: a simulated device of a few MiB gets arenas of a fraction of it.)
const ARENA_FIRST: usize = 32 << 20;
const ARENA_LAST: usize = 1 << 30;
// The states of a block (the bytes of `in_use`), and the marks of a free granule in the span map: null where it is
// zero pages (nobody has had it, or the system has taken it back), GRANULE_USED where it has been used, GRANULE_HELD
// where it has been used and the system did not take it when it was asked to (it is not asked again until the
// granule has been taken and given up once more).
const FREE_ZERO: u8 = 0;
const IN_USE: u8 = 1;
const FREE_USED: u8 = 2;
// (X172a) A block of a library domain that a collection freed and listed for the layer (`pa68_gc_take_freed`): it is
// neither in use nor free, and nothing is put on it, until its entry is taken (an entry that names a block taken again
// would make the layer throw a live block's contents away; one that names memory given back to the library would name
// memory that is no longer the domain's).  Its span stays, so its granules and its arena stay the domain's.  The entry is
// the layer's until the next collection; what the layer has not taken by then the collector takes itself, frees the
// blocks and sets the list's mark ("everything may have been freed": the layer forgets what it believes of the whole
// domain), so that a block's memory is held from the collection that frees it to the next one at the most, whatever
// the layer does (a layer that does not take its lists cannot exhaust a device).  Beyond FREED_MAX entries a freed
// block is not listed: it is free at once, and the mark is set.
const LISTED: u8 = 3;
const GRANULE_USED: usize = 1;
const GRANULE_HELD: usize = 2;
const POISON: u8 = 0xa5;
// Used granules are given back to the system when GIVE_MIN bytes of them are to go, not for less (a call of the
// system for a few of them costs more than keeping them).
const GIVE_MIN: usize = 4 << 20;
// What nobody took in the time of the last IDLE_CYCLES collections is idle (a program whose need goes up and down
// from one collection to the next takes again what one collection's time left untaken).
const IDLE_CYCLES: usize = 8;
const REFILL_BYTES: usize = 32 << 10;   // a cache refill takes about this many bytes of one class
// No block is larger than BLOCK_MAX bytes: the user address space of x86-64 Linux, which is also what a row can have
// at most (PA_ROW_MAX in rt/c/pa68rt.h: the makers of rows refuse before they ask here).  A larger size is refused
// before any arithmetic on it (X86): the rounding wrapped (a request of 2^64 - 8 bytes got a block of 16), and from
// 2^63 on there is no Layout, which ended the layer in a panic (status 134) where the failure belongs.
#[cfg(target_pointer_width = "64")]
const BLOCK_MAX: usize = 1 << 47;
#[cfg(target_pointer_width = "32")]
const BLOCK_MAX: usize = 1 << 31;   // (W1) PA_ROW_MAX of rt/c/pa68rt.h for a 32-bit address space
// (X172a) The domains: the heap, VEC storage on the host, and up to MAX_DOMAINS - 2 libraries.  The list of the
// blocks a collection frees in a library domain holds FREED_MAX at most; beyond, it says that everything may have
// been freed.
const MAX_DOMAINS: usize = 32;
const DOM_VEC_HOST: usize = 1;
const FREED_MAX: usize = 1 << 16;

/// The layout word of a block: raw bytes without pointers, conservative words, or a descriptor pointer.
pub const LAYOUT_RAW: usize = 1;
pub const LAYOUT_WORDS: usize = 2;

/// `pa_desc` of rt/c/pa68desc.h.
#[repr(C)]
pub struct PaDesc {
    kind: i32, size: i32, align: i32, n: i32, flags: i32, payload: i32,
    elem: *const PaDesc, deflexed: *const PaDesc, fields: *const *const PaDesc, offsets: *const i32, name: *const u8,
}
const K_REF: i32 = 6;
const K_PROC: i32 = 7;
const K_FUT: i32 = 8;
const K_ROW: i32 = 9;
const K_STRUCT: i32 = 10;
const K_UNION: i32 = 11;
const F_PLAIN: i32 = 16;

/// (X172a) How a library's shared memory is had: `pa_gc_domain_ops` of rt/c/pa68vec.h.  `map` yields `bytes` (a
/// multiple of SPAN_SIZE) at a multiple of SPAN_SIZE, or null when the library refuses; `unmap` gives such memory
/// back and yields 0 when it has; `fill` writes `n` bytes of `byte` without moving a page (the collector's clearing
/// and poison, which are the only writes it makes into a library domain).  The three are called while the collector
/// changes its tables, under the allocator's lock once there are worker threads, and during a collection: an entry
/// must not call the collector (no allocation, no request, no question), and the collector's entries for the layer
/// end the program with the reason where one does (`from_library`).
#[repr(C)]
#[derive(Clone, Copy)]
pub struct PaGcDomainOps {
    pub map: Option<unsafe extern "C" fn(ctx: *mut c_void, bytes: usize) -> *mut u8>,
    pub unmap: Option<unsafe extern "C" fn(ctx: *mut c_void, p: *mut u8, bytes: usize) -> i32>,
    pub fill: Option<unsafe extern "C" fn(ctx: *mut c_void, p: *mut u8, byte: i32, n: usize)>,
}

/// (X172a) The index of the block at `off` bytes from its span's base: by the span's reciprocal where it has one, a
/// multiplication and a shift where the division took some twenty cycles at every allocation and every marked word (the
/// cost hunt's #7).  Exact: only a span of a class has a reciprocal, and it is one granule, so off < 2^18; off * ceil
/// (2^32 / b) / 2^32 is off / b plus off * e / 2^32 (e = ceil (2^32 / b) - 2^32 / b, below 1), which stays below the
/// distance 1 / b from the fraction of off / b to the next integer for every class (for b up to 2^14 because off < 2^18,
/// above it because e is 1/3 or 0).  Checked for every class and offset: build/validation/x172/recip_proof.txt.
#[inline(always)]
fn index(s: &Span, off: usize) -> usize { if s.recip != 0 { ((off as u64 * s.recip) >> 32) as usize } else { off / s.block } }

struct Span {
    base: usize,     // the first byte of the span
    bytes: usize,    // its size: SPAN_SIZE, or pages for a large block
    block: usize,    // the block size, header included
    nblocks: usize,
    class: usize,    // index into CLASSES, or LARGE
    mapped: bool,    // a mapping of its own (a block of MAP_MIN bytes or more), not a run of an arena
    extent: usize,   // (X172a) of a library's mapping of its own: its bytes (what goes back to the library; a refused one kept for reuse may be larger than the block)
    dirty: u64,      // the granules of its run that have been used before (bit k: granule k): what lies on them is cleared at the handing out
    fresh: usize,    // the blocks from this index on have never been handed to anybody (a span of a class)
    recip: u64,      // (X172a) ceil (2^32 / block) for a span of a class (0 for a large block): `index`
    domain: u8,      // (X172a) the domain its blocks belong to
    in_use: Vec<u8>, // per block: FREE_ZERO, IN_USE, FREE_USED, LISTED
    marked: Vec<u8>,
}

#[derive(PartialEq, Clone, Copy)]
enum Mode { Normal, Off, Stress }

/// A thread's cache of free blocks per size class (R0.2): a list (the next pointer is the block's first word) of
/// blocks that have been used, and a range of addresses of blocks that nobody has had: the rest of a span, which
/// is this thread's until a collection (X97: nothing is written into those blocks before they are handed out, and
/// two threads do not touch pages of one span for the first time).  The range is charged to the heap's account
/// a refill's worth at a time, by the thread itself: `paid` is how far.  (Of the heap only: the other domains
/// allocate under the lock, X172a.)  (X229) `state` says whether the thread may allocate: THREAD_KNOWN where the runtime
/// knows that it takes part in the collections, THREAD_ENDED once its cache has been given back where it ended.
struct Cache { free: [usize; 22], next: [usize; 22], paid: [usize; 22], end: [usize; 22], registered: bool, state: u8 }
const THREAD_UNKNOWN: u8 = 0;
const THREAD_KNOWN: u8 = 1;
const THREAD_ENDED: u8 = 2;
thread_local! { static CACHE: UnsafeCell<Cache> = const { UnsafeCell::new(Cache { free: [0; 22], next: [0; 22], paid: [0; 22], end: [0; 22], registered: false, state: THREAD_UNKNOWN }) }; }   // (X172a: const, so that no lazy state is asked at every allocation; the cost hunt's #7)

/// (X172a) An arena of a library domain: given back whole once nothing has lain on it through IDLE_CYCLES
/// collections; one the library refused to take back is not asked again until something has lain on it.  `filled`:
/// the pattern was written into it before it was offered back (the mode that fills), so no granule of it is zero pages
/// any more (the audit holds the span map to that).
struct Arena { bytes: usize, free_for: usize, refused: bool, filled: bool }

/// (X172a) What raised a collection's request first since the last collection: for the report.
#[derive(Clone, Copy, PartialEq)]
enum Cause { None, Allowance(usize), Reserve(usize), Asked, Stress }

/// (X172a) A domain: the lists of its free blocks and its account, and the source of its granules (the free runs, the
/// arenas).  Domain 1 takes its granules from domain 0's source, so its source fields are not used.
struct Domain {
    // the lists
    free: [usize; 22],              // free list heads per class (block addresses; the next pointer is the block's first word): domains 0 and 1
    stacks: [Vec<usize>; 22],       // the free blocks per class of a library domain, kept here (nothing is written into its blocks), the lowest address on top
    tails: [Vec<*mut Span>; 22],    // per class the spans that have blocks nobody has had (the last one is carved first)
    allocated_since: usize,
    threshold: usize,
    bytes: usize,                   // in use: live at the last collection, and allocated since
    peak: usize,
    total: usize,
    // the source
    runs: BTreeMap<usize, (usize, usize)>,   // the free runs of granules: base -> (bytes, the bytes of its granules that are marked GRANULE_USED), no two of them adjacent (in one arena, for a library)
    sizes: BTreeSet<(usize, usize)>,   // the same runs as (bytes, base): the best fit
    givable: BTreeSet<(usize, usize)>,   // those of them that hold a granule marked GRANULE_USED: what is taken first, and what can be given back
    tail: usize,                    // the part of the newest arena that no run has been cut from yet
    tail_end: usize,
    arena_next: usize,              // the size of the next arena
    mapped: usize,                  // bytes of arenas mapped (of a library: and of blocks mapped by themselves)
    kept_used: usize,               // bytes of free granules that have been used and are kept (their pages exist)
    kept_low: usize,                // the least that kept_used has been since the last collection: what nobody took
    lows: [usize; IDLE_CYCLES],     // kept_low at the last collections, less what has been given back since
    given_back: usize,              // bytes of granules given back to the system, in all (of a library: of whole arenas)
    owed: usize,                    // bytes of zero pages taken while used granules were kept free, not yet answered by giving back
    // a library's
    library: bool,
    zero: bool,                     // its fresh memory is zero (else every granule it gives counts as used)
    ops: PaGcDomainOps,
    ctx: *mut c_void,
    budget: usize,                  // the bytes its devices' budgets allow (0: not known)
    first: usize,                   // the base of its first arena (never given back)
    arenas: BTreeMap<usize, Arena>,
    freed: Vec<(usize, usize)>,     // the blocks the collections freed (user address, usable bytes), for the layer
    freed_over: bool,               // more were freed than the list holds
    untaken: usize,                 // collections that found entries of the list not taken (the report)
    // (V9e) mappings of blocks of their own that are free: (bytes, base), and the collections each has lain so, and whether the
    // library has refused to take it back.  Taken again by the best fit for the next block mapped by itself (`fitting`)
    kept_maps: BTreeMap<(usize, usize), (usize, bool)>,
    kept_mapped: usize,             // their bytes (counted in `mapped` too)
    // the report
    by_allowance: usize, by_reserve: usize, refusals: usize, arenas_given: usize,
}

impl Domain {
    fn new(library: bool, zero: bool, ops: PaGcDomainOps, ctx: *mut c_void, first_arena: usize, budget: usize) -> Domain {
        Domain {
            free: [0; 22], stacks: Default::default(), tails: Default::default(), allocated_since: 0, threshold: MIN_THRESHOLD, bytes: 0, peak: 0, total: 0,
            runs: BTreeMap::new(), sizes: BTreeSet::new(), givable: BTreeSet::new(), tail: 0, tail_end: 0, arena_next: first_arena,
            mapped: 0, kept_used: 0, kept_low: 0, lows: [0; IDLE_CYCLES], given_back: 0, owed: 0,
            library, zero, ops, ctx, budget, first: 0, arenas: BTreeMap::new(), freed: Vec::new(), freed_over: false,
            untaken: 0, kept_maps: BTreeMap::new(), kept_mapped: 0,
            by_allowance: 0, by_reserve: 0, refusals: 0, arenas_given: 0,
        }
    }
    /// A library domain's allowance from its live bytes (section 4.7 of plan/x172_design.md): the smaller of `growth`
    /// times them and half of what the budgets leave beside them, at least the smaller of MIN_THRESHOLD and a quarter
    /// of the budgets, and never below a granule (a budget below a megabyte would otherwise call for a collection at
    /// every block); without a budget, D44's rule.
    fn library_threshold(&self, growth: usize) -> usize {
        let g = self.bytes.saturating_mul(growth);
        if self.budget == 0 { return std::cmp::max(g, MIN_THRESHOLD); }
        let room = self.budget.saturating_sub(self.bytes) / 2;
        let floor = std::cmp::max(std::cmp::min(MIN_THRESHOLD, self.budget / 4), SPAN_SIZE);
        std::cmp::max(std::cmp::min(g, room), floor)
    }
}

struct Gc {
    caches: Vec<*mut Cache>,        // every thread's cache, emptied by the sweep (the world is stopped then); (X229) taken off where its thread ends
    map: Vec<*mut *mut Span>,       // L1: 2^L1_BITS entries, each a table of 2^L2_BITS span pointers or null
    spans: Vec<Box<Span>>,
    heap: Domain,                   // domain 0
    others: Vec<Box<Domain>>,       // domains 1 and up (X172a): its capacity is MAX_DOMAINS - 1 and is never exceeded, so that a poll reads it without the lock
    poison: bool,                   // PA68_GC=poison: what a collection frees and what it gives back is filled, and its account of the free memory checked (a test mode)
    stack: Vec<usize>,              // user addresses of marked blocks still to scan
    roots: Vec<(usize, usize)>,     // registered conservative ranges
    // (V9a) ranges of blocks that the layer of devices keeps for a launch it no longer waits for: marked behind everything the
    // program holds, so that a block of a library that these alone hold is known (`kept`, sorted): no value of the program's
    kept_roots: Vec<(usize, usize)>, kept: Vec<usize>, keeping: bool,
    growth: usize,   // the allowance between collections, in live heaps (PA68_GC=growth=N)
    collections: usize,
    walked: usize,   // elements of marked blocks that the collections walked one by one (the report of PA68_GC=verbose)
    stack_words: usize,   // words of data stacks that the collections read (the same report)
    mode: Mode,
    verbose: bool,
    asked: bool,     // (X172a) a collection is asked for (a library domain's reserve, the layer): due until a collection ends
    cause: Cause,
    asked_n: usize,
    requested_n: usize,   // (X172a) collections that came by no allowance, reserve or request of the collector's (the watcher, a cancellation's poll, a driver)
    started: Option<std::time::Instant>,
    gc_time: std::time::Duration,
    sites: Option<std::collections::HashMap<usize, (usize, usize)>>,   // PA68_GC=sites: (bytes, blocks) per layout
    // (X229) the caches of threads that ended (under the lock): given back, of them behind a collection that ran, blocks
    // of lists and of ranges given back, bytes taken off the account
    ended: usize, ended_waiting: usize, listed_back: usize, ranged_back: usize, bytes_back: usize,
    // (X240) the heap's arenas (base, bytes), mapped under the lock; under PA68_GC=resident what the system had
    // resident of them at the most and at the last look, the looks, the looks the system refused, the looks' vector
    arenas: Vec<(usize, usize)>, resident: bool, resident_most: usize, resident_now: usize, looks: usize, looks_refused: usize, look_pages: Vec<u8>,
    live_most: usize,   // (X240) the most found live at a collection (the heap's and domain 1's bytes behind a sweep), for the report
}

/// (X172a) A value on a line of its own: 128 bytes (the processors fetch lines in pairs), so that nothing that another thread
/// writes lies beside it.  The flags and the pointer below are read at every poll or every allocation, and the lock is
/// written at every refill of every thread: side by side, every refill made every other thread's next read a miss (the
/// cost hunt of 2026-11-29: an allocating parallel loop 3 to 9 % more processor time at 16 workers, 4 to 17 % at 64).
#[repr(C, align(128))]
pub struct Line<T>(pub T);
impl<T> std::ops::Deref for Line<T> { type Target = T; #[inline(always)] fn deref(&self) -> &T { &self.0 } }

/// Set when a collection is due; compiled code polls it at its safepoints (a byte: `cmpb $0, pa_gc_pending`; the C text
/// reads it as `uint8_t`), on a line of its own.
#[no_mangle]
pub static mut pa_gc_pending: Line<u8> = Line(0);

static mut GC: Line<*mut Gc> = Line(ptr::null_mut());
static MULTI: Line<AtomicBool> = Line(AtomicBool::new(false));   // worker threads exist: allocation locks
static LOCK: Line<Mutex<()>> = Line(Mutex::new(()));
static NDOMS: Line<AtomicUsize> = Line(AtomicUsize::new(1));     // (X172a) the domains that exist: 0 alone until the first other is made
// (X172a) PA68_GC=sites is on.  Every allocation asks; a flag of its own, so that no allocation reads a field of the
// collector that may share a line with the account the threads add to at their refills (the base's layout had `sites`
// on the line of the total: a parallel loop of small rows was a seventh slower for it at 16 and 128 workers)
static SITES_ON: Line<AtomicBool> = Line(AtomicBool::new(false));
// (X229) A collection runs, from `pa68_gc_begin` to `pa68_gc_end` (written under the lock, read under it): a thread that
// ends waits behind it on ENDS (`cache_ends`), which the end of the collection wakes.  The key of the threads' library
// whose destructor gives a thread's cache back: made with the collector (`gc_make`), its value set where a thread
// becomes known (`thread_known`).
static COLLECTING: AtomicBool = AtomicBool::new(false);
static ENDS: std::sync::Condvar = std::sync::Condvar::new();
static mut CACHE_KEY: u32 = 0;
// (the review of X229, F3) The allocator's lock, held across a fork by the thread that forks (`fork_prepare`).
static mut FORK_GUARD: Option<std::sync::MutexGuard<'static, ()>> = None;
// (W1) WebAssembly: one thread; no thread ends but the program's, and nothing forks
#[cfg(target_os = "wasi")]
unsafe fn pthread_key_create(_key: *mut u32, _destructor: Option<unsafe extern "C" fn(*mut c_void)>) -> i32 { 0 }
#[cfg(target_os = "wasi")]
unsafe fn pthread_setspecific(_key: u32, _value: *const c_void) -> i32 { 0 }
#[cfg(target_os = "wasi")]
unsafe fn pthread_atfork(_prepare: Option<extern "C" fn()>, _parent: Option<extern "C" fn()>, _child: Option<extern "C" fn()>) -> i32 { 0 }
#[cfg(unix)]
extern "C" {
    fn pthread_key_create(key: *mut u32, destructor: Option<unsafe extern "C" fn(*mut c_void)>) -> i32;
    fn pthread_setspecific(key: u32, value: *const c_void) -> i32;
    fn pthread_atfork(prepare: Option<extern "C" fn()>, parent: Option<extern "C" fn()>, child: Option<extern "C" fn()>) -> i32;
}

/// (X229) Whether the calling thread may allocate: the runtime knows that it takes part in the collections, and its
/// cache has not been given back where it ended.  A byte of its thread-local.
#[inline(always)]
fn takes_part() -> bool { CACHE.with(|cell| unsafe { (*cell.get()).state == THREAD_KNOWN }) }
/// (X229) The calling thread takes part in the collections (a thread whose cache was given back stays refused).  The
/// key's value is set here, where the thread becomes known, not at its first refill (the review of X229, F2): the C
/// library runs the destructors in rounds (four at most), and a thread whose first refill came in the last round would
/// have registered a cache that no destructor sees.  So the destructor runs in the first round, whatever the thread does
/// before or after, and marks it ended.  (The collector exists: `gc_make` made the key.)
fn thread_known() {
    CACHE.with(|cell| unsafe {
        let c = &mut *cell.get();
        if c.state == THREAD_UNKNOWN {
            c.state = THREAD_KNOWN;
            if pthread_setspecific(CACHE_KEY, c as *mut Cache as *const c_void) != 0 { no_key(); }
        }
    })
}
/// (X229) A thread that does not take part in the collections asks for a block: the program ends (no lock of the
/// collector or the pool is taken: `pa68_sys_exit_now`, which waits for the lines alone).
#[cold]
#[inline(never)]
fn not_taking_part() -> ! {
    let ended = CACHE.with(|cell| unsafe { (*cell.get()).state == THREAD_ENDED });
    let text: &[u8] = if ended {
        b"pa68: error F-implementation: a thread allocated from the collector after its end (in a destructor of its thread-local storage, behind the one that gave its cache back): it takes part in no collection\n"
    } else {
        b"pa68: error F-implementation: a thread the runtime does not know allocated from the collector (foreign code that calls the collector on a thread of its own): it takes part in no collection, and one could run beside it\n"
    };
    crate::pa68_sys_exit_now(70, text.as_ptr(), text.len())
}
#[cold]
#[inline(never)]
fn no_key() -> ! {
    let text: &[u8] = b"pa68: error F-resource-exhaustion: the system gives the collector no key for the end of a thread\n";
    crate::pa68_sys_exit_now(71, text.as_ptr(), text.len())
}
/// (X229) The destructor of the key: the thread whose cache is `p` ends.  Under the lock, behind a collection that runs,
/// the cache is given back (`give_cache`).  The C library calls it behind the thread's routine, at `pthread_exit` and
/// at a cancellation, never for the main thread at `exit`.
unsafe extern "C" fn cache_ends(p: *mut c_void) {
    let cache = &mut *(p as *mut Cache);
    // (the review of X229, F2) a thread that took no cache gives nothing back: it is marked ended, without the lock and
    // without a wait behind a collection (nothing reads its cache: only this thread writes `registered`)
    if !cache.registered { cache.state = THREAD_ENDED; return; }
    let g = &mut *GC.0;   // (it exists: it made the key)
    let mut l = LOCK.lock().unwrap();
    let mut waited = false;
    while COLLECTING.load(Ordering::Relaxed) { waited = true; l = ENDS.wait(l).unwrap(); }
    g.give_cache(cache, waited);
    drop(l);
}
/// (the review of X229, F3) A fork.  Before it, the thread that forks takes the allocator's lock behind a collection that
/// runs, so that the child's tables are as no thread was changing them; behind it, the parent lets the lock go, and the
/// child, which has the forking thread alone, drops from its registry every cache but that thread's (their storage is
/// not touched: in the child it is a copy, or nothing) and lets the lock go.  (A thread that forks while it holds the
/// lock itself, inside a library's entry, would wait for ever: the library's entries must not call the collector, and
/// a fork from there is no less.)
extern "C" fn fork_prepare() {
    let mut l = LOCK.lock().unwrap();
    while COLLECTING.load(Ordering::Relaxed) { l = ENDS.wait(l).unwrap(); }
    unsafe { FORK_GUARD = Some(l); }
}
/// (X278) The guard is taken out while the lock is held, and goes behind that.  An assignment of None lets the lock go first and
/// writes then: another thread that forks had put its own guard there meanwhile, which was lost, and the lock stayed
/// held for good.
fn give_fork_guard() { let _held = unsafe { (*ptr::addr_of_mut!(FORK_GUARD)).take() }; }
extern "C" fn fork_parent() { give_fork_guard(); }
extern "C" fn fork_child() {
    unsafe {
        if !GC.0.is_null() {
            let me = CACHE.with(|cell| cell.get());
            (*GC.0).caches.retain(|&c| c == me);
        }
    }
    give_fork_guard();
}
/// (X229) A collection begins (true) or has ended (false): said under the lock, and the threads that wait behind it to
/// end are woken.
fn collecting(on: bool) {
    let _l = LOCK.lock().unwrap();
    COLLECTING.store(on, Ordering::Relaxed);
    if !on { ENDS.notify_all(); }
}

// (X172a) This thread is inside an entry of a library (`map`, `unmap`, `fill`).  Those entries run under the allocator's
// lock once there are worker threads (and amid a change of the collector's tables without them), so an entry that calls
// the collector would hang the program or corrupt the tables: the collector's entries for the layer refuse such a call
// loudly (`from_library`), and so does `pa68_gc_alloc` in a build with debugging assertions (its path is the heap's).
thread_local! { static IN_LIBRARY: std::cell::Cell<bool> = const { std::cell::Cell::new(false) }; }
/// (X172a) A call of a library's entry.
#[inline]
fn in_library<T>(f: impl FnOnce() -> T) -> T { IN_LIBRARY.with(|c| c.set(true)); let r = f(); IN_LIBRARY.with(|c| c.set(false)); r }
/// (X172a) An entry of the collector called from inside a library's entry: the program ends with the reason.
fn from_library(entry: &str) {
    if IN_LIBRARY.with(|c| c.get()) {
        let _ = writeln!(std::io::stderr(), "pa68: a library's entry (map, unmap or fill) called the collector ({}): the library's entries run under the collector's lock and must not call it", entry);
        crate::abort_at_fault();
    }
}

/// The collector, made at the first call.  (X172a) In place, with the making in a routine of its own: as one routine,
/// every allocation paid for the making's frame and six saved registers before it found the collector made (the
/// multi-threaded allocation 8.0 ns where 7.7 is had now).
#[inline(always)]
fn gc() -> &'static mut Gc {
    unsafe {
        if GC.0.is_null() { gc_make(); }
        &mut *GC.0
    }
}
#[cold]
#[inline(never)]
fn gc_make() {
    unsafe {
        if GC.0.is_null() {
            let mut mode = Mode::Normal;
            let mut verbose = false;
            let mut sites = false;   // PA68_GC=sites: bytes and blocks allocated per layout, reported at exit (the escape analysis's yardstick, X5)
            let mut growth = 2usize;   // measured 2026-11-07 on the compiler: half the collections for a fifth more memory
            let mut poison = option_env!("PA68_GC_POISON").is_some();   // a build that always fills what it frees and gives back (X97's judge)
            let mut resident = false;   // (X240) PA68_GC=resident: the arenas' resident pages counted, the most reported at exit
            if let Ok(v) = std::env::var("PA68_GC") {
                for w in v.split(',') {
                    let w = w.trim();
                    match w {
                        "off" => mode = Mode::Off, "stress" => mode = Mode::Stress, "verbose" => verbose = true, "sites" => sites = true,
                        "poison" => poison = true, "resident" => resident = true,
                        _ => if let Some(n) = w.strip_prefix("growth=") { if let Ok(g) = n.parse::<usize>() { if g >= 1 { growth = g; } } },
                    }
                }
            }
            let none = PaGcDomainOps { map: None, unmap: None, fill: None };
            GC.0 = Box::into_raw(Box::new(Gc {
                caches: Vec::new(), map: vec![ptr::null_mut(); 1 << L1_BITS], spans: Vec::new(),
                heap: Domain::new(false, true, none, ptr::null_mut(), ARENA_FIRST, 0), others: Vec::with_capacity(MAX_DOMAINS - 1),
                stack: Vec::new(), roots: Vec::new(), kept_roots: Vec::new(), kept: Vec::new(), keeping: false, poison,
                growth, collections: 0, walked: 0, stack_words: 0,
                mode, verbose, asked: false, cause: Cause::None, asked_n: 0, requested_n: 0, started: None, gc_time: std::time::Duration::ZERO,
                sites: if sites { SITES_ON.store(true, Ordering::Relaxed); Some(std::collections::HashMap::new()) } else { None },
                ended: 0, ended_waiting: 0, listed_back: 0, ranged_back: 0, bytes_back: 0,
                arenas: Vec::new(), resident, resident_most: 0, resident_now: 0, looks: 0, looks_refused: 0, look_pages: Vec::new(),
                live_most: 0,
            }));
            // (X229) the key of the threads' ends and the fork's handlers; the thread that makes the collector is the program's
            if pthread_key_create(ptr::addr_of_mut!(CACHE_KEY), Some(cache_ends)) != 0 { no_key(); }
            if pthread_atfork(Some(fork_prepare), Some(fork_parent), Some(fork_child)) != 0 { no_key(); }
            thread_known();
        }
    }
}

fn out_of_memory() -> ! { crate::refused() }

fn class_of(total: usize) -> usize {
    // the smallest class holding `total` bytes (header included); callers keep total <= 32768
    match CLASSES.iter().position(|&c| c >= total) { Some(i) => i, None => LARGE }
}

/// The source of a domain's granules: domain 1's are the heap's.
#[inline(always)]
fn source_of(d: usize) -> usize { if d == DOM_VEC_HOST { 0 } else { d } }
/// (X172a) The size asked for after `size` was refused: half of it in whole granules, not below `bytes` (a granule's
/// multiple).  Halved to a size that is no multiple of a granule, an arena left a part of a granule no block can have,
/// which the account of a library whose fresh memory is not zero counted otherwise than the marks, and the library's
/// next arena beside it lay off a granule (the review of X172a, F1).
fn halved(size: usize, bytes: usize) -> usize { let h = (size / 2) & !(SPAN_SIZE - 1); if h > bytes { h } else { bytes } }

impl Gc {
    #[inline(always)]
    fn dm(&mut self, d: usize) -> &mut Domain { if d == 0 { &mut self.heap } else { &mut self.others[d - 1] } }
    #[inline(always)]
    fn dr(&self, d: usize) -> &Domain { if d == 0 { &self.heap } else { &self.others[d - 1] } }
    fn ndoms(&self) -> usize { 1 + self.others.len() }

    fn slot(&mut self, addr: usize) -> &mut *mut Span {
        let l1 = addr >> (SPAN_SHIFT + L2_BITS);
        unsafe {
            if self.map[l1].is_null() {
                let t: Box<[*mut Span]> = vec![ptr::null_mut(); 1 << L2_BITS].into_boxed_slice();
                self.map[l1] = Box::into_raw(t) as *mut *mut Span;
            }
            &mut *self.map[l1].add((addr >> SPAN_SHIFT) & ((1 << L2_BITS) - 1))
        }
    }

    /// (V9e) The entry of the granule at an address as it stands: 0 zero pages that nobody has had, else a span or one of the marks.
    fn slot_ref(&self, addr: usize) -> usize {
        let l1 = addr >> (SPAN_SHIFT + L2_BITS);
        if l1 >= self.map.len() || self.map[l1].is_null() { return 0; }
        unsafe { *self.map[l1].add((addr >> SPAN_SHIFT) & ((1 << L2_BITS) - 1)) as usize }
    }

    /// The span an address lies in, or null (a free granule has no span: its entry is null or one of the marks).
    fn lookup(&self, addr: usize) -> *mut Span {
        let l1 = addr >> (SPAN_SHIFT + L2_BITS);
        if l1 >= self.map.len() || self.map[l1].is_null() { return ptr::null_mut(); }
        let p = unsafe { *self.map[l1].add((addr >> SPAN_SHIFT) & ((1 << L2_BITS) - 1)) };
        if p as usize <= GRANULE_HELD { ptr::null_mut() } else { p }
    }

    /// (X172a) Bytes written into a library domain's memory: by the library's `fill`, which moves no page.
    fn fill(&self, d: usize, p: usize, byte: u8, n: usize) {
        if n == 0 { return; }
        let dom = self.dr(d);
        match dom.ops.fill { Some(f) => in_library(|| unsafe { f(dom.ctx, p as *mut u8, byte as i32, n) }), None => unsafe { ptr::write_bytes(p as *mut u8, byte, n) } }
    }

    /// (X172a) Whether two addresses of a library source lie in one arena (its free runs are never joined across two).
    fn same_arena(&self, s: usize, a: usize, b: usize) -> bool {
        let dom = self.dr(s);
        if !dom.library { return true; }
        match dom.arenas.range(..=a).next_back() { Some((&base, ar)) => b >= base && b < base + ar.bytes && a < base + ar.bytes, None => false }
    }

    /// A run is among the free runs of source s; `used`: the bytes of its granules that are marked GRANULE_USED.
    fn add_run(&mut self, s: usize, base: usize, bytes: usize, used: usize) {
        let dom = self.dm(s);
        dom.runs.insert(base, (bytes, used)); dom.sizes.insert((bytes, base));
        if used > 0 { dom.givable.insert((bytes, base)); }
    }
    /// A run is no longer among the free runs of source s: the bytes of its granules that are marked GRANULE_USED.
    fn del_run(&mut self, s: usize, base: usize) -> usize {
        let dom = self.dm(s);
        let (bytes, used) = dom.runs.remove(&base).unwrap();
        dom.sizes.remove(&(bytes, base)); dom.givable.remove(&(bytes, base));
        used
    }
    /// A free run joins the free runs of source s, and the runs beside it (in one arena of a library); `used`: the
    /// bytes of its granules that are marked GRANULE_USED (all of them, or none).
    fn free_run(&mut self, s: usize, base: usize, bytes: usize, used: usize) {
        let (mut b, mut n, mut u) = (base, bytes, used);
        let before = self.dr(s).runs.range(..b).next_back().map(|(&pb, &(pn, _))| (pb, pn));
        if let Some((pb, pn)) = before {
            if pb + pn == b && self.same_arena(s, pb, b) { u += self.del_run(s, pb); b = pb; n += pn; }
        }
        let after = self.dr(s).runs.get(&(b + n)).map(|&(nn, _)| nn);
        if let Some(nn) = after {
            if self.same_arena(s, b, b + n) { u += self.del_run(s, b + n); n += nn; }
        }
        self.add_run(s, b, n, u);
    }

    /// (X172a) The free granules from `base` on (`bytes`) of a library source whose fresh memory is not zero are marked
    /// used: what is handed out of them is cleared.
    fn mark_used(&mut self, base: usize, bytes: usize) {
        let mut a = base;
        while a < base + bytes { *self.slot(a) = GRANULE_USED as *mut Span; a += SPAN_SIZE; }
    }

    /// (X172a) A new arena of a library source, or None where the library refuses `bytes` too.  `want` and `bytes` are
    /// multiples of a granule, and so is every size asked between them (`halved`).
    fn map_library(&mut self, s: usize, want: usize, bytes: usize) -> Option<(usize, usize)> {
        let mut size = want;
        loop {
            let (map, unmap, ctx) = { let d = self.dr(s); (d.ops.map, d.ops.unmap, d.ctx) };
            let p = match map { Some(f) => in_library(|| unsafe { f(ctx, size) }) as usize, None => 0 };
            if p != 0 && p % SPAN_SIZE != 0 {   // not where the span map can hold it: refused
                if let Some(u) = unmap { in_library(|| unsafe { u(ctx, p as *mut u8, size); }); }
            } else if p != 0 { return Some((p, size)); }
            self.dm(s).refusals += 1;
            if size == bytes { return None; }
            size = halved(size, bytes);
        }
    }

    /// A run of `bytes` (a multiple of SPAN_SIZE, MAP_MIN at the most) of an arena of source s, and which of its
    /// granules have been used before (bit k: granule k): the smallest free run that holds it among those with used
    /// granules (what is resident is taken first), else among all, else the next part of the newest arena, else of a
    /// new arena.  None only where a library refuses a new arena.  (Every granule of a library whose fresh memory is
    /// not zero counts as used.)
    fn take_run(&mut self, s: usize, bytes: usize) -> Option<(usize, u64)> {
        let fit = { let dom = self.dr(s); match dom.givable.range((bytes, 0)..).next() { Some(&r) => Some(r), None => dom.sizes.range((bytes, 0)..).next().cloned() } };
        let (library, zero) = { let dom = self.dr(s); (dom.library, dom.zero) };
        let all: u64 = if bytes >= 64 * SPAN_SIZE { u64::MAX } else { (1u64 << (bytes >> SPAN_SHIFT)) - 1 };
        if let Some((n, base)) = fit {
            let in_run = self.del_run(s, base);
            let (mut used, mut marked) = (0u64, 0);
            let mut a = base;
            while a < base + bytes {
                let sl = self.slot(a);
                if !(*sl).is_null() {
                    if *sl as usize == GRANULE_USED { marked += SPAN_SIZE; }
                    *sl = ptr::null_mut(); used |= 1 << ((a - base) >> SPAN_SHIFT);
                }
                a += SPAN_SIZE;
            }
            if n > bytes { self.add_run(s, base + bytes, n - bytes, in_run - marked); }
            self.kept_less(s, used.count_ones() as usize * SPAN_SIZE);
            if !library { self.owe(bytes - used.count_ones() as usize * SPAN_SIZE); }
            if library {
                if let Some(ar) = self.dm(s).arenas.range_mut(..=base).next_back() { ar.1.free_for = 0; ar.1.refused = false; }
            }
            return Some((base, used));   // (in a library whose fresh memory is not zero every free granule is marked used: they all are)
        }
        let (tail, tail_end) = { let dom = self.dr(s); (dom.tail, dom.tail_end) };
        if tail + bytes > tail_end {
            if tail < tail_end {
                let n = tail_end - tail;
                if zero { self.free_run(s, tail, n, 0); } else { self.mark_used(tail, n); self.dm(s).kept_used += n; self.free_run(s, tail, n, n); }
                self.dm(s).tail = tail_end;   // (the rest is a free run now: where a library refuses the next arena, nothing is cut from it twice)
            }
            let next = self.dr(s).arena_next;
            let mut size = if next > bytes { next } else { bytes };
            let base = if library {
                let mut new = self.map_library(s, size, bytes);
                if new.is_none() && self.give_maps(s, false, 0) > 0 { new = self.map_library(s, size, bytes); }   // (V9e)
                match new {
                    Some((b, got)) => { size = got; b }
                    None => return None,
                }
            } else {
                let b = loop {
                    match map_pages(size, false) {
                        Some(b) => break b,
                        None => { if size == bytes { out_of_memory(); } size = halved(size, bytes); }
                    }
                };
                self.arenas.push((b, size));   // (X240: what `look` counts; the heap's source is the only one that is no library)
                b
            };
            let reserve = {
                let dom = self.dm(s);
                let had = dom.mapped > 0;   // (X172a) the reserve: a mapping beyond the domain's first (an arena or a block of its own)
                dom.tail = base; dom.tail_end = base + size; dom.mapped += size;
                dom.arena_next = std::cmp::min(dom.arena_next * 2, ARENA_LAST);   // (from a first arena that is no power of two the doubling went beyond: F9)
                if library {
                    if dom.arenas.is_empty() { dom.first = base; }
                    dom.arenas.insert(base, Arena { bytes: size, free_for: 0, refused: false, filled: false });
                    had
                } else { false }
            };
            if reserve { self.request(Cause::Reserve(s)); }
        }
        let base = self.dr(s).tail;
        self.dm(s).tail += bytes;
        if !library { self.owe(bytes); }
        Some((base, if zero { 0 } else { all }))
    }

    /// (X172a) A collection is asked for: due until a collection ends (`pa68_gc_due` says so), the poll's flag raised.
    fn request(&mut self, cause: Cause) {
        if self.mode == Mode::Off { return; }
        self.asked = true;
        if self.cause == Cause::None { self.cause = cause; }
        unsafe { pa_gc_pending.0 = 1; }
    }

    /// `bytes` of granules that are zero pages (nobody has had them, or they were given back) have been taken.  If
    /// used granules are kept free at that time, they are not what the program asks for (no run of them holds it:
    /// free storage lies in pieces; or a run of zero pages fitted better): as many bytes of them go back to the
    /// system, GIVE_MIN at a time.  So what is resident does not grow by zero pages taken beside memory that is
    /// kept to be taken.  (The heap's source only.)
    fn owe(&mut self, bytes: usize) {
        if bytes == 0 || self.heap.kept_used == 0 { return; }
        self.heap.owed += bytes;
        if self.heap.owed >= GIVE_MIN {
            let owed = self.heap.owed;
            self.heap.owed = 0;
            self.give_back(owed);
        }
    }
    /// `bytes` of the used granules that were kept free by source s are kept no longer (taken, or given back): what
    /// nobody took since the last collection is no more than what is kept.
    fn kept_less(&mut self, s: usize, bytes: usize) {
        let dom = self.dm(s);
        dom.kept_used -= bytes;
        if dom.kept_used < dom.kept_low { dom.kept_low = dom.kept_used; }
    }

    /// `bytes` (rounded up to a granule) of the used granules that are kept free are given back to the system, as far
    /// as there are so many and the system takes them: from the largest runs and from their upper ends (a run is
    /// taken from its lower end), the granules that lie side by side by one call.  (The heap's source only.)
    fn give_back(&mut self, bytes: usize) {
        let mut left = bytes;
        let mut below = (usize::MAX, usize::MAX);
        while left > 0 {
            let (n, base) = match self.heap.givable.range(..below).next_back() { Some(&r) => r, None => break };
            below = (n, base);
            let mut end = base + n;   // what lies below `end` in the run has not been looked at
            while left > 0 && end > base {
                if *self.slot(end - SPAN_SIZE) as usize != GRANULE_USED { end -= SPAN_SIZE; continue; }
                let to = end;
                while end > base && to - end < left && *self.slot(end - SPAN_SIZE) as usize == GRANULE_USED { end -= SPAN_SIZE; }
                left = left.saturating_sub(self.give(end, to));
                self.heap.runs.get_mut(&base).unwrap().1 -= to - end;   // (taken by the system or not: they are not asked for again)
            }
            if self.heap.runs[&base].1 == 0 { self.heap.givable.remove(&(n, base)); }
        }
    }

    /// (X240) Under PA68_GC=resident: the pages of the heap's arenas that the system has resident now, counted one by
    /// one (`mincore`), and the most so far.  A look the system refuses counts nothing and is counted as refused (the
    /// report says so, and a check that reads the figure takes such a run for a failure).  Exact where no other thread
    /// hands out blocks meanwhile (one thread, or a collection); short by what they write during it otherwise (the
    /// module's head, "What is resident of the arenas").
    fn look(&mut self) {
        if !self.resident { return; }
        let mut bytes = 0usize;
        for k in 0..self.arenas.len() {
            let (base, n) = self.arenas[k];
            let pages = n / PAGE;
            if self.look_pages.len() < pages { self.look_pages.resize(pages, 0); }
            if unsafe { mincore(base as *mut u8, n, self.look_pages.as_mut_ptr()) } != 0 { self.looks_refused += 1; continue; }
            bytes += self.look_pages[..pages].iter().filter(|&&b| b & 1 != 0).count() * PAGE;
        }
        self.looks += 1;
        self.resident_now = bytes;
        if bytes > self.resident_most { self.resident_most = bytes; }
    }

    /// The used granules from `from` up to `to` (free, side by side) are given back: the pages go, the addresses
    /// stay.  A granule is zero pages again, and counts as such, only where the system says that it has taken it.
    /// Where it does not take all of them (it stops at the first page it does not take, one that foreign code has
    /// locked, and does not say which; or it refuses the call altogether, as a sandbox may), each granule is asked
    /// for by itself, and one that is not taken stays a used granule: it is cleared when it is handed out, and it
    /// is not asked for again while it lies free.  Yields the bytes taken.  (In the mode that fills what is freed
    /// the granules are filled first: what the system did not take and the collector took for taken would show.)
    fn give(&mut self, from: usize, to: usize) -> usize {
        self.look();   // (X240) before the count of resident pages falls
        if self.poison { unsafe { ptr::write_bytes(from as *mut u8, POISON, to - from); } }
        let whole = unsafe { madvise(from as *mut u8, to - from, MADV_DONTNEED) } == 0;
        let mut taken = 0;
        let mut a = from;
        while a < to {
            if whole || unsafe { madvise(a as *mut u8, SPAN_SIZE, MADV_DONTNEED) } == 0 {
                *self.slot(a) = ptr::null_mut();
                taken += SPAN_SIZE;
            } else { *self.slot(a) = GRANULE_HELD as *mut Span; }
            a += SPAN_SIZE;
        }
        self.kept_less(0, taken);
        self.heap.given_back += taken;
        taken
    }

    /// (X172a) The whole arenas of a library source that nothing has lain on through the last IDLE_CYCLES collections
    /// go back to the library (filled first in the mode that fills), never its first one and never the one its tail is
    /// cut from (whose rest is no free run, so it is never wholly one: the newest arena is where the next blocks go, and
    /// giving it back would have the library map one at the next allocation); one the library does not take back stays,
    /// and is not asked again until something has lain on it.  Where it was filled before it was offered, every granule
    /// of it is a used one from then on (the pattern lies in it: the granules that were zero pages are cleared at their
    /// handing out like the others; the review of X172a, F2).
    fn give_arenas(&mut self, s: usize) {
        let first = self.dr(s).first;
        let list: Vec<(usize, usize)> = self.dr(s).arenas.iter().map(|(&b, a)| (b, a.bytes)).collect();
        for (base, bytes) in list {
            if base == first { continue; }
            let whole = matches!(self.dr(s).runs.get(&base), Some(&(n, _)) if n == bytes);
            let (go, refused) = {
                let ar = self.dm(s).arenas.get_mut(&base).unwrap();
                if whole { ar.free_for += 1; } else { ar.free_for = 0; ar.refused = false; }
                (whole && ar.free_for >= IDLE_CYCLES, ar.refused)
            };
            if !go || refused { continue; }
            if self.poison { self.fill(s, base, POISON, bytes); self.dm(s).arenas.get_mut(&base).unwrap().filled = true; }
            let (unmap, ctx) = { let d = self.dr(s); (d.ops.unmap, d.ctx) };
            let ok = match unmap { Some(f) => in_library(|| unsafe { f(ctx, base as *mut u8, bytes) }) == 0, None => false };
            if ok {
                let used = self.del_run(s, base);
                self.kept_less(s, used);
                let mut a = base;
                while a < base + bytes { *self.slot(a) = ptr::null_mut(); a += SPAN_SIZE; }
                let d = self.dm(s);
                d.arenas.remove(&base); d.mapped -= bytes; d.given_back += bytes; d.arenas_given += 1;
            } else {
                {
                    let d = self.dm(s);
                    d.refusals += 1;
                    d.arenas.get_mut(&base).unwrap().refused = true;
                }
                if self.poison {   // the pattern lies in every granule of it now
                    let before = self.del_run(s, base);
                    self.mark_used(base, bytes);
                    self.dm(s).kept_used += bytes - before;
                    self.add_run(s, base, bytes, bytes);
                }
            }
        }
    }

    /// (The mode that fills what is freed.)  The collector's account of its free memory against the span map: a
    /// run's granules are free (null or a mark), the bytes of its used ones are what the map says, it is among the
    /// givable ones exactly if there are any (and nothing else is), it is found by its size (and nothing else
    /// is), no run begins where another ends (in one arena), no run of a library crosses an arena's end, and what is
    /// kept is what is marked.  An account that is wrong shows in no result of a program: memory that is never given
    /// back, zero pages taken where used ones lie free.  (X172a) And the marks against the contents: a granule marked
    /// zero pages is not cleared when a block is handed out there, so it must be zero.  The heap's is read (its first
    /// word: whatever writes a granule here writes it from its beginning, the pattern too); a library's is not read
    /// (the collector reads nothing of a library's memory), it must not lie in an arena the pattern was written into
    /// (review of X172a, F2: a refused arena's zero granules held the pattern and a new block got it).
    fn audit(&mut self, s: usize) {
        let runs: Vec<(usize, (usize, usize))> = self.dr(s).runs.iter().map(|(&b, &v)| (b, v)).collect();
        let library = self.dr(s).library;
        let (mut kept, mut last, mut with_used) = (0, 0, 0);
        for (base, (bytes, used)) in runs {
            let (mut marked, mut spans) = (0, 0);
            let mut a = base;
            let mut not_zero = 0;
            while a < base + bytes {
                match *self.slot(a) as usize {
                    0 => {
                        let written = if library { self.dr(s).arenas.range(..=a).next_back().map_or(false, |(_, ar)| ar.filled) }
                                      else { unsafe { *(a as *const u64) != 0 } };
                        if written && not_zero == 0 { not_zero = a; }
                    }
                    GRANULE_USED => { marked += SPAN_SIZE; kept += SPAN_SIZE; }, GRANULE_HELD => kept += SPAN_SIZE, _ => spans += 1 }
                a += SPAN_SIZE;
            }
            if not_zero != 0 { Self::broken(&format!("the granule at {:#x} (domain {}) is marked zero pages and {}", not_zero, s, if library { "the pattern was written into its arena" } else { "is not zero" })); }
            let joinable = base == last && (!library || self.same_arena(s, base - 1, base));
            let crosses = library && bytes > 0 && !self.same_arena(s, base, base + bytes - 1);
            let dom = self.dr(s);
            if spans != 0 || marked != used || dom.givable.contains(&(bytes, base)) != (used > 0) || !dom.sizes.contains(&(bytes, base)) || joinable || bytes == 0 || crosses {
                Self::broken(&format!("the free run of {} bytes at {:#x} (domain {}): {} bytes of used granules noted, {} marked, {} granules of spans{}", bytes, base, s, used, marked, spans, if crosses { ", across two arenas" } else { "" }));
            }
            last = base + bytes; with_used += (used > 0) as usize;
        }
        let dom = self.dr(s);
        if kept != dom.kept_used || dom.sizes.len() != dom.runs.len() || dom.givable.len() != with_used {
            Self::broken(&format!("{} bytes are kept by the account of domain {} and {} by the marks; {} runs, {} by size, {} givable", dom.kept_used, s, kept, dom.runs.len(), dom.sizes.len(), dom.givable.len()));
        }
    }
    fn broken(what: &str) -> ! {
        let _ = writeln!(std::io::stderr(), "pa68: the collector's account of its free memory is wrong: {}", what);
        crate::abort_at_fault();
    }

    /// A span of class c of domain d on a granule, or a large block's span: on a run of granules, or for MAP_MIN bytes
    /// and more on a mapping of its own.  Null only where a library refuses (X172a).  A library's block of its own takes a
    /// free mapping of the domain's where one fits (its contents are what its last owner left), and otherwise a new one, which
    /// is a mapping beyond the domain's first and raises the reserve as a new arena does (the review of X172a: F5, F6).  Where
    /// the library gives nothing new, the free mappings go back to it and it is asked once more.  (V9e: until then every such
    /// block was mapped and given back; a kernel's result of 8 MB on a card took 1.2 to 11 ms so, and takes 0.01 to 0.13 where
    /// the last one lay.)
    fn new_span(&mut self, d: usize, bytes: usize, block: usize, class: usize) -> *mut Span {
        let _errno = KeptErrno::here();   // (memory asked of the system between a call of a C function and c_errno)
        let s = source_of(d);
        let library = self.dr(s).library;
        let mapped = class == LARGE && bytes >= MAP_MIN;
        let mut extent = 0;
        let (base, dirty) = if mapped {
            if library {
                let len = (bytes + SPAN_SIZE - 1) & !(SPAN_SIZE - 1);
                let had = self.dr(s).mapped > 0;
                let mut kept = self.fitting(s, len, false);
                let mut new = if kept.is_none() { self.map_library(s, len, len) } else { None };
                if kept.is_none() && new.is_none() && self.give_maps(s, false, 0) > 0 { new = self.map_library(s, len, len); }
                if new.is_none() && kept.is_none() { kept = self.fitting(s, len, true); }
                match (kept, new) {
                    (Some((n, b)), _) => {
                        let dom = self.dm(s);
                        dom.kept_maps.remove(&(n, b)); dom.kept_mapped -= n;
                        extent = n;
                        (b, u64::MAX)
                    }
                    (None, Some((b, _))) => {
                        let zero = self.dr(s).zero; self.dm(s).mapped += len; extent = len;
                        if had { self.request(Cause::Reserve(s)); }
                        (b, if zero { 0 } else { u64::MAX })
                    }
                    (None, None) => return ptr::null_mut(),
                }
            } else {
                match map_pages(bytes, true) { Some(b) => (b, 0), None => out_of_memory() }
            }
        } else {
            match self.take_run(s, (bytes + SPAN_SIZE - 1) & !(SPAN_SIZE - 1)) { Some(r) => r, None => return ptr::null_mut() }
        };
        let nblocks = bytes / block;
        let recip = if class == LARGE { 0 } else { ((1u64 << 32) + block as u64 - 1) / block as u64 };
        let span = Box::new(Span { base, bytes, block, nblocks, class, mapped, extent, dirty, fresh: 0, recip, domain: d as u8, in_use: vec![FREE_ZERO; nblocks], marked: vec![0; nblocks] });
        let sp = &*span as *const Span as *mut Span;
        let mut a = base;
        while a < base + bytes { *self.slot(a) = sp; a += SPAN_SIZE; }
        self.spans.push(span);
        sp
    }

    /// (V9e) The free mapping of a library that a block of `len` bytes takes: the smallest that holds it, and none more than
    /// twice as long (`any`: also a longer one, where the library gives nothing new).
    fn fitting(&self, s: usize, len: usize, any: bool) -> Option<(usize, usize)> {
        self.dr(s).kept_maps.range((len, 0)..).next().map(|(&k, _)| k).filter(|&(n, _)| any || n / 2 <= len)
    }
    /// (V9e) Free mappings of a library go back to it: those that nobody has taken through IDLE_CYCLES collections (`aged`: a
    /// collection has ended), and then, the longest free first, what is kept beyond `most` bytes.  One that the library does
    /// not take back stays, and is not asked for again until a block has lain there (F5).  Yields the bytes given back.
    fn give_maps(&mut self, s: usize, aged: bool, most: usize) -> usize {
        let mut list: Vec<(usize, usize, usize)> = Vec::new();
        for (&(n, b), v) in self.dm(s).kept_maps.iter_mut() { if aged { v.0 += 1; } if !v.1 { list.push((v.0, n, b)); } }
        list.sort(); list.reverse();
        let mut given = 0;
        for (idle, n, b) in list {
            if idle < IDLE_CYCLES && self.dr(s).kept_mapped <= most { continue; }
            let (unmap, ctx) = { let d = self.dr(s); (d.ops.unmap, d.ctx) };
            let ok = match unmap { Some(f) => in_library(|| unsafe { f(ctx, b as *mut u8, n) }) == 0, None => false };
            let d = self.dm(s);
            if ok { d.kept_maps.remove(&(n, b)); d.kept_mapped -= n; d.mapped -= n; d.given_back += n; given += n; }
            else { d.refusals += 1; if let Some(v) = d.kept_maps.get_mut(&(n, b)) { v.1 = true; } }
        }
        given
    }

    /// An empty span goes: a mapping of its own back to the system ((V9e) a library's stays with the domain for the next such
    /// block: `give_maps`), a run of an arena to the free runs of its domain's source, as used.
    fn release_span(&mut self, k: usize) {
        let span = self.spans.swap_remove(k);
        let s = source_of(span.domain as usize);
        if span.mapped {
            let mut a = span.base;
            while a < span.base + span.bytes { *self.slot(a) = ptr::null_mut(); a += SPAN_SIZE; }
            if self.dr(s).library {
                let len = span.extent;
                if self.poison { self.fill(s, span.base, POISON, len); }
                let d = self.dm(s);
                d.kept_maps.insert((len, span.base), (0, false)); d.kept_mapped += len;
            } else {
                unsafe { munmap(span.base as *mut u8, span.bytes); }
            }
        } else {
            let run = (span.bytes + SPAN_SIZE - 1) & !(SPAN_SIZE - 1);
            let mut a = span.base;
            while a < span.base + run { *self.slot(a) = GRANULE_USED as *mut Span; a += SPAN_SIZE; }
            self.dm(s).kept_used += run;
            self.free_run(s, span.base, run, run);
        }
    }

    /// The span of class c of domain d that is carved next: the last of those that have blocks nobody has had, a new
    /// one where there is none (null where a library refuses).
    fn tail_span(&mut self, d: usize, c: usize) -> *mut Span {
        while let Some(&sp) = self.dm(d).tails[c].last() {
            if unsafe { (*sp).fresh < (*sp).nblocks } { return sp; }
            self.dm(d).tails[c].pop();
        }
        self.tail_made(d, c)
    }
    #[cold]
    #[inline(never)]
    fn tail_made(&mut self, d: usize, c: usize) -> *mut Span {   // (X267: apart, so that the way of every block stays short)
        let _errno = KeptErrno::here();   // (the span's memory, and the list's)
        let sp = self.new_span(d, SPAN_SIZE, CLASSES[c], c);
        if !sp.is_null() { self.dm(d).tails[c].push(sp); }
        sp
    }

    /// A block of class c of domain d: one that has been used, off the class's free list (a library's: off its stack),
    /// or the next block that nobody has had; 0 where a library refuses.
    #[inline(always)]
    fn take_free(&mut self, d: usize, c: usize) -> usize {
        if d >= 2 {
            if let Some(b) = self.dm(d).stacks[c].pop() { return b; }
        } else if self.dm(d).free[c] != 0 {
            let b = self.dm(d).free[c];
            self.dm(d).free[c] = unsafe { *(b as *const usize) };
            return b;
        }
        let sp = self.tail_span(d, c);
        if sp.is_null() { return 0; }
        let s = unsafe { &mut *sp };
        let b = s.base + s.fresh * s.block;
        s.fresh += 1;
        b
    }
    /// The account of domain d takes `bytes` (domain 1's are the heap's too: its own numbers say what of the heap's account
    /// is domain 1's, and its allowance is the heap's).  Once there are worker threads several
    /// of them pay at once (a thread pays for the blocks of its own range without the lock), so the heap's four
    /// numbers are added to atomically then.
    #[inline(always)]
    fn charge(&mut self, d: usize, bytes: usize) {
        if d >= 2 {   // (under the lock where there are threads)
            let mode = self.mode;
            let dom = self.dm(d);
            dom.bytes += bytes; dom.total += bytes; dom.allocated_since += bytes;
            if dom.bytes > dom.peak { dom.peak = dom.bytes; }
            let due = mode == Mode::Stress || (mode != Mode::Off && dom.allocated_since >= dom.threshold);
            if due {
                let cause = if mode == Mode::Stress { Cause::Stress } else { Cause::Allowance(d) };
                if self.cause == Cause::None { self.cause = cause; }
                unsafe { pa_gc_pending.0 = 1; }
            }
            return;
        }
        if d == DOM_VEC_HOST { let v = &mut self.others[0]; v.total += bytes; v.bytes += bytes; v.allocated_since += bytes; if v.bytes > v.peak { v.peak = v.bytes; } }   // (under the lock: domain 1 has no caches)
        let (heap, since);
        if MULTI.load(Ordering::Relaxed) {
            unsafe {
                heap = AtomicUsize::from_ptr(&mut self.heap.bytes).fetch_add(bytes, Ordering::Relaxed) + bytes;
                since = AtomicUsize::from_ptr(&mut self.heap.allocated_since).fetch_add(bytes, Ordering::Relaxed) + bytes;
                AtomicUsize::from_ptr(&mut self.heap.total).fetch_add(bytes, Ordering::Relaxed);
                AtomicUsize::from_ptr(&mut self.heap.peak).fetch_max(heap, Ordering::Relaxed);
            }
        } else {
            self.heap.bytes += bytes; self.heap.total += bytes; self.heap.allocated_since += bytes;
            heap = self.heap.bytes; since = self.heap.allocated_since;
            if heap > self.heap.peak { self.heap.peak = heap; }
        }
        if self.mode == Mode::Stress || (self.mode != Mode::Off && since >= self.heap.threshold) { unsafe { pa_gc_pending.0 = 1; } }
    }
    /// A thread's cache of class c has no block left, of its list or of its range (under the lock, R0.2).  It gets
    /// blocks that have been used: about REFILL_BYTES, the first part of the class's free list, cut off as it is
    /// linked; or, where there are none, a range of blocks that nobody has had, the whole rest of a span, into
    /// which nothing is written, and pays for the first of it.
    fn refill(&mut self, cache: &mut Cache, c: usize) {
        if !cache.registered { self.register(cache); }
        if self.heap.free[c] != 0 {
            let want = std::cmp::max(4, REFILL_BYTES / CLASSES[c]);
            let head = self.heap.free[c];
            let (mut last, mut got) = (head, 1);
            unsafe {
                while got < want && *(last as *const usize) != 0 { last = *(last as *const usize); got += 1; }
                self.heap.free[c] = *(last as *const usize);
                *(last as *mut usize) = 0;
            }
            cache.free[c] = head;
            self.charge(0, got * CLASSES[c]);
            return;
        }
        let s = unsafe { &mut *self.tail_span(0, c) };
        cache.next[c] = s.base + s.fresh * s.block;
        cache.paid[c] = cache.next[c];
        cache.end[c] = s.base + s.nblocks * s.block;
        s.fresh = s.nblocks;
        self.heap.tails[c].pop();
        self.pay(cache, c);
    }
    /// (X229) The calling thread's cache becomes the collector's (at its first refill, under the lock): the thread must
    /// take part in the collections (the key's value, which gives the cache back where the thread ends, was set where it
    /// became known).
    #[cold]
    #[inline(never)]
    fn register(&mut self, cache: &mut Cache) {
        if cache.state != THREAD_KNOWN { not_taking_part(); }
        self.caches.push(cache as *mut Cache);
        cache.registered = true;
    }
    /// (X229) The cache of a thread that ends goes back (under the lock, while no collection runs): it is taken off the
    /// registry; the blocks of its lists go onto the class's free list, the rest of a range to its span, which is carved
    /// next (as a sweep gives it back: nothing is written into those blocks); what was charged for them comes off the
    /// heap's account (the other threads add to it without the lock).  A collection since the cache's last refill would
    /// have emptied it: what it holds was charged since the last collection, so the account holds it.
    fn give_cache(&mut self, cache: &mut Cache, waited: bool) {
        let me = cache as *mut Cache;
        if let Some(k) = self.caches.iter().position(|&c| c == me) { self.caches.swap_remove(k); }
        let (mut listed, mut ranged, mut bytes) = (0usize, 0usize, 0usize);
        for c in 0..22 {
            let head = cache.free[c];
            if head != 0 {
                let (mut last, mut n) = (head, 1);
                unsafe {
                    while *(last as *const usize) != 0 { last = *(last as *const usize); n += 1; }
                    *(last as *mut usize) = self.heap.free[c];
                }
                self.heap.free[c] = head;
                listed += n; bytes += n * CLASSES[c];
            }
            if cache.next[c] < cache.end[c] {
                let sp = self.lookup(cache.next[c]);
                let s = unsafe { &mut *sp };
                s.fresh = (cache.next[c] - s.base) / s.block;
                self.heap.tails[c].push(sp);
                ranged += (cache.end[c] - cache.next[c]) / CLASSES[c];
                bytes += cache.paid[c] - cache.next[c];
            }
        }
        cache.free = [0; 22]; cache.next = [0; 22]; cache.paid = [0; 22]; cache.end = [0; 22];
        cache.registered = false; cache.state = THREAD_ENDED;
        if bytes > 0 {
            unsafe {
                AtomicUsize::from_ptr(&mut self.heap.bytes).fetch_sub(bytes, Ordering::Relaxed);
                AtomicUsize::from_ptr(&mut self.heap.allocated_since).fetch_sub(bytes, Ordering::Relaxed);
            }
        }
        self.ended += 1; self.ended_waiting += waited as usize; self.listed_back += listed; self.ranged_back += ranged; self.bytes_back += bytes;
    }
    /// A thread pays for the next blocks of its range, about REFILL_BYTES of them (no lock: the range is its own).
    fn pay(&mut self, cache: &mut Cache, c: usize) {
        let want = std::cmp::max(4, REFILL_BYTES / CLASSES[c]);
        let pay = std::cmp::min(want * CLASSES[c], cache.end[c] - cache.paid[c]);
        cache.paid[c] += pay;
        self.charge(0, pay);
    }
    /// A free block becomes an in-use block with its header, every byte asked for zero: cleared here where the block
    /// or the granule under it has been used before, zero from the system otherwise (no lock needed: the span
    /// exists, and only this thread touches this block).  A page of zero from the system that is read before it is
    /// written costs two faults where it costs one when it is written first, and in a program of several threads
    /// the second fault interrupts the others; so the pages of a block that nobody has had are written to here (a
    /// zero each), as far as the block was asked for, where the block is of a size class (a small block is used as
    /// asked for) or where its layout holds pointers and a collection has run (the collector reads every word of
    /// such a block at the next collection, whatever the program does; a program that never collects, as one
    /// compiled through C, has no such reader).  A large block of plain values is left as the system gave it: of
    /// a row of a megabyte of which two elements are used two pages exist.  (A block of a library domain goes its own
    /// way: `hand_out_shared`, which `alloc` calls for such a domain, so that the heap's path is as it was.  Always in
    /// place: as a call of its own, a block cost half a nanosecond more, 7.3 ns became 7.9, X172a's table.)
    #[inline(always)]
    fn hand_out(&mut self, block: usize, size: usize, layout: usize, count: usize) -> *mut u8 {
        let sp = self.lookup(block);
        let s = unsafe { &mut *sp };
        let i = index(s, block - s.base);
        let state = s.in_use[i];
        s.in_use[i] = IN_USE;
        unsafe {
            if s.class == LARGE { if s.dirty != 0 || layout != LAYOUT_RAW { Self::large_ready(s.dirty, !s.mapped && self.collections != 0, block, size, layout); } }
            else if s.dirty != 0 || state == FREE_USED { Self::clear((block + HEADER) as *mut u8, size); }
            else { Self::touch(block, size); }
            *(block as *mut usize) = layout;
            *((block + 8) as *mut usize) = if layout == LAYOUT_RAW || layout == LAYOUT_WORDS { size } else { count };
        }
        (block + HEADER) as *mut u8
    }
    /// (X172a) A block of a library domain is handed out: no header is written (nobody reads it: the block holds no
    /// pointer and is never scanned), nothing is touched (in shared memory the first touch decides where a page lies),
    /// and what was used before, or is not zero from the library, is cleared by the library's `fill`.
    #[cold]
    #[inline(never)]
    fn hand_out_shared(&mut self, block: usize, size: usize) -> *mut u8 {
        let sp = self.lookup(block);
        let s = unsafe { &mut *sp };
        let i = index(s, block - s.base);
        let state = s.in_use[i];
        s.in_use[i] = IN_USE;
        if s.dirty != 0 || state == FREE_USED { self.fill(s.domain as usize, block + HEADER, 0, size); }
        (block + HEADER) as *mut u8
    }
    /// (V9e) A block of domain d (`VEC` storage: 1 and up) handed out as it lies: not cleared and not touched, for a caller who
    /// writes every element before anyone reads one, or lets the block go (`pa68_gc_alloc_lying`); and whether anything of
    /// it has been used before.  Its granules are used ones when it is freed, as every block's, so that who asks for
    /// cleared storage next has it cleared.  Under PA68_GC=poison it is filled with the pattern, used or not: an element
    /// that nobody wrote shows.  In a library's shared memory the clearing is worse than its time: the host writes it, so
    /// the pages of a block that lay on the device come home for it.
    #[cold]
    #[inline(never)]
    fn alloc_lying(&mut self, d: usize, size: usize, layout: usize, count: usize) -> (*mut u8, bool) {
        let size = if size == 0 { 16 } else { (size + 15) & !15 };
        let (block, charged) = self.pick(d, size + HEADER);
        if block == 0 { return (ptr::null_mut(), false); }
        let sp = self.lookup(block);
        let s = unsafe { &mut *sp };
        let i = index(s, block - s.base);
        let used = s.dirty != 0 || s.in_use[i] == FREE_USED;
        s.in_use[i] = IN_USE;
        if d < 2 {
            unsafe {
                *(block as *mut usize) = layout;
                *((block + 8) as *mut usize) = if layout == LAYOUT_RAW || layout == LAYOUT_WORDS { size } else { count };
            }
        }
        if self.poison { self.fill(d, block + HEADER, POISON, size); }
        self.charge(d, charged);
        ((block + HEADER) as *mut u8, used)
    }
    /// (V9e) Where the next block of `size` bytes of library domain d would lie, and whether anything of it has been used
    /// before; 0 where it would take new memory of the library (which nobody has used).  Nothing is taken: beside other
    /// threads the answer may be old when the block is asked for.
    fn next_lying(&self, d: usize, size: usize) -> (usize, bool) {
        let total = (if size == 0 { 16 } else { (size + 15) & !15 }) + HEADER;
        let dom = self.dr(d);
        let run = if total <= CLASSES[CLASSES.len() - 1] {
            let c = class_of(total);
            if let Some(&b) = dom.stacks[c].last() { return (b + HEADER, true); }
            if let Some(&sp) = dom.tails[c].iter().rev().find(|&&sp| unsafe { (*sp).fresh < (*sp).nblocks }) {
                let s = unsafe { &*sp };
                return (s.base + s.fresh * s.block + HEADER, s.dirty != 0);
            }
            SPAN_SIZE
        } else {
            let run = (total + SPAN_SIZE - 1) & !(SPAN_SIZE - 1);
            if (total + PAGE - 1) & !(PAGE - 1) >= MAP_MIN {   // a mapping of its own
                return match self.fitting(d, run, false) { Some((_, b)) => (b + HEADER, true), None => (0, false) };
            }
            run
        };
        let fit = match dom.givable.range((run, 0)..).next() { Some(&r) => Some(r), None => dom.sizes.range((run, 0)..).next().cloned() };   // (as take_run)
        if let Some((_, base)) = fit {
            let mut a = base;
            while a < base + run { if self.slot_ref(a) != 0 { return (base + HEADER, true); } a += SPAN_SIZE; }
            return (base + HEADER, false);
        }
        if dom.tail + run <= dom.tail_end { (dom.tail + HEADER, !dom.zero) } else { (0, false) }
    }
    /// `size` bytes (a multiple of 16) are cleared: a few words in place, more by the C library's routine (a call
    /// of it costs more than 64 bytes take; written into this routine's caller in place it is slower from a few
    /// hundred bytes on).
    #[inline]
    unsafe fn clear(p: *mut u8, size: usize) {
        if size <= 64 {
            let (mut q, end) = (p as *mut u64, p.add(size) as *mut u64);
            while q < end { ptr::write_volatile(q, 0); ptr::write_volatile(q.add(1), 0); q = q.add(2); }
        } else { Self::clear_many(p, size); }
    }
    #[inline(never)]
    unsafe fn clear_many(p: *mut u8, size: usize) { ptr::write_bytes(p, 0, size); }
    /// The pages of a block behind the first (which the header is written to), as far as the block was asked for,
    /// are written to: a zero each, which is what they hold.
    #[inline]
    unsafe fn touch(block: usize, size: usize) {
        let end = block + HEADER + size;
        let mut p = (block + PAGE) & !(PAGE - 1);
        while p < end { ptr::write_volatile(p as *mut u8, 0); p += PAGE; }
    }
    /// Whether the collector reads a block of this layout word for word when it marks it.
    fn holds_pointers(layout: usize) -> bool { layout == LAYOUT_WORDS || (layout != LAYOUT_RAW && !Self::pointer_free(layout as *const PaDesc)) }
    /// A large block before it is handed out: cleared where it lies on used granules; touched where a collector
    /// reads (`read`: a collection has run, and the block is not mapped by itself: the pages of such a block are
    /// the system's huge ones, as before X97) and the layout says that it will read this block.
    #[cold]
    #[inline(never)]
    unsafe fn large_ready(dirty: u64, read: bool, block: usize, size: usize, layout: usize) {
        if dirty != 0 { Self::clear_used_granules(dirty, block, size); }
        if read && Self::holds_pointers(layout) { Self::touch(block, size); }
    }
    /// A large block: the part of what was asked for that lies on granules that have been used (bit k of `dirty`:
    /// granule k of the block's run) is cleared.
    fn clear_used_granules(dirty: u64, block: usize, size: usize) {
        let (from, to) = (block + HEADER, block + HEADER + size);
        let mut k = 0;
        while block + (k << SPAN_SHIFT) < to {
            if dirty >> k & 1 != 0 {
                let (a, b) = (std::cmp::max(from, block + (k << SPAN_SHIFT)), std::cmp::min(to, block + ((k + 1) << SPAN_SHIFT)));
                unsafe { ptr::write_bytes(a as *mut u8, 0, b - a); }
            }
            k += 1;
        }
    }
    /// A free block of domain d for `total` bytes, its header's among them, and what the account is charged: 0 only where a
    /// library refuses.
    #[inline(always)]
    fn pick(&mut self, d: usize, total: usize) -> (usize, usize) {
        if total <= CLASSES[CLASSES.len() - 1] {
            let c = class_of(total);
            (self.take_free(d, c), CLASSES[c])
        } else {
            // a span of its own, page granular; it starts at a span boundary and owns every span slot it touches
            let bytes = (total + PAGE - 1) & !(PAGE - 1);
            let sp = self.new_span(d, bytes, bytes, LARGE);
            (if sp.is_null() { 0 } else { unsafe { (*sp).base } }, bytes)
        }
    }
    /// A block of domain d (the heap's single-threaded path, and every other domain's under the lock); null only where
    /// a library refuses.  (Always in place: d is a constant at the heap's call, and its tests fold away there.)
    #[inline(always)]
    fn alloc(&mut self, d: usize, size: usize, layout: usize, count: usize) -> *mut u8 {
        let size = if size == 0 { 16 } else { (size + 15) & !15 };
        let (block, charged) = self.pick(d, size + HEADER);
        if block == 0 { return ptr::null_mut(); }
        let p = if d >= 2 { self.hand_out_shared(block, size) } else { self.hand_out(block, size, layout, count) };
        self.charge(d, charged);
        p
    }
    /// The multi-threaded allocation (R0.2): small blocks from the thread's cache, refilled under the lock; large ones
    /// under it, their clearing and touching too.  (Made ready outside the lock, a program of tasks that make rows
    /// was 1.6 to 2.3 times as fast and, at 128 workers, three times as large: its workers then have their rows
    /// at once, 85 to 98 MiB alive at a collection where the lock lets 17 to 24 be, and the allowance until the
    /// next collection goes by what is alive.  doc/native/heap.md, "Where the heap's memory comes from".)
    fn alloc_cached(&mut self, size: usize, layout: usize, count: usize) -> *mut u8 {
        let size = if size == 0 { 16 } else { (size + 15) & !15 };
        let total = size + HEADER;
        if total <= CLASSES[CLASSES.len() - 1] {
            let c = class_of(total);
            CACHE.with(|cell| {
                let cache = unsafe { &mut *cell.get() };
                if cache.free[c] == 0 && cache.next[c] == cache.paid[c] {
                    if cache.paid[c] < cache.end[c] { self.pay(cache, c); } else {
                        let _errno = KeptErrno::here();   // (a lock another thread holds is waited for by a call of the system)
                        let _g = LOCK.lock().unwrap(); self.refill(cache, c);
                    }
                }
                let b = if cache.free[c] != 0 {
                    let b = cache.free[c];
                    cache.free[c] = unsafe { *(b as *const usize) };
                    b
                } else {
                    let b = cache.next[c];
                    cache.next[c] += CLASSES[c];
                    b
                };
                self.hand_out(b, size, layout, count)
            })
        } else {
            if !takes_part() { not_taking_part(); }   // (X229)
            let _errno = KeptErrno::here();
            let _g = LOCK.lock().unwrap();
            self.alloc(0, size, layout, count)
        }
    }

    /// Marks the block an address points into, if any, and queues it for scanning (a block of a library domain is
    /// marked and not queued: it holds no pointer, and nothing of it is read, X172a).
    fn mark_ptr(&mut self, addr: usize) {
        if addr < SPAN_SIZE || addr >= ADDRESS_END { return; }
        let sp = self.lookup(addr);
        if sp.is_null() { return; }
        let s = unsafe { &mut *sp };
        let i = index(s, addr - s.base);
        if i >= s.nblocks || s.in_use[i] != IN_USE || s.marked[i] != 0 { return; }
        s.marked[i] = 1;
        if s.domain >= 2 { if self.keeping { self.kept.push(s.base + i * s.block + HEADER); } return; }
        self.stack.push(s.base + i * s.block + HEADER);
    }

    fn mark_words(&mut self, p: usize, n: usize) {
        let mut a = (p + 7) & !7;
        while a + 8 <= p + n { self.mark_ptr(unsafe { *(a as *const usize) }); a += 8; }
    }

    fn mark_value(&mut self, p: usize, d: *const PaDesc) {
        if d.is_null() { return; }
        let d = unsafe { &*d };
        match d.kind {
            K_REF | K_ROW | K_FUT => self.mark_ptr(unsafe { *(p as *const usize) }),
            // a routine value: code, environment, scope. The environment of a pure routine is a frame on the heap (its
            // frozen values, X35); that of any other routine is a frame on a stack or a global, which is no block here
            K_PROC => self.mark_ptr(unsafe { *((p + 8) as *const usize) }),
            K_STRUCT => {
                for i in 0..d.n as usize {
                    unsafe { self.mark_value(p + *d.offsets.add(i) as usize, *d.fields.add(i)); }
                }
            }
            K_UNION => {
                let tag = unsafe { *(p as *const i32) };
                if tag >= 1 && tag <= d.n { unsafe { self.mark_value(p + d.payload as usize, *d.fields.add(tag as usize - 1)); } }
            }
            _ => {}
        }
    }

    /// Whether no value of the descriptor's mode holds a pointer the collector follows: a plain value, or a structure or
    /// a union of such (a mode contains itself only through a name, a row or a routine, so this ends).  The emitter says
    /// it of a mode in the descriptor (X264): a mode that names another twice, and so on n times, was walked 2^n times,
    /// at every allocation of a row of its values.  A part that is plain answers at once now, any other ends the walk.
    fn pointer_free(d: *const PaDesc) -> bool {
        if d.is_null() { return true; }
        let d = unsafe { &*d };
        if d.flags & F_PLAIN != 0 { return true; }
        match d.kind {
            K_REF | K_ROW | K_FUT | K_PROC => false,
            K_STRUCT | K_UNION => (0..d.n as usize).all(|i| Self::pointer_free(unsafe { *d.fields.add(i) })),
            _ => true,
        }
    }

    fn drain(&mut self) {
        while let Some(user) = self.stack.pop() {
            let layout = unsafe { *((user - HEADER) as *const usize) };
            let w1 = unsafe { *((user - 8) as *const usize) };
            if layout == LAYOUT_RAW {
            } else if layout == LAYOUT_WORDS {
                self.mark_words(user, w1);
            } else {
                let d = layout as *const PaDesc;
                // (X80) a block of elements that hold no pointer is passed over whole: a row of eight million reals was
                // eight million calls that found nothing, 12 ms at every collection
                if Self::pointer_free(d) { continue; }
                let size = unsafe { (*d).size } as usize;
                self.walked += w1;
                for k in 0..w1 { self.mark_value(user + k * size, d); }
            }
        }
    }

    fn sweep(&mut self) {
        let nd = self.ndoms();
        for d in 0..nd { let dom = self.dm(d); dom.free = [0; 22]; for c in 0..22 { dom.stacks[c].clear(); dom.tails[c].clear(); } }
        // (X172a) the entries of the last collection's lists that the layer has not taken: the collector takes them, the
        // blocks are free from now on (found below as such), and the mark says that the layer missed some (LISTED)
        for d in 2..nd {
            if self.dr(d).freed.is_empty() { continue; }
            let entries = std::mem::take(&mut self.dm(d).freed);
            for &(user, _) in entries.iter() {
                let sp = self.lookup(user - HEADER);
                if sp.is_null() { continue; }
                let s = unsafe { &mut *sp };
                let i = (user - HEADER - s.base) / s.block;
                if s.in_use[i] == LISTED { s.in_use[i] = FREE_USED; }
            }
            let dom = self.dm(d);
            dom.freed = entries; dom.freed.clear();   // (the vector's room is kept)
            dom.freed_over = true; dom.untaken += 1;
        }
        // the caches are emptied (the world is stopped): the blocks of their lists are free again and are found below;
        // what is left of a range is the rest of its span again, blocks that nobody has had
        for k in 0..self.caches.len() {
            let cache = unsafe { &mut *self.caches[k] };
            for c in 0..22 {
                if cache.next[c] < cache.end[c] {
                    let s = unsafe { &mut *self.lookup(cache.next[c]) };
                    s.fresh = (cache.next[c] - s.base) / s.block;
                }
            }
            cache.free = [0; 22]; cache.next = [0; 22]; cache.paid = [0; 22]; cache.end = [0; 22];
        }
        let poison = self.poison;
        let mut live = [0usize; MAX_DOMAINS];
        let mut k = 0;
        while k < self.spans.len() {
            let sp: *mut Span = &mut *self.spans[k];
            let s = unsafe { &mut *sp };
            let d = s.domain as usize;
            let mut used = 0usize;
            let mut listed = 0usize;
            // (the blocks that nobody has had, from `fresh` on, are neither in use nor marked: they are not looked at)
            let carved = if s.class == LARGE { 1 } else { s.fresh };
            if d >= 2 {
                // (X172a) the blocks of a library domain that this collection frees: listed for the layer (LISTED until it
                // takes them; beyond the list's room freed at once, with the mark), and filled by the library in the mode
                // that fills (a mapping of its own, too: it is filled before it goes back)
                for i in 0..carved {
                    if s.in_use[i] == IN_USE && s.marked[i] == 0 {
                        let (user, n) = (s.base + i * s.block + HEADER, s.block - HEADER);
                        if poison { self.fill(d, user, POISON, n); }
                        let dom = self.dm(d);
                        if dom.freed.len() < FREED_MAX { dom.freed.push((user, n)); } else { dom.freed_over = true; }
                        if dom.freed.last() == Some(&(user, n)) { s.in_use[i] = LISTED; }   // (listed now: a listed block is in no other entry)
                    }
                    listed += (s.in_use[i] == LISTED) as usize;
                }
            } else if poison && !s.mapped {
                for i in 0..carved {
                    if s.in_use[i] == IN_USE && s.marked[i] == 0 { unsafe { ptr::write_bytes((s.base + i * s.block + HEADER) as *mut u8, POISON, s.block - HEADER); } }
                }
            }
            // a block in use that is not marked is free and used from now on, and the marks are taken off (a loop
            // without a branch: with one it was a seventh of what a small block costs from its taking to its freeing)
            for (u, m) in s.in_use[..carved].iter_mut().zip(s.marked[..carved].iter_mut()) {
                let in_use = *u == IN_USE;
                used += (in_use & (*m != 0)) as usize;
                *u = if in_use & (*m == 0) { FREE_USED } else { *u };
                *m = 0;
            }
            if used == 0 && listed == 0 { self.release_span(k); continue; }
            live[d] += used * s.block;
            if s.class != LARGE {
                let (base, block, c, nblocks) = (s.base, s.block, s.class, s.nblocks);
                if carved < nblocks { self.dm(d).tails[c].push(sp); }
                // every free block that has been carved goes onto its domain's list of the class, the lowest address first
                for i in (0..carved).rev() {
                    if s.in_use[i] != IN_USE {
                        let b = base + i * block;
                        if d >= 2 { if s.in_use[i] != LISTED { self.dm(d).stacks[c].push(b); } }
                        else { let dom = self.dm(d); unsafe { *(b as *mut usize) = dom.free[c]; } dom.free[c] = b; }
                    }
                }
            }
            k += 1;
        }
        self.heap.bytes = live[0] + live[1];
        for d in 1..nd { self.dm(d).bytes = live[d]; }
    }

    fn begin(&mut self) {
        self.stack.clear();
        if self.verbose { self.started = Some(std::time::Instant::now()); }
    }

    fn end(&mut self) {
        let roots = self.roots.clone();
        for (p, n) in roots { self.mark_words(p, n); }
        self.drain();
        if !self.kept_roots.is_empty() {   // (V9a)
            self.kept.clear(); self.keeping = true;
            for (p, n) in self.kept_roots.clone() { self.mark_words(p, n); }
            self.drain(); self.keeping = false; self.kept.sort_unstable();
        }
        let nd = self.ndoms();
        let mut before = [0usize; MAX_DOMAINS];
        for d in 0..nd { before[d] = self.dr(d).bytes; }
        self.sweep();
        self.collections += 1;
        if self.heap.bytes > self.live_most { self.live_most = self.heap.bytes; }   // (X240: the floor of the count's report)
        let took = self.heap.allocated_since;
        let heap_due = took >= self.heap.threshold;   // (for the report: a collection that came by no cause the collector saw was requested)
        self.heap.allocated_since = 0;
        let allowance = self.heap.bytes.saturating_mul(self.growth);
        self.heap.threshold = if allowance > MIN_THRESHOLD { allowance } else { MIN_THRESHOLD };
        // (X172a) every other domain's account starts again, and a library domain's allowance is worked out from its live
        // bytes and its budgets; its idle arenas go back whole
        for d in 1..nd {
            let (growth, heap_threshold) = (self.growth, self.heap.threshold);
            let dom = self.dm(d);
            dom.allocated_since = 0;
            dom.threshold = if dom.library { dom.library_threshold(growth) } else { heap_threshold };   // (domain 1's is the heap's: F7)
        }
        // (V9e) of free mappings of blocks of their own, what is more than twice of what the domain is to take until the next
        // collection goes back, as of the heap's granules: twice, because a block that a collection frees is the layer's until
        // the one after it (F3)
        for d in 2..nd { self.give_arenas(d); let most = self.dr(d).threshold.saturating_mul(2); self.give_maps(d, true, most); }
        // of the used granules that are kept free, half of what is idle (what nobody took in the time of the last
        // IDLE_CYCLES collections), and all that is more than twice of what the program is to take until the next
        // collection, goes back to the system.  What it is to take: the allowance, or what it took before this
        // collection where that was more (many workers allocate on while a collection is being called for)
        let need = if took > self.heap.threshold { took } else { self.heap.threshold };
        let beyond = self.heap.kept_used.saturating_sub(need.saturating_mul(2));
        self.heap.lows[self.collections % IDLE_CYCLES] = self.heap.kept_low;
        let idle = *self.heap.lows.iter().min().unwrap();
        let surplus = if idle / 2 > beyond { idle / 2 } else { beyond };
        if surplus >= GIVE_MIN {
            let kept = self.heap.kept_used;
            self.give_back(surplus);
            let given = kept - self.heap.kept_used;
            for low in self.heap.lows.iter_mut() { *low = low.saturating_sub(given); }
        }
        self.heap.kept_low = self.heap.kept_used;
        if self.poison { for d in 0..nd { if d != DOM_VEC_HOST { self.audit(d); } } }
        let cause = if self.cause == Cause::None && self.mode == Mode::Stress { Cause::Stress }
                    else if self.cause == Cause::None && heap_due { Cause::Allowance(0) } else { self.cause };
        match cause { Cause::Allowance(d) if d >= 2 => self.dm(d).by_allowance += 1, Cause::Reserve(d) => self.dm(d).by_reserve += 1, Cause::None => self.requested_n += 1, _ => {} }
        self.asked = false; self.cause = Cause::None;
        unsafe { pa_gc_pending.0 = 0; }
        if self.verbose {
            let t = self.started.take().map(|s| s.elapsed()).unwrap_or_default();
            self.gc_time += t;
            let _ = writeln!(std::io::stderr(), "pa68 gc: collection {}: {} KiB live of {} KiB, {} us", self.collections, self.heap.bytes >> 10, before[0] >> 10, t.as_micros());
            if nd > 1 {
                let why = match cause { Cause::Allowance(0) => "the heap's allowance".to_string(), Cause::None => "requested".to_string(), Cause::Allowance(d) => format!("the allowance of domain {}", d),
                                        Cause::Reserve(d) => format!("the reserve of domain {}", d), Cause::Asked => "asked".to_string(), Cause::Stress => "stress".to_string() };
                for d in 1..nd {
                    let dom = self.dr(d);
                    let _ = writeln!(std::io::stderr(), "pa68 gc: collection {}: domain {}: {} KiB live of {} KiB, allowance {} KiB{}, {} KiB mapped (cause: {})",
                                     self.collections, d, dom.bytes >> 10, before[d] >> 10, dom.threshold >> 10, if d == DOM_VEC_HOST { " (the heap's)" } else { "" }, dom.mapped >> 10, why);
                }
            }
        }
    }

    fn report(&self) {
        if self.verbose {
            let _ = writeln!(std::io::stderr(), "pa68 gc: {} collections in {} ms, peak heap {} KiB, {} KiB allocated in all, {} elements walked, {} words of data stacks read, {} KiB of arenas mapped, {} KiB kept free, {} KiB given back",
                             self.collections, self.gc_time.as_millis(), self.heap.peak >> 10, self.heap.total >> 10, self.walked, self.stack_words, self.heap.mapped >> 10, self.heap.kept_used >> 10, self.heap.given_back >> 10);
            for d in 1..self.ndoms() {
                let dom = self.dr(d);
                let _ = writeln!(std::io::stderr(), "pa68 gc: domain {}: peak {} KiB, {} KiB allocated in all, {} KiB live, {} KiB mapped ({} KiB of it free mappings kept), {} KiB given back in {} arenas, {} collections by its allowance, {} by its reserve, {} refusals, {} collections found its list not taken",
                                 d, dom.peak >> 10, dom.total >> 10, dom.bytes >> 10, dom.mapped >> 10, dom.kept_mapped >> 10, dom.given_back >> 10, dom.arenas_given, dom.by_allowance, dom.by_reserve, dom.refusals, dom.untaken);
            }
            if self.asked_n > 0 { let _ = writeln!(std::io::stderr(), "pa68 gc: {} collections asked for", self.asked_n); }
            if MULTI.load(Ordering::Relaxed) {   // (X229) under the lock where it is free (a thread may end the program while another holds it)
                let _l = LOCK.try_lock();
                let _ = writeln!(std::io::stderr(), "pa68 gc: thread caches: {} registered, {} given back where their threads ended ({} behind a collection), {} blocks of lists and {} of ranges given back",
                                 self.caches.len(), self.ended, self.ended_waiting, self.listed_back, self.ranged_back);
            }
            if self.ndoms() > 1 && self.requested_n > 0 { let _ = writeln!(std::io::stderr(), "pa68 gc: {} collections requested (by no allowance and no reserve: the watcher, a cancellation, a driver)", self.requested_n); }
        }
        if self.resident {
            let _ = writeln!(std::io::stderr(), "pa68 gc: the arenas' resident pages: {} KiB at the most, {} KiB at the end, {} KiB of arenas mapped, {} looks, {} refused; {} KiB live at a collection at the most",
                             self.resident_most >> 10, self.resident_now >> 10, self.heap.mapped >> 10, self.looks, self.looks_refused, self.live_most >> 10);
        }
    }

    /// (X172a) Domain 1 exists from its first use.
    fn vec_host(&mut self) {
        if self.others.is_empty() {
            let none = PaGcDomainOps { map: None, unmap: None, fill: None };
            let mut v = Domain::new(false, true, none, ptr::null_mut(), ARENA_FIRST, 0);
            v.threshold = self.heap.threshold;   // (the heap's: what domain 1 takes counts toward it)
            self.others.push(Box::new(v));
            NDOMS.store(2, Ordering::Release);
        }
    }
}

/// Zeroed storage of `size` bytes (16-aligned) with the given layout word (`LAYOUT_RAW`, `LAYOUT_WORDS`,
/// or a descriptor pointer with `count` values).
#[no_mangle]
pub extern "C" fn pa68_gc_alloc(size: usize, layout: usize, count: usize) -> *mut u8 {
    #[cfg(debug_assertions)] from_library("pa68_gc_alloc");   // (the heap's path: in a build with debugging assertions only)
    if size > BLOCK_MAX { out_of_memory(); }
    let g = gc();
    note_site(g, size, layout);
    if MULTI.load(Ordering::Relaxed) { g.alloc_cached(size, layout, count) } else { g.alloc(0, size, layout, count) }
}
/// PA68_GC=sites: bytes and blocks per layout (descriptors are 8-aligned pointers; raw and word blocks carry their size);
/// single-threaded statistics, a yardstick.
#[inline(always)]
fn note_site(g: &mut Gc, size: usize, layout: usize) {
    if SITES_ON.load(Ordering::Relaxed) { if let Some(m) = g.sites.as_mut() { let bucket = (usize::BITS - size.max(1).leading_zeros()) as usize; let key = if layout <= 2 { (bucket << 2) | layout } else { layout | (bucket << (usize::BITS - 8)) }; let e = m.entry(key).or_insert((0usize, 0usize)); e.0 += size; e.1 += 1; } }
}

/// (X172a) Zeroed storage in domain d: 0 the heap (as `pa68_gc_alloc`), 1 `VEC` storage on the host, a library's
/// domain (`pa68_gc_domain_new`).  Null only where a library refuses its memory: the caller then takes domain 1.  A
/// block of a library domain must have a layout that holds no pointer (it is never scanned).  A domain that does not
/// exist is taken for the heap.
#[no_mangle]
pub extern "C" fn pa68_gc_alloc_in(d: i32, size: usize, layout: usize, count: usize) -> *mut u8 {
    from_library("pa68_gc_alloc_in");
    if d <= 0 { return pa68_gc_alloc(size, layout, count); }
    if !takes_part() { not_taking_part(); }   // (X229)
    if size > BLOCK_MAX { out_of_memory(); }
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    if d as usize == DOM_VEC_HOST { g.vec_host(); }
    if d as usize >= g.ndoms() { drop(_g); return pa68_gc_alloc(size, layout, count); }
    note_site(g, size, layout);
    g.alloc(d as usize, size, layout, count)
}

/// (V9e) As `pa68_gc_alloc_in` for `VEC` storage (d 1 and up), and `*used` tells whether anything of the block has been used
/// before; with `lying` the block is handed out as it lies: neither cleared nor touched.  The caller of that writes every
/// element before anyone can read one, or lets the block go to nobody (rt/c/pa68vec.c says so for each of its paths).
/// Null only where a library refuses.  A domain that does not exist is taken for the heap, whose blocks are cleared.
#[no_mangle]
pub extern "C" fn pa68_gc_alloc_lying(d: i32, size: usize, layout: usize, count: usize, lying: i32, used: *mut i32) -> *mut u8 {
    from_library("pa68_gc_alloc_lying");
    unsafe { *used = 0; }
    if d <= 0 { return pa68_gc_alloc(size, layout, count); }
    if !takes_part() { not_taking_part(); }   // (X229)
    if size > BLOCK_MAX { out_of_memory(); }
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    if d as usize == DOM_VEC_HOST { g.vec_host(); }
    if d as usize >= g.ndoms() { drop(_g); return pa68_gc_alloc(size, layout, count); }
    note_site(g, size, layout);
    let (p, was) = g.alloc_lying(d as usize, size, layout, count);
    if p.is_null() { return p; }
    unsafe { *used = was as i32; }
    if lying == 0 && (was || g.poison) { let n = if size == 0 { 16 } else { (size + 15) & !15 }; g.fill(d as usize, p as usize, 0, n); }
    p
}
/// (V9e) Where the next block of `size` bytes of library domain d would lie (null: in new memory), `*used` whether anything of
/// it has been used before.  Nothing is taken, and beside other threads the answer may be old at once: a cost model asks it.
#[no_mangle]
pub extern "C" fn pa68_gc_next_lying(d: i32, size: usize, used: *mut i32) -> *const u8 {
    from_library("pa68_gc_next_lying");
    unsafe { *used = 0; }
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    if d < 2 || d as usize >= g.ndoms() || size > BLOCK_MAX { return ptr::null(); }
    let (p, was) = g.next_lying(d as usize, size);
    unsafe { *used = was as i32; }
    p as *const u8
}

/// (X172a) A library's shared memory becomes a domain of the collector: its entries (`ops`, called with `ctx`), the size
/// of its first arena (rounded to a granule; later ones double up to ARENA_LAST), whether its fresh memory is zero, and
/// the bytes its devices' budgets allow (0: not known).  Yields the domain (2 and up), or -1 where there are
/// MAX_DOMAINS already.
#[no_mangle]
pub extern "C" fn pa68_gc_domain_new(ops: *const PaGcDomainOps, ctx: *mut c_void, first_arena: usize, fresh_zero: i32, budget: usize) -> i32 {
    from_library("pa68_gc_domain_new");
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    g.vec_host();
    if g.others.len() + 1 >= MAX_DOMAINS || ops.is_null() { return -1; }
    let first = std::cmp::max(SPAN_SIZE, (std::cmp::min(first_arena, ARENA_LAST) + SPAN_SIZE - 1) & !(SPAN_SIZE - 1));
    let mut dom = Domain::new(true, fresh_zero != 0, unsafe { *ops }, ctx, first, budget);
    dom.threshold = dom.library_threshold(g.growth);
    g.others.push(Box::new(dom));
    let d = g.others.len();
    NDOMS.store(d + 1, Ordering::Release);
    d as i32
}

/// (X172a) The bytes the budgets of a library domain's devices allow from now on.  An allowance the new budget lowers is
/// lowered at once, and where the domain has taken that much since the last collection a collection is due (the poll's
/// flag raised); one it raises is raised at the end of the next collection.  The flag means "a collection is due" to
/// the pool too, which raises it for cancellations of its own and lowers it only where nothing wants it (its
/// `settle_flag`); the collector lowers it only where a collection ends.  So the flag and `pa68_gc_due` agree after a
/// new budget either way: a lower budget raises both, a higher one leaves a collection that was due due (review of
/// X172a, F4: the allowance followed both ways at once, and the flag stayed up for a collection nothing called for).
#[no_mangle]
pub extern "C" fn pa68_gc_domain_budget(d: i32, bytes: usize) {
    from_library("pa68_gc_domain_budget");
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    if d < 2 || d as usize >= g.ndoms() { return; }
    let (growth, mode) = (g.growth, g.mode);
    let dom = g.dm(d as usize);
    dom.budget = bytes;
    let lower = dom.library_threshold(growth);
    if lower < dom.threshold { dom.threshold = lower; }
    if mode != Mode::Off && dom.allocated_since >= dom.threshold {
        if g.cause == Cause::None { g.cause = Cause::Allowance(d as usize); }
        unsafe { pa_gc_pending.0 = 1; }
    }
}

/// (X172a) The domain of the block an address points into, -1 for an address that is no block's (a free granule, the
/// data stack, static storage).
#[no_mangle]
pub extern "C" fn pa68_gc_domain_of(p: *const u8) -> i32 {
    let addr = p as usize;
    if addr < SPAN_SIZE || addr >= ADDRESS_END { return -1; }
    let g = gc();
    let sp = g.lookup(addr);
    if sp.is_null() { return -1; }
    unsafe { (*sp).domain as i32 }
}

/// (X172a) Takes up to `max` of the blocks the last collection freed in a library domain, as pairs (user address, usable
/// bytes) into `out`; yields how many.  `pa68_gc_freed_overflowed` says whether more were freed than were listed (the list
/// was full, or the next collection found entries not taken: LISTED).  A block is put to no other use while its entry
/// is in the list: once it is taken it is free (a block of a class at once, a large one and its span at the next
/// collection).  So an entry never names a block in use, nor memory that went back to the library (the review of
/// X172a, F3).
#[no_mangle]
pub extern "C" fn pa68_gc_take_freed(d: i32, out: *mut usize, max: usize) -> usize {
    from_library("pa68_gc_take_freed");
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    if d < 2 || d as usize >= g.ndoms() { return 0; }
    let n = std::cmp::min(max, g.dr(d as usize).freed.len());
    for k in 0..n {
        let (p, b) = g.dm(d as usize).freed.pop().unwrap();
        unsafe { *out.add(2 * k) = p; *out.add(2 * k + 1) = b; }
        let sp = g.lookup(p - HEADER);
        if sp.is_null() { continue; }
        let s = unsafe { &mut *sp };
        let i = (p - HEADER - s.base) / s.block;
        if s.in_use[i] == LISTED {
            s.in_use[i] = FREE_USED;
            if s.class != LARGE { g.dm(d as usize).stacks[s.class].push(p - HEADER); }
        }
    }
    n
}
/// (X177c) The storage a block of a library domain owns, for a freed block before anything else is put there: a block of a
/// size class its block (from its header on), a large block the run of granules or the mapping that is its span, which
/// no other block shares (the slack behind the block included).  The layer gives a freed block's storage to the scheduler
/// and to the backend's discard, so that the granules of a device's memory that held only a header or that slack go too.
/// 0 where p is no block's.
#[no_mangle]
pub extern "C" fn pa68_gc_block_storage(p: usize, out: *mut usize) -> i32 {
    from_library("pa68_gc_block_storage");
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    if p < HEADER { return 0; }
    let sp = g.lookup(p - HEADER);
    if sp.is_null() { return 0; }
    let s = unsafe { &*sp };
    let (start, n) = if s.class == LARGE {
        (s.base, if s.mapped && s.extent > 0 { s.extent } else { (s.bytes + SPAN_SIZE - 1) & !(SPAN_SIZE - 1) })
    } else { (s.base + (p - HEADER - s.base) / s.block * s.block, s.block) };
    unsafe { *out = start; *out.add(1) = n; }
    1
}
#[no_mangle]
pub extern "C" fn pa68_gc_freed_overflowed(d: i32) -> i32 {
    from_library("pa68_gc_freed_overflowed");
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    if d < 2 || d as usize >= g.ndoms() { return 0; }
    let dom = g.dm(d as usize);
    let o = dom.freed_over; dom.freed_over = false; o as i32
}

/// (X172a) A collection is asked for: the next poll collects (`pa68_gc_due` says so until a collection ends).
#[no_mangle]
pub extern "C" fn pa68_gc_want() {
    from_library("pa68_gc_want");
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    if g.mode == Mode::Off { return; }
    g.asked_n += 1;
    g.request(Cause::Asked);
}

/// (X172a) A domain's account, ten numbers: bytes in use (live at the last collection and allocated since), allocated
/// since the last collection, its allowance, allocated in all, peak, mapped, given back, arenas given back, collections
/// by its allowance, refusals of its library.  Zeros for a domain that does not exist.
#[no_mangle]
pub extern "C" fn pa68_gc_domain_stats(d: i32, out: *mut i64) {
    from_library("pa68_gc_domain_stats");
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    let v: [usize; 10] = if d < 0 || d as usize >= g.ndoms() { [0; 10] } else {
        let dom = g.dr(d as usize);
        [dom.bytes, dom.allocated_since, dom.threshold, dom.total, dom.peak, dom.mapped, dom.given_back, dom.arenas_given, dom.by_allowance, dom.refusals]
    };
    for k in 0..10 { unsafe { *out.add(k) = v[k] as i64; } }
}

/// Whether a collection is due by the allowance (or stress mode): the runtime asks at a poll it raised for a cancellation.
/// In stress mode a collection is due after an allocation, not at every poll: while a cancellation was outstanding (the
/// runtime keeps `pa_gc_pending` raised for it) every poll of every loop collected, and a program of a tenth of a second
/// took minutes (X160; the fifth review of the pool).  Once there are worker threads an allocation from a thread's cache
/// is charged when the cache is refilled, as the flag is raised then.  (X172a) Every library domain's allowance counts,
/// and so does a request (a domain's reserve, the layer).
#[no_mangle]
pub extern "C" fn pa68_gc_due() -> i32 {
    let g = gc();
    if g.mode == Mode::Off { return 0; }
    if g.asked { return 1; }
    let stress = g.mode == Mode::Stress;
    if (stress && g.heap.allocated_since > 0) || g.heap.allocated_since >= g.heap.threshold { return 1; }
    let nd = NDOMS.load(Ordering::Acquire);
    for d in 2..nd {
        let dom: &Domain = unsafe { &**g.others.as_ptr().add(d - 1) };   // (the vector never grows beyond its capacity: no lock)
        if (stress && dom.allocated_since > 0) || dom.allocated_since >= dom.threshold { return 1; }
    }
    0
}

/// The usable bytes of the live block whose user address is exactly `p` (its class size less the header), 0 for any other
/// address: the runtime grows a flexible row's element storage in place up to this (slice S). No lock: the span exists.
#[no_mangle]
pub extern "C" fn pa68_gc_capacity(p: *const u8) -> usize {
    let addr = p as usize;
    if addr < SPAN_SIZE + HEADER || addr >= ADDRESS_END { return 0; }
    let g = gc();
    let sp = g.lookup(addr);
    if sp.is_null() { return 0; }
    let s = unsafe { &*sp };
    let block = addr - HEADER;
    if block < s.base { return 0; }
    let i = index(s, block - s.base);
    if block != s.base + i * s.block || i >= s.nblocks || s.in_use[i] != IN_USE { return 0; }
    s.block - HEADER
}

/// Worker threads exist from now on: allocation takes the lock (rt/c/pa68par.c starts them).
#[no_mangle]
pub extern "C" fn pa68_gc_multi() { MULTI.store(true, Ordering::SeqCst); }
/// (X273) One thread allocates again: the caller, which knows that no other does before the next `pa68_gc_multi`.  What its cache holds
/// stays there, for then or for the next sweep.
#[no_mangle]
pub extern "C" fn pa68_gc_alone() { MULTI.store(false, Ordering::SeqCst); }

/// (X229) The calling thread allocates from the collector and takes part in its collections: it stops wherever the
/// world is stopped (a worker of the pool, rt/c/pa68par.c), or it is the thread that collects.  Where it ends, its cache
/// goes back to the collector (`cache_ends`).  A thread whose cache was given back stays refused.
#[no_mangle]
pub extern "C" fn pa68_gc_thread_known() { let _ = gc(); thread_known(); }

/// (X229) The threads' caches, six numbers: registered now, given back where their threads ended, of those the ones
/// whose thread waited behind a collection, blocks of lists given back, blocks of ranges given back, bytes taken off the
/// heap's account (tests/native/threadend_test.c).
#[no_mangle]
pub extern "C" fn pa68_gc_threads(out: *mut i64) {
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    let v = [g.caches.len(), g.ended, g.ended_waiting, g.listed_back, g.ranged_back, g.bytes_back];
    for k in 0..6 { unsafe { *out.add(k) = v[k] as i64; } }
}

/// Reads PA68_GC and prepares the heap; stress mode collects at the first safepoint already.
#[no_mangle]
pub extern "C" fn pa68_gc_init() { let g = gc(); if g.mode == Mode::Stress { unsafe { pa_gc_pending.0 = 1; } } }

/// Registers a range the collector scans as conservative words at every collection.
#[no_mangle]
pub extern "C" fn pa68_gc_root_range(p: *const u8, n: usize) { gc().roots.push((p as usize, n)); }
/// (V9a) Such a range whose blocks count as no value of the program's where nothing else holds them (`pa68_gc_live_within`).
#[no_mangle]
pub extern "C" fn pa68_gc_keep_range(p: *const u8, n: usize) { gc().kept_roots.push((p as usize, n)); }

/// A collection begins (the world is stopped).  (X229) Said under the lock: a thread that ends waits behind it.
#[no_mangle]
pub extern "C" fn pa68_gc_begin() { let g = gc(); collecting(true); g.begin(); }

/// Marks from a range of conservative words.
#[no_mangle]
pub extern "C" fn pa68_gc_mark_words(p: *const u8, n: usize) { gc().mark_words(p as usize, n); }

/// Marks from the words of a data stack (its near end: `pa_ds_alloc` in rt/c/pa68rt.h), and counts them.
#[no_mangle]
pub extern "C" fn pa68_gc_mark_stack(p: *const u8, n: usize) { let g = gc(); g.stack_words += n / 8; g.mark_words(p as usize, n); }

/// Whether no value of the descriptor's mode holds a pointer the collector follows: storage of such values needs no
/// reading (the far end of a data stack, `pa_ds_alloc_plain`).
#[no_mangle]
pub extern "C" fn pa68_gc_plain(d: *const PaDesc) -> i32 { Gc::pointer_free(d) as i32 }

/// Marks from a value of the descriptor's mode at p.
#[no_mangle]
pub extern "C" fn pa68_gc_mark_value(p: *const u8, d: *const PaDesc) { gc().mark_value(p as usize, d); }

/// Scans the registered ranges, drains the mark stack, sweeps, and sets the next threshold.
#[no_mangle]
pub extern "C" fn pa68_gc_end() { gc().end(); collecting(false); }

/// (X158) Whether the collector collects at all (PA68_GC=off: never); the runtime asks for collections only then.
#[no_mangle]
pub extern "C" fn pa68_gc_on() -> i32 { (gc().mode != Mode::Off) as i32 }

/// (X158) Marks what the registered ranges and the blocks marked so far reach, in the middle of a collection: the pool
/// marks the parts of its computations one after the other and asks between them which futures are marked by then.
#[no_mangle]
pub extern "C" fn pa68_gc_drain() {
    let g = gc();
    for k in 0..g.roots.len() { let (p, n) = g.roots[k]; g.mark_words(p, n); }
    g.drain();
}

/// (X158) Whether the block that `p` points into is marked by the collection under way; 1 for an address that is no
/// block in use (it is not the collector's to keep or free).
#[no_mangle]
pub extern "C" fn pa68_gc_marked(p: *const u8) -> i32 {
    let g = gc();
    let addr = p as usize;
    if addr < SPAN_SIZE || addr >= ADDRESS_END { return 1; }
    let sp = g.lookup(addr);
    if sp.is_null() { return 1; }
    let s = unsafe { &*sp };
    let i = index(s, addr - s.base);
    (i >= s.nblocks || s.in_use[i] != IN_USE || s.marked[i] != 0) as i32
}

/// 1 if p points into an allocated block (tests and diagnostics).
#[no_mangle]
pub extern "C" fn pa68_gc_in_use(p: *const u8) -> i32 {
    let g = gc();
    let sp = g.lookup(p as usize);
    if sp.is_null() { return 0; }
    let s = unsafe { &*sp };
    let i = index(s, p as usize - s.base);
    (i < s.nblocks && s.in_use[i] == IN_USE) as i32
}

/// (X172d) 1 where a block in use overlaps [p, p + n): the layer of devices asks it, behind a collection, of a granule that a
/// lost device held (plan/x172_design.md 7.6; D89).  (V9a) A block of a library that the layer alone keeps (`pa68_gc_keep_range`) is none.
#[no_mangle]
pub extern "C" fn pa68_gc_live_within(p: *const u8, n: usize) -> i32 {
    let g = gc();
    let _g = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    let (mut a, end) = (p as usize, p as usize + n);
    while a < end {
        let sp = g.lookup(a);
        if sp.is_null() { a = (a | (SPAN_SIZE - 1)) + 1; continue; }
        let s = unsafe { &*sp };
        // (a granule of a large block's run beyond the block's pages: no block lies there)
        if s.base + s.bytes <= a { a = (a | (SPAN_SIZE - 1)) + 1; continue; }
        let hi = end.min(s.base + s.bytes);
        let (mut i, last) = (index(s, a - s.base), index(s, hi - 1 - s.base));
        while i <= last && i < s.nblocks { if s.in_use[i] == IN_USE && g.kept.binary_search(&(s.base + i * s.block + HEADER)).is_err() { return 1; } i += 1; }
        a = hi;
    }
    0
}

/// The collector's memory, three numbers: the bytes of arenas mapped, the bytes of used granules that are kept free
/// now, and the bytes given back to the system in all (tests/native/fresh_test.c).  The heap's source only.
#[no_mangle]
pub extern "C" fn pa68_gc_memory(out: *mut i64) {
    let g = gc();
    unsafe { *out = g.heap.mapped as i64; *out.add(1) = g.heap.kept_used as i64; *out.add(2) = g.heap.given_back as i64; }
}

/// Statistics: collections, heap bytes now, peak heap bytes, bytes allocated in all (the heap's, with domain 1's).
#[no_mangle]
pub extern "C" fn pa68_gc_stats(out: *mut i64) {
    let g = gc();
    unsafe { *out = g.collections as i64; *out.add(1) = g.heap.bytes as i64; *out.add(2) = g.heap.peak as i64; *out.add(3) = g.heap.total as i64; }
}

/// (X240) Under PA68_GC=resident, after a look now: the most of the heap's arenas that was resident, what is resident
/// now (bytes), the looks and the looks the system refused (all zero without the word): tests/native/resident.c.
#[no_mangle]
pub extern "C" fn pa68_gc_resident(out: *mut i64) {
    let g = gc();
    let _l = if MULTI.load(Ordering::Relaxed) { Some(LOCK.lock().unwrap()) } else { None };
    g.look();
    unsafe { *out = g.resident_most as i64; *out.add(1) = g.resident_now as i64; *out.add(2) = g.looks as i64; *out.add(3) = g.looks_refused as i64; }
}

/// The report at exit (`PA68_GC=verbose`; X240: `PA68_GC=resident` with a last look).
#[no_mangle]
pub extern "C" fn pa68_gc_report() {
    unsafe {
        if GC.0.is_null() { return; }
        if (*GC.0).resident {   // (the last look under the lock where it is free: a thread that still runs may map an arena; where it is not, no look, and the line says how many there were)
            let l = if MULTI.load(Ordering::Relaxed) { LOCK.try_lock().ok().map(Some) } else { Some(None) };
            if l.is_some() { (*GC.0).look(); }
        }
        (*GC.0).report();
        if let Some(m) = (*GC.0).sites.as_ref() {   // the thirty heaviest layouts by bytes: a descriptor's mode spelling (its name field), or raw / words
            let mut v: Vec<(usize, usize, usize)> = m.iter().map(|(k, (b, n))| (*k, *b, *n)).collect();
            v.sort_by(|a, b| b.1.cmp(&a.1));
            eprintln!("pa68 gc: allocation by layout ({} layouts)", v.len());
            for (k, b, n) in v.iter().take(30) {
                let name = match *k & 3 { 1 | 2 => format!("{} (blocks under {} bytes)", if *k & 3 == 1 { "raw" } else { "words" }, 1usize << (*k >> 2)), _ => { let d = *k & ((1usize << (usize::BITS - 8)) - 1); let bucket = *k >> (usize::BITS - 8);
                    let p = *((d + 56) as *const *const std::os::raw::c_char);
                    let nm = if p.is_null() { format!("descriptor {:x}", d) } else { std::ffi::CStr::from_ptr(p).to_string_lossy().into_owned() };
                    format!("{} (blocks under {} bytes)", nm, 1usize << bucket) } };
                eprintln!("pa68 gc:   {:>12} KiB {:>10} blocks  {}", b / 1024, n, name);
            }
        }
    }
}
