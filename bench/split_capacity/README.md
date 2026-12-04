# Capacity of dense split results

For a large input split on a single byte, the runtime can reserve enough slots
for the result list before appending the substrings. The ordinary string slices
and list appends still run. Only inputs of at least 4,096 bytes and unrestricted
splits (or a limit at least the byte length) qualify. The first, middle and
last 64-byte windows must each contain at least eight separators before the
runtime starts counting in 32 KiB chunks. It stops if it has observed fewer
than one separator per eight scanned bytes (rounded down). Only a completed
count permits a reservation, always the exact number of separators plus one.

This does not change the general growth policy. The list remains mutable, fresh
and scanned for live strings. Unicode text with a single-byte separator and
bytes can use the same path. Whitespace splitting, multi-byte separators,
restrictive limits, small inputs and missing separators use ordinary growth.
Three dense windows are a heuristic, not a proof that the entire input is dense;
the "pockets" workload deliberately fools the initial samples. The chunk check
abandons that count within the first 32 KiB.

## Reproduce

Use two source homes (base and changed) and the same verified native compiler
executable, not a shell launcher. Both runtimes are rebuilt against the same
workload. Use the pinned CPython and LLVM described by the repository.

```sh
python3 bench/split_capacity/compare.py \
  --compiler /path/to/native/pystachy --before-home /path/to/base \
  --after-home . --runs 7 --output build/split-capacity/result.json
```

Each case checks every field under CPython and both native runtimes against a
separate rule for its generated input. One warmup precedes alternating timed
processes. Each time is for the split call alone; input generation and the
full-output validation are separate. RSS comes from three additional processes.
It includes input creation, so it is not a count of retained list bytes; the
fresh supervisor also sets a floor on small values. Separate binaries built
with `-DPYSTACHY_PROFILE_DATA` report whole-process GC allocation requests.
Runtime C's counters do not count every LLVM memory operation.

The C list probe checks the actual capacity and pointer-scanning kind, reads
every item, and verifies the allocation count under per-allocation GC. The
recorded string corpus also covers aliases, mutation, hashes and exceptions.

An earlier [three-window prototype](results/three-window-prototype.json) did
an unconditional full count once all windows passed. On the sparse-pockets
control that cost 1.31 ms rather than 0.97 ms (+35%) with no RSS savings.
That result is retained to explain why the final runtime bounds the count.

## Results on Linux x86-64

These are [seven alternating samples per variant](results/linux-x86_64.json)
on one pinned CPU with the same compiler from `4e26fac55`. Times are median
split-only milliseconds. Each counted process ran separately from timed and
RSS processes. GC bytes include input construction and process setup; they
are requested bytes, not a measure of memory traffic or live objects.

| Input | Baseline time | Bounded count | Peak RSS, before → after | GC requested bytes, before → after |
|---|---:|---:|---:|---:|
| 10,000,000 commas, 10,000,001 empty fields | 202.60 ms | 127.43 ms | 215.38 → 86.88 MiB | 278,435,937 → 90,000,552 |
| 5,000,000 one-byte fields followed by an empty field | 107.36 ms | 64.26 ms | 112.88 → 48.63 MiB | 144,218,236 → 50,000,579 |
| Three small pockets of separators in otherwise sparse data | 0.997 ms | 0.966 ms | 33.00 → 33.00 MiB | 41,953,361 → 41,953,360 |
| Sparse fields (one separator per 1,024 bytes) | 3.28 ms | 3.35 ms | 19.38 → 19.38 MiB | 17,238,536 → 17,238,535 |

The native probe verifies that 8,193 empty fields retain 8,193 scanned slots
and take two allocations for the result (header and backing array). On the
three-pocket control the bounded count aborts and uses the ordinary list
growth policy. The measured 17-separator control took 0.318 vs 0.326
microseconds per split; neither result calls for presizing small lists.

Inputs outside the selected path can still have different executable timings.
In the main run a multi-byte separator took 4.21 vs 4.89 ms, and whitespace
2.51 vs 2.19 ms. A [21-pair repeat](results/control-repeat.json) measured
3.90 vs 4.01 ms (+3.0%) and 2.51 vs 2.26 ms (−9.9%), respectively; allocation
counts were unchanged. These two modes do not execute the new presizing logic.
The measured gains apply to large dense single-byte splits, not every split.
