<a id="a-typed-ir-for-pystachy"></a>

# Typed intermediate representation

Pystachy's typed IR sits between frontend discovery and LLVM lowering. It gives control flow,
runtime calls, effects and exception handling explicit representations shared by JIT and AOT.
The implementation lives in the [compiler components](../src/README.md):
[IR records](../src/pystachy_compiler/ir.py),
[verification and effects](../src/pystachy_compiler/ircheck.py),
[stage orchestration](../src/pystachy_compiler/pipeline.py),
[optimizations](../src/pystachy_compiler/optimizations.py) and
[LLVM lowering](../src/pystachy_compiler/lowering.py).
The original proposal and measurements are retained in the [historical design](https://github.com/den-run-ai/pystachy/blob/06e3ad5d08514ba31fb231fe4636a962fe6578e3/docs/archive/typed-ir-design.md).

<a id="summary"></a>
<a id="1-why"></a>
<a id="11-one-walk-six-jobs"></a>
<a id="12-what-it-costs"></a>
<a id="2-goals-and-non-goals"></a>
<a id="38-the-end-state"></a>

## Status

The IR, effect summaries, list/dict optimizations and table-driven exception lowering are
implemented. Optional values, closures and constructor-inferred class templates are also
implemented; their language rules belong in the [language guide](language.md).

The separation is partial. `Gen` still resolves, types, folds and specializes code while
building IR. Every function instruction is a registered typed operation, including
arithmetic, internal storage, closure pointers and runtime byte accesses. There is no
`raw` instruction or instruction-text builder. Module declarations, constants and ABI
wrappers are serialized by the LLVM backend. This completes instruction coverage for the
LLVM backend. A [WebAssembly backend](../wasm/README.md) compiles a program from
its finalized typed IR or its module [text](#text-form), refusing by name what it does not
lower yet, and dynamic `Any` values are a [prototype](dynamic-any.md) that a module opts in to.

<a id="4-passes"></a>
<a id="41-the-pipeline"></a>
<a id="42-lexical-resolution"></a>
<a id="43-declarations"></a>
<a id="44-elaboration-typing-folding-and-instantiation"></a>
<a id="46-lowering"></a>
<a id="47-what-in-gen-becomes-what"></a>
<a id="5-how-the-hard-parts-map"></a>
<a id="51-templates"></a>
<a id="52-empty-container-placeholders"></a>
<a id="53-static-folding"></a>
<a id="54-deferred-errors"></a>
<a id="55-definite-assignment"></a>
<a id="56-module-init-defaults-and-none-arguments"></a>

## Pipeline

The loader produces qualified modules. `Gen.program` then runs these explicit
stages in order, for both ordinary programs and `runtime.py`:

| Method | Input and completed contract |
|---|---|
| `prepare_program(modules)` | Qualified modules become a `PreparedProgram` with declarations, class records, normalized aliases and flow-marked top-level statements. |
| `discover_program(prepared)` | Reachable functions, module initializers, specializations and helpers produce typed `IFn` bodies. C declarations become validated ABI plans with their dependencies registered. Empty-container holes resolve as types become known; a pending inference retry prevents completion. |
| `analyze_program()` | Callback versions and the function index are complete. Effect summaries and the recursion policy precede requested typed-IR verification. |
| `optimize_program()` | Enabled typed-IR passes run under their existing prerequisites, preserved facts and invalidation contracts. Exception regions remain in pre-lowering form. |
| `finalize_program()` | The [keeps of bound locals](#binding-lifetime), required exception edges, tuple-return ABI decisions and the key kinds of holes (`Gen.key_kinds`) are ready for the backend, which asks the frontend nothing. Runtime-module and CPython-export admission checks have passed. Function bodies, ABI plans and representation tables remain available for inspection, and print as a module that [compiles](#text-form). |
| `lower_program()` | The finalized program becomes an `IRModule` ([`ir_module.py`](../src/pystachy_compiler/ir_module.py)): its functions and the tables [lowering reads](#lowering-state), with LLVM state of its own. Lowering takes the module, not `Gen`. Each function's layout reads first become machine operations (`IRModule.machine_ir`, see [machine lowering](#machine-lowering)). Function, adapter and module lowering serialize LLVM. Function bodies are consumed; summaries remain available. |

`Gen.typed_program(modules)` runs through finalization without calling
`lower_program`. This is an internal, attempt-local boundary for tools that need
the whole finalized typed program before function/module LLVM lowering. `Gen.program`
preserves the ordinary complete-compilation entry point by calling both.

The driver's `compile_program(path, source, dirs, ext)` returns LLVM text for
the native CLI, JIT and AOT. A caller supplying `backend=emit` receives the
concrete return type of `emit(gen)`. The driver calls it with the current
attempt's finalized functions and module tables. A backend can read those
records and return its artifact directly. If it declines a feature, it can
call `gen.lower_program()` once, while the records are still intact, to use
LLVM in the same attempt. Inference retries discard the attempt. Emitters
should publish bytes, files or diagnostics only after `compile_program` returns.
The [Wasm source compiler](../tools/wasm_from_source.py) returns either module
bytes or a named refusal carrying optional fallback LLVM text.

`PipelineState` enforces the stage order. It rejects premature or repeated
lowering, repeated stages, and attempts to continue a stage that failed or
requested an inference retry. `PreparedProgram` borrows the loaded ASTs and is owned
by the generator that prepared it; another generator cannot discover it. Every retry
gets a fresh generator. It reuses the loaded program once the driver has undone the
earlier attempt's logged writes to it ([frontend](internals.md#frontend-and-specialization)).
These guards do not
make a generator reusable, concurrent or independent of process-global state.
Consumers must not mutate retained IR or configuration between stages.

The stage names describe real orchestration boundaries, not a sequence of
independent semantic passes. Preparation and discovery still combine resolution,
typing, representation selection and specialization, and can compile required
declarations lazily. The retained program contains native ABI decisions, symbol
names and target-specific constant expressions; it is not a portable semantic IR
or a standalone compatibility-checking API. C adapter instructions and external
declarations are serialized only during lowering. Their attempt-owned plans copy
the admitted signatures and conversion policy, so serialization does not revisit
ASTs, register dependencies or read changing dynamic/integer policy.

The compiler verifies IR before the passes and after transformations (`PYSTACHY_IRCHECK`, see
[validation](#validation)). Function effect
summaries remain available after the rest of the function's IR is released.

The hosted [inspection prototype](compiler-inspection.md) captures those live
stages, function signatures/effects and per-pass diffs in one compilation. Its
JSON report also retains terminal diagnostic locations, specialization notes and
each attempt's stage completion sequence. Finalized snapshots and representation
tables are copied before lowering consumes their source records. Existing
[Lean checks](../tools/lean_boundary/README.md) check selected guard and storage
properties of those snapshots; stage ordering does not establish semantic
equivalence, alias lifetime, collector correctness or LLVM correctness.

For a consumer that needs only those retained functions, inspection supports
`--stop-after finalize`. It uses the ordinary driver's fresh-attempt retry rules,
marks LLVM output as skipped and publishes the same finalized snapshot as a full
inspection. `--typed-after-only` independently controls how many snapshots and
pass records are collected.

Module declarations follow the same boundary. Globals retain native types in `Val`
records; `Data` records retain string bytes, constant tuples' slots, callable
code/environment references, exception descriptor references and classes' reflection
records with their name and field
tables (see [reflection](internals.md#reflection)). `lower_module.py` alone selects their LLVM layouts,
GC root tables and entry points. It also owns native C ABI adapters, CPython extension
wrappers and object dispatch tables; these backend stubs do not enter the optimization
IR as opaque instructions. `llvm_abi.py` contains declaration and byte-escaping
serializers shared with runtime ABI checks. The runtime signatures and concrete
C layouts are unchanged.

Static folding and template instantiation remain frontend responsibilities: an unselected
static branch need not be type-checked. The [typing](language/typing.md) and
[module](language/modules.md) references cover those semantics; the IR does not replace them.

<a id="3-the-ir"></a>
<a id="31-data-structures"></a>
<a id="32-types"></a>
<a id="33-operands-and-constants"></a>
<a id="39-an-example"></a>
<a id="57-objects-descriptors-and-the-object-protocol"></a>
<a id="75-classes-as-templates-m2-7"></a>
<a id="76-dynamic-values-m4-9"></a>

## Representation

| Class | Holds |
|---|---|
| `Val` | An operand's spelling (`v`) and canonical static type (`t`) |
| `Ins` | An operation, result type, immediate data, typed operands, result numbers, labels and source line |
| `Blk` | A basic block's label, instruction list and enclosing exception handler |
| `Loop` | Loop shape, sequences and indices used by loop optimizations |
| `Try` | The source-level shape of a try statement; LLVM lowering uses block handler metadata |
| `IFn` | Function signature, parameter indices, entry slots, blocks, loops, handlers and effect summary |

`IFn.build` holds what the frontend keeps of a body while it builds it: lazy field locals,
numeric identity tracking and exception-binding indexes (`FnBuild` in
[symbols](../src/pystachy_compiler/symbols.py)). No pass, analysis or lowering reads it.

Types are canonical strings, such as `list[int]`, `dict[str,int]`, `opt[str]` and
`union[int,str]`; `exc` is an exception, `exctype` its class (the exception itself, as a
context manager's `__exit__` takes it), and `opt[exc]` and `opt[exctype]` use null for `None`. A closed union is an immutable pointer to a program-wide
type tag and an eight-byte payload slot; `opt[union[...]]` uses null for `None`.
Mixed scalar/list/dict unions store the original container pointer in that slot;
unboxing never copies a container or changes its element storage type.
Truth and string conversion select a typed member operation. Runtime `U` descriptors
describe mixed members for representation/formatting and builtin-value equality.
Equality resolves both operands' descriptors independently, including optional boxes
and nested union payloads; it never guesses container element storage from the first
descriptor character. Original container identity shortcuts shared descendants.
User callbacks are excluded from this paired-descriptor equality path.
Native reference unions keep the original object/file pointer in that payload;
their method calls dispatch by member tag. Narrowing checks the tag before reading
the concrete payload.
In a module that opts in to [dynamic `Any`](dynamic-any.md), `dyn` is a pointer to an immutable
box of a `DynType` pointer and an eight-byte payload, which is a number's bits or a reference's
own pointer. `dyn.type` reads the `DynType` (type `dyntype`), and `dyn.payload` reads the payload
as the static type its `s` names. With `PYSTACHY_IRCHECK=1`, the stock verifier
additionally requires every reachable payload read to find only tags whose boxes
have that type's payload layout: for an `int` read, an `int` or `bool` tag (a
bool's payload is its int value, while a wide int's box and None's hold none); for
a class read, the tag of the class, of a subclass or of a class that takes it as
its role; for any other, the `DynType` of the type's boxes. It reads the tags from
the program's `DynType` constants and rejects a read of a type no `DynType` holds.
Neither instruction has a memory effect, since a box never changes. A box in a container slot
is descriptor `A`, which runtime walks follow
through the box's own `DynType`, and a boxed function is `Z`; runtime calls whose descriptor
holds an `A` have every effect, as an `O` does.

Identity comparisons use a separate pure `dyn.raw` operation: its empty `s` claims no
Python type, and its `%slot` result is only opaque payload bits. With
`PYSTACHY_IRCHECK=1`, those bits may appear only as a `bits` [cast](#casts) to an `int`, which
only a direct integer `==` or `!=` may read; no arithmetic, pointer conversion, store, call,
phi or select may consume them, and the operation's internal address cannot escape. This distinguishes a
float's or reference's identity bits from a typed integer extraction while keeping
the same LLVM loads. A live, non-null box remains a frontend obligation. The result
does not establish that its source has any particular dynamic type.

The builtin guard proof uses the actual typed-IR control-flow graph. A function's
tags are the `DynType`s its tests and reads name, with an open unknown-tag case for
every other one, a wide int's or a runtime iterator's among them. Its tests compare
a box's `DynType` with a `DynType`, compare with zero the result of `pys_dyn_isa` or
`pys_dyn_role_isa`, which follow bases and admit None for a class, or switch on the
class number a `DynType` holds, as class dispatchers do. It follows copies, private scalar slots, boolean
conditions, simultaneous phis, selects, joins and loop backedges to a fixed point.
It checks exception and cold-check edges as well as normal flow. Rebinding loses
the old slot's facts while preserving earlier SSA copies. A slot whose address
escapes receives no memory facts; calls retain facts only for immutable box
values and nonescaping private storage. Globals, fields and container reloads
cannot borrow an earlier load's guard. Unrelated functions bypass this analysis.

This compiler check is not a Lean proof. It does not prove null/lifetime safety,
runtime tag/layout correctness, the `DynType` constants it reads, SSA
well-formedness, identity preservation, GC or LLVM lowering. Its negative tests
include forged guards, overwritten bindings, unguarded joins, saved loop
conditions that refer to a previous phi value, a class test that admits None, a
base's test before a subclass's read and a switch on another box's class number.
A bounded model compares its verdicts on class tests and dispatch with a concrete
interpreter. [A test](../tools/test_typed_dynamic_tables.py) checks the runtime facts
it copies (DynType kinds and flags, builtin DynTypes, the class number field and
constant boxes) against runtime.c, as it does the Lean bridge's.

In a module that opts in to [promoting ints](python-int.md), an `int` value is `int+`, an LLVM
`{i64, ptr}`: the 64-bit value and a null pointer where it fits, else 0 and the value's immutable
digits. `big.make` builds one from an `int` and a `%ptr`, and `big.lo` and `big.hi` read its two
words; none has a memory effect. Container slots and unions hold `int`. A fixed tuple holds an
`int+` item in the item's own slot, the value where it fits, but -2\*\*63 (`TSLOT_BIG`) for one
past 64 bits and for -2\*\*63 itself, whose pointer (null for -2\*\*63) is then in slot `n + i`
past the `n` items: a `tuple.load` or `tuple.store` whose `k` is that slot and whose `s` is
`int+` reaches it (`tslots`, `hislot`), and a read of it is guarded by its item's slot
(`big_item`). Descriptors give such an item as `i`: such a tuple reaches the runtime narrowed
(`to_slot`), and its `repr()`, comparisons and `hash()` are compiled item by item.
An `Ins` uses only the fields its operation needs, and every op has a `line`:

| Field | Meaning |
|---|---|
| `op`, `t` | Operation name from `IROPS` and result type, or an entry slot's type |
| `s`, `k` | Operation-specific text and integer immediates |
| `x` | Runtime operation's static type descriptor where needed |
| `r` | Result/value numbers reserved for lowering |
| `a` | Typed operands in evaluation order |
| `b` | Successor labels, phi predecessors or invoke edges |
| `line` | Source location: the line of the statement it implements ([locations](#locations)) |

### Operand values

An operand is a `Val`: a spelling and a static type. The spelling is one of six kinds, which
`operand_kind` in [ir](../src/pystachy_compiler/ir.py) decides:

| Kind | Spelling | Names |
|---|---|---|
| `value` | `%t<n>` | Result number `n` of an instruction of the function |
| `param` | `%a<n>`, `%aid<n>`, `%idret` | Parameter `n`, its numeric identity companion, or the identity result |
| `slot` | `%<name>.<n>` | The register of slot `n` (`slot_register`): a local, its "is assigned" flag or a stack tuple |
| `global` | `@<name>` | A symbol of the module: a global, a function, a string or tuple constant |
| `const` | an integer, a decimal float, `true`, `false`, `null`, `undef` | That constant |
| `expr` | `ptrtoint (ptr @G to i64)`, `ptrtoint (ptr getelementptr (i8, ptr @G, i64 N) to i64)`, `bitcast (i64 N to double)` | A constant's address, or an address inside it, as a slot's bits; a float that has no decimal spelling, by its bits |

The set is closed. With `PYSTACHY_IRCHECK=1` the verifier rejects any other spelling, so an
operand cannot carry instruction text. The spellings are LLVM's, and LLVM lowering prints
them unchanged. Another backend would translate these six kinds; the three constant
expressions are the only ones that hold LLVM syntax beyond a name or a literal.

Empty operand/result/label lists are shared immutable placeholders until an instruction needs
its own list. `IFn.n` bounds allocated value and label numbers. Object descriptors and
specialized classes are supplied by the frontend; the IR does not turn them into dynamic types.

<a id="34-instructions"></a>
<a id="35-blocks-terminators-and-loops"></a>
<a id="36-checks-and-cold-paths"></a>

## Instructions and control flow

`OPS` in [specs](../src/pystachy_compiler/specs.py) defines every operation, one row each. Its groups are:

| Purpose | Operations |
|---|---|
| Entry storage | `slot` |
| Internal storage and addressing | `mach.load`, `mach.store`, `mach.addr` |
| Scalar arithmetic, bitwise operations and machine conversions | `scalar.bin`, `scalar.cast`, `scalar.cmp` |
| Native memory access | `mem.load`, `mem.store` |
| Fixed-layout allocation | `alloc.fixed` |
| Known-arity runtime-length tuple construction | `vtuple.make` |
| Fixed tuple slots | `tuple.load`, `tuple.store` |
| Object layout addresses | `field.addr` |
| Container payload conversions | `slot.pack`, `slot.unpack` |
| A value read at another type of its LLVM type, which lowering erases | `cast` |
| Fresh empty result layout | `empty.kind` (typed dict/set key kind, or a deferred result hole) |
| Closed union reads | `union.tag`, `union.payload`, `union.raw` |
| Dynamic box reads | `dyn.type`, `dyn.payload`, `dyn.raw` |
| Promoting ints | `big.make`, `big.lo`, `big.hi` |
| Numeric promotion and comparison | `num.cast`, `num.cmp`, `int.ucmp` |
| Native reference identity and null tests | `ptr.cmp` |
| Calls | `rt`, `call`, `icall`, `init` |
| Ordinary control flow | `br`, `cbr`, `switch`, `ret`, `ret.none`, `unreachable` |
| Value joins and checked arithmetic | `phi`, `select`, `ovf` |
| Guards and errors | `check`, `raise` |
| Optimized list reads and stores | `list.len`, `list.load`, `list.store` |
| Exception handling | `landing`, `throw`, `exc.match` |
| Generators (LLVM coroutines) | `gen.start`, `gen.yield`, `gen.ret`, `gen.promise`, `gen.resume`, `gen.drop` |
| A binding's lifetime | `keep` |

### Operation reference

Each row of `OPS` gives an operation's effects, how many operands, result numbers and labels
it holds, which of the fields `t` (result type), `s` (text), `k` (integer) and `x` (descriptor)
it may set, which result number names its value for the passes, and the types of its operands
and result. `IROPS`, the result counts and the value index are read from those rows. With
`PYSTACHY_IRCHECK=1` the verifier holds every instruction to its row's shape and then to its
types, before the checks specific to its operation run, as MLIR's operation definitions
generate a verifier from declared type constraints. `tools/typed_ir_ops.py --write` writes
the tables below from the rows, and `--check` fails when they are out of date.

A row names each of `s`, `k` and `x` for what it means to the operation, as MLIR's operations
name their attributes: `num.cmp`'s `s` is its `operator`, `rt`'s are its `entry`, `hole` and
`descriptor`, `field.addr`'s `k` its member `index`. The [text form](#text-form) writes each
field by that name, and the comment above `OPS` says what each name means. An `operator`
selects an arithmetic, conversion or comparison operation's computation (`ovf`'s `+`,
`scalar.bin`'s `fmul`, `num.cmp`'s `<`), and the text writes it bare, as LLVM and MLIR write a
comparison's predicate.

The types column reads `OPERAND, ... -> RESULT`. Each entry is a type (`bool`, `%slot`), a
type class from the second table, or holds a variable such as `$T`. A variable is the same
type wherever its row names it, alone or inside a type (`&$T`, `list[$E]`), and its class
follows one of its names (`$T:native`); `select` is `bool, $T:scalar, $T -> $T`. The last
operand's entry holds for any further operands the count admits, so `switch` is `int, int`.
A runtime call's types are an instance of its `RUNTIME` signature (see
[runtime calls](#runtime-calls)) and a compiled call's its callee's, as an MLIR `func.call`
has its callee's function type: it passes the parameters not typed `None` at their types (and,
under the identity ABI, their numbers' identities), and its result has the callee's return
type, but for a template's empty result, which each call types (`Gen.typed_empty`), and a call
cycle's call built before its callee's return was decided (`Gen.adopt`), which keeps the
placeholder. The column
constrains each instruction's own operand types.

An operand's type is how its instruction reads the value. In MLIR a value has one type, which
every use shares, and an op converts it. With `PYSTACHY_IRCHECK=1`, after each operation's own
checks, the verifier requires an operand that names a result, a parameter or a slot's register
to read it at the type its definition gives, or by one of the views of the third table
(`TYPE_VIEWS`): readings of the same bits that no op writes yet, such as an `int` read as a
packed slot `*int` or a class read as its base. Any other difference is an error: an `int`
read as a `float`, a `list[int]` as a `list[str]`, a class as an unrelated class, a `%ptr`
as a `str`. A [cast](#casts) makes the reading explicit instead.
The frontend may build a value before a later use decides its type: an empty container
(`list[?]`), a `[None]` list's item (`opt[?]`), the slot of a local first assigned `None`
(`opt[None]`). It gives each the type it decides where it decides it, as an elaboration ahead
of building would ([#1718](https://github.com/den-run-ai/pystachy/issues/1718)): the op that
makes an empty container takes its hole's type (`Gen.decide_hole`), and a slot, a module
global or a value the type of the fill, the first other value, the conversion or the call
that decided it (`FnBuild.decided`, `Gen.decide_global`). So the list that `xs = []` makes is
a `list[str]` where `xs.append(s)` decides that, and the slot of `b = None` a `P` once
`b = P()` gives it one. Once a function is built, `Gen.settle` gives those types to the values
that flow from them along their ops' types columns (`mem.load`'s `&$T` and `$T`, a runtime
signature's variables), and once the program is built to the values of a module global, a
field or a template's return that a later function decided (`gen_settle_program`). No use
decides a placeholder: one that a use reads at another type is an error. Lowering makes an
empty container by its hole's type (`Gen.holes`), not the op's: its allocator, atomic or
scanned, and a dict's or set's key kind. So a decided hole is the type of the op that makes its
container and of an `empty.kind` that reads a decided one, and an undecided hole leaves its
container's type open; a `list[str]` made by a hole of `list[int]` would keep its strings
where the collector does not look. A runtime call's word
(`%ptr`, `%slot`) that an operand reads as a typed value is read through a `cast bits` right
after the call, as a closure's `alloc` cell is read as `&int`; only a runtime signature's
operand of a type variable reads the word itself.
An address has a type of its own, `&T`, and a packed slot (an eight-byte word that holds a
`T`) the type `*T`, so no view reads one as the other: a slot's register, `field.addr` and the
identity result's `%idret` define addresses, which memory ops, compiled calls and phis read.
An op that makes a packed slot gives it its type: `slot.pack`, a list read, a tuple item's
`tuple.load`, a union's or dynamic box's payload. `%slot` remains for eight bytes that claim no
type: a box's payload bits, a raw identity word, a word that a runtime call returns as an
`int`, which `slot.unpack` then reads through `%slot`. A value whose definition gives only a
machine type, a runtime type variable or a placeholder is read at related types by every
operand that names its own. Of the views that narrow, three need a proof where a value is read
with `PYSTACHY_IRCHECK=1`: `opt[U]` read as `U`, which the closed-union proof must show not
`None` (see [reads of optional values](#reads-of-optional-values)); an object read at a class
that its value's class need not derive from, which the class proof must show to be of that
class, as must a member cast's value wherever it is read; and a closed union read as a union
without some of its members (see [reads at narrower classes](#reads-at-narrower-classes)).
A word is read as a typed value by the fourth table's `cast bits`, the cast that MLIR writes
as an op. Two placeholders remain, which only a runtime signature's variable reads at another
type: a local that only ever holds `None` keeps `opt[None]`, the type of a location that only
`None` reached, and a template's empty result stays `list[?]` in the template's own IR, as each
call gives it its own type (`Gen.typed_empty`).

Some result numbers only name an intermediate LLVM value of their operation's lowering:
`ovf`'s `{i64, i1}` pair, the three addresses of `list.load`, the address of a `tuple.load`.
A row lists those as temporaries (`OP_TEMPS`), and the verifier rejects an operand that names
one, whatever block defines it.

<!-- typed-ir-ops: begin (written by tools/typed_ir_ops.py --write) -->

| Operation | Effects | Operands | Results | Labels | Fields | Value | Types |
|---|---|---|---|---|---|---|---|
| `slot` | entry storage | 0 | 1 | 0 | `t`, `s:name`, `k:kind` | none | `-> any` |
| `rt` | per instruction | 0 or more | 0 or 1, by signature | 0, or 2 as an invoke | `t`, `s:entry`, `k:hole`, `x:descriptor` | first | per instruction |
| `call` | per instruction | 0 or more | 0 or 1, by signature | 0, or 2 as an invoke | `t`, `s:callee`, `x:hint` | none | per instruction |
| `icall` | per instruction | 1 or more | 0 or 1, by signature | 0, or 2 as an invoke | `t` | none | per instruction |
| `init` | per instruction | 0 | 0 | 0, or 2 as an invoke | `s:module` | none | per instruction |
| `br` | ends its block | 0 | 0 | 1 | none | none | none |
| `cbr` | ends its block | 1 | 0 | 2 | none | none | `bool` |
| `switch` | ends its block | 2 or more | 0 | one per operand | none | none | `int, int` |
| `check` | ends its block, `R` | 1 | 0 | 1 | `s:message`, `x:key` | none | `bool` |
| `ret` | ends its block | 0 to 1 | 0 | 0 | none | none | `return` |
| `ret.none` | ends its block | 0 | 0 | 0 | none | none | none |
| `raise` | ends its block, `R`, `N` | 2 | 0 | 0 | `s:exception`, `k:finished` | none | `str, str` |
| `unreachable` | ends its block | 0 | 0 | 0 | none | none | none |
| `phi` | none | 1 or more | 1 | one per operand | `t` | none | `$T -> $T` |
| `select` | none | 3 | 1 | 0 | `t` | first | `bool, $T:scalar, $T -> $T` |
| `ovf` | none | 2 | 3: temporary, value, value | 0 | `t`, `s:operator` | none | `int, int -> int` |
| `list.load` | `rL` | 2 | 4: value, temporary, temporary, temporary | 0 | `t` | none | `list[$E:item], int -> *$E` |
| `list.store` | `rL`, `wL` | 3 | 3: temporary, temporary, temporary | 0 | none | none | `list[$E:item], int, *$E` |
| `list.len` | `rL` | 1 | 1 | 0 | `t` | first | `list[$E:item] -> int` |
| `alloc.fixed` | `A` | 0 | 1 | 0 | `t` | none | `-> layout` |
| `vtuple.make` | `A` | 0 or more | 1 | 0 | `t` | none | `$E:velem -> vtuple[$E]` |
| `mem.load` | per instruction | 1 | 1 | 0 | `t` | first | `&$T:native -> $T` |
| `mem.store` | per instruction | 2 | 0 | 0 | none | none | `&$T:native, $T` |
| `mach.load` | per instruction | 1 | 1 | 0 | `t`, `s:metadata` | first | `%ptr -> machine` |
| `mach.store` | per instruction | 2 | 0 | 0 | `s:metadata` | none | `%ptr, machine` |
| `mach.addr` | none | 2 | 1 | 0 | `t`, `s:element`, `k:inbounds` | first | `%ptr, int -> %ptr` |
| `tuple.load` | `rL`, `rD`, `rO` | 1 | 2: temporary, value | 0 | `t`, `s:item`, `k:index` | each | `ftuple -> packed` |
| `tuple.store` | `wL`, `wD`, `wO` | 2 | 1: temporary | 0 | `s:item`, `k:index` | each | `ftuple, packed` |
| `field.addr` | none | 1 | 1 | 0 | `t`, `k:index` | first | `class -> &$F` |
| `slot.pack` | none | 1 | 1 | 0 | `t` | first | `native -> packed` |
| `slot.unpack` | none | 1 | 1 | 0 | `t` | first | `packed -> native` |
| `keep` | none | 1 | 0 | 0 | none | none | `kept` |
| `cast` | none | 1 | 1 | 0 | `t`, `s:operator` | none | `any -> any` |
| `scalar.bin` | none | 1 to 2 | 1 | 0 | `t`, `s:operator`, `x:flags` | first | `$T:arith, $T -> $T` |
| `scalar.cast` | none | 1 | 1 | 0 | `t`, `s:operator` | first | `bits -> bits` |
| `scalar.cmp` | none | 2 | 1 | 0 | `t`, `s:operator` | first | `$T:bits, $T -> bool` |
| `num.cast` | none | 1 | 1 | 0 | `t` | first | `numeric -> number` |
| `num.cmp` | none | 2 | 1 | 0 | `t`, `s:operator` | first | `$N:number, $N -> bool` |
| `int.ucmp` | none | 2 | 1 | 0 | `t`, `s:operator` | first | `int, int -> bool` |
| `ptr.cmp` | none | 2 | 1 | 0 | `t`, `s:operator` | first | `ref, ref -> bool` |
| `empty.kind` | `wD` | 1 | 1 | 0 | `k:hole` | none | `dictset` |
| `union.tag` | `rL`, `rD`, `rO` | 1 | 1 | 0 | `t` | none | `union -> int` |
| `union.payload` | `rL`, `rD`, `rO` | 1 | 2: temporary, value | 0 | `t`, `s:member` | second | `union -> packed` |
| `union.raw` | `rL`, `rD`, `rO` | 1 | 2: temporary, value | 0 | `t` | second | `union -> %slot` |
| `dyn.type` | none | 1 | 1 | 0 | `t` | first | `dyn -> dyntype` |
| `dyn.payload` | none | 1 | 2: temporary, value | 0 | `t`, `s:type` | second | `dyn -> packed` |
| `dyn.raw` | none | 1 | 2: temporary, value | 0 | `t` | second | `dyn -> %slot` |
| `big.make` | none | 2 | 2: temporary, value | 0 | `t` | second | `int, %ptr -> int+` |
| `big.lo` | none | 1 | 1 | 0 | `t` | first | `int+ -> int` |
| `big.hi` | none | 1 | 1 | 0 | `t` | first | `int+ -> %ptr` |
| `landing` | ends its block | 1 | 2: temporary, temporary | 1 | `t` | none | `%addr -> exc` |
| `throw` | ends its block, `R`, `N` | 1 | 0 | 0 | `k:finished` | none | `exc` |
| `exc.match` | none | 2 | 2: temporary, value | 0 | `t` | none | `exc, str -> bool` |
| `gen.start` | ends its block, `A` | 1 | 0 | 1 | none | none | `str` |
| `gen.yield` | ends its block, `U` | 1 to 3 | 2: temporary, temporary | 1 | `k:cleanup` | none | `%slot, %ptr, dyn` |
| `gen.ret` | ends its block | 0 to 3 | 2: temporary, temporary | 0 | none | none | `%slot, %ptr, dyn` |
| `gen.promise` | none | 0 to 1 | 1 | 0 | `t` | none | `gen -> %ptr` |
| `gen.resume` | `U` | 1 | 0 | 0, or 2 as an invoke | none | none | `gen` |
| `gen.value` | `rL`, `rD`, `rO` | 1 | 1 | 0 | `t` | first | `%ptr -> scalar` |
| `gen.drop` | `A`, `I`, `rL`, `wL`, `rD`, `wD`, `rO`, `wO`, `rG`, `wG`, `rF`, `wF` | 1 | 0 | 0 | none | none | `gen` |

| Type class | Admits |
|---|---|
| `any` | any type |
| `native` | a native value type: no machine type (%), address (&), packed slot (*) or descriptor (#) |
| `scalar` | a native value type other than None, a machine scalar (%ptr, %byte, %i32, %slot) or a packed slot |
| `machine` | a native value type other than None, %ptr, %byte, %i32, %slot or a packed slot |
| `packed` | a packed slot *T of a native T, or %slot: eight bytes that claim no type |
| `ref` | a native reference type or None |
| `kept` | a native reference type or None, or the address &T of one of the function's own slots of a native T |
| `number` | int or float |
| `numeric` | bool, int or float |
| `arith` | bool, %byte, %i32, int or float |
| `bits` | bool, %byte, %i32, int, float or %ptr |
| `union` | a closed union of two or more distinct members, none of them optional |
| `ftuple` | a fixed tuple |
| `class` | a declared class |
| `layout` | a declared class or a fixed tuple |
| `velem` | a runtime-length tuple's element type |
| `item` | a list's item type: one type, no machine representation |
| `dictset` | a dict or a set |
| `gen` | a generator or a coroutine |
| `return` | the function's return type, or T where it is opt[T] of a reference T |

| Type view | An operand of type U reads a value of definition type D where |
|---|---|
| `machine` | U is D's machine type: %ptr for a reference, an address &T or None (null), %slot for a packed slot *T or an int, %addr for a slot's address |
| `bits` | D is %ptr, read as a reference or an address &T, or %slot, read as an int, a packed slot *T or a bool, by an rt op's operand of a runtime type variable (*T, S), as the runtime reads it; any other op reads a word, an rt op's result too, through a bits cast (Gen.settle) |
| `instance` | D or U holds a runtime type variable (T K V S U R) that nothing binds (Gen.instantiate, Gen.settle), in an rt op's result or operand or where no class has its name, or D a placeholder that nothing decided (a template's empty result, list[?], or a location that only None reached, opt[None]) read by an rt op's variable: each stands for one type |
| `alias` | one object by two types: a str and a bytes, an exc and its exctype, a recursive alias rec[A] and A's definition (or a union of fewer members stored in it), a set, a frozenset and an AbstractSet, a fixed tuple and a keyword record (kw[...]), a generator with and without its return type; inside brackets an int and an int+, and inside a tuple's a bool read as an int |
| `int slot` | an int read as a packed slot *int, which holds its value, and back |
| `optional` | D read as opt[D] of a reference D, None as any reference or opt[...], or opt[U] as U where the closed-union proof shows the value not None (ircheck.optional_reads) |
| `class` | a class read as a class derived from it, as one of its bases or as a class derived from a base that has a common derived class with it; a closed union read as one with a common member |
| `runtime bool` | an rt op's bool result, which the runtime ABI passes as an int, read as an int; an int read as an rt op's bool operand |
| `method` | a bound method fn[m:C.f] or fn[d:f:C] read as its receiver C, and back; a closure fn[c:...] read as its env |
| `builtin base` | an object of a class deriving from list, dict, set or frozenset read as that container, list[T], dict[K, V], set[T] or frozenset[T] as Gen.bview reads it, and back |

| Cast kind | Reads |
|---|---|
| `bits` | a machine word, which its definition gives only that type, as a typed value: %ptr as a reference or an address &T, %slot as an int or a packed slot *T |
| `object` | a %ptr as a closed union of classes: the object that a box of the union holds (Gen.cmp_object's phi), which only a ptr.cmp, a mach.load of its class word (an int or a %ptr) and member casts read |
| `member` | an object cast's value as one of its union's classes or a class derived from one: Gen.cmp_alts makes one for each class it tells apart, beside the object cast, and only code that a test of the object's class leads to reads it |
| `opaque` | a reference as a str, and back, in lib/_pystachy_copy.py, whose deep-copy memo keeps any reference as a str |
| `raw` | a reference as runtime mode's raw address (an rtptr, runtime.py's _rt.Ptr), and back: the runtime reads its own layouts through it |

<!-- typed-ir-ops: end -->

"Per instruction" effects are a call's (its runtime entry's or its callee's summary) or a
memory operation's (its address's): see [effects](#effects). An invoke is a call that an
exception edge has made end its block.

### Runtime calls

A runtime function's `RUNTIME` signature may name type variables (see [effects](#effects)):
`dict.getitem` is `*V:S,*K`, a dict and a packed key to a packed value. An `rt` instruction
holds an instance of it, as every MLIR operand and result has a concrete type. Once a function
is built, `Gen.instantiate` binds each variable to the type of the value that the first operand
naming it reads, then `S`, the receiver, to the receiver's type and with it `T`, `K` and `V`,
where nothing bound them, to what that holds, and writes the signature's types with the
variables replaced:

    %t9 = rt dict.getitem (dict[str,int] %t4, *str %t8) : *int

An operand's own type comes first because it may differ from the receiver's items: a search
compares a value of another type with them. A result type that the call's builder gives
(`gen_rt`'s `t`) binds before them, so that no operand overrides it: a new list's items, a
union's box (`R`), the items of a concatenation or of a set's union, intersection or symmetric
difference, which may be either operand's (`R`), and `d.get(k)`'s value or None. An operand
that reads a value that claims no type (`%slot`, `%ptr`) reads it at that type. With
`PYSTACHY_IRCHECK=1` the verifier binds the operands in the same order and the result last, so
that what they bind checks it, and requires one type for each variable and the signature's LLVM
types (`rt_instance_error`); each operand then reads its value at its type or by a view. The
receiver binds only what the other operands leave, so what a call writes into it is checked
apart: a list write's item (`list_write_error`), and by `CONTAINER_STORES` a key, value or item
that `dict.set`, `setdefault` or `set.add` stores, a default that `get` or `pop` gives back for
a value (also None where the value's None is null) and a list whose items `list.extend` or
`set.update_list` copies in (`container_store_error`: a list of the receiver's items, of what
they are but None where None is null, or a `list[None]` where they may be None, whose null
slots are each None). A comparison's operands are `*T` and
`*U`, and another container than the receiver is `U`, as they need not share a type. A variable
still stands for any type where nothing binds it and in the rt ops that a pass adds later
(`dictfuse`'s lookups, the operands of `unionslots`' boxes). An empty
container's placeholder (`list[?]`) takes the type that the frontend decided for it
(`Gen.decide_hole`, `Gen.settle`), which then binds the variables of the calls that read it:
the `*V` of `d["a"] = 1` on a new dict is `*int`. A runtime function that may return what its
type excludes keeps `%ptr`, which an operand reads through a `cast bits`: iteration's
`dyn.next` returns null at the end, and `exc.id` a user exception's object.

### Casts

A `cast` reads its operand's value at another type of the same LLVM type (`utils.lt`), as
`%t9 = cast bits (%ptr %t8) : &int` reads a closure environment's word as the address of the
variable's cell. Its text is its kind (the fourth table, `CAST_KINDS`), and with
`PYSTACHY_IRCHECK=1` the verifier holds it to its kind's rule (`ircheck.cast_error`), which
holds of the value its operand reads, read at the type the value's definition gives it: no
view may stand between them, since a `%ptr` reads any reference and a `%slot` any packed slot.
A `bits` cast reads a word that its definition types only as `%ptr` or `%slot` as a typed
value. An `object` cast reads the object that a box of a closed union of classes holds, which
`Gen.cmp_object` gets as a `%ptr`, as that union, and only identity tests, a load of its class
word and `member` casts may read that value. `Gen.cmp_alts` makes the `member` casts beside it,
one for each class it tells the object apart as; each reads the object as one of the union's
classes, and only the code that a test of the object's class tag leads to reads it. An `opaque`
cast reads a reference as a `str` and back in the deep-copy memo of `lib/_pystachy_copy.py`.
Like the views that narrow, a cast takes the
frontend's word for what it reads; unlike them it is an op, which the verifier checks and the
passes see. The frontend makes them where an operand used to read another op's machine word as a
typed value: a closure's cells, numeric identity boxes' addresses, dynamic identity words, a
tuple's `Mpz` words, the payload bits that `unionslots` keeps in an `int` slot, and the
comparison of a union of classes' objects ([#1603](https://github.com/den-run-ai/pystachy/issues/1603)).
Where an op can state a word's type, it does instead: a `mach.load` of an exception, a
generator's name or a frozenset constant, a `select` that boxes an object as a union, a `phi`
of class objects.

A cast has no effect, and LLVM lowering erases it (`IRModule.erase_casts`, its first step): an operand
that reads a cast reads what it casts, at the operand's own type. Its value's number would
shift every later LLVM name, so `Gen.cast` numbers it below zero while its function is built
and `Gen.number_casts` numbers the function's casts after its last value once it is complete;
`IFn.casts` keeps those numbers and a pass's casts, which `cast_number` numbers as the pass's
other values. Lowering then takes the casts' numbers out, every number above one one less for
each below it, so that the LLVM text is the one the program would have without casts. Values
(`Gen.canon`) and the union proofs take a cast for its operand, and the passes' budgets leave
casts out: their size limits (`real_n`, `real_ops`), the operands `charslots` counts and the
ops that the walk back to a load's reaching store counts (`Gen.reaching`). The Lean adapters
read a snapshot's functions without their casts (`check_lean_boundary.erase_casts`); the shape
checker reads them as they are.

The operation registry is closed: unknown operations, including `raw`, are rejected.
Operations carry typed operands and finite operators, predicates, flags and metadata;
they never carry an LLVM instruction string. Entry slots lower to `alloca`; LLVM's
`mem2reg` later builds SSA form. A local's "is assigned" flag (`k` 1) and numeric
identity companions share its slot number, so analyses name each slot by its text
and kind as lowering does (`slot_register`), never by number alone. A stack tuple
(`k` 2) is a tuple value.

`mem.load` and `mem.store` keep a native value type on both sides of a typed
address (`&int`, `&Box`, and so on). The verifier checks operand counts, matching
address/value/result types, result numbers and absence of unused metadata; runtime
pseudo-types and nested address types are rejected. Lowering selects the existing
native LLVM type (`None` payloads use a null pointer). Variable and parameter slots,
globals, assignment/import flags and native values held in closure cells use these
operations. Internal closure and runtime storage use the machine operations below.
No LLVM instruction text is parsed to construct these operations.

Effects retain the existing address classification: local slots have none, globals
use `rG`/`wG`, known field addresses use `rO`/`wO`, a store through `%idret` uses `wB`, and
other addresses conservatively read/write lists, dictionaries and objects. Canonicalization follows reaching loads
and stores across native and machine operations, including the existing alias and
call barriers, so the representation change preserves dictionary lookup fusion.

`alloc.fixed` allocates a declared class (including specialized classes and custom
exceptions) or a fixed tuple. Its result retains the native type; LLVM lowering alone
chooses the class layout's byte size or the tuple's eight-byte slot count, and the call: the
existing zeroed, GC-scanned `pys_alloc` allocation, or `pys_new` where the `allocelide`
optimization below takes a layout that holds no reference. It keeps its `A` effect. Object
initialization, field and tuple stores, stack tuple promotion, and the runtime ABI
retain their existing behavior. The verifier checks the layout type, one result,
runtime declaration and absence of unused operands or metadata. Variable-sized
allocations and closure/cell layouts still use runtime calls.

`vtuple.make` constructs the final runtime-length tuple from already evaluated,
coerced homogeneous elements. Its result is `vtuple[T]` and every operand has native
type `T`; it owns one semantic result and an allocation effect. A fresh tuple display
can use it directly, while conversion from an existing fixed tuple first reads that
tuple without changing its storage. Literal constant displays keep their existing
constant path. Lowering allocates the existing scanned layout (length, nullable numeric-identity companion pointer, then
eight-byte elements), retaining native references across that allocation; address
and bool-widening temporaries are local to the emitter. This removes intermediate
fixed tuples and the copy through `vtuple.from` without a new runtime API, allocator
attributes, or specialization on runtime lengths. The verifier checks the supported
element representations, operand agreement, result count and allocation declaration.

`tuple.load` and `tuple.store` retain a fixed tuple's type, constant item index and
declared item type while transferring the item's packed slot `*T` (a promoting int's
64-bit `*int`; a word past the items, its Mpz pointer, is the untyped `%slot`, which a `bits`
cast reads as an `int`). The verifier
checks that the index selects that member and that load results and store operands are
its packed slot or `%slot`. Native
packing and unpacking remain separate typed operations. These instructions replace raw
LLVM in fixed tuple reads and heap/stack construction, preserving the existing layout,
conservative memory effects and dictionary-key canonicalization. Variable-length tuple
reads, tuple traversal and stack-to-heap copies keep their existing paths.

`field.addr` retains a declared class layout, member index and typed address result.
It addresses both fields and assignment flags, including flags inherited inside a
derived layout. The verifier checks the class, index and declared member type.
Field reads and writes use `mem.load`/`mem.store`; existing frontend null and
assignment guards still establish when those accesses are safe. LLVM lowering
alone emits the class GEP. Address canonicalization keeps its existing spelling
and inheritance-aware alias rules; memory effects and emitted LLVM are unchanged.

`slot.pack` preserves a native value's bits in an opaque `%slot` (eight bytes), and
`slot.unpack` recovers the declared native type. Their operands retain that type through
IR passes; only LLVM lowering chooses float bitcasts, boolean extension/truncation or
pointer conversion. Integer slots need no instruction. These pure operations replace
LLVM text in the shared container/optional/union conversion helpers, preserving the
existing representation and allocation behavior. The verifier checks their operand,
result and metadata contracts. Closed-union payloads additionally carry the tag proofs
described below; ordinary container element typing remains a frontend contract.

The optional [Lean payload-guard checker](../tools/lean_boundary/README.md)
checks a selected function or every payload-reading function in a completed
inspection snapshot; the corpus gate checks test programs that opt in to dynamic
`Any` or import a module that does. Its theorem establishes tag safety for
accepted normalized programs, including copies, rebinding, joins and loops.
Supported descriptor sets cover scalar, integer/bool, class/subclass and container
payloads. The adapter gives other operations' dynamic results unknown tags,
follows exception and check edges, and refuses generators, unlisted payload types
and stores into boxes. Tests use actual emitted guards plus corrupted snapshots
and certificates. This is separate from the built-in dynamic guard and
closed-union verifiers: it neither runs during ordinary compilation nor proves
snapshot fidelity, the Python adapter, descriptor correspondence, payload layout,
identity, GC or LLVM lowering.

`union.tag` reads a nonoptional closed union's integer tag. `union.payload` records the
declared member type and reads its opaque `%slot`; `slot.unpack` then recovers the native
value. With `PYSTACHY_IRCHECK=1`, a control-flow proof requires that the box is non-null
and holds that member on every incoming path. `union.raw` copies the opaque payload bits
without declaring a member; `unionslots`
uses it to carry a box's tag and bits together through split storage or reconstruct the box.
A raw copy does not establish a type for interpreting the bits. The verifier follows its
provenance through slots, phis and selects; interpreting it requires the matching member,
and rebuilding a box requires its tag and payload to agree. A raw copy alone is valid.
The tag slot of a split local is followed as a tag where a `ubox` reads its loads, and also
where only tests do (`UnionProof.tag_slots`): a private `int` slot that stores only members'
tag numbers, `union.tag` results, loads of such slots and phis of these, and whose loads only
equality tests against members' tag numbers, a `switch`, a `ubox`'s tag, such slots and such
phis read. A test of its load then proves the payload that every path stored with that tag
(an `int | float` local given an `int` that `isinstance()` narrowed from another union).
Domains come from definitions, parameter and storage declarations, not narrowed use-site
annotations. A union of native classes, or a class beside a scalar, can hold a null box even
without an explicit optional type. Its tag and payload reads need a nonnull proof. A complex
number beside scalars uses the scalar union representation. A box read through an indexed machine slot of a tuple whose items are all of one
union type (a loop over a `tuple[U, U]` or `tuple[U, ...]`, also one that may be `None`, where
it is not) has that union's members, as a list item read has its list's declared element type:
container typing is its own contract. So does a box read from the first word of a generator's
promise, where the loop that resumed it reads the value it yielded: it has the generator's yield
type's members ([#2280](https://github.com/den-run-ai/pystachy/issues/2280),
[`promise_values.tir`](../tools/fixtures/typed_ir/promise_values.tir)); another word of the
promise, or of storage that no type declares, holds no box of it. The edge from an op that may
raise to its block's landing block carries the facts after the op, whose effects have forgotten
what it may write ([#2277](https://github.com/den-run-ai/pystachy/issues/2277)).
Tests cover missing/wrong guards, different boxes, joins, loop backedges,
nullable values, aliasing stores, calls and exception edges. Writes discard mutable storage
facts; previously loaded immutable boxes retain their facts. Non-escaping local slots and
provably disjoint fresh storage retain facts across unrelated writes.

Standalone tag reads and box construction also require these proofs. An integer
machine load whose defined source is a union is checked as a tag read, including its
nonnull requirement; one from a `tuple[T, ...] | None` reads its length word, no tag. One
from an `int | None` reads the box's int, which a box built from it may hold as its `int`
member: the optional's declaration and the None test give the payload its type. A
`select` whose values are each `None` or a box built in the function, whatever its type, has
those boxes' members and `None`, whatever is known of its condition: a later read still needs
its own None test (an object that may be `None` is boxed this way, in a `select` of the
union's type). Simple guards of immutable,
nonnullable union parameters can be proved by a bounded predecessor walk without allocating
dataflow states. Mutable slots, nullable sources, raw payload transport and unsupported
control-flow shapes fall back to the general solver.

<a id="reads-of-optional-values"></a>
An operand that reads a value whose definition gives it `opt[U]`, of a reference `U`, at a type
without `None` (the `optional` view that narrows; `ircheck.optional_reads`) needs the same
proof that the value is not `None` there (`UnionProof.check_some`): a test of it against
`None` on every path to the read, a test of the storage it was loaded from with no write
between that may change it, or a store of a value that is never `None` (a constant's symbol,
a value of a type without `None`). A `select` reads each value only where its condition
selects it, and a `phi` on the edge it names; code that no path reaches needs nothing. The
test may compare the reference or its machine word with null (`ptr.cmp`, or `scalar.cmp` of
the `%ptr`s). An attribute path, such as `record.name` read again after `record.name is not
None`, is a field of the object that a parameter, a local's slot or a global still holds: each
`field.addr` of that field reads one storage key (`UnionProof.field_key`), which a store to the
slot or the global forgets, as a store to a field of an object of a class that may be the same
object, or a call that writes objects, does. A call writes a global's storage only with the
`wG` effect, and an object's only with `wO`. The cell of a variable that closures take is a
word of the function's environment, read through the address that a `cast` makes of it: a
nested function's test of the variable proves its later read until a store through another
address, or a call that may write an object, which a store of a cell is. A call that writes a
list alone or a result's identity box (`wB`), and a store to a slot of the function (a loop's
index, the buffer of a result's identity box), which is its frame's memory, leave it;
so does a store of the address itself, which the environment of a function nested deeper takes.
So does any call where the function's `ownedcells` attribute names the cell's word of its
environment: only the function that owns the variable stores the cell (no nested function
assigns it), and that one does not run during the call (it is no generator that the call may
resume), so a call of a `Callable` keeps a closure's test of the variable
([#2277](https://github.com/den-run-ai/pystachy/issues/2277); the class and dynamic guard proofs
take the attribute alike). In a generator each of them still forgets it. Where a generator suspends (`gen.yield`,
`gen.start`) or drops another (`gen.drop`, whose `finally` code may run), the proofs forget what
they knew of globals, fields and memory an escaped slot's address went to, but not of its own
private slots or its closure's cells: the frontend tests a captured variable again after a yield
where its function may bind it meanwhile
([#2276](https://github.com/den-run-ai/pystachy/issues/2276)). A generator of a union yields only
words of it, which its consumer unpacks as the union: a `slot.pack` of a value of the union or of
a union of fewer of its members, null where it has `None`, the first promise word of a generator
it delegates to, or a phi or select of such words (`ircheck.yield_word_error`;
[`suspensions.tir`](../tools/fixtures/typed_ir/suspensions.tir)). What a finished generator or
coroutine returned, which `yield from` or `await` gives, `gen.value` reads from the word of its
promise that holds it (`GENRET`, at the `mach.addr` of a handle's `gen.promise`): as an `int`, or
as the packed slot `*R` that a `slot.unpack` reads, R the generator's result type
([#2286](https://github.com/den-run-ai/pystachy/issues/2286)). The verifier holds its operand to
that word and, where the function shows what made the handle (a coroutine's type `coro[Y,S,R]`,
or a call of a generator function whose `gret` it knows), its type to that result type
(`ircheck.gen_value_error`;
[`returned_values.tir`](../tools/fixtures/typed_ir/returned_values.tir)). That the generator has
finished, as the test of its state before the read shows, is the op's contract, which no type
states; the frontend reads the word in one place (`gen_returned`). Its producer, `gen.ret`, is
held to the function's result type, its header's `gret`: the value's slot is the `int` of an
`int` result or the `slot.pack` `*R` of a value of R, so that the word holds only R
(`ircheck.gen_ret_error`; [`returned_slots.tir`](../tools/fixtures/typed_ir/returned_slots.tir)).
An item it yields is read from word 0 of the promise: through a `slot.unpack`, but for an `int`,
whose word is the int and which a `mach.load` reads; the union proof takes that load, of a
`gen[int]`'s `gen.promise` at no offset, as an `int` payload, which `gen.yield` held the word to
(`UnionProof.yielded_int`; [`yielded_items.tir`](../tools/fixtures/typed_ir/yielded_items.tir)).
It lowers to the load that the
`mach.load` it stands for printed, and the Lean checks read it as that load
(`check_lean_boundary.as_promise_loads`). A read in an `except`
clause keeps what the test showed, unless the op that raised may store the cell. The verifier runs
the general solver for every function with such a read.
For a function whose only obligations are optional reads, a bounded check can prove loads
from private slots. A successful null test marks the slot on its nonnull edge, a
store replaces the mark, and a join retains it only on every incoming path. The marks are one
bit for each slot, in as many words as the slots need, so the number of slots has no limit
(`tools/scaling.py`'s `looplocals`); the check gives up after 64 visits for each block.
The check follows
short-circuit Boolean phis when the incoming branch decides their value. Escaped slots,
field and global reads, and control flow it cannot certify go through the general solver.

[`optional.tir`](../tools/fixtures/typed_ir/optional.tir) holds the cases the proof admits and
those it rejects, and [`cell_reads.tir`](../tools/fixtures/typed_ir/cell_reads.tir) those of a
closure's cell.

<a id="reads-at-narrower-classes"></a>
An operand that reads an object at a class that its value's class need not derive from (the
`class` view that narrows, to a derived class or a class that may share an object with it;
`ircheck.class_reads`), and any operand that reads a member cast's value, needs a proof that
the object's class derives from it ([`class_proof.py`](../src/pystachy_compiler/class_proof.py)).
Its facts are domains of classes: an object's starts as the classes that may have objects and
derive from its static class, and `None`, which any class's operand may read. A tagged class's
objects begin with their tag (`ClassInfo.tag`), and an exception's with its descriptor
`@x.<class>`. A test of that word against a tag or a descriptor, a `switch` on it, a test
against `None` and the word a constructor stores narrow the domain. Private slots carry facts,
and so does an object's field of a class, keyed by the slot the object was loaded from or its
SSA value. A store to the field forgets the field facts it may change, and so does a call,
unless its [effects](#effects) are known and write no object (no `wO`). The cell of a
variable that closures take carries facts as well, keyed by the address that a `cast` makes
of the cell's word, so that a nested function's `isinstance` test of the variable proves its
read. Code the function does not show may store a cell: a store through any address that is
no field's and no slot's of the function, a call that may write an object (but not of a cell
that `ownedcells` names) and a generator's op (where it suspends) forget every cell's facts. A `ptr.cmp`
reads no class, so it needs none. A closed union read as a union without some of its members
(`ircheck.union_reads`) needs the closed-union proof to show its box holds none of those.
[`class_reads.tir`](../tools/fixtures/typed_ir/class_reads.tir) holds the cases each proof admits
and those it rejects. A runtime function's signature says `opt[T]` where it takes or returns
`None` (`bopen`'s encoding, `exc.setcause`'s cause, `exc.cause`'s result), and `getenv`'s
result is the call's `R`: a `str` where the default is one, else `opt[str]`.

The finite worklist joins possible tags and common equalities until stable, without a path
product or an iteration cutoff. Conditional facts survive boolean phis and short-circuit
expressions and are dropped after their last possible use. What a string or bytes constant
is, never `None`, is said at each use and carried by no edge, so a chain of branches that
each store their own string leaves its joins the same facts (`tools/scaling.py`'s
`strelifs`). Type-name domains have no machine-word tag limit. The proof modules are `union_proof.py` and `union_state.py`;
`tools/test_typed_union_proofs.py` checks malformed IR without lowering or executing it.
The dynamic guard proof keeps, as the class proof does, the facts of a closure's cell of a captured
`Any`: a nested function's test of the box's `DynType` proves its payload read, until a store
through an address that is no field's and no slot's of the function, a call that may write an
object or a generator op
([#2273](https://github.com/den-run-ai/pystachy/issues/2273),
[`dynamic_cell_reads.tir`](../tools/fixtures/typed_ir/dynamic_cell_reads.tir)). Only a word of the
function's environment that goes nowhere but into such casts, a store as its value and a call of
compiled code is a cell's. A call keeps what it knows of a cell that `ownedcells` names, as the
union proof does.
This proof and the dynamic guard proof share `dataflow.py`: one definition of a block's
outgoing edges (terminator, handler and cold check block), of the values still read at each
block's start, and of the first-in, first-out worklist. Each proof supplies only its
per-block facts, phi transfer and final report (`tools/test_typed_dataflow.py`).
A state names the facts of memory that a write may forget (`UnionState.mem`) and the facts
equal to each (`UnionState.others`), so that a call or a store reads those and not every fact
of its block: a block of N statements costs the proof N steps, not N squared
(`tools/scaling.py`'s `rows`). The values still read at a block's start are bits of a table
that numbers only the values some block reads before defining them, or a phi takes: a value
that only its own block reads has none. A block's phis that are read take their operands on an
edge together, before any of them has its value, so that one phi's operand that is another's
result stays read ([#2274](https://github.com/den-run-ai/pystachy/issues/2274)).
A slot that only its own loads and stores name is still read only where a load may come before
the next store: a store gives the slot its contents without reading them, except on the edge
to its block's handler, which an earlier op of the block may take. The facts of a local that
each turn of a loop stores before reading it therefore stay out of the loop's other blocks,
and N such locals cost the proof N steps, not N squared (`tools/scaling.py`'s `loopunions`).
The fixpoint follows, for each edge, the words of the target's bits that hold one, not every
word of its row.
These operations preserve the previous LLVM loads and conservative `rL rD rO` effects.
Canonicalization retains the equivalence of repeated reads of the same immutable union
payload, so narrowing a dictionary key still permits the existing lookup fusion. This
extends the representation of existing scalar unions, without adding language support
or runtime specialization.

`num.cast` represents numeric promotion: `bool` to `int` or `float`, and `int` to
`float`. This changes the numeric representation, unlike bit-preserving `slot.pack`.
`num.cmp` compares two `int` or two `float` operands using a source comparison operator
and returns `bool`; floating `!=` remains true for NaN. The verifier checks the finite
operand/result combinations. Both operations are pure and retain typed operands for
canonicalization, including repeated numeric dictionary keys. Numeric truth and the
shared promotion/comparison helpers use these operations, so numeric-union dispatch
can reuse them without new IR or runtime machinery. Exact mixed integer/float comparison
still uses its existing frontend/runtime path; float-to-int checks, overflow checks,
and arithmetic use the scalar operations below.

Loop tests, native integer truth tests and union/class tag dispatch also use `num.cmp`.
`int.ucmp` keeps unsigned `<`, `<=`, `>` and `>=` explicit for bounds checks over native
integer bits; a negative index still fails an unsigned length check. Runtime string
primitives and the exact mixed integer/float result tests share these typed operations.
Both lower to the existing LLVM predicates. Dictionary lookup fusion reads membership
conditions from typed operands, preserving its branch facts and mutation barriers.

`ptr.cmp` retains the native reference operands of identity and null tests, including
boxed optional scalars, optional unions, classes and callables. It permits only `==`
and `!=`, returns `bool` and has no effects. The verifier rejects native scalars and
runtime pseudo-types; lowering selects the existing pointer equality predicate.
Internal closure code/environment pointers and runtime interior pointers use
`scalar.cmp` with the explicit machine pointer type `%ptr`.

`scalar.bin` records integer/boolean arithmetic and bitwise operations, floating
arithmetic and negation, and the existing finite overflow flags. `scalar.cast` records
checked frontend-selected machine conversions; `scalar.cmp` covers machine integer,
floating and pointer predicates. Verifiers reject mismatched operands, unsupported
operators/conversions and extra metadata. These operations are pure; frontend guards
retain responsibility for bounds, overflow and division checks. `select` also checks
its boolean condition and matching result/value types.

A `sext` cast widens a 32-bit word that `_rt.i32_at` loads.
Runtime mode's wide primitives (`_rt.mul_hi`, `_rt.udiv_wide`, `_rt.urem_wide`) compute in `%i128`.
`scalar.bin` and `scalar.cmp` accept that type, and `scalar.cast` only extends an `int`
to it (`zext`) and truncates it back (`trunc`); no value of it is stored, selected or
passed. `_rt.float_bits` and `_rt.bits_float` are the `bitcast` conversions between
`float` and `int`.

A masked expression that fits in 32 bits is computed in `%i32` operations and zero-extended
(`gen_low32`): `x & y` with a constant from 0 to 2**32 - 1 on a side, a literal or a module's
int constant, and on the other only int literals, such constants and the reads that cannot
fail of int variables, under `+`, `-`, `*`, `&`, `|`, `^`, `<<` by a literal count below 32 and
`>>` of such a variable by a literal count below 64. The value is the one the 64-bit steps
give, the low 32 bits of each of those operations being those of its operands' low 32 bits.
A variable's low bits are its truncation, and those of `x >> c` the truncated 64-bit shift.
Of `(x << c) | (x >> (32 - c))` LLVM then makes one rotate instruction where it knows `x` to
be below 2**32, as a masked value is; of the 64-bit shifts it does not, once it has
reassociated them into a sum, as in a hash function's rounds. A program with Dynamic Any
keeps the 64-bit steps.
`tools/test_typed_masked_low32.py` pins which expressions take the path, and
`tests/programs/numbers/int_masked_low32.py` compares their values with CPython's.

`mach.load`, `mach.store` and `mach.addr` cover internal storage and indexed addresses
that have no Python value type: closure code/environment pointers, loop/reduction
temporaries, variable tuple traversal, string headers and bytes. Storage retains native value
types or one of the finite machine types (`%ptr`, `%byte`, `%i32`); addresses carry
explicit operands and indices. For a DynType address the index selects the name, class id or
flags field of the runtime record. A classrec index selects the reflection record flags.
A `list.header`, `dict.header`, `set.header` or `frozenset.header` index selects a member of a fresh builtin container when initializing a subclass.
Lowering uses the target ABI to place those fields. String alias/range metadata and in-bounds addressing are finite
choices checked before lowering.

Runtime mode adds the storage that `runtime.py` reads and writes itself
([machine memory](runtime-in-subset.md#machine-memory)). A `rec.<Record>` element of
`mach.addr` addresses a field of one of `runtime.c`'s records (`RTRECORDS`) by its index;
the index after the last field gives the address past the record, and so its size.
Lowering addresses the field through the record's LLVM type, so the target's layout places
it. A `%i32` element indexes 32-bit words. The metadata `rt.word`, `rt.int` and `rt.ptr`
tag a load or a store of an item array's word, a record's word and a record's address:
three alias classes of runtime mode's module, which the verifier admits only there. A
value that `runtime.py` keeps as a raw address has the native reference type `rtptr`
(`_rt.Ptr`); the `raw` cast reads any reference as one and back. These operations preserve the existing effects,
layout and guard order; they do not introduce unchecked Python operations.

The generator operations mark an LLVM switched-resume coroutine's structure (see
[generators](internals.md#generators)). `gen.start` ends the entry block of a generator function
(`IFn.coro`, printed `presplitcoroutine`) and holds its name; `gen.yield` (a `%slot` value and a
flag: whether closing the generator there runs its code) and `gen.ret` (an optional `%slot`)
end blocks where it suspends (lowering alone sizes the promise, five words, seven with `send()`
and `throw()` in the program, or nine where a module opts in to promoting ints, and gives a
generator that has not started its state); `gen.promise` without an operand is its own promise's address,
and with a generator operand that generator's. `gen.resume` runs a generator to its next
suspend and has every effect (user code); the exception passes make it an `invoke` like a
call. `gen.drop` closes and destroys a generator a loop owns and never raises. The verifier
checks their places, operands and metadata; lowering alone emits the `llvm.coro.*` calls.
In identity-tracking code, scalar and optional numeric `gen.yield` has three operands: its raw
`%slot`, a `%ptr` high word (null unless the channel holds promoting ints), and a
nullable `dyn` identity companion. The verifier requires that shape for those
channels and rejects a nonnull placeholder when no high word exists. An async generator's
`await` suspends with the constant slot 0 alone; where its items carry more words, the verifier
takes a one-word `gen.yield` for that await and refuses any other slot. Lowering
stores the companion immediately after the existing five/seven/nine-word promise;
it never writes the high placeholder outside that frame. A consumer copies the
companion into its private result slot before another resume. Isolated ordinary
modules keep their raw layout; crossing checks prevent mixing representations.

### Control flow

Each block has a label of its own, the first block's being `entry`, and ends with one
terminator. Branch labels stay within the function, and phi
predecessors must branch to their join. `switch` branches on an `int` to the label of the
case it equals, else to its default: its cases are distinct `int` literals, and it reaches a
block that starts with a phi by one edge at most, since a phi has one entry per block that
branches there. Comparisons dispatch on class tags with it, which LLVM may lower to a jump
table. Checked operations share cold error blocks per function, message and handler. The
verifier checks these invariants and number bounds.

Control flow is structured. Its edges are a block's terminator labels, the landing block of
the try statement that covers it and its check's cold block (`dataflow.flow_targets`). An edge
that closes a cycle goes to a block that dominates the edge's source, so the flow is
reducible: each cycle has one entry, its head, and cycles nest as WebAssembly's `loop` and
`block` constructs do, so a backend for a structured target needs no dispatch loop. A loop
record (`IFn.loops`, a `loop` line of the [text](#text-form)), which loop passes and
structured backends read, names blocks of its function. Where its head is the head of a loop
of the flow, its body, step and tests are blocks of that loop and its exit is not. A loop
whose body always leaves it closes no cycle, and a test before a loop may skip it to its exit.
[`structure.py`](../src/pystachy_compiler/structure.py) computes the dominators, retreating
edges and natural loops, and the verifier checks these rules each time it
[verifies a function](#validation);
[`structure.tir`](../tools/fixtures/typed_ir/structure.tir) breaks each of them.

Values are in SSA form. Each `%tN` is the result of one op, each value an operand reads is some
op's result and each slot it names is its function's. In code that entry reaches, an op reads
a value only where its definition has run on every path from entry: earlier in its block, or
in a block that dominates the op's. An invoke's results are first seen at the start of its
normal successor, which no other block may branch to, and a phi reads each operand at the end
of the predecessor its label names. The verifier checks these rules each time it runs, with the
same dominators (`ircheck.check_definitions`), as the
[Lean boundary](../tools/lean_boundary/SHAPE.md) proves them of finalized IR;
[`definitions.tir`](../tools/fixtures/typed_ir/definitions.tir) breaks each of them.

The verifier also checks the local registers that LLVM lowering will define. Each slot has
a unique [register](../src/pystachy_compiler/ir.py) even when a local and its flag share
a number. Each `%aN` names a passed parameter (`IFn.ps` keeps the original positions and
omits `None`). Only functions using the numeric identity ABI receive `%aidN` for numeric
parameters and `%idret` for a numeric result. A call of such a function passes one of its own
slots as `%idret` (`ircheck.identity_buffer_error`), so the callee's store there writes no
memory but that slot: its effect is `wB`
([`identity_buffer.tir`](../tools/fixtures/typed_ir/identity_buffer.tir)).

<a id="37-effects"></a>
<a id="45-effects"></a>

## Effects

`IROPS` defines fixed operation effects. `RUNTIME` defines runtime signatures and effects;
direct calls and module initializers use their callees' summaries. Summaries are computed
to a fixed point over the compiled call graph. Indirect `Callable` calls conservatively have
all summary effects, as do runtime operations that may invoke user methods for their type.

The solver deduplicates direct call edges and propagates effects through a reverse-edge
worklist. Each summary bit is added at most once per affected function, bounding propagation
by the number of effect bits times the affected reverse edges. On a later analysis, changed
local effects or dependencies invalidate their caller closure; resetting that closure also
removes obsolete effects from cycles. Unaffected summaries are reused. These are compiler
analysis facts for already compiled functions, not runtime type profiles or new language
support. `tools/test_function_summaries.py` compares incremental updates against a full
fixed-point oracle; `tests/programs/language/summary_worklist.py` also executes the solver natively.

| Letter | Meaning |
|---|---|
| `R` | May raise; includes exception allocation on that path |
| `N` | Never returns; an operation property, omitted from function summaries |
| `A` | Allocates on a returning path and may trigger collection |
| `U` | May run user code; treated conservatively as having all effects |
| `I` | I/O or process/global runtime state |
| `rL`, `wL` | Read/write lists |
| `rD`, `wD` | Read/write dictionaries, sets and frozensets |
| `rO`, `wO` | Read/write object fields or assignment flags |
| `rG`, `wG` | Read/write globals or assignment flags |
| `rF`, `wF` | Read/write files |
| `wB` | Write a numeric result's identity box through the caller's slot (`%idret`); optimizations treat it as `wL`, `wD` and `wO` |

`mem.load`/`mem.store` and `mach.load`/`mach.store` classify their addresses directly,
using known field addresses where needed. Effect analysis never parses LLVM text.
Effects describe observable behavior for optimization, not an ownership or alias type system.
`U?` applies only when a static descriptor can contain user classes or custom exceptions;
a dict or set operation carries its keys' descriptor in `Ins.x` for this, where an object
hashed by its class (`H<id>`) runs `__hash__` and `__eq__`, and one hashed by identity
(`P<id>`) runs only the `__repr__` of a `KeyError`. `R?` is `R` only when the descriptor
holds a recursive alias's edge (`R<n>:`): the runtime's descriptor walks count those edges
and raise `RecursionError` past 512 of them, and no other descriptor nests without bound.
Allocation-triggered collection can close unreachable files; that unspecified cleanup timing
is represented by `A`, rather than adding file or I/O effects to every allocation.

Each `RUNTIME` entry has the form `result:params|effects|symbol`. Its type variables are `S`
(receiver), `T` (element), `K` (key), `V` (value), `U` (a second value's type) and `R` (a result
whose type the call gives), which each call instantiates ([runtime calls](#runtime-calls));
`*X` means an eight-byte container slot, `#` a static type descriptor, and `%X` a physical LLVM
type. An empty symbol means `pys_<key>` with dots replaced by underscores. Calls are checked against the entries;
`tools/check_runtime.py` checks them against the C and subset runtime implementations.

### Shared native-list storage contracts

`LIST_WRITES` selects the append, indexed-assignment and insert adapters. Their
signatures and effects remain in `RUNTIME`; `list_write_error` supplies the same
operand, result and metadata checks to `Gen.list_write` and the IR verifier.
These `rt` instructions retain the receiver's list type and the packed item's type
(`*int`, `*dyn`, etc.). Equal LLVM pointer or slot widths do not establish compatible
storage. Existing inference holes, including the None-only `list[opt[?]]`, still
belong to frontend refinement; this validator checks retained type agreement,
not canonical type resolution. Other runtime families use their existing builders.

`LIST_READS` selects the indexed-read adapters. `Gen.list_get` and the verifier
share `list_read_error`: `list.get` and inline `list.load` retain a concrete list
receiver, native integer index and encoded result `*element`. The identity adapter
returns `dyn` and requires the receiver's numeric identity kind. Decoding the
packed slot and reading a promoting integer's companion remain separate operations;
the encoded result is not an address or an unpacked Python value. Union payload
provenance continues to use the receiver definition's element type. `list.store`, which only
`listguard` emits, writes an encoded `*element` item of a concrete list receiver at a native
integer index proved within the length; the verifier rejects it in a program whose lists may
hold numeric identities, which an inline store would not update.

`Gen.list_len` preserves the measured list as the operand of `list.len` for source
`len`, sequence-loop bounds and unpacking. The value index records this operation
so `listget` can connect a captured range stop to its owner without reconstructing
list header pointer arithmetic. No length is cached across a mutation: each semantic
operation still lowers to the same single LLVM load, and the bounds pass retains
its conservative invalidation rules. Runtime signatures and lowering are unchanged.

`ListLayout` records the outer list's semantic element and packed slot, scalar
promoting-integer capability, numeric identity capability, payload-array GC policy
and supported dynamic-layout descriptor. It takes the program's promoting-integer policy explicitly: `list[int]`
alone cannot establish whether its bigint companion is available. `atomic`
describes only the payload array; bigint and identity companions remain scanned.
Nested held-value layouts and the types returned by reads remain with the existing
conversion helpers.

| Store adapter | Required representation |
|---|---|
| Ordinary | Receiver element and packed slot type agree; index is a native `int` |
| Bigint | `list[int]` with promoting storage; payload is a bigint pointer |
| Numeric identity | Native integer/float slots plus the original `dyn` box and matching identity kind |

The caller evaluates and coerces operands before construction. Identity stores keep
the original value's box; they never reconstruct identity from packed bits.
`Val.identity()` remains the representation-only identity transfer API.
Native write symbols, mutation order, exceptions and LLVM lowering are unchanged.
Dynamic boxing, unboxing and layout tests also consume `ListLayout.dynamic_type`:
boxed `list[Any]`, checked `list[int]` and promoting `list[int]` have different
descriptors. A Python `list` tag does not establish any of these storage layouts.
The shared IR constraints cover the nine registered native writers; runtime checks
and focused alias, mutation and GC tests cover the exposed dynamic mutation paths.

<a id="7-what-it-enables-next"></a>
<a id="71-language-level-optimizations"></a>

## Optimizations

`OPTS` lists the available switches. `charslots`, `listget`, `listguard`, `dictfuse`, `unionslots` and
`nullcheck` are whole-function IR passes. `callbacks` versions eligible functions after
ordinary compilation and before effect summaries and recursion accounting;
the remaining options select frontend or lowering choices.

`callbacks` finds a loop that calls an erased `Callable` parameter through a
private, write-once slot. It emits at most two precompiled copies, guarded by the
exact immutable callable objects already materialized in the program. A matching
copy calls the existing signature adapter directly; the ordinary body handles
every miss. This exposes the callback to LLVM inlining without user-written
guards, decorators, profiling or runtime compilation. Arguments are evaluated
once before dispatch, and a selected body never restarts on an exception.

The prototype considers module functions with the same callable signature in
deterministic materialization order; it does not learn target frequencies or
prove call-site reachability. Bodies are limited to 256 IR instructions, with
4096 additional instructions per compilation. Reassigned/captured callback slots,
multiple callback parameters, methods, generators, local exception handlers and
dynamic identity ABIs retain ordinary compilation. Closures and bound methods
remain valid fallback callbacks. The original entry owns the source recursion
frame and its generated helpers add none. Disable this pass alone with
`PYSTACHY_OPT=-callbacks` for identical-source comparisons.

`PASS_CONTRACTS` declares their order, prerequisites, preserved facts and invalidation.
They require typed IR before exception lowering and conservative bounds on
raising, allocation, callbacks, runtime state and every write category.
Each invocation owns its analyses; no range, alias or value proof is cached between
passes. These preserved effect bounds support mutation proofs and exception lowering.
`unionslots` may introduce tag and payload reads when splitting a union box, so the
old summary need not bound all reads. A consumer needing read-effect bounds must
rerun `Gen.effects`; exact effect reporting already does so after a rewrite.

| Pass | Analyses built locally | Additional invalidation after a rewrite |
|---|---|---|
| `charslots` | Use counts, private slot accesses and predecessor reachability | Slot layout and instruction-derived proofs |
| `listget` | Predecessors, loop bounds, values and invariant slots | Instruction-derived value, range and alias proofs |
| `listguard` | Predecessors, loop bounds, values and invariant slots | CFG, loop shape and instruction-derived value, range and alias proofs |
| `dictfuse` | Predecessors, values and lookup proofs | Instruction-derived value, range and alias proofs |
| `unionslots` | Values, uses, aliases and reaching stores | Read-effect bounds, slot layout and instruction-derived proofs |
| `nullcheck` | Predecessors, dominators, values and reaching stores | CFG, dominance and instruction-derived proofs |

Where the IR is verified ([`PYSTACHY_IRCHECK`](#validation)), scheduling checks reject lowered exception edges or
insufficient bounds on those preserved effects. With `PYSTACHY_IRCHECK=1` every changed pass also reruns
typed-IR verification before the next pass; by default the function is verified once, after its last
pass. A compilation with `PYSTACHY_IRCHECK=0` adds none of these verification scans.

| Option | Implemented behavior |
|---|---|
| `charslots` | For a private local assigned once in the IR from a string index, keep the indexed code point if the store dominates every read and each read only compares it to a one-byte ASCII string literal. Indexing and its exceptions stay at the assignment. |
| `listget` | Replace a list read in a sequence loop or an invariant forward range loop with an unchecked load when the loop test proves the index valid and effects preserve the list's length; a loop over a `bytes`, which never changes in place, reads each byte inline as it is lowered |
| `listguard` | Give an innermost forward range loop whose ops change no list's length a copy whose item reads and assignments, at the index plus a constant (and a base no iteration changes), of lists the loop does not rebind are unchecked (`list.load`, `list.store`), and run the copy where tests before the loop find every such list long enough; give inline list reads and stores TBAA tags |
| `dictfuse` | Reuse a known dictionary entry across membership tests, reads and updates of the same dictionary/key, until a mutation or user-code effect invalidates it |
| `tupleiter` | Traverse tuple slots directly instead of materializing a list |
| `listfast` | Inline a checked fast path for arbitrary `list[int]` and `bytes` reads, retaining the runtime fallback for negative or out-of-range indices |
| `moduleints` | Use stable module-level integer literals directly while preserving required initialization checks |
| `fieldtbaa` | Give every load and store of an object field a struct-path TBAA tag, so that LLVM knows that two fields at different offsets of one class, or fields of classes neither of which lays out the other, are never the same memory; it keeps such fields in registers across each other's stores ([#701](https://github.com/den-run-ai/pystachy/issues/701)) |
| `tupleret` | Return a function's new fixed tuple as an LLVM aggregate of its slots to the calls that only read the slots (`a, b = f()`, `f()[0]`, a loop over `f()`), so that neither makes the tuple ([#703](https://github.com/den-run-ai/pystachy/issues/703)) |
| `unionslots` | Keep a local of a union of numbers (`int`, `float`, `bool`) in a tag slot and a payload slot instead of a box per value, where its slot's address goes only to its loads and stores and, on every path, each load whose value leaves the local (to a call, a return, a phi) follows a store of a box made for that store alone, with no other such load between them: stores keep a `pys_ubox`'s operands or a union phi's parts, `union.tag` and `union.payload`/`union.raw` (and tag loads) of a loaded value read the slots, a leaving value is boxed where it is loaded (each box for one that a store no longer makes), and boxes nothing uses any more are dropped |
| `nullcheck` | Drop a check that a value is not None (before a read through it) where a passed test of the same value dominates it: the block after a check, or the branch of a null test where the value is not None, reached from nowhere else. The same value is the value, an equal one, or a load of a slot that only the entry block stores and only loads and stores use (a parameter the function never assigns). The check becomes a branch, its test goes once nothing reads it, the block after it joins its block where nothing else goes there, and a cold block no check goes to any more goes too; a walk down the dominator tree keeps the work linear ([#787](https://github.com/den-run-ai/pystachy/issues/787)) |
| `allocelide` | Allocate an object or fixed tuple that holds no reference (every field or item an `int`, a `float` or a `bool`) with `pys_new`, a call that LLVM may delete when nothing keeps its object (`allockind`); the others keep `pys_alloc`, as without it, so that one the program still reads keeps what it holds. AOT builds inline the allocator's fast path into the calls left ([#1017](https://github.com/den-run-ai/pystachy/issues/1017), [internals](internals.md#whole-program-optimization)) |

`unionslots` also splits private `int | None`, `float | None` and `bool | None`
locals into a presence slot (zero or one) and a payload slot. A None-first local's
slot has its first other value's type, and one that only holds `None` keeps
`opt[None]`; both use the same checks.
Stores must come from `None`, scalar `box` operations, phis of those values,
or the eligible dictionary lookup described below. Loads may only test against
`None` or read the packed scalar payload; no nullable pointer is dereferenced to
extract its parts. The payload stays as bits, so zero, `False`, negative zero and
NaN remain distinct from absence. A plain scalar dictionary `get` result can also
split when its default is `None` and it has exactly one private local consumer.
The original `dict.getbox` is replaced by one `dict.find`, a presence test on the
entry index, and an immediate `dict.val_or_zero` payload snapshot. A negative
index produces zero without reading dictionary storage; absence is carried by
the separate presence slot. Lookup callbacks, exceptions and evaluation order
remain on the original call, before the payload snapshot. Dynamic-`Any` and
promoting-int programs retain the existing representation.

An optional parameter or other call result, an optional copy, a phi-produced
lookup, a non-`None` default, an escaping or identity-sensitive pointer use, and a
generator frame retain their boxes. Numeric identity companions remain unchanged.
This uses the existing typed slot/phi operations. The dictionary path adds the
internal runtime entry `pys_dict_val_or_zero(Dict *, I)` and changes no object
layout or public ABI.
`PYSTACHY_OPT=-unionslots` disables both scalar-union and optional-local splitting.

Disable one with `PYSTACHY_OPT=-dictfuse`, several with a comma-separated list, or all with
`PYSTACHY_OPT=-all`. Differential runs check that the choices preserve behavior.
The optional [Lean access checker](../tools/lean_boundary/ACCESS.md) independently proves the
unchecked reads these choices leave: each `list.load` index within its list's current length and
each dict or set entry read or written by index live, on every path of a function's typed-after IR.

For `range(k, len(xs), step)`, `listget` reads the owner from the captured `list.len`
and requires a nonnegative constant start and a positive constant step. It proves the first matching read uses the same list and the
unchanged induction value on a forward path without joins; entry-only local stores
can establish invariant list bindings. The whole function must exclude list writes
(`wL`) and unknown user code (`U`), so a captured length remains valid across iterations.
Coroutines are excluded because their callers can mutate a list while they are suspended.
`listguard` handles the range loops `listget` leaves checked.

`listguard` copies an innermost loop over `range(start, stop)` or `range(start, stop, step)`,
with constants `start >= 0` and `step > 0`, such as `t += a[i] * b[i]`,
`b[i] = (a[i - 1] + a[i] + a[i + 1]) / 3` or `zi[j] += xik * yk[j]`. No op of the loop may change
a list's length (`wL`, except an item assignment) or run user code (`U`); a coroutine, a loop
that a `try` statement covers, one holding another loop and one of more than 400 ops keep
their checks. In the copy, each read or assignment of an item of a list that the loop does not
rebind (a value it does not define, or a local slot it never stores), at the index plus a
constant `c` with `start + c >= 0`, is unchecked: a `list.load`, or a `list.store`, which stores
the item inline as `list.set` does where no module opts in to promoting ints or dynamic `Any`
(elsewhere assignments keep their checks); and listfast's inline test always passes. Tests
before the loop run the copy where every such list has `stop <= len(xs) - c` for its largest
`c`, which keeps `0 <= i + c < len(xs)` for every `i` the loop takes; a list that a local not yet
assigned would hold, and any shorter list, run the loop as compiled, which raises `IndexError`
(or `UnboundLocalError`) after the same iterations as CPython. An index may also add a base that
no iteration changes, an `int` local the loop never stores or a value it does not define, as in
`data[bi + d]` (`tests/programs/containers/list_guard_base.py`). For each base `b`, the tests
check `start + c + b >= 0` for its smallest `c` and compute `stop + b`, checked; each list then
needs `stop + b <= len(xs) - c` for its largest `c` with that base. Where a test fails, as for a
negative index that Python reads from the end, the loop runs as compiled. The copy reads `b` once,
from the tests, and adds it to the index without an overflow check, since the tests keep `b + i`
within `stop + b` (`tests/ir/list_guard_base.py`). The copy doubles the loop's code.
A call in the loop of a function that the program calls nowhere else is `alwaysinline` in the
copy, and the callee's ops count toward the 400. LLVM inlines an internal function's only call
almost whatever its size, but each of two calls only if it is cheap: the copy's second call once
left `float`'s `Point.__init__` out of line, 37% slower
([#1300](https://github.com/den-run-ai/pystachy/issues/1300)). The loop's call then is the
callee's last, which LLVM inlines too.
With `listguard`, inline list reads and stores carry TBAA tags under `fieldtbaa`'s root, of a
list's items pointer and of an item, so that LLVM keeps a loop's items pointers in registers
across its item stores and can vectorize the copy.

For a statically known string variable `s`, the frontend can lower `ord(s[i])` and
comparisons such as `s[i] == ":"` directly to `text.ord_at`. The comparison accepts
`==` or `!=` with a single ASCII literal on either side. The indexed read evaluates
at its original position and raises the usual indexing errors. The separate `charslots`
pass above handles the case where a local holds the character between the read and comparison.

The native recursion depth policy is not an option: `Gen.recursionscope` decides which
source functions count toward `sys.setrecursionlimit()` once the whole program is built
and summarized, before these passes, and gives exactly those functions a checked
`recursion.enter`, restorations before their returns and the effects (`R I`) of both in
their summaries. A source function counts if it lies on a cycle of direct calls and
generator resumes, or reaches `U` other than its resumes and yields; every other function
keeps at most its entry-depth snapshot (`recursion.depth`), for its handlers. Resumes of
generators that cannot recur lose their accounting (`recursion.resume` and its restoration). A cycle that reaches nothing else that
uses the depth (closed recursion) keeps its entries without restorations: lowering passes
its depth as an argument. See
[native recursion depth](internals.md#native-recursion-depth).

`tupleret` applies to a function whose every `return` returns a tuple display that the return's
own block makes (`alloc.fixed`) and that nothing but that block's `tuple.store`s reaches: a new
tuple, which CPython makes too and no code could hold. Where another `return` makes one, a
`return` of a constant tuple (below) qualifies too. A call of it whose result only
`tuple.load`s read takes the slots from the function's by-value body, `@v.<symbol>`, which
returns `{i64, ...}`; the function's own symbol becomes a wrapper that makes the tuple from them,
for every other call and use. A function that may return a constant returns `{i64, ..., ptr}`:
the last member is the constant's address, or null for a new tuple, and the wrapper returns that
constant where it is set. A function that returns another tuple on some path (`return t`),
a generator, and a function no such call reaches are lowered as before, which keeps the identity
of a tuple a function returns again. `tests/programs/containers/tuple_return_values.py` checks behavior, and
`tests/ir/tuple_return.calls` pins which calls allocate.

A tuple display of literals makes no `alloc.fixed`. `Gen.tuple_const` makes it module data,
`@tc.N`, an `[N x i64]` constant of its slots, as CPython's compiler makes such a display a
constant ([#1016](https://github.com/den-run-ai/pystachy/issues/1016)). There is one constant
for each module and items, and `()` is one for the whole program, because CPython merges a
module's equal constants. Its items are literals and the addresses of static strings, bytes
and other such tuples, so the collector need not scan it. A promoting int item (a module that
opts in to [promoting ints](python-int.md)) is held as its 64-bit literal: a tuple of 64-bit ints
is a tuple of promoting ints as it is (`big_tuple_view`), so one constant serves both types,
and a by-value return gives its Mpz words as 0; a display with `-2**63` is not one. Only displays that the parser made
(`Node.src`) qualify: one that the compiler builds, such as a call's `*args`, is a new tuple
at each run, as CPython's is. `tests/programs/containers/tuple_constant_identity.py` and
`tests/programs/imports/tuple_constant_modules.py` check identity, and
`tests/ir/tuple_const.calls` pins that such displays allocate nothing.

Scalar list displays with at least 32 literal `int`, `float` or `bool` items use
immutable `Data("listdata")` slots and one `list.from_const` operation. The normal
item typing and coercion runs first. The runtime helper always allocates a fresh
scanned header and pointer-free item array, then copies the exact eight-byte
slots; float signed zeros and other bit patterns are not converted. The frontend
emits one copy operation regardless of the item count. The helper remains
eligible for LLVM inlining, preserving small-constant simplifications; LLVM
controls the eventual copy expansion and optimized code size.
Small, mixed, pointer-bearing, tuple and computed displays retain ordinary
construction, as do all dynamic-Any and promoting-int program graphs. The data
pool is module state like string constants: function save/restore and dry typing
may retain immutable entries; a whole-program retry constructs a new `Gen`.
`test_typed_list_constants.py` guards instruction growth and these boundaries;
the differential literal fixtures and `listprobe` check fresh storage, mutations,
exact slot bits, allocation kind and collection.

A field's TBAA tag names the class whose struct lays the field out. A derived class's struct
begins with its base's, flags included, so an inherited field has its base's tag whichever class
a reference names, and two references to one object agree (the rule of `Gen.disjoint`). The
tags hang from a root of their own, so LLVM never sets them apart from the accesses of
`runtime.c` (clang's root) or of `runtime.py` (its own): only the program's field accesses are
told apart from each other. Tuple slots, union payloads, container slots and runtime calls carry
no tag. `tests/programs/classes/field_alias.py` checks the orders that a wrong tag would change, and
`tests/ir/field_tbaa.tbaa` pins the tags (`tools/check_ir.sh`).
Dictionary fusion is deliberately bounded; it does not promise to combine every equivalent
lookup. Calls that may mutate containers, joins and exception handlers limit reuse.
Unpacking a list (`a, b = xs`, `a, *b, c = xs`) reads its items with `list.load` whatever
the switches: its length check has passed, and no code that could shorten it runs before
the reads. Reads interleave with stores only when every target is a plain name; any other
target (a setter, a subscript, a nested tuple whose item has `__iter__`) is stored only once
every item is read, as CPython does.

<a id="72-exceptions-m5-10"></a>

## Exception lowering

Before lowering, `Blk.handler` identifies the enclosing landing block. This implicit
exception edge is included when optimization passes compute predecessors; handler paths
cannot reuse facts that are valid only at the end of a successful try body.

After optimization, `Gen.eh_ir` turns covered may-raise calls into LLVM `invoke` operations.
A local `raise` or `throw` can branch directly to its handler. Unused landing pads are removed;
a function that needs no remaining landing pad gets no personality function. The post-pass
verifier checks unwind edges and rejects leftover unprotected may-raise calls in covered blocks.

The runtime uses table-driven native unwinding, rather than the error-flag scheme considered
in the original design. `finally` and `with` cleanup are part of the shipped implementation;
see [architecture](internals.md#errors-and-cleanup) for the runtime overview.

## Binding lifetime

The collector finds an object through the stack and registers, so an object that
optimized code no longer reads may be collected while a local still names it.
CPython keeps it until the name is bound again or the function returns, which weak
references and `id()` of an `Any` value observe. `Gen.keep_bindings` therefore adds,
before each `ret` and `ret.none` of a function that may collect (`A` or `U`, or `R`
with a handler of its own), a `mem.load` and a `keep` of each local slot and of each
parameter that no slot holds whose type may hold or reach such an object, as Go's
`runtime.KeepAlive` does ([#2148](https://github.com/den-run-ai/pystachy/issues/2148)).
Reaching is a closure over the type graph (`keep_related`, `keep_reaches`): the weakly
referenced classes, their bases and subclasses, roles and Protocol classes, then every
class with a field that reaches one; a container, tuple, `Any`, callable or other type
that does not say what it holds reaches any. With an `id()` of an `Any` value in the
program's own modules (`Gen.idseen`; not `lib/`'s), every pointer slot and box slot is
kept. A program that makes no weak reference (`Gen.weakcls`) and has no such `id()` gets
no keep, nor do runtime mode and slots that `IFn.unkept` names (comprehension variables,
and names that `del` or an `except ... as` clause's end unbinds). A generator function keeps
its slots themselves before each `gen.ret`: its `keep` names the slot's address (the `kept`
type class, which the IR check holds to the function's own slots), so the slot stays in the
coroutine's frame, which the collector scans while the generator is suspended, until the
generator finishes and clears that frame. Nothing loads the object for that keep, so no
register keeps a copy that a later prologue could store on the stack once the frame is
cleared; a parameter that no slot holds is kept by its value
([#2154](https://github.com/den-run-ai/pystachy/issues/2154)). A binding of a generator or
an iterator is kept like any other: a finished generator's frame and an exhausted iterator
hold nothing, as CPython's
([internals](internals.md#generators)). A name bound again to a
value of another type takes a new slot there (`IFn.retired`), whose first store on each
path ends the old slot's binding: `clear_retired` stores null into the old slot before
it, so a return after it keeps no object. Nothing keeps the old object from its last read
to that store ([#2164](https://github.com/den-run-ai/pystachy/issues/2164)). A
`callbacks` version copies both maps from its function, and `unionslots` moves a split
new slot's entry to its tag; where a pass leaves no store into the new slot
(`charslots`), the old slot is not kept, as before. It runs in
`finalize_program()` after the passes and `eh_ir`, so no pass moves or drops a keep and
no label is renumbered; `PYSTACHY_IRCHECK` verifies each function it changes. LLVM
lowers `keep` to an empty `asm sideeffect` that reads the value, which keeps it in a
register or stack slot the collector scans, and on the LLVM Wasm route in a local that
`spill_roots.py` stores at each collecting call (`wasm32_ir.py` gives the asm a `local.get`
of it, which an empty asm would not emit). The direct Wasm backend emits nothing
for it and counts it as a use, so its typed-IR liveness keeps the value in the frame of
each collecting call before the return; an op is needed for that, which a keep added
only at LLVM lowering would not give.

## Machine lowering

`IRModule.lower` begins with `IRModule.erase_casts` (see [casts](#casts)) and `IRModule.machine_ir`, the last
typed-IR stage. Until then a read of a
runtime layout keeps its meaning: `list.len`, `union.tag`, `union.payload`, `union.raw`,
`dyn.type`, `dyn.payload` and `dyn.raw` carry their receiver's type, effects and guard proofs
through the passes, the verifier and the inspection snapshots. The stage rewrites each into the
`mach.addr` and `mach.load` operations that other header reads already use, from one table of
word offsets (`WORD_READS` in `machine_ir.py`). The LLVM printer has no case for a layout read
and rejects one that reaches it.

The rewrite keeps every value number, label and source line, so the emitted LLVM is unchanged.
Where the IR is verified, `IRModule.verify_machine` then checks that no layout read is left and
that machine memory operations keep their shape; only there may a `mach.load` give a payload's
opaque `%slot`. Other layout-dependent operations are still printed directly. Inline list
items need a struct address and TBAA tags that `mach.addr` cannot express, and `tupleret`
decides a fixed tuple's slots while its function is printed.

<a id="13-defects-found-on-the-way"></a>
<a id="6-migration-plan"></a>
<a id="61-the-oracle"></a>
<a id="62-steps"></a>
<a id="63-the-first-steps-in-detail"></a>
<a id="64-behaviour-fixes-and-the-resolver-track"></a>
<a id="65-cost-and-budget"></a>

## Validation

The compiler verifies the IR of every program it compiles (`Gen.verify`, the passes' contracts and
`IRModule.verify_machine`), and `PYSTACHY_IRCHECK` says what a finding is and how often a
function is verified.

- Unset or empty, a function is verified as analysis leaves it and, where a pass, exception
  lowering or `keep_bindings` changed it, once more as it is lowered. A finding ends the
  compilation once it has its result, as an error on stderr: one line for each of the first five
  functions, by their IR's names, and a count of the rest, the first saying that this is the
  compiler's own check of the code it generated, not an error in the program, asking for a
  report and naming `PYSTACHY_IRCHECK=warn`. Nothing is run, written or
  [cached](program-cache.md). A finding in an attempt that the driver discarded (a
  [trial](internals.md#frontend-and-specialization) that failed) is one too, as one "in an
  attempt whose result was discarded". Bad IR that one pass makes and a later stage removes
  again is not seen.
- `PYSTACHY_IRCHECK=warn` verifies as the default does, and a finding is a warning on stderr
  instead, in the same lines: the program compiles exactly as it does without the check, and a
  compilation that warned is not cached. Only a finding in the result's own IR says that the
  compiled program may misbehave.
- With `PYSTACHY_IRCHECK=1` a finding is an internal error, as the rules of this page state it
  ("with `PYSTACHY_IRCHECK=1` the verifier rejects"). A function is verified again after each
  pass and stage that changed it, so the error comes where the bad IR was made, in a trial too,
  and `runtime.py`'s IR is verified as well. The tests and `make check-ir` run so.
- `PYSTACHY_IRCHECK=0` verifies nothing: the check takes 1.8 times the compiler's own
  compilation, which the bootstrap therefore runs without it.

`tools/test_typed_ir_check_modes.py` holds the four modes to this.

- `make check-ir` verifies generated IR, among its checks each operand's type against its
  value's [definition](#operation-reference) and each op's [source line](#locations), and checks
  IR probes, including calls, function attributes and effect summaries.
- `tools/typed_ir_ops.py --check` fails when the [operation reference](#operation-reference)
  differs from `OPS`.
- `tools/typed_ir_text.py verify tools/fixtures/typed_ir/invalid.tir` holds the verifier to
  the error each function of the file expects, `classes.tir` holds the verifier's class view
  to the classes its module declares, `fields.tir` its `field.addr` rule to their structs
  (see [text form](#text-form)), `structure.tir` its [control-flow](#control-flow) rules,
  `definitions.tir` its SSA rules and `container_stores.tir` what a
  [runtime call](#runtime-calls) stores into its receiver.
- `tools/test_typed_ir_compile.py` (in `make check-fast`) prints a sample of programs' modules,
  verifies and compiles them from text and requires the compiler's LLVM byte for byte, and a
  module whose text breaks a verifier rule is not lowered;
  `tools/typed_ir_text.py roundtrip` measures it for any programs.
- `make check-runtime` checks runtime signature/effect declarations.
- `make irsame` and `make irsame-py` compare a refactor's IR, diagnostics and exit status with a
  reference compiler. Behavior changes need their own explicit tests, not a byte-identical promise.
- Bootstrap validation compares the CPython-hosted and native compilers; differential tests
  run supported programs against CPython through JIT and AOT.

<a id="what-the-check-trusts"></a>
What the check takes from the frontend without proving it:

- A closure's cell keeps its union facts where the generator that reads it suspends
  (`UnionProof.yieldcells`), though its owner may store the cell meanwhile: the frontend tests a
  captured variable again after a yield where its owner may bind it
  ([`specs.py`'s `STALE`](../src/pystachy_compiler/specs.py), `variables.py`'s `cell_stale`;
  [#2276](https://github.com/den-run-ai/pystachy/issues/2276)).
- A closure's `ownedcells` attribute (`IFn.ownedcells`): that only the owner of each named cell's
  variable stores it, and that the owner does not run during the closure's calls. The frontend
  names a word where no nested function assigns the variable (`nonlocal`) and the owner is no
  generator or coroutine that a call may resume (`Closure.nlw`, `Closure.resumed`); the proofs
  then keep the cell's facts across any call
  ([#2277](https://github.com/den-run-ai/pystachy/issues/2277)).
- `gen.value`'s type where the function does not show what made the handle (a generator that a
  parameter, a container or a field holds): the generator's result type as the frontend gives
  it, and, everywhere, that the generator has finished
  ([#2286](https://github.com/den-run-ai/pystachy/issues/2286)). The frontend emits none such
  today: it takes the value of `yield from` only where it delegates to a call of a generator
  function, and `await`'s handle has its coroutine type, so every `gen.value` has a producer the
  verifier sees.

See the [testing guide](testing.md) for the full workflow. Historical corpus sizes and
self-compile timings in the design log are not current test totals or performance claims.

## Text form

`tools/typed_ir_text.py` prints a module's or a function's IR as text and parses it back. One
instruction is one line: its results, the operation, its fields, its typed operands, its labels,
its result type and, on request, its [location](#locations).

```text
L7:
  %t10 = mach.load(%ptr %h.5) : int
  %t11 = list.len(list[float] %t4) : int
  %t12 = num.cmp < (int %t10, int %t11) : bool
  cbr(bool %t12) -> L13, L9
L13:
  %t14 ~%t28 ~%t29 ~%t30 = list.load(list[float] %t4, int %t10) : *float
  %t15 = slot.unpack(*float %t14) : float
```

A result is written as operands name it: `%tN`, or a slot's register (`%samples.2 = slot
name=samples : list[float]`, `%h.5` for an unnamed one). A `~` marks a temporary of the
operation's lowering, which no operand names: in `~%t6 %t7 %t8 = ovf + (int %t4, int %t5)`,
`%t6` is the `{i64, i1}` pair that the sum `%t7` and the overflow flag `%t8` are read from.

The fields follow the operation's name, each as `NAME=VALUE` by the name its
[row](#operation-reference) gives it: `rt entry=repr descriptor=Li`, `field.addr index=1`,
`tuple.load item=int index=1`, `check message="KeyError: 'k'"`. An operator is written bare,
first: `num.cmp <`, `scalar.bin fmul`, `ovf +`. A field that holds its default (`""` or 0) is
omitted, and one that its operation's row does not name is written by its letter (`s=`, `k=`,
`x=`), so that a record the verifier rejects still prints. A value is quoted where it holds a
space or would read as a field.

Types are the compiler's canonical strings. Most are Python's (`int`, `list[float]`,
`opt[int]`); `&X` is the address of storage that holds an `X`, so `mem.load(&int %s.3)` reads
the slot at `%s.3`, and `*X` is an eight-byte word that holds an `X`, as `list.load` returns a
list item; `%ptr`, `%byte`, `%i32` and `%slot` are machine types with no Python meaning.

A text holds functions alone, or a module: its attributes on its `module` line, the first
the text's [version](#versions-and-grammar), its declarations between that line and `}`, then its
functions, each written as it is alone. `print` writes a typed-after snapshot as a module. Its
first declarations are the snapshot's tables of the program's classes, DynTypes and class
layouts, which the verifier reads (the module's other attributes and lowering's declarations,
below, are left out here):

```text
module version=4 complete opts=[...] {
  class Both base=Storage roles=[Reader] tag=1 fields=[" class":int value:int " Storage.0":bool " Storage.box.0":dyn] flags=[value:2] boxes=[value:3]
  class Reader overlaps=[Storage] tag=2 fields=[" class":int]
  class Storage overlaps=[Reader] tag=3 fields=[" class":int value:int] flags=[value:2] boxes=[value:3]
  dyntype @dt.Both kind=obj cls=1 flags=[role] base=@dt.Storage role=@dt.Reader payload=Both
  layout Both descriptor=@dt.Both base=@dt.Storage role=@dt.Reader number=1 members=[int int bool dyn]
}

function @m.Storage.__init__.1(self: Both, value: int) -> None effects=wO {
```

A class gives its single base, a class of the program or a builtin exception class; its
fieldless secondary bases (`roles`); the unrelated classes it shares a subclass with
(`overlaps`); its `tag`, the number its objects' class word holds (0, omitted, where they
have none); and its struct, as `field.addr`
indexes it. `fields` lists its fields in order with their types, and `flags` and `boxes` give
the index of a field's "is assigned" flag and identity box. A hidden field's name begins with
a space, so it is quoted. A class's own flags take the indexes after its fields, and its own
boxes those after its flags. A derived class's struct begins with its base's, so the base's
flags and boxes are hidden fields of it: `Both` keeps the flag and identity box of `value` at
2 and 3, where `Storage`'s struct has them, as its fields `" Storage.0"` and
`" Storage.box.0"`. A `dyntype` is a DynType that the program emits for dynamic values, with
its kind and flags by runtime.c's names for them (`DK_OBJ` is `obj`, `DF_ROLE` `role`), its
class number, its base and role DynTypes and the static type of its boxes' payload, and a
`layout` is the struct of a class that has one, by its members' types. No declaration spells
an LLVM type: lowering derives each member's (`struct_types`), and a backend its own. A field
that holds its default (`""`, `[]`, `{}`, 0 or false) is omitted.

A typed-after snapshot is taken at the lowering boundary, once finalization has run, and its
module also holds everything else that LLVM lowering (`Gen.lower_program`: `gen_lower`,
`gen_lower_module` and their helpers) reads: the module's attributes, lowering's declarations
after the layouts, in their order, and each function's attributes after its effects. Of a
program with a class, a dict filled after it was made empty and a recursive function (some of
its declarations left out):

```text
module version=4 complete opts=[charslots listget listguard dictfuse tupleiter listfast moduleints fieldtbaa tupleret unionslots nullcheck allocelide callbacks] {
  class Point fields=[x:int y:int]
  hole 1 type=dict[str,int]
  global @g.counts type=dict[?,?]
  global @g.points type=list[Point]
  root @g.counts
  root @g.points
  const @s.2 kind=string text=a
  const @tc.0 kind=tuple text=tuple[int,str] items=(int 1, str @s.2)
  runtime dict.new
  runtime recursion.enter
  keykind dict[str,int] kind=1
}

function @f.fact(n: int) -> int effects="R I" name=fact rdepth=%t1 closed {
```

<a id="lowering-state"></a>

| What lowering reads | In the text |
|---|---|
| The optimizations on (`Gen.opts`: allocelide, fieldtbaa, listguard), exceptions on (`Gen.eh`), generator `send`/`throw` (`gproto`), the dynamic Any and promoting int opt-ins (`dynamic_program()`, `int_program()`) | module attributes `opts`, `exceptions`, `protocol`, `dynamic`, `promoting` |
| Each class's struct (`struct_types`, `field_tag`, `ref_free`) in `Gen.classes` order, its base, `exc` and `mod` (`fn_home`); the class templates (`Gen.tmpl`) and interfaces (`Gen.ifaces`), which have no struct | `class`, in the compiler's order, with `template`, `interface`, `exception`, `module` |
| The types of holes (`Gen.holes`) and the key kinds of their dicts and sets (`Gen.keykinds`, `builtkinds`) | `hole N type=T`, `keykind T kind=K built=K` |
| LLVM line tables (`Gen.source_lines`, `PYSTACHY_DEBUG_LINES`): the program's files (`diagnostics.FILES`), the directory their nodes name, each definition's line (`f.node.line`) and each instruction's (`Ins.line`) | module attributes `debuglines`, `directory`; `file N path=PATH`; function attribute `line`; each instruction's location, which a module with line tables prints |
| An extension module's name (`Gen.ext`, `pystachy ext`) and the functions CPython sees, in the order of its table (`IRModule.exports`, `extension_entries` of `Gen.funcs`: `gen_pyext`) | module attribute `extension`; `entry SYMBOL` |
| Runtime.py's module (`Gen.rtmode`, `pystachy rt`) and the runtime functions it defines rather than declares (`Gen.rtdefs`, by C name) | module attribute `rtmode`; `rtdef NAME` |
| Globals (`Gen.globs`) and the GC roots `@main` hands the runtime (`gcroots`) | `global SYMBOL type=T`, `root VALUE` |
| Module data (`Gen.consts`, and its `@tc.` constant tuples, `tconstdata`) | `const NAME kind=K text=... refs=[...] items=(T V, ...)` |
| Runtime functions and data declared, in order (`Gen.rtfns`, `rtdatas`) | `runtime KEY`, `rtdata SYMBOL` |
| Extern and C ABI plans (`Gen.externs`: `ExternDecl`) | `extern KEY symbol=... params=[...] result=...` and the plan's fields |
| The object dispatchers' classes (`Gen.ocls`, `ocmp`, `hcls`, `one`, `xobj`: `gen_dispatch`) | module attributes `objects`, `compared`, `hashed`, `unequal`, `crossed` |
| Generator types that never recur (`Gen.genplain`) | module attribute `plain` |
| Whether the program can observe when an object dies (`IRModule.lifetimes`, where a finished generator zeroes its slots): the classes it makes weak references to and its `id()` of an `Any` value (`Gen.weakcls`, `idseen`) | module attributes `weakrefs`, `ids` |
| Closed recursion (`Gen.rdpass`, `IFn.rdepth`) and tuples returned by value (`vrets`, `vconst`, `vcalls`) | function attributes `closed`, `rdepth`, `tupleret`, `tupleconst`, `tuplecalls` |
| A function's `FnInfo` (`name`, `cls`, `deco`, `nullable_self`, `mod`, `node.kind`, `export`, `pyexport`, `extern`, `gret`) and its casts' numbers (`IFn.casts`, which `erase_casts` renumbers by) | function attributes `name`, `class`, `decorator`, `nullable`, `module`, `kind`, `export`, `pyexport`, `extern`, `gret`, `casts` |
| `IFn.ps`, `pads` and `n` | derived from the parameters not typed `None`, the landing ops and the largest number the function names (its casts' too); the printer names a function whose `ps` or `pads` differ `unsupported` |
| Lowering's own state (`IRModule.llvm`: output, TBAA tags, helper flags and function scratch) | none: lowering starts it empty |

The module also holds what the [verifier](#validation) reads beyond its functions, classes and
holes:

| What the verifier reads | In the text |
|---|---|
| The tag number of each type a union holds (`Gen.utags`), each module global's type (`gtypes`), each named recursive type (`recursive`), the exception classes whose objects are made (`xcls`, which `opfx` reads of an `E` call) | module attributes `unions`, `globaltypes`, `recursive`, `excclasses` |
| A specialization's class template (`ClassInfo.origin`), a second builtin exception base (`excsecond`), a class with no objects or one that cannot be compiled (`excluded`, `bad`, which `ClassProof`'s domains leave out) | `class` fields `origin`, `excsecond`, `excluded`, `bad` |
| The builtin container a class derives from (`Gen.bsubn`, `bkind`) and the type its objects begin as (`bsub`), which the class view reads | `class` field `builtin`: `list[int]`, or `list` where the type is not decided |
| The DynType of each payload type boxes hold (`Gen.dyntypes`, `dynfnt`), which the dynamic proof reads alike | `dyntype ... payload=T` |
| Each function by its symbol (`Gen.fll`) and its effects (`IFn.fx`), which calls and the union proof read | the functions, and each one's `effects` |

`tools/inspect_compiler.py` takes these at the boundary with lowering's state (`lowering_state`).

Lowering asks the frontend nothing: it reads an `IRModule`, which `Gen.ir_module` takes once
finalization has run. The module holds Gen's tables themselves, not copies; where lowering only
asks whether a name is in a table (`rtdefs`, interfaces) it holds the names. Lowering's
operations are specialized to the module, not to `Gen`, so the self-hosted compiler rejects a
lowering read of state the module does not hold.

The key kind of a dict or set that a hole made (`key_kind`) may add a descriptor's string
constant or number an object class, which lowering used to do; `Gen.key_kinds` now resolves them when finalization ends, in the order lowering reads them, and
lowering reads the tables. `complete` says that a module holds this state; `unsupported` names
what the printer found it cannot hold yet.

`compile` builds a fresh `Gen` that holds a module's state (`gen_for_module`), runs the
compiler's verifier on each of its functions (`Gen.verify`, as `PYSTACHY_IRCHECK=1` checks the
program once finalization has run) and then the compiler's own `Gen.lower_program`, with the
module's opt-ins set as both read them. A module printed from a snapshot compiles to the LLVM
module that the compiler emitted for the program, byte for byte, as MLIR's printed modules
round-trip, and a module whose functions do not verify is not lowered:

```sh
python3 tools/inspect_compiler.py prog.py --output /tmp/inspect --typed-after-only
python3 tools/typed_ir_text.py print /tmp/inspect/typed-after.json > prog.tir
python3 tools/typed_ir_text.py compile prog.tir -o prog.ll  # (prog.ll is /tmp/inspect/llvm.ll)
python3 tools/typed_ir_text.py roundtrip tests/programs/*/*.py --jobs 2
python3 tools/typed_ir_text.py roundtrip tests/ffi/ext/fastmath.py --extension  # (as pystachy ext compiles it)
python3 tools/typed_ir_text.py roundtrip runtime.py --runtime  # (as pystachy rt compiles it)
```

`roundtrip` does the first three steps for each program and compares the LLVM, which
[`tools/test_typed_ir_compile.py`](../tools/test_typed_ir_compile.py) requires of a sample:
classes, closures, generators, exceptions, unions, dynamic Any, promoting ints, tuples returned
by value, closed recursion, key kinds, object dispatchers, C externs, an extension module and a
runtime module. `compile` fails closed: it refuses a module that is not `complete`, one that names
something `unsupported` and one with a function that does not verify, which it names with the
verifier's first error. A
module with LLVM line tables (`PYSTACHY_DEBUG_LINES`, which an executable's build turns on)
gives its files, their directory, each definition's line and each instruction's location, and
compiles to the same tables. An extension module (`inspect_compiler.py --extension` inspects a
program as `pystachy ext` compiles it) gives its name and its entries, each a public function of
the main module that it compiles, which `compile` requires. Runtime.py's module
(`inspect_compiler.py --runtime` inspects a file as `pystachy rt` compiles it) is `rtmode` and
names the runtime functions it defines under their C names (`rtdef`, `Gen.rtdefs`), which
lowering does not declare; each is the module's function `@NAME`.

Printing and parsing are inverse: a module or a function printed with its locations parses to
the record it was printed from, and a text that is not in the printed form is rejected. A function record holds
a function's symbol, parameters, return type, effects, attributes, slots, blocks, check targets
and loops, as the [inspection snapshots](compiler-inspection.md) do, and a module record holds
its attributes, the declarations and its function records. `to_ifn` builds the compiler's own
`IFn` from a function record, so a test writes IR as text, runs the verifier or one pass and
compares the printed result: [`tools/test_typed_ir_text.py`](../tools/test_typed_ir_text.py) runs `listget`
on [a fixture](../tools/fixtures/typed_ir/score_samples.listget.before.tir) that way, and
checks that the fixture is what the compiler emits. Besides tests and review, the text is what
the [WebAssembly emitter](../wasm/README.md) compiles a program from (`wasm/build.sh tir`), so
two parsers read it: see [versions and grammar](#versions-and-grammar).

`verify` runs the verifier on each function of a text file, as MLIR's `-verify-diagnostics`
does. A comment line `; expected-error {{MESSAGE}}` says that the function's verification
fails with an error containing MESSAGE in the block that holds the line, and a function
without one must verify. The verifier stops at its first error, so a function expects one
at most. [`invalid.tir`](../tools/fixtures/typed_ir/invalid.tir) breaks one rule per
function: each kind of shape and type rule of an operation's row, some operations' own
checks, block structure, and the values operands name. Its last function verifies. A
module's functions are verified with its classes, which the class view of an operand's type
relates by their bases, secondary bases and overlaps, and with its holes and its other tables
that the verifier reads; a function list
declares no class, and each hole it names has the type that its own op gives the container.
[`classes.tir`](../tools/fixtures/typed_ir/classes.tir) reads a class as its base, as a
derived class, as a secondary base, as a class it overlaps and as `object`, which verify, and
as unrelated classes, which do not. A `field.addr` addresses a member of its class's declared
struct, at the member's type: [`fields.tir`](../tools/fixtures/typed_ir/fields.tir) addresses
fields, flags and identity boxes, a base's among them, which verify, and indexes past a
class's struct and members at other types, which do not. A struct that no class could have,
such as a field declared twice or a flag past the class's members, is an error of the text.

### Versions and grammar

A module's first attribute is its text's version, `version=4` (`TEXT_VERSION` in
`tools/typed_ir_text.py`); version 2 added LLVM line tables, extension modules and runtime.py's
module, version 3 the verifier's tables (`unions`, `globaltypes`, `recursive`, `excclasses`)
and class fields (`origin`, `excsecond`, `builtin`, `excluded`, `bad`), and version 4 the class
flag `interface`. What a module text means changes
only with its version, so that the WebAssembly emitter's own parser (`wasm/tir_wasm.py`,
written in the subset to compile natively) and any other reader can tell a text they were not
written for. `parse` and `tir_wasm.py` refuse another version, and the module that
[`test_typed_ir_text.py`](../tools/test_typed_ir_text.py) writes holds the form.
A text of functions alone has no version and reads as a module's functions do.
Declarations, attributes and loop fields follow the compiler's tables, so a text is
read by the same compiler's tools.

A text is lines: `NL` ends one, a blank line and a line that starts with `;` are skipped, and
no line ends with a space. In EBNF, with spacing as written:

```text
text        = module | { function } ;
module      = "module" fields " {" NL { "  " declaration NL } "}" NL { function } ;
declaration = keyword " " atom fields ;
keyword     = "class" | "dyntype" | "layout" | "hole" | "global" | "root" | "const"
            | "runtime" | "rtdata" | "extern" | "keykind" | "file" | "entry" | "rtdef" ;    (* in this order *)
function    = "function " atom "(" [ param { ", " param } ] ") -> " atom
              [ " coroutine" ] [ " effects=" atom ] fields " {" NL
              { "  " instruction NL }                            (* its slots *)
              block { block } { cold NL } { loop NL } "}" NL ;
param       = atom ": " atom ;
block       = atom [ " handler=" atom ] ":" NL { "  " instruction NL } ;
instruction = [ result { " " result } " = " ] atom [ " " atom ] fields
              [ " (" [ operand { ", " operand } ] ")" ] [ " -> " atom { ", " atom } ]
              [ " : " atom ] [ " loc(" [ int ":" ] int ")" ] ;
result      = [ "~" ] atom ;
operand     = atom " " atom ;                                    (* its type, its value *)
cold        = "cold " atom " -> " atom ;
loop        = "loop" fields ;
fields      = { " " key [ "=" value ] } ;                        (* a flag is its bare key *)
value       = atom | int | "[" [ item { " " item } ] "]" | "(" [ operand { ", " operand } ] ")" ;
item        = atom [ ":" ( atom | int ) ] | "(" operand ")" ;
atom        = bare | string ;
```

The first block is `entry`, every block has a label of its own, and a field that holds its
default is omitted. Which keys a line takes, in which order and of which kind, is in tables:
`MODULE_ATTRIBUTES`, `DECLARATIONS`, `FUNCTION_ATTRIBUTES` and the loop fields of
`tools/typed_ir_text.py`, and an operation's [row](#operation-reference) for its instructions
(an operator is the bare atom after the operation's name). A `bare` atom is not empty, holds
no white space, `"`, `(` or `)`, closes each `[` it opens, and has no comma outside brackets;
any other atom is written as a JSON `string`.

### Locations

Every instruction records its source location in `Ins.line`, as every MLIR operation carries a
`loc`: the line of the statement it implements, numbered as diagnostics number lines (a file's
index times 10,000,000 plus its line). The frontend gives each op it builds, slots included,
the line it is compiling. A function's prologue (entry depth, parameter stores, cells) takes
its `def` line; module code's prologue takes its block's line 1, which the compiler numbers in
the main program's file even for an imported module. A pass gives an op it creates the line of
the op it derives from: listguard's tests take their loop's line, a depth restoration its
`return`'s and exception lowering's branch its `raise`'s. With `PYSTACHY_IRCHECK=1`, the
verifier rejects an op without a line in any function the compiler built (`IFn.located`), but in
a shared raise block that checks of several lines reach, which line tables number 0 as LLVM
numbers merged code. IR written as text may leave lines unknown (0), as MLIR's verifier
accepts unknown locations.
Only LLVM line tables (`PYSTACHY_DEBUG_LINES=1`) print them.

Text holds locations only on request, as MLIR prints them only with `-mlir-print-debuginfo`, or
where its module has line tables, which read them:
`print --locations` appends `loc(12)` for line 12 of the main program's file and `loc(3:12)`
for line 12 of file 3, the snapshot's `files[3]`. The parser reads either back, and an
instruction without one has line 0.

The optional [Lean shape checker](../tools/lean_boundary/SHAPE.md) reads the same records
and the operation table. For the functions it accepts it proves the table's counts and
fields, one terminator at each block's end, resolved labels, one definition for each value
number that an operand reads, and that the definition is reached on every path to the read.
It proves no typing or lowering property.

<a id="73-a-webassembly-gc-backend"></a>
<a id="74-the-cpython-extension-mode-4-4"></a>
<a id="77-other-gains"></a>
<a id="78-what-stays-out-of-scope"></a>
<a id="8-risks"></a>
<a id="9-open-questions"></a>

## Remaining work

Typed instruction coverage is complete for the LLVM backend, and a module's [text](#text-form)
holds what lowering and the verifier read of a program: printed at the lowering boundary, it
verifies and compiles to the compiler's LLVM, as does runtime.py's module; its tables follow `Gen`'s, and its
[version](#versions-and-grammar) changes with its form. Both backends lay runtime.c's records out from one table,
`specs.RTRECORDS`, which `make check-runtime` checks against runtime.c's structs; the
`rt-abi` verification stage checks `Str`'s header in literals, runtime.c and both CPython glues
as well. A value has one type, as
MLIR's do, but where a view of `TYPE_VIEWS` reads it: an empty container or a first `None`
takes the type the frontend decides for it and a runtime call's word is read by `cast bits`,
and `opt[U]` read as `U`, a narrower class and a narrower union need a proof (see
[reads of optional values](#reads-of-optional-values)). The frontend still decides those
types while it builds, though, and compiles the whole program again where one proves wrong.
[#1718](https://github.com/den-run-ai/pystachy/issues/1718) makes those decisions explicit
and checked; deciding them before building, without restarts, is
[#1804](https://github.com/den-run-ai/pystachy/issues/1804). WebAssembly GC, more general check elimination and a
Python-object representation backend are design possibilities, not supported modes.

CPython extension modules **are supported** through `pystachy ext` and boundary wrappers.
They do not implement the historical proposal to represent all compiled containers as
CPython objects. See the [FFI guide](ffi.md) for the actual boundary contract and limitations.
Explicit [closed scalar unions](language/typing.md#closed-scalar-unions) are supported.
[Bounded native reference unions](language/typing.md#native-reference-unions) also
support explicitly declared class/file alternatives. Experimental [dynamic `Any`](dynamic-any.md)
supports boxed values whose types are determined at runtime in modules that opt in with
`# pystachy: dynamic-any`. Modules without the comment retain inference-only `Any`.
This is bounded compiled support, without runtime compilation or unrestricted Python dynamism.

Mixed scalar/list/dict unions permit finite, explicitly written nesting. The
[recursive value-alias prototype](language/typing.md#recursive-value-aliases-prototype)
also supports module-level PEP 695 closed recursive unions such as
`type Tree = int | list[Tree]` and the native JSON codec's recursive value type.
Named edges retain a finite type graph rather than repeatedly expanding canonical strings.
Aliases with the same members name one graph, a generic alias one per type arguments, and
existing mutable list/dict storage remains invariant.
Mutual recursion and recursive shapes outside that documented
form remain unsupported. Runtime traversals have recursion guards; the
[JSON codec's depth and integer limits](json.md) are separate from the type graph.

<a id="appendix-a-how-this-design-was-chosen"></a>
<a id="appendix-b-prior-art-and-the-measurements-behind-the-exception-and-none-designs"></a>
<a id="b1-prior-art"></a>
<a id="b2-exceptions-three-lowering-strategies"></a>
<a id="b3-none-and-optional-pointers"></a>
<a id="b4-generators-later"></a>
<a id="appendix-c-where-the-implementation-departs-from-the-design"></a>

## Design history

The [archived design](https://github.com/den-run-ai/pystachy/blob/06e3ad5d08514ba31fb231fe4636a962fe6578e3/docs/archive/typed-ir-design.md) preserves the original goals, migration
sequence, prototype measurements, prior-art links and implementation-departure log.
Its [exception and optional-value analysis](https://github.com/den-run-ai/pystachy/blob/06e3ad5d08514ba31fb231fe4636a962fe6578e3/docs/archive/typed-ir-design.md#appendix-b-prior-art-and-the-measurements-behind-the-exception-and-none-designs)
explains rejected alternatives. The historical [prototype diff](https://github.com/den-run-ai/pystachy/blob/30b51d9169d802563380216b6352df561b7d8fc8/docs/typed-ir-prototype.diff) applies to
`bd4cd6a`, not current source. Proposed operations and unsupported feature sketches there
must not be read as executable examples for today's compiler.
