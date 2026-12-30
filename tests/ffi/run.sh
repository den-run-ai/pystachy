#!/bin/sh
# FFI tests (docs/ffi.md). Each runs JIT and AOT, the programs collecting every 7 allocations
# (PYSTACHY_GC_STRESS_PROGRAM; 1 for an extension module, 50 for py_release, none for py_big,
# py_sizeof and the ext client memclient.py, which check peak memory):
#   tests/ffi/c_*.py       @ffi.extern (libc, libm, and tests/ffi/ffitest.c built as
#                          libpystachy-ffitest.so on LD_LIBRARY_PATH): stdout and "[exit N]" must be
#                          tests/ffi/NAME.out, which CPython printed with tools/rt_cpython on PYTHONPATH,
#                          and for a run that fails, "[stderr] " and the last line of stderr (the error
#                          raised; libm's architecture-dependent loader directory is omitted;
#                          --record writes the same normalized form)
#   tests/ffi/errors/*.py  rejected with the message in the first line ("pystachy ext" for ext_*.py)
#   tests/ffi/py_*.py      lib/pyobj.py, CPython embedded: stdout, exit status and the last line of
#                          stderr must be what $PY prints running the file with tools/rt_cpython on
#                          PYTHONPATH; the program embeds $PY's own libpython (and its PYTHONHOME), and
#                          its AOT build finds the modules beside it through PYTHONPATH (sys.path[0] is
#                          the executable's directory); NAME.in is its stdin, NAME.args its arguments
#                          (words for sh's eval) and NAME.env variables set for both runs
#   tests/ffi/ext/*.py     pystachy ext: the modules that import export from ffi become extension
#                          modules (abi3; abi3t on a free-threaded CPython), and each client prints with
#                          them what it prints with their source and tools/rt_cpython (its 'loaded' and
#                          'gil' lines aside: they name the file, and the GIL an extension turns on),
#                          and exits with status 0 (so that a check of its own that fails both runs
#                          alike fails the case too)
# What the compiler's check of the IR it builds finds is an error (PYSTACHY_IRCHECK=1, unless set otherwise).
# The c_ and error cases need no python: without $PY (default python3, 3.12 or later, with a shared
# libpython) the py_ and ext cases are skipped, and the report says so.
# usage: tests/ffi/run.sh [COMPILER [MODES]]   (default: ./pystachy "jit aot"), or tests/ffi/run.sh --record
cd "$(dirname "$0")/../.." || exit 1
PY=${PY:-python3}
TW=$(pwd)/tools/rt_cpython
T=${TMPDIR:-/tmp}/pystachy-ffi.$$
rm -rf "$T"; mkdir "$T" || exit 1
trap 'rm -rf "$T"' EXIT
trap 'exit 130' INT TERM
# c_lib.py's library; and a de_DE.UTF-8 locale (a comma for the decimal point) for py_locale.py and
# ext/fmclient.py, if localedef can build one (else they print that there is none, both runs alike)
${CC:-cc} -shared -fPIC tests/ffi/ffitest.c -o "$T/libpystachy-ffitest.so" || exit 1
export LD_LIBRARY_PATH="$T${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
mkdir -p "$T/locales"
localedef -i de_DE -f UTF-8 "$T/locales/de_DE.UTF-8" > /dev/null 2>&1
export LOCPATH="$T/locales"
# stderr's last line after "[exit N]" of a run that failed: cerr OUT ERR
cerr() {
  if [ "$(tail -1 "$1")" != "[exit 0]" ]; then
    # glibc reports libm's absolute loader path, which changes with architecture
    # and distribution. Preserve the error type, library and exact symbol text.
    ffi_last_error=$(tail -1 "$2" | sed 's@^\(AttributeError: \)/[^:]*/\(libm\.so\.6: undefined symbol: \)@\1\2@')
    printf '[stderr] %s\n' "$ffi_last_error" >> "$1"
  fi
}
if [ "$1" = --record ]; then
  for f in tests/ffi/c_*.py; do
    (PYTHONPATH=$TW env -u PYTHONUNBUFFERED "$PY" "$f" a1 a2 < /dev/null; echo "[exit $?]") > "${f%.py}.out" 2> "$T/rec.err"
    cerr "${f%.py}.out" "$T/rec.err"
    echo "${f%.py}.out: $(tail -1 "${f%.py}.out")"
  done
  exit 0
fi
PYS=${1:-./pystachy}
MODES=${2:-jit aot}
export PYSTACHY_IRCHECK="${PYSTACHY_IRCHECK:-1}"  # (what the IR check finds is an error, as in tests/run.sh)
pass=0; fail=0; skipped=
ok() { pass=$((pass + 1)); }
bad() { fail=$((fail + 1)); echo "FAIL $*"; }

# @ffi.extern
for f in tests/ffi/c_*.py; do
  n=$(basename "$f" .py)
  for mode in $MODES; do
    if [ "$mode" = jit ]; then
      (PYSTACHY_GC_STRESS_PROGRAM=7 $PYS run "$f" a1 a2 < /dev/null; echo "[exit $?]") > "$T/$n.$mode" 2> "$T/$n.err"
    else
      $PYS build "$f" -o "$T/$n.exe" 2> "$T/$n.err" && (PYSTACHY_GC_STRESS=7 "$T/$n.exe" a1 a2 < /dev/null; echo "[exit $?]") > "$T/$n.$mode" 2>> "$T/$n.err"
    fi
    cerr "$T/$n.$mode" "$T/$n.err"
    if cmp -s "$T/$n.$mode" "tests/ffi/$n.out"; then ok; else bad "$n ($mode)"; diff "tests/ffi/$n.out" "$T/$n.$mode" | head -10; head -5 "$T/$n.err"; fi
  done
done
for f in tests/ffi/errors/*.py; do
  n=$(basename "$f" .py); want=$(head -1 "$f" | sed 's/^# error: //'); how=ir
  case $n in ext_*) how=ext ;; esac
  if $PYS $how "$f" -o "$T/rej.out" > /dev/null 2> "$T/rej.$n" || ! grep -qF "$want" "$T/rej.$n"; then
    bad "$f: expected error '$want', got: $(cat "$T/rej.$n")"; else ok; fi
done

# CPython: $PY 3.12 or later, and its shared libpython (in LIBDIR, or a relocated build's lib/)
info=$("$PY" -c 'import os, sys, sysconfig as s
d, l = s.get_config_var("LIBDIR") or "", s.get_config_var("INSTSONAME") or ""
p = [x for x in (os.path.join(d, l), os.path.join(sys.base_prefix, "lib", l)) if ".so" in l and os.path.exists(x)]
print(p[0] if sys.version_info >= (3, 12) and p else "-", sys.base_prefix,
      "t" if s.get_config_var("Py_GIL_DISABLED") else "-", sys.version_info[1])' 2> /dev/null)
# shellcheck disable=SC2086
set -- ${info:--}
LIBPY=${1#-}; HOME_PY=$2; FT=${3#-}; MINOR=$4
# compare FILE-A FILE-B: stdout + exit status, then stderr's last line (files NAME.out, NAME.err)
same() { cmp -s "$1.out" "$2.out" && [ "$(tail -1 "$1.err")" = "$(tail -1 "$2.err")" ]; }
show() { diff "$1.out" "$2.out" | head -10; echo "  stderr: want '$(tail -1 "$1.err")', got '$(tail -1 "$2.err")'"; }
if [ -z "$LIBPY" ]; then
  skipped="the py_ and ext cases (no $PY 3.12+ with a shared libpython)"
else
  # lib/pyobj.py: CPython embedded
  for f in tests/ffi/py_*.py; do
    n=$(basename "$f" .py); st=3; [ "$n" = py_release ] && st=50; case "$n" in py_big | py_sizeof) st=0 ;; esac
    case "$n:$PYS" in py_coerce:*" -m pystachy"* | py_coerce:*pystachy.py*) skipped="${skipped:+$skipped; }py_coerce (the CPython-hosted compiler's own locale coercion reaches the program)"; continue ;; esac
    in=/dev/null; [ -f "tests/ffi/$n.in" ] && in=tests/ffi/$n.in
    args=; [ -f "tests/ffi/$n.args" ] && args=$(cat "tests/ffi/$n.args")
    vars=; [ -f "tests/ffi/$n.env" ] && vars=$(cat "tests/ffi/$n.env")
    # shellcheck disable=SC2086
    (eval "set -- $args"; env $vars PYTHONPATH="$TW" "$PY" "$f" "$@" < "$in" > "$T/$n.t.out" 2> "$T/$n.t.err"; echo "[exit $?]" >> "$T/$n.t.out")
    for mode in $MODES; do
      if [ "$mode" = jit ]; then
        # shellcheck disable=SC2086
        (eval "set -- $args"; env $vars PYTHONHOME="$HOME_PY" PYSTACHY_LIBPYTHON="$LIBPY" PYSTACHY_GC_STRESS_PROGRAM=$st $PYS run "$f" "$@" < "$in" > "$T/$n.$mode.out" 2> "$T/$n.$mode.err"; echo "[exit $?]" >> "$T/$n.$mode.out")
      else
        # shellcheck disable=SC2086
        PYSTACHY_LIBPYTHON=$LIBPY $PYS build "$f" -o "$T/$n.exe" 2> "$T/$n.$mode.err" &&
          (eval "set -- $args"; env $vars PYTHONPATH=tests/ffi PYTHONHOME="$HOME_PY" PYSTACHY_GC_STRESS=$st "$T/$n.exe" "$@" < "$in" > "$T/$n.$mode.out" 2>> "$T/$n.$mode.err"; echo "[exit $?]" >> "$T/$n.$mode.out")
      fi
      if same "$T/$n.t" "$T/$n.$mode"; then ok; else bad "$n ($mode, CPython 3.$MINOR$FT embedded)"; show "$T/$n.t" "$T/$n.$mode"; fi
    done
  done
  # pystachy ext: abi3 (3.12+ GIL builds) or abi3t (3.15+, needed by free-threaded ones)
  abi=abi3; [ -n "$FT" ] && abi=abi3t
  if [ -n "$FT" ] && [ "$MINOR" -lt 15 ]; then
    skipped="${skipped:+$skipped; }the ext cases (a free-threaded CPython before 3.15 loads no extension module of Pystachy's)"
  else
    mkdir -p "$T/src" "$T/so"
    cp tests/ffi/ext/*.py "$T/src/"; cp tests/ffi/ext/*.py "$T/so/"
    for f in tests/ffi/ext/*.py; do
      n=$(basename "$f" .py)
      grep -q '^from ffi import export' "$f" || continue
      rm -f "$T/so/$n.py"
      if $PYS ext "$f" --abi $abi -o "$T/so/$n.$abi.so" 2> "$T/ext.$n.err"; then ok; else bad "pystachy ext $f"; head -5 "$T/ext.$n.err"; fi
    done
    for c in client.py client2.py avclient.py reclient.py recguardclient.py recthreadclient.py recsmallclient.py recdeepclient.py recmapclient.py pk3.py use3.py rdclient.py memclient.py wrclient.py fmclient.py bxclient.py pwclient.py aioclient.py cbclient.py cellboxclient.py; do
      st=1; [ "$c" = memclient.py ] && st=0
      for d in src so; do
        tw=; [ $d = src ] && tw=$TW
        (cd "$T/$d" && PYTHONPATH=$tw PYSTACHY_GC_STRESS=$st "$PY" -W ignore "$c" a b < /dev/null > "$T/$c.$d" 2>&1; echo "[exit $?]" >> "$T/$c.$d")
        grep -v -e '^loaded ' -e '^gil ' "$T/$c.$d" > "$T/$c.$d.cmp"
      done
      if cmp -s "$T/$c.src.cmp" "$T/$c.so.cmp" && [ "$(tail -1 "$T/$c.so.cmp")" = "[exit 0]" ]; then
        ok
      elif [ "$c" = recmapclient.py ] && cmp -s "$T/$c.src.cmp" "$T/$c.so.cmp" &&
           [ "$(tail -1 "$T/$c.so.cmp")" = "[exit 77]" ] && grep -q '^SKIP ' "$T/$c.so.cmp"; then
        skipped="${skipped:+$skipped; }ext client $c ($(grep '^SKIP ' "$T/$c.so.cmp" | tr '\n' ';'))"
      else
        bad "ext client $c (CPython 3.$MINOR$FT, $abi)"; diff "$T/$c.src.cmp" "$T/$c.so.cmp" | head -10; tail -3 "$T/$c.so.cmp"
      fi
    done
    # Replay the recorded schema-free corpus through the actual imported module. Its oracle is the
    # pinned CPython: under another one the replay is reported as skipped, which CI's
    # FFI-coverage checks reject, rather than silently left out.
    pyv=$("$PY" -c 'import platform; print(platform.python_version())')
    if [ "$abi" = abi3 ] && [ "$pyv" != "$(cat .python-version)" ]; then
      skipped="${skipped:+$skipped; }the CPython JSON repair extension replay (its oracle is CPython $(cat .python-version), not $pyv)"
    elif [ "$abi" = abi3 ]; then
      pkg="$T/repair/pystachy_json_repair"
      if mkdir -p "$pkg" && cp examples/json_repair/pystachy_json_repair/__init__.py "$pkg/" &&
         PYSTACHY_PATH=ports $PYS ext examples/json_repair/_native.py -o "$pkg/_native.abi3.so" &&
         PYSTACHY_GC_STRESS=1 "$PY" -I tests/upstream/json_repair/extension.py "$T/repair"; then
        ok
      else
        bad "CPython JSON repair extension replay"
      fi
    fi
  fi
fi
echo "$pass passed, $fail failed${skipped:+; skipped: $skipped}"
[ $fail = 0 ]
