#!/bin/sh
# Compare CPython vs Pystachy JIT (lli) vs Pystachy AOT (clang) on each benchmark; outputs must match.
# usage: bench/run.sh   (make bench)   env: PY (default python3), PYS (default ./pystachy)
cd "$(dirname "$0")/.." || exit 1
PY=${PY:-python3}
PYS=${PYS:-./pystachy}
export PYSTACHY_PROGRAM_CACHE=0  # The JIT column includes frontend and LLVM work.
T=$(mktemp -d "${TMPDIR:-/tmp}/pystachy-bench.XXXXXX") || exit 1
trap 'rm -rf "$T"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
now() { date +%s.%N; }
fail() { printf '%s\n' "$1" >&2; exit "${2:-1}"; }
# t CMD...: keep each output stream separate and print seconds only on success.
t() {
  s=$(now) || return 1
  if "$@" > "$T/out" 2> "$T/err"; then
    e=$(now) || return 1
    awk -v a="$s" -v b="$e" 'BEGIN { printf "%.3f", b - a }'
  else
    status=$?
    cat "$T/out" "$T/err" >&2
    return "$status"
  fi
}
# (the runtime cache first: after a rebuild of the compiler, the first run rebuilds it, which the
# first JIT time would count)
echo pass > "$T/warm.py" || fail "runtime warm-up source failed"
t $PYS run "$T/warm.py" > /dev/null || fail "runtime warm-up failed" "$?"
printf "%-10s %10s %10s %10s %9s\n" bench cpython jit aot speedup
for b in bench/*.py; do
  n=$(basename "$b" .py)
  cp=$(t $PY "$b") || fail "$n: CPython failed" "$?"
  mv "$T/out" "$T/ref.out" && mv "$T/err" "$T/ref.err" || fail "$n: saving CPython output failed"
  jit=$(t $PYS run "$b") || fail "$n: JIT failed" "$?"
  cmp -s "$T/out" "$T/ref.out" || fail "$n: JIT stdout differs"
  cmp -s "$T/err" "$T/ref.err" || fail "$n: JIT stderr differs"
  rm -f "$T/exe" || fail "$n: removing previous executable failed"
  $PYS build "$b" -o "$T/exe" || fail "$n: AOT build failed" "$?"
  [ -f "$T/exe" ] && [ -x "$T/exe" ] || fail "$n: AOT build produced no executable"
  aot=$(t "$T/exe") || fail "$n: AOT execution failed" "$?"
  cmp -s "$T/out" "$T/ref.out" || fail "$n: AOT stdout differs"
  cmp -s "$T/err" "$T/ref.err" || fail "$n: AOT stderr differs"
  printf "%-10s %9.2fs %9.2fs %9.2fs %8.0fx\n" "$n" "$cp" "$jit" "$aot" "$(awk -v a="$cp" -v b="$aot" 'BEGIN { print (b > 0 ? a / b : 0) }')"
done
