#!/bin/sh
# Record what CPython prints for each tests/codemode/snippets/NAME.py as NAME.out, with tool
# calls answered from fixtures.json (codemode.py here). CPython's environment holds PATH and
# PYTHONPATH alone, as tests/record.sh's does. A snippet that fails under CPython is an error:
# the benchmark holds only programs that CPython runs.
# usage: tests/codemode/record.sh [--check]     (PYTHON=python3.13 picks the interpreter)
cd "$(dirname "$0")" || exit 1
PYTHON=${PYTHON:-python3}
T=$(mktemp -d "${TMPDIR:-/tmp}/pystachy-codemode.XXXXXX") || exit 1
trap 'rm -rf "$T"' EXIT
status=0
for f in snippets/*.py; do
  name=$(basename "$f" .py)
  if ! env -i PATH="$PATH" PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 "$PYTHON" "$f" > "$T/$name.out" 2> "$T/$name.err"; then
    echo "tests/codemode/record.sh: $name fails under CPython: $(tail -n 1 "$T/$name.err")" >&2
    status=1
  elif [ "${1:-}" = --check ]; then
    cmp -s "$T/$name.out" "snippets/$name.out" || { echo "tests/codemode/record.sh: $name.out is not what CPython prints" >&2; status=1; }
  else
    cp "$T/$name.out" "snippets/$name.out"
  fi
done
exit $status
