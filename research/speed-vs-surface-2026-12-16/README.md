# Speed and Python surface across Pystachy's history, fourth edition (2026-12-16)

Raw evaluation for a research branch; not for merging into `main` (`research/` is rejected by
`tools/check_repository_hygiene.py` on production branches). Prepared with an AI coding agent at the
repository owner's request.

This edition extends the third (`research/speed-vs-surface-2026-11-22`), second and first editions, all
left unchanged, through `main` `f96efe15` (v0.12.0-alpha.1, 12 December 2026), with the same inputs and harness.
It measures 92 commits and times all of them again in one run, so its speed numbers differ slightly
from earlier editions'. On 16 December main took seven more merges toward an untagged v0.12.0-alpha.2;
they are not measured.

## Progress since the third edition

Between `4998521d` (v0.7.0-alpha.2, the third edition's last measurement, 21 November) and
`f96efe15`, main took 1,306 commits and 96 first-parent commits (all merges); commit subjects name
270 pull requests. All 29 release tags of the period, v0.7.0-alpha.3 to v0.12.0-alpha.1, are sampled.

| | v0.7.0-alpha.2 (third edition) | v0.8.0 | v0.10.0 | v0.12.0-alpha.1 |
|---|---:|---:|---:|---:|
| CPython test methods passing (of 5,905) | 683 | 687 | 689 | 690 |
| … without the method that passes at random | 683 | 687 | 689 | 689 |
| Language and builtins tests passing (of 2,445) | 479 | 479 | 481 | 481 |
| Library tests passing (of 3,460) | 204 | 208 | 208 | 209 |
| Methods rejected at compile time | 5,196 | 5,192 | 5,190 | 5,189 |
| … whose first error is a module Pystachy does not ship (`groups.py`) | 1,044 | 1,044 | 1,044 | 1,044 |
| … whose first error is a class-model, inference or `match` feature | 2,391 | 2,321 | 2,321 | 2,313 |
| Unmodified upstream pyperformance files compiling (of 52) | 9 | 9 | 9 | 9 |
| Adapted ports and microbenchmarks matching CPython (of 31) | 31 | 31 | 31 | 31 |
| Core ports speed index (× CPython 3.13) | 12.75 | 12.70 | 12.63 | 12.50 |
| Microbenchmark speed index (× CPython 3.13) | 18.80 | 18.79 | 18.67 | 18.70 |
| `pystachy build` of `bench/nbody.py` | 0.26 s | 0.27 s | 0.27 s | 0.27 s |
| `bench/nbody.py` executable (bytes) | 156,792 | 172,216 | 171,392 | 171,312 |
| Compiler lines (`pystachy.py` and `src/`) | 83,625 | 91,583 | 94,394 | 98,275 |
| Runtime lines in `runtime.c` / `runtime.py` | 11,015 / 3,637 | 8,228 / 13,008 | 7,921 / 13,670 | 7,879 / 14,223 |
| Compiler IR at the bootstrap fixed point (lines) | 1,141,334 | 1,399,051 | 1,431,549 | 1,483,663 |
| `runtime.py` IR at its fixed point (lines) | 28,199 | 77,910 | 81,949 | 84,772 |
| Compiler executable (MB; of which DWARF line tables) | 8.3 MB (0.0 MB) | 12.1 MB (2.8 MB) | 12.6 MB (3.0 MB) | 12.8 MB (2.9 MB) |
| Bootstrap, rebuilt alone on the idle machine (s) | 490 | 544 | 545 | 518 |
| Stressed self-compilation on CI, x86-64 and aarch64 (`gc-self`) | 406 and 468 s | 463 and 474 s | 474 and 490 s | 387 and 410 s |

The 7 newly passing methods, with no method lost:

| Change | Pull request | Release | Methods |
|---|---|---|---:|
| Subclasses of class templates that take an iterator | #1707, #1716 | v0.7.0-alpha.3 | 2 (`test_deque`) |
| `==` falls back to the reflected method and identity | #1706 | v0.7.0-alpha.3 | 1 (`test_dataclasses`) |
| `copy()` of a `Counter` subclass (rejected for templates until alpha.3, then differed: issue #1741) | #1779 | v0.7.0 | 1 (`test_collections`) |
| `issubclass()` of builtin and exception classes | #1971 | v0.9.0-rc.2 | 2 (`test_bool`, `test_baseexception`) |
| `MersenneTwister_TestBasicOps.test_randrange_bug_1590891`, which passes at random | — | — | 1 (`test_random`) |

26 of the 29 releases changed no deterministic result. The random method passes when
`randrange(10**12, -10**20, -200)` happens not to overflow 64 bits inside the shipped `random` module; it changed
state at 9 of the 36 new samples and passes at v0.12.0-alpha.1, so totals can move by one between
neighbouring commits. Set aside, this harness reproduces every count in the project's own census
(`tests/upstream/core-sweep.md`) from v0.7.0-rc.2 to v0.11.0-rc.1: 686 methods at
v0.7.0-rc.2, 687 at v0.7.0 and v0.8.0, 689 from v0.9.0-rc.2. The same
26 methods compile and differ as at v0.7.0-alpha.2.

The surface stopped moving. In the four days before the third edition, 45 methods began to pass;
in the 21 days since, 6 did deterministically. The first errors of
rejected methods barely moved either: setting aside three messages that embed the checkout path, they changed
for 58 methods at v0.7.0-alpha.3 and 53 at v0.11.0-alpha.2, and for 2 methods in all other steps together
(`raw/progress-steps.txt`). Alpha.3's subclasses of class templates moved 26 `test_with` methods to
`contextlib`'s generator context manager and 26 `test_functools` methods to `partial` used as a
value, and made one rejected method compile but differ; #1728 (templates under ordinary classes) moved all
53 `test_htmlparser` methods, most to the uninferred type of a field. Grouped by what removing them needs
(`raw/groups-*.txt`), the methods stopped by generic class templates fell from 163 to
39, while field and class-attribute types rose from 928 to 963, empty containers from
168 to 180 and modules or classes used as values from 121 to
148; modules that Pystachy does not ship stayed at 1,044.

The period's work went elsewhere. Of 175,764 changed lines (`raw/change_shares.json`), benchmarks and
examples took 30% (mostly `bench/runtime_subset`), tests 22%, tools and CI 14%,
the compiler 13%, the runtime 10%, `wasm/` 5%, documentation 5% and the
library 0%; from 18 to 21 November the compiler took 11% and the library 11%. The
release notes describe dynamic `Any` growing to sets, `match`, numeric identity across modules and an
automatic fallback (`PYSTACHY_DYNAMIC_ANY_FALLBACK`, v0.9.0-alpha.2), most of the runtime moving from C into
compiled `runtime.py` (v0.8.0-alpha.2 onward), a second complete target in WebAssembly (v0.8.0), `object`
storage without dynamic `Any` (v0.11.0-alpha.1), `typing.Protocol` (v0.11.0-alpha.3) and far fewer inference
restarts (v0.9.0). Dynamic `Any` applies only to modules that opt in, and no CPython test does; the probes
below measure what opting in would do. `object` storage and `Protocol` apply to every program, yet no method
started to pass at the releases that added them. WebAssembly is not measured here.

Run-time speed held. The core ports' index was 12.75× CPython 3.13 at v0.7.0-alpha.2 and 12.50× at
v0.12.0-alpha.1, the microbenchmark index 18.80× and 18.70×; the 36 new samples range from 12.45× to 12.94×
and from 18.56× to 18.83×. 52% of the core index's −2% comes from the times of `barnes_hut` (+10%) and `nbody`
(+7%) at the latest commit. Re-timed 15 times, interleaved and pinned (`raw/retime-*.json`), both ran as fast
as on 21 November (19.9 and 20.1 ms; 61.6 and 61.5 ms), and `go`, `hexiom`, `spectral_norm` and `sieve` moved
by 2.4% or less.

The re-timings confirm steps at three integration merges, none bisected. Neither `lib/re` nor the JSON modules
changed at them (apart from six lines of `json.py` on 9 December); each moved runtime code from `runtime.c`
into compiled `runtime.py`. The v0.8.0-alpha.2 integration (1 December; #1828, #1840, #1848) made
`comprehensions` 14% faster (48.2 to 41.7 ms), `fannkuch` 9% and `json_dumps` 9% faster, and `regex_dna` 14%
slower. v0.8.0-alpha.3's runtime batch (2 December; #1850, #1851, #1852, #1857, #1869) moved `regex_dna` −20%
and `regex_effbot` +13%, and v0.10.0-alpha.1's landings (9 December; #1993, #1999) made `regex_dna` 12%,
`regex_effbot` 12% and `json_loads` 11% slower; v0.11.0-alpha.3 took back part of the last (857 to 806 ms).
From 21 November to v0.12.0-alpha.1, net: `comprehensions` −14%, `fannkuch` −10%, `json_dumps` −7%,
`bpe_tokeniser` −4% (within its spread), `regex_dna` +1%, `regex_effbot` +5% and `json_loads` +4%; of these,
only `regex_dna` and `regex_effbot` are in the core index.

The project's weekly performance workflow times main against the fixed commit `80840d26`, which it rebuilds in
every run, on GitHub runners (`raw/weekly-ci.json`). Its five runs did not all get the same kind of machine.
The reference's own times, which only the machine changes, were within 2% of each other in the runs at
`9f147230`, `a130cf51` and `554f1d0f` and 13 to 17% longer in the runs at `32673244` and `f96efe15`, by 0.78×
to 1.40× depending on the workload, and main's time relative to the reference moves with them (`nbody` 0.98 to
1.02 on the first kind of runner, 0.79 and 0.80 on the second). On one kind of runner main moved little: from
`32673244` (30 November) to `f96efe15` by −0.2% over 21 ports and −0.3% over 14 other benchmarks, and from
`a130cf51` (23 November) to `554f1d0f` (7 December) by −2.2% and +0.7%. From 30 November it agrees with the
re-timings on `fannkuch` (−7%, against −9% re-timed) and `nbody` (+1.7%; re-timed 61.6 ms on 21 November and
61.5 ms at v0.12.0-alpha.1) but not on `regex_effbot` (+0.3%; re-timed 250.0 ms on 1 December and 271.5 ms).
Compared across kinds, from `a130cf51` to `f96efe15`, the workflow reads −3% and −1%, with `nbody` at −19%;
the first version of this edition (`feaddf1e`) took that comparison as disagreement with the re-timings. The
microbenchmarks did not move: `words` took 87.7 ms at v0.7.0-alpha.2 and 87.4 ms at v0.12.0-alpha.1 (#1301
stays open), `fib` 56.7 and 57.2 ms, and JIT runs of the six took a median of 0.12 s and 0.12 s.

Executables grew when `pystachy build` began to keep line tables for tracebacks (#1710, v0.7.0-alpha.3):
`bench/nbody.py` went from 156,792 to 172,112 bytes, of which 1,467 are DWARF sections, and the
compiler from 8.3 MB to 11.5 MB, of which 2.6 MB DWARF
(`raw/debug-sections.json`; `PYSTACHY_DEBUG_LINES=0` leaves them out). Builds stayed cheap: `pystachy build` of
`bench/nbody.py` took 0.26 s at v0.7.0-alpha.2 and 0.27 s at v0.12.0-alpha.1 (pinned, medians of three after an
untimed run).

The bootstrap grew by 6%: rebuilt one at a time on the idle machine
(`raw/bootstrap-idle.json`), it took 490 s at v0.7.0-alpha.2, 544 s at v0.8.0,
545 s at v0.10.0 and 518 s at v0.12.0-alpha.1 (488, 541,
542 and 516 s of CPU; the third edition's VM took 415 s for v0.7.0-alpha.2). The compiler grew from 83,625 to 98,275 lines
and its IR from 1,141,334 to 1,483,663, and the bootstrap now also brings `runtime.py`,
3,637 lines then and 14,223 now, to its own fixed point. Per source line the
frontend got faster: the third edition's finding, that inference restarted the whole compiler three times, is
fixed (#1714, v0.7.0-alpha.3). Each compiler compiling its own source on the idle
machine (`raw/selfcompile.json`), the native frontend took 14.1 to 14.2 s at v0.7.0-alpha.2,
7.3 to 7.4 s at alpha.3 and 8.3 s at v0.12.0-alpha.1; the frontend run by CPython (the
bootstrap's first step) 95, 45 and 52 s; the full native build 170,
184 and 211 s. On CI the GC-stressed self-compilation fell to 367 and 375 s at alpha.3, rose to
474 and 490 s at v0.10.0 and came back to 387 and 410 s after #2024 (v0.11.0-alpha.2), within its 600 s bound
at a collection interval of 7,000 allocations (`raw/gcself-ci.txt`).

## Relevant pull requests, documentation and issues

Issues this report filed or relied on, as of 16 December:

| Issue | Status |
|---|---|
| #1741 `Counter`/`deque` subclass `copy()` differs | Closed by #1779 (v0.7.0); the method passes from v0.7.0 on |
| #1301 `words` +22% after #667 | Open; no change in this period |
| #1303 triage and build cost per release | Open. `tests/upstream/core-sweep.md` now records the census at each release candidate (#1673, #1685, #1881), and this harness reproduces every count; build cost per release is not recorded |
| #1304 classes defined inside functions | Open; 247 methods still stop there (247 at v0.7.0-alpha.2) |
| #1305 mapping, starred and class patterns | Open. #1832 (v0.8.0-alpha.2) matches sequence and dataclass patterns on dynamic `Any` subjects; #2075 (class patterns of plain classes) merged on 16 December, after this edition's last commit, and #2076 (mapping patterns of `dict` subjects) is open. 57 methods stop at a pattern |
| #1181 GC-stressed self-compilation | Open. #1714 (one inference attempt) and #2024 (cheaper stressed compile) keep it at 387 and 410 s on CI |
| #118 field inference | Open. Field and class-attribute types are the largest compile-time group (963 methods) |
| #1300, #1302, #706 | Closed before this edition |

Documentation: the census file states each release candidate's counts, and release notes now quote compile
cost (v0.9.0: 188 of 3,461 corpus programs restart inference, against 317 at v0.8.0, and discarded attempts take
1.3% of compile time against 9.7%) and the stressed self-compilation (#2024: 364 s against 452 s on one runner
type). No release note states a pyperformance count, a bootstrap time or an executable size.

## Findings over the whole history

| | Oct 8 (first day) | Oct 20 (v0.1.0-alpha.2) | Nov 11 (v0.4.0-alpha.5) | Nov 21 (v0.7.0-alpha.2) | Dec 12 (v0.12.0-alpha.1) |
|---|---:|---:|---:|---:|---:|
| CPython test methods passing (of 5,905) | 15 | 371 | 397 | 683 | 690 |
| Language and builtins tests passing (of 2,445) | 14 | 211 | 218 | 479 | 481 |
| Adapted pyperformance ports working (of 25) | 0 | 20 | 25 | 25 | 25 |
| Unmodified upstream pyperformance files compiling (of 52) | 0 | 7 | 7 | 9 | 9 |
| Compiler / library / runtime lines | 4,423 / 0 / 2,154 | 45,928 / 46,979 / 9,804 | 66,345 / 55,294 / 14,800 | 83,625 / 75,411 / 17,557 | 98,275 / 75,718 / 25,221 |
| Compiler IR at the bootstrap fixed point (lines) | 52,488 | 707,289 | 906,887 | 1,141,334 | 1,483,663 |
| Microbenchmark speed index (× CPython 3.13) | 17.96 | 18.09 | 18.75 | 18.80 | 18.70 |
| Core ports speed index (× CPython 3.13) | — | 11.74 | 12.20 | 12.75 | 12.50 |
| `pystachy build` of `bench/nbody.py` (s) | 0.43 | 0.91 | 1.42 | 0.26 | 0.27 |

Weeks one and two added about 26 passing methods a day; weeks three to five added 26 in total. From 11 to 21
November 286 more passed: bounded `match` (#1272), field inference and starred patterns, then
the `gc` module, local classes and `enum` names. From 22 November to 12 December, 6 more did, while the
compiler grew by 14,650 lines and the runtime by 7,664.

What blocks the rest at v0.12.0-alpha.1, by first error: the 5,189 rejected methods need a module that
Pystachy does not ship (1,044), a class-model, inference or `match` feature (2,313) or runtime reflection
(537); 1,295 are unassigned. The largest groups are other
missing modules (1,044), field and class-attribute types (963), builtin base classes
(261), classes inside functions (247), enum classes made at run time or with mixins
(206), `pickle` (188) and empty containers (180). In the language and
builtins tests, dynamic-model (925) and static-typing (580) first errors make up
77% of
1,947 rejections.

## Probes at the latest commit

Method by method against the shipped build at v0.12.0-alpha.1 (`raw/probes.json`; the random method set aside):

| Probe | Pass | Gained | Lost | Rejected |
|---|---:|---:|---:|---:|
| Shipped build | 689 | | | 5,189 |
| CPython 3.13.16's pure-Python stdlib on the import path (`import_sweep.py --overlay`) | 680 | +0 | −9 | 5,198 |
| Entry module opted in to dynamic `Any` (`# pystachy: dynamic-any`) | 699 | +11 | −1 | 5,172 |
| Every module opted in (`PYSTACHY_OPT_IN=dynamic-any`) | 699 | +11 | −1 | 5,172 |
| Rejected modules opted in automatically (`PYSTACHY_DYNAMIC_ANY_FALLBACK=1`) | 689 | +0 | −0 | 5,171 |

With CPython's standard library on the import path, none of the 1,422 methods whose first
error points at the library (a module, name, method or call that the shipped library lacks; `classify.py`) passes, as
none of 1,421 did at v0.7.0-alpha.2: 603 still stop at such an error and the rest at the CPython module's own code, most often `configparser`'s
`@cached_property` without a return annotation (288), a redefinition in `locale`
(176) and `numbers.Complex`, whose `__rpow__` has an unannotated parameter
(41). The same `numbers` module makes 9 passing methods fail (`test_statistics` 9),
because it replaces the shipped one.

Opting in to dynamic `Any` changes few results: the pragma on the test's own module gains 11
(`test_copy` 2, `test_statistics` 2, `test_bytes` 1, `test_dictviews` 1, `test_fstring` 1, `test_math` 1, `test_print` 1, `test_sort` 1, `test_weakref` 1) and loses 1, against +8 and −5 at v0.7.0-alpha.2;
opting in every module gives the same result for every method. The automatic fallback compiles
18 rejected methods, among them the pragma's 11 gains, which exit 0 and print the test's success line; but it
reports each retry on standard error, which this harness compares with CPython's, so it gains 0 and loses
0. Dynamic `Any` does not supply missing modules: with every
module opted in, 1,421 of the 1,422 library-blocked methods
still stop at a library error.

## What was measured

92 commits on `main` between 7 October and 12 December 2026 (`commits.txt`): the last commit of
most days, 56 of the 63 release tags (every tag after 11 November) and `71e14a88`, which separates #1519
from #1522. Each was built in its own worktree by its own `make` bootstrap (CPython 3.13.18 for stage 1,
LLVM 18.1.3) and reached its own fixed point. For this edition all 56 earlier commits were rebuilt on
16 December beside the 36 new ones; they reproduce the third edition's compiler IR, binary sizes, census,
AOT and JIT correctness and every method's status exactly (0 differences; the random method differed at
9 commits; `raw/verify-old.json`). Every workload is fixed: the inputs are frozen copies, identical for
every commit.

| Workload | Source | What counts |
|---|---|---|
| CPython test methods | `tools/cpython_test_methods.py` at `b2182a4f` extracted 9,855 unittest methods from the 144 pinned CPython 3.13.16 test files of `tests/upstream/core-methods.sha256` (all hashes verified); 5,905 complete under CPython 3.13.18 and form the denominator | The commit's `pystachy run` (JIT) prints CPython's stdout and stderr and exits the same way, as `triage` compares, including the promoting-int retry |
| Upstream pyperformance | The 52 `run_benchmark.py` files of pyperformance 1.14.0 (sdist SHA-256 `91f74393…`), runner replaced by `census_source()` | `pystachy ir` compiles the file |
| Adapted ports | The 25 ports in `bench/pyperformance` at `b2182a4f` plus the six original `bench/*.py` microbenchmarks; the set stays fixed | AOT output equals CPython's; then timed |

Method results are classified by the text of the first compiler error (`classify.py`) and regrouped by what
removing it needs (`groups.py`); no rule changed since the third edition. Only the first error of each method is
visible.

Timing ran on 16 December after every build and analysis had finished, on an otherwise idle 4-vCPU
x86-64 VM: AOT executables pinned to one CPU, each repetition running CPython 3.13.18 and all 92 commits
in an order rotated by one position, with output checked on every run (`timing.py`). Ports report pyperf's
timed region; microbenchmarks report process wall time. The performance index is the geometric mean of
per-benchmark speedups over CPython on the same source, over a fixed set: the six microbenchmarks, or the
16 ports that worked at every sample since the first one with ten working ports. `unpack_sequence` is
excluded: AOT removes its timed loop. JIT and `pystachy build` times are medians of three runs after one untimed
run per commit. This run's indices are higher than the third edition's for the 56 commits both timed, by
8.9% on average for the core index and 4.7% for the microbenchmark index (at most
13.7%; `raw/edition-agreement.json`): this VM ran CPython's `float` in 742.6 ms against 554.5 ms in the third edition's run, and v0.7.0-alpha.2's executable in 46.4 against 40.2 ms. Each session runs on a new VM; compare
speed within one edition. Pipeline
bootstrap times are single builds run beside another commit's test sweep; `raw/builds.json` keeps the earlier
editions' times for the earlier commits, since this edition rebuilt them two at a time. The idle rebuilds
compare directly.

## Files

- `export/report.pdf`: the print edition, one topic per page (`print/` builds it); `export/report.html`
  (self-contained, works offline) and `export/report.md` (renders on GitHub) keep the dashboard layout,
  with one PNG per chart in `export/images/` and every dataset as CSV and JSON in `export/data/`.
- `commits.txt`: the 92 sampled commits (label, SHA).
- `data/*.json`: the rows charted on the dashboard (`samples`, `speedups`, `history` for all
  788 first-parent commits, `blockers_head`, `unlocks`, `census`, `changes`, `overlay_head`).
- `raw/methods_matrix.csv.gz`: one row per qualified method, one status code per commit (P pass, I pass
  with promoting ints, D compiled but differs, T timeout; rejected: L library, S syntax, Y typing,
  M dynamic, O other). `raw/methods_head_errors.csv.gz`: every method's status and first error at the
  latest commit.
- `raw/timing.json`: every timed run. `raw/builds.json`: bootstrap time, compiler and `runtime.py` IR lines,
  binary size. `raw/retime-*.json`: re-timings of the benchmarks that moved. `raw/bootstrap-idle.json`: the four
  idle-machine bootstraps. `raw/selfcompile.json`: each compiler compiling its own source.
  `raw/edition-agreement.json`: this run against the third edition's. `raw/weekly-ci.json`: the project's weekly
  performance workflow, five runs on two kinds of runner.
  `raw/gcself-ci.txt`: CI's stressed self-compilation per release.
  `raw/debug-sections.json`: executable and DWARF section sizes. `raw/verify-old.json`: the rebuilt earlier
  commits against the third edition.
- `raw/progress-prev-to-head.json`, `raw/progress-steps.txt` (`.json`): methods gained and lost since the third
  edition's last commit and between consecutive samples, with first errors that moved. `raw/groups-*.txt`:
  rejected methods grouped by what removing their first error needs, at v0.7.0-alpha.2, v0.8.0, v0.10.0 and
  v0.12.0-alpha.1. `raw/change_shares.json`: changed lines by area in five periods.
- `raw/methods_head_overlay.json.gz`, `raw/methods_head_dynamic_any*.json.gz`: the latest commit with CPython's
  pure-Python standard library on the path, and with the tests opted in to dynamic `Any` three ways.
- `scripts/`: the harness; `pipeline.sh` and `after_builds.sh` show the order in which it ran,
  `figures.py` prints figures the text quotes and `readme.py` writes this README.
- `page/`: the dashboard (`index.html`, `render.js`) and `export.js`, which wrote `export/`.

## Reproduce

Paths in the scripts point at the session's scratch directory; adjust `S` first.

```sh
python3.13 -I scripts/extract_qualify.py CPYTHON-3.13.16-SRC sweep/methods sweep/qualified.json -j 2
scripts/pipeline.sh commits.txt          # build, method sweep, census, AOT/JIT checks
scripts/after_builds.sh                  # latest-commit probes, timing, idle bootstraps, self-compilations
python3 scripts/git_metrics.py REPO origin/main sweep/git_metrics.json
python3 scripts/report.py commits.txt evolution.json raw/timing.json
python3 scripts/datasets.py evolution.json data
python3 scripts/changes.py data && python3 scripts/analysis.py data
python3 scripts/steps.py commits.txt 1121-1151_4998521d raw/progress-steps.txt raw/progress-steps.json
python3 scripts/readme.py . README.md
```

To redraw the charts from the committed `data/` (`export.js` reads `page/data` and d3 from
`page/node_modules`; it needs Playwright's Chromium):

```sh
cd page && ln -s ../data data && npm install d3@7.9.0 && node export.js OUTDIR
```
