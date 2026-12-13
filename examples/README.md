# Examples

These small applications exercise the compiler, standard-library ports, numerical
code and packaging. Most run unchanged under CPython, Pystachy JIT and Pystachy
AOT. Each guide gives commands and describes its supported behavior.

Start with the [installation guide](../docs/install.md). Commands in an individual
guide run from that example's directory unless it says to use the repository root.
The extra requirements below are in addition to the compiler and its build toolchain.

| Example | Purpose | Maintained checks | Extra requirements |
|---|---|---|---|
| [agent](agent/README.md) | Typed tool loop, JSON messages and recorded repair | [App corpus](../tests/programs/apps/example_agent.py); HTTP smoke in its guide | Linux and GNU coreutils; `curl` and a model server for live HTTP |
| [byte_bpe](byte_bpe/README.md) | Educational byte tokenizer training and Unicode encode/decode | [App corpus](../tests/programs/apps/byte_bpe.py); pyperformance smoke | None |
| [column](column/README.md) | Table alignment with `io.StringIO` | [App corpus](../tests/programs/apps/example_column.py) | None |
| [comm](comm/README.md) | Owned host buffers, bounded completions and local reference collectives | CPython/native comparison and C ownership probe in its guide | Linux and a C compiler |
| [cpu_dlpack](cpu_dlpack/README.md) | Score a float64 batch that a CPU DLPack producer supplies, through a retained CPython buffer | [Protocol tests](../tools/test_runtime_dlpack.py) in CI; CPython twin, JIT, AOT and extension runner in its guide | Linux CPython 3.12+ with shared `libpython`; NumPy 2.1+ in the host |
| [csvstat](csvstat/README.md) | CSV parsing, reports and numeric statistics | [App corpus](../tests/programs/apps/example_csvstat.py) | None |
| [ctypes_llvmlite](ctypes_llvmlite/README.md) | Parse and verify LLVM IR through llvmlite's native library with static `ctypes` declarations | CPython, JIT, AOT and GC-stress comparison in its guide | Linux; Python 3.13 with llvmlite 0.46.0 |
| [cut](cut/README.md) | Field and character selection with `getopt` | [App corpus](../tests/programs/apps/example_cut.py) | None |
| [graphs](graphs/README.md) | Compact append-only integer-pair rows and road routing | [App corpus](../tests/programs/apps/example_pair_rows.py) and independent shared pytest oracles | None |
| [guarded_score](guarded_score/README.md) | A reduction over a loss function chosen at run time through a `Callable` argument | [Shared pytest suite](#checks) | None |
| [id_filter](id_filter/README.md) | Dense bounded ID masks and faceted document filtering | [App corpus](../tests/programs/apps/example_id_filter.py) with independent set oracles | None |
| [json_repair](json_repair/README.md) | CPython companion for the native JSON-repair port | [Extension replay](../tests/upstream/json_repair/extension.py) in the FFI suite | Linux and GIL-enabled CPython 3.12+ for the companion |
| [latency](latency/README.md) | Access-log statistics with `statistics` | [App corpus](../tests/programs/apps/example_latency.py) | None |
| [linediff](linediff/README.md) | Unified and word diffs with `difflib` | [App corpus](../tests/programs/apps/example_linediff.py) | None |
| [mailmerge](mailmerge/README.md) | Message rendering with `string.Template` | [App corpus](../tests/programs/apps/example_mailmerge.py) | None |
| [match_dispatch](match_dispatch/README.md) | Command parsing and dispatch with bounded `match` over a dataclass | [Shared pytest suite](#checks) | None |
| [mazepath](mazepath/README.md) | Breadth-first search with `collections.deque` | [App corpus](../tests/programs/apps/example_mazepath.py) | None |
| [miniui](miniui/README.md) | Immediate-mode UI controls with an optional raylib desktop backend | [App corpus](../tests/programs/apps/miniui_headless.py) and [shared pytest suite](#checks); fake-raylib backend check in its guide | raylib 5.5+ development files and a C compiler for the desktop backend |
| [montecarlo](montecarlo/README.md) | Seeded sampling with `random` | [App corpus](../tests/programs/apps/example_montecarlo.py) | None |
| [nanogpt](nanogpt/README.md) | CPU float64 inference and analytic training | [Inference](../tests/programs/apps/example_nanogpt.py) and [training](../tests/programs/apps/example_nanogpt_training.py) in the app corpus; BLAS parity | PyTorch for offline export/upstream checks; optional LP64 BLAS at runtime |
| [ndarray](ndarray/README.md) | Float64 arrays, views, broadcasting and fused expressions | [App corpus](../tests/programs/apps/example_ndarray.py), [edges](../tests/programs/apps/example_ndarray_edges.py), [elementwise](../tests/programs/apps/example_ndarray_elementwise.py) and [upstream cases](../tests/programs/apps/example_ndarray_upstream.py); BLAS checks | NumPy for reference checks; optional LP64 BLAS at runtime |
| [netio](netio/README.md) | Optional native TCP, socket pairs and scalable readiness | `make netio-check`: stdlib oracle, JIT/AOT, GC stress and high descriptors | C compiler; Linux verified, macOS backend unexecuted |
| [package](package/README.md) | Build and consume a source wheel with a port dependency | [Package smoke](../tools/package_smoke.py) in packaging and distribution CI | `uv`; see [packaging requirements](../tools/requirements-packaging.txt) |
| [pytest_native](pytest_native/README.md) | Original pytest-style tests of library APIs, ports, fixtures and `unittest` cases | `make test-pytest-native` in CI: JIT and AOT against original pytest | Pinned pytest from `tools/requirements-dev.txt` |
| [pytest_native_mypyc](pytest_native_mypyc/README.md) | Original tests of mypyc's unchanged `NameGenerator` module | Generated CPython and AOT against pytest in its guide; not run in CI | The hash-pinned `mypyc/namegen.py`, fetched as its guide shows; pinned pytest |
| [route](route/README.md) | Pattern matching and cached event classifications | [App corpus](../tests/programs/apps/example_route.py) and [empty traces](../tests/programs/apps/example_route_empty.py) | None |
| [suggest](suggest/README.md) | Spelling suggestions with `difflib` | [App corpus](../tests/programs/apps/example_suggest.py) | None |
| [topk](topk/README.md) | Word counts and heap-based selection | [App corpus](../tests/programs/apps/example_topk.py) | None |
| [urlstats](urlstats/README.md) | URL parsing and canonicalization with `urllib.parse` | [App corpus](../tests/programs/apps/example_urlstats.py) | None |

## Checks

Reusable API checks live in `test_*.py` files beside the applications. The same
source runs with original CPython pytest and the generated native runner: tests
import the actual application functions, fixtures retain concrete types, and
unsupported behavior is an error. The maintained suite controller supplies each
example's import paths and keeps independent applications in separate processes.

```sh
# Run the shared assertions under generated CPython and compare with original pytest.
python3 tools/pytest_native_suites.py --group examples --mode python

# Run every registered example and benchmark suite under JIT/AOT, with pytest comparison.
make test-pytest-workloads

# Select one example while iterating; this also compares original pytest outcomes.
python3 tools/pytest_native_suites.py --suite byte_bpe --mode aot
```

| Shared API suites | Coverage boundary |
|---|---|
| column, csvstat, cut, latency, linediff, mailmerge, match_dispatch, mazepath, route, suggest, topk, urlstats | In-memory parsing, transformation, output construction, errors, state and aliases |
| byte_bpe, graphs, id_filter, montecarlo, guarded_score | Byte/token results, independent graph/set/document oracles, seeded samples and callback contracts |
| agent, miniui | Wire/action validation and widget state; HTTP, tool processes and raylib remain integration checks |
| ndarray, nanogpt | Pure array/view and numerical contracts; NumPy/PyTorch reference, training, BLAS and foreign-buffer checks remain separate |

See the [native pytest contract](../docs/pytest-native.md) for supported syntax.
These suites add individual assertion outcomes. The broader checks below retain
their recorded output, process-exit, installation and external-backend coverage.
Timing drivers continue to validate complete output before comparing speed;
pytest execution times are not replacements for benchmark measurements.

The app corpus compares JIT and AOT execution with recorded CPython output and
exit status. From the repository root, run all example fixtures with:

```sh
make test FILES="tests/programs/apps/example_*.py tests/programs/apps/byte_bpe.py"
```

These fixtures cover representative behavior and errors. The individual guides
also document HTTP smoke, NumPy and upstream PyTorch comparisons, and their
requirements. The JSON-repair extension replay runs under `make test-ffi` when
the pinned GIL-enabled CPython is available. Package installation has its own
`python3 tools/package_smoke.py` check. `make blas-check` covers the optional
ndarray and nanoGPT adapters; CI runs it with reference BLAS and OpenBLAS.
See [testing](../docs/testing.md) for the full verification groups.

## Benchmarks

The `bench.py` scripts are CPython drivers that build and run the examples;
they are separate from the applications being compiled. Each guide names its
workload and command. Generated inputs and executables go to `build/<example>/`.
The numerical examples also keep recorded results beside their workloads.

Check output agreement before interpreting timings. For a regression comparison,
use the same source, input, toolchain, CPU and thread settings, alternate the
builds being compared, and report repeated runs. Separate compilation, process
startup and warm operation timings. Record compiler revisions with new results;
older tables linked from the guides describe only their recorded builds and hosts.
The [performance guide](../docs/performance.md) covers timing and memory measurement.
