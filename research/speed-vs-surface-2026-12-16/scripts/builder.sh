#!/bin/bash
# Build every LABEL SHA of the list in order, one make at a time; marks results/built-LABEL ok|fail.
S=/tmp/claude-0/s/885079366924/scratchpad; SW=$S/sweep
for v in $(env | grep -o '^PYSTACHY_[A-Z0-9_]*'); do unset "$v"; done
for LIST in "$@"; do
  while read -r label sha; do
    [ -f $S/results/built-$label ] && continue
    if $SW/build_one.sh "$label" "$sha"; then echo ok > $S/results/built-$label; else echo fail > $S/results/built-$label; fi
  done < "$LIST"
done
echo "builder done"
