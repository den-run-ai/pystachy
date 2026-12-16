#!/bin/bash
# Waits for the first builder (pid $1), then builds the 56 earlier samples two at a time (their build times are
# not reported; the third edition's are). Writes "builder done" to builder-old.log when both finish.
S=/tmp/claude-0/s/885079366924/scratchpad; SW=$S/sweep
while kill -0 "$1" 2>/dev/null; do sleep 20; done
$SW/builder.sh $SW/commits_old_a.txt >> $S/logs/builder-old-a.log 2>&1 &
a=$!
sleep 90
$SW/builder.sh $SW/commits_old_b.txt >> $S/logs/builder-old-b.log 2>&1 &
b=$!
wait $a $b
echo "builder done" >> $S/logs/builder-old.log
