#!/bin/bash
# cmp3.sh FILE.py [extra env...] : show CPython, v0.14.0 and rc.1 (JIT) outputs side by side
S=/tmp/claude-0/s/626924090448/scratchpad
F=$(readlink -f "$1"); shift
export PATH=/usr/lib/llvm-18/bin:$PATH PYTHONHASHSEED=0
for v in $(env | grep -o '^PYSTACHY_[A-Z_]*'); do unset $v; done
cd $(mktemp -d $S/tmp.XXXXXX)
echo "--- cpython"; timeout 20 python3.13 -I "$F" 2>&1 | sed "s#$S/##g"; echo "[rc=${PIPESTATUS[0]}]"
echo "--- v0.14.0"; env PYSTACHY_CACHE=$S/cache/v14 "$@" timeout 120 $S/v14/pystachy-v0.14.0-linux-x86_64/bin/pystachy run "$F" 2>&1 | sed "s#$S/##g" | head -c 1500; echo "[rc=${PIPESTATUS[0]}]"
echo "--- rc.1 jit"; env PYSTACHY_CACHE=$S/cache/rc1 "$@" timeout 120 $S/rc1/pystachy-v0.15.0-rc.1-linux-x86_64/bin/pystachy run "$F" 2>&1 | sed "s#$S/##g" | head -c 1500; echo "[rc=${PIPESTATUS[0]}]"
