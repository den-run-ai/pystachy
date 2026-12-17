#!/bin/bash
# Run #2142's probes on its build (JIT, AOT, JIT under program GC stress) and on v0.12.0; compare with CPython.
S=/tmp/claude-0/-home-user-pystachy/f4b44ad3-2276-588f-9479-9c5df06e1022/scratchpad
NEW=$S/modp.WZwg/wt/pystachy
OLD=$S/audit-v0.12.0.wL39/x/pystachy-v0.12.0-linux-x86_64/bin/pystachy
export PATH=/usr/lib/llvm-18/bin:$PATH; for v in $(env | grep -o '^PYSTACHY_[A-Z_]*'); do unset $v; done
for f in $(dirname $0)/probes/*.py; do
  b=$(basename $f); c=$(cat ${f%.py}.cpy)
  d=$(mktemp -d $S/sp.XXXX); cp "$f" $d/
  j=$(cd $d && timeout 120 $NEW run $b 2>&1; echo "[exit $?]")
  a=$(cd $d && timeout 300 $NEW build $b -o $d/prog >/dev/null 2>&1 && timeout 60 $d/prog 2>&1; echo "[exit $?]")
  g=$(cd $d && PYSTACHY_GC_STRESS_PROGRAM=1 timeout 300 $NEW run $b 2>&1; echo "[exit $?]")
  o=$(cd $d && timeout 120 $OLD run $b 2>&1; echo "[exit $?]")
  s() { [ "$1" = "$c" ] && echo ok || echo DIFF; }
  echo "== $b jit=$(s "$j") aot=$(s "$a") gc=$(s "$g") v0120=$(s "$o")"
  for x in "$j" "$a" "$g"; do if [ "$x" != "$c" ]; then printf '   cpy: %s\n   got: %s\n' "$(printf '%s' "$c" | tail -c 200 | tr '\n' '|')" "$(printf '%s' "$x" | tail -c 300 | tr '\n' '|')"; break; fi; done
  rm -rf $d
done
