/* pa68vec_fork.h - the child of a fork in a program that has devices attached (X289).  A part of rt/c/pa68vec.c.

   The child has the thread that forks alone.  None of the layer's threads is there (the one that attaches, the simulated device's, a driver's), no driver may be called there, and a
   lock of the layer's may have been another thread's.  So the child has no device: every word that leads to one is taken back, VEC is HEAP, no work is offered, and its end gives
   nothing back, for all of it is the parent's.  The parent does nothing at a fork, and notices nothing.

   Nor has it what lay in a device's shared memory at the fork.  A driver's mapping is not there in a child, and the simulated device's would be the parent's own.  Nothing is copied: a
   copy is made at another moment than the system's own of all other storage, and whatever a thread of the parent's ends between the two would be done for the child, and the row of it
   as before.  So the places are closed.  Nothing else of the child's comes to lie there, and who reads or writes there, the program or a C function that was lent a row, ends with a
   message (fork_fault).

   The collector goes on in the child.  It neither reads nor writes in a library's domain but by dom_map, dom_unmap and dom_fill, and these do nothing there. */
static void no_row_there(void) __attribute__((noreturn));
static void no_row_there(void) {
  static const char m[] = "pa68: error F-resource-exhaustion: this row lies in a device's memory, which the child of a fork does not have: copy it before the fork into a row that is no VEC "
                          "row, or run the program with PA68_VEC=none\n";
  pa68_sys_exit_now(71, (const uint8_t *)m, sizeof m - 1);
}
/* the child's handler.  With these words no routine of the layer's comes to one of its locks; those that the pool calls behind a loop which began before the fork (the main thread may
   fork in a callback that it serves in the middle of one) ask `forked` */
static void no_devices(void) {
  const int e = errno; forked = 1; pa_vec_on = 0; pa_vec_bodies = 0; atomic_store(&adopted, 0); pa_sched_forked();
  for (int k = 0; k < nareas; k++) if (mmap(areas[k].at, areas[k].bytes, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED | MAP_NORESERVE, -1, 0) == MAP_FAILED) no_row_there();
  if (fork_held) {   /* (a test aid: as if other threads had them all) */
    pthread_mutex_t *const m[] = { &adopt_mu, &counts_mu, &probe_mu, &aside_mu, &pending_mu, &load_mu, &split_mu };
    for (size_t k = 0; k < sizeof m / sizeof *m; k++) (void)pthread_mutex_trylock(m[k]);
  }
  errno = e;
}
static int fork_fault(const char *p) {   /* a fault in the child.  (No lock, no storage: a signal's handler) */
  for (int k = 0; k < nareas; k++) if (p >= areas[k].at && p < areas[k].at + areas[k].bytes) no_row_there();
  return 0;
}
