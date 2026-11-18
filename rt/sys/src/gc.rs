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

use std::alloc::{alloc_zeroed, dealloc, Layout};
use std::io::Write;
use std::ptr;
use std::cell::UnsafeCell;
use std::sync::atomic::{AtomicBool, Ordering};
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
const MADV_HUGEPAGE: i32 = 14;
extern "C" {
    fn mmap(addr: *mut u8, len: usize, prot: i32, flags: i32, fd: i32, offset: i64) -> *mut u8;
    fn munmap(addr: *mut u8, len: usize) -> i32;
    fn madvise(addr: *mut u8, len: usize, advice: i32) -> i32;
}
/// `bytes` (a multiple of the page size) of zero pages at a multiple of HUGE, or None when the system refuses.
fn map_pages(bytes: usize) -> Option<usize> {
    let len = bytes + HUGE;
    let p = unsafe { mmap(ptr::null_mut(), len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0) } as usize;
    if p == usize::MAX { return None; }
    let base = (p + HUGE - 1) & !(HUGE - 1);
    let end = base + bytes;
    unsafe {
        if base > p { munmap(p as *mut u8, base - p); }
        if p + len > end { munmap(end as *mut u8, p + len - end); }
        madvise(base as *mut u8, bytes, MADV_HUGEPAGE);
    }
    Some(base)
}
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
    mapped: bool,    // its pages were mapped from the system (map_pages), not taken from the allocator
    in_use: Vec<u8>,
    marked: Vec<u8>,
}

#[derive(PartialEq, Clone, Copy)]
enum Mode { Normal, Off, Stress }

/// A thread's cache of free blocks per size class (R0.2): the next pointer is the block's first word.
struct Cache { free: [usize; 22], registered: bool }
thread_local! { static CACHE: UnsafeCell<Cache> = UnsafeCell::new(Cache { free: [0; 22], registered: false }); }

struct Gc {
    caches: Vec<*mut Cache>,        // every thread's cache, emptied by the sweep (the world is stopped then)
    map: Vec<*mut *mut Span>,       // L1: 2^L1_BITS entries, each a table of 2^L2_BITS span pointers or null
    spans: Vec<Box<Span>>,
    free: [usize; 22],              // free list heads per class (block addresses; the next pointer is the block's first word)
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
            if let Ok(v) = std::env::var("PA68_GC") {
                for w in v.split(',') {
                    let w = w.trim();
                    match w {
                        "off" => mode = Mode::Off, "stress" => mode = Mode::Stress, "verbose" => verbose = true, "sites" => sites = true,
                        _ => if let Some(n) = w.strip_prefix("growth=") { if let Ok(g) = n.parse::<usize>() { if g >= 1 { growth = g; } } },
                    }
                }
            }
            GC = Box::into_raw(Box::new(Gc {
                caches: Vec::new(), map: vec![ptr::null_mut(); 1 << L1_BITS], spans: Vec::new(), free: [0; 22], stack: Vec::new(), roots: Vec::new(),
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

    fn lookup(&self, addr: usize) -> *mut Span {
        let l1 = addr >> (SPAN_SHIFT + L2_BITS);
        if l1 >= self.map.len() || self.map[l1].is_null() { return ptr::null_mut(); }
        unsafe { *self.map[l1].add((addr >> SPAN_SHIFT) & ((1 << L2_BITS) - 1)) }
    }

    fn new_span(&mut self, bytes: usize, block: usize, class: usize) -> *mut Span {
        let mapping = if class == LARGE && bytes >= MAP_MIN { map_pages(bytes) } else { None };
        let base = match mapping {
            Some(b) => b,
            None => {
                let p = unsafe { alloc_zeroed(Layout::from_size_align(bytes, SPAN_SIZE).unwrap()) };
                if p.is_null() { out_of_memory(); }
                p as usize
            }
        };
        let nblocks = bytes / block;
        let span = Box::new(Span { base, bytes, block, nblocks, class, mapped: mapping.is_some(), in_use: vec![0; nblocks], marked: vec![0; nblocks] });
        let sp = &*span as *const Span as *mut Span;
        let mut a = base;
        while a < base + bytes { *self.slot(a) = sp; a += SPAN_SIZE; }
        self.spans.push(span);
        sp
    }

    fn release_span(&mut self, k: usize) {
        let span = self.spans.swap_remove(k);
        let mut a = span.base;
        while a < span.base + span.bytes { *self.slot(a) = ptr::null_mut(); a += SPAN_SIZE; }
        unsafe {
            if span.mapped { munmap(span.base as *mut u8, span.bytes); }
            else { dealloc(span.base as *mut u8, Layout::from_size_align(span.bytes, SPAN_SIZE).unwrap()); }
        }
    }

    fn take_free(&mut self, c: usize) -> usize {   // a block of class c off the global free list, a new span when it is empty
        if self.free[c] == 0 {
            let sp = self.new_span(SPAN_SIZE, CLASSES[c], c);
            let s = unsafe { &*sp };
            // thread every block onto the class's free list, lowest address first
            for i in (0..s.nblocks).rev() {
                let b = s.base + i * s.block;
                unsafe { *(b as *mut usize) = self.free[c]; }
                self.free[c] = b;
            }
        }
        let b = self.free[c];
        self.free[c] = unsafe { *(b as *const usize) };
        b
    }
    fn charge(&mut self, bytes: usize) {
        self.heap_bytes += bytes; self.total += bytes; self.allocated_since += bytes;
        if self.heap_bytes > self.peak { self.peak = self.heap_bytes; }
        if self.mode == Mode::Stress || (self.mode != Mode::Off && self.allocated_since >= self.threshold) { unsafe { pa_gc_pending = 1; } }
    }
    /// Moves about REFILL_BYTES of class c from the global free list into a thread's cache (under the lock, R0.2).
    fn refill(&mut self, cache: &mut Cache, c: usize) {
        if !cache.registered { self.caches.push(cache as *mut Cache); cache.registered = true; }
        let want = std::cmp::max(4, REFILL_BYTES / CLASSES[c]);
        for _ in 0..want {
            let b = self.take_free(c);
            unsafe { *(b as *mut usize) = cache.free[c]; }
            cache.free[c] = b;
        }
        self.charge(want * CLASSES[c]);
    }
    /// A block taken from a free list becomes a zeroed, in-use block with its header (no lock needed: the span exists,
    /// and only this thread touches this block).
    fn hand_out(&mut self, block: usize, size: usize, layout: usize, count: usize) -> *mut u8 {
        let sp = self.lookup(block);
        let s = unsafe { &mut *sp };
        s.in_use[(block - s.base) / s.block] = 1;
        unsafe {
            ptr::write_bytes((block + HEADER) as *mut u8, 0, size);
            *(block as *mut usize) = layout;
            *((block + 8) as *mut usize) = if layout == LAYOUT_RAW || layout == LAYOUT_WORDS { size } else { count };
        }
        (block + HEADER) as *mut u8
    }
    fn alloc(&mut self, size: usize, layout: usize, count: usize) -> *mut u8 {
        let size = if size == 0 { 16 } else { (size + 15) & !15 };
        let total = size + HEADER;
        let block = if total <= CLASSES[CLASSES.len() - 1] {
            let c = class_of(total);
            let b = self.take_free(c);
            let sp = self.lookup(b);
            let s = unsafe { &mut *sp };
            s.in_use[(b - s.base) / s.block] = 1;
            unsafe { ptr::write_bytes((b + HEADER) as *mut u8, 0, size); }
            b
        } else {
            // a span of its own, page granular; it starts at a span boundary and owns every span slot it touches
            let bytes = (total + PAGE - 1) & !(PAGE - 1);
            let sp = self.new_span(bytes, bytes, LARGE);
            let s = unsafe { &mut *sp };
            s.in_use[0] = 1;
            s.base
        };
        unsafe {
            *(block as *mut usize) = layout;
            *((block + 8) as *mut usize) = if layout == LAYOUT_RAW || layout == LAYOUT_WORDS { size } else { count };
        }
        let charged = unsafe { (*self.lookup(block)).block };
        self.charge(charged);
        (block + HEADER) as *mut u8
    }
    /// The multi-threaded allocation (R0.2): small blocks from the thread's cache, refilled under the lock; large ones under it.
    fn alloc_cached(&mut self, size: usize, layout: usize, count: usize) -> *mut u8 {
        let size = if size == 0 { 16 } else { (size + 15) & !15 };
        let total = size + HEADER;
        if total <= CLASSES[CLASSES.len() - 1] {
            let c = class_of(total);
            CACHE.with(|cell| {
                let cache = unsafe { &mut *cell.get() };
                if cache.free[c] == 0 { let _g = LOCK.lock().unwrap(); self.refill(cache, c); }
                let b = cache.free[c];
                cache.free[c] = unsafe { *(b as *const usize) };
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
        if i >= s.nblocks || s.in_use[i] == 0 || s.marked[i] != 0 { return; }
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
        let mut live = 0usize;
        let mut k = 0;
        while k < self.spans.len() {
            let s = &mut self.spans[k];
            let mut used = 0usize;
            for i in 0..s.nblocks {
                if s.in_use[i] != 0 && s.marked[i] == 0 { s.in_use[i] = 0; }
                if s.in_use[i] != 0 { used += 1; }
                s.marked[i] = 0;
            }
            if used == 0 { self.release_span(k); continue; }
            live += used * s.block;
            if s.class != LARGE {
                let (base, block, c) = (s.base, s.block, s.class);
                let n = s.nblocks;
                for i in (0..n).rev() {
                    if self.spans[k].in_use[i] == 0 {
                        let b = base + i * block;
                        unsafe { *(b as *mut usize) = self.free[c]; }
                        self.free[c] = b;
                    }
                }
            }
            k += 1;
        }
        self.heap_bytes = live;
        for &c in &self.caches { unsafe { (*c).free = [0; 22]; } }   // cached blocks are free again: the free lists above hold them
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
        self.allocated_since = 0;
        let allowance = self.heap_bytes.saturating_mul(self.growth);
        self.threshold = if allowance > MIN_THRESHOLD { allowance } else { MIN_THRESHOLD };
        unsafe { pa_gc_pending = 0; }
        if self.verbose {
            let t = self.started.take().map(|s| s.elapsed()).unwrap_or_default();
            self.gc_time += t;
            let _ = writeln!(std::io::stderr(), "pa68 gc: collection {}: {} KiB live of {} KiB, {} us", self.collections, self.heap_bytes >> 10, before >> 10, t.as_micros());
        }
    }

    fn report(&self) {
        if self.verbose {
            let _ = writeln!(std::io::stderr(), "pa68 gc: {} collections in {} ms, peak heap {} KiB, {} KiB allocated in all, {} elements walked, {} words of data stacks read",
                             self.collections, self.gc_time.as_millis(), self.peak >> 10, self.total >> 10, self.walked, self.stack_words);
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
#[no_mangle]
pub extern "C" fn pa68_gc_due() -> i32 {
    let g = gc();
    (g.mode == Mode::Stress || (g.mode != Mode::Off && g.allocated_since >= g.threshold)) as i32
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
    if i >= s.nblocks || s.in_use[i] == 0 { return 0; }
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

/// 1 if p points into an allocated block (tests and diagnostics).
#[no_mangle]
pub extern "C" fn pa68_gc_in_use(p: *const u8) -> i32 {
    let g = gc();
    let sp = g.lookup(p as usize);
    if sp.is_null() { return 0; }
    let s = unsafe { &*sp };
    let i = (p as usize - s.base) / s.block;
    (i < s.nblocks && s.in_use[i] != 0) as i32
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
