# Direct JSON records versus generic conversion

This benchmark is a consumer of the bounded
[`pystachy_json.decode`](../../docs/typed-json.md) API. Both programs construct the
same `Event` and nested `Detail` dataclasses. `generic.py` calls `json.loads()`,
validates values and constructs records; `direct.py` requests `list[Event]` at
the parse boundary. `workload.py` checks every field of every result on every
iteration. Its assertions remain enabled during timings in both variants.

The deterministic input contains Unicode names, three string tags, an integer
amount, a boolean and an optional fractional weight. Input JSON is valid and
has distinct keys. The generic baseline's ordinary `json.loads()` duplicate-key
semantics differ from the strict API, so results describe this common valid-input
domain. The direct parser's rejection behavior has separate regression tests.

```sh
PYSTACHY_LLVM=/path/to/llvm/bin \
  taskset -c 0 python3 tools/bench_typed_json.py \
  --compiler ./pystachy --records 10000 --loops 10 --samples 5 \
  --directory /tmp/typed-json-results
```

Choose an allowed core on the machine. Run serially without builds or other
benchmarks. The result directory must be new; executables cannot be reused from
a stale build. The harness checks build success and diagnostics, validates both
native programs and both CPython paths against the generic CPython program's
complete output, then interleaves process samples. The timed interval includes
decoding, validation/conversion where needed, and the shared complete-field
consumer. File reading, the initial decode/check, printing and compiler startup
are excluded from that interval. Wall time includes the entire process.

`results.json` retains commands, tool/source/input hashes, full validation hashes,
all samples, compile time, peak RSS from `wait4`, raw IR size, binary size and
generated schema AST/function counts. `expected.txt` retains the complete
CPython output. A fresh small C supervisor, built from the committed
`measure.c` and identified by source and binary hashes, forks each command and
collects its `wait4` usage. Children do not inherit the Python controller's large
fixture/metadata RSS floor. Peak RSS uses KiB on Linux and bytes on macOS. Build
peak RSS includes compiler children, and is a high-water mark rather than the sum
of concurrent processes' memory. The schema
expansion observation is one hosted traversal, not a stable microbenchmark.

The CPython direct twin is an independent pure-Python scanner implementation;
it is included for correctness and cost visibility, not as a replacement for
CPython's C JSON parser. `--skip-cpython-timing` retains both CPython validation
runs when only native process samples are wanted. This slice does not measure
`msgspec` or close the broader comparison and schema work in
[#717](https://github.com/den-run-ai/pystachy/issues/717).

No performance threshold is enforced in CI. `tools/test_json_schema.py` checks
that the benchmark uses identical record declarations and rejects corrupt
output/timing evidence.
