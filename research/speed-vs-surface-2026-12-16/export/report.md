# Pystachy speed vs surface

Performance against the amount of unmodified Python that Pystachy runs, across 92 commits of `main` from the project's first day (Oct 8) to Dec 12 2026 (v0.12.0-alpha.1); dates are UTC. Fourth edition, 16 December 2026: earlier editions measured 35 (12 November), 48 (18 November) and 56 (22 November) of these commits; all of them were rebuilt and timed again together. Scripts and raw data: `research/speed-vs-surface-2026-12-16` on the branch `claude/peaceful-faraday-2yr9q6`.

## Summary

- **Surface grew in steps, then stopped.** CPython test methods passing went from 15 on the first day to 371 at v0.1.0-alpha.2 (Oct 20) and 397 at v0.4.0-alpha.5 (Nov 11). Bounded `match` (#1272) raised it to 493 on Nov 12, and field inference, local classes, `gc` and `enum` to 683 at v0.7.0-alpha.2 (Nov 21). Over the next 36 samples and 29 releases it reached 689 without the method that passes at random (690 with it, 11.7% of 5,905). Language and builtins tests: 14 → 211 → 218 → 310 → 479 → 481 of 2,445.
- **Since the third edition, six methods began to pass deterministically, and none stopped.** Subclasses of class templates (#1707, #1716; 2 `test_deque` methods), `==` falling back to the reflected method and identity (#1706; 1), `copy()` of a `Counter` subclass (#1779, after issue #1741; 1) and `issubclass()` of builtin and exception classes (#1971; 2).
- **The period's work went elsewhere.** Benchmarks and examples took 30% of changed lines, tests 22%, tools and CI 14%, the compiler 13%, the runtime 10% and the library 0%: dynamic `Any` (opt-in), the runtime's move from C into compiled `runtime.py`, WebAssembly, `object` storage, `typing.Protocol` and fewer inference restarts. Rejections went from 5,196 to 5,189; first errors pointing at the library (a module, name, method or call it lacks) stayed at 1,422.
- **Neither escape hatch helps unmodified code.** Adding CPython's own pure-Python standard library makes 0 of the 1,422 library-blocked methods pass. Opting every test in to dynamic `Any` leaves 699 passing with the pragma and 699 with the whole program opted in, against 690 without; the automatic fallback (689) compiles those methods and one more but reports each retry on standard error, which this comparison counts as a difference.
- **Speed held.** The six day-one microbenchmarks ran 18.0× CPython 3.13 on the first day, 18.8× at v0.7.0-alpha.2 and 18.7× at the latest commit. The 16-port pyperformance core set went from 7.8× (Oct 15) to 12.7× at v0.7.0-alpha.2 and 12.5× now.
- **AOT builds stay cheap; executables, the compiler and its bootstrap grow.** `pystachy build` of the day-one nbody took 0.43 s on the first day and 1.43 s at v0.5.0-alpha.1; the precompiled runtime (#1377) cut it to 0.26 s (0.27 s now). Line tables for tracebacks (#1710, v0.7.0-alpha.3) grew nbody's executable from 156,792 to 172,112 bytes. The compiler grew from 83,625 to 98,275 lines and its IR at the bootstrap fixed point from 1,141,334 to 1,483,663; rebuilt one at a time on the idle machine, the bootstrap took 490 s at v0.7.0-alpha.2 and 518 s at v0.12.0-alpha.1. JIT end to end on the small programs went from 0.14 s to 0.12 s.

## Since the third edition (21 November)

Main took 29 release tags between 4998521d and f96efe15. Every tag was measured.

| Date | Release | Commit | Methods | Language | Library | Micro index | Core index | nbody build |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Nov 21 | v0.7.0-alpha.2 | `4998521d` | 683 | 479 | 204 | 18.8× | 12.7× | 0.26 s |
| Nov 23 | v0.7.0-alpha.3 | `e124b71e` | 686 | 479 | 207 | 18.8× | 12.7× | 0.27 s |
| Nov 23 | v0.7.0-rc.1 | `c0f7d7f6` | 686 | 479 | 207 | 18.7× | 12.7× | 0.26 s |
| Nov 23 | v0.7.0-rc.2 | `a130cf51` | 686 | 479 | 207 | 18.7× | 12.6× | 0.28 s |
| Nov 23 | — | `16252929` | 686 | 479 | 207 | 18.7× | 12.7× | 0.27 s |
| Nov 25 | — | `4f936ff6` | 686 | 479 | 207 | 18.6× | 12.6× | 0.26 s |
| Nov 25 | v0.7.0 | `4799a9bc` | 687 | 479 | 208 | 18.6× | 12.6× | 0.26 s |
| Nov 30 | v0.8.0-alpha.1 | `32673244` | 687 | 479 | 208 | 18.7× | 12.5× | 0.27 s |
| Dec 1 | — | `1d133f47` | 687 | 479 | 208 | 18.7× | 12.7× | 0.27 s |
| Dec 2 | v0.8.0-alpha.2 | `5ba8ab86` | 688 | 479 | 209 | 18.7× | 12.6× | 0.27 s |
| Dec 2 | — | `eba8fa94` | 687 | 479 | 208 | 18.7× | 12.8× | 0.27 s |
| Dec 3 | v0.8.0-alpha.3 | `4e26fac5` | 688 | 479 | 209 | 18.8× | 12.8× | 0.27 s |
| Dec 6 | v0.8.0-rc.1 | `a9c71d60` | 687 | 479 | 208 | 18.8× | 12.8× | 0.28 s |
| Dec 7 | v0.8.0-rc.2 | `5f2e23ad` | 687 | 479 | 208 | 18.7× | 12.8× | 0.27 s |
| Dec 7 | v0.8.0 | `1d98076f` | 687 | 479 | 208 | 18.8× | 12.7× | 0.27 s |
| Dec 7 | v0.9.0-alpha.1 | `61e48f74` | 687 | 479 | 208 | 18.8× | 12.8× | 0.29 s |
| Dec 7 | — | `554f1d0f` | 687 | 479 | 208 | 18.7× | 12.8× | 0.28 s |
| Dec 8 | v0.9.0-alpha.2 | `304452bd` | 687 | 479 | 208 | 18.7× | 12.9× | 0.27 s |
| Dec 8 | v0.9.0-alpha.3 | `26e7f9c6` | 687 | 479 | 208 | 18.8× | 12.9× | 0.27 s |
| Dec 8 | v0.9.0-rc.1 | `c0d958fa` | 687 | 479 | 208 | 18.7× | 12.9× | 0.27 s |
| Dec 8 | v0.9.0-rc.2 | `323ec3f1` | 689 | 481 | 208 | 18.8× | 12.8× | 0.27 s |
| Dec 8 | v0.9.0 | `de3ed9ca` | 689 | 481 | 208 | 18.8× | 12.8× | 0.27 s |
| Dec 8 | — | `fc8db41f` | 689 | 481 | 208 | 18.7× | 12.9× | 0.27 s |
| Dec 9 | v0.10.0-alpha.1 | `3fc35910` | 689 | 481 | 208 | 18.7× | 12.7× | 0.27 s |
| Dec 9 | v0.10.0-alpha.2 | `2abee26b` | 689 | 481 | 208 | 18.7× | 12.7× | 0.27 s |
| Dec 9 | v0.10.0-alpha.3 | `670cb4f2` | 690 | 481 | 209 | 18.8× | 12.7× | 0.27 s |
| Dec 9 | v0.10.0-rc.1 | `5a335f68` | 689 | 481 | 208 | 18.7× | 12.8× | 0.27 s |
| Dec 9 | v0.10.0-rc.2 | `43463849` | 689 | 481 | 208 | 18.7× | 12.6× | 0.26 s |
| Dec 9 | v0.10.0 | `858926c6` | 689 | 481 | 208 | 18.7× | 12.6× | 0.27 s |
| Dec 10 | v0.11.0-alpha.1 | `48bb1b26` | 690 | 481 | 209 | 18.8× | 12.6× | 0.27 s |
| Dec 10 | v0.11.0-alpha.2 | `f71657cf` | 689 | 481 | 208 | 18.8× | 12.7× | 0.27 s |
| Dec 10 | v0.11.0-alpha.3 | `d3ee86c9` | 689 | 481 | 208 | 18.7× | 12.7× | 0.27 s |
| Dec 10 | v0.11.0-rc.1 | `35a456d5` | 689 | 481 | 208 | 18.6× | 12.6× | 0.27 s |
| Dec 11 | v0.11.0-rc.2 | `2ebef312` | 689 | 481 | 208 | 18.7× | 12.7× | 0.27 s |
| Dec 11 | — | `5284e15b` | 689 | 481 | 208 | 18.8× | 12.6× | 0.27 s |
| Dec 12 | v0.11.0 | `6a1ba2fd` | 689 | 481 | 208 | 18.7× | 12.6× | 0.27 s |
| Dec 12 | v0.12.0-alpha.1 | `f96efe15` | 690 | 481 | 209 | 18.7× | 12.5× | 0.27 s |

| Change | Pull request | Release | Methods that now pass |
|---|---|---|---:|
| Subclasses of class templates that take an iterator | #1707, #1716 | v0.7.0-alpha.3 | 2 (`test_deque`) |
| `==` falls back to the reflected method and identity | #1706 | v0.7.0-alpha.3 | 1 (`test_dataclasses`) |
| `copy()` of a `Counter` subclass (issue #1741) | #1779 | v0.7.0 | 1 (`test_collections`) |
| `issubclass()` of builtin and exception classes | #1971 | v0.9.0-rc.2 | 2 (`test_bool`, `test_baseexception`) |

One `test_random` method passes or fails at random at every commit: with promoting integers, `randrange()` overflows 64 bits for most seeds. Set aside, this harness gives the project's own census (`tests/upstream/core-sweep.md`) at every release candidate it records, from v0.7.0-rc.2 to v0.11.0-rc.1.

Issues this report filed or relied on: #1741 (`Counter` and `deque` subclass `copy()`) closed by #1779; #1301 (`words`) open; #1303 (per-release triage) open, with the census now recorded per release candidate; #1304 (classes inside functions) open; #1305 (`match` patterns) open, #2075 merged after this edition's last commit and #2076 open; #1181 (GC-stressed self-compilation) open, within its 600 s bound after #2024; #118 (field inference) open.

## Speed against Python surface

One point per sampled commit, joined in time order. Across: extracted CPython test methods it runs with CPython's output. Up: geometric-mean AOT speedup over CPython 3.13 on the same sources (log scale).

![Speed against all CPython test methods passing](images/01-speed-vs-surface-all-methods.png)

The same against language and builtins tests only, and against unmodified upstream pyperformance files that compile:

![Speed against language tests passing](images/02-speed-vs-surface-language-tests.png)

![Speed against upstream files compiling](images/03-speed-vs-surface-upstream-files.png)

## Surface and speed over time

![CPython test methods passing over time](images/04-methods-passing-over-time.png)

![Benchmarks that work over time](images/05-benchmarks-working-over-time.png)

![Performance index over time](images/06-performance-index-over-time.png)

| Date | Release | Methods passing | Language tests | Library tests | Ports working | Upstream files | Micro index | Core index |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Oct 8 | — | 15 | 14 | 1 | 0 | 0 | 18.0× | — |
| Oct 14 | v0.1.0-alpha.1 | 168 | 103 | 65 | 7 | 1 | 18.0× | — |
| Oct 20 | v0.1.0-alpha.2 | 371 | 211 | 160 | 20 | 7 | 18.1× | 11.7× |
| Oct 23 | v0.1.0-alpha.3 | 372 | 212 | 160 | 22 | 7 | 18.1× | 11.7× |
| Nov 2 | v0.1.0-alpha.4 | 378 | 218 | 160 | 23 | 7 | 18.0× | 12.2× |
| Nov 6 | v0.2.0 | 396 | 218 | 178 | 25 | 7 | 18.4× | 12.1× |
| Nov 7 | v0.3.0 | 396 | 218 | 178 | 25 | 7 | 18.5× | 12.1× |
| Nov 10 | v0.4.0-alpha.2 | 397 | 218 | 179 | 25 | 7 | 18.5× | 12.5× |
| Nov 11 | v0.4.0-alpha.5 | 397 | 218 | 179 | 25 | 7 | 18.7× | 12.2× |
| Nov 12 | v0.4.0-alpha.6 | 492 | 310 | 182 | 25 | 7 | 18.6× | 12.0× |
| Nov 12 | v0.4.0-rc.1 | 493 | 310 | 183 | 25 | 7 | 18.5× | 12.3× |
| Nov 13 | v0.4.0 | 492 | 310 | 182 | 25 | 7 | 18.7× | 12.5× |
| Nov 14 | v0.5.0-alpha.1 | 494 | 310 | 184 | 25 | 7 | 18.8× | 12.4× |
| Nov 14 | v0.5.0-alpha.2 | 494 | 310 | 184 | 25 | 7 | 18.6× | 12.5× |
| Nov 15 | v0.5.0-alpha.3 | 500 | 316 | 184 | 25 | 7 | 18.6× | 12.5× |
| Nov 15 | v0.5.0-alpha.4 | 500 | 316 | 184 | 25 | 7 | 18.6× | 12.4× |
| Nov 16 | v0.5.0-alpha.5 | 500 | 316 | 184 | 25 | 7 | 18.5× | 12.5× |
| Nov 17 | v0.5.0-rc.1 | 500 | 316 | 184 | 25 | 7 | 18.5× | 12.5× |
| Nov 17 | v0.5.0 | 500 | 316 | 184 | 25 | 7 | 18.5× | 12.4× |
| Nov 17 | v0.6.0-alpha.1 | 638 | 454 | 184 | 25 | 7 | 18.6× | 12.5× |
| Nov 18 | v0.6.0-alpha.2 | 641 | 457 | 184 | 25 | 7 | 18.6× | 12.5× |
| Nov 18 | v0.6.0-alpha.3 | 655 | 469 | 186 | 25 | 9 | 18.5× | 12.6× |
| Nov 19 | v0.6.0-rc.1 | 655 | 469 | 186 | 25 | 9 | 18.5× | 12.7× |
| Nov 20 | v0.6.0-rc.2 | 655 | 469 | 186 | 25 | 9 | 18.5× | 12.7× |
| Nov 20 | v0.6.0 | 655 | 469 | 186 | 25 | 9 | 18.5× | 12.7× |
| Nov 20 | v0.6.1 | 655 | 469 | 186 | 25 | 9 | 18.5× | 12.6× |
| Nov 20 | v0.7.0-alpha.1 | 683 | 479 | 204 | 25 | 9 | 18.6× | 12.6× |
| Nov 21 | v0.7.0-alpha.2 | 683 | 479 | 204 | 25 | 9 | 18.8× | 12.7× |
| Nov 23 | v0.7.0-alpha.3 | 686 | 479 | 207 | 25 | 9 | 18.8× | 12.7× |
| Nov 23 | v0.7.0-rc.1 | 686 | 479 | 207 | 25 | 9 | 18.7× | 12.7× |
| Nov 23 | v0.7.0-rc.2 | 686 | 479 | 207 | 25 | 9 | 18.7× | 12.6× |
| Nov 25 | v0.7.0 | 687 | 479 | 208 | 25 | 9 | 18.6× | 12.6× |
| Nov 30 | v0.8.0-alpha.1 | 687 | 479 | 208 | 25 | 9 | 18.7× | 12.5× |
| Dec 2 | v0.8.0-alpha.2 | 688 | 479 | 209 | 25 | 9 | 18.7× | 12.6× |
| Dec 3 | v0.8.0-alpha.3 | 688 | 479 | 209 | 25 | 9 | 18.8× | 12.8× |
| Dec 6 | v0.8.0-rc.1 | 687 | 479 | 208 | 25 | 9 | 18.8× | 12.8× |
| Dec 7 | v0.8.0-rc.2 | 687 | 479 | 208 | 25 | 9 | 18.7× | 12.8× |
| Dec 7 | v0.8.0 | 687 | 479 | 208 | 25 | 9 | 18.8× | 12.7× |
| Dec 7 | v0.9.0-alpha.1 | 687 | 479 | 208 | 25 | 9 | 18.8× | 12.8× |
| Dec 8 | v0.9.0-alpha.2 | 687 | 479 | 208 | 25 | 9 | 18.7× | 12.9× |
| Dec 8 | v0.9.0-alpha.3 | 687 | 479 | 208 | 25 | 9 | 18.8× | 12.9× |
| Dec 8 | v0.9.0-rc.1 | 687 | 479 | 208 | 25 | 9 | 18.7× | 12.9× |
| Dec 8 | v0.9.0-rc.2 | 689 | 481 | 208 | 25 | 9 | 18.8× | 12.8× |
| Dec 8 | v0.9.0 | 689 | 481 | 208 | 25 | 9 | 18.8× | 12.8× |
| Dec 9 | v0.10.0-alpha.1 | 689 | 481 | 208 | 25 | 9 | 18.7× | 12.7× |
| Dec 9 | v0.10.0-alpha.2 | 689 | 481 | 208 | 25 | 9 | 18.7× | 12.7× |
| Dec 9 | v0.10.0-alpha.3 | 690 | 481 | 209 | 25 | 9 | 18.8× | 12.7× |
| Dec 9 | v0.10.0-rc.1 | 689 | 481 | 208 | 25 | 9 | 18.7× | 12.8× |
| Dec 9 | v0.10.0-rc.2 | 689 | 481 | 208 | 25 | 9 | 18.7× | 12.6× |
| Dec 9 | v0.10.0 | 689 | 481 | 208 | 25 | 9 | 18.7× | 12.6× |
| Dec 10 | v0.11.0-alpha.1 | 690 | 481 | 209 | 25 | 9 | 18.8× | 12.6× |
| Dec 10 | v0.11.0-alpha.2 | 689 | 481 | 208 | 25 | 9 | 18.8× | 12.7× |
| Dec 10 | v0.11.0-alpha.3 | 689 | 481 | 208 | 25 | 9 | 18.7× | 12.7× |
| Dec 10 | v0.11.0-rc.1 | 689 | 481 | 208 | 25 | 9 | 18.6× | 12.6× |
| Dec 11 | v0.11.0-rc.2 | 689 | 481 | 208 | 25 | 9 | 18.7× | 12.7× |
| Dec 12 | v0.11.0 | 689 | 481 | 208 | 25 | 9 | 18.7× | 12.6× |
| Dec 12 | v0.12.0-alpha.1 | 690 | 481 | 209 | 25 | 9 | 18.7× | 12.5× |

## What stops the remaining CPython tests

The first compiler error of every method that does not compile, grouped by cause. Library and syntax gaps are unbuilt work. Typing and dynamic-model errors come from the typed, interpreter-free design: values whose single static type cannot be inferred, and classes, modules or code used as runtime values. Imports come first in a program, so a missing module hides any later error.

![First errors, language and builtins tests](images/07-first-errors-language-tests.png)

![First errors, all tests](images/08-first-errors-all-tests.png)

![Newly passing methods by previous blocker](images/09-newly-passing-by-previous-blocker.png)

### Most common first errors at the latest commit

| # | First compiler error | Cause | Methods |
|---:|---|---|---:|
| 1 | `cannot infer the type of class attribute 'values'; annotate it (values: T = ...)` | typing | 513 |
| 2 | `module 'configparser' is not supported: it is not a builtin module` | library | 288 |
| 3 | `unsupported base class: single inheritance requires a previously declared ordinary class or a supported exception class` | dynamic | 261 |
| 4 | `module 'fractions' is not supported: it is not a builtin module` | library | 217 |
| 5 | `module 'pickle' is not supported: it is not a builtin module` | dynamic | 179 |
| 6 | `module '_pyio' is not supported: it is not a builtin module` | library | 134 |
| 7 | `module 'locale' is not supported: it is not a builtin module` | library | 127 |
| 8 | `secondary base methods may not use super() or read or write the instance` | dynamic | 99 |
| 9 | `cannot import name 'TemporaryFile' from 'tempfile'` | library | 87 |
| 10 | `module 'array' is not supported: it is not a builtin module` | library | 83 |
| 11 | `Enum() with members is supported as NAME = Enum('NAME', ...) at the top of a module, of literals: this one makes an enum class as the code r` | dynamic | 77 |
| 12 | `cannot infer the type of field 's'; annotate it (self.s: T = ...)` | typing | 77 |
| 13 | `class BuiltinTest.C_get_vars is not supported after a call in the decorators, bases or body of class BuiltinTest: Pystachy makes a nested cl` | dynamic | 72 |
| 14 | `module 'queue' is not supported: it is not a builtin module` | library | 72 |
| 15 | `unsupported call compile(str,str,str)` | dynamic | 65 |

### With CPython's own standard library added (latest commit)

CPython 3.13.16's pure-Python standard library on the import path (`tools/import_sweep.py --overlay`, which leaves out the modules Pystachy ships): 0 of the 1,422 methods blocked by a missing library piece pass. Their next errors:

| Where the method now stops | Cause | Methods |
|---|---|---:|
| now rejected inside CPython's library code | a module or name still missing | 162 |
| now rejected inside CPython's library code | dynamic model (generic bases, redefinitions, class-body statements) | 199 |
| now rejected inside CPython's library code | unimplemented syntax | 8 |
| now rejected inside CPython's library code | other | 330 |
| still rejected in the test itself | a module or name still missing | 441 |
| still rejected in the test itself | dynamic model (generic bases, redefinitions, class-body statements) | 103 |
| still rejected in the test itself | static typing (type not inferred) | 67 |
| still rejected in the test itself | unimplemented syntax | 10 |
| still rejected in the test itself | other | 102 |

## Speed by benchmark and commit

AOT speed relative to CPython 3.13 on the same source. Blue is faster than CPython, red is slower; an empty cell means that commit could not build the benchmark or printed different output.

![Speed by benchmark and commit](images/10-speed-by-benchmark-heatmap.png)

### Largest speed changes and their causes

| Benchmark | From | To | ms before | ms after | Change | Evidence |
|---|---|---|---:|---:|---|---|
| micro_words | 2026-10-17 | 2026-10-18 | 77.1 | 96.3 | Slower: Unicode code-point strings, stage 1 (#667) | bisected to a355c83f |
| regex_dna | 2026-10-18 | 2026-10-19 | 2,055.8 | 284.3 | Faster: lib/re matcher work (#676, #680, #682, #683, #685) | 32 merges; not bisected |
| regex_effbot | 2026-10-18 | 2026-10-19 | 1,447.5 | 292.6 | Faster: same lib/re work | same interval |
| regex_v8 | 2026-10-18 | 2026-10-19 | 1,394.1 | 314.3 | Faster: same lib/re work | same interval |
| scimark | 2026-10-18 | 2026-10-19 | 27.6 | 13.6 | Faster: likely field TBAA (#724) or tuple returns by value (#727) | same interval |
| barnes_hut | 2026-10-18 | 2026-10-19 | 37.6 | 20.6 | Faster: likely the same two changes | same interval |
| float | 2026-11-11 | 2026-11-11 | 46.4 | 62.6 | Slower: listguard bounds-check hoisting with Lean checks (#1268) | bisected to b40ee875 |
| float | 2026-11-12 | 2026-11-12 | 62.7 | 46.9 | Faster: listguard keeps sole calls inlinable in loop copies (#1336) | #1389, v0.4.0-rc.1; closes #1300 |
| chaos | 2026-11-18 | 2026-11-18 | 34.7 | 31.2 | Faster: small ints compared with floats without trunc() (#1437) and other float fast paths | #1548; confirmed by 15 runs |
| comprehensions | 2026-11-30 | 2026-12-01 | 51.6 | 46.3 | Faster: v0.8.0-alpha.2 integration (runtime.py, typed IR, dynamic Any; #1828, #1840, #1848) | re-timed: 48.2 to 41.7 ms |
| json_dumps | 2026-11-30 | 2026-12-01 | 144.4 | 130.2 | Faster: same integration | re-timed: 139.1 ms at v0.7.0-alpha.3, 126.1 ms after |
| fannkuch | 2026-11-30 | 2026-12-01 | 203.5 | 195.0 | Faster: same integration | re-timed: 200.8 to 182.6 ms |
| regex_dna | 2026-11-30 | 2026-12-01 | 160.9 | 173.6 | Slower: same integration | re-timed: 150.7 ms on 21 Nov, 172.4 ms after |
| regex_dna | 2026-12-02 | 2026-12-02 | 175.6 | 139.9 | Faster: v0.8.0-alpha.3 runtime batch (#1850, #1851, #1852, #1857, #1869) | re-timed: 172.4 to 137.1 ms |
| regex_effbot | 2026-12-02 | 2026-12-02 | 254.6 | 292.1 | Slower: same batch | re-timed: 250.0 to 282.2 ms |
| json_loads | 2026-12-08 | 2026-12-09 | 802.4 | 850.9 | Slower: same landings; partly undone by v0.11.0-alpha.3 | re-timed: 768.7 ms at 1d133f47, 856.8 ms after, 792.0 ms at the latest commit |
| regex_dna | 2026-12-08 | 2026-12-09 | 139.9 | 151.9 | Slower: v0.10.0-alpha.1 landings (#1993, #1999) | re-timed: 134.5 to 151.3 ms |
| regex_effbot | 2026-12-08 | 2026-12-09 | 267.5 | 292.0 | Slower: same landings | re-timed: 254.4 to 284.5 ms |

### Each benchmark: first sampled commit where it worked, and the latest

| Benchmark | Works since | Speed then | Speed now | Change |
|---|---|---:|---:|---:|
| barnes_hut | Oct 13 | 24.06× | 40.67× | +69% |
| bpe_tokeniser | Oct 16 | 4.84× | 4.47× | -8% |
| chaos | Oct 15 | 17.13× | 16.56× | -3% |
| comprehensions | Nov 4 | 2.95× | 3.64× | +23% |
| fannkuch | Oct 16 | 3.36× | 3.58× | +7% |
| float | Oct 15 | 14.20× | 15.94× | +12% |
| generators | Oct 16 | 2.23× | 1.85× | -17% |
| go | Oct 15 | 13.60× | 13.15× | -3% |
| hexiom | Oct 15 | 7.48× | 10.53× | +41% |
| json_dumps | Oct 22 | 1.14× | 1.22× | +7% |
| json_loads | Oct 22 | 1.20× | 1.13× | -6% |
| logging | Nov 4 | 1.62× | 1.92× | +19% |
| meteor_contest | Oct 13 | 1.54× | 1.55× | +1% |
| micro_fib | Oct 8 | 21.14× | 19.39× | -8% |
| micro_mandel | Oct 8 | 26.42× | 26.65× | +1% |
| micro_nbody | Oct 8 | 47.38× | 53.42× | +13% |
| micro_sieve | Oct 8 | 5.13× | 7.38× | +44% |
| micro_spectral | Oct 8 | 71.49× | 74.84× | +5% |
| micro_words | Oct 8 | 3.46× | 2.80× | -19% |
| nbody | Oct 10 | 13.95× | 12.69× | -9% |
| nqueens | Oct 15 | 2.96× | 2.80× | -5% |
| pidigits | Oct 26 | 0.87× | 0.90× | +4% |
| raytrace | Oct 15 | 15.72× | 19.44× | +24% |
| regex_dna | Oct 15 | 0.38× | 5.14× | +1245% |
| regex_effbot | Oct 15 | 0.39× | 1.95× | +405% |
| regex_v8 | Oct 13 | 0.22× | 1.38× | +521% |
| richards | Oct 15 | 67.99× | 67.92× | -0% |
| richards_super | Oct 15 | 75.91× | 74.31× | -2% |
| scimark | Oct 13 | 25.95× | 53.41× | +106% |
| spectral_norm | Oct 13 | 60.20× | 59.85× | -1% |

### The 52 unmodified upstream pyperformance files

| Benchmark | Compiles unmodified | First sampled commit that compiled it | First error at the latest commit |
|---|---|---|---|
| fannkuch | yes | Oct 16 | — |
| gc_collect | yes | Nov 18 | — |
| generators | yes | Oct 16 | — |
| nbody | yes | Oct 16 | — |
| nqueens | yes | Oct 16 | — |
| pprint | yes | Nov 18 | — |
| regex_v8 | yes | Oct 13 | — |
| spectral_norm | yes | Oct 20 | — |
| unpack_sequence | yes | Oct 16 | — |
| 2to3 | no | — | `unsupported module attribute sys.executable` |
| argparse | no | — | `unsupported type annotation` |
| async_generators | no | — | `async functions are not supported` |
| async_tree | no | — | `module 'asyncio' is not supported: it is not a builtin module` |
| asyncio_tcp | no | — | `module 'asyncio' is not supported: it is not a builtin module` |
| barnes_hut | no | — | `cannot infer the type of field 'particles'; annotate it (self.particles: T = ...)` |
| base64 | no | — | `'int' has no method 'to_bytes'` |
| bpe_tokeniser | no | — | `cannot infer the type of field '_decoder'; annotate it (self._decoder: T = ...)` |
| chaos | no | — | `cannot infer the type of class attribute '__rmul__'; annotate it (__rmul__: T = ...)` |
| comprehensions | no | — | `cannot infer the type of 'widgets', an empty list so far: annotate it (widgets: list[T] = [])` |
| concurrent_imap | no | — | `module 'multiprocessing' is not supported: it is not a builtin module` |
| coroutines | no | — | `async functions are not supported` |
| crypto_pyaes | no | — | `module 'pyaes' is not supported: it is not a builtin module` |
| decimal_factorial | no | — | `cannot infer what factorial() returns: it calls itself before a return statement does; annotate its return type` |
| decimal_pi | no | — | `expected int, got Decimal` |
| deepcopy | no | — | `unsupported type annotation` |
| deltablue | no | — | `the __init__ of UrnaryConstraint, a subclass of class template Constraint, must call super().__init__(...) once, in a statement of its o` |
| float | no | — | `cannot infer the type of field 'x'; annotate it (self.x: T = ...)` |
| gc_traversal | no | — | `cannot infer the type of 'current_list', an empty list so far: annotate it (current_list: list[T] = [])` |
| go | no | — | `cannot infer the type of field 'pos_child'; annotate it (self.pos_child: T = ...)` |
| hexiom | no | — | `cannot infer the type of field 'nodes_by_id'; annotate it (self.nodes_by_id: T = ...)` |
| json_dumps | no | — | `cannot infer the type of an empty dict; add a type annotation (d: dict[K, V] = {}, or -> dict[K, V] on a function returning the dict)` |
| json_loads | no | — | `expected int, got str (this dict display's values have no one type: annotate the display with a union of their types where one holds th` |
| logging | no | — | `expected <function bench_silent>, got <function bench_simple_output> (each function is a type of its own: a variable, a list's items or a ` |
| mdp | no | — | `module 'fractions' is not supported: it is not a builtin module` |
| meteor_contest | no | — | `expected int, got float` |
| pathlib | no | — | `'pathlib.PosixPath' object has no method 'stat'` |
| pickle | no | — | `module 'pickle' is not supported: it is not a builtin module` |
| pidigits | no | — | `map() is supported as the argument of list(), tuple() (with scalar or optional scalar items), bytes(), sorted(), sum(), min(), max(), any` |
| pyflate | no | — | `cannot infer the type of field 'f'; annotate it (self.f: T = ...)` |
| python_startup | no | — | `unsupported module attribute sys.executable` |
| raytrace | no | — | `module 'array' is not supported: it is not a builtin module` |
| regex_compile | no | — | `cannot infer the type of 'regexes', which capture_compile() reads, where it is defined: annotate it (regexes: T = ...)` |
| regex_dna | no | — | `expected str, got bytes` |
| regex_effbot | no | — | `type <function bench_regex_effbot> has no attribute 'data'` |
| richards | no | — | `cannot infer the type of field 'taskTab'; annotate it (self.taskTab: T = ...)` |
| richards_super | no | — | `cannot infer the type of field 'taskTab'; annotate it (self.taskTab: T = ...)` |
| scimark | no | — | `module 'array' is not supported: it is not a builtin module` |
| sqlite_synth | no | — | `module 'sqlite3' is not supported: it is not a builtin module` |
| telco | no | — | `'typing.Iterator-i1' object has no method 'read'` |
| tomli_loads | no | — | `module 'tomli' is not supported: it is not a builtin module` |
| typing_runtime_protocols | no | — | `Protocol HasX: a stored interface's members are its methods and properties (an attribute declaration is not supported yet` |
| xml_etree | no | — | `module 'xml' is not supported: it is not a builtin module` |

## What the surface cost

![Lines of source at every commit](images/11-source-lines.png)

![Compile time for fixed programs](images/12-compile-time.png)

| Date | Release | Compiler lines | Library lines | Runtime lines | Compiler IR lines | AOT build nbody | AOT build richards | AOT build raytrace | JIT small programs |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Oct 8 | — | 4,423 | 0 | 2,154 | 52,488 | 0.43 s | — | — | 0.14 s |
| Oct 14 | v0.1.0-alpha.1 | 24,648 | 15,040 | 6,685 | 360,753 | 0.66 s | — | — | 0.14 s |
| Oct 20 | v0.1.0-alpha.2 | 45,928 | 46,979 | 9,804 | 707,289 | 0.91 s | 1.24 s | 1.11 s | 0.12 s |
| Oct 23 | v0.1.0-alpha.3 | 49,848 | 46,865 | 10,043 | 675,209 | 0.89 s | 1.27 s | 1.17 s | 0.12 s |
| Nov 2 | v0.1.0-alpha.4 | 57,902 | 47,277 | 12,204 | 792,790 | 1.21 s | 1.65 s | 1.35 s | 0.14 s |
| Nov 6 | v0.2.0 | 60,772 | 55,036 | 13,189 | 832,277 | 1.41 s | 1.79 s | 1.54 s | 0.13 s |
| Nov 7 | v0.3.0 | 64,218 | 55,282 | 13,997 | 875,344 | 1.40 s | 1.84 s | 1.56 s | 0.13 s |
| Nov 10 | v0.4.0-alpha.2 | 65,199 | 55,293 | 14,798 | 887,322 | 1.45 s | 1.83 s | 1.53 s | 0.12 s |
| Nov 11 | v0.4.0-alpha.5 | 66,345 | 55,294 | 14,800 | 906,887 | 1.42 s | 1.85 s | 1.55 s | 0.11 s |
| Nov 12 | v0.4.0-alpha.6 | 66,847 | 55,378 | 14,800 | 912,869 | 1.42 s | 1.83 s | 1.54 s | 0.11 s |
| Nov 12 | v0.4.0-rc.1 | 66,955 | 55,390 | 14,800 | 914,514 | 1.42 s | 1.85 s | 1.55 s | 0.12 s |
| Nov 13 | v0.4.0 | 67,134 | 55,390 | 14,810 | 916,715 | 1.42 s | 1.83 s | 1.54 s | 0.11 s |
| Nov 14 | v0.5.0-alpha.1 | 67,642 | 55,414 | 14,810 | 923,418 | 1.43 s | 1.86 s | 1.56 s | 0.11 s |
| Nov 14 | v0.5.0-alpha.2 | 68,290 | 55,414 | 14,811 | 932,028 | 0.26 s | 0.55 s | 0.57 s | 0.11 s |
| Nov 15 | v0.5.0-alpha.3 | 69,979 | 57,546 | 15,010 | 959,093 | 0.25 s | 0.55 s | 0.56 s | 0.11 s |
| Nov 15 | v0.5.0-alpha.4 | 69,993 | 58,030 | 15,012 | 959,245 | 0.25 s | 0.53 s | 0.56 s | 0.12 s |
| Nov 16 | v0.5.0-alpha.5 | 70,225 | 58,030 | 15,012 | 961,586 | 0.26 s | 0.54 s | 0.56 s | 0.12 s |
| Nov 17 | v0.5.0-rc.1 | 70,431 | 58,030 | 15,012 | 963,719 | 0.25 s | 0.56 s | 0.58 s | 0.11 s |
| Nov 17 | v0.5.0 | 70,431 | 58,030 | 15,012 | 963,719 | 0.25 s | 0.56 s | 0.57 s | 0.11 s |
| Nov 17 | v0.6.0-alpha.1 | 71,678 | 59,716 | 15,018 | 981,589 | 0.25 s | 0.55 s | 0.58 s | 0.12 s |
| Nov 18 | v0.6.0-alpha.2 | 76,046 | 60,771 | 15,738 | 1,042,269 | 0.25 s | 0.54 s | 0.56 s | 0.11 s |
| Nov 18 | v0.6.0-alpha.3 | 77,778 | 74,120 | 17,016 | 1,063,078 | 0.25 s | 0.54 s | 0.56 s | 0.11 s |
| Nov 19 | v0.6.0-rc.1 | 77,860 | 74,120 | 17,016 | 1,064,114 | 0.25 s | 0.55 s | 0.57 s | 0.11 s |
| Nov 20 | v0.6.0-rc.2 | 77,868 | 74,120 | 17,032 | 1,064,204 | 0.25 s | 0.55 s | 0.58 s | 0.11 s |
| Nov 20 | v0.6.0 | 77,868 | 74,120 | 17,032 | 1,064,204 | 0.25 s | 0.54 s | 0.57 s | 0.11 s |
| Nov 20 | v0.6.1 | 77,958 | 74,126 | 17,057 | 1,065,021 | 0.25 s | 0.56 s | 0.60 s | 0.11 s |
| Nov 20 | v0.7.0-alpha.1 | 82,078 | 75,392 | 17,073 | 1,119,428 | 0.25 s | 0.56 s | 0.57 s | 0.12 s |
| Nov 21 | v0.7.0-alpha.2 | 83,625 | 75,411 | 17,557 | 1,141,334 | 0.26 s | 0.56 s | 0.58 s | 0.12 s |
| Nov 23 | v0.7.0-alpha.3 | 85,612 | 75,466 | 17,966 | 1,303,620 | 0.27 s | 0.60 s | 0.67 s | 0.12 s |
| Nov 23 | v0.7.0-rc.1 | 85,680 | 75,469 | 17,966 | 1,304,904 | 0.26 s | 0.60 s | 0.64 s | 0.11 s |
| Nov 23 | v0.7.0-rc.2 | 85,881 | 75,493 | 17,966 | 1,307,188 | 0.28 s | 0.59 s | 0.62 s | 0.12 s |
| Nov 25 | v0.7.0 | 86,858 | 75,497 | 17,966 | 1,325,530 | 0.26 s | 0.58 s | 0.63 s | 0.12 s |
| Nov 30 | v0.8.0-alpha.1 | 88,898 | 75,497 | 18,118 | 1,354,393 | 0.27 s | 0.58 s | 0.62 s | 0.12 s |
| Dec 2 | v0.8.0-alpha.2 | 90,847 | 75,526 | 23,293 | 1,390,119 | 0.27 s | 0.59 s | 0.63 s | 0.11 s |
| Dec 3 | v0.8.0-alpha.3 | 91,565 | 75,532 | 24,114 | 1,398,661 | 0.27 s | 0.59 s | 0.61 s | 0.11 s |
| Dec 6 | v0.8.0-rc.1 | 91,583 | 75,532 | 24,141 | 1,399,051 | 0.28 s | 0.60 s | 0.62 s | 0.11 s |
| Dec 7 | v0.8.0-rc.2 | 91,583 | 75,532 | 24,141 | 1,399,051 | 0.27 s | 0.61 s | 0.62 s | 0.11 s |
| Dec 7 | v0.8.0 | 91,583 | 75,532 | 24,141 | 1,399,051 | 0.27 s | 0.60 s | 0.61 s | 0.12 s |
| Dec 7 | v0.9.0-alpha.1 | 92,293 | 75,532 | 24,141 | 1,405,363 | 0.29 s | 0.60 s | 0.62 s | 0.12 s |
| Dec 8 | v0.9.0-alpha.2 | 93,120 | 75,539 | 24,336 | 1,413,056 | 0.27 s | 0.60 s | 0.64 s | 0.11 s |
| Dec 8 | v0.9.0-alpha.3 | 93,550 | 75,535 | 24,404 | 1,418,624 | 0.27 s | 0.60 s | 0.62 s | 0.12 s |
| Dec 8 | v0.9.0-rc.1 | 93,853 | 75,535 | 24,404 | 1,421,926 | 0.27 s | 0.59 s | 0.61 s | 0.12 s |
| Dec 8 | v0.9.0-rc.2 | 94,036 | 75,535 | 24,404 | 1,424,067 | 0.27 s | 0.59 s | 0.62 s | 0.12 s |
| Dec 8 | v0.9.0 | 94,036 | 75,535 | 24,404 | 1,424,067 | 0.27 s | 0.58 s | 0.61 s | 0.12 s |
| Dec 9 | v0.10.0-alpha.1 | 94,193 | 75,613 | 24,439 | 1,427,817 | 0.27 s | 0.59 s | 0.61 s | 0.12 s |
| Dec 9 | v0.10.0-alpha.2 | 94,366 | 75,646 | 24,496 | 1,430,818 | 0.27 s | 0.59 s | 0.61 s | 0.12 s |
| Dec 9 | v0.10.0-alpha.3 | 94,379 | 75,675 | 24,496 | 1,431,212 | 0.27 s | 0.59 s | 0.61 s | 0.12 s |
| Dec 9 | v0.10.0-rc.1 | 94,379 | 75,675 | 24,710 | 1,431,212 | 0.27 s | 0.60 s | 0.61 s | 0.11 s |
| Dec 9 | v0.10.0-rc.2 | 94,394 | 75,675 | 24,710 | 1,431,549 | 0.26 s | 0.60 s | 0.61 s | 0.12 s |
| Dec 9 | v0.10.0 | 94,394 | 75,675 | 24,710 | 1,431,549 | 0.27 s | 0.60 s | 0.60 s | 0.12 s |
| Dec 10 | v0.11.0-alpha.1 | 94,595 | 75,675 | 24,947 | 1,434,165 | 0.27 s | 0.59 s | 0.61 s | 0.12 s |
| Dec 10 | v0.11.0-alpha.2 | 94,838 | 75,675 | 24,947 | 1,436,768 | 0.27 s | 0.60 s | 0.61 s | 0.12 s |
| Dec 10 | v0.11.0-alpha.3 | 96,967 | 75,675 | 25,076 | 1,465,353 | 0.27 s | 0.59 s | 0.64 s | 0.12 s |
| Dec 10 | v0.11.0-rc.1 | 96,974 | 75,675 | 25,076 | 1,465,462 | 0.27 s | 0.59 s | 0.63 s | 0.11 s |
| Dec 11 | v0.11.0-rc.2 | 97,325 | 75,675 | 25,118 | 1,470,474 | 0.27 s | 0.60 s | 0.68 s | 0.11 s |
| Dec 12 | v0.11.0 | 97,721 | 75,675 | 25,200 | 1,476,618 | 0.27 s | 0.58 s | 0.65 s | 0.12 s |
| Dec 12 | v0.12.0-alpha.1 | 98,275 | 75,718 | 25,221 | 1,483,663 | 0.27 s | 0.60 s | 0.63 s | 0.12 s |

## How this was measured

- Commits: 92 points on `main` from 7 October to 12 December 2026: an end-of-day commit for most days, every release tag after 11 November and `71e14a88`, which separates #1519 from #1522. Each was built with its own `make` bootstrap (CPython 3.13 hosting stage 1, LLVM 18.1.3) in a separate worktree and checked at its own fixed point. All 92 were built on 16 December; the 56 that earlier editions measured reproduce their method results, census, AOT and JIT correctness, compiler IR and binary sizes exactly, apart from the method that passes at random.
- CPython test methods: today's `tools/cpython_test_methods.py` extracted 9,855 unittest methods from the 144 pinned CPython 3.13.16 test files of `tests/upstream/core-methods.sha256` (hashes verified); 5,905 complete under CPython 3.13.18 and form the denominator. A method passes when the commit's JIT prints CPython's stdout and stderr and exits the same way, including on a retry with promoting ints. The counts at v0.4.0 and v0.5.0 (492 and 500) equal the manual triage in #1303, those at v0.6.0-alpha.2 and v0.7.0-alpha.1 (641 and 683) the counts in #1560 and #1673, and those from v0.7.0-rc.2 to v0.11.0-rc.1 the project's census, once one `test_random` method that passes at random is set aside.
- Language and builtins tests are the 60 files that test syntax, builtins and core types (`test_set`, `test_patma`, `test_builtin`, `test_exceptions` and the like); the rest test standard-library modules.
- Performance: today's 25 adapted pyperformance ports and the six original microbenchmarks, built AOT by each commit and run pinned to one CPU on an otherwise idle 4-vCPU x86-64 VM, every commit interleaved in each repetition with CPython 3.13.18. Ports report pyperf's timed region; microbenchmarks report process wall time. Every run's output must equal CPython's. `unpack_sequence` is left out because AOT removes its timed loop.
- Repetitions: all 92 commits timed together in one run on 16 December, five runs per port and seven per microbenchmark at every commit, medians reported. Between a benchmark's second-fastest and second-slowest run the spread was 3% at the median and 1–7% for four in five benchmark–commit pairs, up to 48% at single commits of `barnes_hut` and `bpe_tokeniser`, so index changes under about 5% are within noise.
- The core set is the 16 ports whose output matched at every sampled commit since the first one with ten working ports (15 October): barnes_hut, chaos, float, go, hexiom, meteor_contest, nbody, nqueens, raytrace, regex_dna, regex_effbot, regex_v8, richards, richards_super, scimark, spectral_norm.
- Compile time: `pystachy build` of nbody (day-one), richards and raytrace, pinned to one CPU, medians of three runs after one untimed run per commit; JIT end-to-end runs of the six day-one programs with the program cache off and a warm runtime cache, timed the same way. Bootstrap: one `make` per commit beside another commit's test sweep; v0.7.0-alpha.2, v0.8.0, v0.10.0 and the latest commit were also rebuilt one at a time on the idle machine on 16 December.
- Causes are assigned from the text of the first compiler error. A method needs every blocker removed, and only the first is visible, so the categories show what is in front, not everything that remains.
- Bisection (first edition): `float` over the 7 first-parent merges between Nov 10 and alpha.5, and `words` over the 15 between Oct 17 and Oct 18, timing each probe 9 times pinned to one CPU. The third edition re-timed both, and `fib`, 15 times at the bisected endpoints and the fixes; this edition re-timed the benchmarks whose speed moved after 21 November.

## Data

Every chart and table above comes from these files in `data/` (JSON as charted, CSV for spreadsheets):

| File | What it holds |
|---|---|
| `samples` | **Sampled commits.** One row per sampled commit on main from 7 October to 12 December 2026: CPython test methods passing, first-error causes, benchmarks that work, source size and compiler size. |
| `speedups` | **AOT speed per benchmark and commit.** Median AOT time of each benchmark at each sampled commit and of CPython 3.13.18 on the same source, measured pinned to one core on an idle 4-vCPU VM; speedup is CPython's time over the commit's. |
| `history` | **Source size at every commit on main.** Lines of compiler, shipped library and runtime source, and differential test counts, at each of the 788 first-parent commits on main up to 12 December 2026. |
| `blockers_head` | **Most common first errors, latest commit.** The 15 most frequent first compiler errors among the CPython test methods v0.12.0-alpha.1 rejects, with the cause each was assigned. |
| `unlocks` | **Newly passing methods per sampled commit.** Methods that pass at a sampled commit but not at the previous one, by the cause of their first error at the previous one. |
| `census` | **Unmodified upstream pyperformance files.** Whether each of the 52 pyperformance 1.14.0 benchmark files compiles with only pyperf's runner replaced, the first sampled commit that compiled it, and its first error at the latest commit. |
| `changes` | **Largest speed changes and their causes.** The biggest AOT time changes between consecutive sampled commits, with the merge that caused each where a bisection found it, or the merges the interval contains; changes after 21 November were confirmed by 15-run re-timings. |
| `overlay_head` | **Latest commit with CPython's standard library added.** Where the methods blocked by a missing library piece stop when CPython 3.13.16's pure-Python standard library is on the import path, and how many pass with every test opted in to dynamic Any three ways, at v0.12.0-alpha.1. |
| `perf_index` | **Performance index per commit (calculated).** Geometric mean of the per-benchmark AOT speedups over CPython 3.13 at each sampled commit: over the 16-port pyperformance core set where all 16 were measured, and over the six day-one microbenchmarks. |
| `findings` | **Findings since v0.1.0-alpha.2 and since the previous edition.** Methods passing at v0.1.0-alpha.2 and gained since, compiler lines added since, methods and language tests gained since the previous edition (v0.7.0-alpha.2, main 4998521d), the share of typing and dynamic-model first errors in language tests at the latest commit, and methods unlocked from each since the release. |
| `perf_index` | **Performance index per commit.** The core and micro indices above, computed from `speedups` (CSV only). |

## Appendix: every sampled commit

| Date | Release | Commit | Methods | Language | Library | Differs | Ports | Upstream | Micro | Core | Blocked: library | syntax | typing | dynamic | other |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Oct 8 | — | `4f7d51c5d6` | 15 | 14 | 1 | 0 | 0 | 0 | 18.0× | — | 430 | 5321 | 96 | 26 | 17 |
| Oct 10 | — | `caf100d84f` | 51 | 50 | 1 | 0 | 2 | 0 | 18.0× | — | 3964 | 503 | 282 | 1094 | 11 |
| Oct 10 | — | `3542d631c3` | 51 | 50 | 1 | 0 | 2 | 0 | 18.0× | — | 3964 | 503 | 282 | 1094 | 11 |
| Oct 12 | — | `bd56b3742b` | 51 | 50 | 1 | 1 | 2 | 0 | 18.0× | — | 3963 | 503 | 282 | 1094 | 11 |
| Oct 13 | — | `535a6f14fd` | 112 | 99 | 13 | 18 | 7 | 1 | 17.9× | — | 3829 | 358 | 246 | 1289 | 53 |
| Oct 14 | — | `438565eb16` | 168 | 103 | 65 | 18 | 7 | 1 | 17.9× | — | 3470 | 382 | 308 | 1481 | 78 |
| Oct 14 | v0.1.0-alpha.1 | `aad4f1c21c` | 168 | 103 | 65 | 18 | 7 | 1 | 18.0× | — | 3470 | 382 | 308 | 1481 | 78 |
| Oct 15 | — | `bdc20a24c7` | 195 | 103 | 92 | 85 | 17 | 1 | 17.9× | 7.8× | 3182 | 404 | 689 | 1016 | 334 |
| Oct 16 | — | `237915902d` | 322 | 185 | 137 | 15 | 20 | 6 | 18.0× | 8.0× | 3074 | 271 | 841 | 1254 | 128 |
| Oct 17 | — | `6397781363` | 342 | 199 | 143 | 18 | 20 | 6 | 17.3× | 7.9× | 2834 | 289 | 898 | 1396 | 128 |
| Oct 18 | — | `bb5ac4ab43` | 342 | 199 | 143 | 18 | 20 | 6 | 17.8× | 8.0× | 2834 | 289 | 898 | 1396 | 128 |
| Oct 19 | — | `b040f45ebf` | 342 | 199 | 143 | 18 | 20 | 6 | 18.2× | 11.8× | 2834 | 289 | 898 | 1396 | 128 |
| Oct 20 | v0.1.0-alpha.2 | `afb59cd3c3` | 371 | 211 | 160 | 18 | 20 | 7 | 18.1× | 11.7× | 2753 | 298 | 896 | 1432 | 137 |
| Oct 21 | — | `11722f0c05` | 371 | 211 | 160 | 18 | 20 | 7 | 18.2× | 11.8× | 2753 | 298 | 896 | 1432 | 137 |
| Oct 22 | — | `7514bef719` | 371 | 211 | 160 | 18 | 22 | 7 | 18.1× | 11.8× | 2753 | 298 | 896 | 1432 | 137 |
| Oct 23 | v0.1.0-alpha.3 | `f5a09d4223` | 372 | 212 | 160 | 18 | 22 | 7 | 18.1× | 11.7× | 2753 | 298 | 895 | 1432 | 137 |
| Oct 24 | — | `6f5b169bc2` | 372 | 212 | 160 | 18 | 22 | 7 | 17.9× | 11.5× | 2753 | 298 | 895 | 1432 | 137 |
| Oct 25 | — | `de65c6fbfe` | 372 | 212 | 160 | 18 | 22 | 7 | 17.9× | 11.3× | 2753 | 298 | 895 | 1432 | 137 |
| Oct 26 | — | `368b12a560` | 377 | 217 | 160 | 17 | 23 | 7 | 17.9× | 11.9× | 2753 | 298 | 891 | 1432 | 137 |
| Oct 27 | — | `48b28bb13f` | 378 | 218 | 160 | 16 | 23 | 7 | 18.1× | 11.8× | 2753 | 298 | 895 | 1436 | 129 |
| Oct 28 | — | `5e553e1064` | 378 | 218 | 160 | 16 | 23 | 7 | 17.9× | 11.7× | 2753 | 298 | 895 | 1436 | 129 |
| Oct 29 | — | `d9de6b186b` | 378 | 218 | 160 | 16 | 23 | 7 | 18.0× | 12.0× | 2753 | 298 | 895 | 1436 | 129 |
| Oct 30 | — | `06e3ad5d08` | 378 | 218 | 160 | 16 | 23 | 7 | 18.1× | 12.0× | 2753 | 298 | 895 | 1436 | 129 |
| Oct 31 | — | `07b26e0242` | 379 | 218 | 161 | 16 | 23 | 7 | 18.1× | 12.0× | 2753 | 298 | 894 | 1436 | 129 |
| Nov 2 | — | `14d4eb15cb` | 378 | 218 | 160 | 16 | 23 | 7 | 17.8× | 11.9× | 2753 | 298 | 895 | 1436 | 129 |
| Nov 2 | v0.1.0-alpha.4 | `9c8bc74648` | 378 | 218 | 160 | 16 | 23 | 7 | 18.0× | 12.2× | 2753 | 298 | 895 | 1436 | 129 |
| Nov 4 | — | `a1436c85fa` | 396 | 218 | 178 | 16 | 25 | 7 | 18.4× | 11.9× | 2449 | 303 | 1011 | 1598 | 132 |
| Nov 5 | — | `d81279361d` | 396 | 218 | 178 | 16 | 25 | 7 | 18.4× | 12.0× | 2429 | 303 | 1031 | 1598 | 132 |
| Nov 6 | v0.2.0 | `e7513fd5b7` | 396 | 218 | 178 | 16 | 25 | 7 | 18.4× | 12.1× | 2429 | 303 | 1031 | 1598 | 132 |
| Nov 7 | v0.3.0 | `c5b8b4fceb` | 396 | 218 | 178 | 16 | 25 | 7 | 18.5× | 12.1× | 2429 | 303 | 1031 | 1598 | 132 |
| Nov 9 | — | `d6b9b3f18b` | 396 | 218 | 178 | 16 | 25 | 7 | 18.4× | 12.2× | 2429 | 303 | 1031 | 1598 | 132 |
| Nov 10 | v0.4.0-alpha.2 | `070c8137ed` | 397 | 218 | 179 | 16 | 25 | 7 | 18.5× | 12.5× | 2429 | 303 | 1031 | 1598 | 131 |
| Nov 11 | — | `d02995cb7b` | 398 | 218 | 180 | 16 | 25 | 7 | 18.5× | 12.5× | 2429 | 303 | 1030 | 1598 | 131 |
| Nov 11 | v0.4.0-alpha.5 | `b2182a4f01` | 397 | 218 | 179 | 16 | 25 | 7 | 18.7× | 12.2× | 2429 | 303 | 1031 | 1598 | 131 |
| Nov 12 | — | `8434a911be` | 493 | 310 | 183 | 24 | 25 | 7 | 18.5× | 12.3× | 2429 | 82 | 1044 | 1608 | 225 |
| Nov 12 | v0.4.0-alpha.6 | `0b13a21210` | 492 | 310 | 182 | 24 | 25 | 7 | 18.6× | 12.0× | 2429 | 82 | 1045 | 1608 | 225 |
| Nov 12 | v0.4.0-rc.1 | `30822255ee` | 493 | 310 | 183 | 24 | 25 | 7 | 18.5× | 12.3× | 2429 | 82 | 1044 | 1608 | 225 |
| Nov 13 | — | `bf699eb5ba` | 492 | 310 | 182 | 24 | 25 | 7 | 18.6× | 12.5× | 2429 | 82 | 1045 | 1608 | 225 |
| Nov 13 | v0.4.0 | `5f81cc2563` | 492 | 310 | 182 | 24 | 25 | 7 | 18.7× | 12.5× | 2429 | 82 | 1045 | 1608 | 225 |
| Nov 14 | v0.5.0-alpha.1 | `a73c56c92f` | 494 | 310 | 184 | 24 | 25 | 7 | 18.8× | 12.4× | 2429 | 82 | 1045 | 1608 | 223 |
| Nov 14 | v0.5.0-alpha.2 | `8049014349` | 494 | 310 | 184 | 24 | 25 | 7 | 18.6× | 12.5× | 2429 | 82 | 1045 | 1608 | 223 |
| Nov 15 | v0.5.0-alpha.3 | `49a149adba` | 500 | 316 | 184 | 25 | 25 | 7 | 18.6× | 12.5× | 2401 | 63 | 1059 | 1624 | 233 |
| Nov 15 | v0.5.0-alpha.4 | `3da553ee56` | 500 | 316 | 184 | 25 | 25 | 7 | 18.6× | 12.4× | 2401 | 63 | 1059 | 1624 | 233 |
| Nov 16 | v0.5.0-alpha.5 | `9f1472309f` | 500 | 316 | 184 | 25 | 25 | 7 | 18.5× | 12.5× | 2401 | 63 | 1059 | 1624 | 233 |
| Nov 17 | v0.5.0-rc.1 | `9cb9cc72dd` | 500 | 316 | 184 | 25 | 25 | 7 | 18.5× | 12.5× | 2401 | 63 | 1059 | 1624 | 233 |
| Nov 17 | v0.5.0 | `d58034c1ca` | 500 | 316 | 184 | 25 | 25 | 7 | 18.5× | 12.4× | 2401 | 63 | 1059 | 1624 | 233 |
| Nov 17 | — | `71e14a88d9` | 500 | 316 | 184 | 25 | 25 | 7 | 18.5× | 12.5× | 2396 | 63 | 1062 | 1626 | 233 |
| Nov 17 | v0.6.0-alpha.1 | `3cf23d2035` | 638 | 454 | 184 | 25 | 25 | 7 | 18.6× | 12.5× | 2400 | 56 | 943 | 1633 | 210 |
| Nov 18 | v0.6.0-alpha.2 | `e2b97bb452` | 641 | 457 | 184 | 24 | 25 | 7 | 18.6× | 12.5× | 2404 | 56 | 895 | 1670 | 215 |
| Nov 18 | v0.6.0-alpha.3 | `8259611ec8` | 655 | 469 | 186 | 24 | 25 | 9 | 18.5× | 12.6× | 2315 | 57 | 970 | 1654 | 230 |
| Nov 19 | v0.6.0-rc.1 | `d35417c967` | 655 | 469 | 186 | 24 | 25 | 9 | 18.5× | 12.7× | 2315 | 57 | 970 | 1654 | 230 |
| Nov 20 | v0.6.0-rc.2 | `299d12ad5b` | 655 | 469 | 186 | 24 | 25 | 9 | 18.5× | 12.7× | 2315 | 57 | 970 | 1654 | 230 |
| Nov 20 | v0.6.0 | `817c9cd9e8` | 655 | 469 | 186 | 24 | 25 | 9 | 18.5× | 12.7× | 2315 | 57 | 970 | 1654 | 230 |
| Nov 20 | v0.6.1 | `37512410e0` | 655 | 469 | 186 | 24 | 25 | 9 | 18.5× | 12.6× | 2315 | 57 | 970 | 1654 | 230 |
| Nov 20 | v0.7.0-alpha.1 | `41dffd3620` | 683 | 479 | 204 | 26 | 25 | 9 | 18.6× | 12.6× | 1421 | 74 | 1554 | 1852 | 295 |
| Nov 21 | v0.7.0-alpha.2 | `4998521d28` | 683 | 479 | 204 | 26 | 25 | 9 | 18.8× | 12.7× | 1421 | 74 | 1554 | 1852 | 295 |
| Nov 23 | v0.7.0-alpha.3 | `e124b71e1e` | 686 | 479 | 207 | 27 | 25 | 9 | 18.8× | 12.7× | 1425 | 74 | 1556 | 1808 | 329 |
| Nov 23 | v0.7.0-rc.1 | `c0f7d7f675` | 686 | 479 | 207 | 27 | 25 | 9 | 18.7× | 12.7× | 1425 | 74 | 1556 | 1808 | 329 |
| Nov 23 | v0.7.0-rc.2 | `a130cf51cb` | 686 | 479 | 207 | 27 | 25 | 9 | 18.7× | 12.6× | 1425 | 74 | 1556 | 1808 | 329 |
| Nov 23 | — | `162529290b` | 686 | 479 | 207 | 27 | 25 | 9 | 18.7× | 12.7× | 1425 | 74 | 1556 | 1808 | 329 |
| Nov 25 | — | `4f936ff6b0` | 686 | 479 | 207 | 27 | 25 | 9 | 18.6× | 12.6× | 1425 | 74 | 1556 | 1808 | 329 |
| Nov 25 | v0.7.0 | `4799a9bc58` | 687 | 479 | 208 | 26 | 25 | 9 | 18.6× | 12.6× | 1425 | 74 | 1556 | 1808 | 329 |
| Nov 30 | v0.8.0-alpha.1 | `32673244dd` | 687 | 479 | 208 | 26 | 25 | 9 | 18.7× | 12.5× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 1 | — | `1d133f47ba` | 687 | 479 | 208 | 26 | 25 | 9 | 18.7× | 12.7× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 2 | v0.8.0-alpha.2 | `5ba8ab86ce` | 688 | 479 | 209 | 26 | 25 | 9 | 18.7× | 12.6× | 1425 | 74 | 1555 | 1808 | 329 |
| Dec 2 | — | `eba8fa9471` | 687 | 479 | 208 | 26 | 25 | 9 | 18.7× | 12.8× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 3 | v0.8.0-alpha.3 | `4e26fac55a` | 688 | 479 | 209 | 26 | 25 | 9 | 18.8× | 12.8× | 1425 | 74 | 1555 | 1808 | 329 |
| Dec 6 | v0.8.0-rc.1 | `a9c71d60c7` | 687 | 479 | 208 | 26 | 25 | 9 | 18.8× | 12.8× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 7 | v0.8.0-rc.2 | `5f2e23ad51` | 687 | 479 | 208 | 26 | 25 | 9 | 18.7× | 12.8× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 7 | v0.8.0 | `1d98076f8e` | 687 | 479 | 208 | 26 | 25 | 9 | 18.8× | 12.7× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 7 | v0.9.0-alpha.1 | `61e48f74b4` | 687 | 479 | 208 | 26 | 25 | 9 | 18.8× | 12.8× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 7 | — | `554f1d0faf` | 687 | 479 | 208 | 26 | 25 | 9 | 18.7× | 12.8× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 8 | v0.9.0-alpha.2 | `304452bd47` | 687 | 479 | 208 | 26 | 25 | 9 | 18.7× | 12.9× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 8 | v0.9.0-alpha.3 | `26e7f9c641` | 687 | 479 | 208 | 26 | 25 | 9 | 18.8× | 12.9× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 8 | v0.9.0-rc.1 | `c0d958fa22` | 687 | 479 | 208 | 26 | 25 | 9 | 18.7× | 12.9× | 1425 | 74 | 1556 | 1808 | 329 |
| Dec 8 | v0.9.0-rc.2 | `323ec3f117` | 689 | 481 | 208 | 26 | 25 | 9 | 18.8× | 12.8× | 1422 | 74 | 1556 | 1808 | 330 |
| Dec 8 | v0.9.0 | `de3ed9ca06` | 689 | 481 | 208 | 26 | 25 | 9 | 18.8× | 12.8× | 1422 | 74 | 1556 | 1808 | 330 |
| Dec 8 | — | `fc8db41f8f` | 689 | 481 | 208 | 26 | 25 | 9 | 18.7× | 12.9× | 1422 | 74 | 1556 | 1808 | 330 |
| Dec 9 | v0.10.0-alpha.1 | `3fc359109a` | 689 | 481 | 208 | 26 | 25 | 9 | 18.7× | 12.7× | 1422 | 74 | 1556 | 1808 | 330 |
| Dec 9 | v0.10.0-alpha.2 | `2abee26be8` | 689 | 481 | 208 | 26 | 25 | 9 | 18.7× | 12.7× | 1422 | 74 | 1556 | 1808 | 330 |
| Dec 9 | v0.10.0-alpha.3 | `670cb4f2ac` | 690 | 481 | 209 | 26 | 25 | 9 | 18.8× | 12.7× | 1422 | 74 | 1555 | 1808 | 330 |
| Dec 9 | v0.10.0-rc.1 | `5a335f68b2` | 689 | 481 | 208 | 26 | 25 | 9 | 18.7× | 12.8× | 1422 | 74 | 1556 | 1808 | 330 |
| Dec 9 | v0.10.0-rc.2 | `434638491c` | 689 | 481 | 208 | 26 | 25 | 9 | 18.7× | 12.6× | 1422 | 74 | 1556 | 1808 | 330 |
| Dec 9 | v0.10.0 | `858926c6cf` | 689 | 481 | 208 | 26 | 25 | 9 | 18.7× | 12.6× | 1422 | 74 | 1556 | 1808 | 330 |
| Dec 10 | v0.11.0-alpha.1 | `48bb1b267f` | 690 | 481 | 209 | 26 | 25 | 9 | 18.8× | 12.6× | 1422 | 74 | 1555 | 1808 | 330 |
| Dec 10 | v0.11.0-alpha.2 | `f71657cf1a` | 689 | 481 | 208 | 26 | 25 | 9 | 18.8× | 12.7× | 1422 | 74 | 1609 | 1755 | 330 |
| Dec 10 | v0.11.0-alpha.3 | `d3ee86c901` | 689 | 481 | 208 | 26 | 25 | 9 | 18.7× | 12.7× | 1422 | 74 | 1610 | 1754 | 330 |
| Dec 10 | v0.11.0-rc.1 | `35a456d5b0` | 689 | 481 | 208 | 26 | 25 | 9 | 18.6× | 12.6× | 1422 | 74 | 1610 | 1754 | 330 |
| Dec 11 | v0.11.0-rc.2 | `2ebef31218` | 689 | 481 | 208 | 26 | 25 | 9 | 18.7× | 12.7× | 1422 | 74 | 1610 | 1754 | 330 |
| Dec 11 | — | `5284e15bc8` | 689 | 481 | 208 | 26 | 25 | 9 | 18.8× | 12.6× | 1422 | 74 | 1610 | 1754 | 330 |
| Dec 12 | v0.11.0 | `6a1ba2fda1` | 689 | 481 | 208 | 26 | 25 | 9 | 18.7× | 12.6× | 1422 | 74 | 1610 | 1754 | 330 |
| Dec 12 | v0.12.0-alpha.1 | `f96efe15f6` | 690 | 481 | 209 | 26 | 25 | 9 | 18.7× | 12.5× | 1422 | 74 | 1609 | 1754 | 330 |
