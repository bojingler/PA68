//! pa68sys: the system layer of the PA/68 runtime. Everything here is what the Foundation
//! (3.8) leaves to the machine and the operating system: memory, files, the process, the
//! clock. All functions have the C ABI the backends emit calls to; the ALGOL 68 semantics
//! (rows, strings, transput, scheduling, failures) live in the runtime core written in PA/68.
//!
//! One worker; the heap is the collector's (gc.rs); `pa68_sys_alloc_zeroed` serves the data stack.
//! Strings cross the boundary as (pointer, byte length) pairs of UTF-8.

use std::fs::{File, OpenOptions};
use std::io::{Read, Seek, SeekFrom, Write};
use std::os::unix::io::{FromRawFd, IntoRawFd};
use std::sync::atomic::{AtomicI32, Ordering};

pub mod gc;

// Memory the system refuses inside the runtime's own tables (the collector's maps and mark stack, the text of a
// file name) is the program failure `resource exhaustion`, like memory refused to the program itself (manifest 10):
// without this the language's own handler aborts the program (status 134).
struct Checked;
fn checked(p: *mut u8) -> *mut u8 {
    if p.is_null() {
        let _ = std::io::stderr().write_all(b"pa68: error F-resource-exhaustion: out of memory\n");
        std::process::exit(71);
    }
    p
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
    LAST_ERRNO.store(e.raw_os_error().unwrap_or(5), Ordering::Relaxed);
}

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
// write that fills the block, or at the close; at the end of the program nobody is told, as before.
struct Line { fd: i32, id: (u64, u64), same: (u64, u64), buf: Vec<u8>, pos: usize, done: Vec<u8>, hold: bool, refused: i32 }
const LINE_LIMIT: usize = 1 << 16;
/// How many descriptors hold finished lines back: compiled code looks at it before a call of a C function.
#[no_mangle]
pub static pa68_out_held: AtomicI32 = AtomicI32::new(0);
static LINES: std::sync::Mutex<Vec<Line>> = std::sync::Mutex::new(Vec::new());
static PENDING: AtomicI32 = AtomicI32::new(0);      // lines that hold something: a reader looks only when there are any
static AT_EXIT: std::sync::Once = std::sync::Once::new();

fn lines() -> std::sync::MutexGuard<'static, Vec<Line>> { LINES.lock().unwrap_or_else(|e| e.into_inner()) }

/// Which file a descriptor is: device and inode, (0, 0) when the system does not say.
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
static SIZE_LIMITED: AtomicI32 = AtomicI32::new(0);   // 0: not asked yet, 1: limited, 2: not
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

/// Writes bytes to the descriptor itself.
fn put(fd: i32, s: &[u8]) -> std::io::Result<()> {
    if s.is_empty() { return Ok(()); }
    IN_OUTPUT.with(|f| f.set(true));
    let r = not_grown(|| match fd {
        1 => { let mut o = std::io::stdout(); o.write_all(s).and_then(|_| o.flush()) }   // (X121) its own buffer's error too
        2 => std::io::stderr().write_all(s),
        _ => { let mut f = unsafe { File::from_raw_fd(fd) }; let r = f.write_all(s); let _ = f.into_raw_fd(); r }
    });
    IN_OUTPUT.with(|f| f.set(false));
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
        let r = put(l.fd, &l.done);
        l.done.clear();
        r
    } else {
        let r = put(l.fd, &l.buf).and_then(|_| put(l.fd, tail));
        l.buf.clear(); l.pos = 0;
        r
    }
}

/// Writes out the finished lines that are held back, of every descriptor.
fn write_done(ls: &mut Vec<Line>) { for l in ls.iter_mut() { let r = put(l.fd, &l.done); l.done.clear(); note(l, r); } }

/// Writes out what a descriptor holds: the finished lines, then the line as far as it stands; nothing of it can be
/// stepped back into afterwards.
fn write_out(l: &mut Line) -> std::io::Result<()> {
    let r = put(l.fd, &l.done).and_then(|_| put(l.fd, &l.buf));
    l.done.clear();
    l.buf.clear(); l.pos = 0;
    if l.fd == 1 { IN_OUTPUT.with(|f| f.set(true)); let _ = std::io::stdout().flush(); IN_OUTPUT.with(|f| f.set(false)); }
    r
}

fn line_of(ls: &mut Vec<Line>, fd: i32) -> usize {
    if let Some(k) = ls.iter().position(|l| l.fd == fd) { return k; }
    AT_EXIT.call_once(|| { extern "C" { fn atexit(f: extern "C" fn()) -> i32; } unsafe { atexit(pa68_sys_flush_all); } });
    // (X76) finished lines wait where the descriptor is one that can be written and is no terminal, unless the environment
    // asks for every line as it ends. A descriptor that is not open, or not for writing, holds nothing back: a write
    // to it fails at the write, as it did
    extern "C" { fn isatty(fd: i32) -> i32; fn fcntl(fd: i32, cmd: i32, ...) -> i32; }
    let how = unsafe { fcntl(fd, 3) };                          // F_GETFL: -1 for no descriptor, else the access mode in the low two bits
    let as_they_end = std::env::var_os("PA68_OUT_LINES").map_or(false, |v| v != "0");
    let hold = how >= 0 && how & 3 != 0 && unsafe { isatty(fd) } == 0 && !as_they_end;
    let same = identity(fd);
    ls.push(Line { fd, id: if fd == 1 { (0, 0) } else { same }, same, buf: Vec::new(), pos: 0, done: Vec::new(), hold, refused: 0 });
    ls.len() - 1
}

fn char_len(lead: u8) -> usize { if lead < 0x80 { 1 } else if lead < 0xE0 { 2 } else if lead < 0xF0 { 3 } else { 4 } }
fn ends_line(b: u8) -> bool { b == b'\n' || b == 0x0c }

/// Puts bytes into the line of a descriptor. Behind the end of the line they are appended, and what a newline or a
/// form feed ends is written out; before the end every character takes the place of the one that stands there,
/// and a newline or form feed ends the whole line, also what stands behind the position.
fn line_write(l: &mut Line, s: &[u8]) -> std::io::Result<()> {
    let mut at = 0;
    while at < s.len() && l.pos < l.buf.len() {
        let n = char_len(s[at]).min(s.len() - at);
        if ends_line(s[at]) {
            finish(l, &s[at..at + 1])?;
        } else {
            let old = char_len(l.buf[l.pos]).min(l.buf.len() - l.pos);
            l.buf.splice(l.pos..l.pos + old, s[at..at + n].iter().copied());
            l.pos += n;
        }
        at += n;
    }
    let rest = &s[at..];
    if rest.is_empty() { return Ok(()); }
    match rest.iter().rposition(|&b| ends_line(b)) {
        Some(k) => {
            let r = finish(l, &rest[..=k]);
            l.buf.extend_from_slice(&rest[k + 1..]); l.pos = l.buf.len();
            r?;
        }
        None => { l.buf.extend_from_slice(rest); l.pos = l.buf.len(); }
    }
    if l.buf.len() > LINE_LIMIT { write_out(l)?; }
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

/// Writes out every unfinished line (the end of the program; registered with the C library's exit as well).
#[no_mangle]
pub extern "C" fn pa68_sys_flush_all() {
    if IN_OUTPUT.with(|f| f.get()) { return; }
    let Ok(mut ls) = LINES.try_lock() else { return };
    for l in ls.iter_mut() { if holds(l) { let r = write_out(l); note(l, r); } }
    count_pending(&ls);
    drop(ls);
    IN_OUTPUT.with(|f| f.set(true)); let _ = std::io::stdout().flush(); IN_OUTPUT.with(|f| f.set(false));
}

/// (X121, D73) The end of a program's run: writes out what every descriptor holds and answers the first write that the
/// system refused, now or earlier without the program being told: its descriptor, and its error number in `code`; -1
/// where everything was taken. A refusal is told once.
#[no_mangle]
pub extern "C" fn pa68_sys_flush_end(code: *mut i32) -> i32 {
    if IN_OUTPUT.with(|f| f.get()) { return -1; }
    let Ok(mut ls) = LINES.try_lock() else { return -1 };
    for l in ls.iter_mut() { if holds(l) { let r = write_out(l); note(l, r); } }
    let mut fd = -1;
    for l in ls.iter_mut() {
        if l.refused != 0 && fd < 0 { fd = l.fd; if !code.is_null() { unsafe { *code = l.refused; } } }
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
    let mut ls = lines();
    write_done(&mut ls);
    count_pending(&ls);
}

/// Before a descriptor is read, sized or positioned: the unfinished lines of the same file are written out, so
/// that the reader finds them; before the standard input is read, the standard output's (a prompt).
#[no_mangle]
pub extern "C" fn pa68_sys_before_read(fd: i32) {
    if PENDING.load(Ordering::Relaxed) == 0 { return; }
    let mut ls = lines();
    if fd == 0 {
        if let Some(l) = ls.iter_mut().find(|l| l.fd == 1) { if !l.buf.is_empty() { let r = write_out(l); note(l, r); } }
    } else {
        let id = match ls.iter().find(|l| l.fd == fd) { Some(l) => l.id, None => identity(fd) };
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
    let r = if fd == 2 || fd < 0 { put(fd, s) } else {
        let mut ls = lines();
        let k = line_of(&mut ls, fd);
        if pa68_out_held.load(Ordering::Relaxed) > 0 {
            // (X76) what other descriptors hold back goes out first where it could be told: those of the same file (the order of
            // its lines), and all of them where this call may ask the system to write (the program may wait there for a
            // reader that waits for one of those lines)
            let (same, asks) = { let l = &ls[k]; (l.same, !l.hold || l.done.len() + l.buf.len() + s.len() >= LINE_LIMIT) };
            for (j, l) in ls.iter_mut().enumerate() { if j != k && (asks || l.same == same) { let r = put(l.fd, &l.done); l.done.clear(); note(l, r); } }
        }
        let r = if ls[k].refused != 0 {   // (X121) a refusal of this descriptor's held text that nobody was told of: told here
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
/// status. What the standard output still holds is written first, unless this thread was inside an output call
/// when the signal came. Nothing else of an orderly end is done: the thread may hold any lock of the runtime.
#[no_mangle]
pub extern "C" fn pa68_sys_exit_now(code: i32, p: *const u8, n: usize) -> ! {
    extern "C" { fn _exit(code: i32) -> !; fn write(fd: i32, p: *const std::ffi::c_void, n: usize) -> isize; }
    pa68_sys_flush_all();          // unless this thread is inside an output call or another holds the lines
    unsafe { let _ = write(2, p as *const std::ffi::c_void, n); _exit(code) }
}

/// Opens a file: mode 0 reads, mode 1 creates or truncates for writing, mode 2 appends.
/// Yields a descriptor or -1 (errno set).
#[no_mangle]
pub extern "C" fn pa68_sys_open(path: *const u8, len: usize, mode: i32) -> i32 {
    let name = String::from_utf8_lossy(bytes(path, len)).into_owned();
    pa68_sys_flush_done();          // (X76) a file that is made again loses what the program had written to it, not what is written later
    let r = match mode {
        0 => File::open(&name),
        1 => File::create(&name),
        _ => OpenOptions::new().append(true).create(true).open(&name),
    };
    match r { Ok(f) => f.into_raw_fd(), Err(e) => { set_errno(&e); -1 } }
}

#[no_mangle]
pub extern "C" fn pa68_sys_close(fd: i32) -> i32 {
    if fd < 0 { LAST_ERRNO.store(9, Ordering::Relaxed); return -1; }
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

/// Repositions a descriptor (whence 0 set, 1 current, 2 end); yields the new offset or -1.
#[no_mangle]
pub extern "C" fn pa68_sys_seek(fd: i32, off: i64, whence: i32) -> i64 {
    if fd < 0 { LAST_ERRNO.store(9, Ordering::Relaxed); return -1; }
    pa68_sys_before_read(fd);
    let mut f = unsafe { File::from_raw_fd(fd) };
    let pos = match whence { 0 => SeekFrom::Start(off.max(0) as u64), 1 => SeekFrom::Current(off), _ => SeekFrom::End(off) };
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
        let s = std::io::Error::from_raw_os_error(code).to_string();
        // std appends " (os error N)"; the C library text is wanted
        match s.find(" (os error") { Some(k) => s[..k].to_string(), None => s }
    };
    copy_out(text.as_bytes(), buf, cap)
}

// ---- the process ----

#[no_mangle]
pub extern "C" fn pa68_sys_exit(code: i32) -> ! {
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
    use std::os::unix::ffi::OsStrExt;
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
    use std::os::unix::ffi::OsStrExt;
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
