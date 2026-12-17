#!/bin/sh
# run.sh OLD NEW probe.py...: run each probe with python3.13, OLD and NEW (JIT) in its directory and
# classify it: OK (all agree), REGRESS / NEWREJECT (OLD matches CPython, NEW does not),
# NEWWRONG (OLD rejects, NEW runs and differs), FIXED, SAMEWRONG (OLD and NEW agree, CPython differs).
OLD=$1; NEW=$2; shift 2
O=${OUT:-$(mktemp -d)}
for f in "$@"; do
  b=$(basename "$f" .py); d=$(dirname "$f")
  (cd "$d" && timeout 60 python3.13 "$b.py" > "$O/$b.cpy" 2>&1; echo "[exit $?]" >> "$O/$b.cpy")
  (cd "$d" && timeout 120 "$OLD" run "$b.py" > "$O/$b.old" 2>&1; echo "[exit $?]" >> "$O/$b.old")
  (cd "$d" && timeout 120 "$NEW" run "$b.py" > "$O/$b.new" 2>&1; echo "[exit $?]" >> "$O/$b.new")
  oo=0; no=0
  cmp -s "$O/$b.cpy" "$O/$b.old" && oo=1
  cmp -s "$O/$b.cpy" "$O/$b.new" && no=1
  if [ $oo = 1 ] && [ $no = 1 ]; then echo "OK $b"
  elif [ $oo = 1 ]; then
    if grep -q "error:" "$O/$b.new" && tail -n 1 "$O/$b.new" | grep -q "exit 1"; then echo "NEWREJECT $b"; else echo "REGRESS $b"; fi
  elif [ $no = 1 ]; then echo "FIXED $b"
  elif cmp -s "$O/$b.old" "$O/$b.new"; then echo "SAMEWRONG $b"
  elif grep -q "error:" "$O/$b.old" && ! grep -q "error:" "$O/$b.new"; then echo "NEWWRONG $b"
  else echo "BOTHWRONG $b"; fi
done
echo "outputs in $O" >&2
