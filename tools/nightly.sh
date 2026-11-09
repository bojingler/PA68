#!/bin/sh
# nightly.sh - the validation matrix from cron: builds nothing outside build/, writes build/nightly/<date>.md (doc/validation.md).
# Install with:  crontab -e  ->  30 2 * * * /path/to/repo/tools/nightly.sh
# Keeps the last 30 reports. Environment: ga68 and cc on PATH; MPFR for check-math (MPFR_CFLAGS/MPFR_LIBS as for make).
set -u
repo=$(cd "$(dirname "$0")/.." && pwd)
PATH=/usr/local/bin:/usr/bin:/bin:$HOME/.cargo/bin:$PATH; export PATH
cd "$repo" || exit 2
ulimit -s unlimited
make nightly > "${TMPDIR:-/tmp}/pa68-nightly.log" 2>&1
status=$?
out="$repo/../build/nightly"
ls -1t "$out"/*.md 2>/dev/null | grep -v latest.md | tail -n +31 | while read -r old; do rm -f "$old"; rm -rf "${old%.md}"; done
exit $status
