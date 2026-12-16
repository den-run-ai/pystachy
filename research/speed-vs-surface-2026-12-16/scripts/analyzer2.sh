#!/bin/bash
# usage: analyzer2.sh NAME LIST...  Like analyzer.sh, but several may run at once: each LABEL is claimed
# with an atomic mkdir, so it is analyzed once (method sweep, census, perfprep).
S=/tmp/claude-0/s/885079366924/scratchpad; SW=$S/sweep
for v in $(env | grep -o '^PYSTACHY_[A-Z0-9_]*'); do unset "$v"; done
name=$1; shift
for LIST in "$@"; do
  while read -r label sha; do
    [ -f $S/results/perfprep-$label.json ] && continue
    [ -d $S/results/lock-$label ] && continue
    while [ ! -f $S/results/built-$label ]; do sleep 5; done
    mkdir $S/results/lock-$label 2>/dev/null || continue
    [ -f $S/results/perfprep-$label.json ] && continue
    if [ "$(cat $S/results/built-$label)" = ok ]; then
      /usr/local/bin/python3.13 -I $SW/analyze_one.py "$label" >> $S/logs/analyze-$label.log 2>&1
      tail -1 $S/logs/analyze-$label.log
    else
      echo "$label: build failed; skipped"
    fi
  done < "$LIST"
done
echo "$name done"
