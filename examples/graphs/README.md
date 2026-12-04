# Compact graph storage

`PairRows` is an explicit append-only collection of integer pairs grouped into
rows. Five flat integer arrays hold row heads/tails, edge links and the two
values. Under Pystachy these use unboxed numeric slots, avoiding one retained
tuple per edge and one list object per row. The same Python source runs under
CPython.

```python
from pair_rows import PairRows

graph = PairRows(4, capacity=3)
graph.append(1, 2, 3)
graph.append(2, 3, 4)
graph.append(1, 3, 20)
edge = graph.first_edge(1)
while edge != -1:
    target, weight = graph.pair(edge)
    print(target, weight)
    edge = graph.next_edge(edge)
```

Rows preserve insertion order even when appends interleave. Each append returns
a stable edge ID. Empty rows end at `-1`; negative/out-of-range row or edge IDs
raise `IndexError`. An initial capacity reserves edge slots, and appending beyond
it grows the three arrays. `values(row)` creates an independent ordinary list;
traverse edge IDs when avoiding that materialization matters.

The API has no tuple-identity contract, row mutation, removal, or automatic
conversion from a Python list. Shared references to the same `PairRows` observe
appends. Its private arrays must not be mutated. Values follow the selected
Pystachy integer policy; the default checked int64 mode is used below.
`storage_words()` counts logical slots, excluding allocation headers, retained
spare capacity and promoting-integer companions.

## Road routing

`road_compact.py` adapts the unchanged Imre workload retained in `upstream/`.
It changes adjacency storage and edge traversal, reserves the DIMACS arc count,
and validates the header, counts, endpoints and nonnegative weights. It reuses
the original heap and route relaxation algorithm. This is an application
adaptation, not a compiler transformation of `list[list[tuple[int, int]]]`.
The input must contain one `p sp N M` header and exactly M valid `a U V W` arcs.

```sh
./pystachy build examples/graphs/road_compact.py -o build/road-compact
build/road-compact /path/to/graph.gr 1,3
```

## Correctness

The shared tests compare interleaved rows, duplicates, growth, stable IDs,
materialized copies and invalid accesses with independent nested lists. Routing
is checked against Floyd–Warshall on a small graph with duplicate arcs, zero
weights and a disconnected node. The corpus fixture also checks compiled JIT
and AOT behavior using a pinned CPython recording.

```sh
python3 -m pytest examples/graphs/test_pair_rows.py
python3 tools/pytest_native_suites.py --suite graphs --mode aot
make test FILES=tests/programs/apps/example_pair_rows.py
```

## Reproduce measurements

The benchmark accepts a caller-provided graph and downloads nothing. It validates
all outputs with independent Dijkstra searches on reversed edges, removes stale
executables before building, checks every warmup and timed output, interleaves
variants on one CPU, and records raw times, separate RSS runs, source/input
hashes, compiler version and executable hashes. It compares original/adapted
CPython and original/adapted Pystachy. Timing differences are advisory.

The NY comparison uses
[`USA-road-d.NY.gr`](https://raw.githubusercontent.com/Sanzo00/Bellman-Ford/c6ef5b7be469e0bea411bf78246474ab7fd997b7/data/USA-road-d.NY.gr),
SHA-256 `37f5b3eff82330850466956b6c036a8ab8551512bdc7509edca1d4c6cf943fa3`:

```sh
python3 examples/graphs/bench.py --compiler ./pystachy \
  --graph /path/to/USA-road-d.NY.gr --runs 9 \
  --query 1,12637 --query 120000,230000 --query 264346,4321 \
  --query 63789,130000 --json build/graph-storage/ny.json
```

Prepared runtime/toolchain infrastructure and repeated input reads matter; do
not run this alongside builds or other timing jobs. Compile-time costs and
standalone execution are recorded separately. The compact loader's additional
validation and maintained edge count are part of the adaptation.

## Measured tradeoffs

On one Linux x86-64 host, the NY input contained 264,346 nodes and 733,846
arcs. The following are medians of nine process runs after two warmups; RSS
is the median of three separate runs in MiB. Every process matched the oracle.
The [raw samples](results/linux-x86_64.json) include the compiler executable's
SHA-256, compiler commit `4e26fac55`, input and source hashes, and build commands.

| Runtime and command | Nested time | Compact time | Nested RSS | Compact RSS |
|---|---:|---:|---:|---:|
| Pystachy AOT, load and count | 218.7 ms | 170.4 ms | 71.27 | 54.12 |
| Pystachy AOT, load and four routes | 313.7 ms | 243.5 ms | 79.39 | 62.38 |
| CPython 3.13.16, load and count | 478.4 ms | 800.9 ms | 125.10 | 96.96 |
| CPython 3.13.16, load and four routes | 1,467.3 ms | 2,051.8 ms | 132.73 | 104.73 |

Compact storage used less memory in both runtimes. The two native commands took
22% less time on this graph; the same adaptation took 67% and 40% more time on
CPython. The native executable grew from 127,416 to 167,080 bytes. The single
build observations were 0.399 and 0.452 seconds; they are not a compile-speed
benchmark. Load-and-count includes the original program's scan over the rows;
the adapted program maintains that count on append. Both route times include
loading the graph and return the same four distances. These comparisons do not
isolate edge traversal or predict results for other graphs.
