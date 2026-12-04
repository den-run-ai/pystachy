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

## Measured run

[Raw data](results/linux-x86_64.json) records one shared Linux x86-64 host
(Intel Xeon Platinum 8573C), CPU 0, CPython 3.13.16 hosting the compiler and
LLVM 18.1.3. The measured source tree is
`e679956db04340c928466082fbe734036c9e9a88` (local commit `bb0a4a22b`; the same
tree was published in [#1885](https://github.com/den-run-ai/pystachy/pull/1885)
at `e5f36a5a`). Both variants use the same compiler revision and runtime. The
input contains 10,000 events, 1,212,915 UTF-8 bytes, SHA-256
`78c6203095904591506f157d0a9e19ca31722a347a06be1ea914422c049f7ea8`.
Both native and both CPython paths produced the identical full record output
(SHA-256 `db3ad796da53e189ed199fedd00ad51b74cd31e251dd9dffee2a3d483a7e1fc9`).

Each process first decoded and checked the input once, then measured five more
complete decodes and field checks. The table gives medians of five interleaved
processes per variant. Parentheses show the minimum and maximum timed consumer
interval, in milliseconds. Whole-process wall time includes startup, input read,
first decode/check and printing. Peak RSS is for the whole process.

| Mode | Generic tree + conversion | Direct schema | Generic / direct |
|---|---:|---:|---:|
| Native AOT, five timed iterations | 80.41 ms (64.89–87.86) | 49.71 ms (48.93–57.40) | 1.62× |
| Native AOT, process wall | 99.12 ms | 65.65 ms | 1.51× |
| Native AOT, peak RSS | 50.13 MiB | 36.00 MiB | 1.39× |
| CPython, five timed iterations | 199.86 ms (196.22–212.13) | 1,408.55 ms (1,347.97–1,417.73) | 0.14× |
| CPython, process wall | 285.12 ms | 1,728.70 ms | 0.16× |
| CPython, peak RSS | 32.98 MiB | 28.02 MiB | 1.18× |

On this valid-input workload, direct native decoding reduced the timed interval
by 38% and peak RSS by 28%. CPython's pure-Python twin took about seven times as
long as its C-backed generic decoder plus Python conversion. This is one schema,
one input size, one architecture and five processes per variant. It does not
measure Imre, `msgspec`, invalid-input throughput or a general JSON speedup.

| Build observation | Generic | Direct |
|---|---:|---:|
| AOT build wall, one observation | 1.388 s | 1.441 s |
| Build peak RSS | 89.88 MiB | 89.23 MiB |
| Raw LLVM IR | 310,798 bytes | 342,404 bytes |
| Executable | 244,240 bytes | 243,320 bytes |
| Source AST nodes before/after schema expansion | 344 / 344 | 64 / 697 |
| Generated reader/entry functions | 0 | 10 |

The direct path trades additional generated source and raw IR for less runtime
work. The two single build observations do not establish a compile-time speedup
or regression. The measured dialect is the pinned hosted compiler's native AOT
output; self-hosting and native JIT/AOT differential checks are separate gates.
