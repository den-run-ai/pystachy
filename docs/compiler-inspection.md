# Inspecting a compilation

`tools/inspect_compiler.py` is an experimental, CPython-hosted inspection tool for
Pystachy's existing compiler. It records typed IR before and after the function
passes, pass changes, final LLVM IR and structured diagnostics in one directory.
Use it to inspect an optimization or locate a rejected specialization without
adding logging to the compiler.

The tool runs the real `pystachy ir` path in a fresh worker process, with
`PYSTACHY_IRCHECK=1`. It does not execute the input program, run LLVM's optimization
pipeline, build an executable or prove JIT/AOT correctness. `pystachy check`
remains parse-only; it is not the inspection tool's compilation oracle.
`pystachy check --semantic` compiles as `ir` does and reports the errors of
independent statements, as text or with `--json`, without this tool's specialization
notes or snapshots. Its `--strict` and `--stubs` options add warnings and notes read
from the finished typed IR. [The check command](#the-check-command) is its reference.

## Quick start

Run from the checkout root, using a **new output directory** each time:

```sh
python3 tools/inspect_compiler.py tools/inspection_examples/score_samples.py \
  --output /tmp/pystachy-inspect-score --function score_samples
```

`--function SUBSTRING` selects functions whose symbols or display names contain
the substring for the inspection output. Compilation still processes the whole
input. Omit it to inspect every generated function. `--timeout SECONDS` bounds the
worker. Inputs must be regular source files (symlinks to regular files are
supported); pipes and devices are operational input errors.

The requested output directory must not already exist. The tool stages artifacts
in a hidden temporary directory and creates the requested directory and any
missing parent directories only after compilation. Selecting a report path next
to the source therefore does not introduce a new importable directory while the
compiler is resolving imports.

| File | Contents |
|---|---|
| `report.json` | Outcome, provenance, diagnostics, stage information, snapshot hashes and pass records |
| `typed-before.json` | Selected typed functions before the function optimization passes |
| `typed-after.json` | Selected functions and representation tables at the completed finalization boundary, before function/module LLVM lowering |
| `llvm.ll` | Final LLVM IR, when compilation succeeds |
| `passes/NNNN-name.diff` | A readable before/after diff for a pass that changed a selected function |
| `program-passes/NNNN-name.json` | Whole-program pass snapshots keyed by LLVM symbol (the native recursion depth policy) |
| `program-passes/NNNN-name.diff` | Typed instruction changes across the union of selected before/after functions |
| `compiler.stderr`, `compiler.stdout` | The ordinary compiler's captured text streams |

The snapshots are serialized from the live IR in the same compilation. They do
not come from separate compilations with different optimization settings. The
complete `typed-after` snapshot is captured when `Gen.finalize_program` returns;
it does not depend on observing each function as LLVM lowering consumes it.
Failed compilations may stop before any typed IR or LLVM output is available;
read `report.json` first.

`--extension` compiles the program as `pystachy ext` does: the CPython extension module named
after its file, whose LLVM module `llvm.ll` holds, without building the shared library. The
report's `settings.extension` names the module.

`--runtime` compiles the file as `pystachy rt` compiles `runtime.py`: its `pys_*` functions under
their C names, with runtime.c's types. The report's `settings.command` is then `rt`.

To inspect retained typed IR without serializing LLVM, add `--stop-after finalize`.
This still prepares, discovers, analyzes, optimizes and finalizes the whole
reachable program, including inference retries and module admission checks.
The `llvm` artifact is absent and its report stage is `skipped`. The finalized
snapshot matches the default `--stop-after lower` mode for the same inputs and
settings. Combine it with `--typed-after-only` when before/pass snapshots are not
needed. Neither mode assembles LLVM or executes the program.

`settings.stop_after` records the requested terminal stage. `artifact_sha256`
binds the report to the exact bytes of each written typed snapshot; it detects a
replaced or mismatched artifact but does not authenticate the exporter.
The [Lean stage checker](../tools/lean_boundary/PIPELINE.md) validates the recorded
stage sequence, retry evidence and association with the finalized snapshot.

`--typed-after-only` records only `typed-after.json`, `llvm.ll` and the report:
no `typed-before.json`, pass records or diffs, with `"captures": "typed-after"`
in the report's settings. The snapshot is the same; the compilation is about
three times faster for large programs.

The optional [Lean payload-guard prototype](../tools/lean_boundary/README.md)
consumes a completed `typed-after.json` and checks one selected function, or every
function that reads a dynamic payload. Its theorem establishes guard safety in a small normalized model;
the inspection export, normalization and native execution remain separate trust
obligations. Unsupported instructions are reported rather than skipped.
A `check` op's error block is not among its targets, so each function snapshot
also maps the op's key (its descriptor, else its text) to that block's label in
`check_targets`. `typed-after.json` also lists, in `dynamic_types`, every
DynType descriptor the program emits for its classes, functions and generators.
A dynamic box's tag is the address of one of these or of a runtime.c builtin.
Each entry records the descriptor's kind, class number (the word class
dispatchers switch on), base, secondary role, flags and the static type of the
payload its boxes hold. Its `lowering` record holds everything else that LLVM
lowering reads (settings, globals, constants, runtime and extern declarations,
dispatch tables and each function's attributes), so that the module that
`typed_ir_text.py print` writes from it compiles to `llvm.ll`
([text form](typed-ir.md#text-form)); with `--function`, the module of the
selected functions does not compile.

## Three questions to try

### Did the list-loop proof remove a checked read?

The `score_samples` example sums positive samples. Its sequence loop checks the
index before reading the element. Inspect its `listget` pass record and diff:
the runtime `list.get` operation should become an inline `list.load`. The
independent CPython result is `3.5`.

```sh
python3 tools/inspection_examples/score_samples.py
```

### Did a mutation prevent unsafe dictionary-lookup reuse?

```sh
python3 tools/inspect_compiler.py tools/inspection_examples/record_lookup.py \
  --output /tmp/pystachy-inspect-record --function lookup
python3 tools/inspection_examples/record_lookup.py
```

`lookup` tests membership and then reads the same key. `dictfuse` can reuse that
lookup. `lookup_after_update` calls a helper that deletes the key between the
test and the read; its checked lookup must remain. CPython prints `7` and `-1`.
Compare the pass records and the retained `call`/`dict.getitem` operations.

A pass record's `rule` explains the pass's general safety contract. A zero
`reported_rewrites` count is not, by itself, an exact explanation of a missed
optimization. The retained operations, effect summaries and source provide the
evidence for this example's mutation barrier.

`report.json` also includes the compiler's six registered `pass_contracts`,
with their required and preserved facts, local analyses, invalidations and
checks to rerun after a rewrite.

### Which imported specialization rejected the program?

```sh
python3 tools/inspect_compiler.py tools/inspection_examples/specialization_error.py \
  --output /tmp/pystachy-inspect-error
python3 tools/inspect_compiler.py tools/inspection_examples/specialization_fixed.py \
  --output /tmp/pystachy-inspect-fixed
python3 tools/inspection_examples/specialization_fixed.py
```

The first command intentionally fails: the imported generic helper tries to add
an integer to a string. Its diagnostic names the helper's source location and
retains the specialization notes leading to that error. The repaired caller
passes an integer; CPython prints `8`.

For a class, inspect `attempts[].class_specializations`. Each class identity
groups its completed compiler request keys, type-variable bindings and ordered
field representations. For example, in
[`generic_distinct_layouts.py`](../tests/programs/generics/generic_distinct_layouts.py),
the recursive annotation and list constructor select the same `Collection`.
The tuple constructor selects a different class with the same binding for `T`.
These are cache keys, so repeated identical calls appear once. Identities are
local to each attempt. On failure, the map contains only completed selections
and the diagnostic context gives the rejected request when available.

### Stored callable interfaces

`attempts[].callable_boundary` separates a stored callable's signature from the
concrete functions that implement it. `adapters` records the compiler's adapter
cache: source representation, callable signature, parameter and result
representations, and generated symbol. `fields` records each class's callable
fields, including optional callable fields. Several adapters can share one field
signature without making separate wrapper layouts or consumer bodies. `interfaces`
records each [protocol](language/typing.md#protocols-and-stored-interfaces)'s operations
and those that calls use; `tables` records each implementation type's table and the
adapter compiled for each used operation.

Its `footprints.before` and `footprints.after` count `icall` instructions per
function across the complete compilation graph; `--function` does not filter
these observations. They use the same stage boundaries as the typed snapshots,
including in `--typed-after-only` mode. Counts are static call sites, not the
number of calls executed, allocations, memory use or dispatch time.

Each selected function snapshot also records
`specialization.type_bindings`: the compiler's resolved lexical type-variable
bindings demanded by that instance or captured closure. An empty map means no recorded
binding; it does not mean that the function takes dynamic values.

A failed attempt can reserve an adapter before finishing its body. Only a
completed footprint establishes that its listed symbols reached that stage;
unavailable footprints have `totals: null`. Source-provenance failures downgrade
completed footprints to partial. These observations do not independently verify
method compatibility, closure lifetime or collector correctness. The existing
[Lean checks](../tools/lean_boundary/README.md) have their own stated assumptions
and require full, unfiltered snapshots for whole-program coverage.

## Annotated source

`tools/annotate_ir.py` shows a program as Cython's annotate view does: each source line,
then the typed-IR instructions that carry its line, each followed by the LLVM lines that
lowering emitted for it. A line's heading counts its runtime calls (LLVM calls of `pys_`
functions) and joins its instructions' [effects](typed-ir.md#effects).

```sh
python3 tools/annotate_ir.py tools/inspection_examples/score_samples.py
python3 tools/annotate_ir.py PROGRAM.py --html /tmp/annotated.html
```

`--html` writes one self-contained page whose lines are shaded by their runtime calls, and
`--json` the records. The hosted compiler compiles the program once in a worker, with line
tables and the IR check; the program is not run. The typed IR is what lowering prints, and the
LLVM IR is lowering's output before LLVM optimizes it. An instruction with no line of its own
(line 0) is shown with the one before it. Only the program's own file is annotated.

## Reading the report accurately

- **Locations:** diagnostics retain the compiler's file and line directly.
  Function snapshots link to the function's definition. Each instruction's
  `location` is the file and line of the statement it implements, decoded as the
  function's but with `precision: "line"`; prologue code has its function's
  definition line ([locations](typed-ir.md#locations)). No column or span is
  recorded. A snapshot's `files` lists the program's source files in the order the
  compiler numbers them, which `typed_ir_text.py print --locations` follows.
- **Types:** signatures and operands preserve Pystachy's native type spellings,
  which can expose distinctions such as `int`, `int+`, `dyn` and closed unions.
- **Effects:** function summaries come from the compiler's last analysis and may
  remain conservative after rewrites. They are not a new post-optimization proof
  or ownership analysis.
- **Passes:** `passes` records the function passes `charslots`, `listget`, `listguard`,
  `dictfuse`, `unionslots`, `nullcheck` and exception lowering. `program_passes` separately
  observes the whole-program `recursionscope` call, the native recursion depth
  policy, which runs whatever `PYSTACHY_OPT` turns off. Other
  [optimization settings](typed-ir.md#71-language-level-optimizations)
  control frontend or lowering choices and have no invented pass snapshot here.
- **Phases:** `attempts[].pipeline` records the explicit compiler stages described
  below. Preparation and discovery still combine name resolution, typing,
  representation choices, folding and specialization. The report does not imply
  a new independent type-checking stage.
- **Retries:** inference may restart compilation. An incomplete attempt is not
  a successful compilation; interpret stages together with the final outcome.

### Compiler stage boundaries

Each `attempts[].pipeline` comes from that attempt's `PipelineState`, rather than
being inferred from an emitted operation or timing label:

| Stage | Completed work |
|---|---|
| `prepare` | Module declarations, aliases, class records and flow analysis |
| `discover` | Reachable function and helper discovery, specialization, typed-IR construction and validated C ABI plans without a pending inference retry |
| `analyze` | Callback versions, symbol indexing, effect summaries, recursion policy and requested initial verification |
| `optimize` | The enabled typed-IR passes, before exception lowering |
| `finalize` | Exception lowering, tuple-return ABI selection and module/export admission; the whole typed program is still available |
| `lower` | Function, C adapter and module LLVM lowering and release of typed function bodies |

`stage` is the last completed compiler transition, `active_stage` identifies a
started transition that did not finish, and `completed_stages` retains the actual
completion sequence. Success ends at the requested `settings.stop_after` stage.
`stages` gives an evidence status for every stage:
`completed` for a successful attempt, `partial` for retained work in a failed or
retried attempt, and `unavailable` for stages never reached. The overall
`pipeline.status` is `completed` only for a successful attempt with consistent
source provenance. A provenance mismatch sets `source_provenance` to
`inconsistent` and downgrades its stage evidence to `partial`, without rewriting
the recorded completion sequence.

For example, a failure in LLVM lowering can leave `stage: "finalize"`,
`active_stage: "lower"` and a complete inventory of finalization-time functions.
The retained snapshot is still marked `partial`; it is not accepted as a completed
Lean-checker input. A retry owns a fresh generator and pipeline state, and reuses
the loaded program only after the driver has undone the earlier attempt's writes to it.
Earlier attempts' completion sequences cannot certify a later attempt.

The [typed-IR pipeline](typed-ir.md#pipeline) documents the internal staged API
and its ownership limits. The stages do not prove their transformations correct;
existing Lean checkers continue to check selected properties of the finalized
IR, with their exporter, runtime and lowering assumptions stated separately.
C ABI signatures and conversions are planned during discovery and rendered only
in lowering. The typed IR still contains native representations, LLVM symbol
names and some constant expressions; it is not target-independent.

### Whole-program recursion observations

For example, inspect which functions count toward the recursion limit:

```sh
python3 tools/inspect_compiler.py tests/programs/language/recursion_guard.py \
  --output /tmp/pystachy-inspect-recursion --function direct
```

The `program_passes` record comes from the real `recursionscope` call. Its snapshot
artifact contains before/after `functions` maps keyed by LLVM symbol, explicit function
order, and immutable full `selected_snapshots`. The record separates added, removed and
changed symbols; changes include metadata as well as instructions. A snapshot hash
detects same-count changes outside the function filter without retaining every
unselected function's complete IR. Before the pass, every source function has only
its entry-depth snapshot (`recursion.depth`); after it, a counted function's entry is
`recursion.enter` and each return restores the caller's depth, and an uncounted one
keeps the snapshot only when a handler restores it. A function of closed recursion
(`recursion.closed` in the after map) keeps its entry without restorations: lowering
passes its depth as an argument.

Global totals remain separate from selected-function totals. Both count block
operations and frame slots separately, and report the five typed runtime operations
`recursion.enter`, `resume` (a generator resume's entry), `leave`, `depth` and `restore`. Function summaries also retain
`counted`, `rdepth`, `landed`, `gdepth`, generator and coroutine metadata. These are
observed state, not an independently rerun proof or an LLVM instruction count.

The raw integer the pass returns, `reported_transformations`, is the number of
counted source functions. It is not an instruction count. A zero result does not
identify a refusal reason; the observer does not rerun the call-graph analysis to
invent explanations. LLVM helper attributes remain available in `llvm.ll`.

### Dynamic boundaries and numeric identity

Each `attempts[].dynamic_boundary` records the modules that attempt compiled: their names,
paths and dependency edges, their dynamic-Any and promoting-int opt-ins, and whether each
module's code tracks numeric identity. Every module of a program that uses dynamic Any tracks
it and no module of any other program does
([identity scope](dynamic-any.md#identity-scope)), so `tracked_modules` lists either every
module or none. For example, an ordinary typed `tomllib.loads` consumer with a typed
`parse_float` callback tracks numeric identity in its own module as well as in tomllib's, and
compiles in one attempt.

`footprints.before` and `footprints.after` summarize all generated typed-IR
functions at the same boundaries as the selected before/after snapshots. The
function filter does not narrow these maps or totals. Per-function entries give
the function's module, whether it tracks numeric identity, counts of `dyn.*` operations
and `rt` calls named `dyn.*`, and named local numeric companion (`.box`) and
generation (`.boxgen`) slots.

These counts are static observations, not allocation frequency, memory use or
runtime cost. They exclude global/field companions, unnamed identity temporaries,
other runtime operations and helpers emitted only during LLVM lowering. They do
not justify removing identity checks.
Before a stage is reached its footprint is `unavailable`, with `totals: null`;
retained stages of failed attempts are `partial`. A source-provenance failure
marks every attempt inconsistent and downgrades completed footprints to partial.

Diagnostic codes are deliberately coarse in this prototype:

| Code | Meaning |
|---|---|
| `PYS0001` | Ordinary terminal compiler rejection |
| `PYS9000` | An explicitly identified internal compiler error |
| `PYS9001` | Inspection-tool input or worker failure |
| `PYS9002` | Worker timeout |
| `PYS9003` | Source changed during compilation; provenance is inconsistent |

An ordinary rejection is not automatically a compiler defect. The existing text
message and specialization notes remain the explanation; the code provides a
stable category, not one unique identifier for every language restriction. The
tool stops at the compiler's first terminal diagnostic and adds no error recovery;
the [rejection survey](porting.md#survey-a-programs-rejections) lists further
rejections of a program by compiling a copy with the rejected functions stubbed.
An unavailable input also retains `PYS0001`, with phase `input`, but has outcome
`error` rather than a language rejection. An existing non-regular input produces
`PYS9001` in phase `input` without invoking the compiler.

### Exit status

| Exit status | Outcome | Meaning |
|---|---|---|
| `0` | `ok` | Hosted compilation and typed-IR verification completed; the program was not executed |
| `1` | `rejected` | A terminal compiler diagnostic rejected the source |
| `2` | `error` | Missing input, invalid invocation, output failure, internal compiler/worker failure or changed source provenance |
| `124` | `timeout` | The compilation worker exceeded its deadline |

Invalid invocations and output-publication failures may leave no report. For a
published report, inspect its outcome before consuming artifacts. A provenance
failure can retain LLVM or typed snapshots for debugging, but their stages are
marked `partial` and `verification.completed` is false.

## The check command

`pystachy check FILE.py` parses the file. With `--semantic`, `--strict` or `--stubs` it
also compiles the program and its imports as `ir` does, and reports what it finds
without LLVM or output. [Checking a program](getting-started.md#checking-a-program)
introduces the options. The check verifies the typed IR as the other commands do
([`PYSTACHY_IRCHECK`](internals.md#environment-variables)).

The compiler's own warnings are no part of a report. A finding of the IR verifier is a
`pystachy: warning:` line, and a `# pystachy:` comment that has no effect where it
stands is a `FILE:LINE: warning:` line. Both go to standard error, as for `ir`, in both
report formats, and change neither the JSON report nor the exit status.

### Report and exit status

A text report writes `FILE:LINE: SEVERITY: MESSAGE` lines to standard error, with the
severity `error` or `warning`. The notes of `--stubs` go to standard output, and only
for a program without errors. The first line is the first error the compiler finds,
which is the one `run`, `build` and `ir` report. The other errors and the warnings
follow by file and line: the program's file first, then the files it imports, in the
order it loads them. An error precedes a warning of the same line.

`--json` prints the same report, in the same order, as one line on standard output.
Notes come last. The line is valid UTF-8: a byte of a file name that is not UTF-8 is
written as the escape of the lone surrogate that Python reads it as (`\udcff` for the
byte `0xff`).

```json
{"version": 1, "complete": false, "stopped": "stopped at 1 error (--max-errors)", "diagnostics": [{"file": "two.py", "line": 2, "severity": "error", "message": "expected str, got int"}]}
```

| Field | Value |
|---|---|
| `version` | `1` |
| `complete` | `true` when the program compiled without the statements in error, the check kept nothing back, and the program still compiles all the code it might with those statements |
| `stopped` | Why the check is incomplete; present only when `complete` is `false`. The text report ends with the same reason, as `pystachy check: note: REASON; other errors may remain` |
| `diagnostics` | An array of objects with `file` (as the compiler names it), `line` (from 1; 0 for an error about the file itself or a setting), `severity` (`error`, `warning` or `note`) and `message` |

A file that is missing, is a directory or cannot be read gives a report too, and so does
a wrong `PYSTACHY_OPT_IN` where the check compiles. It holds one error at line 0, with
`"complete": false` and `"stopped": "stopped before the program was read"`. A wrong
command line gives no JSON: its message is text on standard error, with exit status 2.

| Exit status | Meaning |
|---|---|
| `0` | No error and no warning of `--strict`. Notes do not count |
| `1` | An error, or a warning of `--strict` |
| `2` | A wrong command line, such as `--max-errors 0` |

`--max-errors N` and `--max-errors=N` take a number from 1 to 999999. The option
changes nothing without `--semantic`, `--strict` or `--stubs`: a parse ends at its first
error.

`tools/test_check_diagnostics.py` pins the order, the JSON fields and the exit statuses.

### Where the check stops

A compilation ends at its first error. To find the next one, the check compiles the
program again from the start with the failed statement left out. Inference is
whole-program, so a statement is left out only where that cannot change a type that
other code reads:

| Statement | What replaces it |
|---|---|
| An expression statement | `pass`, or `assert False` for a call that ends the program: `exit`, `quit`, `sys.exit`, `os._exit` or `os.abort`, under the names that the program's imports give them. A function or method of the program with such a name is a call like any other |
| `return` or `raise` in a function whose result annotation declares a type | `assert False`, which ends the block as the statement did |
| `NAME: T = VALUE`, where `T` is made of builtin types only (`int`, `list[str]`) | `NAME: T = NAME`, which keeps the declaration |

The check stops at the error, after reporting it, in every other case:

- The error is in the program's syntax, imports or declarations, or is found after the
  program's code compiled.
- Its statement binds a name without an annotation (`x = ...`, `for`, `with`, `import`),
  is the header of a compound statement, shares its line with another statement, or is
  in a class body.
- Its statement is in `__init__`, `__new__`, `__post_init__`, `__init_subclass__` or
  `__set_name__`, or names one of them or `super`. Class declarations read that code.
- Its function is compiled for each call's argument types, because a parameter has no
  annotation or the function returns a value without a result annotation.
- It is a `return` or `raise` in module code, or in a function with no result annotation
  or one that leaves the type to the values: a quoted annotation, or one that names `Any`,
  `object`, `Self`, `Iterator`, `Iterable` or `Generator`. An annotated assignment with
  such an annotation, or with `Final`, `ClassVar` or `TypeAlias`, stops the check too.
- It is `NAME: T = VALUE` where the value can decide more of the type than `T` does:
  `T` names a class, `None` or a union, which the value narrows (`x: str | None = f()`
  makes `x` a `str`), or a type whose places [hold what they are given as it
  is](language/typing.md). Those are `float`, which holds an `int`; `int` and `str` in a
  program with an `IntEnum`, `IntFlag` or `StrEnum` class; and type aliases. A `return`
  in a function whose result annotation names one of those stops the check too.
- It is `NAME: T = VALUE` where the value is a display or a comprehension
  (`names: list[str] = ["x", "y"]`). The compiler reads a display where it compiles the
  name's other uses: a loop over such a list of names is compiled once for each.
- The error is found again in what replaces its statement: `x: list = g(1)` stays
  `x: list = x`, whose annotation is the error.
- Its statement calls a function that the compiler [compiles again for the call's
  arguments](language/typing.md#int-arguments-for-float-parameters), though every
  parameter is annotated. Those are a function with a parameter annotated `float`,
  which takes an `int` as it is; one annotated `int` or `str`, in a program with an
  `IntEnum`, `IntFlag` or `StrEnum` class; one annotated `Sequence[T]`, which takes a
  tuple; a method called through its class (`C.method(obj)`); and a generator function
  of lists of `Any`. The arguments are read as written. The check goes on where each
  is a literal or a variable of type `float` or `str`, or of type `int` or `bool` for
  a function with no `float` parameter: such a call compiles nothing more.
- Its statement holds an operator or a call, and a class of the program has a
  comparison method (`__eq__`, `__lt__` and the others) whose parameter is annotated a
  `list` or a `dict`. That method is compiled again for a comparison with `None`.
- A class of the program derives from `list` or `dict`. One store of such an object
  makes every container of that type hold both, so any statement may decide how other
  code compiles.
- The program annotates `collections.abc.Set` and no statement has given one a
  `frozenset` yet. Such an annotation is a `set` until one does, and the statement in
  error may be that one.
- Its statement holds a `yield`, `await`, `:=` or `lambda`, or names a function nested
  in the same function.
- Its statement names a variable or field that holds a function: a lambda, a nested or
  decorated function, a bound method, or an object that keeps one in a field, as the
  object that `functools.lru_cache` returns does. Such a function is compiled where it
  is called, which may be this statement only.
- Its statement names a variable or field that was given an empty container with no
  annotation (`items = []`), unless other code had already given a global or field its
  type. Such a container takes its [type from its first
  use](language/typing.md#variables-and-empty-containers), which may be this statement.
- Its statement calls `append`, `add`, `extend`, `update`, `insert`, `setdefault` or a
  similar method on a container that no subscripted annotation declares, or calls
  `setattr`, `exec`, `eval`, `globals`, `locals` or `vars`. Such a call can give a
  container or an object its type.
- Its statement is in a nested function and names a variable of the function around it.
- `--max-errors` errors are reported, or 60 seconds pass. A program with exactly
  `--max-errors` errors is reported incomplete: the check has not compiled it without
  the last one.
- `PYSTACHY_DYNAMIC_ANY_FALLBACK=1` is set: the fallback compiles the program again in
  its own way.

A later error is found but **not reported** when it may come of a statement left out,
and the reason names its line:

- A function, a template's instance or a class that a left-out statement had compiled
  is no longer compiled, or a special method such as `__eq__` that stores to a field is
  no longer used.
- A global or field that a left-out statement names no longer has the type it had.
- The compiler no longer makes a choice that an earlier pass made with a left-out
  statement, such as the types that a variable's values are joined to: the statement
  may have been alone to ask for it. The reason names the compiler's own key of it.
- The code now in error had compiled before a statement was left out, or is the
  statement left out.

A report is also incomplete when the program compiles without the statements in error
but no longer compiles code that they may have reached: a function or method compiled
for each call's types, a method of a class that only they name, a special method that
an operator there may call, or a lambda, nested or decorated function that nothing has
called. The check has not looked for the errors of that code.

These rules are conservative: the check stops wherever it cannot show that a later error
is the program's own. Annotating parameters, results and empty containers lets it go
further. A complete report lists one error for each statement: the compiler stops at
the first, so a statement in error may hold another.

Each error costs one more load and compilation of the whole program, so the time of a
check grows with the number of errors times the size of the program. The default of 20
errors and the 60 seconds bound it.

### What `--strict` covers

`--strict` reads the finished typed IR for two failures that the compiler leaves to run
time and a strict type checker reports before:

| Warning | Compiled behavior |
|---|---|
| `a value that may be None is used here` | A guard raises CPython's `AttributeError` or `TypeError` when the value is `None`. The warning covers attribute and method uses, subscripts, calls of builtins and operators on values typed `T \| None`, the ordering comparisons `<`, `<=`, `>` and `>=` among them |
| `NAME() can end without returning a value` | The function raises `RuntimeError` where CPython returns `None` ([compatibility](language/compatibility.md#functions-and-object-identity)) |

The warnings are incomplete in these ways:

- A value of a class type can hold `None` whether or not its annotation says so, and its
  uses are not listed.
- A variable annotated with a union that names a class and no `None` (`V | int`) is
  such a value too: the check skips every statement that reads it. With `None` in the
  union (`V | int | None`), its uses are listed.
- The compiler narrows locals, parameters and fields after an `is not None` test, but not
  module-level variables, so it guards their tested uses too. The check therefore skips
  every statement that reads a module-level variable, tested or not. It skips the
  statements that read a local which a nested function rebinds (`nonlocal`), or which a
  generator expression binds with `:=`, for the same reason.
- The warnings follow the compiler's narrowing, so a use that cannot fail is listed
  where the compiler guards it all the same. A field is narrowed by a test, not by an
  assignment: after `if n.label is None: n.label = "x"`, `len(n.label)` is guarded and
  listed. Read the field into a local, test and assign that, and use it.
- A format specification applied to a value that may be `None` (`f"{s:>5}"`) is not
  listed: the runtime library raises its `TypeError`, not a guard.
- A function is not listed when its shape shows that its end cannot be reached, although
  the compiler ends it with the `RuntimeError`: a `while True:` loop without `break`, a
  `match` whose last case is `case _:` or a capture pattern and whose cases all return,
  a loop without `break` whose `else` returns, or a last statement that calls
  `assert_never`, `exit`, `quit`, `sys.exit`, `os._exit` or `os.abort` under the name
  that the module's imports give it. A function that ends by calling one of the
  program's functions that never returns still warns.
- Code the compiler never compiles gives no warning: a function that nothing calls in an
  imported module, or a function with an unannotated parameter that nothing calls.
  Pystachy's own `lib/` is not listed.
- When the check stops at an error, or a left-out statement was the only use of a
  function, no warnings are reported and the report is incomplete.

A warning sets exit status 1, so that a commit hook or CI step can require a clean
report.

## Boundaries and follow-up

The fresh worker is the isolation boundary. Compiler process-global state is
still unsuitable for concurrent independent compilations in one interpreter
([testing](testing.md)); this tool does not resolve that ownership work. It is a
developer tool in the source checkout, not a new native CLI command or MCP server.

Snapshots and diffs add compilation time and disk output. Compare ordinary and
inspected LLVM bytes before interpreting a pass diff as a compiler change, and
measure runtime with the normal JIT/AOT tools. Fewer operations or a successful
inspection does not establish a speedup.

The report records the tool hash, compiler revision and source hashes, relevant
environment settings and each source read at the loader's parser boundary:

| Field | Meaning |
|---|---|
| `input.modules[].sha256` | Hash of raw file bytes observed when the parser receives the source |
| `input.modules[].source_sha256` | Hash of the actual source text passed to that parser, encoded with the compiler's `RAW` encoding |
| `input.modules[].changed_since_read` | A mismatch between the observed file and consumed text, or a later change to the observed file |
| `input.source_sha256` | The consumed-source hash for the main input |
| `input.changed_during_compilation` | At least one recorded source read was inconsistent with the observed file |

In the hosted compiler, `RAW` is Latin-1 and text reads normalize universal
newlines. Raw-file and consumed-source hashes may therefore differ for CRLF or
CR input without implying a change. The report labels that encoding convention.
Retries can produce multiple read records for the same path.

A detected change produces `PYS9003` in phase `provenance`, outcome `error` and
exit status `2`. These hashes identify consumed text but do not archive it or
freeze the compiler tree. Keep sources and compiler files unchanged during
reproduction. The JSON schema and typed instruction format are experimental and
identify their schema version.

The [31 October 2026 evaluation](https://github.com/den-run-ai/pystachy/blob/a2cb8a3638d715577a7ab1cd1e4a0d6b01b6cdf2/docs/reports/compiler-inspection-prototype.md)
records the bounded tasks and findings. More precise source spans, explicit
rejection-reason events and a native inspection interface remain possible extensions.
