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

use std::collections::{BTreeMap, BTreeSet};
use std::io::Write;
use std::ptr;
use std::cell::UnsafeCell;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::Mutex;

const SPAN_SHIFT: usize = 18;
const SPAN_SIZE: usize = 1 << SPAN_SHIFT;
const HEADER: usize = 16;
const L2_BITS: usize = 16;
const ADDRESS_BITS: usize = 48;   // the user address space of x86-64 and AArch64 Linux; a target constant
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
extern "C" {
    fn mmap(addr: *mut u8, len: usize, prot: i32, flags: i32, fd: i32, offset: i64) -> *mut u8;
    fn munmap(addr: *mut u8, len: usize) -> i32;
    fn madvise(addr: *mut u8, len: usize, advice: i32) -> i32;
}
/// `bytes` (a multiple of the page size) of zero pages at a multiple of HUGE, or None when the system refuses; with
/// `huge` the system is asked for huge pages there, without it for none.  A block of its own asks; an arena asks
/// for none, also where the system would give them unasked: what is resident of it is then what the program has
/// touched, where a huge page is resident whole at its first touch (128 workers that allocate a little each held
/// twelve times as much with huge pages in the arenas: doc/native.md, "Where the heap's memory comes from"), and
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
// nothing; a mapping is a call of the system).  Where the system refuses one, a smaller one is asked for.
const ARENA_FIRST: usize = 32 << 20;
const ARENA_LAST: usize = 1 << 30;
// The states of a block (the bytes of `in_use`), and the marks of a free granule in the span map: null where it is
// zero pages (nobody has had it, or the system has taken it back), GRANULE_USED where it has been used, GRANULE_HELD
// where it has been used and the system did not take it when it was asked to (it is not asked again until the
// granule has been taken and given up once more).
const FREE_ZERO: u8 = 0;
const IN_USE: u8 = 1;
const FREE_USED: u8 = 2;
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
const BLOCK_MAX: usize = 1 << 47;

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

struct Span {
    base: usize,     // the first byte of the span
    bytes: usize,    // its size: SPAN_SIZE, or pages for a large block
    block: usize,    // the block size, header included
    nblocks: usize,
    class: usize,    // index into CLASSES, or LARGE
    mapped: bool,    // a mapping of its own (a block of MAP_MIN bytes or more), not a run of an arena
    dirty: u64,      // the granules of its run that have been used before (bit k: granule k): what lies on them is cleared at the handing out
    fresh: usize,    // the blocks from this index on have never been handed to anybody (a span of a class)
    in_use: Vec<u8>, // per block: FREE_ZERO, IN_USE, FREE_USED
    marked: Vec<u8>,
}

#[derive(PartialEq, Clone, Copy)]
enum Mode { Normal, Off, Stress }

/// A thread's cache of free blocks per size class (R0.2): a list (the next pointer is the block's first word) of
/// blocks that have been used, and a range of addresses of blocks that nobody has had: the rest of a span, which
/// is this thread's until a collection (X97: nothing is written into those blocks before they are handed out, and
/// two threads do not touch pages of one span for the first time).  The range is charged to the heap's account
/// a refill's worth at a time, by the thread itself: `paid` is how far.
struct Cache { free: [usize; 22], next: [usize; 22], paid: [usize; 22], end: [usize; 22], registered: bool }
thread_local! { static CACHE: UnsafeCell<Cache> = UnsafeCell::new(Cache { free: [0; 22], next: [0; 22], paid: [0; 22], end: [0; 22], registered: false }); }

struct Gc {
    caches: Vec<*mut Cache>,        // every thread's cache, emptied by the sweep (the world is stopped then)
    map: Vec<*mut *mut Span>,       // L1: 2^L1_BITS entries, each a table of 2^L2_BITS span pointers or null
    spans: Vec<Box<Span>>,
    free: [usize; 22],              // free list heads per class (block addresses; the next pointer is the block's first word)
    tails: [Vec<*mut Span>; 22],    // per class the spans that have blocks nobody has had (the last one is carved first)
    runs: BTreeMap<usize, (usize, usize)>,   // the free runs of granules: base -> (bytes, the bytes of its granules that are marked GRANULE_USED), no two of them adjacent
    sizes: BTreeSet<(usize, usize)>,   // the same runs as (bytes, base): the best fit
    givable: BTreeSet<(usize, usize)>,   // those of them that hold a granule marked GRANULE_USED: what is taken first, and what can be given back
    tail: usize,                    // the part of the newest arena that no run has been cut from yet
    tail_end: usize,
    arena_next: usize,              // the size of the next arena
    mapped: usize,                  // bytes of arenas mapped
    kept_used: usize,               // bytes of free granules that have been used and are kept (their pages exist)
    kept_low: usize,                // the least that kept_used has been since the last collection: what nobody took
    lows: [usize; IDLE_CYCLES],     // kept_low at the last collections, less what has been given back since
    given_back: usize,              // bytes of granules given back to the system, in all
    owed: usize,                    // bytes of zero pages taken while used granules were kept free, not yet answered by giving back
    poison: bool,                   // PA68_GC=poison: what a collection frees and what it gives back is filled, and its account of the free memory checked (a test mode)
    stack: Vec<usize>,              // user addresses of marked blocks still to scan
    roots: Vec<(usize, usize)>,     // registered conservative ranges
    allocated_since: usize,
    threshold: usize,
    growth: usize,   // the allowance between collections, in live heaps (PA68_GC=growth=N)
    heap_bytes: usize,
    peak: usize,
    total: usize,
    collections: usize,
    walked: usize,   // elements of marked blocks that the collections walked one by one (the report of PA68_GC=verbose)
    stack_words: usize,   // words of data stacks that the collections read (the same report)
    mode: Mode,
    verbose: bool,
    started: Option<std::time::Instant>,
    gc_time: std::time::Duration,
    sites: Option<std::collections::HashMap<usize, (usize, usize)>>,   // PA68_GC=sites: (bytes, blocks) per layout
}

/// Set when a collection is due; compiled code polls it at its safepoints.
#[no_mangle]
pub static mut pa_gc_pending: u8 = 0;

static mut GC: *mut Gc = ptr::null_mut();
static MULTI: AtomicBool = AtomicBool::new(false);   // worker threads exist: allocation locks
static LOCK: Mutex<()> = Mutex::new(());

fn gc() -> &'static mut Gc {
    unsafe {
        if GC.is_null() {
            let mut mode = Mode::Normal;
            let mut verbose = false;
            let mut sites = false;   // PA68_GC=sites: bytes and blocks allocated per layout, reported at exit (the escape analysis's yardstick, X5)
            let mut growth = 2usize;   // measured 2026-11-07 on the compiler: half the collections for a fifth more memory
            let mut poison = option_env!("PA68_GC_POISON").is_some();   // a build that always fills what it frees and gives back (X97's judge)
            if let Ok(v) = std::env::var("PA68_GC") {
                for w in v.split(',') {
                    let w = w.trim();
                    match w {
                        "off" => mode = Mode::Off, "stress" => mode = Mode::Stress, "verbose" => verbose = true, "sites" => sites = true,
                        "poison" => poison = true,
                        _ => if let Some(n) = w.strip_prefix("growth=") { if let Ok(g) = n.parse::<usize>() { if g >= 1 { growth = g; } } },
                    }
                }
            }
            GC = Box::into_raw(Box::new(Gc {
                caches: Vec::new(), map: vec![ptr::null_mut(); 1 << L1_BITS], spans: Vec::new(), free: [0; 22], stack: Vec::new(), roots: Vec::new(),
                tails: Default::default(), runs: BTreeMap::new(), sizes: BTreeSet::new(), givable: BTreeSet::new(), tail: 0, tail_end: 0, arena_next: ARENA_FIRST,
                mapped: 0, kept_used: 0, kept_low: 0, lows: [0; IDLE_CYCLES], given_back: 0, owed: 0, poison,
                allocated_since: 0, threshold: MIN_THRESHOLD, growth, heap_bytes: 0, peak: 0, total: 0, collections: 0, walked: 0, stack_words: 0,
                mode, verbose, started: None, gc_time: std::time::Duration::ZERO,
                sites: if sites { Some(std::collections::HashMap::new()) } else { None },
            }));
        }
        &mut *GC
    }
}

fn out_of_memory() -> ! {
    let _ = std::io::stderr().write_all(b"pa68: error F-resource-exhaustion: out of memory\n");
    std::process::exit(71);
}

fn class_of(total: usize) -> usize {
    // the smallest class holding `total` bytes (header included); callers keep total <= 32768
    match CLASSES.iter().position(|&c| c >= total) { Some(i) => i, None => LARGE }
}

impl Gc {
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

    /// The span an address lies in, or null (a free granule has no span: its entry is null or one of the marks).
    fn lookup(&self, addr: usize) -> *mut Span {
        let l1 = addr >> (SPAN_SHIFT + L2_BITS);
        if l1 >= self.map.len() || self.map[l1].is_null() { return ptr::null_mut(); }
        let p = unsafe { *self.map[l1].add((addr >> SPAN_SHIFT) & ((1 << L2_BITS) - 1)) };
        if p as usize <= GRANULE_HELD { ptr::null_mut() } else { p }
    }

    /// A run is among the free runs; `used`: the bytes of its granules that are marked GRANULE_USED.
    fn add_run(&mut self, base: usize, bytes: usize, used: usize) {
        self.runs.insert(base, (bytes, used)); self.sizes.insert((bytes, base));
        if used > 0 { self.givable.insert((bytes, base)); }
    }
    /// A run is no longer among the free runs: the bytes of its granules that are marked GRANULE_USED.
    fn del_run(&mut self, base: usize) -> usize {
        let (bytes, used) = self.runs.remove(&base).unwrap();
        self.sizes.remove(&(bytes, base)); self.givable.remove(&(bytes, base));
        used
    }
    /// A free run joins the free runs, and the runs beside it; `used`: the bytes of its granules that are marked
    /// GRANULE_USED (all of them, or none).
    fn free_run(&mut self, base: usize, bytes: usize, used: usize) {
        let (mut b, mut n, mut u) = (base, bytes, used);
        if let Some((&pb, &(pn, _))) = self.runs.range(..b).next_back() {
            if pb + pn == b { u += self.del_run(pb); b = pb; n += pn; }
        }
        if let Some(&(nn, _)) = self.runs.get(&(b + n)) { u += self.del_run(b + n); n += nn; }
        self.add_run(b, n, u);
    }

    /// A run of `bytes` (a multiple of SPAN_SIZE, MAP_MIN at the most) of an arena, and which of its granules have
    /// been used before (bit k: granule k): the smallest free run that holds it among those with used granules (what
    /// is resident is taken first), else among all, else the next part of the newest arena, else of a new arena.
    fn take_run(&mut self, bytes: usize) -> (usize, u64) {
        let fit = match self.givable.range((bytes, 0)..).next() { Some(&r) => Some(r), None => self.sizes.range((bytes, 0)..).next().cloned() };
        if let Some((n, base)) = fit {
            let in_run = self.del_run(base);
            let (mut used, mut marked) = (0u64, 0);
            let mut a = base;
            while a < base + bytes {
                let s = self.slot(a);
                if !(*s).is_null() {
                    if *s as usize == GRANULE_USED { marked += SPAN_SIZE; }
                    *s = ptr::null_mut(); used |= 1 << ((a - base) >> SPAN_SHIFT);
                }
                a += SPAN_SIZE;
            }
            if n > bytes { self.add_run(base + bytes, n - bytes, in_run - marked); }
            self.kept_less(used.count_ones() as usize * SPAN_SIZE);
            self.owe(bytes - used.count_ones() as usize * SPAN_SIZE);
            return (base, used);
        }
        if self.tail + bytes > self.tail_end {
            if self.tail < self.tail_end { let (b, n) = (self.tail, self.tail_end - self.tail); self.free_run(b, n, 0); }
            let mut size = if self.arena_next > bytes { self.arena_next } else { bytes };
            let base = loop {
                match map_pages(size, false) {
                    Some(b) => break b,
                    None => { if size == bytes { out_of_memory(); } size = if size / 2 > bytes { size / 2 } else { bytes }; }
                }
            };
            self.tail = base; self.tail_end = base + size; self.mapped += size;
            if self.arena_next < ARENA_LAST { self.arena_next *= 2; }
        }
        let base = self.tail;
        self.tail += bytes;
        self.owe(bytes);
        (base, 0)
    }

    /// `bytes` of granules that are zero pages (nobody has had them, or they were given back) have been taken.  If
    /// used granules are kept free at that time, they are not what the program asks for (no run of them holds it:
    /// free storage lies in pieces; or a run of zero pages fitted better): as many bytes of them go back to the
    /// system, GIVE_MIN at a time.  So what is resident does not grow by zero pages taken beside memory that is
    /// kept to be taken.
    fn owe(&mut self, bytes: usize) {
        if bytes == 0 || self.kept_used == 0 { return; }
        self.owed += bytes;
        if self.owed >= GIVE_MIN {
            let owed = self.owed;
            self.owed = 0;
            self.give_back(owed);
        }
    }
    /// `bytes` of the used granules that were kept free are kept no longer (taken, or given back): what nobody
    /// took since the last collection is no more than what is kept.
    fn kept_less(&mut self, bytes: usize) {
        self.kept_used -= bytes;
        if self.kept_used < self.kept_low { self.kept_low = self.kept_used; }
    }

    /// `bytes` (rounded up to a granule) of the used granules that are kept free are given back to the system, as far
    /// as there are so many and the system takes them: from the largest runs and from their upper ends (a run is
    /// taken from its lower end), the granules that lie side by side by one call.
    fn give_back(&mut self, bytes: usize) {
        let mut left = bytes;
        let mut below = (usize::MAX, usize::MAX);
        while left > 0 {
            let (n, base) = match self.givable.range(..below).next_back() { Some(&r) => r, None => break };
            below = (n, base);
            let mut end = base + n;   // what lies below `end` in the run has not been looked at
            while left > 0 && end > base {
                if *self.slot(end - SPAN_SIZE) as usize != GRANULE_USED { end -= SPAN_SIZE; continue; }
                let to = end;
                while end > base && to - end < left && *self.slot(end - SPAN_SIZE) as usize == GRANULE_USED { end -= SPAN_SIZE; }
                left = left.saturating_sub(self.give(end, to));
                self.runs.get_mut(&base).unwrap().1 -= to - end;   // (taken by the system or not: they are not asked for again)
            }
            if self.runs[&base].1 == 0 { self.givable.remove(&(n, base)); }
        }
    }

    /// The used granules from `from` up to `to` (free, side by side) are given back: the pages go, the addresses
    /// stay.  A granule is zero pages again, and counts as such, only where the system says that it has taken it.
    /// Where it does not take all of them (it stops at the first page it does not take, one that foreign code has
    /// locked, and does not say which; or it refuses the call altogether, as a sandbox may), each granule is asked
    /// for by itself, and one that is not taken stays a used granule: it is cleared when it is handed out, and it
    /// is not asked for again while it lies free.  Yields the bytes taken.  (In the mode that fills what is freed
    /// the granules are filled first: what the system did not take and the collector took for taken would show.)
    fn give(&mut self, from: usize, to: usize) -> usize {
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
        self.kept_less(taken);
        self.given_back += taken;
        taken
    }

    /// (The mode that fills what is freed.)  The collector's account of its free memory against the span map: a
    /// run's granules are free (null or a mark), the bytes of its used ones are what the map says, it is among the
    /// givable ones exactly if there are any (and nothing else is), it is found by its size (and nothing else
    /// is), no run begins where another ends, and what is kept is what is marked.  An account that is wrong
    /// shows in no result of a program: memory that is never given back, zero pages taken where used ones lie free.
    fn audit(&mut self) {
        let runs: Vec<(usize, (usize, usize))> = self.runs.iter().map(|(&b, &v)| (b, v)).collect();
        let (mut kept, mut last, mut with_used) = (0, 0, 0);
        for (base, (bytes, used)) in runs {
            let (mut marked, mut spans) = (0, 0);
            let mut a = base;
            while a < base + bytes {
                match *self.slot(a) as usize { 0 => {}, GRANULE_USED => { marked += SPAN_SIZE; kept += SPAN_SIZE; }, GRANULE_HELD => kept += SPAN_SIZE, _ => spans += 1 }
                a += SPAN_SIZE;
            }
            if spans != 0 || marked != used || self.givable.contains(&(bytes, base)) != (used > 0) || !self.sizes.contains(&(bytes, base)) || base == last || bytes == 0 {
                Self::broken(&format!("the free run of {} bytes at {:#x}: {} bytes of used granules noted, {} marked, {} granules of spans", bytes, base, used, marked, spans));
            }
            last = base + bytes; with_used += (used > 0) as usize;
        }
        if kept != self.kept_used || self.sizes.len() != self.runs.len() || self.givable.len() != with_used {
            Self::broken(&format!("{} bytes are kept by the account and {} by the marks; {} runs, {} by size, {} givable", self.kept_used, kept, self.runs.len(), self.sizes.len(), self.givable.len()));
        }
    }
    fn broken(what: &str) -> ! {
        let _ = writeln!(std::io::stderr(), "pa68: the collector's account of its free memory is wrong: {}", what);
        std::process::abort();
    }

    /// A span of class c on a granule, or a large block's span: on a run of granules, or for MAP_MIN bytes and more
    /// on a mapping of its own.
    fn new_span(&mut self, bytes: usize, block: usize, class: usize) -> *mut Span {
        let mapped = class == LARGE && bytes >= MAP_MIN;
        let (base, dirty) = if mapped {
            match map_pages(bytes, true) { Some(b) => (b, 0), None => out_of_memory() }
        } else {
            self.take_run((bytes + SPAN_SIZE - 1) & !(SPAN_SIZE - 1))
        };
        let nblocks = bytes / block;
        let span = Box::new(Span { base, bytes, block, nblocks, class, mapped, dirty, fresh: 0, in_use: vec![FREE_ZERO; nblocks], marked: vec![0; nblocks] });
        let sp = &*span as *const Span as *mut Span;
        let mut a = base;
        while a < base + bytes { *self.slot(a) = sp; a += SPAN_SIZE; }
        self.spans.push(span);
        sp
    }

    /// An empty span goes: a mapping of its own back to the system, a run of an arena to the free runs, as used.
    fn release_span(&mut self, k: usize) {
        let span = self.spans.swap_remove(k);
        if span.mapped {
            let mut a = span.base;
            while a < span.base + span.bytes { *self.slot(a) = ptr::null_mut(); a += SPAN_SIZE; }
            unsafe { munmap(span.base as *mut u8, span.bytes); }
        } else {
            let run = (span.bytes + SPAN_SIZE - 1) & !(SPAN_SIZE - 1);
            let mut a = span.base;
            while a < span.base + run { *self.slot(a) = GRANULE_USED as *mut Span; a += SPAN_SIZE; }
            self.kept_used += run;
            self.free_run(span.base, run, run);
        }
    }

    /// The span of class c that is carved next: the last of those that have blocks nobody has had, a new one where
    /// there is none.
    fn tail_span(&mut self, c: usize) -> *mut Span {
        while let Some(&sp) = self.tails[c].last() {
            if unsafe { (*sp).fresh < (*sp).nblocks } { return sp; }
            self.tails[c].pop();
        }
        let sp = self.new_span(SPAN_SIZE, CLASSES[c], c);
        self.tails[c].push(sp);
        sp
    }

    /// A block of class c: one that has been used, off the class's free list, or the next block that nobody has had.
    fn take_free(&mut self, c: usize) -> usize {
        if self.free[c] != 0 {
            let b = self.free[c];
            self.free[c] = unsafe { *(b as *const usize) };
            return b;
        }
        let s = unsafe { &mut *self.tail_span(c) };
        let b = s.base + s.fresh * s.block;
        s.fresh += 1;
        b
    }
    /// The heap's account takes `bytes`.  Once there are worker threads several of them pay at once (a thread pays
    /// for the blocks of its own range without the lock), so the four numbers are added to atomically then.
    fn charge(&mut self, bytes: usize) {
        let (heap, since);
        if MULTI.load(Ordering::Relaxed) {
            unsafe {
                heap = AtomicUsize::from_ptr(&mut self.heap_bytes).fetch_add(bytes, Ordering::Relaxed) + bytes;
                since = AtomicUsize::from_ptr(&mut self.allocated_since).fetch_add(bytes, Ordering::Relaxed) + bytes;
                AtomicUsize::from_ptr(&mut self.total).fetch_add(bytes, Ordering::Relaxed);
                AtomicUsize::from_ptr(&mut self.peak).fetch_max(heap, Ordering::Relaxed);
            }
        } else {
            self.heap_bytes += bytes; self.total += bytes; self.allocated_since += bytes;
            heap = self.heap_bytes; since = self.allocated_since;
            if heap > self.peak { self.peak = heap; }
        }
        if self.mode == Mode::Stress || (self.mode != Mode::Off && since >= self.threshold) { unsafe { pa_gc_pending = 1; } }
    }
    /// A thread's cache of class c has no block left, of its list or of its range (under the lock, R0.2).  It gets
    /// blocks that have been used: about REFILL_BYTES, the first part of the class's free list, cut off as it is
    /// linked; or, where there are none, a range of blocks that nobody has had, the whole rest of a span, into
    /// which nothing is written, and pays for the first of it.
    fn refill(&mut self, cache: &mut Cache, c: usize) {
        if !cache.registered { self.caches.push(cache as *mut Cache); cache.registered = true; }
        if self.free[c] != 0 {
            let want = std::cmp::max(4, REFILL_BYTES / CLASSES[c]);
            let head = self.free[c];
            let (mut last, mut got) = (head, 1);
            unsafe {
                while got < want && *(last as *const usize) != 0 { last = *(last as *const usize); got += 1; }
                self.free[c] = *(last as *const usize);
                *(last as *mut usize) = 0;
            }
            cache.free[c] = head;
            self.charge(got * CLASSES[c]);
            return;
        }
        let s = unsafe { &mut *self.tail_span(c) };
        cache.next[c] = s.base + s.fresh * s.block;
        cache.paid[c] = cache.next[c];
        cache.end[c] = s.base + s.nblocks * s.block;
        s.fresh = s.nblocks;
        self.tails[c].pop();
        self.pay(cache, c);
    }
    /// A thread pays for the next blocks of its range, about REFILL_BYTES of them (no lock: the range is its own).
    fn pay(&mut self, cache: &mut Cache, c: usize) {
        let want = std::cmp::max(4, REFILL_BYTES / CLASSES[c]);
        let pay = std::cmp::min(want * CLASSES[c], cache.end[c] - cache.paid[c]);
        cache.paid[c] += pay;
        self.charge(pay);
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
    /// a row of a megabyte of which two elements are used two pages exist.
    #[inline]
    fn hand_out(&mut self, block: usize, size: usize, layout: usize, count: usize) -> *mut u8 {
        let sp = self.lookup(block);
        let s = unsafe { &mut *sp };
        let i = (block - s.base) / s.block;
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
    fn alloc(&mut self, size: usize, layout: usize, count: usize) -> *mut u8 {
        let size = if size == 0 { 16 } else { (size + 15) & !15 };
        let total = size + HEADER;
        let (block, charged) = if total <= CLASSES[CLASSES.len() - 1] {
            let c = class_of(total);
            (self.take_free(c), CLASSES[c])
        } else {
            // a span of its own, page granular; it starts at a span boundary and owns every span slot it touches
            let bytes = (total + PAGE - 1) & !(PAGE - 1);
            let sp = self.new_span(bytes, bytes, LARGE);
            (unsafe { (*sp).base }, bytes)
        };
        let p = self.hand_out(block, size, layout, count);
        self.charge(charged);
        p
    }
    /// The multi-threaded allocation (R0.2): small blocks from the thread's cache, refilled under the lock; large ones
    /// under it, their clearing and touching too.  (Made ready outside the lock, a program of tasks that make rows
    /// was 1.6 to 2.3 times as fast and, at 128 workers, three times as large: its workers then have their rows
    /// at once, 85 to 98 MiB alive at a collection where the lock lets 17 to 24 be, and the allowance until the
    /// next collection goes by what is alive.  doc/native.md, "Where the heap's memory comes from".)
    fn alloc_cached(&mut self, size: usize, layout: usize, count: usize) -> *mut u8 {
        let size = if size == 0 { 16 } else { (size + 15) & !15 };
        let total = size + HEADER;
        if total <= CLASSES[CLASSES.len() - 1] {
            let c = class_of(total);
            CACHE.with(|cell| {
                let cache = unsafe { &mut *cell.get() };
                if cache.free[c] == 0 && cache.next[c] == cache.paid[c] {
                    if cache.paid[c] < cache.end[c] { self.pay(cache, c); } else { let _g = LOCK.lock().unwrap(); self.refill(cache, c); }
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
            let _g = LOCK.lock().unwrap();
            self.alloc(size, layout, count)
        }
    }

    /// Marks the block an address points into, if any, and queues it for scanning.
    fn mark_ptr(&mut self, addr: usize) {
        if addr < SPAN_SIZE || addr >= (1usize << ADDRESS_BITS) { return; }
        let sp = self.lookup(addr);
        if sp.is_null() { return; }
        let s = unsafe { &mut *sp };
        let i = (addr - s.base) / s.block;
        if i >= s.nblocks || s.in_use[i] != IN_USE || s.marked[i] != 0 { return; }
        s.marked[i] = 1;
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
    /// a union of such (a mode contains itself only through a name, a row or a routine, so this ends).
    fn pointer_free(d: *const PaDesc) -> bool {
        if d.is_null() { return true; }
        let d = unsafe { &*d };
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
        self.free = [0; 22];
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
        for c in 0..22 { self.tails[c].clear(); }
        let poison = self.poison;
        let mut live = 0usize;
        let mut k = 0;
        while k < self.spans.len() {
            let s = &mut self.spans[k];
            let mut used = 0usize;
            // (the blocks that nobody has had, from `fresh` on, are neither in use nor marked: they are not looked at)
            let carved = if s.class == LARGE { 1 } else { s.fresh };
            if poison && !s.mapped {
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
            if used == 0 { self.release_span(k); continue; }
            live += used * s.block;
            if s.class != LARGE {
                let (base, block, c) = (s.base, s.block, s.class);
                if carved < s.nblocks { let sp = &mut **s as *mut Span; self.tails[c].push(sp); }
                // every free block that has been carved goes onto the class's list, the lowest address first
                for i in (0..carved).rev() {
                    if self.spans[k].in_use[i] != IN_USE {
                        let b = base + i * block;
                        unsafe { *(b as *mut usize) = self.free[c]; }
                        self.free[c] = b;
                    }
                }
            }
            k += 1;
        }
        self.heap_bytes = live;
    }

    fn begin(&mut self) {
        self.stack.clear();
        if self.verbose { self.started = Some(std::time::Instant::now()); }
    }

    fn end(&mut self) {
        let roots = self.roots.clone();
        for (p, n) in roots { self.mark_words(p, n); }
        self.drain();
        let before = self.heap_bytes;
        self.sweep();
        self.collections += 1;
        let took = self.allocated_since;
        self.allocated_since = 0;
        let allowance = self.heap_bytes.saturating_mul(self.growth);
        self.threshold = if allowance > MIN_THRESHOLD { allowance } else { MIN_THRESHOLD };
        // of the used granules that are kept free, half of what is idle (what nobody took in the time of the last
        // IDLE_CYCLES collections), and all that is more than twice of what the program is to take until the next
        // collection, goes back to the system.  What it is to take: the allowance, or what it took before this
        // collection where that was more (many workers allocate on while a collection is being called for)
        let need = if took > self.threshold { took } else { self.threshold };
        let beyond = self.kept_used.saturating_sub(need.saturating_mul(2));
        self.lows[self.collections % IDLE_CYCLES] = self.kept_low;
        let idle = *self.lows.iter().min().unwrap();
        let surplus = if idle / 2 > beyond { idle / 2 } else { beyond };
        if surplus >= GIVE_MIN {
            let kept = self.kept_used;
            self.give_back(surplus);
            let given = kept - self.kept_used;
            for low in self.lows.iter_mut() { *low = low.saturating_sub(given); }
        }
        self.kept_low = self.kept_used;
        if self.poison { self.audit(); }
        unsafe { pa_gc_pending = 0; }
        if self.verbose {
            let t = self.started.take().map(|s| s.elapsed()).unwrap_or_default();
            self.gc_time += t;
            let _ = writeln!(std::io::stderr(), "pa68 gc: collection {}: {} KiB live of {} KiB, {} us", self.collections, self.heap_bytes >> 10, before >> 10, t.as_micros());
        }
    }

    fn report(&self) {
        if self.verbose {
            let _ = writeln!(std::io::stderr(), "pa68 gc: {} collections in {} ms, peak heap {} KiB, {} KiB allocated in all, {} elements walked, {} words of data stacks read, {} KiB of arenas mapped, {} KiB kept free, {} KiB given back",
                             self.collections, self.gc_time.as_millis(), self.peak >> 10, self.total >> 10, self.walked, self.stack_words, self.mapped >> 10, self.kept_used >> 10, self.given_back >> 10);
        }
    }
}

/// Zeroed storage of `size` bytes (16-aligned) with the given layout word (`LAYOUT_RAW`, `LAYOUT_WORDS`,
/// or a descriptor pointer with `count` values).
#[no_mangle]
pub extern "C" fn pa68_gc_alloc(size: usize, layout: usize, count: usize) -> *mut u8 {
    if size > BLOCK_MAX { out_of_memory(); }
    let g = gc();
    // PA68_GC=sites: bytes and blocks per layout (descriptors are 8-aligned pointers; raw and word blocks carry their size); single-threaded statistics, a yardstick
    if let Some(m) = g.sites.as_mut() { let bucket = (usize::BITS - size.max(1).leading_zeros()) as usize; let key = if layout <= 2 { (bucket << 2) | layout } else { layout | (bucket << 56) }; let e = m.entry(key).or_insert((0usize, 0usize)); e.0 += size; e.1 += 1; }
    if MULTI.load(Ordering::Relaxed) { g.alloc_cached(size, layout, count) } else { g.alloc(size, layout, count) }
}

/// Whether a collection is due by the allowance (or stress mode): the runtime asks at a poll it raised for a cancellation.
/// In stress mode a collection is due after an allocation, not at every poll: while a cancellation was outstanding (the
/// runtime keeps `pa_gc_pending` raised for it) every poll of every loop collected, and a program of a tenth of a second
/// took minutes (X160; the fifth review of the pool).  Once there are worker threads an allocation from a thread's cache
/// is charged when the cache is refilled, as the flag is raised then.
#[no_mangle]
pub extern "C" fn pa68_gc_due() -> i32 {
    let g = gc();
    ((g.mode == Mode::Stress && g.allocated_since > 0) || (g.mode != Mode::Off && g.allocated_since >= g.threshold)) as i32
}

/// The usable bytes of the live block whose user address is exactly `p` (its class size less the header), 0 for any other
/// address: the runtime grows a flexible row's element storage in place up to this (slice S). No lock: the span exists.
#[no_mangle]
pub extern "C" fn pa68_gc_capacity(p: *const u8) -> usize {
    let addr = p as usize;
    if addr < SPAN_SIZE + HEADER || addr >= (1usize << ADDRESS_BITS) { return 0; }
    let g = gc();
    let sp = g.lookup(addr);
    if sp.is_null() { return 0; }
    let s = unsafe { &*sp };
    let block = addr - HEADER;
    if block < s.base || (block - s.base) % s.block != 0 { return 0; }
    let i = (block - s.base) / s.block;
    if i >= s.nblocks || s.in_use[i] != IN_USE { return 0; }
    s.block - HEADER
}

/// Worker threads exist from now on: allocation takes the lock (rt/c/pa68par.c starts them).
#[no_mangle]
pub extern "C" fn pa68_gc_multi() { MULTI.store(true, Ordering::SeqCst); }

/// Reads PA68_GC and prepares the heap; stress mode collects at the first safepoint already.
#[no_mangle]
pub extern "C" fn pa68_gc_init() { let g = gc(); if g.mode == Mode::Stress { unsafe { pa_gc_pending = 1; } } }

/// Registers a range the collector scans as conservative words at every collection.
#[no_mangle]
pub extern "C" fn pa68_gc_root_range(p: *const u8, n: usize) { gc().roots.push((p as usize, n)); }

#[no_mangle]
pub extern "C" fn pa68_gc_begin() { gc().begin(); }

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
pub extern "C" fn pa68_gc_end() { gc().end(); }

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
    if addr < SPAN_SIZE || addr >= (1usize << ADDRESS_BITS) { return 1; }
    let sp = g.lookup(addr);
    if sp.is_null() { return 1; }
    let s = unsafe { &*sp };
    let i = (addr - s.base) / s.block;
    (i >= s.nblocks || s.in_use[i] != IN_USE || s.marked[i] != 0) as i32
}

/// 1 if p points into an allocated block (tests and diagnostics).
#[no_mangle]
pub extern "C" fn pa68_gc_in_use(p: *const u8) -> i32 {
    let g = gc();
    let sp = g.lookup(p as usize);
    if sp.is_null() { return 0; }
    let s = unsafe { &*sp };
    let i = (p as usize - s.base) / s.block;
    (i < s.nblocks && s.in_use[i] == IN_USE) as i32
}

/// The collector's memory, three numbers: the bytes of arenas mapped, the bytes of used granules that are kept free
/// now, and the bytes given back to the system in all (tests/native/fresh_test.c).
#[no_mangle]
pub extern "C" fn pa68_gc_memory(out: *mut i64) {
    let g = gc();
    unsafe { *out = g.mapped as i64; *out.add(1) = g.kept_used as i64; *out.add(2) = g.given_back as i64; }
}

/// Statistics: collections, heap bytes now, peak heap bytes, bytes allocated in all.
#[no_mangle]
pub extern "C" fn pa68_gc_stats(out: *mut i64) {
    let g = gc();
    unsafe { *out = g.collections as i64; *out.add(1) = g.heap_bytes as i64; *out.add(2) = g.peak as i64; *out.add(3) = g.total as i64; }
}

/// The report at exit (`PA68_GC=verbose`).
#[no_mangle]
pub extern "C" fn pa68_gc_report() {
    unsafe {
        if GC.is_null() { return; }
        (*GC).report();
        if let Some(m) = (*GC).sites.as_ref() {   // the thirty heaviest layouts by bytes: a descriptor's mode spelling (its name field), or raw / words
            let mut v: Vec<(usize, usize, usize)> = m.iter().map(|(k, (b, n))| (*k, *b, *n)).collect();
            v.sort_by(|a, b| b.1.cmp(&a.1));
            eprintln!("pa68 gc: allocation by layout ({} layouts)", v.len());
            for (k, b, n) in v.iter().take(30) {
                let name = match *k & 3 { 1 | 2 => format!("{} (blocks under {} bytes)", if *k & 3 == 1 { "raw" } else { "words" }, 1usize << (*k >> 2)), _ => { let d = *k & ((1usize << 56) - 1); let bucket = *k >> 56;
                    let p = *((d + 56) as *const *const std::os::raw::c_char);
                    let nm = if p.is_null() { format!("descriptor {:x}", d) } else { std::ffi::CStr::from_ptr(p).to_string_lossy().into_owned() };
                    format!("{} (blocks under {} bytes)", nm, 1usize << bucket) } };
                eprintln!("pa68 gc:   {:>12} KiB {:>10} blocks  {}", b / 1024, n, name);
            }
        }
    }
}
