#!/bin/sh
# The cached runtime's rules (#24; docs/runtime-in-subset.md §1.4), with a private PYSTACHY_HOME, a copy
# of the compiler and LLVM tools behind wrappers (PYSTACHY_LLVM) that count the runtime's builds
# (llvm-as compiles nothing else) and can fail, kill or edit a source in the middle of one. The program
# prints a message of a part of runtime.py (runtime_py/bytes.py, RTP) and one of runtime.c, which show
# what its runtime was built from.
#   - The cache is used again while nothing it is built from changes, also through another path to
#     the same tools, and by the AOT tier.
#   - The AOT tier builds its precompiled runtime (the object, the interface and the late step's
#     module, beside the runtime) at its first build and links it then; a new runtime removes the
#     old one's; one that cannot be built (a failing opt) leaves only its .fail, which later builds
#     do not try again, and the build links the runtime into the program, silently; a tool whose
#     times have not settled builds and publishes none.
#   - On Linux, the JIT tier's shared library is cached beside the .o, which lli loads, made again from
#     the .o where it is missing (no runtime is built then), and replaced with its entry; a run that
#     may not execute it (its file system mounted noexec since: here its mode) links the .o instead.
#   - Every file of the runtime written in the subset, runtime.py and each part it names, is in its
#     identity: a same-size edit of one, its mtime set back, misses the cache, and the files put back
#     find it again; a file of runtime_py/ that runtime.py does not name is in none (the control: an
#     edit of it misses nothing, as an edit of a part left out of the identity would miss nothing).
#     A home that lacks a part that runtime.py names fails the run, which names the part. The native
#     compiler edits every file and runs the control and the missing part; the CPython-hosted one,
#     whose runs cost seconds each, runtime.py and the last part (tools/test_runtime_parts.py checks
#     its driver's identity of every file, with no program run).
#   - It is built again, and the new entry replaces the old, when a part of runtime.py changes by an
#     edit of the same size whose mtime is set back, when runtime.c changes, when a file it includes from ryu/ or mpz/
#     changes (the home's: the runs start in a directory whose ryu/d2s.c does not compile), when they
#     change while the runtime is built (the edits set their mtimes back: the build is of the bytes it
#     read, and the next run builds the new ones), when a tool changes and when the compiler changes
#     (also by an edit of the same size whose mtime is set back).
#   - PYSTACHY_CFLAGS and PYSTACHY_OPT get entries of their own (the same passes named otherwise, the
#     same one); the tools found through PATH too.
#   - A failed llvm-link and a build killed after opt leave nothing that a later run uses.
#   - pystachy ext caches its glue (pyembed.c, pyext.c) beside the runtime and uses it again.
#   - On Linux, the JIT runner (lljit.c) is built at first use beside the runtime, with the real lli's
#     libLLVM, used then, built again when lljit.c changes (the new entry replaces the old); lli runs
#     the program, silently, where the runner may not be executed, cannot be built (which later runs
#     do not try again), is removed before the run becomes it, is not wanted
#     (PYSTACHY_JIT_LAUNCHER=lli) or lli is a script.
#   - With a tool whose times have not settled, run and ext build a runtime (and glue) of their own,
#     which they use, and publish nothing.
#   - The compiler is found through PATH as the shell finds it, past a directory and a file that is
#     not executable, and through a symbolic link; a script run by CPython is opened as named, in the
#     current directory, not looked for in PATH.
#   - All of it runs in a directory named with a non-ASCII character, whose path reaches programs as
#     its UTF-8 bytes: sys.prefix names the home, __file__ the program, and importlib.metadata
#     searches the program's directory (#1517).
# usage: tests/cache.sh [COMPILER]   (default ./pystachy; "python3 -m pystachy" tests the CPython-hosted
#        compiler, from a copy of pystachy.py, src/ and the private cache helper). $PY (default python3) loads the extension modules;
#        for the hosted compiler, the CPython that runs it does unless $PY is set (tools/coverage.sh runs
#        it through a launcher, which only runs scripts)
cd "$(dirname "$0")/.." || exit 1
PYS=${1:-./pystachy}
CPY=${PY:-}
case $PYS in
  *" -m pystachy") PY=${PYS% -m pystachy}; CPY=${CPY:-$PY}; me=pystachy.py; from=pystachy.py ;;
  *) PY=; CPY=${CPY:-python3}; me=pystachy; from=$PYS ;;
esac
unset PYSTACHY_CFLAGS PYSTACHY_OPT PYSTACHY_PATH PYSTACHY_GC PYSTACHY_GC_STRESS PYSTACHY_IRFX PYSTACHY_CACHE
unset PYSTACHY_RUNTIME_C_CACHE
unset PYSTACHY_PROGRAM_CACHE_TRACE PYSTACHY_PROGRAM_CACHE_INPUTS
# This suite must exercise runtime-object reuse, including actual lli launches.
export PYSTACHY_PROGRAM_CACHE=0
# (a directory named with a non-ASCII character: the home, the programs and the cache are in it)
T=${TMPDIR:-/tmp}/pystachy-cache-é.$$
rm -rf "$T"
mkdir -p "$T/home" "$T/bin" "$T/llvm" "$T/llvmj" "$T/tmp" "$T/d1/pystachy" "$T/d1/clang" "$T/d2" "$T/d3" "$T/d4" "$T/ryu" "$T/mpz" || exit 1
trap 'rm -rf "$T"' EXIT
H=$T/home
B=$H/build
cp runtime.c runtime.py pyembed.c pyext.c lljit.c "$H/" && cp -R lib ryu mpz runtime_py "$H/" && cp "$from" "$T/bin/$me" && cp "$from" "$T/base" || exit 1
if [ -n "$PY" ] && [ -d src ]; then
  cp -R src "$T/bin/" && mkdir -p "$T/bin/lib" && cp lib/_pystachy_cache.py "$T/bin/lib/" || exit 1
fi
# the runs start in $T: a runtime.c that took its includes from there would not compile
printf '#error "ryu/d2s.c of the current directory"\n' > "$T/ryu/d2s.c" || exit 1
printf '#error "mpz/mpz.c of the current directory"\n' > "$T/mpz/mpz.c" || exit 1
# The sentinel of the runtime written in the subset uses bytes.index's error (in the part RTP); the
# runtime.c one, float %'s by zero (int()'s and str.index's errors are runtime.py's parts').
# Keep the two messages in distinct source files so each edit proves independent invalidation.
# the edits: the same size, other messages
RTP=runtime_py/bytes.py
[ "$(grep -l 'subsection not found' runtime.py runtime_py/*.py)" = $RTP ] || { echo "tests/cache.sh: bytes.index's error is not $RTP's alone"; exit 1; }
sed 's/subsection not found/subsection NOT found/g' $RTP > "$T/NOT.py"
sed 's/float modulo by zero/float MODULO by zero/g' runtime.c > "$T/MODULO.c"
cp $RTP "$T/orig.py" && cp runtime.c "$T/orig.c" || exit 1
for f in py c; do
  e=NOT.py; [ $f = c ] && e=MODULO.c
  if cmp -s "$T/orig.$f" "$T/$e" || [ "$(wc -c < "$T/orig.$f")" != "$(wc -c < "$T/$e")" ]; then
    echo "tests/cache.sh: cannot make a same-size edit of $([ $f = c ] && echo runtime.c || echo $RTP)"; exit 1
  fi
done
# the files of the runtime written in the subset: runtime.py and the parts it names
RTFILES="runtime.py $(sed -n 's/^from runtime_py\.\([A-Za-z0-9_]*\) import \*$/runtime_py\/\1.py/p' runtime.py)"
[ "$(echo $RTFILES | wc -w)" -gt 2 ] || { echo "tests/cache.sh: runtime.py names no parts"; exit 1; }
printf 'try:\n    print(b"abc".index(b"z"))\nexcept ValueError as e:\n    print(e)\ntry:\n    print(1.0 %% float(len("x") - 1))\nexcept ZeroDivisionError as e:\n    print(e)\n' > "$T/prog.py"
P0="subsection not found"; P1="subsection NOT found"
C0="float modulo by zero"; C1="float MODULO by zero"
: > "$T/built"
: > "$T/aotbuilt"
: > "$T/loaded"
: > "$T/jbuilt"
# The wrappers: llvm-as counts the builds; clang fails the runtime's build of runtime.c (CACHE_FAIL_C);
# llvm-link fails (CACHE_FAIL) or runs edit.sh (CACHE_EDIT)
# when it links the runtime (not a program: --only-needed); opt kills the compiler once it has written
# the runtime's bitcode (CACHE_KILL), and the shell that ran opt, unless that shell exec'd it, or
# removes the cached JIT runner once it has run (CACHE_RM_RUNNER: after the run's check of it), and
# counts the precompiled runtime's builds (opt -S -passes=default<O2>,name-anon-globals, which only
# those run) or fails them (CACHE_AOT_FAIL); lli
# notes how it takes the runtime, as a library (so) or as machine code it links (o); clang counts the JIT
# runner's builds (and $T/llvmj has them, with the real lli, whose libLLVM the runner links)
for t in clang llvm-as llvm-link opt lli; do
  real=$(command -v "${PYSTACHY_LLVM:+${PYSTACHY_LLVM%/}/}$t") || { echo "tests/cache.sh: cannot find $t"; exit 1; }
  case $t in
    llvm-as) hook="echo >> '$T/built'" ;;
    llvm-link) hook="if [ \"\$1\" != --only-needed ]; then [ -z \"\$CACHE_FAIL\" ] || exit 1; [ -z \"\$CACHE_EDIT\" ] || sh '$T/edit.sh'; fi" ;;
    opt) hook="if [ \"\$1 \$2\" = '-S -passes=default<O2>,name-anon-globals' ]; then echo >> '$T/aotbuilt'; [ -z \"\$CACHE_AOT_FAIL\" ] || exit 1; fi
if [ \"\$1\" = -O2 ] && [ -n \"\$CACHE_KILL\" ]; then '$real' \"\$@\"; p=\$PPID
  case \$(ps -o comm= -p \$p) in sh | dash | bash) p=\"\$p \$(ps -o ppid= -p \$p)\" ;; esac; kill -9 \$p; exit 1; fi
if [ -n \"\$CACHE_RM_RUNNER\" ]; then '$real' \"\$@\" || exit; rm -f '$B'/lljit-*-????????????????; exit 0; fi" ;;
    lli) hook="kind=o; for arg do case \"\$arg\" in -dlopen=/dev/fd/[0-9]*) kind=so ;; esac; done; echo \"\$kind\" >> '$T/loaded'" ;;
    clang) hook="case \" \$* \" in *'/lljit.c '*) echo >> '$T/jbuilt' ;; *' -x c '*'/runtime.c '*) [ -z \"\$CACHE_FAIL_C\" ] || exit 1 ;; esac"; realdir=$(dirname "$real") ;;
    *) hook=: ;;
  esac
  printf '#!/bin/sh\n%s\nexec %s "$@"\n' "$hook" "'$real'" > "$T/llvm/$t" && chmod +x "$T/llvm/$t" || exit 1
done
ln -s llvm "$T/llvm2"
for t in clang llvm-as llvm-link opt; do ln -s "../llvm/$t" "$T/llvmj/$t" || exit 1; done
ln -s "$(command -v "${PYSTACHY_LLVM:+${PYSTACHY_LLVM%/}/}lli")" "$T/llvmj/lli" || exit 1
ln -s ../bin/pystachy "$T/d3/pystachy"
printf '#!/bin/sh\necho decoy\n' > "$T/d2/pystachy"
cp pystachy.py "$T/d4/pystachy.py" && chmod +x "$T/d4/pystachy.py"
# the copy of the compiler, the tools and the sources must have settled (2 s) for the cache to be written
sleep 3

pass=0; fail=0
ok() { pass=$((pass + 1)); echo "ok   $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
builds() { wc -l < "$T/built" | tr -d ' '; }
aots() { wc -l < "$T/aotbuilt" | tr -d ' '; }
# the cache's runtimes (inode and name: the bitcode, the machine code and, on Linux, the shared
# library made from it), their number, its ext glue, and the other files but the hashes (partial ones)
entries() { (cd "$B" && ls -i runtime-py-*-????????????????.bc runtime-py-*-????????????????.o runtime-py-*-????????????????.so 2> /dev/null); }
pairs() { (cd "$B" && ls runtime-py-*-????????????????.bc 2> /dev/null) | wc -l | tr -d ' '; }
glue() { (cd "$B" && ls -i runtime-py-*-????????????????.py*.bc 2> /dev/null); }
# the AOT tier's precompiled runtimes (inode and name: their objects, interfaces and late modules)
precompiled() { (cd "$B" && ls -i runtime-py-*-????????????????.aot?.o runtime-py-*-????????????????.aot?.bc runtime-py-*-????????????????.aot?.late.bc 2> /dev/null); }
nprecompiled() { precompiled | wc -l | tr -d ' '; }
libs() { (cd "$B" && ls runtime-py-*-????????????????.so 2> /dev/null) | wc -l | tr -d ' '; }
others() {
  for f in "$B"/*; do
    case ${f##*/} in
      runtime-py-*-????????????????.bc | runtime-py-*-????????????????.o | runtime-py-*-????????????????.so | runtime-py-*-????????????????.target | runtime-py-*-????????????????.py*.bc | runtime-py.hashes) ;;
      runtime-py-*-????????????????.aot?.o | runtime-py-*-????????????????.aot?.bc | runtime-py-*-????????????????.aot?.late.bc | runtime-py-*-????????????????.aot?.fail) ;;
      lljit-*-???????????????? | lljit-*-????????????????.llvm | lljit-*-????????????????.fail) ;;
      *) printf '%s ' "${f##*/}" ;;
    esac
  done
}
# pys ARGS...: the compiler under test, run by its path from $T, PYSTACHY_LLVM the wrappers (or $LLVM)
pys() { (cd "$T" && TMPDIR="$T/tmp" PYSTACHY_HOME="$H" PYSTACHY_LLVM="${LLVM-$T/llvm}" $PY "$T/bin/$me" "$@"); }
# check NAME OUTPUT BUILDS [VAR=VALUE...]: pystachy run prog.py, with VAR=VALUE in its environment (and
# the compiler run by name from directory $BYNAME if that is set), succeeds and prints OUTPUT after BUILDS builds
check() {
  c_name=$1; c_want=$2; c_n=$3; shift 3
  c_b=$(builds)
  c_got=$( (for a; do export "${a?}"; done
            if [ -n "${BYNAME-}" ]; then
              cd "$BYNAME" && TMPDIR="$T/tmp" PYSTACHY_HOME="$H" PYSTACHY_LLVM="${LLVM-$T/llvm}" $PY $me run "$T/prog.py"
            else pys run prog.py; fi) 2>&1)
  c_st=$?
  c_b=$(($(builds) - c_b))
  if [ "$c_st" = 0 ] && [ "$c_got" = "$c_want" ] && [ "$c_b" = "$c_n" ]; then ok "$c_name"
  else bad "$c_name: exited $c_st, printed '$c_got' after $c_b builds of the runtime (expected '$c_want' after $c_n)"; fi
}
same() { if [ "$(entries)" = "$1" ]; then ok "$2"; else bad "$2: the entries changed from:"; echo "$1"; echo "to:"; entries; fi; }
npairs() { if [ "$(pairs)" = "$1" ]; then ok "$2"; else bad "$2: $(pairs) entries, not $1"; entries; fi; }
clean() { if [ -z "$(others)" ] && [ -z "$(ls -A "$T/tmp")" ]; then ok "$1"; else bad "$1: $(others) $(ls -A "$T/tmp")"; fi; }
# edit FILE CONTENT: FILE gets CONTENT's bytes, in place, and its mtime back (touch -r)
edit() { cp -p "$1" "$T/ref" && cat "$2" > "$1" && touch -r "$T/ref" "$1"; }
out=$(printf '%s\n%s' "$P0" "$C0")

echo "-- the compiler: $PYS"
check "a first run builds the runtime" "$out" 1
npairs 1 "one entry: a .bc and its .o"
clean "no partial or temporary file is left"
# on Linux the JIT tier loads the runtime as a shared library, made from the .o and cached beside it
# (RTSO in the driver); a run that finds the .o without its library makes the library again
if [ "$(uname)" = Linux ]; then
  if [ "$(libs)" = 1 ]; then ok "the shared library is cached beside the .o"; else bad "$(libs) shared libraries in the cache, not 1"; fi
  if [ "$(tail -n 1 "$T/loaded")" = so ]; then ok "and lli loads it"; else bad "lli did not load the shared library"; fi
  rm -f "$B"/runtime-py-*-????????????????.so
  check "a run that finds no shared library makes it from the .o, and builds no runtime" "$out" 0
  if [ "$(libs)" = 1 ]; then ok "and caches it"; else bad "$(libs) shared libraries in the cache after it, not 1"; fi
  # a library that the run may not execute, as on a file system mounted noexec since it was cached,
  # from which lli could map nothing: Linux's access(X_OK) fails there as it does for this mode
  chmod a-x "$B"/runtime-py-*-????????????????.so
  check "a run that may not execute the cached library builds no runtime" "$out" 0
  if [ "$(tail -n 1 "$T/loaded")" = o ]; then ok "and lli links the .o instead"; else bad "lli loaded the library that the run may not execute"; fi
  chmod a+x "$B"/runtime-py-*-????????????????.so
fi
E=$(entries)
check "nothing changed: the cache is used" "$out" 0
same "$E" "the same entry, not written again"
if [ -s "$B/runtime-py.hashes" ]; then ok "the hashes of settled files are kept"; else bad "no runtime-py.hashes"; fi
b=$(builds); a=$(aots)
if pys build prog.py -o "$T/prog" && [ "$("$T/prog")" = "$out" ] && [ "$(builds)" = "$b" ] && [ "$(aots)" = $((a + 1)) ]; then
  ok "the AOT tier uses the cache, and builds its precompiled runtime"
else bad "the AOT tier: $(($(builds) - b)) builds of the runtime and $(($(aots) - a)) of its precompiled runtime, not 0 and 1"; fi
same "$E" "the AOT tier writes no runtime entry"
if [ "$(nprecompiled)" = 3 ]; then ok "the precompiled runtime is cached beside the runtime: object, interface, late module"
else bad "the precompiled runtime's files: $(precompiled)"; fi
A=$(precompiled)
if pys build prog.py -o "$T/prog" && [ "$("$T/prog")" = "$out" ] && [ "$(aots)" = $((a + 1)) ] && [ "$(precompiled)" = "$A" ]; then
  ok "the next AOT build links it, as it is"
else bad "the next AOT build: $(($(aots) - a - 1)) more builds of the precompiled runtime"; precompiled; fi
rm -f "$B"/runtime-py-*-????????????????.aot?.*
a=$(aots)
if (export CACHE_AOT_FAIL=1; pys build prog.py -o "$T/prog" 2> "$T/aot.err") && [ "$("$T/prog")" = "$out" ] && [ "$(nprecompiled)" = 0 ] && [ ! -s "$T/aot.err" ]; then
  ok "a precompiled runtime that cannot be built: the build links the runtime into the program, silently"
else bad "a precompiled runtime that cannot be built: $(precompiled) $(cat "$T/aot.err")"; fi
fails() { (cd "$B" && ls runtime-py-*-????????????????.aot?.fail 2> /dev/null) | wc -l | tr -d ' '; }
if [ "$(fails)" = 1 ]; then ok "and leaves its .fail beside the runtime"; else bad "$(fails) .fail files beside the runtime, not 1"; fi
clean "and no partial or temporary file"
if pys build prog.py -o "$T/prog" && [ "$("$T/prog")" = "$out" ] && [ "$(aots)" = $((a + 1)) ] && [ "$(nprecompiled)" = 0 ]; then
  ok "later AOT builds do not try again, and link the runtime into the program"
else bad "after a failed precompiled runtime, a later AOT build: $(($(aots) - a)) builds of it, $(precompiled)"; fi
rm -f "$B"/runtime-py-*-????????????????.aot?.fail
if pys build prog.py -o "$T/prog" && [ "$("$T/prog")" = "$out" ] && [ "$(nprecompiled)" = 3 ] && [ "$(fails)" = 0 ]; then ok "without its .fail, the next AOT build builds it"
else bad "without the .fail, the next AOT build: $(precompiled)"; fi
same "$E" "and writes no runtime entry"
check "the same tools through another path (a symbolic link): the cache is used" "$out" 0 LLVM="$T/llvm2"
same "$E" "the same entry"

# missed FILE: a same-size edit of the home's FILE, its mtime set back, misses the cache: the run
# builds the runtime, which fails as clang fails at runtime.c (CACHE_FAIL_C, at once), where a hit
# would run the program. FILE is put back, with its mtime, after it
missed() {
  sed '1s/ part / PART /' "$H/$1" > "$T/part.edit"
  if cmp -s "$H/$1" "$T/part.edit" || [ "$(wc -c < "$H/$1")" != "$(wc -c < "$T/part.edit")" ]; then
    echo "tests/cache.sh: cannot make a same-size edit of $1"; return 2
  fi
  cp -p "$H/$1" "$T/part.orig" && edit "$H/$1" "$T/part.edit" || return 2
  m_got=$( (export CACHE_FAIL_C=1; pys run prog.py) 2>&1)
  m_st=$?
  cat "$T/part.orig" > "$H/$1" && touch -r "$T/part.orig" "$H/$1" || return 2
  [ $m_st != 0 ] && echo "$m_got" | grep -q "cannot build the runtime"
}
# (the native compiler's runs take a fraction of a second, the hosted one's seconds: each file with
# the first, runtime.py and the last part with the second)
probe=$RTFILES
[ -z "$PY" ] || probe="runtime.py $(sed -n 's/^from runtime_py\.\([A-Za-z0-9_]*\) import \*$/runtime_py\/\1.py/p' runtime.py | tail -n 1)"
for f in $probe; do
  if missed $f; then ok "a same-size edit of $f, its mtime set back, misses the cache"
  else bad "a same-size edit of $f, its mtime set back, finds the cache: $f is not in the runtime's identity"; fi
done
if [ -z "$PY" ]; then
  printf '"""Not a part of the runtime: runtime.py does not name it."""\n' > "$H/runtime_py/unnamed.py"
  if missed runtime_py/unnamed.py; then bad "the control: an edit of a file that runtime.py does not name misses the cache"
  else ok "the control: an edit of a file that runtime.py does not name misses nothing (nor would one of a part left out of the identity)"; fi
  rm -f "$H/runtime_py/unnamed.py"
  mv "$H/runtime_py/strs.py" "$T/strs.py" || exit 1
  got=$(pys run prog.py 2>&1)
  st=$?
  if [ $st != 0 ] && echo "$got" | grep -q "cannot find runtime_py/strs.py in .*runtime.py names it"; then ok "a home without a part that runtime.py names: the run fails, naming it"
  else bad "a home without runtime_py/strs.py: status $st, $got"; fi
  mv "$T/strs.py" "$H/runtime_py/strs.py" || exit 1
fi
clean "the misses leave no partial or temporary file"
check "the files put back, the cache is used" "$out" 0
same "$E" "the same entry"

edit "$H/$RTP" "$T/NOT.py"
if [ "$H/$RTP" -nt "$T/ref" ] || [ "$H/$RTP" -ot "$T/ref" ] || [ "$(wc -c < "$H/$RTP")" != "$(wc -c < "$T/ref")" ]; then
  bad "the edit of $RTP did not keep its size and mtime"; fi
out=$(printf '%s\n%s' "$P1" "$C0")
check "an edit of $RTP of the same size, its mtime set back: built again" "$out" 1
npairs 1 "the new entry replaces the old"
if [ "$(nprecompiled)" = 0 ]; then ok "and removes the old runtime's precompiled runtime"; else bad "the old precompiled runtime is left: $(precompiled)"; fi
if pys build prog.py -o "$T/prog" && [ "$("$T/prog")" = "$out" ] && [ "$(nprecompiled)" = 3 ]; then ok "the next AOT build builds the new runtime's"
else bad "the new runtime's precompiled runtime: $(precompiled)"; fi
[ "$(uname)" != Linux ] || { if [ "$(libs)" = 1 ]; then ok "and its shared library the old one's"; else bad "$(libs) shared libraries in the cache, not 1"; fi; }
cat "$T/MODULO.c" > "$H/runtime.c"
check "an edit of runtime.c: built again" "$(printf '%s\n%s' "$P1" "$C1")" 1
printf '/* an edit */\n' >> "$H/ryu/common.h"
check "an edit of ryu/common.h, which runtime.c includes: built again, from the home's ryu/" "$(printf '%s\n%s' "$P1" "$C1")" 1
printf '/* an edit */\n' >> "$H/mpz/mpz.c"
check "an edit of mpz/mpz.c, which runtime.c includes: built again, from the home's mpz/" "$(printf '%s\n%s' "$P1" "$C1")" 1
check "and used then" "$(printf '%s\n%s' "$P1" "$C1")" 0
# edits while the runtime is built, after its sources were read, both with their mtimes set back
cat "$T/orig.py" > "$H/$RTP"
cp -p "$H/$RTP" "$T/ref.py" && cp -p "$H/runtime.c" "$T/ref.c" || exit 1
printf '%s\n' "cat '$T/NOT.py' > '$H/$RTP' && touch -r '$T/ref.py' '$H/$RTP' && cat '$T/orig.c' > '$H/runtime.c' && touch -r '$T/ref.c' '$H/runtime.c'" > "$T/edit.sh"
check "$RTP and runtime.c edited while the runtime is built: it holds what was read" "$(printf '%s\n%s' "$P0" "$C1")" 1 CACHE_EDIT=1
check "the next run builds the edited sources" "$out" 1
check "and the run after it uses them" "$out" 0
E=$(entries)

got=$( (export CACHE_FAIL=1 PYSTACHY_CFLAGS=-DPYSTACHY_CACHE_TEST; pys run prog.py) 2>&1)
st=$?
if [ $st != 0 ] && echo "$got" | grep -q "cannot build the runtime"; then ok "a failed llvm-link fails the run"
else bad "a failed llvm-link: status $st, $got"; fi
same "$E" "a failed build leaves no entry"
clean "nor a partial or temporary file"
check "the same flags then build the runtime" "$out" 1 PYSTACHY_CFLAGS=-DPYSTACHY_CACHE_TEST
npairs 2 "PYSTACHY_CFLAGS: an entry of their own"
check "PYSTACHY_OPT=-all: built" "$out" 1 PYSTACHY_OPT=-all
npairs 3 "PYSTACHY_OPT: an entry of its own"
all_off=$("$CPY" -c 'from src.pystachy_compiler.specs import OPTS; print(",".join("-" + name for name in reversed(OPTS)))') || exit 1
check "the same passes turned off by name: the same entry" "$out" 0 "PYSTACHY_OPT=$all_off"
check "without them, the first entry is used" "$out" 0
echo "# changed" >> "$T/llvm/opt"
sleep 3
check "opt changed: built again" "$out" 1
npairs 3 "the new entry replaces the one of the old opt"
check "and used then" "$out" 0

if [ -n "$PY" ]; then x='#x'; y='#y'; else x=x; y=y; fi
{ cat "$T/base"; printf '%s' "$x"; } > "$T/edited" && cat "$T/edited" > "$T/bin/$me" || exit 1
sleep 3
check "the compiler changed: built again" "$out" 1
cp -p "$T/bin/$me" "$T/ref" && { cat "$T/base"; printf '%s' "$y"; } > "$T/edited" && cat "$T/edited" > "$T/bin/$me" && touch -r "$T/ref" "$T/bin/$me" || exit 1
if cmp -s "$T/ref" "$T/bin/$me" || [ "$(wc -c < "$T/ref")" != "$(wc -c < "$T/bin/$me")" ]; then bad "the edit of the compiler is not of the same size"; fi
sleep 3
check "the compiler edited, the same size, its mtime set back: built again" "$out" 1
npairs 3 "the new entry replaces the old compiler's"
E=$(entries)

if [ -n "$PY" ]; then
  # Components must participate in the compiler's content fingerprint too.
  component=$(find "$T/bin/src/pystachy_compiler" -name '*.py' -type f | sort | head -1)
  [ -n "$component" ] || exit 1
  cp "$component" "$T/component-base" && { cat "$T/component-base"; printf '#x'; } > "$T/edited" && cat "$T/edited" > "$component" || exit 1
  sleep 3
  check "a compiler component changed: built again" "$out" 1
  cp -p "$component" "$T/ref" && { cat "$T/component-base"; printf '#y'; } > "$T/edited" && cat "$T/edited" > "$component" && touch -r "$T/ref" "$component" || exit 1
  if cmp -s "$T/ref" "$component" || [ "$(wc -c < "$T/ref")" != "$(wc -c < "$component")" ]; then bad "the component edit did not keep its size"; fi
  sleep 3
  check "a component edited, the same size, its mtime set back: built again" "$out" 1
  npairs 3 "the new entry replaces the old component's"
  E=$(entries)
  check "python3 pystachy.py opens ./pystachy.py, not the one on PATH: the cache is used" "$out" 0 BYNAME="$T/bin" PATH="$T/d4:$PATH"
else
  check "run by name through PATH, past a directory and a file that is not executable: the cache is used" "$out" 0 \
    BYNAME="$T" PATH="$T/d1:$T/d2:$T/bin:$PATH"
  check "run by name through a symbolic link: the cache is used" "$out" 0 BYNAME="$T" PATH="$T/d3:$PATH"
fi
same "$E" "the same entries"
check "the tools found through PATH, past a directory named clang: built with them" "$out" 0 LLVM= PATH="$T/d1:$realdir:$PATH"
npairs 4 "an entry of their own"
E=$(entries)
check "and used then" "$out" 0 LLVM= PATH="$T/d1:$realdir:$PATH"
same "$E" "the same entries"
clean "no partial or temporary file is left"

# pystachy ext: an extension module's glue (pyembed.c, pyext.c) is cached beside the runtime, by the
# same rules; the module is loaded where $CPY is CPython 3.12 or later
loads() { # loads NAME: the module of $T/so/NAME.abi3.so doubles 21
  if "$CPY" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2> /dev/null; then
    if [ "$(cd "$T/so" && "$CPY" -c "import $1; print($1.twice(21))" 2>&1)" = 42 ]; then ok "and $CPY loads the module"
    else bad "$CPY cannot load $1.abi3.so"; fi
  fi
}
mkdir -p "$T/so"
printf 'from ffi import export\n\n\n@export\ndef twice(n: int) -> int:\n    return n * 2\n' > "$T/m.py"
cp "$T/m.py" "$T/m2.py"
b=$(builds)
if pys ext m.py -o so/m.abi3.so && [ -f "$T/so/m.abi3.so" ] && [ $(($(builds) - b)) = 2 ] && [ "$(glue | wc -l | tr -d ' ')" = 2 ]; then
  ok "pystachy ext builds pyembed.c and pyext.c once, beside the cached runtime"
else bad "pystachy ext: $(($(builds) - b)) builds, glue: $(glue)"; fi
loads m
G=$(glue)
b=$(builds)
if pys ext m.py -o so/m.abi3.so && [ "$(builds)" = "$b" ] && [ "$(glue)" = "$G" ]; then ok "and uses them then"
else bad "pystachy ext again: $(($(builds) - b)) builds, glue: $(glue)"; fi
same "$E" "the runtime's entries are the same"
clean "no partial or temporary file is left"
# the JIT runner (lljit.c), on Linux: built at first use beside the runtime with $T/llvmj's tools (those
# of $T/llvm, whose runtime it finds, but the real lli, whose libLLVM the runner links), then used
if [ "$(uname)" = Linux ]; then
  tab=$(printf '\t')
  jbuilds() { wc -l < "$T/jbuilt" | tr -d ' '; }
  runners() { (cd "$B" && ls lljit-*-???????????????? 2> /dev/null) | wc -l | tr -d ' '; }
  # jrun NAME RUNNER BUILDS [VAR=VALUE...]: pystachy run prog.py prints $out, and on stderr only the
  # PYSTACHY_TIMING records, whose last program.jit_runner names RUNNER (lljit, or lli.REASON), after
  # BUILDS builds of the runner and none of the runtime
  jrun() {
    j_name=$1; j_want=$2; j_n=$3; shift 3
    j_b=$(jbuilds); j_r=$(builds)
    j_got=$( (LLVM=$T/llvmj; for a; do export "${a?}"; done; PYSTACHY_TIMING=1 pys run prog.py) 2> "$T/jrun.err")
    j_st=$?
    j_run=$(sed -n "s/^pystachy-timing${tab}program\.jit_runner\.\([^$tab]*\)$tab.*/\1/p" "$T/jrun.err" | tail -n 1)
    j_other=$(grep -cv "^pystachy-timing$tab" "$T/jrun.err")
    j_b=$(($(jbuilds) - j_b)); j_r=$(($(builds) - j_r))
    if [ "$j_st" = 0 ] && [ "$j_got" = "$out" ] && [ "$j_run" = "$j_want" ] && [ "$j_other" = 0 ] && [ "$j_b" = "$j_n" ] && [ "$j_r" = 0 ]; then ok "$j_name"
    else bad "$j_name: exited $j_st, printed '$j_got' with $j_run after $j_b builds of the runner and $j_r of the runtime (expected $j_want after $j_n)"
      grep -v "^pystachy-timing$tab" "$T/jrun.err" | head -5; fi
  }
  # (the runs above with the real tools found through PATH built a runner of their own, under another
  # name: removed, so that the cache holds this section's alone)
  rm -f "$B"/lljit-*
  jrun "a first run builds the JIT runner beside the runtime, which runs the program" lljit 1
  if [ "$(runners)" = 1 ]; then ok "one runner in the cache"; else bad "$(runners) runners in the cache, not 1"; fi
  jrun "the next run uses it" lljit 0
  printf '/* an edit */\n' >> "$H/lljit.c"
  jrun "an edit of lljit.c: built again" lljit 1
  if [ "$(runners)" = 1 ]; then ok "and the new runner replaces the old"; else bad "$(runners) runners in the cache, not 1"; fi
  # a runner that the run may not execute, as on a file system mounted noexec since it was cached
  chmod a-x "$B"/lljit-*-????????????????
  jrun "a runner that the run may not execute: lli runs the program" lli.not-executable 0
  chmod a+x "$B"/lljit-*-????????????????
  cp "$H/lljit.c" "$T/lljit.c" && printf '#error a runner that cannot be built\n' >> "$H/lljit.c" || exit 1
  jrun "a runner that cannot be built: lli runs the program, silently" lli.build 1
  jrun "and later runs do not build it again" lli.build 0
  cp "$T/lljit.c" "$H/lljit.c" || exit 1
  jrun "lljit.c repaired: built and used again" lljit 1
  # a runner removed after the run checked it (as another run publishing a newer one removes it)
  jrun "a runner removed before the run becomes it: lli runs the same bitcode" lli.removed 0 CACHE_RM_RUNNER=1
  jrun "the next run builds it again" lljit 1
  jrun "PYSTACHY_JIT_LAUNCHER=lli: lli runs the program" lli.forced 0 PYSTACHY_JIT_LAUNCHER=lli
  jrun "an lli that is a script, as a wrapper may be: lli runs the program" lli.no-libLLVM 0 LLVM="$T/llvm"
  if [ "$(runners)" = 1 ]; then ok "one runner in the cache"; else bad "$(runners) runners in the cache, not 1"; fi
  same "$E" "the runtime's entries are the same"
  clean "no partial or temporary file is left"
fi
# a tool whose times have not settled (opt's mtime in the future): each run builds a runtime (and
# glue) of its own, which it uses, publishes nothing and leaves nothing
touch -t 203001010000 "$T/llvm/opt"
check "a tool not settled: a run builds a runtime of its own" "$out" 1
same "$E" "and publishes nothing"
clean "and leaves nothing"
b=$(builds); a=$(aots); A=$(precompiled)
if pys build prog.py -o "$T/prog" && [ "$("$T/prog")" = "$out" ] && [ "$(builds)" = $((b + 1)) ] && [ "$(aots)" = "$a" ] && [ "$(precompiled)" = "$A" ]; then
  ok "an AOT build links a runtime of its own into the program, and builds no precompiled runtime"
else bad "an AOT build with a tool not settled: $(($(builds) - b)) builds of the runtime, $(($(aots) - a)) of the precompiled runtime"; fi
same "$E" "and publishes no runtime"
clean "and leaves nothing"
b=$(builds)
if pys ext m2.py -o so/m2.abi3.so && [ -f "$T/so/m2.abi3.so" ] && [ $(($(builds) - b)) = 3 ]; then
  ok "pystachy ext builds a runtime and glue of its own"
else bad "pystachy ext with a tool not settled: $(($(builds) - b)) builds"; fi
loads m2
same "$E" "and publishes no runtime"
if [ "$(glue)" = "$G" ]; then ok "nor glue"; else bad "glue published: $(glue)"; fi
clean "and leaves nothing"
touch "$T/llvm/opt"
sleep 3
E=$(entries)

# last, as it leaves a partial file and a temporary directory behind (as a killed build does)
cat "$T/orig.py" > "$H/$RTP"
got=$( (export CACHE_KILL=1; pys run prog.py) 2>&1)
st=$?
if [ $st != 0 ]; then ok "a build killed after opt ends the run"; else bad "a killed build: status 0, $got"; fi
same "$E" "and writes no entry"
out=$(printf '%s\n%s' "$P0" "$C0")
check "the next run builds the runtime" "$out" 1
npairs 4 "and its entry replaces the old"
# host paths reach the program as their UTF-8 bytes (#1517): sys.prefix names the home, __file__
# the program's file, and importlib.metadata finds a distribution beside the program
mkdir -p "$T/cachedemo-1.0.dist-info" && printf 'Name: cachedemo\nVersion: 1.0\n' > "$T/cachedemo-1.0.dist-info/METADATA"
printf 'import os, sys\nfrom importlib.metadata import version\nprint(os.path.isdir(sys.prefix), os.path.basename(sys.prefix), os.path.isfile(__file__), version("cachedemo"))\n' > "$T/prefix.py"
got=$(pys run prefix.py 2>&1)
if [ "$got" = "True home True 1.0" ]; then ok "sys.prefix, __file__ and importlib.metadata's search path, in a directory named with a non-ASCII character"
else bad "host paths in a directory named with a non-ASCII character: printed '$got', not 'True home True 1.0'"; fi
# a directory whose name is not UTF-8 (#1523): its byte reaches __file__ and importlib.metadata's
# search path unchanged, as CPython's surrogateescape keeps it (a file system that refuses such
# a name, as macOS's do, skips the check)
U=$T/$(printf 'raw\377')
if mkdir -p "$U/rawdemo-2.0.dist-info" 2> /dev/null; then
  printf 'Name: rawdemo\nVersion: 2.0\n' > "$U/rawdemo-2.0.dist-info/METADATA"
  printf 'import os\nfrom importlib.metadata import version\nprint(os.path.isfile(__file__), __file__.encode("utf-8", "surrogateescape").endswith(b"/raw\\xff/p.py"), version("rawdemo"))\n' > "$U/p.py"
  got=$(pys run "$U/p.py" 2>&1)
  if [ "$got" = "True True 2.0" ]; then ok "__file__ and importlib.metadata's search path, in a directory whose name is not UTF-8"
  else bad "host paths in a directory whose name is not UTF-8: printed '$got', not 'True True 2.0'"; fi
else
  echo "skip a directory whose name is not UTF-8: this file system refuses it"
fi
echo "$pass passed, $fail failed"
[ $fail = 0 ]
