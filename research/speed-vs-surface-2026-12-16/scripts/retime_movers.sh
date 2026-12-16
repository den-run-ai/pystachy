#!/bin/bash
# After the idle bootstraps and self-compilations: 15 interleaved runs of the benchmarks that moved most between
# the third edition's latest commit (21 November) and v0.12.0-alpha.1 in the timing run, with the commits where
# the timing run's series stepped, to tell a change from that run's noise.
set -u
S=/tmp/claude-0/s/885079366924/scratchpad
SW=$S/sweep; V=$S/v4; PY=/usr/local/bin/python3.13; R=$SW/retime.py
P=1121-1151_4998521d; H=1212-1150_f96efe15
for v in $(env | grep -o '^PYSTACHY_[A-Z0-9_]*'); do unset "$v"; done
until grep -q "all done" $S/logs/after_builds.log; do sleep 15; done
sleep 30
echo "movers start $(date -u +%H:%M:%S); load $(cut -d' ' -f1-3 /proc/loadavg)"
# comprehensions and fannkuch stepped at 1d133f47 (1 December)
for b in comprehensions fannkuch; do
  (cd $SW && $PY -I $R $b 15 $V/raw/retime-$b.json $P 1130-2136_32673244 1201-2314_1d133f47 $H)
done
# regex_dna and regex_effbot moved at 1d133f47 and eba8fa94 (2 December), again at 3fc35910 (9 December)
for b in regex_dna regex_effbot; do
  (cd $SW && $PY -I $R $b 15 $V/raw/retime-$b.json $P 1201-2314_1d133f47 1202-0951_eba8fa94 1208-2345_fc8db41f 1209-0744_3fc35910 $H)
done
# json_loads and json_dumps moved at e124b71e, 1d133f47, 3fc35910 and d3ee86c9 (10 December)
for b in json_loads json_dumps; do
  (cd $SW && $PY -I $R $b 15 $V/raw/retime-$b.json $P 1123-0258_e124b71e 1201-2314_1d133f47 1209-0744_3fc35910 1210-1817_d3ee86c9 $H)
done
# barnes_hut, nbody and bpe_tokeniser: the head differs from 21 November in the timing run with no clear step
for b in barnes_hut nbody bpe_tokeniser; do
  (cd $SW && $PY -I $R $b 15 $V/raw/retime-$b.json $P 1207-0748_1d98076f 1210-0015_858926c6 $H)
done
# the rest of the eight index benchmarks whose speedup changed most in the timing run (2 to 3%), at both ends
for b in micro_sieve hexiom go spectral_norm; do
  (cd $SW && $PY -I $R $b 15 $V/raw/retime-$b.json $P $H)
done
echo "movers done $(date -u +%H:%M:%S); load $(cut -d' ' -f1-3 /proc/loadavg)"
