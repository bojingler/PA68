# vecloops.awk: writes the loops of a device's verification as C (rt/c/pa68vecloops.h), for pa68devices alone:
#   awk -f rt/c/vecloops.awk rt/c/pa68vec_oclc.h rt/c/vecloops.a68 TEXTS CHECKED-TEXTS > vecloops.c
# TEXTS is what `pa68ir --opt --vec-texts' writes of rt/c/vecloops.a68, CHECKED-TEXTS the same with the checks of overflow and of
# reals switched on.  For each loop: the entry a program would have, with both texts; what each iteration computes, from the
# source; and its OpenCL C text as functions of C, which say what a device has to give.  It stops the build where the source
# and the texts do not agree: a loop that is not eligible, another number of loops, a row of another kind than its class says
function stop(why) { print "vecloops.awk: " why > "/dev/stderr"; stopped = 1; exit 1 }
function quoted(s) { gsub(/\\/, "\\\\", s); gsub(/"/, "\\\"", s); return "\"" s "\"" }
function line(s) { s = quoted(s); return substr(s, 1, length(s) - 1) "\\n\"" }
function trim(s) { sub(/^ +/, "", s); sub(/ +$/, "", s); return s }
function code(word) { if (!(word in kinds)) stop("no kind of value: " word); return kinds[word] }
# the end of a loop's texts: its entry, where the source has its text tried
function finish(   k, c, n, need, r) {
  if (!at) return
  k = "l" made
  if (!ptx || !ocl) stop("the loop `" name[at] "' lacks a text")
  if (nrows[at] != captures) stop("the loop `" name[at] "' captures " captures " values, and its comment names " nrows[at])
  print "static const char " k "_ptx[] =" text_ptx ";"
  printf "%s", host
  print "static void " k "_run(const uchar *rec, uchar *rows, uchar *res, int *flag, uint *marks, long first, long last, long c0, long by, ulong n) {"
  print "  pa_oclc_gsize = n; for (pa_oclc_gid = 0; pa_oclc_gid < n; pa_oclc_gid++) " k "_pa_vecbody(rec, rows, res, flag, marks, first, last, c0, by);"
  print "}"
  print "static const pa_vecfield " k "_field[] = {" fields " };"
  record = int((record + 7) / 8) * 8
  entry[made] = "  { " quoted(name[at]) ", " pass ", " (mark[at] == (pass ? "under checks" : "") ? 1 : 0) ", " "row" at ", " whats[at] ", what" at ",\n    { PA_VECBODY_FORMAT, " captures ", " node ", " k "_ptx, " k "_openclc, sizeof " k "_ptx - 1, sizeof " k "_openclc - 1, " needs ", " result ", " bytes ", " record ", " k "_field, NULL, NULL }, " k "_run },"
}
BEGIN {
  kinds["integer"] = 1; kinds["bits"] = 2; kinds["truth value"] = 3; kinds["character"] = 4; kinds["binary64"] = 5; kinds["binary32"] = 6
  letter["I"] = 1; letter["B"] = 2; letter["T"] = 3; letter["C"] = 4; letter["D"] = 5; letter["F"] = 6
  print "/* made by rt/c/vecloops.awk of rt/c/vecloops.a68 and of the texts the compiler writes for its loops: not to be edited */"
  print "#include \"pa68vecloops.h\""
}
FNR == 1 { file++; if (file == 4) { finish(); if (at != loops) stop("the compiler has " at " loops, the source " loops) } if (file >= 3) { pass = file - 3; at = 0 } }
# 1: OpenCL C read as C
file == 1 { if ($0 ~ /^static const char pa_oclc_head/) head = 1; else if (head && match($0, /^  ".*\\n"/)) { s = substr($0, 4, RLENGTH - 6); gsub(/\\"/, "\"", s); gsub(/\\\\/, "\\", s); print s; if ($0 ~ /\\n";/) head = 0 } next }
# 2: the source: the loops' names, the classes of their rows, what their iterations compute
file == 2 && /# LOOP / { loops++; s = $0; sub(/^.*# LOOP /, "", s); m = index(s, ":"); t = substr(s, 1, m - 1); s = substr(s, m + 1); mark[loops] = ""; if (match(t, / \(.*\)$/)) { mark[loops] = substr(t, RSTART + 2, RLENGTH - 3); t = substr(t, 1, RSTART - 1) } if (mark[loops] !~ /^(under checks|by hand)?$/) stop("a loop is tried (under checks), (by hand) or without a mark: " $0); name[loops] = t; nrows[loops] = 0; list = ""; open = 1 }
file == 2 && open {
  if ($0 !~ /# LOOP /) s = $0
  done = sub(/ #$/, "", s); m = split(s, w, " ")
  for (i = 1; i <= m; i++) {   # NAME=CLASS: the kind, the bytes, the part
    if (w[i] !~ /^[a-z][a-z0-9_]*=[IBTCDF][0-9]+[a-z]$/) stop("NAME=CLASS is expected in the comment of the loop `" name[loops] "': " w[i])
    split(w[i], c, "="); k = ++nrows[loops]; kind[loops, k] = substr(c[2], 1, 1); size[loops, k] = substr(c[2], 2) + 0
    list = list (k > 1 ? ", " : " ") "{ " quoted(c[1]) ", '" kind[loops, k] "', " size[loops, k] ", '" substr(c[2], length(c[2])) "' }"
  }
  if (done) {
    open = 0; whats[loops] = 0; print "static const pa_vec_loop_row row" loops "[] = {" list " };"
    print "static const char *const what" loops "[] = {"; listing = 1 }
  next
}
file == 2 && listing && / DO \(/ { s = $0; sub(/^.* DO /, "", s); sub(/ OD;$/, "", s); whats[loops] = 1; print "  " quoted(s) " };"; listing = 0; next }
file == 2 && listing && /^        / { s = trim($0); sub(/,$/, "", s); whats[loops]++; print "  " quoted(s) ","; next }
file == 2 && listing && /^      ESAC/ { print "};"; listing = 0; next }
file == 2 && listing && /^      CASE i MOD / { split($0, w, " "); mods[loops] = w[4] + 0; next }
# 3 and 4: the texts
file >= 3 && /^body routine / {
  finish(); at++; if (at > loops) stop("more loops than the source names")
  if ($0 !~ /: eligible$/) stop("no device would run the loop `" name[at] "': " $0)
  if (at in mods && mods[at] != whats[at]) stop("the loop `" name[at] "' has " whats[at] " alternatives and chooses among " mods[at])
  made++
  captures = 0; fields = ""; needs = 0; ptx = ocl = 0; text_ptx = ""; host = ""; node = 0; record = 0; next
}
file >= 3 && /^  needs / { s = $0; sub(/;.*$/, "", s); needs = 0; if (s ~ /(needs |, )binary64/) needs += 1; if (s ~ /(needs |, )binary32/) needs += 2; if (s ~ /roots of binary64/) needs += 4; if (s ~ /roots of binary32/) needs += 8; next }
file >= 3 && /^  result / { s = $0; sub(/^  result /, "", s); m = index(s, ","); result = code(substr(s, 1, m - 1)); split(substr(s, m + 1), w, " "); bytes = w[1]; next }
file >= 3 && /^  capture / {
  captures++; s = $0; sub(/^.*, offset /, "", s); offset = s + 0; sub(/^[0-9]+, /, "", s); long_ = s + 0; sub(/^[0-9]+ bytes, /, "", s); dims = 0
  if (s ~ /^row of /) { sub(/^row of /, "", s); t = s; sub(/^.*dimensions /, "", t); dims = t + 0 }
  t = s; sub(/^.*width /, "", t); width = t + 0; sub(/,.*$/, "", s)
  if (letter[kind[at, captures]] != code(s) || size[at, captures] != width) stop("capture " captures " of the loop `" name[at] "' is " s " of " width " bytes, and its comment says " kind[at, captures] size[at, captures])
  fields = fields (captures > 1 ? ", " : " ") "{ " offset ", " code(s) ", " width ", " dims " }"; record = offset + long_; next
}
file >= 3 && /^  openclc: / { ocl = 1; ptx = 0; print "static const char l" made "_openclc[] ="; next }
file >= 3 && /^  ptx: / { if (ocl == 1) print "  ;"; ptx = 1; next }
file >= 3 && /^  \| ?/ {
  s = $0; sub(/^  \| ?/, "", s)
  if (ptx) { text_ptx = text_ptx "\n  " line(s) }
  else { print "  " line(s); if (match(s, /at node [0-9]+/)) node = substr(s, RSTART + 8, RLENGTH - 8); t = s; gsub(/pa_/, "l" made "_pa_", t); if (t !~ /^#pragma/) host = host t "\n" }
  next
}
END {
  if (stopped) exit 1
  finish(); if (file != 4) stop("four files are expected"); if (at != loops) stop("the compiler has " at " loops, the source " loops)
  print "const pa_vec_loop pa_vec_loops[] = {"; for (i = 1; i <= made; i++) print entry[i]
  print "};\nconst int pa_vec_nloops = " made ";"
}
