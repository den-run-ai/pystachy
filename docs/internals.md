# How Pystachy works

Pystachy's compiler is written in the typed Python subset it compiles. A CPython-hosted
compiler and a native compiler use the same frontend, typed IR and LLVM lowering.
The runtime combines C with functions written in that subset.

For supported syntax and behavior, read the [language guide](language.md). For the IR's
contracts and passes, read [typed IR](typed-ir.md). The [testing guide](testing.md)
explains differential checks and bootstrap validation.

## Repository layout

| Path | Purpose |
|---|---|
| `pystachy.py` | Compatibility entry point for the hosted and self-hosted compiler |
| [`src/pystachy_compiler/`](../src/README.md) | Lexer, parser, scope checks, module loader, type checker, typed IR, LLVM lowering and driver |
| `runtime.c` | Allocation and collection, container storage, files, numeric support and exception unwinding |
| `runtime.py`, `runtime_py/` | Runtime functions written in the subset: `runtime.py` names its parts, the files of `runtime_py/`; see [runtime in the subset](runtime-in-subset.md#the-files-of-runtimepy) |
| `lib/`, `ports/` | Standard-library modules and adapted third-party packages; see [library support](stdlib.md) |
| `mpz/` | Compact arbitrary-precision arithmetic, adapted from MicroPython; see [representation and provenance](../mpz/README.md) |
| `ryu/` | Ryu's float-to-string conversion, with its upstream license; see [Ryu's README](../ryu/README.md) |
| `tests/`, `tools/` | CPython comparisons, rejection cases, IR probes, fuzzers and validation tools |
| `bench/`, `examples/` | Performance workloads and complete applications |
| `pyext.c`, `pyembed.c` | CPython extension and embedding glue; see [foreign functions](ffi.md) |
| `lljit.c` | The [JIT runner](#the-jit-runner) that `pystachy run` builds at first use and runs programs with on Linux |

<a id="design-piece-by-piece"></a>

## Compilation pipeline

The frontend runs these stages before LLVM sees the program:

| Stage | Responsibility |
|---|---|
| `Lexer`, `Parser`, `Symtable` | Decode and parse source; check syntax and scope rules, including code that will not be compiled |
| `Loader` | Find imports, qualify module names, and resolve supported import-time decisions |
| `Flow` | Identify reads that need an assignment check |
| `Gen` | Declare interfaces, check and infer types, specialize templates, and build typed IR |
| IR passes and lowering | Compute effects, optimize eligible operations, lower exception handling, and print LLVM IR |

```mermaid
flowchart TD
    src["Python source"] --> frontend["Frontend and typed IR"]
    frontend --> llvm["LLVM IR"]
    llvm --> jit["run: ORC JIT"]
    llvm --> aot["build: native executable"]
    llvm --> ext["ext: CPython extension"]
    runtime["C and subset runtime"] --> object["Cached runtime object"]
    runtime --> bitcode["Cached runtime bitcode"]
    bitcode --> precompiled["Cached AOT runtime object and interface"]
    object --> jit
    precompiled --> aot
    bitcode --> ext
```

<a id="modules-by-renaming"></a>
<a id="syntax-first"></a>
<a id="one-pass-from-ast-to-ir"></a>
<a id="templates"></a>
<a id="functions-as-values-and-closures"></a>
<a id="definite-assignment"></a>

## Frontend and specialization

Imports become qualified names in one compiled program, rather than runtime module objects.
Each module has an initialization function that runs its body when first imported.
Definition-time checks preserve the relevant annotation, default-value and import behavior;
see the [module reference](language/modules.md).

`Gen` checks each function while building its IR. Expected types flow into expressions;
inferred types flow out. Static branches determine which bodies need checking, and
unannotated function parameters cause specialization at calls. Constructor-inferred class
templates create ordinary compiled classes for their field types. The
[typing reference](language/typing.md) describes the supported forms and limits.

Class declarations own their prepared field metadata; specializations share those
class attributes and infer their instance fields separately. Preparation waits until
all own methods are registered, including properties and unsupported hooks. Earlier
self-signature requests keep their provisional path. Explicit generics reserve
a canonical request before scanning recursive members, using the constructor parameter
types, bound type variables and literal arguments. Equal type-variable bindings alone
do not prove equal storage. Signatures that still reference a pending specialization,
or create another specialization while resolving, retain the existing inference path.

Each specialization request owns its in-progress keys and borrows `selfcls`, source
location, library mode and diagnostic context. These unwind on success, error and
`Rejoin`. Completed semantic tables remain owned by the current `Gen`; an interrupted
pass is discarded, not rolled back for reuse, with one exception. Where an optional attempt
(`Gen.xtry`) fails in a function body, the body is compiled again with that attempt declined,
from the state its compile started from (`Gen.tried`): `Gen.tried_back` takes back what the
body called, compiled, specialized, declared and decided, the global and placeholder types it
gave and its syntax writes, and the pass goes on. A body that made a class or a function this
cannot take back restarts the program as before. A body whose error asks for the narrowings of
its `isinstance()` tests of class tuples (`Gen.xwant`) is compiled again the same way with them
(`Gen.wanted_at`), where its compile made the first read of each. `tools/test_compiler_state_decline.py`
checks that both compile the IR of the restarts they replace. A body is compiled again the same way with the joins it found
(`Gen.joins_again`), where it made the first read of each: every read of `Gen.hints` goes
through `hint`, `hint_has` and `hint_scan`, which log the first read of each key and prefix,
and the program's next pass would compile as this one did up to that read. The log keeps at
most 1,024 characters of a key (`unions.LOGKEY`; a template instance's hold its argument types):
a longer one is logged as a scan of its start, which only makes first reads earlier. The joins stay
pending until the body's new compile reads them again. Otherwise, or where a first read came
before the body (a field's or a return's, while declaring classes and functions, or a module
variable's that another function widens), for a module's code, which `Gen.declined_at` refuses
too, and for a parameter's, a callable's or a container's items, whose widening changes which
specializations calls make, the program restarts as before
(`tools/test_local_join_retry.py`, #1804). The back-out also takes back the attribute paths'
stamps, the records, adapters and dispatchers it made, the dynamic storage it asked for and
the nodes compared by identity, and what def and class statements wrote into existing function
and class records: their parameter, default and field globals go through `Gen.set_param`,
`set_fglob` and `set_pending`, which log the old value (a test rejects other writes). The body's
new compile then gives the IR of a pass compiled with those joins from the start. Joins first
read elsewhere, by a module's code or while declarations are prepared, take the program's next
pass, a round from mark A where it can be one (below), which starts from a new `Gen`: discover
is not rewound in place, as restoring each field by hand missed state that code set.
`tools/compiler_state_backout.py` checks over the corpus that a body's back-out compiles the
same IR.
Restarts still create a fresh `Gen`, and inspection still uses fresh workers. Retries reuse the loaded program, though: an attempt
writes into its syntax tree only through `syntax`'s logged writers (`put_kids` and the others,
enforced by `tools/check_node_writes.py`), and the driver undoes those writes and restores the
load's file-index tables (`loader.restore_tables`) before the next attempt. A load that finds
optional-import handlers to keep loads again before anything compiles (`driver.load_program`), so
it restarts nothing; only the end of a failed trial, which keeps none, loads the program again
after an attempt.
A restart that loads nothing again and leaves the identity choices as they were is a round
from mark A, the start of class admission, where prepare's normalizing before it (imports,
globals, typing forms, aliases) read no other fact: no hierarchy, join, decline or narrowing
(`Gen.fact_read` notes one; a join's hint is in the log of first reads). The new `Gen` takes
what it made from the attempt before (`pipeline.NormalizedProgram`, `gen_normal_carry`), the
driver undoes only the tree's writes after the mark, and admission, declarations and every body
compile again with the facts learned as before. A round removes the normalizing alone: it is a
restart from a later stage, not one avoided. Identity events, a failed trial, a normalizing
that read another fact and anything normalizing raises still start from the load or from
prepare's start.
`tools/compiler_state_backout.py --decl --state` checks over the corpus that a round starts
from the state a restart reaches there; its `--ungated` control takes the mark although
normalizing read a fact, and must differ. Captured
diagnostics belong to the observer and retain a copy of their context across internal retries.

A template instance whose returns join to no type, where its tests read parameters that
literals may give, ends the pass with `NeedSelectors` instead of that error. The driver's
selector registry (`Gen.selectors`, by the template's module, line, class and name) then keys
the template's instances by each call's literal arguments, and each instance decides its tests
of them ([results chosen by literal arguments](language/typing.md#results-chosen-by-literal-arguments)).
The registry grows only on a pass that would otherwise end with that error, and not while
optional imports' handlers are on trial, so a program that compiles without it keeps its
instances and IR. It survives the other retries but the one that starts over without those
handlers.

Ordinary single-inheritance hierarchies carry a class tag. Base-typed instance-method calls
select a concrete implementation, then reuse method specialization for that receiver.
Up to eight concrete classes (`DISPATCH_INLINE`), each call site tests the tag itself, and
LLVM may inline the overrides there. Wider hierarchies select the override in one internal
function per receiver type, method and argument types (`@vd.N`, `Gen.dispatch_call`), which
the call sites share: a site costs one call rather than an arm per class, and each override
is inlined once. Arguments are evaluated and the receiver checked before that call, and
each arm keeps its override's defaults. Calls whose arms depend on context keep the
per-site form: generators, inferred or never-returning results, dunder methods, exception
classes, star arguments and dynamic programs.
A comparison tests both operands' classes (a `switch` on an ordinary tag), but compiles
each distinct call once: pairs of classes that call one method instance, on the same
operand, share its code. A method that takes the other operand as a template's parameter
(`other: object`) takes it as the type the comparison declares, so that it is compiled
once for each receiver's class.
Inherited fields keep the base layout; unrelated classes retain their existing layout.
Explicit base calls and `super()` select a body directly while preserving the receiver.
A hierarchy needing only constructor-code specialization is activated on demand. The
retry registry retains qualified class names, their ancestors and required constructor
type dependencies; a fresh `Gen` rebuilds layouts and dispatch sites, including calls
compiled before the subclass was discovered.
Ancestors whose layouts are already verified can activate before a child's annotations
are re-evaluated; this handles constructor parameters and fields naming that base.
A used imported descendant also discovers dependencies whose annotated fields contain
class-template objects, using the same annotation rule as local hierarchies. Such
dependencies need no inheritance tag; unused imported descendants do not discover them.
Discovery starts at a compiled hierarchy use or a failed standalone template
construction whose required annotation dependencies can be verified by the same rule.
A failure requests a fresh whole-program pass; previously valid specializations do not
trigger discovery on their own. Before any function is compiled, a deferred class that code
reachable by name from the modules' own code names (outside imports and base lists, and
in the bodies of the functions that such code calls by name, but not in the branches of a
test that the static types may decide, such as `isinstance()`, nor after a statement that
leaves its block or such a test whose branch may leave it) is discovered so too:
the declarations are prepared again with its hierarchy, and no function body is compiled
twice for it (`admit_named_hierarchies`, `tools/test_hierarchy_admission.py`).
Prepare's class admission is the only code before declarations that reads the hierarchies,
and it reads no join, decline or narrowing: where it asks for more (this scan, a main-module
class or a constructor parameter that needs a deferred one), it runs again in place with the
larger set, in the same attempt, rather than the program being loaded and normalized again
(`gen_admit_program`). It does so only in an attempt that started with no such fact, which the
next attempt would forget; `tools/compiler_state_backout.py --admit --state` checks that
`gen_admission_back` takes back everything admission made. The scan reads
syntax, so it may still reach code that never compiles (a loop over `()`); the attempts after
it are a trial, and if one fails, or turns a failure into a declined `Any` adapter, a
narrowing or class boxes, the program is compiled from the start without its admissions,
which that compilation reports as before.
A trial is meant to end where it fails as the program would: an error it reports. It also ends on
an internal error (a message that begins `internal error`, such as the IR verifier's) or an
exception of the compiler's, and the program then compiles without the trial, so a compiler bug
that only a trial reaches is compiled around. With `PYSTACHY_IRCHECK=1`, which tests and
verification set, those two end the compilation instead, as they would without the trial
(`diagnostics.STRICT_TRIALS`); only the trial's own failure (`diagnostics.Untried`) still ends
the trial. By default what the IR verifier found in a discarded attempt is part of the
compilation's [warning](typed-ir.md#validation) (`diagnostics.CHECKPAST`).
A class body's `Iterable[X]` field takes the opposite order. The first
compilation rejects the annotation as before. An error that it would report, once no trial
or fallback takes it, starts a second compilation from the start instead (`diagnostics.Again`),
in which the field is a [stored interface](language/typing.md#protocols-and-stored-interfaces)
(`ITERFIELDS`, `gen_iter_field_class`) and which reports what it finds. A program that
compiles is therefore compiled once, to the IR it had (`tools/test_iter_field_retry.py`).
Unrelated imported descendants stay deferred. A speculative adapter can still decline
without admitting any of its constructor dependencies.
A self-reference names the prospective nominal layout, including a subclass not yet
registered. The class and template registries are restored after each syntax-only
eligibility check, including errors and retries.
Unused imported subclasses retain deferred diagnostics, so their overrides do not enter
dispatch merely because their base acquired a fixed layout. Speculative comparison
adapters keep their existing decline path before a diagnostic can activate a hierarchy.
Activating a class also discards saved union hints and declined dynamic adapters:
those may refer to the previous template layouts. The finite class-name registry is
independent of the union-join retry budget.

A known function value can become a direct call. Closures keep captured variables in shared
cells, so `nonlocal` assignments remain visible. A typed `Callable` uses an adapter with a
code pointer and an environment pointer for indirect calls.

The preceding `Flow` pass marks reads it cannot prove initialized. Generated checks then
raise the appropriate error; LLVM can remove checks it proves redundant. Optional-value
narrowing is a separate typing concern. In `__init__` of a class outside a hierarchy, the
branch where `hasattr(self, "f")` is true has field `f` assigned: a field made only where
it is false (`if not hasattr(self, "f"): self.f = ...`) keeps a flag for `hasattr`, and its
reads have no check unless `self` escapes before it is assigned: to a call, a bound method,
or a def or lambda that uses `self` other than as `self.f` of its fields. A def or lambda
that uses it only that way may run later and reads only those fields: the ones not assigned
where it is defined keep their checks.

<a id="the-typed-ir"></a>
<a id="ssa-by-delegation"></a>

## Typed IR and LLVM

The IR contains one `IFn` per compiled function, with basic blocks, instructions, loop
metadata and exception-handler metadata. Runtime signatures and effects come from the
`RUNTIME` table. Whole-program effect summaries support list-read and dictionary-lookup
optimizations and identify calls that need exceptional edges.

JIT and AOT share this IR. Every function instruction is a registered typed operation,
including loads, stores and arithmetic; there is no `raw` instruction containing LLVM text.
The frontend still resolves, types and specializes code while building IR, and LLVM lowering
owns module layouts and ABI wrappers. Further frontend/backend separation and a second
backend remain future work. See [typed IR](typed-ir.md) for the implemented boundary.

Locals start in entry-block `alloca` slots. LLVM's `mem2reg` builds SSA form; expression joins
also use explicit `phi` instructions. Each function's typed IR is released after lowering,
while its effect summary remains available.

The emitted LLVM text does not depend on the LLVM release, which the compiler never asks:
LLVM 18 through 23 read it alike. A float constant is its shortest decimal, which reads back
as the same bits, or the `bitcast` of its bits for an infinity or a NaN. LLVM 23 deprecates
the hexadecimal form, and releases before 23 cannot read its `f0x` replacement. A generator's
`llvm.coro.end` uses the older two-argument form, which each release upgrades to its own
signature as it reads it: returning `i1` through LLVM 21 and `void` from LLVM 22. An LLVM 22
or 23 built with assertions would stop at that upgrade; release builds complete it.

<a id="one-value-model"></a>
<a id="type-descriptors"></a>
<a id="memory"></a>
<a id="python-semantics-in-the-runtime"></a>
<a id="a-runtime-partly-written-in-the-subset"></a>

## Values and runtime

Scalars use LLVM's `i64`, `double` and `i1`; strings, containers and objects use pointers.
Container elements occupy uniform eight-byte slots, allowing one runtime implementation to
serve multiple static element types. Optional reference values use null for `None`; optional
numbers use boxes. Integers use checked 64-bit arithmetic rather than CPython's arbitrary
precision, except in modules that opt in to [promoting ints](python-int.md).

<a id="interface-values"></a>

A [protocol](language/typing.md#protocols-and-stored-interfaces) value is a pointer to an
immutable 16-byte box `{table, object}`, or null for `None`; `interfaces.py` builds it. The
object is the implementation's own pointer, never copied, so the box keeps it alive and
identity tests compare objects, not boxes. A table is a private constant array of adapter
code pointers, one per pair of implementation type and protocol. Each protocol method's
body loads its entry and calls it with the object through the `icall` operation that
`Callable` calls use, with the same dynamic-identity arguments. An adapter takes the object
as the implementation's type and runs the operation: a method call, a property read, or the
builtin form (`next(o)`, `iter(o)`, `repr(o)`) for builtin implementations such as lists,
generators and files. An adapter passes the arguments as the protocol's method bound them, by
position (by name for keyword-only parameters), so compiling it first checks that every method
it can reach takes them alike (`iface_signature`), or rejects the conversion; explicit calls of
a protocol's operator methods pass no keywords (`iface_kwcall`). A method read from a
protocol's value is bound to the box, so `cmp2` and `coerce` reject its `==` and its
conversion to another type, whose equality would compare the box (`IFACE_BOUND`); the loader
finds a protocol class under an imported alias (`protocol_iterates`). Every protocol also has
`__repr__`, `__str__` and `__bool__` entries,
which printing and truth tests use. Operations that the program asks of a value's object but
the protocol does not declare add entries of their own, keyed by the operation and the other
operand's type: `format()`, `hash()`, `isinstance()` with given classes, and `==` or `!=` with
a value of that type on either side. Each implementation's adapter compiles the operation on
its object (`o == a0`, `hash(o)`); one whose other operand is itself a protocol's value
dispatches on that value's table in turn, so the innermost comparison is between two concrete
classes, with their own methods, reflection and identity fallback. Every such entry checks
`None` at the call site, where the operation is `None`'s.

Conversions only name a table. After the program's code is compiled, the final discovery
loop compiles the adapters of the entries that calls of protocol methods use; an entry no
call uses stays null. `Protocol[T]` bindings and the `Iterator[T]` and `Iterable[T]`
interfaces are interface classes made per binding. The driver keeps their names across
compilation passes, so a later pass recreates one that a join hint names before compiling
code. Protocol classes have no struct layout and are never instantiated. Normalizing makes
each Protocol class's interface, so a round from mark A takes them as made (`iface_copies`).
A program with a Protocol whose methods iterate (`__iter__`, `__next__`, or an `Iterator` or
`Iterable` annotation) has exception handling on from the start: a loop over its values catches
the `StopIteration` of their tables' `__next__` entries.

Strings retain UTF-8 storage: their header holds the byte length, cached dictionary hash,
and cached code-point count plus one (zero means unknown), followed by the bytes at offset
24. ASCII literals start with the character count cached. `bytes` shares the storage layout
but keeps byte-based semantics. Compiler literals, FFI adapters and the CPython glue must
agree with this layout; cache writes do not change the immutable string value.

A bounded, 64-entry weak position cache records byte/code-point offsets outside the string
header. Nearby indexed reads and bounded searches reuse a hint instead of rescanning the
prefix; this keeps the native lexer's sequential indexing practical for Unicode source.
Collection clears all hints before reclaiming memory, and in-place append invalidates the
changed string's hint. The cache retains no strings and adds no header fields; uncached or
widely separated non-ASCII indexing remains O(n). `startswith()` and `endswith()` with start 0
and an end at or past the byte length, as their defaults are, compare the whole string's bytes
and count no code points ([#1301](https://github.com/den-run-ai/pystachy/issues/1301)).

Generic operations such as comparison, hashing, representation and sorting receive a compact
type descriptor. The runtime interprets nested container descriptors and calls generated helpers
for supported object methods. A dict's or set's descriptor of its keys tells objects hashed by
identity (their addresses, which the non-moving collector keeps stable) from those hashed by
their class's `__hash__`; a dict of the latter keeps CPython's hashes and an index of CPython's
size (other dicts' have twice the slots), so that its lookups probe CPython's slots in CPython's
order and call `__eq__` as often. Dynamic-`Any` programs also mark native dictionaries for
that hash/probe scheme (`!` before their key descriptor), since a comparison can look up a
key from a different static type. Their `str`/`bytes` dictionaries use immediate kind `3`
(`1 | KTAG`), with the same hashes, table size and probes as `!s`; string hashing and equality
skip generic descriptor dispatch. The cached string hash normalizes zero to one and minus
one to minus two, so native strings and boxed strings share stored hashes. `bytes` uses
string storage here but has no dynamic-`Any` box. Specialized code still has static types; these descriptors
do not by themselves make storage dynamic. Experimental opt-in `Any` uses the
[separate boxes and dispatchers](dynamic-any.md#representation) described below.

The collector is conservative, non-moving mark-and-sweep. It scans stack/register roots and
registered program globals; buffers that cannot contain pointers are not scanned. Marking
prefetches each object a few objects before it scans it (`MQ`), so the cache misses of a big
heap overlap; the objects it marks do not depend on that order. A list made for at most four
items that may be pointers keeps them in its header's object, until it grows past them: one
allocation, and one object to mark, rather than two. The collector's 64 KiB chunks of small
objects and its large objects take whole pages from a page heap that the runtime maps itself
in 2 MiB regions, not from `malloc`. A region's bitmaps record which pages are used and which
may be dirty, so a zeroed allocation clears only dirty pages, and a new string's bytes, which
its maker writes in full, are not cleared at all. Each sweep keeps as many free pages as the
next cycle may take (up to half as much again as its allocation window, which grows with the
live bytes), reused before clean ones without page faults, and returns the rest to the system. Pointer-free slots of more than 136 bytes are cleared when they are handed out rather
than when they die. `PYSTACHY_GC_MIN` sets the 32 MiB allocation window between collections
([#650](https://github.com/den-run-ai/pystachy/issues/650)), and [`gc.collect()`](../lib/compatibility.md#gc)
starts one at once. The
[2 November 2026 allocator evaluation](https://github.com/den-run-ai/pystachy/blob/a2cb8a3638d715577a7ab1cd1e4a0d6b01b6cdf2/docs/reports/allocator-prototype.md)
records the measurements. Unreachable files close during collection or at program exit. Supported Python operations are checked
against CPython; the [compatibility reference](language/compatibility.md) lists deviations.

Runtime static pointer storage is classified beside its declaration with `GC_ROOT`,
`GC_ROOT_RANGE` or `GC_NO_ROOT` and a reason. `GC_ROOT` scans the storage's address;
`GC_ROOT_RANGE` scans the contents of a malloc-backed pointer table. The distinction
prevents scanning a managed object's contents instead of marking its holding pointer.
`make lint` and `make check-runtime` compare these annotations
with clang's complete static-storage inventory, including defined external-linkage globals,
unused definitions, aggregate fields
and function-local statics. Each root must reach a real `scan` in `mark_roots`; comments
or dead calls do not count. Static roots require constant offsets covering the exact
complete storage interval, including all array elements and aggregate padding. Root ranges
reject provably empty, reversed, negative or unaligned bounds, including equivalent symbolic endpoints, while
allowing intentional active subranges. Packed static roots and aggregate declarations
classified as root ranges are unsupported and fail closed. Range offsets support constants,
integer globals used only by direct loads in `mark_roots`, and their additions/subtractions;
each endpoint must have nonnegative coefficients, and the end-minus-start expression must
contain a positive term. This screens the coefficient form without proving nonnegative
counter values or relative ordering of dynamic bounds; active ranges such as
`wr_head` to `wr_nfired` still require review. Unsupported arithmetic or untracked local
loads fail closed. Root-range backing pointers
must also be used only by direct loads in `mark_roots`. To keep those loads stable without alias analysis,
`mark_roots` may store only into its local allocations and call only `scan` or the frame-address
intrinsic; other stores, atomic writes or calls fail closed for root ranges. Static holding-root
addresses remain valid when their pointer contents change. The check does not prove
dynamic bounds or backing allocation sizes, non-root lifetime arguments, or pointers hidden
in integers; those still require review and GC stress coverage. Weak registries and allocator metadata deliberately
are not strong roots.

`Str`'s named header offsets and size have C static assertions in the runtime and both
CPython adapters. The compiler uses `STR_HEADER_SIZE` for byte offsets and allocations.
The `rt-abi` contract compares clang's `offsetof`/`sizeof` probes with that constant and
checks literal header values against their bytes, so exchanging same-typed cache fields
cannot pass merely because their LLVM types match.

The records of `runtime.c` that compiled code reads, writes or emits as constants, and that
`runtime.py` reads and writes by field (`Str`, `List`, `DynType`, class reflection records and
others), have one layout definition: `RTRECORDS`
in `specs.py` lists each record's fields in order, each a 64-bit word or a pointer. Lowering
derives the records' LLVM types from it, so each target's ABI places their fields, and
`STR_HEADER_SIZE` is the `Str` record's size. `wasm/tir_wasm.py` takes wasm32's byte offsets
from `rt_record_offset`. `make check-runtime` compares each record with clang's layout of the
`runtime.c` struct of its name. Frames, generator promises and closure environments are still
laid out by each backend.

`runtime.py` is compiled in a restricted runtime mode using `_rt` primitives, then linked with
`runtime.c`. This reuses the compiler for string methods, formatting and numeric helpers.
The [runtime guide](runtime-in-subset.md) covers those primitives and their constraints.

<a id="reflection"></a>

## Reflection

Reflection (`reflection.py`; the language rules are in [reflection](language/semantics.md#reflection))
is decided at compile time wherever the static types decide it, and costs nothing where it is not
used. `getattr`, `setattr` and `hasattr` with a literal name become the attribute access they name;
a loop over a constant set of names (a display, a variable bound once and only iterated, `dir(x)`,
`dataclasses.fields(X)`, `vars(x).items()`) is unrolled, its body compiled once per name with the
name substituted as a literal, under a budget of 256 copies; `dataclasses.asdict()`/`astuple()`
are synthesized per class; `type(x).__name__` of a value whose class is fixed is a constant. A
program that uses none of these constructs compiles to the IR it compiled to before.

Where a run-time choice remains, the code dispatches on the value's exact type, the way method
calls already do: None first (where it may be), then a union's member tag, then an object's class
tag (`refl_split`). Each concrete class's arm then reads the class's **reflection record**, an
internal constant global that is emitted only for classes that reach such a site. The record is
also the class's class object where the class is a [value](language/semantics.md#classes-as-values)
(`class_values.py`): a `type[C]` value is a pointer to it, compared and hashed by identity, and
a call compares it with the record of each class it may be to run that class's constructor. Its words:

| Word | Contents |
|---|---|
| 0, 1, 2 | the class's `__name__`, `__qualname__` and `__module__` (string constants) |
| 3 | flags: has an instance `__dict__`, dataclass, frozen, in a hierarchy, builtin type |
| 4, 5 | the number of names and the **name table**: `{name, kind}` pairs sorted by their bytes, every name `dir()` lists (a field, a field that may be unassigned, a class attribute, a property, a method, a static or class method, an attribute of the object or its type, a slot never assigned) |
| 6, 7 | the number of fields and the **field table**: `{name, type descriptor, byte offset, offset of the "is assigned" flag or -1}` in the order CPython inserts them into the instance `__dict__` |

`@pys.refl.c.<Class>` is a class's record and `@pys.refl.b.<type>` a builtin type's
(`int`, `list`, `NoneType`, ...); a specialization of a class template has its own record for its
layout, while its identity is its template's (the class CPython has). The tables are separate
internal constants (`<record>.names`, `<record>.fields`), null until a site needs them: a record
made for `type(x).__name__` carries only its names. They are `Data` records (`classrec`,
`classnames`, `classfields`) that `lower_module.py` alone lays out, and the field table's offsets
are LLVM constant expressions over the class's `%C.<Class>` layout, so the compiler holds no
layout arithmetic. No new IR operation is needed: a site uses `phi`/`select` of record addresses
(`%ptr`), `mach.load` of a word, `scalar.cmp` of two addresses and two runtime calls.

| Construct | Lowering |
|---|---|
| `type(x).__name__` in a hierarchy or union | the dispatch's `phi` of record addresses, then a load of word 0, 1 or 2 |
| `type(a) == type(b)`, `type(a) is C` | a comparison of record addresses: the record is the class's identity |
| `str(vars(x))` | `pys_refl_vars(record, object)`: the runtime walks the field table, formatting each assigned field by its descriptor through the generic `repr` |
| `hasattr(o, name)`, the text of `getattr(o, name)`, `setattr(o, name, v)` with a run-time name | `pys_refl_find(record, name)`, a binary search of the name table, then a switch on the index at the site, whose arms do what CPython's lookup does for that name |

LLVM does the rest: `simplifycfg` turns the tag and index chains into `switch` instructions and,
where every arm yields a constant (most of `hasattr()`'s, the names of `type(x)`), into lookup
tables; a load from a record selected among constants folds into a select of the strings; string
constants are shared (`sconst`); and since records and tables are internal, `globaldce` (JIT) and
`llvm-link --only-needed` with `-O2` (AOT) drop those no code references, so a binary holds records
only for classes that reach a reflective site. `RUNTIME` declares `refl.find` without effects
and `refl.vars` with `A I rO rL rD U` (a field's `__repr__` may run user code).

A class's `__getattr__` ([attribute fallback](language/semantics.md#attribute-fallback)) needs
no record and no new IR operation, because every attribute of a class is known. `o.name` of a
name the class lacks is a call of the method with a string constant (`hook_read`). A field with
an "is assigned" flag branches on the flag and joins the method's value with the field's in a
`phi` (`hook_field`, in `getfield`); such a read is a call, so it is no narrowed attribute path
(`hook_reads`). A property's getter runs in a `try` block whose `AttributeError` handler calls
the method (`hook_prop`). Where the method's value is not of the field's type, the read is
rejected if an object of the class or of a derived one may lack the field: `fl_fields` records
those fields per class (`ClassInfo.funset`), with `super().__init__()` assigning what the
base's `__init__` surely does. `getattr()` with a default and `hasattr()` wrap these lookups in
the handler they already use for a getter. A program that defines such a method, or reads
`getattr()` or `hasattr()` and defines a property, has exception handling on from the start, as
one whose dynamic slices may take a user object's `__iter__` does. A class without the method
compiles to the IR it compiled to before.

**Dynamic values.** Opt-in `Any` values use immutable `{DynType *, payload}` boxes.
The `DynType` identifies the Python type and payload layout; compiler-generated helpers
dispatch operations on boxed values. See [dynamic `Any`](dynamic-any.md#representation)
for the implemented representation and its limits.

Type-erased `Protocol` and iterator storage with shared method tables remains a
[separate proposal](https://github.com/den-run-ai/pystachy/issues/488).

<a id="checked-arithmetic-cheap-errors"></a>
<a id="exceptions-by-table-driven-unwinding"></a>

## Errors and cleanup

Overflow, invalid receivers and uninitialized reads branch to shared cold error blocks, one per
message, and per line where the program has line tables.
For programs that use `try` or `with`, exception lowering gives may-raise calls explicit
unwind edges to LLVM landing pads. The runtime unwinds through native frames using its own
personality routine; local raises can branch directly to their handler.

An uncaught exception prints CPython's traceback before its last line: each frame's file, line,
function and source line, outermost first, with CPython's cutoff for repeated frames. The
driver gives an executable's program functions line tables (`build`, and `run` where the
[program cache](program-cache.md) keeps one), and runtime.c reads the executable's DWARF only
when it reports the error (`traceback`). Each frame's return address gives its function, the
functions inlined there and the lines that call them. Calls that raise stay distinct
(`nomerge` on the runtime's `_Noreturn` functions and on the program's raises), so a return
address names one line. In a program with `try` or `with`, each raise records the frames its
forced unwind passes, so an exception that a bare `raise` or a `finally` raises again keeps the
frames below its handler. The runtime and the compiler's wrappers have no lines and show no
frames. Chained exceptions' tracebacks, CPython's `~^` markers, JIT code, macOS and
`PYSTACHY_DEBUG_LINES=0` print the last line alone.

On 64-bit Linux with glibc, an exception's forced unwind that ends without a handler is checked
before its last line is reported (#1924), and the program then ends as before:

- **Stopped short.** libgcc ends a walk at a frame that no FDE covers as it ends one at the
  stack's end, so a `try` past that frame would not catch the exception. The report
  (`an exception's unwinding stopped short`) gives where the walk stopped and where a second
  walk stops.
- **Failed.** A walk that libgcc gives up (`an exception's unwinding failed`) is reported with
  the last frame it passed, and with the frame whose LSDA `pys_personality` could not read, if
  that was the cause.
- **Passed a handler.** A walk that reaches the stack's end is repeated as a forced unwind of
  another exception class, whose landing pads `pys_personality` notes but does not take. A pad
  found there is one the first walk passed (`an exception's unwinding reached the stack's end
  ... past a handler`). This costs one more walk per exception that nothing catches.

Each report gives the reason code that the walk's end implies: 5 (`_URC_END_OF_STACK`) where
the stop function saw the end, 2 (`_URC_FATAL_PHASE2_ERROR`) elsewhere. Where
`_Unwind_ForcedUnwind` returned another value, the report gives that value too, as AArch64's
libgcc 14 returns part of the exception's address instead (GCC PR target/114843).

Only libgcc's walks are checked. LLVM's libunwind and the nongnu one end the stack's walk with
another reason code, and musl's C library has almost no FDEs, so its walks would stop in their
first frames.

A directly emitted WebAssembly program has no return addresses or DWARF. Its Node host reads
the engine's stack instead: a raise of a new exception asks it to keep the stack, and the
report asks for the program's frames, each as the module offset of its call. The emitter's
`pystachy.lines` section maps those offsets to lines and functions ([wasm/README.md](../wasm/README.md)).
The Wasmtime host reads the frames of an uncaught throw in a module of its own: up to 20 Wasm
frames, about a dozen of them the program's.
LLVM-built WebAssembly commands print the last line alone.

Handlers match exception classes and rethrow unmatched exceptions. `finally` and `with`
cleanup run on the relevant normal and exceptional exits. Nested `finally` handling avoids
exponential duplication. The C runtime is compiled with exception support in both tiers.

A `with` statement over a file registers the file's close as an unwind action. Over an object
of a class that defines `__enter__` and `__exit__`, `statements.with_cm` builds a `try`
statement of its own and compiles it as any other: the block (after the `as` target, assigned
from `__enter__()`) is its body, its one except clause calls `__exit__` with the exception's
class and the exception (`excinfo` nodes, which read the clause's exception) and raises it again
unless the call returns a true value, and its else block calls `__exit__(None, None, None)`, as
an exit pushed for the block (like a finally block's) does for a `break`, `continue` or
`return`. The items after the first such manager, and the block, are its body (they nest). The
exception's class is its class object (`exctype`, below); an exception that may be `None` is
`opt[exc]`, both null for `None`. `__enter__` and `__exit__` are method templates
(`utils.template_ok`), so an unannotated `__exit__` is compiled once for the exception's
arguments and once for three `None`s. A program with such a class lets flow analysis end a
`with` block anywhere (`Gen.cm_exits`), unless each of its items is a call of the builtin
`open()`. `contextlib.suppress(A, B)` as an item is the except
clause `except (A, B): pass` (`statements.suppress_item`), and the loader makes a method decorated
`@contextmanager` the generator method `_pys_cm_NAME` and a method `NAME` that calls
`contextmanager()` on it bound (`loader.cm_methods`): it makes the `_GeneratorContextManager`
itself, of the generator `C._pys_cm_NAME(self, ...)` of its own class `C` (so `super().NAME()`
runs the base class's, also where a subclass in another module overrides it) and of
`_pys_cm_NAME` bound to `self` taken as an object of the class that
first defines `NAME` so (`loader.cm_root`): `NAME` returns one type for every subclass. A program that reads `__cause__`
(`Gen.causeread`) records it, `pys_exc_setcause`, for `raise ... from c` and PEP 479's
`RuntimeError`.

An exception class as a value is its class object (`exctype`): runtime.c's one `Exc` per class
(`pys_exc_proto`, kept in a table the collector scans), never raised, whose kind (and, for a class
of the program, an `obj` word holding its `ExcClass`) is read as an exception's is, so names,
`str()` and `repr()` need nothing new; `type(e)` is `pys_exc_canon(e)`. `is`, `==`, `hash()` and
container keys (descriptor `C`) take its address. `issubclass()` and `isinstance()` against a
class object pass `pys_exc_sub` the program's classes with their bases, one string
(`exceptions.exc_tree`). A call of a class object looks its class up in the table of functions
for the call's argument type (`@x.mk.N`: `exceptions.exc_call`, `pys_exc_ctor`) and calls the one
found, which makes an object of a class of the program as a call of the class does; it finds none
for a builtin class, which `pys_exc_make` makes. The program's last pass compiles a function for
each class used as a value, or whose objects are made where `type()` of an exception that may be
one became a class object, and each form of call (`exceptions.exc_ctors`), until no more come;
then it writes the tables (`exc_tables`).

Iterator objects are ordinary class objects. A loop, `in`, unpacking or `next(it, default)`
over one calls its `__next__` in a block whose landing pad catches only `StopIteration`
(and its subclasses), restores the exception being handled and leaves the loop; the loop
body itself stays outside that handler. Such a handler turns exception handling on for a
program that defines `__next__` and also `__iter__` or reads the builtin `next`; a `__next__`
only called directly needs none. `iter()` of a builtin container makes an object of a
class template in `lib/_pystachy_iterators.py`, which the loader adds to a program that reads
the builtin `iter` (not a name a scope binds) and whose classes compile only when specialized.

<a id="generators"></a>

## Generators

A generator function compiles to an LLVM switched-resume coroutine (`presplitcoroutine`), and
LLVM's coroutine passes do the work a hand-written state machine would: CoroSplit finds the
values live across each `yield`, lays out the frame and outlines the resume and destroy
functions, and CoroElide puts the frame of a generator a loop owns into the loop's own frame
(HALO) once the generator's ramp is inlined. The typed IR marks the coroutine's structure
with closed operations (`docs/typed-ir.md`): `gen.start` ends the entry block (`coro.id`,
`coro.alloc`, a frame from `pys_alloc` that the collector scans, the promise, and the initial
suspend that makes a call run none of the body), `gen.yield` and `gen.ret` suspend it (all
returns share the one final suspend), `gen.promise` addresses a promise, `gen.resume` resumes
a handle (an `invoke` in a `try`), and `gen.drop` closes and destroys a generator a loop owns
(and one that `close()` or `throw()` finishes without resuming it).
`coro.free` frees nothing: the collector reclaims an unreachable frame, and an elided frame
lives in a scanned stack frame. A finished generator's frame stays while its object is
reachable, holding nothing (below).

A generator object is the coroutine's handle, so every generator that yields `Y` has the type
`gen[Y]` (shown as `Generator[Y]`), whatever function made it; one whose function takes `S` from
`send()` (`Generator[Y, S, R]`, `S` not `None`) has the type `gen[Y,S]`, which widens to `gen[Y]`.
The promise holds five words: the value yielded last, the value returned (`r = yield from g()`),
the state (suspended, suspended where closing it runs its code, finished, running), the
consumer's command (close by a loop, `close()`, `throw()`) and the generator's `__qualname__`. A consumer checks the state before it resumes (a finished generator
is never resumed; a running one raises `ValueError`) and after (finished: the loop ends).
`for_seq` takes a generator as one more kind of sequence, so `for`, `enumerate()`, `zip()` and
comprehensions iterate generators; consumers that take all items read them into a list, and
`sum()`, `min()`, `max()`, `any()` and `all()` take them as a generator expression would.

With exceptions on (a program with `try` or `with`), a landing block covers a generator's body:
an exception that leaves it marks the generator finished and goes on (a `StopIteration` as PEP
479's `RuntimeError`). A loop over a generator its iterable has just made (a call of a generator
function) owns it: `gen.drop` runs where the loop is left, and when closing may run code of the
generator (a `yield` in `try`, `with`, `yield from` or a loop of its own), the loop is the body
of a `try` whose finally block drops it, so an exception in the body closes it too. Closing
resumes the generator with the close command, and the `yield` raises `GeneratorExit` there,
which its `finally`, `with` and `except GeneratorExit` see; the generator's landing block ends
it, and reports anything else, as `pys.gen.drop` reports a `yield` after `GeneratorExit`. A
suspended generator keeps none of its exception state among its consumer's: it sets its `with`
blocks' unwind actions aside (`pys_gen_leave`, `pys_gen_enter`), its `try` statements' marks
(and those of the `StopIteration` catches of its loops over iterator objects) are relative to the
depth where it was last resumed, and the exception it handles in an
`except` clause or a `finally` block is its own again when it resumes. In a program that reads
`sys.exception()` (`Gen.excread`), a try statement in a generator notes the exception being
handled as it starts as null where it is the resumer's (`exc_mark`), and the end of its clauses
restores the resumer's of the current resume for null (`exc_back`), as CPython's generator
falls back on its caller's exception state.

A generator that finishes holds none of its frame's objects, as CPython clears a finished frame,
though the generator object may stay reachable. `gen.ret`, and a `raise` or `throw` that leaves
its landing block (immediate `finished`), clear the value it yielded last, the value sent and the
exception thrown into it last (in a program with `send()` or `throw()`), and every frame word
past the promise up to `coro.size` (LLVM's spills and the slots kept there), addressed from the
handle. Destroying one that has not finished (`gen.drop`) goes through `coro.release`, which
clears the same words, then `coro.cleanup`. Wasm-TIR clears its frame words at the same points,
and its `gen.drop` resumes the generator at position 0, which releases its frame. Nor does it
keep the value it returned: CPython gives that only to the `StopIteration` of the step that
finished it, so the consumer of that step clears the promise's return words (`gen_forget`), after
reading them where that value is a `yield from`'s or that of `close()` of a generator in `Any`.
The iterators of `lib/_pystachy_iterators.py` likewise drop their list, tuple, str, dict or set
once exhausted.

`close()` resumes a generator suspended where closing it runs its code with the `close()`
command, under which its landing block leaves what it raises for `close()` (`pys_gen_unraisable`
keeps it, `pys_gen_closed` takes it) instead of reporting it; any other generator is just marked
finished. A `yield from` suspended so closes the generator it delegates to the same way before it
raises `GeneratorExit` (PEP 380), so what that raises is raised at the `yield from`. A program
that calls a method named `send` or `throw` (`Gen.gproto`, decided from the source before
anything is compiled) gives its generators two more promise words, the value sent and the
exception thrown, and a state for a generator that has not started (a `send()` of a value and a
`throw()` tell it from one suspended at a `yield`). `send(v)` stores `v` and resumes, and a
`yield` whose value is used reads it (in a program without `send()`, a `yield`'s value is
`None`); `throw(e)` stores `e` and resumes with the `throw()` command, which the `yield` raises,
where a `try`, `with` or `yield from` may handle it, and raises it in the thrower elsewhere (a
`StopIteration` as PEP 479's `RuntimeError` where it leaves a suspended generator). A `yield from`
there sends what it is sent on to its generator, throws what is thrown into it into its generator
(closing it for `GeneratorExit`) and suspends again with what that yields, or finishes with its
value. Programs without `send` and `throw` keep five words and the code they had; only a
`yield from` whose closing may run code closes its generator as above. A program where a module
opts in to [promoting ints](python-int.md) gives its generators nine words: also the pointers of
the promoting ints yielded last and returned (`specs.GENVALP`, `GENRETP`), which every `yield` of
an int writes, null where the value fits. In a program that uses dynamic `Any`, scalar
`int` and `float` yield channels add one scanned nullable object companion after
the existing promise, in every module: six, eight or ten words in total. The numeric payload and
any promoting-int high pointer keep their original slots. Existing source aliases
supply their canonical box; fresh computed yields supply null, as scalar calls do.
Consumers copy that companion into a private result slot before any later resume.
They can transfer a fresh result into a lone loop local without boxing, while
observable aliases materialize normally. No pointer into a generator's local
identity slot escapes. Every module of a program that uses dynamic `Any` tracks
these companions ([identity scope](dynamic-any.md#identity-scope)). Generator return
channels keep their prior layout.

A generator expression that no consumer takes directly becomes an anonymous generator
function, called with its first iterable (evaluated where it is written) and the values of
the enclosing function's variables it reads. A parameter that the function binds again after
the expression is kept in a cell instead, which the generator's closure reads as it runs, as
for a variable that a `:=` in the expression assigns. Programs without `yield` and without such
generator expressions emit the same typed IR and LLVM IR as before.

## Coroutines

An `async def` compiles as a generator function does ([`coroutines.py`](../src/pystachy_compiler/coroutines.py)):
its call makes an LLVM coroutine handle, of type `coro[None,None,R]` (shown as
`Coroutine[None, None, R]`), and runs none of its body. The type differs from a generator's, so
no loop, consumer or `next()` takes a coroutine, and it holds `R`, so an `await` of a coroutine
held in a variable reads what it returns. A coroutine yields `None` to the code that runs it and
is sent `None`: the value word of its promise is always zero, and nothing passes a sent value on.
A program that defines an `async def` uses the generator protocol's promise words (`Gen.gproto`),
so a coroutine that has not started (`GENNEW`) is told from one suspended where it awaits.

`await x` is `yield from` restricted to awaitables (PEP 492): the awaiting coroutine resumes `x`
(a coroutine, or the generator that `x.__await__()` made), suspends with a zero word while `x` is
suspended, throws what is thrown into it into `x` (closing `x` for `GeneratorExit`) and, once `x`
has finished, reads what `x` returned from its promise (`GENRET`, with `GENRETP` for a promoting
int). An awaitable that a call there made is destroyed once it returns, as a loop destroys the
generator it owns. One made elsewhere is checked first, as CPython checks it: finished
(`cannot reuse already awaited coroutine`) or suspended (`coroutine is being awaited already`).
`send(None)` and `throw(e)` of a coroutine resume or throw into it as a generator's do; where it
finishes they raise `StopIteration`, built from the returned value where that is a number, a bool
or a str.

`async with` and `async for` keep their `with` and `for` nodes, marked `async` once the symbol
table has checked them (`Parser.module`), so that the analyses see the names they bind as any
`with`'s and `for`'s. `async with` compiles as `with_cm` compiles a `with` statement, its manager
a value node: `__aenter__()`'s value is awaited, the block is the body of a `try` statement whose
except clause awaits `__aexit__(type, value, tb)`, and its else block and every way out await
`__aexit__(None, None, None)`. `async for` is a loop whose step awaits `__anext__()` in a region of
its own, whose landing block ends the loop on `StopAsyncIteration` and raises anything else; the
target's assignment and the body are outside it. Asynchronous comprehensions take their `async
for` clauses' items so. No variable holds a manager, an iterator or a flag, so no name of the
program's can collide with one (#1279's review found such a collision).

A scheduler that holds its coroutines in fields or lists takes their steps through
[`lib/_pystachy_coro.py`](../lib/_pystachy_coro.py), whose functions alone may name the step
primitives (`coro_prim`; anywhere else the name is undefined). `__pys_coro_step(c)` sends `None`
and `__pys_coro_throw(c, e)` throws `e`, as `send()` and `throw()` do, but where `c` finishes they
return `True` instead of raising `StopIteration`: the value stays in `c`'s promise (`GENRET`), and
the value word, which nothing reads once a coroutine has finished, marks it kept. The frame is
scanned while `c` is reachable, so the kept value survives collections until
`__pys_coro_result(c)` takes it, which clears it; one that is not kept (not finished, or taken
already) raises `RuntimeError`. `__pys_coro_peek(c)` reads the kept value and keeps it: asyncio's
`Task` holds its coroutine, and reads its result as often as asked, as CPython's task holds its
`_result`. They are made of the generator ops (`gen.promise`, `gen.resume`) and memory ops, whose
effects those ops declare. `__pys_coro_is(x)` is a test of `x`'s static type, which `gen_static`
decides, so that an `if` on it compiles only the branch for a coroutine or the one for anything
else (asyncio's `ensure_future()`: a future whose static type is a class may be `None`, so its
`isinstance()` is decided as the program runs, and both branches would compile).

A `try` statement whose body drives one coroutine variable and can raise `StopIteration` nowhere
else (`stop_pattern`) keeps what the coroutine returns in a slot of the function as each `send()`
or `throw()` of that variable finishes it (`stop_keep`, `FnBuild.stopslot`), and its one
`except StopIteration as e` clause reads `e.value`, of its static type, from the slot
(`stop_read`). Elsewhere `e.value` is the first of the exception's args, an object value, so a
program that reads it keeps every exception's args (`exceptions.gen_exc_stop_value`). A
generator's type does not tell what it returns: in such a program its `gen.ret` keeps the value's
object in runtime.c's `gen_stop`, a root of the collector, until the step that finished it raises
the `StopIteration` that takes it, or forgets it (`generators.stop_kept`).

An async generator (an `async def` that yields, `FnInfo.agen`) compiles as a coroutine does, and
its call makes a handle of type `coro[Y,None,None]`, where `Y` is what it yields. No value of that
type leaves the `async for` that iterates the call (`FnBuild.agenfor`, `agen_call`), so the type
needs no kind of its own. A `yield` stores its item as a generator's does and sets `GENRET` to 1;
an `await` suspends with `GENRET` 0. The loop (`agen_for`) resumes the handle. When the handle
finishes, the loop ends. When it suspends at a yield, the loop clears the flag, binds the item and
runs the body. When it suspends at an await, the loop's coroutine suspends too, and passes what is
thrown into it into the handle, as `await` does. The loop drops the handle where it is left, as a
`for` loop drops the generators it owns. No `yield` of an async generator may be where closing it
would run code (`agen_problem`, `agen_close_runs`), so dropping it runs none, where CPython closes
it later through the event loop's hooks. The promise words of each kind:

| Word | Generator | Coroutine | Async generator |
|---|---|---|---|
| `GENVAL` (0) | the yielded value | zero, or 1 once a step keeps its result | the item at a yield, zero at an await |
| `GENRET` (1) | the returned value | the returned value | 1 at a yield, 0 at an await (it returns nothing) |
| `GENSTATE`, `GENCMD`, `GENNAME` (2-4) | state, command, name | the same | the same |
| `GENSEND`, `GENEXC` (5, 6), with `Gen.gproto` | the sent value, the thrown exception | the same | the same |
| `GENVALP`, `GENRETP` (7, 8), promoting ints | the item's and the returned int's pointers | the returned int's | the item's |
| The identity word after them, in dynamic `Any` | a yielded or returned number's box | a returned number's box | an item's box |

<a id="whole-program-optimization"></a>
<a id="two-tiers"></a>

## JIT, AOT and runtime caching

`run` favors startup latency. LLVM removes unused internal functions, inlines the scalar
recursion-accounting helpers, optionally inlines the program's
own functions, performs SSA cleanup, and runs `early-cse` and `adce` to remove
redundant computations and unused loop feedback before ORC JIT runs with the cached runtime,
in Pystachy's [JIT runner](#the-jit-runner) where it can be built, else in `lli`.
On Linux, the JIT loads the runtime as a shared library (`-dlopen`), which the driver links once
from the cached runtime object and caches beside it; elsewhere it links the object into each
run (`-extra-object`), which cost about 35 ms a run
([#704](https://github.com/den-run-ai/pystachy/issues/704)). The runtime calls back into the
program for objects' `==`, ordering and `repr` (`pys_obj_eq`, `pys_obj_cmp`, `pys_obj_repr`),
which no shared library can name: the library holds stand-ins that call through pointers, which a
constructor the driver adds to the program's IR sets before `main` (`RTSO` in the driver).
Where the library cannot be linked or cached, or a run may not execute it (a cache on a file
system mounted `noexec`, also one mounted so after the library was cached), the JIT links the object.
The driver becomes the runner or `lli` in the same process, which gets the program's bitcode (or
`llc`'s object and a main module, below), the runtime and the embedding's object as descriptors of
files the driver has already removed; `/dev/null` holds each standard stream that the caller
closed, so that neither these nor `lli`'s own files take one. `lli`'s start-up also replaces the
dispositions of the signals LLVM handles, an inherited ignored SIGINT among them, with handlers of
its own; the runner sets none. Before any of the program's code runs, the runtime closes those
descriptors and restores each signal that LLVM caught to the disposition the driver had (ignored
or default). It reads this from `PYSTACHY_JIT_HANDOFF`, which it then removes from the environment
(`jit_handoff` in `runtime.c`).
The paired `PYSTACHY_ARGV0` supplies the source spelling for `sys.argv[0]` and is consumed too.
Without the JIT handoff, an inherited `PYSTACHY_ARGV0` is ordinary environment data: it cannot
replace the native compiler's, a cached program's or an AOT executable's argument zero.
The program and its children see the caller's descriptors and
dispositions, as cached and built programs do; [`tools/jitfdprobe.py`](../tools/jitfdprobe.py)
compares both with CPython's, under the runner and under `lli`.
A module that holds generators (coroutines, which ORC cannot run before they are
lowered) gets LLVM's coroutine passes around that pipeline:
`coro-early`, `coro-split` in the bottom-up walk that inlines (with `coro-elide` after each
function's cleanup), and `coro-cleanup`. The final `early-cse`/`adce` cleanup runs after
those passes as well, so dead identity-generation loops do not reach code generation.
The default user-function inlining threshold is 20,000 lines of generated IR; larger programs
skip that pass. The scalar recursion-accounting helpers remain inlined, including with
`PYSTACHY_JIT_INLINE=0`; the recursion entry follows the user-function threshold (see
below). The precompiled runtime is not inlined into JIT code.

### The JIT runner

On Linux, `pystachy run` executes programs with Pystachy's JIT runner, [`lljit.c`](../lljit.c):
an in-process LLJIT (ORC) launcher on LLVM's C API, which replaces `lli` where it can be built.
It takes the part of `lli`'s command line that the driver uses (`-dlopen`, `-extra-object`,
`-extra-archive`, LLVM options such as `-profile-guided-section-prefix=false`, the input and the
program's arguments) and runs the program as `lli`'s default ORC JIT does: JITLink, the
process's symbols, the module's constructors in priority order before `main` and its destructors
after it, `argv[0]` the input's name and `main`'s result as the exit status. Errors go to stderr
as `lli`'s do, behind `lljit:`, with status 1. Code with debug information
(`PYSTACHY_DEBUG_LINES=1`) is registered with debuggers and profilers through the GDB JIT
interface, as `lli` registers it. The runner differs in five ways: `-O0` to `-O3` select the
level of code generation (`lli`'s ORC generates code at `-O2` whatever `-O` says), so
`PYSTACHY_JIT_CODEGEN=0` needs no `llc`; it installs none of LLVM's signal handlers, stack
printer or perf listener; the process exits with the JIT's code still mapped; and an LLVM option
that LLVM does not know is ignored rather than an error (the C API's parser reports none), so the
driver uses `-profile-guided-section-prefix=false` and `-trap-unreachable`. The latter gives
otherwise empty functions an instruction so GCC 8 can find the following function’s unwind
entry on x86-64.
Fifth, libgcc ignores an unwind entry whose start address is zero in the bytes that encode it
(it takes such an entry for a removed link-once function's), and JITLink encodes that address
in four bytes, so code at a 4 GiB boundary had no unwind entry: an exception raised through it
escaped its handler ([#1924](https://github.com/den-run-ai/pystachy/issues/1924)). The runner
registers such an unwind table section as a copy with eight-byte addresses, and any other
section as it is; `lli` does not.

The driver builds the runner at first use, as it builds the runtime: the selected toolchain's
`clang` compiles `lljit.c`, which declares the part of the C API it calls, so no LLVM headers are
needed, and links it to the `libLLVM` that the toolchain's `lli` loads (`ldd lli`; `lli --version`
gives the version, which selects the C API's variants for LLVM 18 to 20 or 21 and later). It
then runs a module of its own at `-O0` and at `-O2` (`-self-check`): constructors in priority
order, `argv`, a C library call, the exit status and a destructor. This takes about half a second.
The runner is cached beside the runtime as `lljit-<L>-<K>`, keyed by the bytes of `lljit.c` and
the files of `lli`, `clang` and that `libLLVM` (path, size and times), which `lljit-<L>-<K0>.llvm`
names with its version; a newer entry replaces the old. The driver runs the runner from a
descriptor it opens just before, so that a concurrent run that publishes another runner cannot
remove it then; one removed earlier leaves the same bitcode to `lli`. LLVM 18 to 23 on x86-64
and AArch64 Linux get the runner. Otherwise `lli` runs the program, silently: on macOS, whose
LLVM the runner is untested with; for a toolchain without a shared `libLLVM` or of another
version (and while `ldd` cannot be run); after a failed build or self-check, which is cached as
`lljit-<L>-<K>.fail` with its log, so later runs go to `lli` at once; for a cache that cannot be
written, tools that have not settled, or a runner that the run may not execute (a cache mounted
`noexec`); and with `PYSTACHY_JIT_LAUNCHER=lli`. `PYSTACHY_TIMING=1` names the outcome
(`program.jit_runner.lljit` or `program.jit_runner.lli.REASON`). Program-cache hits and misses run
no JIT; the cache's fallback uses a runner only if one was built before.

<a id="native-recursion-depth"></a>

### Native recursion depth

`sys.setrecursionlimit()` bounds the native depth: one for module execution, plus each
active call of a source function that recursion can repeat, plus each running generator
body that it can repeat ([compatibility](language/compatibility.md#errors-and-control-flow)).
The state is runtime.c's `pys_recursion_state`, three mutable words (active depth, limit,
then the native stack's floor, below) that the program's guards and the runtime's
`sys.setrecursionlimit()` share; the program module defines the guard helpers itself, even
when the JIT runs the runtime as a shared library.

Every non-generator function starts with a snapshot of the depth it was entered at
(`recursion.depth`), which its exception landings restore: callees that raised may have
left the depth higher, since the unwinder skipped their returns. Once the whole program is
built and `Gen.effects` has summarized it, `Gen.recursionscope` (`optimizations.py`)
decides which functions count. Its graph has the summaries' direct calls (`call` and
`init`, through uncounted adapters too), and from each resume or drop of a `gen[Y]`
handle an edge to every generator body that makes such handles (generators of all
functions that yield `Y` share the type). A function can be entered again while it is
active if it lies on a cycle of that graph (Tarjan's algorithm, iteratively) or reaches
`U`: code the graph does not show, such as an `icall` of a function value or a runtime
operation that calls `__eq__`, `__hash__` or `__repr__`. A body's own yields, which
suspend it, and resumes, which are edges, do not count as `U` there. Nor does a body's report
of what closing it raised (`gen.unraisable`) unless the program defines exception classes: a
built-in exception's message is rendered when it is made, and only a class of the program's
own runs code (its `__str__`) to report it. Any other function
is at most once on any native stack: counting it could change only at which call a
bounded recursion fails, never whether an unbounded one is caught, because every cycle of
calls passes through a counted function or a counted resume. A source function or lambda
that can be entered again counts; any other neither checks nor counts, and keeps its
snapshot only when one of its handlers restores it. A Callable's adapter (`@cv.N`) only
forwards to its target and never counts: a cycle through it also passes through the
function that makes the indirect call, which reaches `U`. Nor does a shared virtual
dispatch (`@vd.N`, `Gen.dispatch_call`): a cycle through it also passes through the
override it selects, a source function.

A counted function's snapshot becomes its entry, `recursion.enter`: it raises
`RecursionError` if the depth has reached the limit (before any local handler or body
code, so a failed entry belongs to the caller) and otherwise counts the frame. Each
normal return restores the caller's depth (the entry's result minus one), and its
landings restore its own active depth. Restoring after the last call also keeps LLVM's
tail-call elimination from discarding the activation. The summaries gain exactly the
entry's and the returns' effects (`R I`) instead of another walk over every operation;
`gen_effects` leaves a function's entry snapshot out of its own mask, since an
uncounted function either drops it or keeps it only beside the restorations that its
handlers already contribute. A generator body counts while it runs: its consumer enters
(`recursion.resume`, given the generator's state word) before each resume and restores the
depth it entered from after a normal resume. A failed entry raises in the consumer and
finishes the generator first (`GENDONE`, on the entry's cold path), as CPython clears a frame
whose entry exceeds the limit: its handlers do not run, and it never resumes. The pass removes that
accounting where no body of the handle's type can be entered again, and computes the
summaries afresh there. Closing a loop's generator (`gen.drop`) uses `pys.gen.drop`
unchanged, or `pys.gen.drop.counted`, which counts the cleanup as a frame and reports a
failed entry as an exception raised by closing, where a body of its type can recur. Main's
small `pys.gen.drop` keeps LLVM's coroutine elision able to inline a loop's generator. In a
program with exception handling the body saves the depth at each resume for its
handlers, since a resumed generator may have another consumer. This is the depth policy,
not an optimization, so `PYSTACHY_OPT` does not change it.

Closed recursion keeps the depth in a register. A cycle of counted source functions that
reaches no `U`, no function outside it that can be entered again (a counted function, a
body of a generator type that can recur) and no `sys.setrecursionlimit`, which compares the
depth word with the new limit, finds the word as its outermost call found it until that call
returns: nothing it runs changes the word or counts from it (an uncounted function's handlers
restore the value they read). `Gen.recursionscope` records such cycles (`Gen.rdpass`). Their typed IR keeps its entries, but neither base nor restorations, and
lowering emits each member's body as `@r.<symbol>`, whose last argument is its caller's
depth: the entry calls `pys.recursion.check`, which raises at the limit as
`pys.recursion.enter` does and otherwise returns the frame's own depth, without a store, and
calls within the cycle pass that depth to the callee's body; landings restore nothing. The
member's own symbol becomes a wrapper that loads the word and calls the body, for every
caller outside the cycle and for its uses as a value. The wrapper is `noinline`, a load and
a jump to the body: inlined, it would add a load and an argument to each caller, which in
`bench/pyperformance/regex_effbot.py` was enough for clang `-O2` to keep `Pattern._search` out
of `re.search`. Each frame counts at the same call as
with the word, tail calls included, since the depth is an argument. A function returning a
fixed tuple stays out, since `tupleret` may return its slots instead. Passing the depth
removes the repeated stores and loads of the shared word within the cycle; see the
[1 November 2026 measurements](https://github.com/den-run-ai/pystachy/blob/a2cb8a3638d715577a7ab1cd1e4a0d6b01b6cdf2/docs/reports/recursion-guard-policy.md).

For operations without exceptional successors, lowering emits `recursion.depth` and
`recursion.restore` directly as a load and a store of the depth word. `recursion.enter`
calls the module's `pys.recursion.enter`, or in closed recursion `pys.recursion.check`, and a
resume's `recursion.resume` calls `pys.recursion.resume`, whose overflow edge first marks the
generator finished; the module defines each only where something calls it. Each checks the
limit, then the stack's floor; their failure edges call the runtime's `pys_recursion_error`
or `pys_recursion_stack_error` and have cold branch weights. LLVM's ordinary inliners take those
helpers: clang `-O2` for `build`, and the JIT's inliner below its line threshold. They are
not marked `alwaysinline`, because LLVM 18's mandatory inliner computes block frequencies
for every caller it changes, which cost a large program's JIT start-up more than the call
saves (24 counted functions of `bench/smoke/text.py` added 13.8% to `opt`). The scalar
helpers, which only `pys.gen.drop.counted` and extension entries call by name, are
`alwaysinline`. The state's accesses carry depth, limit and floor TBAA tags under the
object-field root, so object field stores cannot alias it. Runtime compilation (`runtime.py`)
has no recursion accounting.

The native stack's floor ([#1015](https://github.com/den-run-ai/pystachy/issues/1015)) keeps a
recursion that the thread's stack cannot hold, under a raised limit, from overflowing it: a
counted entry or resume whose stack pointer lies below the state's third word raises
`RecursionError` as one past the limit does (`maximum recursion depth exceeded (the native
stack is nearly full)`), with the same unwinding, so `except` and `finally` run and buffered
output survives. The check reads the stack pointer with `llvm.stacksave`: `llvm.frameaddress`
would make every counted function set up a frame pointer, and an alloca's address would escape
and so keep LLVM from marking the function's calls as tail calls, which tail-recursion
elimination needs; on x86-64 the check is `cmp %rsp, floor(%rip)` and a branch to the cold
block. That is 11% more instructions for `bench/fib.py`, whose calls are all counted and tiny, 4%
for `bench/pyperformance/generators.py` and 0.2% for `regex_effbot.py` (callgrind, AOT, against
c3aaa068); uncounted calls pay nothing. `stack_floor` (runtime.c) sets the word from the thread's
stack bounds. On Linux, exec
copies the program's file name (`AT_EXECFN`) to the top of the main thread's stack mapping, just
below its last word, and `RLIMIT_STACK` bounds the mapping's size: the bottom glibc's
`pthread_getattr_np` reports too, without its parse of `/proc/self/maps` (about 20 µs and
100,000 instructions at every start, where this takes 0.2 µs). Where that does not hold (another
thread, such as an extension module's importer; a loader run as a program, `ld.so ./prog`, which
points `AT_EXECFN` at an argument; an unlimited stack, whose main thread's reaches the next
mapping below), glibc's `pthread_getattr_np` reports the bounds; macOS's come from
`pthread_get_stackaddr_np` and `pthread_get_stacksize_np`. `pys_init` calls it on the program's
thread (`@main`'s: lli's main thread under the JIT) and `pys_init_lib` on the thread that imports
an extension module, the only one that may call it. The floor lies 256 KiB above the lowest
address (512 KiB under ASan), or an eighth of the way up a stack smaller than 2 MiB. Bounds that
are unknown (musl's `pthread_getattr_np` reports only the main thread's mapped part, so only
glibc's is used) or that do not contain the current frame leave the word 0, which no stack
pointer is below; a frame that they contain but that already lies within the margin (an
extension imported deep in its thread's stack) gets the floor, so that the next counted entry
there raises and entries from higher frames are checked as usual. Extension initialization and
glibc's fallback also read `/proc/self/maps` once to locate the mapping containing the current
frame and its predecessor ([#1032](https://github.com/den-run-ai/pystachy/issues/1032)). They raise
the lower bound to the preceding mapping's end, plus Linux's default 256-page `stack_guard_gap`
when that mapping is accessible (read, write or execute). A `PROT_NONE` predecessor requires no
additional gap. This is 1 MiB with 4 KiB pages and 16 MiB with 64 KiB pages; the already mapped
stack remains usable even if the gap extends into it. Thus a host's raised stack limit or a
mapping placed before extension import cannot make the floor assume growth through that barrier.
Ordinary finite-limit program startup retains the `AT_EXECFN` path without reading maps. Failed
mapping inspection retains the platform bounds. Custom kernel guard gaps, unavailable `/proc`,
and mappings or stack-limit changes after initialization remain outside this protection. The
margin is what the deepest counted frame may still use without an entry
of its own: on Linux x86-64, raising the error and unwinding to a handler used under 5 KiB
below the floor (JIT and AOT, also with handlers or `finally` in every frame and through
generator resumes), and a `repr()` of 510 nested lists from the deepest frame (the runtime
stops at 512) about 150 KiB; the rest covers non-recursive callees and the frame of a signal
handler that runs there. No signal handler detects the floor: each counted entry compares the
stack pointer with it ([#1015](https://github.com/den-run-ai/pystachy/issues/1015)).
`tools/test_stack_floor.py` checks the floor's policy against simulated bounds and mappings,
including 4 KiB and 64 KiB pages, and runs deep recursion in JIT and AOT under a fixed
`RLIMIT_STACK`. Its extension probe also maps an obstacle before import and verifies catchable
errors and recovery under finite and unlimited host limits, with program GC stress.

`PYSTACHY_JIT_OPT=2` runs LLVM's `-O2` pipeline over the program's module in place of the JIT
tier's cleanup (inlining, `mem2reg`, `instcombine` and `simplifycfg`): loop optimizations,
vectorization and an inliner without the `PYSTACHY_JIT_INLINE` budget, as an AOT build gets, but
over the program alone, since this tier still calls the precompiled runtime. Optimizing costs time
at each launch that only a program whose loops run long enough repays, so the default stays `1`
([#430](https://github.com/den-run-ai/pystachy/issues/430); measurements in
[performance](performance.md#start-up-and-memory)). Coroutines are lowered by the pipeline itself,
and the allocator's late inlining (`JITLATE`) follows it as before.

`PYSTACHY_JIT_CODEGEN=0` selects `-O0` code generation. This can reduce startup for large
programs, but the generated code can run slower. The default (`2`) keeps ORC's own level of code
generation, `-O2`. The [JIT runner](#the-jit-runner) generates the code at the level selected
(`-O0`). `lli`'s ORC ignores `-O` and generates code at LLVM's default level, so for `0` with
`lli` the driver runs the selected toolchain's `llc -O0` on the cleaned-up module, in
position-independent code for ORC's JITLink, and `lli` links that object (`-extra-object`) as it
links the runtime's. Neither the runner nor these tools are given a CPU, and no function names
one: all generate code for the default CPU of the runtime's target triple, which the module
carries. ORC runs only an IR module's constructors, so `lli`'s main module then holds the
program's target and, with the shared runtime library, the constructor that hands it the
program's callbacks (`OBJHOOKS_MAIN` in `lower_module.py`). `llc` is one more process, which tiny
programs notice (`program.jit_codegen` in the [stage timings](#compiler-stage-timings)). This
choice keeps the IR cleanup and inlining pipeline, except that it splits critical edges last, for
the runner's `-O0` and `llc`'s alike: LLVM's `-O0` PHI elimination (seen in 18, 20 and 23)
otherwise lowers a landing pad's PHI with the copies of an identical PHI in the call's normal
successor, which follow the call, so an `except` clause read values that its loop never set or
had changed since. `make jitprobe` runs `tests/programs/exceptions/exc_handler_loop_values.py` in
both modes, under the runner and under `lli`. The choice bypasses the
[program cache](program-cache.md) and does not affect `build` or `ext`.

The [native program cache](program-cache.md) is enabled by default for supported
native Linux CLI runs. Validated hits execute a previously linked JIT-tier
program without rerunning the frontend or LLVM. `PYSTACHY_PROGRAM_CACHE=0`
disables it; unsupported configurations use ordinary compilation.

`build` links a precompiled runtime ([#706](https://github.com/den-run-ai/pystachy/issues/706),
`aot_runtime.py`). The cached runtime bitcode, linked to a definition of `pys_plain` and
optimized again with `-O2`, is compiled once to an object that every executable links, and each
program is optimized with clang's `-O2` pipeline against an interface of the same module. The
interface holds as `available_externally` definitions, which LLVM may inline and never compiles,
the bodies of runtime functions of up to 200 instructions and of functions that switch on a
parameter, whose calls with a constant selector cost only the selected case; it declares the
rest. The module's local symbols become hidden symbols of the object under their own names, so
an inlined body and the runtime's own code share one definition of each static. The
executable's link keeps the runtime code the program reaches (`--gc-sections`, `-dead_strip`
on macOS). The object, the interface and the late step's module (below) are cached beside the
runtime as `.aot0.*` or `.aot1.*` and built by the first `build` that may publish them, in about
5 seconds; `opt`'s `name-anon-globals` first names the unnamed globals that UBSan's checks add. A
build with AddressSanitizer, a runtime built for one run alone or a failed step instead links the
needed part of the runtime bitcode into the program's module and optimizes and compiles them
together, as every `build` did before. A failed step leaves `.aot0.fail` or `.aot1.fail` with
the tools' messages, and later builds of that runtime do not try again.

`pys_plain` is 1 when no module opts in to dynamic `Any` or promoting ints and no variable,
field, result or item annotated `object` holds a value, else 0. The runtime
tests it (`opt_in()` in `runtime.c`) only on paths that values of those opt-ins lead to: ints
past 64 bits in containers, promoting ints and list identity companions, which only those
opt-ins (and `object` storage's Dyn boxes) create (every list operation that keeps a companion in step tests it first). For a
plain program those paths become traps, and `-O2` drops static helpers that have no remaining
caller, from the `.aot1` runtime (or the program's module). Explicit `mpz` users retain the
helpers they need. The reusable runtime cache still contains all features. `make aotprobe`
checks retained symbols and output for plain programs, direct opt-ins and imported opt-ins, and
that a plain program's list store writes no companion. The JIT tier's precompiled runtime and
`ext` keep the runtime's weak definition, 0. `ext` builds a shared CPython module with its
boundary wrappers; see the [FFI guide](ffi.md).

Both precompiled objects, the JIT tier's (which the program cache's executables and the shared
library link) and the AOT tier's, start each loop that LLVM aligns on a 32-byte boundary
(`-falign-loops=32`; LLVM's default on x86-64 is 16), for about 2% more code. Where a hot loop
lies otherwise moves its speed with unrelated changes to the runtime, which paired benchmarks
of a runtime change then report as its cost or gain. The alignment narrows that, not always:
it is a placement change itself (the [measurements](../bench/runtime_alignment/README.md)).
`PYSTACHY_CFLAGS`, which follows it, can set another. Program code, an extension module and an
AOT build without the precompiled runtime keep LLVM's default.

Compiled code gets its objects and fixed tuples that hold no reference from `pys_new` (the
`allocelide` optimization, [#1017](https://github.com/den-run-ai/pystachy/issues/1017)): those
whose every word is a 64-bit `int`, a `float` or a `bool` by the compiler's types (a class's
fields, inherited and hidden ones included, and a tuple's items; lowering's `alloc_call`). A
class attribute that the class body declares takes a slot of its type in each object, so
`ZERO: "Vector" = None` makes a vector of floats hold a reference.
Each call is marked `allockind("alloc,zeroed") allocsize(0)`, so LLVM deletes an allocation
whose object nothing keeps, after inlining has shown that. Every other object and tuple comes
from `pys_alloc`, as without `allocelide`: one that holds a reference, a promoting int's `Mpz`
word or a numeric identity companion. The marked call's object is `noalias`, so LLVM forwards
the loads of its fields across calls, and can then delete it, or leave its address dead, while
the program still reads those fields. The conservative collector would then miss what it
holds: a weakly referenced object it held could be cleared, a file it held closed, an
`ffi.track` reference released. An object that holds no reference keeps nothing alive, so
deleting it changes no other object's lifetime. A deleted allocation starts no collection,
though: it counts toward neither the collector's threshold nor `PYSTACHY_GC_STRESS`'s, so the
collections that clear weak references, close dropped files and release `ffi.track` references
can come later than without `allocelide`. `runtime.c` keeps `pys_new` out of line so that
`-O2` still sees those calls. Each surviving allocation then gets the allocator's fast path
back: `build` optimizes the linked module to bitcode, and one `opt` run then inlines `pys_new`
into the calls that are left (with the precompiled runtime, from the late module, which brings
`pys_new`'s body back after `-O2` dropped the interface's bodies; `elim-avail-extern` then drops
them again). Its `forceattrs` passes first swap `pys_new`'s `noinline` (and the
`optnone` of a runtime compiled at `-O0`) for `alwaysinline` (the driver's `LATE_INLINE`), then
`always-inline` inlines it. There are two (`LATE_PASSES`): LLVM 23 adds a forced attribute before
it removes one and no longer adds `alwaysinline` beside `noinline` or `optnone`, so its first
pass only removes them. Clang then compiles the module without optimizing it again.
`ext` does the same between its `opt -O2` and its compilation. A module without `pys_new`
keeps the single `clang -O2 -c` step. The JIT tier, which never inlines the shared runtime,
puts its own copy of the fast path for sizes below 136 bytes in the program's module (`lower_module.py`'s `JITFAST`): calls of
`pys_new` and `pys_alloc` stay calls (`noinline`) through its cleanup pipeline, which deletes
what instcombine can prove unused, and the same last `forceattrs` and `always-inline` passes
then inline the calls left. Each pops the runtime's free list of its class (`pys_fl`, a
constant slot once inlined) and calls `pys_gc_slow` for everything else. The runtime's own code
(`runtime.py`) and generator frames call `pys_alloc`. `make aotprobe` checks that
objects that never escape compile to no allocation, that objects a list keeps do,
that a build with `PYSTACHY_CFLAGS=-O0` still takes the late step, and that an object and
a tuple that hold objects come from `pys_alloc` and keep those alive through collections.

The optional-local part of `unionslots` also recognizes a plain scalar dictionary
`get(key)` whose default is `None` and whose result goes into one private local.
The local must only be checked for presence and read as a number. The lookup
runs once, including its key's hash/equality callbacks; the payload is captured
immediately by `pys_dict_val_or_zero`, which avoids reading the miss index.
Presence and scalar bits then stay in local slots, removing the temporary box.
The bounded prototype retains boxing for copied, returned, identity-observed,
phi-produced and generator values, non-`None` defaults, and every program with a
dynamic-`Any` or promoting-int opt-in. `PYSTACHY_OPT=-unionslots` retains the old
path. Eliminating an allocation can delay a threshold-triggered collection, as
with `allocelide`; this does not establish a general lifetime analysis.

Cached runtime artifacts depend on the runtime sources, included Ryu files, compiler,
LLVM tools and compilation flags. Changes invalidate the relevant cache. Builds use private
temporary files and publish reusable artifacts only after checking their inputs stayed stable.

On Linux, `PYSTACHY_RUNTIME_C_CACHE=1` additionally caches default-flag C runtime
bitcode across compiler producers (for example, bootstrap stages). On a combined
runtime miss, clang preprocesses the captured runtime sources and headers; those
exact bytes, resolved clang/assembler identities and recipe determine the C entry.
Changes in `runtime.py`, a part it names or compiler identity still rebuild the combined runtime.
Custom C flags, preprocessing warnings and temporary paths in expanded C strings
use the ordinary build. Readers validate private copies; incomplete or malformed
entries rebuild. Publication is atomic and best effort, retaining one C entry per
tool pair. This opt-in does not change the existing combined-cache hit contract or
cache headers independently on those hits. Cache directories must remain trusted
local storage; no shared-cache trust or additional platform support is implied.

<a id="profile-guided-builds"></a>

### Profile-guided builds

`build` can optimize an executable with a profile of its own runs, in three steps:

```sh
PYSTACHY_PROFILE_GENERATE=prof pystachy build app.py -o app-profiling
./app-profiling typical-input        # each run writes prof/default_*.profraw
llvm-profdata merge -o app.profdata prof/*.profraw
PYSTACHY_PROFILE_USE=app.profdata pystachy build app.py -o app
```

The settings give clang's `-fprofile-generate=DIR` and `-fprofile-use=FILE` to the one step
that runs LLVM's passes over the program's module: the program with the precompiled runtime's
interface, or with the part of the runtime it needs where `build` links no precompiled runtime.
So the profile also covers the runtime code inlined into the program; the generating build's link
takes the flag too, for LLVM's profile runtime. The runtime's own build, and the precompiled
runtime made of it, take neither: its modules are compiled apart, each would carry the module
flag that a profile adds, and LLVM refuses to link two. `llvm-profdata` must be the toolchain's own, since the raw format follows LLVM's version.
Only `build` reads the settings.

Generator functions are left out of the profile (`noprofile`, which the generating build adds
to each): LLVM 18 aborts where it applies a profile to one, so they are compiled as without a
profile, and the code that calls them is still profiled. A profile is used only where the
program has not changed since it was made: LLVM compiles a function whose code differs without
it, and warns.

### Compiler stage timings

Set `PYSTACHY_TIMING=1` to emit tab-separated stderr records with a monotonic
elapsed duration in seconds:

```text
pystachy-timing<TAB>stage<TAB>elapsed-seconds
```

Frontend phases are `load`, `prepare`, `discover`, `analysis`, `optimize`,
`finalize` and `lower`, prefixed with `program.` or `runtime.`. `program.attempt`
includes one inference attempt; retries repeat phase names, all but `load` when they
reuse the loaded program. `program.frontend`
contains all attempts. Runtime lookup, frontend, LLVM build, code generation and
shared linking are separate records, as are the precompiled AOT runtime's
specialization, split, code generation and interface (`runtime.aot_*`). AOT also
reports LLVM linking, optimization, late allocator inlining, code generation and
executable linking; a program without allocator calls combines optimization and code
generation. Extension backend work
is one record. Failed commands retain their status and report elapsed time;
a frontend failure can omit unfinished phases.

The Wasm backend (`tools/wasm_from_source.py`, which code mode runs built as Wasm) reports
`program.wasm`, its whole time, after its phases, each summed over the program's functions:
`program.wasm.convert` (typed IR to the emitter's module), `program.wasm.prepare`,
`program.wasm.liveness` (the values kept across calls that can collect), `program.wasm.structure`,
`program.wasm.code`, `program.wasm.colors` (locals shared by values whose lifetimes do not meet),
`program.wasm.encode` and `program.wasm.collector`, its safe points. The other phases leave the
safe points out: in the compiler built as Wasm, which collects only there, that separates
collecting from the rest. `program.wasm.reemit` holds the second emission of functions that
need one, whose phases are also counted in theirs. Reading the clock around each safe point
costs time: in the compiler built as Wasm, compiles that import `re` or `logging` took 10 to 20%
longer. `bench/startup/codemode_compile.mjs --stages` prints the medians of all records for code
mode snippets.

`driver.total` ends when compilation finishes. For `run`, `driver.prepare_run`
ends before execution and excludes application execution and ORC's code generation in
the JIT runner or `lli`. `program.jit_runner.lljit` or `program.jit_runner.lli.REASON`
names what runs the program (the [JIT runner](#the-jit-runner), or `lli` and why), and
`runtime.jit_launcher_build` the runner's first-use build. The runner adds its own records
after `driver.prepare_run`: `program.jit_load` (reading the bitcode) and `program.jit_codegen`
(ORC's code generation and linking). With `lli` and `PYSTACHY_JIT_CODEGEN=0`,
`program.jit_codegen` is `llc`'s, within `driver.prepare_run`. A program-cache hit reports
lookup and preparation only. Set
`PYSTACHY_PROGRAM_CACHE=0` to measure ordinary JIT preparation. Totals contain
smaller intervals: do not add nested records together. Timing leaves stdout IR
unchanged and reads no clock when disabled.

<a id="bootstrap"></a>

## Bootstrap validation

CPython runs the compiler as stage 0. That compiler builds stage 1, and stage 1 builds stage 2.
The bootstrap checks that all three emit identical LLVM IR for the compiler and `runtime.py`.
This fixed point catches disagreements that affect self-compilation; differential tests
provide the broader behavior check. See [testing](testing.md) for the commands.

Stage 2's own `ir` of the compiler must also infer its types in one attempt
(`tools/self_compile_once.sh` counts its `program.attempt` records). A restart runs every frontend
phase on the whole program again, so a variable, field or return that holds two types in the compiler's source can
double every self-compilation. `python3 tools/inference_restarts.py [PROGRAM.py]` runs the hosted
compiler and names each restart's kind, the error that raised it and the joins it found; rename or
annotate what it names. Its `--record` and `--compare` modes do the same for the corpus
([inference restarts](testing.md#inference-restarts)).

`pystachy build FILE.py -o EXE --emit-ir RAW.ll` retains the same raw module that
`PYSTACHY_DEBUG_LINES=1 pystachy ir FILE.py` emits, with the build's line tables (none with
`PYSTACHY_DEBUG_LINES=0`), without another frontend invocation. It excludes the
AOT-only `pys_plain` marker and subsequent LLVM optimization. The IR file is replaced
only after a successful native build; a failed build preserves an earlier IR file.
The IR path must differ from the source and executable, including symbolic and hard
links. The executable and IR are separate outputs: a later IR publication failure
reports an error but does not roll back the executable. They are not an atomic pair.
`make` uses these retained modules for its first two compiler witnesses; the final
compiler and all three runtime witnesses still run separately.

Experimental `make BOOTSTRAP_AOT_OPT=1` selects `-O1` for the temporary stage-1
compiler's ordinary AOT program optimization and code generation. `0` also selects
an experimental tier; the default is `2`. Stage 1 always builds the final compiler
with `PYSTACHY_AOT_OPT=2`, and both compiler and runtime fixed-point comparisons
remain required. This setting does not change runtime compilation, JIT or extension
tiers. `PYSTACHY_CFLAGS` retains its existing precedence, including an explicit
`-O0` override. Use a clean build when changing the Make setting; Make does not
track variable values as dependencies. Lower tiers are not yet qualified for
general application use; full tier coverage and final-compiler performance evidence
are required before promotion. `make verify` keeps the standard tier.

## Environment variables

| Variable | Effect |
|---|---|
| `PYSTACHY_LLVM` | Override the LLVM tool directory (defaults: Linux 18, macOS 20; Linux also [19 to 23](install.md#other-llvm-releases)); standard apt/Homebrew locations are discovered before falling back to `PATH` |
| `PYSTACHY_HOME` | Directory holding the runtime and `lib/`; set by the installed launcher |
| `PYSTACHY_CACHE` | Runtime and program cache directory; checkout default is `build/`, installed default is `${XDG_CACHE_HOME:-$HOME/.cache}/pystachy` |
| `PYSTACHY_PATH` | Additional import directories, separated by `:` |
| `PYSTACHY_LIBPYTHON` | The CPython 3.12+ shared library that a program importing `pyobj` [embeds](ffi.md#calling-cpython) |
| `PYSTACHY_RUNTIME_C_CACHE=1` | Opt in to Linux default-flag C-runtime bitcode reuse across compiler producers; `0` (default) disables it |
| `PYSTACHY_CFLAGS` | Extra clang flags for runtime compilation and AOT linking; part of the cache key |
| `PYSTACHY_AOT_OPT=0\|1\|2` | Experimental ordinary `build` program optimization/codegen tier; `2` is the default. Runtime compilation, raw IR, JIT and extensions keep their existing tiers. `build -O0`, `-O1` or `-O2` sets it for one build, over the environment. Use `make BOOTSTRAP_AOT_OPT=1` for the temporary bootstrap stage only. |
| `PYSTACHY_PROFILE_GENERATE=DIR` | Make `build` write an executable that records a raw profile in `DIR` each time it runs; see [profile-guided builds](#profile-guided-builds) |
| `PYSTACHY_PROFILE_USE=FILE` | Make `build` optimize with the indexed profile `FILE`; not together with `PYSTACHY_PROFILE_GENERATE` |
| `PYSTACHY_DEBUG_LINES=0\|1` | Deterministic Python file, function and instruction line metadata in LLVM IR, which executables keep as DWARF line tables; no local variable descriptions. Unset, `build` and cached `run` give the program's functions line tables, which [tracebacks](#errors-and-cleanup) read, and `ir`, JIT code and `runtime.py` have none; `1` gives all of them line tables; `0` gives none. `build -g` sets `1` for one build. Part of the runtime and program cache keys. See [source attribution](../bench/source_attribution/README.md) for JIT and profiler limits. |
| `PYSTACHY_TIMING=1` | Print monotonic compiler [stage durations](#compiler-stage-timings) to stderr; nested totals overlap |
| `PYSTACHY_IRCHECK=0\|1\|warn` | The compiler [verifies the typed IR](typed-ir.md#validation) of a program: unset, each function after analysis and once more as it is lowered where a later stage changed it. What the verifier finds then ends the compilation, once it has its result, as an error that names the function, says that the check is the compiler's own and asks for a report. `warn` verifies the same way and makes a finding a warning on stderr: the program compiles as it does without the check, and is not cached. `1` verifies after each pass that changed a function, makes a finding an internal error, reports an internal error or compiler exception that a [trial](#frontend-and-specialization) meets instead of compiling without the trial, and verifies `runtime.py` too; `0`, or any other value, turns the check off |
| `PYSTACHY_IRFX=1` | Print function effect summaries to stderr |
| `PYSTACHY_DYNAMIC_ANY_FALLBACK=1` | Compile a module whose code is rejected again with [dynamic `Any`](dynamic-any.md#falling-back-to-dynamic-any), then with its untyped `json.loads()` results as `Any` values, each with a warning; bypasses the program cache |
| `PYSTACHY_OPT_IN` | Opt every module of the program in, as if its source began with the comments: `dynamic-any`, `python-int` or both, comma-separated, adding `lib` for Pystachy's own `lib/` modules; see [opting in a whole program](dynamic-any.md#opting-in-a-whole-program). Bypasses the program cache |
| `PYSTACHY_OPT` | Disable named optimizations with `-name`, comma-separated, or all with `-all`; see [IR passes](typed-ir.md#optimizations) |
| `PYSTACHY_JIT_INLINE=N` | IR-line threshold for JIT user-function inlining, including the recursion entry helper; `0` disables it (the scalar recursion helpers remain inlined) |
| `PYSTACHY_JIT_OPT=1\|2` | `1` (default) runs the JIT tier's cleanup over the program; `2` runs LLVM's `-O2` pipeline in its place, which takes longer at each launch (no `PYSTACHY_JIT_INLINE` budget applies) |
| `PYSTACHY_JIT_CODEGEN=0\|2` | `0` generates the program's code at `-O0`: the JIT runner's `-O0`, or `llc -O0` for `lli`'s ORC to link; `2` (default) keeps ORC's level |
| `PYSTACHY_JIT_LAUNCHER=auto\|lli` | What runs `pystachy run`'s programs: `auto` (default), Pystachy's [JIT runner](#the-jit-runner) where it can be built, else `lli`; `lli` always `lli` |
| `PYSTACHY_PROGRAM_CACHE=0` | Disable the default Linux native [program cache](program-cache.md); unset, empty or `1` enables it where supported. Its [settings](program-cache.md#settings) section lists the variables that key or bypass it |
| `PYSTACHY_PROGRAM_CACHE_TRACE=1` | Print cache decisions and frontend entry to stderr |
| `PYSTACHY_PROGRAM_CACHE_INPUTS` | Additional files whose changes invalidate the program cache, separated by `:` |
| `PYSTACHY_GC_STRESS=N` | Collect every N allocations |
| `PYSTACHY_GC_STRESS_PROGRAM=N` | Apply the stress interval to the program run by JIT or the test runner, separately from its compiler |
| `PYSTACHY_GC` | `off` disables collection; `stats` prints a summary at exit |
| `PYSTACHY_GC_MIN=N` | Make the allocation window between collections at least N MiB (1 to 2<sup>20</sup>) instead of 32: more memory for fewer collections, or the reverse ([#650](https://github.com/den-run-ai/pystachy/issues/650)). Pointer-free large objects can still start a collection sooner (see [start-up and memory](performance.md#start-up-and-memory)) |
| `PYSTACHY_JOBS` | Parallelism for the test runner and IR tools |
| `PYSTACHY_CASE_TIMES=FILE` | The test runner appends each case's milliseconds to `FILE` as it finishes, from which `tools/case_weights.py` balances verification's shards; `tests/verify.sh` sets its own |

For AddressSanitizer builds, set `ASAN_OPTIONS=detect_stack_use_after_return=0`: its fake stack
is outside the collector's scanned stack. `PYSTACHY_CFLAGS=-fsanitize=address` instruments
the C runtime and generated `runtime.py` code before caching. AOT builds and extension modules
also instrument generated user functions, separately before linking the already-instrumented
runtime; the final link adds the sanitizer runtime. `ir` and `build --emit-ir` still emit the
original frontend IR, before sanitizer attributes and instrumentation. JIT currently instruments
the runtime only. For Linux JIT, preload the matching ASan shared runtime into the JIT runner or `lli`, for example
`LD_PRELOAD=$(clang -print-file-name=libclang_rt.asan-x86_64.so)` on x86-64. The compiler's
LLVM toolchain must match that library. Small managed objects still share allocator arenas,
so this is not complete managed-object bounds or reclaimed-memory coverage. UBSan continues
to instrument C only.
