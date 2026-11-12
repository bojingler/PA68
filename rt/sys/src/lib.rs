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

/// Writes bytes to a descriptor; yields the count written or -1.
#[no_mangle]
pub extern "C" fn pa68_sys_write(fd: i32, p: *const u8, n: usize) -> i64 {
    let s = bytes(p, n);
    let r = match fd {
        1 => { IN_OUTPUT.with(|f| f.set(true)); let r = std::io::stdout().write_all(s); IN_OUTPUT.with(|f| f.set(false)); r }
        2 => { IN_OUTPUT.with(|f| f.set(true)); let r = std::io::stderr().write_all(s); IN_OUTPUT.with(|f| f.set(false)); r }
        _ => {
            let mut f = unsafe { File::from_raw_fd(fd) };
            let r = f.write_all(s);
            let _ = f.into_raw_fd();
            r
        }
    };
    match r { Ok(()) => n as i64, Err(e) => { set_errno(&e); -1 } }
}

#[no_mangle]
pub extern "C" fn pa68_sys_flush(fd: i32) {
    IN_OUTPUT.with(|f| f.set(true));
    if fd == 1 { let _ = std::io::stdout().flush(); } else if fd == 2 { let _ = std::io::stderr().flush(); }
    IN_OUTPUT.with(|f| f.set(false));
}

/// Ends the program from a signal handler (the machine stack is exhausted: rt/c/pa68par.c) with a message and a
/// status. What the standard output still holds is written first, unless this thread was inside an output call
/// when the signal came. Nothing else of an orderly end is done: the thread may hold any lock of the runtime.
#[no_mangle]
pub extern "C" fn pa68_sys_exit_now(code: i32, p: *const u8, n: usize) -> ! {
    extern "C" { fn _exit(code: i32) -> !; fn write(fd: i32, p: *const std::ffi::c_void, n: usize) -> isize; }
    if !IN_OUTPUT.with(|f| f.get()) { let _ = std::io::stdout().flush(); }
    unsafe { let _ = write(2, p as *const std::ffi::c_void, n); _exit(code) }
}

/// Opens a file: mode 0 reads, mode 1 creates or truncates for writing, mode 2 appends.
/// Yields a descriptor or -1 (errno set).
#[no_mangle]
pub extern "C" fn pa68_sys_open(path: *const u8, len: usize, mode: i32) -> i32 {
    let name = String::from_utf8_lossy(bytes(path, len)).into_owned();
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
    let f = unsafe { File::from_raw_fd(fd) };
    drop(f);
    0
}

/// Reads up to n bytes; yields the count (0 at end of file) or -1.
#[no_mangle]
pub extern "C" fn pa68_sys_read(fd: i32, buf: *mut u8, n: usize) -> i64 {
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
    let f = unsafe { File::from_raw_fd(fd) };
    let r = f.metadata().map(|m| m.len() as i64);
    let _ = f.into_raw_fd();
    match r { Ok(n) => n, Err(e) => { set_errno(&e); -1 } }
}

/// Repositions a descriptor (whence 0 set, 1 current, 2 end); yields the new offset or -1.
#[no_mangle]
pub extern "C" fn pa68_sys_seek(fd: i32, off: i64, whence: i32) -> i64 {
    if fd < 0 { LAST_ERRNO.store(9, Ordering::Relaxed); return -1; }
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
    let _ = std::io::stdout().flush();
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
