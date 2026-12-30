# Lean compiler safety checks

The checkers prove selected properties of normalized generated IR. There is no
compiler-wide verified-code percentage: obligations overlap, and a theorem about
the model does not establish that the exporter or runtime implements that model.

| Area | Enforced property | Current boundary |
|---|---|---|
| Typed-IR shape and def-before-use | Each instruction has the counts and fields of its row of the operation table, each block ends in its one terminator, labels name blocks, each value number has one definition that every operand reading it names, and that definition is reached on every path to each read, against a checked dominator tree ([SHAPE.md](SHAPE.md)) | Python adapter, operation table and control-flow edges, operand classification, types, effects and lowering |
| Direct Wasm tuple frames | The emitted guard leaves room for the aligned reservation above the stack floor, and normal return recovers the entry pointer | Single-function fixture bytecode, wasm32 runtime floor ABI, standard Wasm instruction semantics; excludes exceptional exits and GC roots |
| Direct Wasm object callbacks | Four-byte slots for distinct class and operation pairs are disjoint and in bounds when the table fits in wasm32 memory. A two-class emitted module installs its five callbacks and leaves unused slots zero. | Fixture start, element, code and data sections, Wasm instruction semantics, import and function bindings, and the reactor’s C layout |
| Compiler stages | Completed stages form an ordered prefix; unfinished stages block new starts; lowering follows finalization and is terminal; successful inspection reports bind the snapshot to the terminal attempt ([PIPELINE.md](PIPELINE.md)) | Python state/exporter correspondence, stage body semantics and artifact authenticity |
| Dynamic `Any` | Payload reads have matching type guards and compatible class layout prefixes | Exported layouts, runtime tag/boxing contracts and LLVM offsets |
| Reference boxing | A non-null reference round trip preserves its address, mutable aliases and abstract tracing edge | Bounded C-AST adapter, physical layout correspondence and allocator/collector semantics |
| Numeric-list identity | Initialized companions preserve identity readback and tracing after stores, reserve growth and contiguous slice/copy | Bounded C-AST and Python-AST adapters, the compiler's lowering of `runtime.py`'s fields and words, valid nonoverflowing lengths, allocation-time liveness and collector semantics |
| Lists, dictionaries and sets | Unchecked accesses have bounds/live-entry facts | Runtime effects and container contracts |
| Closure cells and calls | Captured-container facts survive only valid reads; visible callee writes invalidate facts | Independent Python body-effect scan and cell ABI |
| Promoting integers | Selected result-fit claims and actual checked `+`, `-`, `*` reconstruction paths | Other inline arithmetic, LLVM and integer runtime |
| Integer storage | Low-word, tuple-tail, narrowing and complete stack-copy obligations | Exported representations, fresh allocation and stack ABI |
| Null-check removal | Removed checks are redundant in the captured before-pass graph, including through fields, globals, closure cells and box payloads | Whole-pass equivalence, box immutability across calls, runtime effect contracts and the classes table |
| Closed unions | Inventoried tag/payload reads have nonnull/member guards, across writes and calls where no compiled code may write a union box, through joins; fields, globals, container items, closure cells, parameters and results hold members of their declared unions, each write proved (an unassigned word only where field initialization, a definition check or call order does not exclude it); payload bits are read, boxed and stored in split locals only as their box's member | Reconstruction from other tag sources, that closure cells reach closures through environments alone, split slot records, IR operand/item types, runtime callbacks' arguments, the adapter's dominance and call-graph analyses and box immutability's typed-memory and runtime ABI |
| Field initialization | Each field a class's code reads without an "is assigned" flag test is assigned before that code can see an object under construction, through `__init__`, other calls and closures called directly or through their `Callable` (whose cells stay private until an environment escapes) by inferred contracts | Class layouts and the closure layout, that only compiled allocations make objects of the program's classes and set flags after fields, that the words stored into a list or dict subclass's header form a valid header, and raw accesses of objects under construction (escapes) |
| Collector scanning | No list, dict or set whose item, value or key array may be atomic (unscanned) reaches a use, argument, return or store whose type lets that array hold pointers, and words that may be pointers are written only into scanned arrays, from the allocator, type hole, key kind and `empty.kind` that made it, with each memory word typed once for the program ([GC.md](GC.md)) | Runtime array kinds through copies, columns and writes, exported holes and key descriptors, declared and item types, every function of a program accepted; strings and buffers, roots and lifetime are not covered |

All accepted certificates are checked by Lean. Mutation controls exercise the
Python adapters, including lost inventories, exceptional edges and forged facts.
[TRUST.md](TRUST.md) lists, check by check, what each adapter asserts without proof and
which mutations of real compiled IR it must reject. Parsing, inference, specialization, collector roots and lifetime, general optimization
equivalence, exception semantics and LLVM lowering remain unproved.

[REPORT.md](REPORT.md) gives every check's current counts over the whole test corpus and
lists each function left unproved. `make lean-report` compiles each differential test program
and deviation once, runs every check on it and rewrites that report; the report records the
worker time its checks took (117 minutes in the one committed on 28 December, so at least
half an hour with the default four processes). CI runs the same checks as a ratchet: `make lean-ratchet`
([`lean_ratchet.py`](../lean_ratchet.py)) fails on a function a check leaves unproved that
[BASELINE.json](BASELINE.json) does not list for its program, and on a program or check that
does not complete ([testing](../../docs/testing.md#continuous-integration)). A change that
leaves a function unproved, or proves one, rewrites its programs' entries with
`--update PROGRAM.py` and says why in its review. Run the report after a change to typed IR, to a pass
a check covers or to a checker, and commit the report when its counts change;
`python3.13 tools/lean_report.py --status` says which of its inputs (compiler, checkers,
corpus) changed since. It keeps each program's result in `build/lean-report.jsonl` as it
finishes, and `--resume` continues an interrupted run only when both the recorded inputs
and the current checkout are clean and unchanged. Experimental runs with uncommitted
inputs need `--output`; their records cannot be resumed, even after restoring the clean
checkout. Older records without clean provenance also need a fresh run. `--status`
rejects both kinds of records as evidence for a clean checkout. `--render` always
requires another `--output`, keeping historical or experimental records' original
input provenance and labels. Generate the committed report through a full run or
a validated `--resume`, which checks the whole corpus and execution identities.
The corpus's import paths can include the repository root. Clean evidence therefore
requires all repository Python sources and `.path` sidecars to be tracked and
unchanged, including helpers outside `tests/`. Ignored Python sources, such as
`build/ref` copies, need an experimental `--output` or a separate clean worktree;
ordinary `__pycache__` bytecode files are harmless. External `.path` directories
and source/package symlinks leaving the checkout cannot certify clean evidence.
Tracked internal symlinks require indexed intermediate links and inventoried `.py` or
`.path` targets. Nested Git checkouts, submodules and existing import directories outside
the indexed tree cannot certify clean evidence; use a separate worktree or experimental
output. The audit compares actual input bytes with Git blobs, so change-suppression flags
and clean filters cannot conceal changed working source.
Import lookups also account for namespace directories, including an empty directory
that activates an optional import; untracked namespace candidates cannot certify clean
evidence. The compiler identity includes `sys.platform`, which it folds before typed
IR is generated, so a report from another host platform cannot be reused as current evidence.
The dated sweeps in each check's document explain the rejections it lists.

[GUARDS.md](GUARDS.md) describes the bounded null/union CI examples and the strict
full-corpus inventory command; full-corpus acceptance is not claimed. Removed null
checks are proved with the [access model](ACCESS.md)'s field, global and effect rules
where the finite-tag model lacks them.
Broader null/union correlations and unsupported forms are tracked in
[#1270](https://github.com/den-run-ai/pystachy/issues/1270).

The same Lean project also builds the [unchecked-access checker](ACCESS.md), which proves list
reads within bounds and reused dict entries live.
The [promoting-integer storage checker](STORAGE.md) extends the same checked
control-flow model to low-word uses, tuple digit slots and representation
crossings. Its storage model and trust boundary are separate from the dynamic
payload-tag obligations described here.

This optional developer tool checks the guards of `dyn.payload` operations in
one selected function, or in every function, of a completed Pystachy typed-IR
snapshot; `make check-lean-corpus` checks every such read of the dynamic-`Any`
test programs. It does not change compilation, dynamic-`Any` opt-ins, library
behavior or runtime checks.

[INT.md](INT.md) describes the proofs of promoting ints' fit claims and
`make check-lean-int`, which checks each such claim of the programs that opt in.

## Provenance and license

The Pystachy-specific model, proofs, examples and checker source are covered by
the repository's [MIT license](../../LICENSE). They implement a certificate
checker for Pystachy's normalized tag-state control flow, with a Python adapter
for its inspection schema. They do not import or vendor CPython models, proofs,
registries or test data from
[Broyojo/python-formalization](https://github.com/Broyojo/python-formalization).
That project's [Apache-2.0-licensed work](https://github.com/Broyojo/python-formalization/blob/17bf78a9856c06fea409349246be4a06482518d1/LICENSE)
was a reference for the discussion motivating this separate prototype.

The original payload-checker provenance review compared its three Lean source files with
that project's pinned `17bf78a9856c06fea409349246be4a06482518d1` tree, including its axiom
audit; that historical comparison found no copied implementation. The shared logical axiom names and
`Lean.collectAxioms` calls are standard Lean interfaces. This records a source
and dependency review, not a formal proof of authorship.

Current Lean imports are limited to `Std`, `Lean` and the local `PystachyBoundary`,
`PystachyLayout`, `PystachyAlias`, `PystachyCompanion`, `PystachyAccess`, `PystachyInt`,
`PystachyInline`, `PystachyStorage`, `PystachyGuards`, `PystachyPipeline` and `PystachyShape` modules;
`lake-manifest.json`
contains no external packages. The pinned Lean
toolchain is an external development dependency with its own
[Apache-2.0 license](https://github.com/leanprover/lean4/blob/v4.35.0/LICENSE).
It is downloaded for CI and is not vendored in this repository. Its license is
separate from the MIT identifiers on this project's Lean sources. Future copied
or adapted third-party code must retain its actual license and provenance.

## Build and run

Install the Lean toolchain named by `lean-toolchain` (Lean 4.35.0), with `lake`
available on `PATH`. This project has no external Lean package dependencies.
From the repository root:

```sh
make check-lean-boundary PY=python3.13

python3.13 tools/inspect_compiler.py \
  tools/lean_boundary/examples/narrowed_float.py \
  --output /tmp/pystachy-lean-example --function float

python3.13 tools/check_lean_boundary.py \
  --snapshot /tmp/pystachy-lean-example/typed-after.json \
  --function narrowed_float

python3.13 tools/inspect_compiler.py \
  tools/lean_boundary/examples/classes_and_ints.py \
  --output /tmp/pystachy-lean-classes

python3.13 tools/check_lean_boundary.py \
  --snapshot /tmp/pystachy-lean-classes/typed-after.json \
  --function dyn.call.label.0

python3.13 tools/check_lean_boundary.py \
  --snapshot /tmp/pystachy-lean-classes/typed-after.json --all

make check-lean-corpus PY=python3.13
```

The inspection output directories must be new. `narrowed_float.py` and
`guarded_state.py` exercise float, string and bool guards, a saved copy that
survives rebinding, and a loop that rechecks its tag after each reassignment.
`classes_and_ints.py` reads a class's payload after `isinstance` (its subclass
passes the test too), an int's after `isinstance(x, int)` (a bool passes too), and
each class's in the dispatcher that a method call on an `Any` value compiles to.
The checker reports the selected symbol, payload and node counts, exact
snapshot/candidate SHA-256 hashes, its scope, and its remaining trust
assumptions. Selection is by exact function name or symbol; ambiguous
selections fail. A function with zero payload reads is reported as such and
provides no evidence about a dynamic crossing.

`--all` checks every function of the snapshot that reads a dynamic payload and
reports each one's result, read count and candidate hash. Its status and exit
code are the worst function's: an error, then a rejection, then an unsupported
form. A read in a block that nothing reaches cannot run; it counts as proved
with its function. The snapshot must be a completed typed-after inspection even
when no function reads a payload.

`pystachy-boundary` and `pystachy-access` also take `--batch`: one candidate per
input line and one result line per candidate, in order, until the input ends. Lean
checks each line exactly as a run on that line alone checks it. The Python adapters
keep one such process per thread and checker, replaced after a timeout or a
malformed answer. A run's runtime start-up costs about 40 ms, where checking a
typical candidate takes a few milliseconds.

`tools/check_lean_corpus.py`, which `make check-lean-corpus` runs after building
the checker, does that for the dynamic-`Any` corpus: each differential test
program and deviation that opts in to dynamic `Any` (the compiler's own pragma
test), or whose imports reach a module that does. Imports are followed through
the program's search path as the compiler gives it (its directory, its
`NAME.path` directories, then `lib/`), each regular package's `__init__.py` on
the way, namespace packages (directories without one) included, and every import
of a file, wherever it is, so the selection over-approximates.
Each program is compiled by the hosted compiler under
`tools/inspect_compiler.py --typed-after-only`, which records only the final
snapshot, and the run fails unless Lean accepts every function that reads a
payload and, by the [unchecked-access checker](ACCESS.md), every function with an
unchecked list read or dict entry. `--list` prints the selection; named programs
are checked instead of it.

`--checker PATH` selects another built checker. `--emit NEW_FILE` writes only the
candidate program and certificate: its report says `prepared`, `checked: false`.
The output file must not already exist. A candidate can be checked directly with
`tools/lean_boundary/.lake/build/bin/pystachy-boundary < candidate.json`.

| Python command exit | Meaning |
|---|---|
| 0 | Accepted by Lean, or candidate prepared when `--emit` was requested; inspect `status` and `checked`. |
| 1 | Lean rejected the candidate proof obligations. This alone does not establish a compiler bug. |
| 2 | Selected IR uses a form outside the supported abstraction. |
| 3 | Malformed snapshot, missing checker, timeout, inconsistent checker response or another operational error. |

## What is proved

`PystachyBoundary.accepted_payload_safe` states that, if `check` accepts a
normalized program and its certificate, every reachable payload operation reads
a location whose abstract tag is one of the tags that operation accepts. The
theorem quantifies over arbitrary initial tags and every finite execution,
including loops and nondeterministic branches. It does not assume that payload
execution was already safe.

The model has copies, assignment of an unknown tag (`havoc`), guards that test
whether a location's tag is one of a finite set, unconstrained branches, jumps,
payload reads that accept a finite set of tags, and stops. A location represents
an SSA value, a mutable private slot or an immutable constant box. Copying a
location copies its current tag; subsequent reassignment does not change the
earlier copy.

Python suggests facts at each program point, each confining one location's tag
to a set. Those facts are untrusted: the Lean checker independently checks empty
entry facts, certificate length, every target, every edge transfer and every
payload obligation. A guard's success narrows a fact to the tested set and its
failure removes those tags; joins must justify their facts from every
predecessor. A cyclic certificate cannot invent a reachable fact without an
establishing guard.

The build also checks eighteen examples with kernel reduction: successful slot
reloads and a guarded loop; an int read that accepts a bool; a class test whose
None case a second guard excludes; and a switch's default case. Rejections cover
wrong values, forged facts, rebinding, unknown writes, unguarded joins, circular
facts, missing targets, a join of two tags only one of which a read accepts, and
a class read without the None exclusion. `Audit.lean` checks the transitive axiom
dependencies of the public theorems, rejecting admitted proofs, extra axioms and
native-computation assumptions. The allowed axioms are Lean's standard
`propext`, `Classical.choice` and `Quot.sound`.

## Class layouts and boxing correspondence

`PystachyLayout.accepted_layout_projection` connects an accepted payload guard
with independently checked layout obligations: every admitted concrete descriptor
must have the requested class's complete member prefix. A member records both
its source representation and LLVM storage type; two pointer fields with different
source representations are not interchangeable. Assignment flags and numeric
identity companions are members too.

The inspector exports `dynamic_layouts` from the class registry and the ordered
members used by `lower_module.struct_types`, independently of `dynamic_types`'s
DynType constants. The adapter cross-checks their payload names, class numbers,
bases, roles and inventory. Schema 3 candidates distinguish `class_payload`
from ordinary payload nodes. Each class read names its expected layout, and the
native front end constructs a prefix obligation for every tag that read admits.
Deleting a layout entry, clearing the table or downgrading the candidate to
schema 2 cannot discard those obligations. Schema 2 remains supported for the
other guard-based proof adapters. Old inspection snapshots with classes must be
regenerated to include the layout inventory.

Mutation tests change a subclass's member representation, LLVM type, order or
extent, and independently change descriptor metadata. They compare exported
layouts with emitted `%C.*` struct declarations and compile the real C Dyn/DynType
declarations to check named offsets against payload lowering. `make boxprobe`
tests the actual runtime's integer and float payload bits (including negative
zero and NaN), reference addresses and null boxing, alongside its existing GC
controls. These are ABI/runtime tests, not Lean boxing or alias-preservation
theorems. Snapshot fidelity, the adapter's classification of reads, LLVM's layout
rules and the runtime implementation remain trusted.

## Reference aliases and tracing roots

`PystachyAlias.accepted_reference_roundtrip` proves that a non-null reference
boxed by an accepted transfer and read back has exactly its original address.
`accepted_alias_write` proves equality of the entire heap update through either
alias, for an arbitrary initial heap and stored value. Copying a mutable object
does not satisfy this contract. `accepted_traces_reference` proves that the
reference occupies a traced word of the box. `accepted_root_chain` composes that
edge with an **assumed** downstream edge in an explicit reachability model; it
does not prove the downstream edge or concrete collector behavior.

`tools/check_lean_alias.py` derives the transfer from Clang's AST for the live
`pys_dyn_ref` and `gc_box` bodies. It inventories every statement of the bounded
non-null path, resolves the scanned versus atomic allocator, and extracts every
field store in execution order. It independently compiles the runtime's `Dyn`
declaration for named byte offsets and widths, then obtains the read offset by
running the actual `dyn.payload` lowerer. Lean checks the extent, scanned storage
and final symbolic word read. Overwritten or omitted reference stores, changed
field order, wrong read offsets and atomic allocations fail. Unknown C shapes,
pointer arithmetic, narrowing casts and changed result bindings fail closed in
the adapter. The native JSON front end refuses missing/extra fields and unknown
sources. Run `python3.13 tools/check_lean_alias.py` after building the checker;
`make check-lean-boundary` includes the live-runtime check, mutation controls and
the theorem's axiom audit.

`make boxprobe` separately tests bidirectional typed/Any mutations through one
native integer list, then keeps its list and numeric companion alive through
only a rooted reference box. An otherwise identical atomic box must fail to
retain the list. This negative control checks the need for the actual trace edge;
the list/companion chain is runtime-tested, not formally established by the
reference-transfer theorem.

### Numeric-list companion stores and copies

`PystachyCompanion.accepted_identity_roundtrip` proves that an identity store and
load recover the exact box address for arbitrary other memory cells.
`accepted_traces_identity` proves the stored box occupies a traced array word
for **every** valid index below capacity. `accepted_root_chain` establishes the
list-header → companion-array → identity-box chain, and
`accepted_boxed_root_chain` composes it with the preceding reference-box theorem.
These theorems replace the assumed downstream edge for this bounded list case;
they retain the assumption that the concrete collector follows scanned words.

`accepted_copy_identity` proves that reserve growth and contiguous slice/copy
retain each original item address, for arbitrary source/destination contents and
every live index. Reserve copies the kind header and all live identity words;
slicing copies the selected identities after the destination's own kind header.
`accepted_copy_traces_identity` puts every copied identity inside the new scanned
extent, and `accepted_copied_root_chain` establishes its header/array trace chain.
Reserve keeps the original list header, so its existing aliases see the attached
replacement array. A slice gets a fresh header and array while sharing item identities.

`tools/check_lean_companion.py` obtains the real `List` field offsets and widths
by compiling constants in the runtime's translation unit. Length, capacity,
raw-data and companion fields must occupy distinct full words inside the header;
an anonymous union is rejected even if the runtime's own assertions allow it.
Member-name macros are undefined before independent layout extraction. The code
is `runtime.py`'s: the bounded companion allocation/materialization, the
clean-companion fast path, the identity setter/getter, the constructor, reserve
and contiguous slice/copy. Python's AST of each must equal a reference contract,
decorator and statement for statement, and `runtime.py` may only declare the
allocators those trees call. Its field names resolve through the compiler's `List`
record, which must be the header that clang lays out; the lowering of a field or a
word to an address is trusted, as the C compiler's was (raw items are words).
Header and companion allocations must use scanned storage.
The adapter derives the copy's source/destination offsets, extra header words
and scanned extent; Lean checks their relationships. The pointer attachment,
setter and getter must retain the same addresses and `i + 1` word. Unknown
statements, narrowing length/capacity fields, changed copy sources, truncated
extents, raw stores into the companion and missing/overwritten attachments fail
closed. Schema 2
requires both copy contracts; the native parser rejects omissions, schema
downgrades, extra fields and oversized offsets. Run
`python3.13 tools/check_lean_companion.py`; its tests and theorem axiom audit are
also included by `make check-lean-boundary`.

The companion theorem starts with a stable, initialized companion and a valid
live index. Store and copy results assume successful operations, valid
length/capacity relationships and nonoverflowing extents. The copy model assumes
fresh destination storage and standard `memcpy` behavior. It does **not** prove
materialization's numeric value, those invariants, promotion, iteration, stepped
copies, other list mutations, tuple/generator companions or a whole program's
roots. In particular, a final trace chain is not a proof of source liveness
while allocations or collections execute. Kind masks' numeric semantics remain
outside the model. The C-to-model adapter, layout extraction, pointer/word ABI,
called helper semantics, allocator slack/size classes and collector implementation
remain trusted. The null reference-box branch is structurally checked but excluded
from its theorem. These results do not justify removing roots, companions or guards.

## How actual IR reaches the model

`tools/check_lean_boundary.py` reads the existing inspection schema, validates
the selected function and emits normalized nodes for its instructions. Every
adapter reads a snapshot through its `read_snapshot`, which takes the functions'
casts out (`erase_casts`) as LLVM lowering does: an operand that reads a cast reads
the value it casts, which no cast changes. A box's
tag is its DynType descriptor's symbol: a runtime.c builtin's, or one of the
program's own, which `typed-after.json` lists in `dynamic_types` (its kind,
class number, base, role, flags and payload type). Each typed-IR operation has an
explicit role:

- A payload read accepts the descriptors whose boxes hold its static type's
  layout: the builtin type's own, and also a bool's for an int (its payload is its
  int value) and both native int list descriptors for `list[int]`. A class's read
  accepts its own descriptor, those whose bases lead to it (subclasses share its
  layout) and those naming it as their secondary role. A function's or
  generator's read accepts its one descriptor. Other payload types are refused.
  Before constructing the proof, the adapter also checks how the projection's
  bits are consumed: `slot.unpack` must use the declared payload type, and only
  an `int` payload may be used directly as an integer or copied unchanged into
  the runtime's `box`/`ubox` slot argument. The internal address may
  not escape, and other raw-slot transports are unsupported. Producer identity
  comes from result numbers, not a consumer's operand annotation. This is a
  structural check in the trusted Python bridge. Class projections additionally
  receive the checked layout-prefix obligations above; `slot.unpack` lowering
  remains outside the theorem.
- Guards come from tests of a box's tag: comparisons of its DynType with a
  descriptor; runtime.c's `pys_dyn_isa` and `pys_dyn_role_isa`, whose accepted
  descriptors the table determines (a class's subclasses and None, or both int
  descriptors); class dispatchers' switches on the class number a DynType holds
  (word 3, which only program classes set); and `and`, `or` and negation of these.
  A branch or a `check` on such a condition becomes a decision over its tests;
  an unknown operand becomes an unconstrained branch. A test is used where its
  result is used: operands are SSA values whose definitions dominate their uses,
  so the tested boxes are unchanged there.
- Private slots are named as lowering names them, by text and kind. A local's
  "is assigned" flag (`%x.def.N`) and numeric identity companions (`%x.box.N`,
  `%x.boxgen.N`) share the local's number `N`; each remains a separate location.
  Loads and stores become copies or unknown assignments; a null store (an
  unbound local, or an identity box not made yet) is an unknown assignment. A
  stack tuple's register is a tuple value, not storage.
- A numeric parameter's identity companion (`%aidN`) also starts with an unknown
  tag, since the caller's box may be null. The compiler's numeric-identity
  predicate identifies the eligible parameters, including optional and joined
  numeric types; a nonexistent companion or a non-box annotation is malformed.
- A slot paired with a box, because the box was loaded from or stored into it and
  no path since writes the slot, is guarded together with the box: a later reload
  of the slot keeps the fact. Paths on which the two tests would disagree stop.
  The pairing is a must analysis over every edge, including exception edges.
- A slot whose address reaches any other operation, such as an identity-return
  buffer passed to a callee, is not private: its loads get unknown tags, and no
  guard is moved onto it.
- A closure loads a captured variable's cell pointer from its environment
  (`mach.load` of `mach.addr(env, k)`); the word that pointer value points to is a
  location of its own, which a `mem.load` of a `dyn` copies and a `mem.store` of a
  `dyn` through the pointer writes, paired with the boxes loaded from it as a
  private slot is. Each captured variable has one environment word, but two loads
  of one word give two pointers to one cell, so a store through one pointer gives
  every other cell an unknown tag. So does every other store but to a slot of the
  function (the cell existed before the call, so it is none of them, unless the
  function stores a slot's address, when only private slots are exempt), and every
  operation whose effects may write anything: a call's or initializer's summary
  from `check_lean_effects.py`, a runtime function's `RUNTIME` effects, an indirect
  call, a generator's resumption or an unknown operation. The unknown tags come
  first, so the operation's exception edge, its unwind target or its block's
  handler, has them too. A test of a cell's box then guards a later reload of the
  cell only where nothing between may write memory, but for a cell that only its
  owner stores, which cannot run during the closure's calls: the words of the
  function's own environment (loaded from an `env` slot whose address reaches only
  accesses and into which only the `env` parameter is stored) that the frontend names
  in the closure's `ownedcells` (the typed-after snapshot's lowering record), as
  the compiler's proofs keep them (`ir.owned_cell_casts`). A call, an
  initializer, an indirect call, a runtime function or a generator's resumption
  keeps what such a cell holds; a store through another address, a generator's
  own suspension and an unknown operation still forget it. Only `dyn` values have such a
  location: a cell holding a union or an optional value is the closed-union
  check's, and a function's own cells (which it allocates) have none
  ([`test_lean_boundary_cells.py`](../test_lean_boundary_cells.py), with every pass
  on and off).
- Every other operation, including calls, generator resumption, field and
  machine loads, `select` and `phi`, can write neither a private slot nor a box,
  which the runtime keeps immutable. It only defines its results: one the
  function uses as `dyn` gets an unknown tag. A store through an address computed
  from a box or a descriptor is refused; immutability beyond that is part of the
  trusted runtime contract.
- Terminators give the edges: branch and `switch` targets, an invoke's unwind
  edge, each `check`'s error block (the snapshot's `check_targets`), a `raise` or
  `throw` that branches to its handler and, conservatively, an edge from every
  point of a block that a `try` statement covers to its landing block. Exception
  lowering has run: it turned each call there that may raise into an invoke and
  dropped a landing block that no invoke reaches. A block whose landing block was
  dropped keeps its name but has no exception edge; a call there that raises
  anyway leaves the function (runtime.c's personality routine continues unwinding
  past a call site without a landing pad).

A short-circuit condition such as `flag and isinstance(x, str)` joins in a block
that holds only a boolean `phi` and a branch on it. An edge into that join whose
incoming value is known there (a constant, the branch condition that chose the
edge, or a tag test) goes directly to the matching successor, through that
test's guards. Other edges reach the join's branch, which is unconstrained.
Blocks and nodes that nothing reaches cannot run and are omitted. Facts about a
location that no later node reads are not kept in the certificate. The report
counts omitted blocks, threaded edges, paired guards and escaped slots.

Tests corrupt the real IR of each supported form and require rejection: a
redirected loop backedge, a rebinding or a store between a test and its branch,
the None exclusion of a class test, a subclass read after a base-class test, an
int read whose test admits a float, swapped or misread class-dispatch cases, a
renumbered class, and each edge form leading to an unguarded payload. `json`'s
shipped dynamic key writer is accepted only with both of its guards. These are
checks of the trusted Python bridge in addition to the kernel-checked model
examples; they do not prove its fidelity.

Generator functions, stores into boxes or descriptors and unknown operations
are explicitly refused here; the union, field and collector checks model a
generator's suspensions themselves ([GUARDS.md](GUARDS.md#field-initialization),
[GC.md](GC.md)). No selected function is silently skipped. The Python
bridge allows at most 4,096 instructions, 1,024 blocks, 16,384 normalized nodes,
65,536 certificate facts holding 262,144 tags, 4 MiB candidate JSON, a 4 MiB
snapshot (512 MiB with `--all`) and 200,000 inference iterations; the native
checker has a ten-second subprocess deadline.

## Coverage of compiled code

On 2026-11-11, `make check-lean-corpus` checked the 480 programs it selects
from this checkout: 1,153 functions read a dynamic payload, 2,579 times. Lean
accepted every function, so every one of those reads is proved to be guarded.
The same run proved all 7,500 of their [unchecked accesses](ACCESS.md), in about
250 seconds with two workers. An earlier sweep found the two forms
this needed: slice bounds of an `Any` value and `sum()` of `Any` values read int
payloads that no tag test guarded (their compiler guards are
[#1227](https://github.com/den-run-ai/pystachy/pull/1227)), and two length-hint
and iterator helpers kept the names of landing blocks that lowering dropped.
Main and manual CI runs the same check (in thirds, in the x86-64 `gc-jit-1`, `gc-ir-0` and
`gc-ir-1` groups), so a compiler change that leaves a payload read unproved fails there;
[REPORT.md](REPORT.md) has the current counts.

## Trust and coverage limits

The formal theorem concerns the normalized tag-state program. The following are
not proved by this version:

- Fidelity of the inspection snapshot and Python normalization to actual IR
  execution, including the operation roles, edges, join threading and slot
  pairing described above. For closure cells: `RUNTIME`'s effect contracts (a
  runtime function whose effects name no write writes no memory), and that a
  callee given a slot of its caller stores into it and never stores its address.
  A compiled callee's summary is not trusted alone: `check_lean_effects.py` joins
  the compiler's with its own scan of every body, and
  [`test_lean_effects.py`](../test_lean_effects.py) erases a summary, or gives an
  unknown callback an empty one, and requires the write to be found.
- The descriptor table: that it lists every DynType the program emits. (runtime.c's
  iterator descriptors have no base, class number or kind that an interpreted test
  admits.) The class numbers that dispatchers switch on must identify the program's
  classes; the bridge cross-checks them against the separate class registry
  export. The bridge's copies of runtime.c's builtin kinds, role flag, class number
  word and builtin payload tags are tested against runtime.c
  ([test_typed_dynamic_tables.py](../test_typed_dynamic_tables.py)), not proved.
- The correspondence of exported class members to physical LLVM offsets. Lean
  checks each admitted class/role prefix, but the exporter and LLVM layout rules
  remain trusted. Builtin bool and native int-list payload contracts are tested,
  not proved.
- Object initialization, null/unbound behavior (a null dynamic value has no tag,
  so it must never pass a guard), general GC/alias correctness beyond the bounded
  reference-transfer theorem above, or the
  implementation of runtime tag operations.
- Source-language or LLVM equivalence, generic specialization, identity-slot
  elision, absence of dynamic operations, or necessity/removal of `Any`.
- That the corpus covers every program shape: it is the test programs and
  deviations whose imports reach an opted-in module. Examples, benchmarks and
  ports are not checked.
- Termination or a performance improvement.

The CLI runs compiled Lean code, so its result also trusts the Lean compiler,
runtime and JSON/IO front end. The theorem's proof and axiom audit use the kernel;
the model-to-implementation relationship remains a separate obligation. Hashes
identify the checked artifacts and do not prove that relationship. Continue the
ordinary CPython differential, JIT/AOT and GC validation when changing behavior.

`make check-fast` runs the Python bridge tests and runs executable checks when a
built checker is present. `make check-lean-boundary` builds and audits the proofs
and requires every executable check. The existing Lint job runs that target for
PR changes to the prototype, its tests, the compiler, the inspection exporter,
build/workflow files or development tool pins; it also runs on every main push
and manual dispatch. PR selection uses the cumulative merge diff and runs
conservatively if its history is missing. Five workflow tests exercise the
actual selector against temporary Git histories. `make check-lean-corpus` runs in
thirds in the x86-64 verification groups `gc-jit-1`, `gc-ir-0` and `gc-ir-1` on main and
manual runs, and code PRs check
the bounded examples in `contracts` ([GUARDS.md](GUARDS.md)); a sixth test keeps Lint
and verification on one Lean archive; that target first runs the corpus tool's own
tests (`tools/test_lean_corpus.py`). Both download the pinned, SHA-256-checked
Linux Lean release; no PR job is added. Lean is not a compiler, runtime or
installation dependency.

This is a verification building block for
[#1210](https://github.com/den-run-ai/pystachy/issues/1210). The compiler already
has a separate [closed-union proof](../../docs/typed-ir.md) from
[#840](https://github.com/den-run-ai/pystachy/pull/840). With
`PYSTACHY_IRCHECK=1`, the stock verifier also checks the tags of every dynamic
payload read, including class, container and function reads, over its actual
control-flow graph. That compiler analysis is not proved here; this optional
checker is an independent check of the same obligation. Runtime layout, lifetime,
identity, GC and LLVM obligations remain outside both checks. Neither satisfies
#1210's acceptance requirement of reducing a consumer's dynamic footprint; the
typed TOML namespace state in
[#1211](https://github.com/den-run-ai/pystachy/pull/1211) is separate containment work.
