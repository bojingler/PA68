//! pa68sys: the system layer of the PA/68 runtime. Everything here is what the Foundation
//! (3.8) leaves to the machine and the operating system: memory, files, the process, the
//! clock. All functions have the C ABI the backends emit calls to; the ALGOL 68 semantics
//! (rows, strings, transput, scheduling, failures) live in the runtime core written in PA/68.
//!
//! One worker; the heap is the collector's (gc.rs); `pa68_sys_alloc_zeroed` serves the data stack.
//! Strings cross the boundary as (pointer, byte length) pairs of UTF-8.

use std::fs::{File, OpenOptions};
use std::io::{Read, Seek, SeekFrom, Write};
#[cfg(unix)]
use std::os::unix::io::{FromRawFd, IntoRawFd};
#[cfg(target_os = "wasi")]
use std::os::fd::{FromRawFd, IntoRawFd};
use std::sync::atomic::{AtomicBool, AtomicI32, AtomicU64, Ordering};

pub mod gc;

// Memory the system refuses inside the runtime's own tables (the collector's maps and mark stack, the text of a
// file name) is the program failure `resource exhaustion`, like memory refused to the program itself (manifest 10):
// without this the language's own handler aborts the program (status 134).
struct Checked;
fn checked(p: *mut u8) -> *mut u8 {
    if p.is_null() { refused(); }
    p
}
/// Storage refused, here or to the collector: the program's end, on whose way nothing is allocated. So it goes to std's exit at
/// once (which gives std's standard output a buffer of no size where it has none yet), and the held lines go out in the handler.
#[cold]
pub(crate) fn refused() -> ! {
    ENDING.store(true, Ordering::Relaxed);   // (X260) this thread may hold the readers' lock: the end's writes do not ask for it
    claim(process());
    let _ = std::io::stderr().write_all(b"pa68: error F-resource-exhaustion: out of memory\n");
    std::process::exit(71)
}
unsafe impl std::alloc::GlobalAlloc for Checked {
    unsafe fn alloc(&self, l: std::alloc::Layout) -> *mut u8 { checked(std::alloc::System.alloc(l)) }
    unsafe fn alloc_zeroed(&self, l: std::alloc::Layout) -> *mut u8 { checked(std::alloc::System.alloc_zeroed(l)) }
    unsafe fn realloc(&self, p: *mut u8, l: std::alloc::Layout, n: usize) -> *mut u8 { checked(std::alloc::System.realloc(p, l, n)) }
    unsafe fn dealloc(&self, p: *mut u8, l: std::alloc::Layout) { std::alloc::System.dealloc(p, l) }
}
#[global_allocator]
static ALLOCATOR: Checked = Checked;

// Whether this thread is inside a write to the standard output or error (it holds their lock): a failure raised
// from a signal handler then leaves the output as it is (pa68_sys_exit_now).
thread_local!(static IN_OUTPUT: std::cell::Cell<bool> = const { std::cell::Cell::new(false) });

static LAST_ERRNO: AtomicI32 = AtomicI32::new(0);

fn set_errno(e: &std::io::Error) {
    LAST_ERRNO.store(program_errno(e.raw_os_error().unwrap_or(5)), Ordering::Relaxed);
}

// (W1) The error numbers a program is told are Linux's (x86-64), whatever the system gives: on WebAssembly the system's
// are WASI's (wasi-libc's errno.h), and these are the ones the runtime and the GNU layer name.  program_errno makes the
// system's number the program's, raw_error the system's error of the program's number (for its text, strerror's).
#[cfg(target_os = "wasi")]
const ERRNOS: &[(i32, i32)] = &[(63, 1), (44, 2), (71, 3), (27, 4), (29, 5), (60, 6), (1, 7), (45, 8), (8, 9), (12, 10), (6, 11), (48, 12),
    (2, 13), (76, 13), (21, 14), (10, 16), (20, 17), (75, 18), (43, 19), (54, 20), (31, 21), (28, 22), (41, 23), (33, 24), (59, 25), (74, 26),
    (22, 27), (51, 28), (70, 29), (69, 30), (34, 31), (64, 32), (18, 33), (68, 34), (16, 35), (37, 36), (46, 37), (52, 38), (55, 39), (32, 40),
    (61, 75), (25, 84), (58, 95)];   // (WASI, Linux); WASI's ENOTCAPABLE is EACCES
#[cfg(target_os = "wasi")]
fn program_errno(raw: i32) -> i32 { ERRNOS.iter().find(|(w, _)| *w == raw).map_or(5, |(_, l)| *l) }   // (EIO for one Linux has no name of here)
#[cfg(target_os = "wasi")]
fn raw_error(code: i32) -> std::io::Error { std::io::Error::from_raw_os_error(ERRNOS.iter().find(|(_, l)| *l == code).map_or(29, |(w, _)| *w)) }
#[cfg(unix)]
fn program_errno(raw: i32) -> i32 { raw }
#[cfg(unix)]
fn raw_error(code: i32) -> std::io::Error { std::io::Error::from_raw_os_error(code) }

fn bytes<'a>(p: *const u8, n: usize) -> &'a [u8] {
    if n == 0 { &[] } else { unsafe { std::slice::from_raw_parts(p, n) } }
}

fn copy_out(src: &[u8], buf: *mut u8, cap: usize) -> i64 {
    // yields the length needed; copies when it fits
    if src.len() <= cap && cap > 0 {
        unsafe { std::ptr::copy_nonoverlapping(src.as_ptr(), buf, src.len()) };
    }
    src.len() as i64
}

// ---- memory ----

/// Zeroed memory that is never freed (the data stack). Alignment 16.
#[no_mangle]
pub extern "C" fn pa68_sys_alloc_zeroed(size: usize) -> *mut u8 {
    let n = if size == 0 { 16 } else { (size + 15) & !15 };
    // (W1) WebAssembly: a large block (the data stack) is fresh pages of the linear memory, zero as memory.grow gives them,
    // where the C library's calloc would write every byte of it
    #[cfg(target_os = "wasi")]
    if n >= 1 << 20 {
        let before = core::arch::wasm32::memory_grow(0, (n + 65535) / 65536);
        if before == usize::MAX { let _ = std::io::stderr().write_all(b"pa68: error F-resource-exhaustion: out of memory\n"); std::process::exit(71); }
        return (before * 65536) as *mut u8;
    }
    let layout = std::alloc::Layout::from_size_align(n, 16).unwrap();
    let p = unsafe { std::alloc::alloc_zeroed(layout) };
    if p.is_null() {
        let _ = std::io::stderr().write_all(b"pa68: error F-resource-exhaustion: out of memory\n");
        std::process::exit(71);
    }
    p
}

// ---- output and files ----

// The current line of an output descriptor (RR 10.3.1.6: `backspace`, `set char number`). What a program writes
// stands in the line of its descriptor until the line is ended by a newline or a form feed; until then the write
// position can be stepped back in it (`pa68_sys_back`) and what is written next takes the place of what stood
// there. A line is written out unfinished, and can then no longer be stepped back into, when its descriptor is
// closed or flushed, when the same file is read, sized or positioned through any descriptor, for the standard
// output also before the standard input is read, when the line grows beyond LINE_LIMIT, and when the program ends.
// The standard error has no line: what goes there is written at once.
//
// (X76) Lines that are finished are written as they end only where the descriptor is a terminal. Elsewhere (a file, a
// pipe) they wait in `done` until LINE_LIMIT bytes have come together (a write was a system call a line: 0.2 µs
// of the 0.3 a line of `puts` took). What a program can tell stays, and so they are written out
// - before the unfinished line, at every one of the events above;
// - before anything goes to the standard error (pa68_sys_flush), every descriptor's;
// - before the system is asked for input on any descriptor (pa68_sys_read) or to write to another one
//   (pa68_sys_write), before a call of a C function (compiled code calls pa68_sys_flush_done) and before the
//   main thread waits for such functions: there the program may wait, and whoever it waits for may wait for
//   what it wrote; and a C function may write to a descriptor itself. A program never waits with a line held;
// - before another descriptor of the same file is written, and before a file is opened by its name (pa68_sys_open:
//   it may be the same file, made again): the lines of a file stay in the order of the program.
// What moves is when another process sees the lines (PA68_OUT_LINES=1 in the environment: as they end), and
// where the system's refusal of a write to a descriptor that is open for writing shows (a full device): at the
// write that fills the block, at the close, or behind the program (`pa68_sys_flush_end`).
struct Line { fd: i32, id: (u64, u64), same: (u64, u64), buf: Vec<u8>, pos: usize, done: Vec<u8>, hold: bool, refused: i32, writable: bool }
const LINE_LIMIT: usize = 1 << 16;
/// How many descriptors hold finished lines back: compiled code looks at it before a call of a C function.
#[no_mangle]
pub static pa68_out_held: AtomicI32 = AtomicI32::new(0);
static LINES: std::sync::Mutex<Vec<Line>> = std::sync::Mutex::new(Vec::new());
static PENDING: AtomicI32 = AtomicI32::new(0);      // lines that hold something: a reader looks only when there are any
static AT_EXIT: std::sync::Once = std::sync::Once::new();

// (X260) Every thread takes LINES: a worker that is about to call a C function writes out what the program has printed. So a
// program may come to its end while another thread is in the system's write with the lock held, a write that would
// end with the process. The end does what it does in a program with one thread: it waits until the write returns,
// however long that is, and writes the rest behind it.
/// The process of which a thread is in a write under LINES, 0 where none is (the child of a fork has another number).
static WRITER: AtomicI32 = AtomicI32::new(0);
thread_local!(static HOLDS: std::cell::Cell<bool> = const { std::cell::Cell::new(false) });   // whether this thread has LINES
struct Held(std::sync::MutexGuard<'static, Vec<Line>>);
impl std::ops::Deref for Held { type Target = Vec<Line>; fn deref(&self) -> &Vec<Line> { &self.0 } }
impl std::ops::DerefMut for Held { fn deref_mut(&mut self) -> &mut Vec<Line> { &mut self.0 } }
impl Drop for Held { fn drop(&mut self) { holds_lines(false); } }
fn held(g: std::sync::MutexGuard<'static, Vec<Line>>) -> Held { holds_lines(true); Held(g) }
/// Never in place, and `not_grown` always: so the frames of `pa68_sys_write` and `put` are no larger than they must be. Where a
/// stack ends inside them the held lines are lost, so their size decides how often (tests/tools/ends-check.py reads it).
#[inline(never)]
fn holds_lines(on: bool) { HOLDS.with(|h| h.set(on)); }
fn lines() -> Held {
    loop {
        let ls = held(LINES.lock().unwrap_or_else(|e| e.into_inner()));
        if ENDS.load(Ordering::Relaxed) == 0 || !gives_way() { return ls; }
        drop(ls);
        std::thread::sleep(std::time::Duration::from_millis(2));
    }
}
/// (X260b) The process of which an end waits for LINES, 0 where none does: whoever takes them gives way to it. A program that
/// prints on and on would take them again at once, and what a failure of it says would come before the end's message.
static ENDS: AtomicI32 = AtomicI32::new(0);
#[cold]
#[inline(never)]   // (the frame of a print: see `holds_lines`)
fn gives_way() -> bool { ENDS.load(Ordering::Relaxed) == process() }

/// The end that comes first decides the status and the message, however long it waits for the lines: a later one, of another
/// thread, sleeps here until the process is gone. Not where this thread has the lock, for its write or otherwise: the first end
/// may be waiting for just that. The later one may have been interrupted with any other lock, and the first may need it behind
/// its lines (the C library's exit): so the sleep ends three seconds behind the last write, and the later end goes on.
/// ENDER: the process of which a thread has come to its end, below zero where that end does not leave through the C library's.
static ENDER: AtomicI32 = AtomicI32::new(0);
thread_local!(static ENDS_IT: std::cell::Cell<bool> = const { std::cell::Cell::new(false) });
fn claim(end: i32) {
    if ENDS_IT.with(|e| e.get()) || HOLDS.with(|h| h.get()) { return; }
    for _ in 0..3000 {
        loop {
            let e = ENDER.load(Ordering::Relaxed);
            if e.abs() != end.abs() && ENDER.compare_exchange(e, end, Ordering::Relaxed, Ordering::Relaxed).is_ok() { ENDS_IT.with(|e| e.set(true)); return; }
            std::thread::sleep(std::time::Duration::from_millis(1));
            if WRITER.load(Ordering::Relaxed) != end.abs() { break; }
        }
    }
}
/// The handler of the C library's exit, which one thread alone gets into: it claims the end where nobody has, and sleeps for
/// the one end that does not come through there as well.
extern "C" fn at_exit() { if ENDER.load(Ordering::Relaxed) != process() { claim(process()); } pa68_sys_flush_all(); }

/// LINES for an end of the program. None where nobody will give it back: this thread has it (a signal's handler, or storage
/// refused under the lock), or a thread that the child of a fork does not have. A holder that is in no write is through
/// at once, unless it waits for a lock that this thread was inside of when its signal came (the allocator's): three
/// seconds, for all ends together.
fn lines_at_end() -> Option<Held> {
    static LEFT: AtomicI32 = AtomicI32::new(3000);
    if HOLDS.with(|h| h.get()) { return None; }
    let got = loop {
        if let Ok(g) = LINES.try_lock() { break Some(held(g)); }
        let w = WRITER.load(Ordering::Relaxed);
        if w != process() && (w != 0 || LEFT.fetch_sub(1, Ordering::Relaxed) <= 0) { break None; }
        ENDS.store(process(), Ordering::Relaxed);
        std::thread::sleep(std::time::Duration::from_millis(1));
    };
    ENDS.store(0, Ordering::Relaxed);
    got
}
#[cfg(unix)]
fn process() -> i32 { std::process::id() as i32 }
#[cfg(target_os = "wasi")]
fn process() -> i32 { 1 }   // (one process, with one thread)

/// (W1) A descriptor's device and inode on WebAssembly, from wasi-libc's fstat: its struct stat begins with st_dev and st_ino
/// (two words of 64 bits, of 144 bytes in all; std's MetadataExt of WASI is not stable)
#[cfg(target_os = "wasi")]
fn dev_ino(fd: i32) -> Option<(u64, u64)> {
    extern "C" { fn fstat(fd: i32, st: *mut u64) -> i32; }
    let mut st = [0u64; 18];
    if fd < 0 || unsafe { fstat(fd, st.as_mut_ptr()) } != 0 { None } else { Some((st[0], st[1])) }
}
/// Which file a descriptor is: device and inode, (0, 0) when the system does not say.
#[cfg(target_os = "wasi")]
fn identity(fd: i32) -> (u64, u64) { dev_ino(fd).unwrap_or((0, 0)) }
#[cfg(unix)]
fn identity(fd: i32) -> (u64, u64) {
    use std::os::unix::fs::MetadataExt;
    if fd < 0 { return (0, 0); }
    let f = unsafe { File::from_raw_fd(fd) };
    let r = f.metadata().map(|m| (m.dev(), m.ino())).unwrap_or((0, 0));
    let _ = f.into_raw_fd();
    r
}

/// (X146, D73) Whether the system limits the size of a file (asked once a process).  A write beyond the limit comes
/// with the signal SIGXFSZ, whose default ends the program without a word (status 153 from a shell): where there
/// is a limit, the system layer holds the signal back around its own writes, so that the write fails with its error
/// (EFBIG, "File too large") and the program is told (F-transput), as the tools of the bootstrap stage do
/// (src/sysio/wholefile.c).  The numbers are x86-64 Linux's, the one system the runtime is built for.
#[cfg(unix)]
static SIZE_LIMITED: AtomicI32 = AtomicI32::new(0);   // 0: not asked yet, 1: limited, 2: not
#[cfg(target_os = "wasi")]
fn not_grown<T>(write: impl FnOnce() -> T) -> T { write() }   // (W1) WASI has no limit of a file's size and no signals
#[cfg(unix)]
fn size_limited() -> bool {
    let k = SIZE_LIMITED.load(Ordering::Relaxed);
    if k != 0 { return k == 1; }
    #[repr(C)] struct Rlimit { cur: u64, max: u64 }
    extern "C" { fn getrlimit(resource: i32, r: *mut Rlimit) -> i32; }
    let mut r = Rlimit { cur: u64::MAX, max: u64::MAX };
    let limited = unsafe { getrlimit(1, &mut r) } == 0 && r.cur != u64::MAX;   // RLIMIT_FSIZE; RLIM_INFINITY
    SIZE_LIMITED.store(if limited { 1 } else { 2 }, Ordering::Relaxed);
    limited
}

/// Runs a write with SIGXFSZ held back where the size of a file is limited; the signal that came with a write the
/// limit refused has been answered by that write's error and is taken away, unless the thread held the signal back
/// itself before (then what is pending stays for it).
#[cfg(unix)]
#[inline(always)]   // (the frame of `put`: see `holds_lines`)
fn not_grown<T>(write: impl FnOnce() -> T) -> T {
    if !size_limited() { return write(); }
    #[repr(C)] struct SigSet { bits: [u64; 16] }
    #[repr(C)] struct Timespec { s: i64, ns: i64 }
    extern "C" {
        fn sigemptyset(s: *mut SigSet) -> i32; fn sigaddset(s: *mut SigSet, n: i32) -> i32; fn sigismember(s: *const SigSet, n: i32) -> i32;
        fn pthread_sigmask(how: i32, s: *const SigSet, old: *mut SigSet) -> i32;
        fn sigtimedwait(s: *const SigSet, info: *mut u8, t: *const Timespec) -> i32;
    }
    const SIGXFSZ: i32 = 25; const SIG_BLOCK: i32 = 0; const SIG_SETMASK: i32 = 2;
    let mut grown = SigSet { bits: [0; 16] }; let mut before = SigSet { bits: [0; 16] };
    unsafe { sigemptyset(&mut grown); sigaddset(&mut grown, SIGXFSZ); pthread_sigmask(SIG_BLOCK, &grown, &mut before); }
    let r = write();
    let at_once = Timespec { s: 0, ns: 0 };
    unsafe {
        if sigismember(&before, SIGXFSZ) == 0 { while sigtimedwait(&grown, std::ptr::null_mut(), &at_once) > 0 {} }
        pthread_sigmask(SIG_SETMASK, &before, std::ptr::null_mut());
    }
    r
}

/// Writes bytes to the descriptor itself; id is the file's identity (device and inode, (0, 0) where it is not known):
/// (X151) the readers of that file whose bytes ahead the write touches take them for stale (`mark_put`).
fn put(fd: i32, id: (u64, u64), s: &[u8]) -> std::io::Result<()> {
    if s.is_empty() { return Ok(()); }
    mark_put(fd, id, s.len());
    let under = HOLDS.with(|h| h.get());   // (X260: what goes to the standard error is not)
    if under { WRITER.store(process(), Ordering::Relaxed); }
    IN_OUTPUT.with(|f| f.set(true));
    let r = not_grown(|| match fd {
        1 => { let mut o = std::io::stdout(); o.write_all(s).and_then(|_| o.flush()) }   // (X121) its own buffer's error too
        2 => std::io::stderr().write_all(s),
        _ => { let mut f = unsafe { File::from_raw_fd(fd) }; let r = f.write_all(s); let _ = f.into_raw_fd(); r }
    });
    IN_OUTPUT.with(|f| f.set(false));
    if under { WRITER.store(0, Ordering::Relaxed); }
    r
}

fn holds(l: &Line) -> bool { !l.buf.is_empty() || !l.done.is_empty() }
/// (X121, D73) A write of a line's held text that the system refused is kept with the line until the program is told of
/// it: at the next write of the descriptor, at its close, at the program's end (`pa68_sys_flush_end`).
fn note(l: &mut Line, r: std::io::Result<()>) {
    if let Err(e) = r { if l.refused == 0 { l.refused = e.raw_os_error().unwrap_or(5); } }
}
fn count_pending(ls: &[Line]) {
    PENDING.store(ls.iter().filter(|l| holds(l)).count() as i32, Ordering::Relaxed);
    pa68_out_held.store(ls.iter().filter(|l| !l.done.is_empty()).count() as i32, Ordering::Relaxed);
}

/// What is finished of a line (the line as it stands, and what ends it) is written, or, where the descriptor holds
/// finished lines back, kept until a block has come together.
fn finish(l: &mut Line, tail: &[u8]) -> std::io::Result<()> {
    if l.hold {
        l.done.extend_from_slice(&l.buf); l.done.extend_from_slice(tail);
        l.buf.clear(); l.pos = 0;
        if l.done.len() < LINE_LIMIT { return Ok(()); }
        let r = put(l.fd, l.same, &l.done);
        l.done.clear();
        r
    } else {
        let r = put(l.fd, l.same, &l.buf).and_then(|_| put(l.fd, l.same, tail));
        l.buf.clear(); l.pos = 0;
        r
    }
}

/// Writes out the finished lines that are held back, of every descriptor.
fn write_done(ls: &mut Vec<Line>) { for l in ls.iter_mut() { let r = put(l.fd, l.same, &l.done); l.done.clear(); note(l, r); } }

/// Writes out what a descriptor holds: the finished lines, then the line as far as it stands; nothing of it can be
/// stepped back into afterwards.
fn write_out(l: &mut Line) -> std::io::Result<()> {
    let r = put(l.fd, l.same, &l.done).and_then(|_| put(l.fd, l.same, &l.buf));
    l.done.clear();
    l.buf.clear(); l.pos = 0;
    if l.fd == 1 { IN_OUTPUT.with(|f| f.set(true)); let _ = std::io::stdout().flush(); IN_OUTPUT.with(|f| f.set(false)); }
    r
}

fn line_of(ls: &mut Vec<Line>, fd: i32) -> usize {
    if let Some(k) = ls.iter().position(|l| l.fd == fd) { return k; }
    AT_EXIT.call_once(|| { extern "C" { fn atexit(f: extern "C" fn()) -> i32; } unsafe { atexit(at_exit); } });
    // (X76) finished lines wait where the descriptor is one that can be written and is no terminal, unless the environment
    // asks for every line as it ends. A descriptor that is not open, or not for writing, holds nothing back: a write
    // to it fails at the write, as it did
    extern "C" { fn isatty(fd: i32) -> i32; }
    let how = access_mode(fd);                                  // -1 for no descriptor, else the access mode
    let as_they_end = std::env::var_os("PA68_OUT_LINES").map_or(false, |v| v != "0");
    let writable = how == 1 || how == 2;   // (X151: the access 3 is neither)
    let hold = writable && unsafe { isatty(fd) } == 0 && !as_they_end;
    let same = identity(fd);
    // (X151) the standard output's line too has its file's identity (it had none): a read of that file through another
    // descriptor writes it out first
    ls.push(Line { fd, id: same, same, buf: Vec::new(), pos: 0, done: Vec::new(), hold, refused: 0, writable });
    ls.len() - 1
}

/// How a descriptor may be used: 0 reading, 1 writing, 2 both, 3 neither; -1 for no descriptor.  (F_GETFL; the low two bits on
/// Linux, WASI's own flags on WebAssembly: O_RDONLY 0x04000000, O_WRONLY 0x10000000 of wasi-libc's fcntl.h)
fn access_mode(fd: i32) -> i32 {
    extern "C" { fn fcntl(fd: i32, cmd: i32, ...) -> i32; }
    let how = unsafe { fcntl(fd, 3) };
    if how < 0 { return -1; }
    #[cfg(target_os = "wasi")]
    { let (r, w) = (how & 0x04000000 != 0, how & 0x10000000 != 0); return if r && w { 2 } else if w { 1 } else if r { 0 } else { 3 }; }
    #[cfg(unix)]
    { how & 3 }
}

fn char_len(lead: u8) -> usize { if lead < 0x80 { 1 } else if lead < 0xE0 { 2 } else if lead < 0xF0 { 3 } else { 4 } }
fn ends_line(b: u8) -> bool { b == b'\n' || b == 0x0c }

/// Puts bytes into the line of a descriptor. Behind the end of the line they are appended, and what a newline or a
/// form feed ends is written out; before the end every character takes the place of the one that stands there, (X255) a
/// newline or a form feed as every other: the prelude's `newline` and `newpage`, which end the whole line, step to its
/// end first (`pa68_sys_forward`).
fn line_write(l: &mut Line, s: &[u8]) -> std::io::Result<()> {
    let mut at = 0;
    while at < s.len() && l.pos < l.buf.len() {
        let n = char_len(s[at]).min(s.len() - at);
        let old = char_len(l.buf[l.pos]).min(l.buf.len() - l.pos);
        l.buf.splice(l.pos..l.pos + old, s[at..at + n].iter().copied());
        l.pos += n; at += n;
    }
    let rest = &s[at..];
    if rest.is_empty() { return Ok(()); }
    match rest.iter().rposition(|&b| ends_line(b)) {
        Some(k) => {
            let r = finish(l, &rest[..=k]);
            let a = append(l, &rest[k + 1..]);
            r?;
            a
        }
        None => append(l, rest),
    }
}

/// Appends characters at the end of a line.  (The review of X241, F4) The line is written out unfinished at the character
/// that takes it beyond LINE_LIMIT bytes, whatever pieces a write comes in (a string is given in pieces of 4 KiB): what
/// follows in the same write begins the line anew and can be stepped back into, as on the reference interpreter.  A
/// character taking the place of another never writes the line out (until X241's review the test stood behind every
/// write, so that what a line kept depended on where the pieces of a long string ended).
fn append(l: &mut Line, s: &[u8]) -> std::io::Result<()> {
    let mut s = s;
    while !s.is_empty() && l.buf.len() + s.len() > LINE_LIMIT {
        let mut end = LINE_LIMIT.saturating_sub(l.buf.len()) + 1;   // through the byte beyond the limit, and its character's rest
        while end < s.len() && s[end] & 0xC0 == 0x80 { end += 1; }
        l.buf.extend_from_slice(&s[..end]); l.pos = l.buf.len();
        write_out(l)?;
        s = &s[end..];
    }
    l.buf.extend_from_slice(s); l.pos = l.buf.len();
    Ok(())
}

/// Steps the write position of a descriptor back by up to n characters in its current line, not behind what has
/// been written out; yields the number of steps taken.
#[no_mangle]
pub extern "C" fn pa68_sys_back(fd: i32, n: i64) -> i64 {
    let mut ls = lines();
    let Some(k) = ls.iter().position(|l| l.fd == fd) else { return 0 };
    let l = &mut ls[k];
    let mut steps = 0;
    while steps < n && l.pos > 0 {
        l.pos -= 1;
        while l.pos > 0 && l.buf[l.pos] & 0xC0 == 0x80 { l.pos -= 1; }
        steps += 1;
    }
    steps
}

/// (X241) Steps the write position of a descriptor forward by up to n characters in its current line, not beyond what the
/// line holds (RR 10.3.1.6.a: `space` before the logical end only moves on); yields the number of steps taken. Where
/// the line has been written out meanwhile it holds nothing, and no step is taken.
#[no_mangle]
pub extern "C" fn pa68_sys_forward(fd: i32, n: i64) -> i64 {
    let mut ls = lines();
    let Some(k) = ls.iter().position(|l| l.fd == fd) else { return 0 };
    let l = &mut ls[k];
    let mut steps = 0;
    while steps < n && l.pos < l.buf.len() {
        l.pos += char_len(l.buf[l.pos]).min(l.buf.len() - l.pos);
        steps += 1;
    }
    steps
}

/// Writes out every unfinished line (the end of the program; registered with the C library's exit as well).
#[no_mangle]
pub extern "C" fn pa68_sys_flush_all() {
    if IN_OUTPUT.with(|f| f.get()) { return; }
    let Some(mut ls) = lines_at_end() else { return };
    for l in ls.iter_mut() { if holds(l) { let r = write_out(l); note(l, r); } }
    count_pending(&ls);
    drop(ls);
    IN_OUTPUT.with(|f| f.set(true)); let _ = std::io::stdout().flush(); IN_OUTPUT.with(|f| f.set(false));
}

/// (X121, D73) The end of a program's run: writes out what every descriptor holds and answers the first write that the
/// system refused, now or earlier without the program being told: its descriptor, the least where there are more (X255: the
/// one the reference interpreter tells), and its error number in `code`; -1 where everything was taken. A refusal is told
/// once.
#[no_mangle]
pub extern "C" fn pa68_sys_flush_end(code: *mut i32) -> i32 {
    if IN_OUTPUT.with(|f| f.get()) { return -1; }
    claim(process());
    let Some(mut ls) = lines_at_end() else { return -1 };
    for l in ls.iter_mut() { if holds(l) { let r = write_out(l); note(l, r); } }
    let mut fd = -1;
    for l in ls.iter_mut() {
        if l.refused != 0 && (fd < 0 || l.fd < fd) { fd = l.fd; if !code.is_null() { unsafe { *code = program_errno(l.refused); } } }
        l.refused = 0;
    }
    count_pending(&ls);
    fd
}

/// (X76) Writes out the finished lines that are held back: before a call of a C function (it may write to a descriptor
/// itself, or wait for an answer to what the program wrote), before the system is asked for input, before the main
/// thread waits for the functions the constituents of a parallel clause are in. The unfinished lines stay.
#[no_mangle]
pub extern "C" fn pa68_sys_flush_done() {
    if pa68_out_held.load(Ordering::Relaxed) == 0 { return; }          // nothing held: no lock is taken
    let _errno = gc::KeptErrno::here();   // (X267) the write stands before a call of a C function, which may be the read of errno
    let mut ls = lines();
    write_done(&mut ls);
    count_pending(&ls);
}

/// Before a descriptor is read, sized or positioned: the unfinished lines of the same file are written out, so
/// that the reader finds them; before the standard input is read, the standard output's (a prompt), also where the
/// standard input's file is read through a descriptor of its own (X151: /dev/stdin by its name).
#[no_mangle]
pub extern "C" fn pa68_sys_before_read(fd: i32) { before_read_of(fd, None) }
/// The same, where the caller knows the file's identity (the reader of the descriptor).
fn before_read_of(fd: i32, known: Option<(u64, u64)>) {
    if PENDING.load(Ordering::Relaxed) == 0 { return; }
    let mut ls = lines();
    let id = if fd == 0 { stdin_id() } else {
        match known { Some(id) => id, None => match ls.iter().find(|l| l.fd == fd) { Some(l) => l.id, None => identity(fd) } }
    };
    if fd == 0 || (id != (0, 0) && id == stdin_id()) {
        if let Some(l) = ls.iter_mut().find(|l| l.fd == 1) { if !l.buf.is_empty() { let r = write_out(l); note(l, r); } }
    }
    if fd != 0 {
        for l in ls.iter_mut() {
            if holds(l) && (l.fd == fd || (id != (0, 0) && l.id == id)) { let r = write_out(l); note(l, r); }
        }
    }
    count_pending(&ls);
}

/// Writes bytes to a descriptor (into its current line, the standard error at once); yields the count or -1.
#[no_mangle]
pub extern "C" fn pa68_sys_write(fd: i32, p: *const u8, n: usize) -> i64 {
    let s = bytes(p, n);
    if fd >= 3 { back_to_place(fd); }   // (X151) a write lands where the program has read to, not where its reader has read ahead
    let r = if fd == 2 || fd < 0 { put(fd, (0, 0), s) } else {
        let mut ls = lines();
        let k = line_of(&mut ls, fd);
        if pa68_out_held.load(Ordering::Relaxed) > 0 {
            // (X76) what other descriptors hold back goes out first where it could be told: those of the same file (the order of
            // its lines), and all of them where this call may ask the system to write (the program may wait there for a
            // reader that waits for one of those lines)
            let (same, asks) = { let l = &ls[k]; (l.same, !l.hold || l.done.len() + l.buf.len() + s.len() >= LINE_LIMIT) };
            for (j, l) in ls.iter_mut().enumerate() { if j != k && (asks || l.same == same) { let r = put(l.fd, l.same, &l.done); l.done.clear(); note(l, r); } }
        }
        let r = if fd >= 3 && !ls[k].writable {   // (X151) not open for writing: nothing is taken
            Err(raw_error(9))
        } else if ls[k].refused != 0 {   // (X121) a refusal of this descriptor's held text that nobody was told of: told here
            let e = std::io::Error::from_raw_os_error(ls[k].refused); ls[k].refused = 0; Err(e)
        } else { line_write(&mut ls[k], s) };
        count_pending(&ls);
        r
    };
    match r { Ok(()) => n as i64, Err(e) => { set_errno(&e); -1 } }
}

/// Writes out the unfinished line of a descriptor (the standard output's before anything goes to the standard
/// error, and after an input of a session).
#[no_mangle]
pub extern "C" fn pa68_sys_flush(fd: i32) {
    if fd == 2 { IN_OUTPUT.with(|f| f.set(true)); let _ = std::io::stderr().flush(); IN_OUTPUT.with(|f| f.set(false)); return; }
    let mut ls = lines();
    write_done(&mut ls);                                   // (X76) nothing finished is held back anywhere when something goes to the standard error
    if let Some(l) = ls.iter_mut().find(|l| l.fd == fd) { if !l.buf.is_empty() { let r = write_out(l); note(l, r); } }
    count_pending(&ls);
    drop(ls);
    if fd == 1 { IN_OUTPUT.with(|f| f.set(true)); let _ = std::io::stdout().flush(); IN_OUTPUT.with(|f| f.set(false)); }
}

/// (X145, D77) `flush` of the prelude: writes out the finished lines that `fd` holds back and its unfinished line
/// (`write_out`, which flushes the C library's buffer of the standard output too), which is then not stepped back into (the lines of other descriptors of the same file were written out before
/// this one's were taken, X76); answers 0, or -1 with the error number set where the system refused a write of
/// `fd`'s text, now or earlier without the program being told (X121: the refusal is told once).
#[no_mangle]
pub extern "C" fn pa68_sys_flush_fd(fd: i32) -> i32 {
    let mut ls = lines();
    let mut refused = 0;
    if let Some(l) = ls.iter_mut().find(|l| l.fd == fd) {
        if holds(l) { let r = write_out(l); note(l, r); }
        refused = l.refused; l.refused = 0;
    }
    count_pending(&ls);
    drop(ls);
    if refused != 0 { set_errno(&std::io::Error::from_raw_os_error(refused)); -1 } else { 0 }
}

/// Ends the program from a signal handler (the machine stack is exhausted: rt/c/pa68par.c) with a message and a
/// status. What the descriptors still hold is written first, unless this thread was inside an output call when the
/// signal came; (X260) behind what another thread is writing, and no other thread writes or ends the program from
/// then on: the lock is kept. Nothing else of an orderly end is done: the thread may hold any lock
/// of the runtime or of the C library. (X203b, F6) So nothing here allocates or waits for such a lock: the held text is written by the
/// system's write itself, and std's standard output is not asked (the layer flushes it behind every write it makes, so
/// it holds nothing; its first use allocates its buffer, and the thread may have been inside the allocator: the end
/// waited there for the allocator's lock). A file-size limit's signal is held back as at every write of the layer.
#[no_mangle]
pub extern "C" fn pa68_sys_exit_now(code: i32, p: *const u8, n: usize) -> ! {
    extern "C" { fn _exit(code: i32) -> !; }
    pa68_sys_end_now(p, n);
    unsafe { _exit(code) }
}
/// (X267) The same end but for its last step, which is the caller's: the handler of a fault in a C function writes the lines and
/// its message here and then lets the signal end the process (rt/c/pa68ffi.c, `pa_x_fault_end`).
#[no_mangle]
pub extern "C" fn pa68_sys_end_now(p: *const u8, n: usize) {
    #[cfg(unix)]
    extern "C" {
        fn write(fd: i32, p: *const std::ffi::c_void, n: usize) -> isize;
        fn sigemptyset(s: *mut [u64; 16]) -> i32; fn sigaddset(s: *mut [u64; 16], n: i32) -> i32;
        fn pthread_sigmask(how: i32, s: *const [u64; 16], old: *mut [u64; 16]) -> i32;
    }
    ENDING.store(true, Ordering::Relaxed);   // (X151) the readers are not marked (mark_written): this thread may hold their lock
    #[cfg(target_os = "wasi")]
    extern "C" { fn write(fd: i32, p: *const std::ffi::c_void, n: usize) -> isize; }
    #[cfg(unix)]
    let mut set = [0u64; 16];
    #[cfg(unix)]
    unsafe { sigemptyset(&mut set); sigaddset(&mut set, 25); pthread_sigmask(0, &set, std::ptr::null_mut()); }   // SIGXFSZ, SIG_BLOCK
    let all = |fd: i32, b: &[u8]| { let mut k = 0; while k < b.len() { let r = unsafe { write(fd, b[k..].as_ptr() as *const std::ffi::c_void, b.len() - k) };
        if r > 0 { k += r as usize; } else if r == 0 || std::io::Error::last_os_error().raw_os_error() != Some(4) { break; } } };   // (EINTR)
    claim(-process());
    let ls = if IN_OUTPUT.with(|f| f.get()) { None } else { lines_at_end() };   // (X260: not given back)
    WRITER.store(process(), Ordering::Relaxed);
    if let Some(ls) = &ls { for l in ls.iter() { all(l.fd, &l.done); all(l.fd, &l.buf); } }
    std::mem::forget(ls);
    unsafe { let _ = write(2, p as *const std::ffi::c_void, n); }
    let f = AT_NOW.load(Ordering::SeqCst);
    if f != 0 { let f: extern "C" fn() = unsafe { std::mem::transmute(f as usize) }; f(); }
}
/// (V11) What `pa68_sys_end_now` calls behind its message: the pool sets it where the list of devices has the word `verify`
/// (rt/c/pa68vec_told.h), which is told at this end too.  It takes no lock and asks for no storage.  None: nothing.
static AT_NOW: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub extern "C" fn pa68_sys_at_now(f: Option<extern "C" fn()>) { AT_NOW.store(f.map_or(0, |f| f as usize as u64), Ordering::SeqCst); }

/// (X196) What the runtime's aborts at a fault of its own call first (abort_at_fault): the scheduler of shared memory sets it
/// where it writes a log (log_end_abort in rt/c/pa68vec_sched.c: the log ends behind the line being written, so that the
/// abort cuts no line).  None: nothing.  Never called from a signal handler.
static BEFORE_ABORT: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub extern "C" fn pa68_sys_before_abort(f: Option<extern "C" fn()>) { BEFORE_ABORT.store(f.map_or(0, |f| f as usize as u64), Ordering::SeqCst); }
pub(crate) fn abort_at_fault() -> ! {
    let f = BEFORE_ABORT.load(Ordering::SeqCst);
    if f != 0 { let f: extern "C" fn() = unsafe { std::mem::transmute(f as usize) }; f(); }
    std::process::abort()
}

// ---- input ----

// (X151) The reader of a descriptor that the program reads.  It is made at the first read of the descriptor, and it
// takes what the descriptor has when it is asked: one read of the system each time it needs more bytes for the
// characters or the line it is asked for (a pipe answers with what has come, a file with a block of WINDOW bytes), never
// to the end of the file.  Until X151 the first read took everything there was (a line from a named pipe came when its
// writer closed the pipe) and the bytes of the whole file stayed.  What it has read and the program has not taken
// stands in its window.  Characters are counted as the runtime's decoder takes them (rt/c/pa68rt.h pa_utf8_unit): a
// well-formed sequence of UTF-8, or the maximal subpart of an ill-formed one, each one character (`unit_at`).
// The descriptors of one file that cannot be positioned (a pipe, a named pipe, a terminal, a socket) share one reader:
// what one of them has read ahead is there for the others (two descriptors of one named pipe read by turns, the
// standard input and /dev/stdin by turns).  The standard input's reader takes its bytes through std's buffer of
// descriptor 0 (X115: the compiled session reads its own lines through that buffer, pa68_sys_read of descriptor 0,
// which takes what this reader holds first).
// What the window of a file that can be positioned holds is the file as it was when it was read.  Where the program
// writes bytes of that file that a window holds ahead (`put` asks the descriptor where it writes, `mark_put`) or makes
// the file anew (an open that truncates), the reader gives up what it holds ahead at its next fetch and sets its
// descriptor back to the program's place: it reads what the file holds there now, as a read of the system at every
// character would.  A pipe's bytes are never given up: they have been taken from the pipe.
// A descriptor that is read and written (the GNU layer's fopen with both): one place for both, the program's.  A write
// sets the descriptor back first where its reader holds bytes ahead (`back_to_place`), and a fetch writes the
// descriptor's held lines out first (`before_read_of`); a seek starts from the program's place.
// The locks: LINES before READERS, never the other way; a reader's window is locked with neither held, and it holds
// LINES and READERS inside it (the flush before a read, the marks of `put`); nothing locks a window inside LINES.
struct Reader { fd: i32, id: (u64, u64), place: bool, stdin: bool, written: AtomicBool, lo: AtomicU64, hi: AtomicU64,
                window: std::sync::Mutex<Window> }
/// buf[at..] is not taken yet; base is the file's offset of buf[0] (a reader that can be positioned).  `found` bytes
/// answer the last call, which asked for found_n characters (0: a line) at found_at and had no room for them: a call
/// that asks the same at the same place takes them without counting again; any other call counts afresh.
struct Window { buf: Vec<u8>, at: usize, base: u64, found: usize, found_n: i64, found_at: usize }
const WINDOW: usize = 1 << 16;
static READERS: std::sync::Mutex<Vec<(i32, std::sync::Arc<Reader>)>> = std::sync::Mutex::new(Vec::new());
static NREADERS: AtomicI32 = AtomicI32::new(0);
/// Counts the changes of READERS: the reader a thread asked for last is taken again without the lock while it is the same.
static EPOCH: AtomicU64 = AtomicU64::new(1);
static ENDING: AtomicBool = AtomicBool::new(false);
static STDIN_ID: std::sync::OnceLock<(u64, u64)> = std::sync::OnceLock::new();
/// Whether the reader of a descriptor below AHEAD_FDS holds bytes beyond the program's place: a write looks here
/// before it asks for the reader (a descriptor beyond is always asked), which sets the descriptor back where it can.
const AHEAD_FDS: usize = 1024;
static AHEAD: [AtomicBool; AHEAD_FDS] = [const { AtomicBool::new(false) }; AHEAD_FDS];

extern "C" { fn lseek(fd: i32, off: i64, whence: i32) -> i64; fn read(fd: i32, buf: *mut std::ffi::c_void, n: usize) -> isize; }

fn readers() -> std::sync::MutexGuard<'static, Vec<(i32, std::sync::Arc<Reader>)>> { READERS.lock().unwrap_or_else(|e| e.into_inner()) }
fn window(r: &Reader) -> std::sync::MutexGuard<'_, Window> { r.window.lock().unwrap_or_else(|e| e.into_inner()) }
fn set_ahead(fd: i32, ahead: bool) { if fd >= 0 && (fd as usize) < AHEAD_FDS { AHEAD[fd as usize].store(ahead, Ordering::Relaxed); } }
/// The standard input's file (asked once a process).
fn stdin_id() -> (u64, u64) { *STDIN_ID.get_or_init(|| identity(0)) }
/// The window's bytes ahead as offsets of the file, for the marks of `put` (a reader that can be positioned).
fn publish(r: &Reader, w: &Window) {
    if r.place { r.lo.store(w.base + w.at as u64, Ordering::Release); r.hi.store(w.base + w.buf.len() as u64, Ordering::Release); }
}

fn find_reader(fd: i32) -> Option<std::sync::Arc<Reader>> {
    if NREADERS.load(Ordering::Relaxed) == 0 { return None; }
    readers().iter().find(|(f, _)| *f == fd).map(|(_, r)| r.clone())
}
// The reader that a thread asked for last, with the count of READERS' changes then (a fetch takes from it without the
// readers' lock while the count is the same: a character read by fgetc cost twice what it does with the lock and a count
// of references at every call).
thread_local!(static LAST: std::cell::RefCell<Option<(i32, u64, std::sync::Arc<Reader>)>> = const { std::cell::RefCell::new(None) });
/// The reader of a descriptor, made at its first read: whether it can be positioned is whether the system tells its
/// place (the standard input's never: it is read through std's buffer).  A descriptor of a file that cannot be
/// positioned takes the reader that another descriptor of that file has, the standard input's included.
fn reader_of(fd: i32) -> std::sync::Arc<Reader> {
    let mut rs = readers();
    let r = match rs.iter().find(|(f, _)| *f == fd) {
        Some((_, r)) => r.clone(),
        None => {
            let at = if fd == 0 { -1 } else { unsafe { lseek(fd, 0, 1) } };
            let place = at >= 0;
            let id = if fd == 0 { stdin_id() } else { identity(fd) };
            let shared = if place || id == (0, 0) { None } else { rs.iter().find(|(_, r)| !r.place && r.id == id).map(|(_, r)| r.clone()) };
            let r = shared.unwrap_or_else(|| {
                let stdin = fd == 0 || (!place && id != (0, 0) && id == stdin_id());
                std::sync::Arc::new(Reader { fd, id, place, stdin, written: AtomicBool::new(false), lo: AtomicU64::new(0), hi: AtomicU64::new(0),
                                             window: std::sync::Mutex::new(Window { buf: Vec::new(), at: 0, base: at.max(0) as u64, found: 0, found_n: 0, found_at: 0 }) })
            });
            rs.push((fd, r.clone()));
            NREADERS.store(rs.len() as i32, Ordering::Relaxed);
            EPOCH.fetch_add(1, Ordering::AcqRel);
            r
        }
    };
    let epoch = EPOCH.load(Ordering::Acquire);
    drop(rs);
    LAST.with(|c| *c.borrow_mut() = Some((fd, epoch, r.clone())));
    r
}
/// A descriptor closed, or opened anew under its number: its reader goes with what it held (a reader that other
/// descriptors of its file share stays theirs).
fn drop_reader(fd: i32) {
    if NREADERS.load(Ordering::Relaxed) == 0 { return; }
    let mut rs = readers();
    rs.retain(|(f, _)| *f != fd);
    NREADERS.store(rs.len() as i32, Ordering::Relaxed);
    EPOCH.fetch_add(1, Ordering::AcqRel);
    set_ahead(fd, false);
}
/// Bytes lo to hi of the file id have been given to the system (or the file made anew: 0 to the end): what a reader of
/// the file holds ahead there is stale.  Not where the program is ended from a signal handler (pa68_sys_exit_now):
/// nobody reads afterwards, and the thread may hold the readers' lock.
fn mark_written(id: (u64, u64), lo: u64, hi: u64) {
    if id == (0, 0) || NREADERS.load(Ordering::Relaxed) == 0 || ENDING.load(Ordering::Relaxed) { return; }
    for (_, r) in readers().iter() {   // (a reader that cannot be positioned publishes no window: lo = hi = 0, never marked)
        if r.id == id && lo < r.hi.load(Ordering::Acquire) && hi > r.lo.load(Ordering::Acquire) { r.written.store(true, Ordering::Release); }
    }
}
/// n bytes are about to be given to the system through fd, of the file id: the readers whose bytes ahead they touch are
/// marked.  Where the descriptor writes is asked of it only where a reader of the file holds bytes ahead; one the system
/// tells no place of may write anywhere.  (A descriptor that appends writes at the end, behind every window, wherever
/// its place stands: a window its place lies in is given up needlessly, never one that is written kept.)
fn mark_put(fd: i32, id: (u64, u64), n: usize) {
    if id == (0, 0) || NREADERS.load(Ordering::Relaxed) == 0 || ENDING.load(Ordering::Relaxed) { return; }
    let held = readers().iter().any(|(_, r)| r.id == id && r.lo.load(Ordering::Acquire) < r.hi.load(Ordering::Acquire));
    if !held { return; }
    let at = unsafe { lseek(fd, 0, 1) };
    if at < 0 { mark_written(id, 0, u64::MAX) } else { mark_written(id, at as u64, at as u64 + n as u64) }
}
/// What the window holds ahead is given up and the descriptor set back to the program's place (a descriptor that
/// can be positioned).
fn give_up_ahead(r: &Reader, w: &mut Window) {
    let ahead = w.buf.len() - w.at;
    if ahead > 0 { unsafe { lseek(r.fd, -(ahead as i64), 1) }; }
    w.base += w.at as u64;
    w.buf.clear(); w.at = 0; w.found = 0;
    publish(r, w);
    set_ahead(r.fd, false);
}
/// Before the program writes to a descriptor that it also reads: the descriptor stands at the program's place.
fn back_to_place(fd: i32) {
    if fd >= 0 && (fd as usize) < AHEAD_FDS && !AHEAD[fd as usize].load(Ordering::Relaxed) { return; }
    if let Some(r) = find_reader(fd) { if r.place { let mut w = window(&r); give_up_ahead(&r, &mut w); } }
}
/// One read of the system into the window behind what it holds, through fd (or std's buffer of the standard input):
/// 1 where it brought bytes, 0 at the end (now), -1 where the system refused it (its error number is kept).  The program
/// may wait here for an answer to what it wrote: that goes out first.
fn more(r: &Reader, w: &mut Window, fd: i32) -> i32 {
    pa68_sys_flush_done();
    if r.place && w.buf.is_empty() { let at = unsafe { lseek(fd, 0, 1) }; if at >= 0 { w.base = at as u64; } }   // (a write through fd may have moved it)
    if w.buf.capacity() - w.buf.len() < WINDOW { w.buf.reserve(WINDOW); }
    loop {
        let len = w.buf.len();
        let room = w.buf.capacity() - len;
        let k = if r.stdin {
            w.buf.resize(len + room, 0);
            let got = std::io::stdin().read(&mut w.buf[len..]);
            w.buf.truncate(len);
            match got { Ok(k) => k as isize, Err(e) => { if e.kind() == std::io::ErrorKind::Interrupted { continue; } set_errno(&e); return -1; } }
        } else { unsafe { read(fd, w.buf.as_mut_ptr().add(len) as *mut std::ffi::c_void, room) } };
        if k > 0 { unsafe { w.buf.set_len(len + k as usize) }; publish(r, w); return 1; }
        if k == 0 { return 0; }
        let e = std::io::Error::last_os_error();
        if e.kind() == std::io::ErrorKind::Interrupted { continue; }
        set_errno(&e);
        return -1;
    }
}
/// The bytes of the character of UTF-8 that begins at b[i], as the runtime's decoder takes them (rt/c/pa68rt.h
/// pa_utf8_unit: the Unicode Standard's well-formed sequences, an ill-formed one taken as its maximal subpart, which is
/// one character, U+FFFD); None where the bytes end before that can be told.
fn unit_at(b: &[u8], i: usize) -> Option<usize> {
    let (len, mut lo, mut hi): (usize, u8, u8) = match b[i] {
        0x00..=0x7F => return Some(1),
        0xC2..=0xDF => (2, 0x80, 0xBF), 0xE0 => (3, 0xA0, 0xBF), 0xE1..=0xEC | 0xEE..=0xEF => (3, 0x80, 0xBF), 0xED => (3, 0x80, 0x9F),
        0xF0 => (4, 0x90, 0xBF), 0xF1..=0xF3 => (4, 0x80, 0xBF), 0xF4 => (4, 0x80, 0x8F), _ => return Some(1),
    };
    for j in 1..len {
        if i + j >= b.len() { return None; }
        if b[i + j] < lo || b[i + j] > hi { return Some(j); }
        lo = 0x80; hi = 0xBF;
    }
    Some(len)
}

/// (X151) The bytes of the next n characters (n > 0), or of the next line through its newline (n <= 0), of a
/// descriptor as far as there are: copied to buf where they fit in cap bytes and taken; yields their number.  More
/// than cap: nothing is taken, and a call with the same n and room for them takes them without counting again.  0 at
/// the end, where a read finds nothing now (another descriptor may write behind it); -1 where nothing was read and the
/// system refused the read (its error number is kept).  A descriptor that cannot be positioned may make the call wait:
/// with may_wait 0 such a call yields -2 where it would have to read or where another call is inside a read of the
/// same reader, and takes nothing (the caller makes the call a wait, rt/c/pa68rt.h pa_fd_take, and asks again with 1).
#[no_mangle]
pub extern "C" fn pa68_sys_get(fd: i32, n: i64, buf: *mut u8, cap: usize, may_wait: i32) -> i64 {
    // (the reader asked for last is used where it stands: no count of references is taken at every call)
    let last = LAST.with(|c| match c.borrow().as_ref() {
        Some((f, e, r)) if *f == fd && *e == EPOCH.load(Ordering::Acquire) => { before_read_of(fd, Some(r.id)); Some(take_from(r, fd, n, buf, cap, may_wait)) }
        _ => None,
    });
    if let Some(k) = last { return k; }
    let r = reader_of(fd);
    before_read_of(fd, Some(r.id));   // an unfinished line of the same file is written out first: the reader finds it
    take_from(&r, fd, n, buf, cap, may_wait)
}
fn take_from(r: &Reader, fd: i32, n: i64, buf: *mut u8, cap: usize, may_wait: i32) -> i64 {
    // a reader that may wait is locked only inside the caller's wait: another constituent may be in a read of it
    let mut w = if r.place || may_wait != 0 { window(r) } else {
        match r.window.try_lock() { Ok(g) => g, Err(std::sync::TryLockError::Poisoned(e)) => e.into_inner(), Err(std::sync::TryLockError::WouldBlock) => return -2 }
    };
    if r.written.load(Ordering::Acquire) && r.written.swap(false, Ordering::AcqRel) { give_up_ahead(r, &mut w); }   // (marked only where it can be positioned: mark_written)
    let asked = n.max(0);
    let mut failed = false;
    let len = if w.found > 0 && w.found_n == asked && w.found_at == w.at { w.found } else {
        w.found = 0;
        if w.at > 0 && (w.at == w.buf.len() || w.at >= WINDOW) { let at = w.at; w.buf.drain(..at); w.base += at as u64; w.at = 0; }
        let (mut stop, mut chars) = (w.at, 0i64);
        loop {
            let done = if n > 0 {
                while chars < n && stop < w.buf.len() { match unit_at(&w.buf, stop) { Some(k) => { stop += k; chars += 1; } None => break } }
                chars >= n
            } else {
                match w.buf[stop..].iter().position(|&b| b == b'\n') { Some(k) => { stop += k + 1; true } None => { stop = w.buf.len(); false } }
            };
            if done { break; }
            if !r.place && may_wait == 0 { return -2; }
            let got = more(r, &mut w, fd);
            if got <= 0 { stop = w.buf.len(); failed = got < 0 && stop == w.at; break; }   // the end now: what is there (a character cut by the end is one)
        }
        stop - w.at
    };
    if len > cap { w.found = len; w.found_n = asked; w.found_at = w.at; return len as i64; }
    if len > 0 { unsafe { std::ptr::copy_nonoverlapping(w.buf.as_ptr().add(w.at), buf, len) }; }
    w.at += len; w.found = 0;
    publish(r, &w);
    set_ahead(fd, w.at < w.buf.len());
    if failed { -1 } else { len as i64 }
}
/// (X151) The bytes that the standard input's reader holds ahead, taken first where descriptor 0 is read byte-wise
/// (pa68_sys_read: the compiled session's own lines); None where it holds none.
fn take_stdin_held(buf: *mut u8, n: usize) -> Option<i64> {
    if NREADERS.load(Ordering::Relaxed) == 0 || n == 0 { return None; }
    let r = readers().iter().find(|(_, r)| r.stdin).map(|(_, r)| r.clone())?;
    let mut w = window(&r);
    let ahead = w.buf.len() - w.at;
    if ahead == 0 { return None; }
    let k = ahead.min(n);
    unsafe { std::ptr::copy_nonoverlapping(w.buf.as_ptr().add(w.at), buf, k) };
    w.at += k; w.found = 0;
    Some(k as i64)
}

/// (X151) Whether an open of the file of that name may wait: a named pipe waits for its other end.
#[no_mangle]
pub extern "C" fn pa68_sys_open_waits(path: *const u8, len: usize) -> i32 {
    #[cfg(target_os = "wasi")]
    { let _ = (path, len); return 0; }   // (W1) WASI has no named pipe
    #[cfg(unix)]
    use std::os::unix::fs::FileTypeExt;
    #[cfg(unix)]
    let name = String::from_utf8_lossy(bytes(path, len)).into_owned();
    #[cfg(unix)]
    std::fs::metadata(&name).map_or(0, |m| m.file_type().is_fifo() as i32)
}

/// (X151) What a descriptor is, for the reference interpreter built by PA/68 (src/sysio/hosttext_pa68.a68
/// descriptor_key, descriptor_access; the bootstrap stage asks src/sysio/wholefile.c pa68_whole_identity): which 1 its
/// device, 2 its inode, 3 how it may be used (0 reading, 1 writing, 2 both, 3 neither), 4 whether it is a terminal (1, else
/// 0); -1 where the system does not say.
#[no_mangle]
pub extern "C" fn pa68_sys_fd_identity(fd: i64, which: i64) -> i64 {
    #[cfg(unix)]
    use std::os::unix::fs::MetadataExt;
    if fd < 0 || fd > i32::MAX as i64 { return -1; }
    if which == 3 { return access_mode(fd as i32) as i64; }   // F_GETFL
    #[cfg(target_os = "wasi")]
    { extern "C" { fn isatty(fd: i32) -> i32; }
      if which == 4 { return (unsafe { isatty(fd as i32) } != 0) as i64; }
      return match dev_ino(fd as i32) { Some((d, i)) => if which == 1 { d as i64 } else { i as i64 }, None => -1 }; }
    #[cfg(unix)]
    {
    if which == 4 { extern "C" { fn isatty(fd: i32) -> i32; } return (unsafe { isatty(fd as i32) } != 0) as i64; }
    let f = unsafe { File::from_raw_fd(fd as i32) };
    let m = f.metadata();
    let _ = f.into_raw_fd();
    match m { Ok(m) => if which == 1 { m.dev() as i64 } else { m.ino() as i64 }, Err(_) => -1 }
    }
}

/// (W1) What the PA/68 variant of HOSTTEXT asks of the system (src/sysio/hosttext_pa68.a68), with the same sizes on every
/// host: C's readlink and realpath take and yield the host's size_t, fdopendir a pointer, which a 32-bit host (WebAssembly)
/// cannot be given as the 64-bit integers PA/68 declares.  The names are bytes (a pointer and a length), the answers too.
#[cfg(unix)]
fn os_path(p: *const u8, len: i64) -> std::path::PathBuf { use std::os::unix::ffi::OsStrExt; std::ffi::OsStr::from_bytes(bytes(p, len.max(0) as usize)).into() }
#[cfg(target_os = "wasi")]
fn os_path(p: *const u8, len: i64) -> std::path::PathBuf { use std::os::wasi::ffi::OsStrExt; std::ffi::OsStr::from_bytes(bytes(p, len.max(0) as usize)).into() }
#[cfg(unix)]
fn path_bytes(p: &std::path::Path) -> &[u8] { use std::os::unix::ffi::OsStrExt; p.as_os_str().as_bytes() }
#[cfg(target_os = "wasi")]
fn path_bytes(p: &std::path::Path) -> &[u8] { use std::os::wasi::ffi::OsStrExt; p.as_os_str().as_bytes() }
/// Whether the open file fd is a directory: 1, 0 for another file, -1 where fd is no open file.
#[no_mangle]
pub extern "C" fn pa68_sys_fd_directory(fd: i64) -> i64 {
    if fd < 0 || fd > i32::MAX as i64 { return -1; }
    let f = unsafe { File::from_raw_fd(fd as i32) };
    let r = f.metadata().map(|m| m.is_dir());
    let _ = f.into_raw_fd();
    match r { Ok(d) => d as i64, Err(_) => -1 }
}
/// The target of the symbolic link named by len bytes at path (readlink): its length in bytes, copied to buf where it fits
/// in cap bytes; -1 where the name is no link or names nothing.
#[no_mangle]
pub extern "C" fn pa68_sys_link_target(path: *const u8, len: i64, buf: *mut u8, cap: i64) -> i64 {
    match std::fs::read_link(os_path(path, len)) { Ok(t) => copy_out(path_bytes(&t), buf, cap.max(0) as usize), Err(_) => -1 }
}
/// The absolute name of the file named by len bytes at path, every link resolved (realpath): its length, copied to buf where
/// it fits in cap bytes; -1 where the system cannot say.
#[no_mangle]
pub extern "C" fn pa68_sys_real_path(path: *const u8, len: i64, buf: *mut u8, cap: i64) -> i64 {
    match std::fs::canonicalize(os_path(path, len)) { Ok(t) => copy_out(path_bytes(&t), buf, cap.max(0) as usize), Err(_) => -1 }
}

/// Opens a file: mode 0 reads, mode 1 creates or truncates for writing, mode 2 appends; (X151, the GNU layer's fopen)
/// mode 3 reads and writes, mode 4 writes, mode 6 asks the permissions to read and to write and yields a descriptor
/// that can do neither (the access mode 3 of the system: GNU Algol 68's rdwr with wronly), mode 5 reads and writes,
/// where that is refused reads, where that is refused writes (GNU Algol 68's default: whatever the refusal; the error
/// number of the last refusal stays also where a later way is taken).  None of them makes a file; 8 added to 0, 3, 4 or
/// 6 makes the file empty (the system does so also for a file opened to be read alone).  Yields a descriptor or -1
/// (errno set).  A file made empty (modes 1, 8 to 14) is made anew for its readers: what they hold ahead is given up.
#[no_mangle]
pub extern "C" fn pa68_sys_open(path: *const u8, len: usize, mode: i32) -> i32 {
    #[cfg(unix)]
    use std::os::unix::fs::OpenOptionsExt;
    let name = String::from_utf8_lossy(bytes(path, len)).into_owned();
    pa68_sys_flush_done();          // (X76) a file that is made again loses what the program had written to it, not what is written later
    LAST_ERRNO.store(0, Ordering::Relaxed);
    let trunc = mode >= 8;
    let open = |read: bool, write: bool| {
        let mut o = OpenOptions::new(); o.read(read).write(write);
        #[cfg(unix)]
        if trunc { o.custom_flags(0o1000); }           // O_TRUNC, whatever the access (OpenOptions refuses truncate without write)
        #[cfg(target_os = "wasi")]
        if trunc { o.truncate(true); }                 // (W1) WASI's oflags take it with any access
        o.open(&name)
    };
    #[cfg(target_os = "wasi")]
    let neither = || {                                   // (W1) WASI: wasi-libc's open with no access flag opens with neither right
        extern "C" { fn open(path: *const std::ffi::c_char, flags: i32, ...) -> i32; }   // (std's OpenOptions refuses it there)
        let c = match std::ffi::CString::new(name.clone()) { Ok(c) => c, Err(_) => return Err(raw_error(2)) };
        let fd = unsafe { open(c.as_ptr(), 0x02000000 | if trunc { 0x8000 } else { 0 }) };   // (wasi-libc's O_EXEC: neither right; O_TRUNC: TRUNC << 12)
        if fd < 0 { Err(std::io::Error::last_os_error()) } else { Ok(unsafe { File::from_raw_fd(fd) }) }
    };
    #[cfg(target_os = "wasi")]
    if name.is_empty() { set_errno(&raw_error(2)); return -1; }   // (W1) the empty name: wasi-libc takes it for "." of its directory
    #[cfg(unix)]
    let neither = || {                                   // the access mode 3, which OpenOptions cannot ask for
        extern "C" { fn open(path: *const std::ffi::c_char, flags: i32, ...) -> i32; }
        let c = match std::ffi::CString::new(name.clone()) { Ok(c) => c, Err(_) => return Err(raw_error(2)) };
        let fd = unsafe { open(c.as_ptr(), 3 | 0o2000000 | if trunc { 0o1000 } else { 0 }) };   // O_CLOEXEC, as std opens
        if fd < 0 { Err(std::io::Error::last_os_error()) } else { Ok(unsafe { File::from_raw_fd(fd) }) }
    };
    let r = match mode & 7 {
        _ if mode == 1 => File::create(&name),
        _ if mode == 2 => OpenOptions::new().append(true).create(true).open(&name),
        0 => open(true, false),
        3 => open(true, true),
        4 => open(false, true),
        5 => open(true, true).or_else(|e| { set_errno(&e); open(true, false) }).or_else(|e| { set_errno(&e); open(false, true) }),
        6 => neither(),
        _ => Err(raw_error(22)),
    };
    match r {
        Ok(f) => { let fd = f.into_raw_fd(); drop_reader(fd); if mode == 1 || trunc { mark_written(identity(fd), 0, u64::MAX); } fd }
        Err(e) => { set_errno(&e); -1 }
    }
}

#[no_mangle]
pub extern "C" fn pa68_sys_close(fd: i32) -> i32 {
    if fd < 0 { LAST_ERRNO.store(9, Ordering::Relaxed); return -1; }
    drop_reader(fd);                // (X151) what its reader held goes with it
    let mut failed = false;
    {
        let mut ls = lines();
        if let Some(k) = ls.iter().position(|l| l.fd == fd) {
            if holds(&ls[k]) { if let Err(e) = write_out(&mut ls[k]) { set_errno(&e); failed = true; } }
            if !failed && ls[k].refused != 0 { set_errno(&std::io::Error::from_raw_os_error(ls[k].refused)); failed = true; }   // (X121)
            ls.swap_remove(k);
        }
        count_pending(&ls);
    }
    let f = unsafe { File::from_raw_fd(fd) };
    drop(f);
    if failed { -1 } else { 0 }
}

/// Reads up to n bytes; yields the count (0 at end of file) or -1.
#[no_mangle]
pub extern "C" fn pa68_sys_read(fd: i32, buf: *mut u8, n: usize) -> i64 {
    pa68_sys_before_read(fd);
    pa68_sys_flush_done();          // (X76) the program may wait here for an answer to what it wrote: that goes out first
    if fd == 0 {
        if let Some(k) = take_stdin_held(buf, n) { return k; }   // (X151) what the standard input's reader holds comes first
        let s = unsafe { std::slice::from_raw_parts_mut(buf, n) };
        return match std::io::stdin().read(s) { Ok(k) => k as i64, Err(e) => { set_errno(&e); -1 } };
    }
    let mut f = unsafe { File::from_raw_fd(fd) };
    let s = unsafe { std::slice::from_raw_parts_mut(buf, n) };
    let r = f.read(s);
    let _ = f.into_raw_fd();
    match r { Ok(k) => k as i64, Err(e) => { set_errno(&e); -1 } }
}

/// The size of the file behind a descriptor in bytes, or -1.
#[no_mangle]
pub extern "C" fn pa68_sys_size(fd: i32) -> i64 {
    if fd < 0 { LAST_ERRNO.store(9, Ordering::Relaxed); return -1; }
    pa68_sys_before_read(fd);
    let f = unsafe { File::from_raw_fd(fd) };
    let r = f.metadata().map(|m| m.len() as i64);
    let _ = f.into_raw_fd();
    match r { Ok(n) => n, Err(e) => { set_errno(&e); -1 } }
}

/// Repositions a descriptor (whence 0 set, 1 current, 2 end); yields the new offset or -1.  (X151) The place of a
/// descriptor that is read is the program's: what its reader holds ahead is given up first (the reader asks the place
/// again at its next read: `more`).  One that cannot be positioned (a pipe) is refused by the system, and its reader keeps
/// what it holds.  A place before the start is refused by the system (EINVAL) and the place stays; so is a whence of none
/// of the three here (until X151 a negative place from the start was the start, and any other whence the end).
#[no_mangle]
pub extern "C" fn pa68_sys_seek(fd: i32, off: i64, whence: i32) -> i64 {
    if fd < 0 { LAST_ERRNO.store(9, Ordering::Relaxed); return -1; }
    pa68_sys_before_read(fd);
    if !(0..=2).contains(&whence) { LAST_ERRNO.store(22, Ordering::Relaxed); return -1; }
    if let Some(r) = find_reader(fd) { if r.place { let mut w = window(&r); give_up_ahead(&r, &mut w); } }
    let mut f = unsafe { File::from_raw_fd(fd) };
    let pos = match whence { 0 => SeekFrom::Start(off as u64), 1 => SeekFrom::Current(off), _ => SeekFrom::End(off) };   // (a negative start is refused by the system)
    let r = f.seek(pos);
    let _ = f.into_raw_fd();
    match r { Ok(n) => n as i64, Err(e) => { set_errno(&e); -1 } }
}

#[no_mangle]
pub extern "C" fn pa68_sys_errno() -> i32 { LAST_ERRNO.load(Ordering::Relaxed) }

/// The system's text for an error code (as strerror); yields the length needed, copies when it fits.
#[no_mangle]
pub extern "C" fn pa68_sys_error_text(code: i32, buf: *mut u8, cap: usize) -> i64 {
    let text = if code == 0 { "Success".to_string() } else {
        let s = raw_error(code).to_string();
        // std appends " (os error N)"; the C library text is wanted
        match s.find(" (os error") { Some(k) => s[..k].to_string(), None => s }
    };
    copy_out(text.as_bytes(), buf, cap)
}

// ---- the process ----

#[no_mangle]
pub extern "C" fn pa68_sys_exit(code: i32) -> ! {
    claim(process());
    gc::pa68_gc_report();
    pa68_sys_flush_all();
    std::process::exit(code)
}

#[no_mangle]
pub extern "C" fn pa68_sys_argc() -> i32 {
    if let Some(a) = set_args().lock().unwrap().as_ref() { return a.len() as i32; }
    std::env::args_os().count() as i32
}
/// The arguments a host (the interactive engine running a program, rt/c/pa68jit.c) sets in place of the process's own:
/// n UTF-8 strings given by pointers and lengths; n < 0 restores the process's.
static SET_ARGS: std::sync::OnceLock<std::sync::Mutex<Option<Vec<Vec<u8>>>>> = std::sync::OnceLock::new();
fn set_args() -> &'static std::sync::Mutex<Option<Vec<Vec<u8>>>> { SET_ARGS.get_or_init(|| std::sync::Mutex::new(None)) }
#[no_mangle]
pub extern "C" fn pa68_sys_set_args(n: i64, ptrs: *const *const u8, lens: *const usize) {
    let mut g = set_args().lock().unwrap();
    if n < 0 { *g = None; return; }
    let mut v = Vec::new();
    for k in 0..n as usize {
        let (p, l) = unsafe { (*ptrs.add(k), *lens.add(k)) };
        v.push(unsafe { std::slice::from_raw_parts(p, l) }.to_vec());
    }
    *g = Some(v);
}

/// The i-th argument (0 = the program name) as UTF-8; length needed, copied when it fits; -1 if absent.
#[no_mangle]
pub extern "C" fn pa68_sys_arg(i: i32, buf: *mut u8, cap: usize) -> i64 {
    #[cfg(unix)]
    use std::os::unix::ffi::OsStrExt;
    #[cfg(target_os = "wasi")]
    use std::os::wasi::ffi::OsStrExt;
    if let Some(a) = set_args().lock().unwrap().as_ref() {
        return match a.get(i.max(0) as usize) { Some(b) => copy_out(b, buf, cap), None => -1 };
    }
    match std::env::args_os().nth(i.max(0) as usize) {
        Some(a) => copy_out(a.as_bytes(), buf, cap),
        None => -1,
    }
}

/// An environment variable; length needed, copied when it fits; -1 if unset.
#[no_mangle]
pub extern "C" fn pa68_sys_getenv(name: *const u8, len: usize, buf: *mut u8, cap: usize) -> i64 {
    #[cfg(unix)]
    use std::os::unix::ffi::OsStrExt;
    #[cfg(target_os = "wasi")]
    use std::os::wasi::ffi::OsStrExt;
    let key = std::ffi::OsStr::from_bytes(bytes(name, len));
    match std::env::var_os(key) { Some(v) => copy_out(v.as_bytes(), buf, cap), None => -1 }
}

/// Monotonic clock in nanoseconds.
#[no_mangle]
pub extern "C" fn pa68_sys_clock_ns() -> i64 {
    use std::sync::OnceLock;
    static START: OnceLock<std::time::Instant> = OnceLock::new();
    START.get_or_init(std::time::Instant::now).elapsed().as_nanos() as i64
}

/// (X172c) A library of devices is loaded through these two routines only (plan/x172_design.md 6.1; a port maps them to
/// its own loader): by the name as given, its symbols bound now and kept to itself; null where it does not load.  In
/// this release only the simulated device asks (its record's sim.library).
#[no_mangle]
pub extern "C" fn pa68_sys_load_library(name: *const u8, len: usize) -> *mut std::ffi::c_void {
    #[cfg(target_os = "wasi")]
    { let _ = (name, len); return std::ptr::null_mut(); }   // (W1) no library loads on WebAssembly
    #[cfg(unix)]
    {
    extern "C" { fn dlopen(file: *const std::ffi::c_char, mode: i32) -> *mut std::ffi::c_void; }
    let mut v = bytes(name, len).to_vec();
    if v.is_empty() || v.contains(&0) { return std::ptr::null_mut(); }
    v.push(0);
    unsafe { dlopen(v.as_ptr() as *const std::ffi::c_char, 2) }   // RTLD_NOW, and not RTLD_GLOBAL
    }
}
#[no_mangle]
pub extern "C" fn pa68_sys_library_symbol(handle: *mut std::ffi::c_void, name: *const u8, len: usize) -> *mut std::ffi::c_void {
    #[cfg(target_os = "wasi")]
    { let _ = (handle, name, len); return std::ptr::null_mut(); }
    #[cfg(unix)]
    {
    extern "C" { fn dlsym(handle: *mut std::ffi::c_void, symbol: *const std::ffi::c_char) -> *mut std::ffi::c_void; }
    let mut v = bytes(name, len).to_vec();
    if handle.is_null() || v.contains(&0) { return std::ptr::null_mut(); }
    v.push(0);
    unsafe { dlsym(handle, v.as_ptr() as *const std::ffi::c_char) }
    }
}
