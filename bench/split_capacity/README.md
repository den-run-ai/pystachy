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
