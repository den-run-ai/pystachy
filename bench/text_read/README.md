# Text read-all allocation and copying

`read.py` measures repeated `open(...).read()` calls on a file prepared before
the process starts. It reports the sum of the open/read/close intervals and a
length, prefix and suffix witness. Process wall time includes those witnesses;
JIT wall time also includes compilation. `output` mode emits the entire returned
text, for an exact comparison with CPython before timing. The witness alone is
not a complete text comparison.

```sh
python3.13 bench/text_read/read.py input.txt 1 utf-8 none output > expected.txt
./pystachy build bench/text_read/read.py -o /tmp/text-read
/tmp/text-read input.txt 1 utf-8 none output > actual.txt
cmp expected.txt actual.txt
/tmp/text-read input.txt 1 utf-8 none measure
./pystachy run bench/text_read/read.py input.txt 1 utf-8 none measure
```

Use identical source, inputs and LLVM settings in separate baseline and candidate
checkouts. Check command status and stderr as well as complete output; remove
old executables before building. Warm each variant, then alternate baseline and
candidate order on one CPU. Keep builds and other heavy work separate. Include
empty and small files, LF and CRLF, UTF-8, preserved newlines and the unchanged
Latin-1 path. These are warm filesystem measurements; do not call them cold I/O.

Direct allocation is limited to positive regular-file hints through 128 MiB.
Larger files and failed/implausible hints use the existing streaming path. A
stale 512 MiB hint over 32 bytes must complete under a 256 MiB address limit.

`make fileprobe` supplies the deterministic control. Its stable sized reads
must request one final string allocation and zero bytes through runtime C
`memcpy`/`memmove`. The counter excludes libc's read buffering, scalar stores and
generated LLVM copies. The probe also changes a file between the size inspection
and read, exercises misleading/failed metadata, and checks that a shrunken file
returns its unused large allocation tail. CPython differential cases cover
buffered offsets, text/newline behavior, updates and pipes. GC stress remains a
separate correctness configuration.

## Measured comparison

[Raw samples, output checks and operation counts](results/linux-x86_64.json.gz)
compare base `4e26fac55a6c` with candidate `8512199bf6ef`. Both builds used the
same verified v0.8.0-alpha.3 native compiler, separate runtime source homes and
private caches, Clang/LLVM 18.1.3, default native settings (`build -O2`), and
CPython 3.13.16. One Linux x86-64 host (Xeon Platinum 8573C, CPU 0) ran seven
rounds; engine order reversed each round. Timings include no other benchmark or
build from this experiment. Filesystem pages were warm.

Times below are median milliseconds of open/read/close for the stated number of
opens **per process**. RSS is the median AOT process maximum; it includes startup
and the witnesses. JIT times exclude compilation/startup; the raw file also
records process wall time and RSS, which include them.

| File / opens per process | CPython ms | AOT before → after ms | JIT before → after ms | AOT RSS before → after MiB |
| --- | ---: | ---: | ---: | ---: |
| Empty / 10,000 | 60.27 | 69.44 → 66.36 | 63.81 → 65.57 | 3.2 → 3.2 |
| 64 B LF / 10,000 | 71.54 | 69.18 → 68.96 | 65.81 → 67.58 | 5.1 → 3.9 |
| 4 KiB LF / 2,000 | 14.65 | 21.92 → 11.73 | 20.15 → 13.05 | 21.0 → 11.1 |
| 100 MiB LF / 1 | 115.89 | 277.37 → 64.23 | 224.93 → 65.44 | 329.0 → 101.1 |
| 100 MiB CRLF, 64 B lines / 1 | 270.29 | 303.41 → 96.93 | 254.17 → 95.05 | 327.4 → 101.1 |
| 100 MiB all CRLF / 1 | 220.87 | 328.15 → 224.74 | 340.98 → 224.78 | 278.9 → 101.1 |
| 100 MiB CRLF, newlines preserved / 1 | 148.67 | 187.16 → 53.13 | 183.22 → 53.60 | 329.0 → 101.1 |
| 16 MiB mixed UTF-8/CRLF / 1 | 55.96 | 36.46 → 14.44 | 33.60 → 14.76 | 48.5 → 17.0 |
| 16 MiB Latin-1/CRLF / 1 | 34.01 | 55.79 → 53.29 | 57.07 → 56.42 | 64.5 → 64.5 |

For 100 MiB LF, the separate counted AOT process requested **372,703,437 →
104,858,636 bytes** from the C allocation helpers and **343,146,948 → 448 bytes**
through runtime C `memcpy`. The 448 bytes include process setup and reporting;
`fileprobe` isolates the read itself. LF-only input needs no in-place newline
writes. CRLF-heavy input still has to compact bytes, so its speedup is smaller.
The 64 B case showed no material timing difference: opening, inspecting and
closing a file costs time even when there is little data to copy. Latin-1 still
uses the decoding path; its small timing differences are inconclusive.

In the unmodified [Imre source search](https://github.com/astral-experiments/imre/blob/c5e6864ecae47d18ca3159eaf44efbc90569741b/benchmarks/applications/search.py),
AOT whole-process median fell **82.94 → 72.81 ms** (12.2%); RSS was **36.6 →
36.4 MiB**. The input was 1,956 Rust files (26,506,974 bytes) from Ruff
`370f735ce20e5c79777e773249753e006cb2e04e`. All 542 printed path/line matches
agreed with CPython and independent `git grep`. This workload also splits,
searches and prints; it cannot be expected to reproduce an isolated read's
4.32× improvement. It measures only the read change, without a split optimization.
Absolute times from other runs on this shared host are not paired baselines.

For each of nine synthetic inputs, each engine's complete `output` was compared
byte-for-byte with CPython before timing. Synthetic data can be reproduced from
`pattern_hex` repeated `pattern_copies` times in the raw report's `metadata.cases`;
check the recorded length and SHA-256. Each warmup and timed run independently
checked the command's status, empty stderr and exact witness (the positive,
finite time is the only variable field). Counted runs checked the same witness
and one schema-1 counter report. Raw data retain all 329 timed processes, 47
warmups, 46 full/reference output checks and 18 separate counted executions.
