"""A program run with a limit, for the check tools: a program that does not end is a failure the check reports, not
a check that hangs (2026-11-11: five tools had no limit, and a hung pool would have hung `make check` silently).
The program runs in a process group of its own, so that the limit also ends what a wrapper script started."""
import os, signal, subprocess

def run_limited(cmd, limit, **kw):
    """as subprocess.run (cmd, capture_output=True, text=True, **kw); at the limit (seconds) the process group is killed and
    the result has returncode "timeout" and says so on stderr"""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
                            stdin=subprocess.PIPE if "input" in kw else subprocess.DEVNULL,
                            **{k: v for k, v in kw.items() if k != "input"})
    try:
        out, err = proc.communicate(kw.get("input"), timeout=limit)
        return subprocess.CompletedProcess(cmd, proc.returncode, out, err)
    except subprocess.TimeoutExpired:
        try: os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        out, err = proc.communicate()
        return subprocess.CompletedProcess(cmd, "timeout", out or "", (err or "") + f"\nno end after {limit} s: {cmd[0]}\n")
