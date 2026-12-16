#!/bin/bash
# Fourth edition, after every sample is built and analyzed: probes at the latest commit, then timing on the
# idle machine, then idle-machine bootstraps and self-compilations. Re-timings of movers run separately.
set -u
S=/tmp/claude-0/s/885079366924/scratchpad
SW=$S/sweep; V=$S/v4; HEAD=1212-1150_f96efe15; WT=$S/wt/$HEAD
PY=/usr/local/bin/python3.13
for v in $(env | grep -o '^PYSTACHY_[A-Z0-9_]*'); do unset "$v"; done
until grep -q "analyzer done" $S/logs/analyzer.log 2>/dev/null; do sleep 20; done
echo "probes start $(date -u +%H:%M:%S)"
# 1. CPython's pure-Python stdlib on the import path (the head's own import_sweep overlay rules)
if [ ! -f $S/results/methods-overlay-$HEAD.json ]; then
  rm -rf $SW/cpython-overlay-$HEAD
  (cd $WT && $PY tools/import_sweep.py --overlay ./pystachy $S/dl/cpython-src/Python-3.13.16/Lib $SW/cpython-overlay-$HEAD 2>&1 | tail -2)
  (cd $S && $PY -I $SW/method_sweep.py $WT $SW/qualified.json $S/results/methods-overlay-$HEAD.json -j 2 --timeout 300 --env PYSTACHY_PATH=$SW/cpython-overlay-$HEAD 2>&1 | tail -1)
fi
# 2. dynamic Any: the entry module opted in (as earlier editions), the whole program (PYSTACHY_OPT_IN, new in
#    this period) and the fallback that opts in each rejected module (PYSTACHY_DYNAMIC_ANY_FALLBACK)
[ -f $S/results/methods-dynany-$HEAD.json ] || (cd $S && $PY -I $SW/method_sweep.py $WT $SW/qualified.json $S/results/methods-dynany-$HEAD.json -j 3 --prepend '# pystachy: dynamic-any\n' 2>&1 | tail -1)
[ -f $S/results/methods-optin-$HEAD.json ] || (cd $S && $PY -I $SW/method_sweep.py $WT $SW/qualified.json $S/results/methods-optin-$HEAD.json -j 3 --timeout 300 --env PYSTACHY_OPT_IN=dynamic-any 2>&1 | tail -1)
[ -f $S/results/methods-fallback-$HEAD.json ] || (cd $S && $PY -I $SW/method_sweep.py $WT $SW/qualified.json $S/results/methods-fallback-$HEAD.json -j 3 --timeout 300 --env PYSTACHY_DYNAMIC_ANY_FALLBACK=1 2>&1 | tail -1)
echo "probes done $(date -u +%H:%M:%S); load $(cut -d' ' -f1-3 /proc/loadavg)"
sleep 60
# 3. timing: all samples interleaved with CPython; JIT and build runs after one untimed warm-up run per commit
echo "timing start $(date -u +%H:%M:%S); load $(cut -d' ' -f1-3 /proc/loadavg)"
(cd $SW && $PY -I timing.py $SW/commits_v4.txt $V/raw/timing.json --aot-reps 5 --micro-reps 7 --jit-reps 3 --build-reps 3 --warmup --cpu 3 --resume 2>&1 | grep -E "^(aot|jit|build) |timing done|Error|Traceback" | tail -4)
echo "timing done $(date -u +%H:%M:%S); load $(cut -d' ' -f1-3 /proc/loadavg)"
# 4. bootstrap of alpha.2 (the third edition's latest commit), v0.8.0, v0.10.0 and the head, one at a time
[ -f $V/raw/bootstrap-idle.json ] || $PY -I $V/scripts/bootstrap_idle.py $V/raw/bootstrap-idle.json \
  1121-1151_4998521d=4998521d28413c6e32506105f836b6db9afeb1d7 \
  1207-0748_1d98076f=1d98076f8e6b5fa0a9e864714ed25099c6d1382a \
  1210-0015_858926c6=858926c6cfc0f31bc816903d4dc7c4e0ba65c9d4 \
  $HEAD=f96efe15f6b92054e4b63cdacc8c44bcfc0a4335
# 5. each compiler compiling its own source (frontend native and hosted, and a full native build)
[ -f $V/raw/selfcompile.json ] || $PY -I $V/scripts/selfcompile.py $V/raw/selfcompile.json \
  1121-1151_4998521d 1123-0258_e124b71e 1207-0748_1d98076f 1210-0015_858926c6 $HEAD
echo "all done $(date -u +%H:%M:%S); load $(cut -d' ' -f1-3 /proc/loadavg)"
