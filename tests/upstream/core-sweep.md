# Core CPython case expansion

These standalone differential programs adapt selected CPython 3.13.16 test
methods at commit `cbc944f4bc59639a444dd971c737788ba2283a91`. They exercise
supported native APIs, including dynamic `Any` storage. They are not a run of the full
CPython test suite, and passing them does not imply support for an entire module.
The upstream PSF license is [CPYTHON-LICENSE.txt](CPYTHON-LICENSE.txt).

| Program | Upstream source and methods | Scope and adaptations |
|---|---|---|
| [upstream_json_decode_core.py](../programs/upstream/upstream_json_decode_core.py) | `Lib/test/test_json/test_decode.py`: `test_nonascii_digits_rejected`, `test_constant_invalid_case`, `test_empty_objects`, `test_decoder_optimizations`, `test_keys_reuse`, `test_extra_data`, `test_invalid_escape`, `test_string_with_utf8_bom` | Preserve data and assertions for `loads(str)`, including repeated-key identity. Replace unittest with assertions. Use a literal BOM instead of a codec construction; exclude the file-API and decoder-internal `memo` checks. Also compare error source and character coordinates. |
| [upstream_json_encode_dynamic.py](../programs/upstream/upstream_json_encode_dynamic.py) | `Lib/test/test_json/test_dump.py`: `test_encode_truefalse`, `test_encode_mutated` | Preserve mixed bool/int/float-key outputs and a callback shrinking its input list. An ordinary user object replaces `object()` and the callback moves to module scope. Add callback-count and surviving-length assertions. |
| [upstream_json_recursion_dynamic.py](../programs/upstream/upstream_json_recursion_dynamic.py) | `Lib/test/test_json/test_recursion.py`: `test_listrecursion`, `test_dictrecursion` | Preserve direct/indirect cycles and repeated aliases with explicit `Any` annotations. Also encode the repeated-dict-alias parent; upstream only encodes the child in that final check. |
| [upstream_dict_dynamic_values.py](../programs/upstream/upstream_dict_dynamic_values.py) | `Lib/test/test_dict.py`: fragments of `test_setdefault`, `test_pop`, `test_repr`, and `test_hash_collision_remove_add` | Restore heterogeneous defaults/values, recursive repr, and the original identity-based `CustomHash` keys with 64 distinct hashes plus a collision. Use explicit storage annotations, omit unused nondeterministic repr, and pass the default `None` explicitly to `setdefault`; its omitted-default form remains unsupported ([#774](https://github.com/den-run-ai/pystachy/issues/774)). Error-arity and callback-exception parts are not included. |
| [upstream_deque_dynamic.py](../programs/upstream/upstream_deque_dynamic.py) | `Lib/test/test_deque.py`: comparison fragments of `test_count`, full-deque insertion from `test_insert_bug_26194`, `test_copy_method` | Explicit `deque[Any]` and `list[Any]` preserve heterogeneous values. User comparisons must run and propagate exceptions; mutation must be detected. Spell `list('ABC')` as `['A', 'B', 'C']` because a typed `list[str]` does not implicitly become `list[Any]`. Add shallow-alias assertions. |
| [upstream_difflib_context.py](../programs/upstream/upstream_difflib_context.py) | `Lib/test/test_difflib.py`: context-diff halves of `TestOutputFormat.test_tab_delimiter` and `test_no_trailing_tab_on_empty_filedate`, plus full `test_range_format_context` | Preserve context-diff expected strings; replace unittest scaffolding with assertions. Add 11 bounded public-API boundary scenarios. Unified-diff halves already have coverage elsewhere. |
| [upstream_shlex_punctuation.py](../programs/upstream/upstream_shlex_punctuation.py) | `Lib/test/test_shlex.py`: `testSyntaxSplitAmpersandAndPipe`, `testSyntaxSplitSemicolon`, `testSyntaxSplitRedirect`, `testSyntaxSplitParen`, `testSyntaxSplitCustom`, `testTokenTypes`, `testPunctuationInWordChars`, `testPunctuationWithWhitespaceSplit`, `testPunctuationWithPosix`, `testEmptyStringHandling`, `testUnicodeHandling`, `testQuote`, `testJoin`, `testLinenoAfterNewLine`, `testLinenoAfterComment`, `testPushToken`, `testPushTokenLifo`, `testPushSourceString`, `testPushSourceStream`, `testErrorLeaderTracksPosition`, `testErrorLeaderOverrides`, `testNoClosingQuotation`, `testNoEscapedCharacter` | Every input and assertion is kept; `subTest` becomes a loop. `testTokenTypes` adds `t is None` to its EOF test because comparing with `s.eof` does not narrow `get_token()`'s `str \| None`; non-POSIX shlex returns `''` at EOF, so behaviour is unchanged. `unittest.mock` debug-output, file/sourcehook and read-only-property methods are excluded. |
| [upstream_posixpath_strings.py](../programs/upstream/upstream_posixpath_strings.py) | `Lib/test/test_posixpath.py`: str halves of `test_join`, `test_split`, `test_splitext` (`splitextTest`), `test_splitroot`, `test_isabs`, `test_basename`, `test_dirname`, and `test_normpath` with all 50 `NORMPATH_CASES` | Every str input and assertion is kept. Bytes halves are excluded because `lib/posixpath` supports str paths; file-system, `realpath`, `expanduser`, `relpath` and `commonpath` methods are excluded. |

All inputs stay small: no interpreter recursion-limit manipulation, large-memory
fixtures, networking, subprocess services or optional extension dependencies.
Full `unittest`/`test.support`, CPython C-API/refcount/GC internals, runtime class
mutation, builtin subclasses and unsupported codec APIs remain outside these
adaptations. JSON decoding hooks, bytes/file inputs, encoder subclasses, indentation,
arbitrary-precision integers and 100,000-level nesting are not validated here.
`copy.deepcopy` is not implemented by the copy-method tests.

The historical exclusions in older `upstream_*.py` headers describe those files'
adaptations. This expansion supplements them; it does not silently broaden the
scope of their original upstream-method counts.

## Source identities

These are SHA-256 hashes of the complete unmodified files fetched from the pinned
commit, independently checked against GitHub's Git blob IDs before selecting
methods. The adaptations above do not execute the upstream unittest scaffolding.

| Source under `Lib/test/` | SHA-256 |
|---|---|
| `test_json/test_decode.py` | `4e6a52a0dd3bb1e44cfd8cfd09ac273930d178639e03e0e649483d3b1e41f8cf` |
| `test_json/test_dump.py` | `e5eaeec50d6127c4c5c2fe1dfecc17f72e82034612c84d9d72bfbde1c241f758` |
| `test_json/test_recursion.py` | `2c57611f84f30f50b96aff177e656e163316aba838994d2f36b82698752442a2` |
| `test_dict.py` | `ab8c3107f3390867750c19a3024c0284c34c62fb6f2297024627b1c66b48d406` |
| `test_deque.py` | `15578b602865dfa5c80baa64006d64c5875765aab457d5b4bedd73a5e8436d73` |
| `test_difflib.py` | `dc6b140c8dd31e6971888070ea5175a0ab72ecadbdc96956071ceb062f34e636` |
| `test_shlex.py` | `943ddf74ffa1da625169221d17e84f386314016da36bc3696ebcdb9ca88b039d` |
| `test_posixpath.py` | `34ada45f0e4f0e2b8326404b7e7dbf1416a079081f6e0a1f90ab9d691e9a8be8` |

## Reproduction

Use the repository's pinned Python to record expectations, then the normal
native differential harness. The `upstream_json_*` selector currently names
these three JSON cases; the other selectors name the dictionary, deque, context-diff, shlex and posixpath cases.

```sh
PYTHON=python3.13 tests/record.sh upstream_json_decode_core upstream_json_encode_dynamic upstream_json_recursion_dynamic upstream_dict_dynamic_values upstream_deque_dynamic upstream_difflib_context upstream_shlex_punctuation upstream_posixpath_strings
PYSTACHY_JOBS=2 tests/run.sh ./pystachy 'jit aot' tests/programs/upstream/upstream_json_*.py tests/programs/upstream/upstream_dict_dynamic_values.py tests/programs/upstream/upstream_deque_dynamic.py tests/programs/upstream/upstream_difflib_context.py tests/programs/upstream/upstream_shlex_punctuation.py tests/programs/upstream/upstream_posixpath_strings.py
PYSTACHY_GC_STRESS_PROGRAM=1 PYSTACHY_JOBS=2 tests/run.sh ./pystachy 'jit aot' tests/programs/upstream/upstream_json_*.py tests/programs/upstream/upstream_dict_dynamic_values.py tests/programs/upstream/upstream_deque_dynamic.py tests/programs/upstream/upstream_difflib_context.py tests/programs/upstream/upstream_shlex_punctuation.py tests/programs/upstream/upstream_posixpath_strings.py
```

The normal corpus discovery includes these programs in hosted/native, JIT/AOT,
GC-stressed, unoptimized and sanitizer verification configurations. Recorded
stdout is derived only from CPython, including the final exit status.

## Mechanical method extraction (2026-11-02)

[`tools/cpython_test_methods.py`](../../tools/cpython_test_methods.py) turns the unittest
methods of a CPython test file into standalone programs by fixed rules, with no per-test
editing: unittest/test.support imports and their users are dropped; a pure-Python
`import_fresh_module` result becomes a plain import (C-accelerator variants and their test
classes are dropped) and `self.module` is inlined; `setUp()` becomes `__init__()`; assertion
methods become `assert` statements of the same condition, `assertRaises`/`assertRaisesRegex`
become try/except/else (the regex is still checked), `subTest` keeps its body; skip,
`cpython_only` and `requires_*` tests are left out. Each program keeps only the definitions and
the one test it needs; a program whose tests use `random` seeds it with 0 before each test, so
every run draws the same inputs. A method that needs another unittest feature raises
`NotImplementedError`, so it cannot pass by accident. The tool's docstring has the complete
rules, and `tools/test_cpython_test_methods.py` (run by Lint) checks them, including negative
controls for false assertions and exceptions that are not raised.

### Triage

On main `8563b854`, 144 CPython 3.13.16 test files for builtins, the language and the
modules Pystachy ships or that the core scope names were triaged with
`tools/cpython_test_methods.py triage` (CPython 3.13.16, the native compiler's JIT); 140 of
them hold extractable methods:

| Result | Methods |
|---|---:|
| Extracted | 10,329 |
| Fail on CPython after extraction (unittest/test.support features beyond the rules): not counted | 4,314 |
| Compile and match CPython | 374 |
| Match once the program opts in to promoting ints | 7 |
| Rejected at compile time | 5,617 |
| Compile but differ | 17 |

That is **381 of 6,015 (6.3%)** methods passing with no hand edit. All 17 differences are
documented deviations, not new wrong results: 13 raise `OverflowError` past 64 bits in
modules without promoting ints (`lib/random`'s too), one asks for the unsupported `utf-16`
codec, two use bytes patterns and one compares `repr(re.I)`, as `re`'s flags are ints
([lib/compatibility.md](../../lib/compatibility.md)). Seeding `random` makes one test fail
under CPython itself: `TestPStdev.test_compare_to_variance` compares two float results on
random data exactly, and they differ for seed 0, so it counts as not runnable.

Missing modules account for 2,884 of the rejections, led by `enum` (1,016 methods, nearly
all of `test_enum`), `configparser`, `decimal`, `pickle` (25 files), `copy` (16 files), `gc`,
`_pyio`, `locale`, `pprint`, `threading`, `calendar`, `inspect` and `array`. The most frequent
other rejections are a class defined inside a function (296 methods in 49 files), fields
whose type is not inferred, often because a test class stores a class it calls
(`self.s = self.thetype(...)`), `match` (`test_patma`), base classes other than an ordinary
class (builtin subclasses, 176), modules used as values (62), inheritance from generic class
templates (63), statements other than definitions in a class body (126), empty containers
whose type is not inferred (83), `str.format()` of a computed format string (49) and
multiple inheritance (40).

### Post-stdlib and checked argparse refresh

The same 144 files yielded the same 10,329 method IDs and 6,015 successful
CPython runs. The comparison uses the historical extractor at Git blob
`852df469` on Linux x86-64, CPython 3.13.16 and LLVM 18.1.3.

| Outcome | Historical `8563b854` | [Checked argparse tree](https://github.com/den-run-ai/pystachy/commit/c9272884e8fe3c3afff1c18c7437223935284666) |
|---|---:|---:|
| CPython qualification failed | 4,314 | 4,314 |
| JIT matched in checked-integer mode | 374 | 392 |
| Matched on promoting-integer retry | 7 | 6 |
| Compile rejection, including unsuccessful retries | 5,617 | 5,600 |
| Compiled but differed | 17 | 17 |

Eighteen previously rejected methods matched: 12 from `test_copy`, five
threading context managers from `test_contextlib`, and `test_copyreg.test_bool`.
The same 17 methods still differed. A stricter audit of the 398 current matches
retained **396**, with equal stdout, stderr and exit status and a reached
completion marker. Two `RoundTestCase` methods carried a class-level
`requires_IEEE_754` decorator excluded by that audit.

The raw change from 381 to 398 includes one unstable historical pass.
`MersenneTwister_TestBasicOps.test_randrange_bug_1590891` uses its own
`random.Random()` instance. The extractor seeds only the module singleton.
Repeating the same range and assertions with `random.Random(seed)` for
seeds 0–31 passed all 32 on CPython. The pre-stdlib and refreshed compilers
both passed seeds 10, 19 and 29 and raised checked-library `OverflowError`
on the other draws. Excluding this method gives **380 → 398 of 6,014** with
the historical qualification rules.

All 20 qualified `test_argparse` methods still rejected on the updated parser.
Nineteen require inferring a stored parser field and one requires a dynamic
class attribute. All 1,038 eligible `test_enum` methods still rejected. The
original sample omitted `test_glob`, `test_shutil`, `test_logging` and
`test_threading`. These counts describe standalone extracted methods.

### Repeat the 144-file census

The [source manifest](core-methods.sha256) fixes the selection, including four files
with no extracted methods. Use an unmodified CPython checkout at
`cbc944f4bc59639a444dd971c737788ba2283a91` and a built Pystachy checkout.
From the Pystachy root, run the following in Bash with `CPYTHON_SRC` set to the
absolute path of the CPython checkout:

```sh
manifest="$PWD/tests/upstream/core-methods.sha256"
(cd "$CPYTHON_SRC" && sha256sum -c "$manifest") || exit 1
mapfile -t inputs < <(cut -d ' ' -f3- "$manifest")
python3.13 tools/cpython_test_methods.py triage -j 2 build/core-methods.json \
    build/core-methods "${inputs[@]/#/$CPYTHON_SRC/}"
```

The JSON has one record per extracted method. Compare by the relative upstream
file and class/method name. Keep CPython qualification failures, JIT rejections,
runtime differences and promoting-integer matches separate. Promote selected
methods to the recorded corpus for AOT and GC verification.

For a release comparison, run the same extractor under the same reference interpreter for
both compiler builds. Keep each compiler's shipped library with its own binary. The
historical 5,905-method selection used the extractor at `b2182a4f`, the source manifest
above, and **CPython 3.13.18** to qualify the generated programs. The
[qualification file](https://github.com/den-run-ai/pystachy/blob/4ad35048a1fb0fb228067e06bf4135025fa81155/research/speed-vs-surface-2026-11-12/raw/qualified.json)
identifies the methods separately from their runtime outputs. Its SHA-256 is
`4181efaf26a347ef08cf677e154a3c130e48316710e706b0af7420c061c94f62`.

```sh
python3 tools/compare_cpython_methods.py build/baseline-triage.json build/candidate-triage.json \
    --qualification qualified.json >build/method-changes.json
```

The comparison reports matches, promoting-integer matches, rejects, differences and
timeouts. It names each method that started or stopped matching. `newly_differing`
also names methods that now run differently, including those previously rejected or
timed out. `no_longer_differing` names methods that left that status; its `after`
value distinguishes a match from a rejection or timeout, which is not a fix. Both
lists retain each method's `before` and `after` outcomes. A newly observed difference
needs triage against documented deviations; it does not by itself establish a new
compiler bug. Both reports must qualify every method selected by the file. Without
`--qualification`, the two reports must qualify exactly the same method identities.

### Gate a release on the baseline

[core-baseline.txt](core-baseline.txt) names the methods of the 5,905-method selection that the
last stable release passed (`PASS`, a match or a promoting-integer match) and those it ran with
a different result (`DIFFERS`). Gate a candidate's census report on it:

```sh
python3 tools/compare_cpython_methods.py --baseline tests/upstream/core-baseline.txt \
    build/candidate-triage.json --qualification qualified.json >build/method-gate.json
```

Exit status 3 means `no_longer_matching` or `newly_differing` is not empty. A rejection,
timeout or difference in place of a `PASS` method is a regression until shown otherwise.
`newly_matching` and `no_longer_differing` list what the baseline can gain. After a stable
release, write the baseline from that release's census, with comment lines naming the
release, its commit, the interpreter and the qualification file:

```sh
python3 tools/compare_cpython_methods.py --write-baseline tests/upstream/core-baseline.txt \
    build/stable-triage.json --qualification qualified.json --header "..."
```

Review the diff of the baseline like code: every removed `PASS` line needs a reason.
Name a method whose outcome varies between runs of one compiler with `--unstable FILE TEST`.
It gets an `UNSTABLE` line, and the gate reports its outcome under `unstable` without failing.
The baseline's only such method is the unseeded
`MersenneTwister_TestBasicOps.test_randrange_bug_1590891`; add another only with runs that
show it varying.

The [v0.15.1 baseline](core-baseline.txt) holds 956 `PASS`, 35 `DIFFERS` and one `UNSTABLE`
method. Its gate passes the census reports of v0.15.1 and of its release branch's head before
the merge, and fails v0.15.0's (exit status 3), which lacks the 38 gains. The
[v0.15.0 baseline](https://github.com/den-run-ai/pystachy/blob/v0.15.1/tests/upstream/core-baseline.txt)
held 918 `PASS` methods; its gate passed v0.15.1 with [no method lost](#v0150-to-v0151).

### v0.6.0-alpha.2 to v0.7.0-alpha.1

The checksum-verified Linux x86_64 release binaries at `e2b97bb4` and `41dffd36`
used LLVM 18.1.3. The pinned extractor reproduced all 9,855 identities. All 5,905
previously qualified programs still passed the CPython 3.13.18 oracle.

| JIT outcome on the same 5,905 methods | v0.6.0-alpha.2 | v0.7.0-alpha.1 |
| --- | ---: | ---: |
| Matching, including promoting integers | 641 | 683 |
| Matching only with promoting integers | 7 | 7 |
| Compile rejection | 5,240 | 5,196 |
| Runtime difference | 24 | 26 |
| Timeout | 0 | 0 |

All 641 previous matches still matched. The 42 gains comprised 22 language and
built-in methods and 20 library methods. Two previously rejected programs,
`TestPatma.test_patma_198` and `TestPatma.test_patma_199`, compiled and then
raised when their nested function fell through where CPython returned `None`.
The most frequent first rejection in alpha.1 involved inferring the type of
the class attribute `values` (513 methods).

### Replay the 26 runtime differences on v0.7.0-alpha.2

All 26 methods that ran differently from CPython in v0.7.0-alpha.1 still ran
and differed in v0.7.0-alpha.2. The [method list](core-differences-v0.7.0-alpha.1.txt)
fixes the selection. Both checksum-verified Linux x86-64 release binaries ran each
extracted method in JIT mode with LLVM 19.1.7. CPython 3.13.18 completed all 26
from the pinned 3.13.16 sources and extractor described above. Each compiler's
exit status and reported difference agreed. This replay covered the previous
differences only.

| Methods | First difference on both releases |
|---:|---|
| 10 in `test_patma` | A nested function falls through and raises `RuntimeError` where CPython returns `None`. |
| 12 in `test_bytes`, `test_int`, `test_pow`, `test_random` and `test_range` | A value exceeds 64 bits. Retrying with promoting integers still differs or rejects. |
| 1 in `test_bytes` | `bytes(text, 'utf-16')` raises `LookupError`. |
| 3 in `test_re` | Two reject a bytes pattern at run time. One fails an assertion on the representation of regex flags. |

Set `compiler` to an absolute native compiler path and `CPYTHON_SRC` to the
pinned CPython checkout. Run from Pystachy's repository using CPython 3.13.18:

```sh
repo=$PWD
out=$(mktemp -d)
(cd "$CPYTHON_SRC" && sha256sum -c "$repo/tests/upstream/core-methods.sha256" &&
  python3.13 "$repo/tools/cpython_test_methods.py" triage --compiler "$compiler" \
  --selection "$repo/tests/upstream/core-differences-v0.7.0-alpha.1.txt" \
  "$out/triage.json" "$out/methods")
```

### v0.6.1 to v0.7.0-rc.2

The checksum-verified Linux x86-64 release binaries at `37512410` (v0.6.1) and
`a130cf51` (v0.7.0-rc.2), each with its shipped library, ran in JIT mode with
LLVM 18.1.3. The pinned extractor at `b2182a4f` reproduced all 9,855 identities
from the checked sources. Under CPython 3.13.18, the same 5,905 methods qualified
for both, as the qualification file above selects.

| JIT outcome on the same 5,905 methods | v0.6.1 | v0.7.0-rc.2 |
| --- | ---: | ---: |
| Matching, including promoting integers | 655 | 686 |
| Matching only with promoting integers | 7 | 7 |
| Compile rejection | 5,226 | 5,192 |
| Runtime difference | 24 | 27 |
| Timeout | 0 | 0 |

All 655 previous matches still matched, and every previous runtime difference
still differed. The 31 gains comprise 10 language and built-in methods and 21 library methods:

- `test_bool`: `BoolTest.test_bool_called_at_least_once`
- `test_copy`: `TestCopy.test_copy_inst_vanilla`, `test_deepcopy_deepcopy`,
  `test_deepcopy_inst_deepcopy`, `test_deepcopy_inst_vanilla`
- `test_dataclasses`: `TestEq.test_eq_field_by_field`, `test_eq_nan_field`, `test_eq_type_check`
- `test_deque`: `TestSubclass.test_basics`, `test_strange_subclass`
- `test_enum`: `TestHelpers.test_dunder`, `test_is_private`, `test_iter_bits_lsb`,
  `test_sunder`; `TestInternals.test_dunder`, `test_is_private`, `test_sunder`
- `test_functools`: `TestTotalOrdering.test_total_ordering_ge`, `_gt`, `_le`, `_lt`
- `test_list`: `ListTest.test_list_index_modifing_operand`
- `test_named_expressions`: `NamedExpressionScopeTest.test_named_expression_scope_mangled_names`
- `test_patma`: `TestPatma.test_patma_111`, `test_patma_232`
- `test_raise`: `TestCause.test_erroneous_cause`, `TestRaise.test_erroneous_exception`
- `test_string`: `ModuleTest.test_override_convert_field`
- `test_type_params`: `TypeParamsAccessTest.test_super`
- `test_with`: `ExitSwallowsExceptionTestCase.testExitFalseDoesntSwallowException`,
  `testExitTrueSwallowsException`

Three previously rejected methods now compile and differ. `TestPatma.test_patma_198`
and `test_patma_199` raise `RuntimeError` where their nested function falls through,
as in alpha.1 ([#1689](https://github.com/den-run-ai/pystachy/pull/1689)).
`TestCounter.test_copy_subclass` fails an assertion because `copy()` of a `Counter`
subclass returns a `Counter`, a silent wrong result since alpha.3
([#1741](https://github.com/den-run-ai/pystachy/issues/1741)).

### v0.7.0 to v0.8.0-rc.1

The checksum-verified Linux x86-64 release binaries at `4799a9bc` (v0.7.0) and
`a9c71d60` (v0.8.0-rc.1), each with its shipped library, ran in JIT mode with
LLVM 18.1.3. The extractor at `a9c71d60` ran only the 5,905 methods of the
qualification file, through `--selection`, and reproduced every one of them; it
did not extract the other 3,950. All 5,905 still passed CPython 3.13.18.

| JIT outcome on the same 5,905 methods | v0.7.0 | v0.8.0-rc.1 |
| --- | ---: | ---: |
| Matching, including promoting integers | 687 | 688 |
| Matching only with promoting integers | 7 | 8 |
| Compile rejection | 5,192 | 5,191 |
| Runtime difference | 26 | 26 |
| Timeout | 0 | 0 |

No method stopped matching or started to differ, and the 26 runtime differences
are those of the [v0.7.0-alpha.1 list](core-differences-v0.7.0-alpha.1.txt). The
one gain, `MersenneTwister_TestBasicOps.test_randrange_bug_1590891`, is the
unseeded method described above. Its promoting-integer retry matched in 3 of 12
runs on v0.7.0 and 2 of 12 on rc.1, so it is not a change. Without it, both
releases match 687 of 5,904 methods.

### v0.8.0 to v0.9.0-rc.2

The checksum-verified Linux x86-64 release binaries at `1d98076f` (v0.8.0) and
`323ec3f1` (v0.9.0-rc.2), each with its shipped library, ran in JIT mode with
LLVM 18.1.3. The extractor at `323ec3f1` ran only the 5,905 methods of the
qualification file, through `--selection`, and reproduced every one of them. All
5,905 still passed CPython 3.13.18.

| JIT outcome on the same 5,905 methods | v0.8.0 | v0.9.0-rc.2 |
| --- | ---: | ---: |
| Matching, including promoting integers | 687 | 689 |
| Matching only with promoting integers | 7 | 7 |
| Compile rejection | 5,192 | 5,190 |
| Runtime difference | 26 | 26 |
| Timeout | 0 | 0 |

No method stopped matching or started to differ, and the 26 runtime differences
are those of the [v0.7.0-alpha.1 list](core-differences-v0.7.0-alpha.1.txt). The
two gains are `issubclass()` tests that failed to compile before
[#1968](https://github.com/den-run-ai/pystachy/pull/1968) and
[#1971](https://github.com/den-run-ai/pystachy/pull/1971):
`BoolTest.test_issubclass` in `test_bool.py` and
`ExceptionClassTests.test_builtins_new_style` in `test_baseexception.py`. The
unseeded `MersenneTwister_TestBasicOps.test_randrange_bug_1590891` was rejected in
both runs, and its promoting-integer retry differed in both.

### v0.9.0 to v0.10.0-rc.2

The checksum-verified Linux x86-64 release binaries at `de3ed9ca` (v0.9.0) and
`43463849` (v0.10.0-rc.2), each with its shipped library, ran in JIT mode with
LLVM 18.1.3. The extractor, unchanged from `0ba0e96a` to `43463849`, ran only the
5,905 methods of the qualification file, through `--selection`, and reproduced every
one of them. All 5,905 still passed CPython 3.13.18.

| JIT outcome on the same 5,905 methods | v0.9.0 | v0.10.0-rc.2 |
| --- | ---: | ---: |
| Matching, including promoting integers | 689 | 689 |
| Matching only with promoting integers | 7 | 7 |
| Compile rejection | 5,190 | 5,190 |
| Runtime difference | 26 | 26 |
| Timeout | 0 | 0 |

No method changed outcome, and the 26 runtime differences are those of the
[v0.7.0-alpha.1 list](core-differences-v0.7.0-alpha.1.txt). The unseeded
`MersenneTwister_TestBasicOps.test_randrange_bug_1590891` was rejected in both runs,
and its promoting-integer retry differed in both.

### v0.10.0 to v0.11.0-rc.1

The checksum-verified Linux x86-64 release binaries at `858926c6` (v0.10.0) and
`35a456d5` (v0.11.0-rc.1), each with its shipped library, ran in JIT mode with
LLVM 18.1.3. The extractor, unchanged from `0ba0e96a` to `35a456d5`, ran only the
5,905 methods of the qualification file, through `--selection`, and reproduced every
one of them. All 5,905 still passed CPython 3.13.18.

| JIT outcome on the same 5,905 methods | v0.10.0 | v0.11.0-rc.1 |
| --- | ---: | ---: |
| Matching, including promoting integers | 690 | 689 |
| Matching only with promoting integers | 8 | 7 |
| Compile rejection | 5,189 | 5,190 |
| Runtime difference | 26 | 26 |
| Timeout | 0 | 0 |

No method started to differ, and the 26 runtime differences are those of the
[v0.7.0-alpha.1 list](core-differences-v0.7.0-alpha.1.txt). The one change is the
unseeded `MersenneTwister_TestBasicOps.test_randrange_bug_1590891`: rejected in both
runs, its promoting-integer retry matched on v0.10.0 and differed on rc.1. In eight
more runs of that method on each binary, the retry matched once on rc.1 and never on
v0.10.0, so it is not a change. Without it, both releases match 682 of 5,904 methods
directly and 7 more with promoting integers.

### v0.11.0 to v0.12.0

The checksum-verified Linux x86-64 release binaries at `6a1ba2fd` (v0.11.0) and
`537f0765` (v0.12.0), each with its shipped library, ran in JIT mode with LLVM 18.1.3.
The extractor ran only the 5,905 methods of the qualification file, through
`--selection`, and reproduced every one of them. All 5,905 still passed CPython 3.13.18.

| JIT outcome on the same 5,905 methods | v0.11.0 | v0.12.0 |
| --- | ---: | ---: |
| Matching, including promoting integers | 689 | 702 |
| Matching only with promoting integers | 7 | 8 |
| Compile rejection | 5,190 | 5,177 |
| Runtime difference | 26 | 26 |
| Timeout | 0 | 0 |

No method stopped matching or started to differ, and the 26 runtime differences are
those of the [v0.7.0-alpha.1 list](core-differences-v0.7.0-alpha.1.txt). Twelve gains
in `test_patma` (`test_patma_023`, `025` to `028`, `034`, `035`, `136` to `138`, `245`
and `250`) were rejected as mapping patterns before
[#2076](https://github.com/den-run-ai/pystachy/pull/2076). The thirteenth is the
unseeded `MersenneTwister_TestBasicOps.test_randrange_bug_1590891`, whose
promoting-integer retry matched on v0.12.0. The v0.12.0-rc.2 binary at `8965d0df`
gave the same outcomes except that method, which it rejected.

### v0.12.0 to v0.13.0

The checksum-verified Linux x86-64 release binaries at `537f0765` (v0.12.0) and
`d3f771c4` (v0.13.0), each with its shipped library, ran in JIT mode with LLVM 18.1.3
on the extractor, selection and qualification file of the v0.11.0 to v0.12.0 census.
Both reproduced all 5,905 methods, which still passed CPython 3.13.18.

| JIT outcome on the same 5,905 methods | v0.12.0 | v0.13.0 |
| --- | ---: | ---: |
| Matching, including promoting integers | 702 | 739 |
| Matching only with promoting integers | 8 | 7 |
| Compile rejection | 5,177 | 5,140 |
| Runtime difference | 26 | 26 |
| Timeout | 0 | 0 |

No method stopped matching or started to differ, and the 26 runtime differences are
unchanged. v0.12.0 rejected all 38 gains because it could not infer a field's type: 27 in
`test_shlex`, four in `test_set`'s `TestOnlySetsGenerator`, four in `test_with`'s
`ExceptionalTestCase`, two in `test_time` and one in `test_call`. Fields now take the type
of their first fill or store ([#2136](https://github.com/den-run-ai/pystachy/pull/2136),
[#2139](https://github.com/den-run-ai/pystachy/pull/2139)). The unseeded
`MersenneTwister_TestBasicOps.test_randrange_bug_1590891` matched with promoting integers
on v0.12.0 and differed on this run. A build of the release's sources at `85e2b673` gave
the same outcome for every method before the release.

### v0.13.0 to v0.14.0

The checksum-verified Linux x86-64 release binaries at `d3f771c4` (v0.13.0) and
`47db185c` (v0.14.0), each with its shipped library, ran in JIT mode with LLVM 18.1.3
on the extractor, selection and qualification file of the v0.12.0 to v0.13.0 census.
Both reproduced all 5,905 methods, which still passed CPython 3.13.18.

| JIT outcome on the same 5,905 methods | v0.13.0 | v0.14.0 |
| --- | ---: | ---: |
| Matching, including promoting integers | 739 | 742 |
| Matching only with promoting integers | 7 | 8 |
| Compile rejection | 5,140 | 5,138 |
| Runtime difference | 26 | 25 |
| Timeout | 0 | 0 |

No method stopped matching or started to differ. v0.13.0 rejected two of the three gains:
`TestCounter.test_conversions` in `test_collections` calls `dict()` on a `Counter`
([#2263](https://github.com/den-run-ai/pystachy/pull/2263)), and
`ApproxEqualExactTest.test_exactly_equal_absolute_decimals` in `test_statistics` passes a
`Decimal` to `math.isnan()` ([#2246](https://github.com/den-run-ai/pystachy/pull/2246)).
The third, `BytesTest.test_empty_sequence` in `test_bytes`, was one of the 26 runtime
differences: with promoting integers a subscript past 64 bits now raises CPython's
`IndexError` ([#2251](https://github.com/den-run-ai/pystachy/pull/2251)). The other 25
differences are unchanged. The unseeded
`MersenneTwister_TestBasicOps.test_randrange_bug_1590891` differed with promoting integers
in every run here. The release binaries of v0.14.0-rc.1 (`15e511db`) and v0.14.0-rc.2
(`6ec368fb`) gave v0.14.0's outcome for every method, and so did a build of rc.2's sources
before its release.

### v0.14.0 to v0.15.0

The checksum-verified Linux x86-64 release binaries at `47db185c` (v0.14.0) and
`639695b7` (v0.15.0), each with its shipped library, ran in JIT mode with LLVM 18.1.3
on the extractor, selection and qualification file of the v0.12.0 to v0.13.0 census.
Both reproduced all 5,905 methods, which still passed CPython 3.13.18.

| JIT outcome on the same 5,905 methods | v0.14.0 | v0.15.0 |
| --- | ---: | ---: |
| Matching, including promoting integers | 742 | 918 |
| Matching only with promoting integers | 8 | 9 |
| Compile rejection | 5,138 | 4,952 |
| Runtime difference | 25 | 35 |
| Timeout | 0 | 0 |

No method stopped matching, and no method that v0.14.0 ran is rejected. The 176 gains
follow the release's library and language work: `test_calendar` 34, `test_queue` 30,
`test_base64` 12, `test_string` 11, `test_textwrap` 11, `test_graphlib` 10,
`test_statistics` 10, `test_collections` 8, `test_configparser` 8, `test_csv` 8,
`test_binascii` 7, `test_reprlib` 7, `test_difflib` 4, `test_struct` 4, `test_shlex` 3,
`test_coroutines` 2, `test_with` 2, and one each in `test_heapq`, `test_math`,
`test_opcodes`, `test_random` and `test_weakref`. The one in `test_random`,
`MersenneTwister_TestBasicOps.test_randbelow_logic`, was a runtime difference and now
matches with promoting integers.

Eleven methods that v0.14.0 rejected now compile and run to a difference that v0.14.0
has too; a reduced program shows each on both release binaries:

| Methods | v0.14.0 rejected them for | First difference |
| --- | --- | --- |
| `MathTests.testFactorial` in `test_math`, `MersenneTwister_TestBasicOps.test_randbytes_getrandbits` in `test_random`, `StructTest.test_count_overflow` in `test_struct` | A function that calls itself before a return, `int.to_bytes()`, the `array` module | A value exceeds 64 bits and raises `OverflowError`. |
| `test_queue_join` of `PyQueueTest`, `PyLifoQueueTest` and `PyPriorityQueueTest` in `test_queue` | The `queue` module | `threading.Thread.start()` raises `NotImplementedError`: a program runs one thread. |
| `NestedWith.testNoExceptions` and `NestedWith.testEnterReturnsTuple` in `test_with` | A class template used as a value | An `__exit__` that returns `True` on one path and reaches its end on another raises `RuntimeError`. |
| `StructTest.test_nN_code` in `test_struct` | The `array` module | `struct.pack` passed as a value, with a format known only at run time, raises `NotImplementedError`. |
| `DictSetTest.test_abc_registry` in `test_dictviews` | `dict(a=1)` | `isinstance(d.keys(), collections.abc.KeysView)` is `False` ([#2294](https://github.com/den-run-ai/pystachy/issues/2294)). |
| `Test_Csv.test_reader_reentrant_iterator` in `test_csv` | `tempfile.TemporaryFile` | A reader re-entered from its own iterator returns a row where CPython raises `csv.Error` ([#2295](https://github.com/den-run-ai/pystachy/issues/2295)). |

The other 24 differences are unchanged. The unseeded
`MersenneTwister_TestBasicOps.test_randrange_bug_1590891` differed with promoting integers
in every run here. The release binaries of v0.15.0-alpha.3 (`36e2365e`) and v0.15.0-rc.1
(`7b0139d8`) gave v0.15.0's outcome for every method.

### v0.15.0 to v0.15.1

The checksum-verified Linux x86-64 release binaries at `639695b7` (v0.15.0) and
`3b26099d` (v0.15.1), each with its shipped library, ran in JIT mode with LLVM 18.1.3
on the extractor, selection and qualification file of the v0.12.0 to v0.13.0 census.
Both reproduced all 5,905 methods, which still passed CPython 3.13.18.

| JIT outcome on the same 5,905 methods | v0.15.0 | v0.15.1 |
| --- | ---: | ---: |
| Matching, including promoting integers | 918 | 956 |
| Matching only with promoting integers | 9 | 9 |
| Compile rejection | 4,952 | 4,914 |
| Runtime difference | 35 | 35 |
| Timeout | 0 | 0 |

No method stopped matching, and none newly runs to a difference. The 38 gains follow two
fixes. v0.15.0 rejected 37 methods in `test_csv` because a file had no `seek()` method;
text files now have `seek()` and `tell()`
([#2299](https://github.com/den-run-ai/pystachy/issues/2299)). `BoolTest.test_from_bytes`
in `test_bool` needed `bool.from_bytes()`
([#2300](https://github.com/den-run-ai/pystachy/issues/2300)). The 35 differences are
v0.15.0's. A local build of the release branch's head before the merge (`4a0d01f7`) gave
v0.15.1's outcome for every method.

### Delivered programs

The corpus takes the passing methods of the 20 files that no earlier adaptation covers, one
program per file (`tests/programs/upstream/upstream_NAME_extracted.py`), and a separate
promoting-int program where a file's passing tests need it. Files whose passing methods
overlap an existing hand adaptation (`test_named_expressions` 37, `test_fstring` 28,
`test_urlparse` 21, `test_textwrap` 19, `test_random` 18, `test_difflib` 16, `test_math` 16,
`test_float` 13, `test_fnmatch` 13, `test_scope` 12, `test_statistics` 11 and others) are not
added again; their passing methods are candidates for extending those adaptations.

| Program | Tests | Source under `Lib/test/` and SHA-256 |
|---|---:|---|
| `upstream_augassign_extracted` | 2 | `test_augassign.py` `fa336b354cb98b5e290f71d9565cc0c1fc26d603450c9b96a2ee2a927ff99ea6` |
| `upstream_bisect_extracted` | 3 | `test_bisect.py` `c2cc55581e637768faa0f51cbb66acbaa6664eb023e287b37db687faefa2c1c4` |
| `upstream_bytes_extracted`, `upstream_bytes_extracted_python_int` | 17 + 1 | `test_bytes.py` `aae9cf5348faa9b39bdccb13489e14facb6cdf51bfa5310a75518608645f6e06` |
| `upstream_colorsys_extracted` | 7 | `test_colorsys.py` `f48dd64aaf7497c5f5809803345581f1daac03d5a5ed148a661066d0200d7661` |
| `upstream_dictviews_extracted` | 1 | `test_dictviews.py` `f6e290a9cda996fd2531e20902cb99fd8785da069a31e27038daed194b3295e2` |
| `upstream_exception_variations_extracted` | 16 | `test_exception_variations.py` `1d7b1fa4bdae0354b9981db98001b2ad7ab83894c1701a83db2a434d0036cebf` |
| `upstream_heapq_extracted` | 2 | `test_heapq.py` `ab72726259119159f060aa80274efb33e53a5455636bd5aa16f923535375b348` |
| `upstream_int_literal_extracted`, `upstream_int_literal_extracted_python_int` | 3 + 3 | `test_int_literal.py` `2dd1dd8ca1e049abef5e5548179aba2532952f9f5362bc7c6d09bd73f80c5974` |
| `upstream_opcodes_extracted` | 1 | `test_opcodes.py` `2c30b2eeffad6d2b8eefa0bea40b7a7ce1e3674c5b6912805d81f1b3455d9c11` |
| `upstream_positional_only_arg_extracted` | 1 | `test_positional_only_arg.py` `3f34be8648b28a6baccb20d65ee65241a14ae2494cf9e3cfc4d12b7362358f6b` |
| `upstream_pow_extracted` | 2 | `test_pow.py` `0cfbf5bc3b271db92d5f728c649b9501b4c786d42db74bc75afeb41a54dde27d` |
| `upstream_raise_extracted` | 12 | `test_raise.py` `ff1037ebdfb6b1f8900041bbb4b39d26441ed25b13783368169cda6e57bc8647` |
| `upstream_range_extracted` | 3 | `test_range.py` `603d1ca7b740d2e4702b3ff42202de4c261b41d51078227526c7447caa3bf80e` |
| `upstream_reprlib_extracted` | 1 | `test_reprlib.py` `ec84a6d632f43fce37efde8f18f6507dfec899bbbdae99000326a8c30fe17621` |
| `upstream_richcmp_extracted` | 1 | `test_richcmp.py` `87ffd49f08a617224cdbb84f0eeb7cef643f3cd918090c606a311a25d929d135` |
| `upstream_sort_extracted` | 8 | `test_sort.py` `dd8cee99c70a21f6a220f64bf40e2ab9099c6df79f15859577cea4c4377fb382` |
| `upstream_types_extracted` | 8 | `test_types.py` `9ecf8e399e30e83794a1fafc34c5b990da2fa469c980e2f2157eeedc1b118d24` |
| `upstream_unary_extracted` | 2 | `test_unary.py` `867adb0ac3eddbe957c0137a84f2dbac75bfd09c0a8b51e3e75a7af9eaa3f8eb` |
| `upstream_unicodedata_extracted` | 1 | `test_unicodedata.py` `0c2dda3daca931131fecc7241215f5eb484a705ad7bcc2aab110c2d838cf95ad` |
| `upstream_with_extracted` | 1 | `test_with.py` `dbcf093c3ed4e5be77fd6f345c178d545b7cd741f73dcac2a55cf97596e84b7f` |

Each program's header names its tests. Together they hold 96 tests; under the opted-in
`dynamic-any` sweep, `upstream_colorsys_extracted` is an expected failure (`f(*value)` of an
`Any` value, #774). Under the promoting-int sweep, two are (#907):
`upstream_augassign_extracted`, whose `x /= 2` rebinds a promoting int to a float, and
`upstream_bytes_extracted`, whose `bytes(sys.maxsize + 1)` is rejected because `bytes()`
takes no promoting int. Each source's SHA-256 is that of the file at the pinned commit (fetched
from GitHub) and of the python.org `Python-3.13.16.tar.xz` source archive, which also matches
every hash in this guide's earlier table.

Regenerate a program from a `Lib/test` checkout of the pinned commit, then record it with
the pinned CPython:

```sh
python3.13 tools/cpython_test_methods.py triage triage.json build/methods Lib/test/test_sort.py
python3.13 tools/cpython_test_methods.py combine Lib/test/test_sort.py tests/programs/upstream/upstream_sort_extracted.py TestBase.test_small_stability ...
PYTHON=python3.13 tests/record.sh upstream_sort_extracted
PYSTACHY_JOBS=2 tests/run.sh ./pystachy 'jit aot' tests/programs/upstream/upstream_*_extracted*.py
```

`combine` writes the program without the provenance header the delivered files carry.

## Post-stdlib sample for v0.2.0

All methods from three complete CPython 3.13.16 files were extracted at
`cbc944f4bc59639a444dd971c737788ba2283a91`. The table compares the parent of
the stdlib merge (`8444af96`) with `6d9b1a3c`. Both use the same extractor,
CPython, checked-integer policy and LLVM 18.1.3 on Linux x86-64. A CPython
qualification requires the success marker and zero exit status. A JIT match
also requires byte-for-byte agreement on stdout and stderr, including line endings. Class/method skip decorators exclude
cases up front, and reaching `skipTest()` excludes a case during qualification.

| Source | Skipped by decorator | Extracted | CPython qualified | JIT matches before → after |
|---|---:|---:|---:|---:|
| `test_copy.py` | 0 | 81 | 76 | 0 → 12 |
| `test_glob.py` | 5 | 20 | 0 | — |
| `test_filecmp.py` | 0 | 16 | 6 | 0 → 0 |

The 12 gains executed shallow/deep-copy and exception assertions. The old
compiler rejected all 12 on the missing `copy` import. Remaining eligible copy
methods encounter nested classes, untyped empty containers and unsupported
APIs. The `glob` methods need the discarded `test.support` filesystem fixture.
The six eligible `filecmp` methods still encounter a missing module.

The new corpus programs are `upstream_copy_extracted` (all 12 default-policy
matches) and `upstream_copy_extracted_any` (two additional methods with
heterogeneous lists/dicts under explicit dynamic Any). Both pass JIT and AOT,
normally and with `PYSTACHY_GC_STRESS_PROGRAM=1`. The dynamic tests assert
identity as well as equality of nested copies. The matched method IDs and order
are in their CPython-recorded `.out` files.

To repeat on each compiler checkout, run this extractor with its absolute
`--compiler` command, set `PYSTACHY_HOME` to that checkout, and use separate
work/output directories. Use one worker and a private `TMPDIR` because some
`filecmp` tests use fixed names under the temporary directory.

```sh
python3.13 tools/cpython_test_methods.py triage --compiler "$compiler" -j 1 \
  "$out/triage.json" "$out/methods" "$cpy/Lib/test/test_copy.py" \
  "$cpy/Lib/test/test_glob.py" "$cpy/Lib/test/test_filecmp.py"
```

The wider census also found all five methods of `LockContextTestCase` in
`Lib/test/test_contextlib.py`. [The combined fixture](../programs/upstream/upstream_contextlib_locks.py)
exercises single-thread lock, RLock, condition and semaphore state across
normal exit and exception unwinding. It retains the upstream inputs and
assertions and records the bounded and unbounded semaphore variants separately.
The pre-stdlib compiler rejects the `threading` import.
