#!/bin/bash
# gc-self pass time on CI for main push runs at the given commits (x86_64 and aarch64), from job logs.
for sha in "$@"; do
  run=$(gh api "repos/den-run-ai/pystachy/actions/workflows/377796772/runs?head_sha=$sha&event=push&per_page=5" --jq '[.workflow_runs[] | select(.conclusion=="success")][0].id')
  for job in $(gh api "repos/den-run-ai/pystachy/actions/runs/$run/jobs?per_page=100" --jq '.jobs[] | select(.name|test("gc-self")) | .id'); do
    log=$(gh api repos/den-run-ai/pystachy/actions/jobs/$job/logs 2>/dev/null)
    name=$(echo "$log" | grep -o "Complete job name: .*" | head -1)
    t=$(echo "$log" | grep -o "gc-self *pass *[0-9.]*s" | head -1)
    iv=$(echo "$log" | grep -o -E "INTERVAL[=: ]+[0-9]+|interval [0-9,]+" | head -1)
    echo "$sha run=$run $name | $t | $iv"
  done
done
