#!/bin/bash
# repro.sh FILE.py : CPython, v0.14.0 JIT, rc.1 JIT (twice), rc.1 AOT
S=/tmp/claude-0/s/626924090448/scratchpad
F=$(readlink -f "$1"); D=$(dirname "$F")
export PATH=/usr/lib/llvm-18/bin:$PATH
for v in $(env | grep -o '^PYSTACHY_[A-Z_]*'); do unset $v; done
clean() { sed -e "s#$S/rc1/pystachy-v0.15.0-rc.1-linux-x86_64#<rc1>#g" -e "s#$S/v14/pystachy-v0.14.0-linux-x86_64#<v14>#g" -e "s#/home/user/pystachy/research/rc1-bugbash/reductions/##g" -e "s#$S/##g" | grep -v '^  File "/home/runner'; }
cd "$D"
echo "### $(basename $F)"
echo "--- CPython 3.13.18"; (python3.13 "$F" 2>&1; echo "[exit $?]") | clean
echo "--- v0.14.0 run"; (PYSTACHY_CACHE=$S/cache/v14 $S/v14/pystachy-v0.14.0-linux-x86_64/bin/pystachy run "$F" 2>&1; echo "[exit $?]") | clean
for i in 1 2; do echo "--- rc.1 run ($i)"; (PYSTACHY_CACHE=$S/cache/rc1r$i $S/rc1/pystachy-v0.15.0-rc.1-linux-x86_64/bin/pystachy run "$F" 2>&1; echo "[exit $?]") | clean; done
echo "--- rc.1 build"; T=$(mktemp -d $S/tmp.XXXXXX); (PYSTACHY_CACHE=$S/cache/rc1b $S/rc1/pystachy-v0.15.0-rc.1-linux-x86_64/bin/pystachy build "$F" -o $T/p.exe 2>&1 && $T/p.exe 2>&1; echo "[exit $?]") | clean
rm -rf __pycache__
echo
