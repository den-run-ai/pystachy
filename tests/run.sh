#!/bin/sh
# Differential tests (the corpus's layout: tests/corpus.sh). Every program tests/programs/AREA/NAME.py
# must print exactly what CPython printed (stdout + exit code, recorded in NAME.out beside it) both
# JIT-run and AOT-compiled; where CPython wrote to stderr, the last line (NAME.err) must match too,
# and where it wrote none (no NAME.err), the program must write none either; an AOT build writes
# none. Stdin comes from NAME.in; where NAME.full exists, stdout is /dev/full (writing it fails);
# where NAME.path exists, it is PYSTACHY_PATH (as PYTHONPATH was for tests/record.sh). A program
# named *_closed_stdin, *_closed_stdout or *_closed_stderr starts with that descriptor closed, for
# which CPython's sys.stdin, sys.stdout or sys.stderr is None.
# A test program dies by no signal but SIGTERM and SIGINT: bash as sh reports a death by another
# one with the process ID (and "core dumped" or not, by ulimit -c: 0 here, so that no core file
# lands in the tree). Every case runs on an 8 MiB stack (ulimit -s 8192, CI's and the usual size),
# which decides where deep recursion meets the native stack's floor
# (tests/deviations/recursion_native_stack.py), whatever the caller's.
# PYSTACHY_GC_STRESS_PROGRAM=N makes the programs collect every N allocations (JIT and AOT), whatever
# PYSTACHY_GC_STRESS gives the compiler that builds them.
# Every tests/errors/AREA/*.py must be rejected with the message in its first line (rtmode_*.py as
# "pystachy rt" compiles runtime.py; its NAME.path, if any, is PYSTACHY_PATH): exit status 1, and
# one line on stderr, the diagnostic FILE:LINE: error: MESSAGE, which holds the expected message;
# and every tests/deviations/*.py must print its hand-written .out (documented deviations from
# CPython; stdin from its NAME.in too). "pystachy check", which only parses, must accept the programs syntax_*.py and report
# the error of a rejection syntax_*.py whose error is in its own file.
# Without FILEs, it runs every case, and fails first if a test lies where none is looked for (a
# program or rejection directly in tests/, from before the corpus's areas: corpus_strays).
# What the compiler's check of the IR it builds finds is an error (PYSTACHY_IRCHECK=1, unless set
# otherwise: by default it would be a warning, and the case would pass).
# The cases run in PYSTACHY_JOBS workers at once (default: one per CPU), each taking the next case
# no other worker has claimed (mkdir is atomic); the report lists them in the same order whatever
# the number of workers. Worker 0 runs in this shell and is the only one to take the cases about
# SIGINT: the other workers are asynchronous jobs, which start with SIGINT ignored.
# PYSTACHY_CASE_TIMES=FILE appends a line "MILLISECONDS CASE" as each case finishes, so a run that is
# killed keeps the times of the cases it finished: the wall-clock time its worker took (needs GNU date's
# %N; tools/case_weights.py turns such files into the weights that balance tests/corpus.sh's shards).
# Mode wasm (wasm/README.md) builds each program for wasm32-wasi through LLVM and runs it
# under Node's WASI; mode wasm-tir emits it from its typed IR module without LLVM (wasm/tir_wasm.py),
# through LLVM where the emitter refuses it (WASM_TIR_LOG names which).
# usage: tests/run.sh [COMPILER [MODES [FILE...]]]   (default: ./pystachy "jit aot" and every case;
#        e.g. "python3 pystachy.py", or tests/run.sh ./pystachy jit tests/programs/strings/str_*.py
#        tests/errors/syntax/x.py; FILEs are relative to the repository root)
cd "$(dirname "$0")/.." || exit 1
. tests/corpus.sh
# shellcheck disable=SC3045 # (ulimit -c is not POSIX, but dash, bash, ksh and busybox have it)
ulimit -c 0 2> /dev/null
# shellcheck disable=SC3045 # (and -s)
ulimit -s 8192 2> /dev/null
PYS=${1:-./pystachy}
MODES=${2:-jit aot}
if [ $# -gt 2 ]; then shift 2; else set --; fi
nsel=$#
T=$(mktemp -d "${TMPDIR:-/tmp}/pystachy-tests.XXXXXX") || exit 1
pids=
trap 'rm -rf "$T"' EXIT
# Each FILE is a case, run once (two copies of a case would write the same files at once, from two
# workers). One pass checks them all, marking each case's path in $T/seen with the shell's own
# redirection: only a list that names a case twice, or one with a leading ./, is built again, without
# repeats, since appending the arguments one at a time takes time quadratic in their number (seconds
# for the corpus's halves); a list of distinct cases stands as it is.
again=
for f; do
  g=${f#./}; [ "$g" = "$f" ] || again=1; f=$g
  case $f in tests/programs/*/*.py | tests/deviations/*.py | tests/errors/*/*.py) [ -f "$f" ] ;; *) false ;; esac || {
    echo "tests/run.sh: not a test: $f (programs are tests/programs/AREA/*.py, rejections tests/errors/AREA/*.py)" >&2; exit 2; }
  [ -z "$again" ] || continue
  [ -d "$T/seen/${f%/*}" ] || mkdir -p "$T/seen/${f%/*}" || exit 1
  if [ -e "$T/seen/$f" ]; then again=1; else : > "$T/seen/$f"; fi
done
if [ -n "$again" ]; then
  seen=" "
  for f; do
    f=${f#./}
    case $seen in *" $f "*) continue ;; esac
    seen="$seen$f "; set -- "$@" "$f"
  done
  shift $nsel
fi
if [ $nsel = 0 ]; then
  corpus_strays > "$T/strays"
  if [ -s "$T/strays" ]; then
    echo "tests/run.sh: no run tests these files, which lie outside the corpus's areas (tests/corpus.sh):" >&2
    cat "$T/strays" >&2; exit 2
  fi
  corpus > "$T/corpus"
  # (split at newlines alone, with globbing off: in time linear in the corpus's size)
  set -f; IFS='
'
  # shellcheck disable=SC2046 # (one case a line)
  set -- $(cat "$T/corpus")
  unset IFS; set +f
fi
[ $# != 0 ] || { echo "tests/run.sh: no test cases" >&2; exit 2; }
export PYSTACHY_IRCHECK="${PYSTACHY_IRCHECK:-1}"
JOBS=${PYSTACHY_JOBS:-$( (nproc || getconf _NPROCESSORS_ONLN) 2> /dev/null)}
case $JOBS in '' | *[!0-9]* | 0) JOBS=1 ;; esac
XENV=${PYSTACHY_GC_STRESS_PROGRAM:+env PYSTACHY_GC_STRESS=$PYSTACHY_GC_STRESS_PROGRAM}  # (an AOT or Wasm program's)
TIMES=${PYSTACHY_CASE_TIMES:-}
if [ -n "$TIMES" ]; then
  case $(date +%s%N) in
    '' | *[!0-9]*) echo "tests/run.sh: no case times (PYSTACHY_CASE_TIMES needs date +%s%N, GNU date's)" >&2; TIMES= ;;
  esac
fi
# Ctrl-C or TERM: name the cases that were running (on fd 4, this script's stdout), stop the workers
trap 'for f in "$T"/now.*; do [ -f "$f" ] && echo "INTERRUPTED while running $(cat "$f")" >&4; done; kill $pids 2> /dev/null; exit 130' INT TERM
exec 3> /dev/full 4>&1
# the cases about SIGINT, found once (one grep, not one per case and worker)
SIG=" $(grep -lE 'kill -INT|KeyboardInterrupt' "$@" | while read -r f; do printf '%s ' "$f"; done)"

# Each case adds to $pass and $fail and prints what the report shows for it.
program() { # tests/programs/AREA/NAME.py, its sidecars B.in, B.out... (B: the path without .py)
  b=${1%.py}; n=${b##*/}; in=/dev/null; [ -f "$b.in" ] && in="$b.in"
  o=1; [ -f "$b.full" ] && o=3
  si=0 se=2                            # (<&$si >&$o 2>&$se: "-" closes that descriptor)
  case $n in *_closed_stdin) si=- ;; *_closed_stdout) o=- ;; *_closed_stderr) se=- ;; esac
  mp=$PYSTACHY_PATH
  if [ -f "$b.path" ]; then
    mp=$(sh tests/prepare_path.sh "$1" "$T") || {
      fail=$((fail + 1)); echo "FAIL $n: cannot prepare import path"; return;
    }
  fi
  for mode in $MODES; do
    # the program's stderr goes to $n.err, an AOT build's to $n.build, which must stay empty (what
    # pystachy run writes before it becomes the program goes to $n.err: it must be nothing too)
    : > "$T/$n.build"; : > "$T/$n.err"
    if [ $mode = jit ]; then
      (PYSTACHY_PATH=$mp $PYS run "$1" a1 a2 < "$in" <&$si >&$o 2>&$se; echo "[exit $?]") > "$T/$n.$mode" 2> "$T/$n.err"
    elif [ $mode = wasm ] || [ $mode = wasm-tir ]; then
      PYSTACHY_PATH=$mp PYSTACHY=$PYS wasm/build.sh "$([ $mode = wasm ] && echo program || echo tir)" "$1" "$T/$n.exe.wasm" 2> "$T/$n.build" &&
        ($XENV $WASMRUN "$T/$n.exe.wasm" a1 a2 < "$in" <&$si >&$o 2>&$se; echo "[exit $?]") > "$T/$n.$mode" 2> "$T/$n.err"
    else
      PYSTACHY_PATH=$mp $PYS build "$1" -o "$T/$n.exe" 2> "$T/$n.build" &&
        ($XENV "$T/$n.exe" a1 a2 < "$in" <&$si >&$o 2>&$se; echo "[exit $?]") > "$T/$n.$mode" 2> "$T/$n.err"
    fi
    if cmp -s "$T/$n.$mode" "$b.out" && [ ! -s "$T/$n.build" ] &&
      if [ -f "$b.err" ]; then [ "$(tail -1 "$T/$n.err")" = "$(cat "$b.err")" ]; else [ ! -s "$T/$n.err" ]; fi; then
      pass=$((pass + 1)); else
      fail=$((fail + 1)); echo "FAIL $n ($mode)"; diff "$b.out" "$T/$n.$mode" | head -10
      if [ -f "$b.err" ]; then echo "  stderr: want '$(cat "$b.err")', got '$(tail -1 "$T/$n.err")'"
      elif [ -s "$T/$n.err" ]; then echo "  stderr: want none (CPython wrote none), got:"; fi
      head -5 "$T/$n.err"
      [ ! -s "$T/$n.build" ] || { echo "  build's stderr:"; head -5 "$T/$n.build"; }
    fi
  done
  case $n in
    syntax_*)
      if $PYS check "$1" > "$T/chk.$n" 2>&1 && [ ! -s "$T/chk.$n" ]; then pass=$((pass + 1)); else
        fail=$((fail + 1)); echo "FAIL $n (check)"; head -5 "$T/chk.$n"; fi ;;
  esac
}
# Documented deviations from CPython: tests/deviations/*.out is written by hand and holds
# stdout and stderr together (the runtime flushes stdout before reporting an error). An
# executable's traceback, which names this checkout's files, goes before the comparison: .out
# holds an uncaught error's last line, as JIT code reports it.
untraced() { sed '/^Traceback (most recent call last):$/,/^[^ ]/{/^Traceback (most recent call last):$/d;/^  /d;}' "$1"; }
deviation() { # tests/deviations/NAME.py, NAME.path beside it where it imports a helper package
  n=${1##*/}; n=${n%.py}; exp="tests/deviations/$n.out"; in=/dev/null; [ -f "${1%.py}.in" ] && in="${1%.py}.in"
  mp=$PYSTACHY_PATH
  if [ -f "${1%.py}.path" ]; then
    mp=$(sh tests/prepare_path.sh "$1" "$T") || {
      fail=$((fail + 1)); echo "FAIL deviations/$n: cannot prepare import path"; return;
    }
  fi
  for mode in $MODES; do
    if [ $mode = jit ]; then
      (PYSTACHY_PATH=$mp $PYS run "$1" a1 a2 < "$in" 2>&1; echo "[exit $?]") > "$T/dev.$n.$mode"
    elif [ $mode = wasm ] || [ $mode = wasm-tir ]; then
      { PYSTACHY_PATH=$mp PYSTACHY=$PYS wasm/build.sh "$([ $mode = wasm ] && echo program || echo tir)" "$1" "$T/dev.$n.exe.wasm" 2>&1 && $XENV $WASMRUN "$T/dev.$n.exe.wasm" a1 a2 < "$in" 2>&1; echo "[exit $?]"; } > "$T/dev.$n.$mode"
    else
      { PYSTACHY_PATH=$mp $PYS build "$1" -o "$T/dev.$n.exe" 2>&1 && $XENV "$T/dev.$n.exe" a1 a2 < "$in" 2>&1; echo "[exit $?]"; } > "$T/dev.$n.$mode"
    fi
    untraced "$T/dev.$n.$mode" > "$T/dev.$n.$mode.untraced"
    if cmp -s "$T/dev.$n.$mode.untraced" "$exp"; then pass=$((pass + 1)); else
      fail=$((fail + 1)); echo "FAIL deviations/$n ($mode)"; diff "$exp" "$T/dev.$n.$mode.untraced" | head -10; fi
  done
}
# A rejection exits with status 1 and writes one line to stderr, the diagnostic FILE:LINE: error:
# MESSAGE, which holds the expected message (diag ERRFILE: that is what ERRFILE holds, and nothing
# after that line's newline: the second read finds no data, not even text without a newline)
diag() {
  { IFS= read -r line && ! IFS= read -r more && [ -z "$more" ]; } < "$1" || return 1
  case $line in *.py:[0-9]*": error: "*) ;; *) return 1 ;; esac
  case $line in *"$want"*) ;; *) return 1 ;; esac
}
rejection() { # tests/errors/AREA/NAME.py
  n=${1##*/}; n=${n%.py}
  IFS= read -r want < "$1"
  want=${want#"# error: "}
  how=ir
  case $n in rtmode_*) how=rt ;; esac  # compiled as runtime.py is
  mp=$PYSTACHY_PATH
  if [ -f "${1%.py}.path" ]; then
    mp=$(sh tests/prepare_path.sh "$1" "$T") || {
      fail=$((fail + 1)); echo "FAIL $n: cannot prepare import path"; return;
    }
  fi
  PYSTACHY_PATH=$mp $PYS $how "$1" > /dev/null 2> "$T/rej.$n"; st=$?
  if [ $st = 1 ] && diag "$T/rej.$n"; then pass=$((pass + 1)); else
    fail=$((fail + 1)); echo "FAIL $1: expected error '$want', got (exit $st): $(cat "$T/rej.$n")"; fi
  case $n:$want in
    syntax_*:"$n.py:"*)
      $PYS check "$1" > /dev/null 2> "$T/chk.$n"; st=$?
      if [ $st = 1 ] && diag "$T/chk.$n"; then pass=$((pass + 1)); else
        fail=$((fail + 1)); echo "FAIL $1 (check): expected error '$want', got (exit $st): $(cat "$T/chk.$n")"; fi ;;
  esac
}
# worker K CASE...: each case no worker has claimed yet (claiming creates $T/c.I), the cases about
# SIGINT only if K is 0; case I's report goes to $T/I.log and its counts to $T/I.n
worker() {
  k=$1; shift; i=0
  for t; do
    if [ ! -d "$T/c.$i" ]; then
      case $SIG in *" $t "*) [ "$k" = 0 ] ;; *) true ;; esac && mkdir "$T/c.$i" 2> /dev/null && {
        pass=0; fail=0; echo "$t" > "$T/now.$k"
        [ -z "$TIMES" ] || t0=$(date +%s%N)
        {
          case $t in
            tests/deviations/*) deviation "$t" ;;
            tests/errors/*/*) rejection "$t" ;;
            *) program "$t" ;;
          esac
        } > "$T/$i.log" 2>&1
        # one append per finished case (as tools/irsame.sh): no worker rewrites another's line
        [ -z "$TIMES" ] || printf '%s %s\n' "$((($(date +%s%N) - t0) / 1000000))" "$t" >> "$TIMES"
        echo "$pass $fail" > "$T/$i.n"
      }
    fi
    i=$((i + 1))
  done
  rm -f "$T/now.$k"
}
# the cached runtime is built once, before the workers start (each would rebuild a stale one);
# so is the WebAssembly runtime of mode wasm (wasm/README.md)
# (a WebAssembly program that runs past 120 s is stopped: a busy loop on what WASI cannot do)
WASMRUN="node --disable-warning=ExperimentalWarning wasm/run.mjs --runtime ${WASM_RUNTIME:-build/wasm}/runtime.wasm"
if command -v timeout > /dev/null 2>&1; then WASMRUN="timeout 120 $WASMRUN"; fi
case " $MODES " in
  *" wasm "* | *" wasm-tir "*) PYSTACHY=$PYS wasm/build.sh runtime || { echo "tests/run.sh: cannot build the WebAssembly runtime" >&2; exit 1; } ;;
esac
case " $MODES " in
  *" wasm-tir "*) PYSTACHY=$PYS wasm/build.sh runtime-wasm || { echo "tests/run.sh: cannot build runtime.wasm" >&2; exit 1; } ;;
esac
echo pass > "$T/warm.py" || exit 1
if $PYS run "$T/warm.py" > "$T/warm.log" 2>&1; then :; else
  st=$?
  echo "tests/run.sh: runtime cache preparation failed (exit $st)" >&2
  cat "$T/warm.log" >&2
  exit 1
fi
k=1
while [ $k -lt "$JOBS" ]; do
  worker $k "$@" &
  pids="$pids $!"; k=$((k + 1))
done
worker 0 "$@"
wait
pass=0; fail=0; i=0
for t; do
  if [ -f "$T/$i.n" ]; then
    # Successful cases normally have empty logs; keep missing-file diagnostics and failure output.
    if [ ! -f "$T/$i.log" ] || [ -s "$T/$i.log" ]; then cat "$T/$i.log"; fi
    read -r p f < "$T/$i.n"
    pass=$((pass + p)); fail=$((fail + f))
  else
    fail=$((fail + 1)); echo "FAIL $t: no result (its worker died)"
  fi
  i=$((i + 1))
done
[ $nsel = 0 ] || echo "selected $# cases"
echo "$pass passed, $fail failed"
[ $fail = 0 ]
