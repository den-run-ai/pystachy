#!/bin/bash
# Two lock-aware analyzers: A takes the new samples, then the earlier ones; B the second half of the earlier ones
# first. Writes "analyzer done" to analyzer.log when both finish (after_builds.sh waits for it).
S=/tmp/claude-0/s/885079366924/scratchpad; SW=$S/sweep
$SW/analyzer2.sh analyzer-A $SW/commits_new.txt $SW/commits_old_a.txt $SW/commits_old_b.txt >> $S/logs/analyzer.log 2>&1 &
a=$!
$SW/analyzer2.sh analyzer-B $SW/commits_old_b.txt $SW/commits_old_a.txt >> $S/logs/analyzer-b.log 2>&1 &
b=$!
wait $a $b
echo "analyzer done" >> $S/logs/analyzer.log
