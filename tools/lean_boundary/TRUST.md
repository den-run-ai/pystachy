# What each Lean check trusts

Lean checks a candidate: a normalized program, its obligations and an untrusted certificate.
It does not check how a Python adapter made that candidate from the compiler's typed IR. An
adapter decides which operations are obligations (its inventory), which facts hold without a
guard (its assumptions), where control can go (its edges) and which code cannot run. A wrong
decision there can make Lean accept unsafe IR, and no theorem would notice. This page lists,
check by check, what the adapter and its extraction assert without proof, whether a wrong
adapter could make Lean accept unsafe IR, and which mutations of real compiled IR the check
must reject. Each check's own document gives its model and theorem.

The controls run in `make check-fast` (when the checker is built) and `make check-lean-boundary`,
which Lint runs for every change to the checks, the compiler or the inspection exporter
([testing](../../docs/testing.md#continuous-integration)). Each corrupts a snapshot that
`tools/inspect_compiler.py` made of a real program, as a compiler bug could, and requires a
rejection, or an unsupported result where the adapter refuses the form; the unmodified program
must stay proved.

## Audit of 2026-12-30

An audit of `efaded89` read each adapter for the points below and tried mutations at the points
no control exercised. Lean accepted eleven of them although the mutated program is unsafe:

- **Collector scanning** ([GC.md](GC.md)): an atomic list packed as a list of strs, whether the
  pack's operand view, the item's view or a tuple's item type disagreed (only the operand view was
  obliged); a consumer that unpacks a generator's lists of ints as lists of strs (it trusted its
  own view, not the generator's `gen[T]`); a container global that one view of another family or a
  compared address left untyped (each access then kept its own view); and an atomic list passed
  through a `Callable[[list[str]], None]` (indirect calls trusted their operands' views).
- **Closed-union reads** ([GUARDS.md](GUARDS.md)): a generator, and a list append, writing a raw
  word that a reader unpacks as a union (no write of a generic word was obliged but a
  `slot.pack`'s); an indirect call passing null or an unboxed int to a union parameter (only
  union-annotated arguments were obliged, and a Callable constant's code was not taken); a function
  a Callable runs before a global's store taken to run only after it, on an unmodified program
  too, where only the compiler's own `NameError` check kept the read safe; a definition flag set
  through a computed address; a box's payload overwritten through its slot reloaded under a class
  type; and a payload word read by a machine load of a type other than `int` (not inventoried).

A later review of the field check found two more, at `673575cd`: a read of a field before its
store through the field's address stored in a private slot and loaded back, or joined by a phi
(the adapter dropped those uses, so the read was not followed). Tracing configparser's `read_dict`
at `1b7365b0` found one in the closed-union check: a raw str word stored as a value of a dict
written through an optional local, whose values another function reads as union boxes (an
optional receiver bound no item type, so only the word's own type was taken).

An adversarial pass on this release's rules, at `f228b007`, found four. A closure's env slot given
another environment (loaded from memory) still made the cells loaded from it owned, kept across a
call. A store of a non-`R` word into a frame's result word through a `select` of the promise, an
address of an address of the frame, the promise kept in a slot or given to a call left
`declared_results` true. A later header store into a set subclass object through a holder of type
`opt[Tags]` was not taken for a header store, so an atomic set's array went unnoticed. And a word
stored as an item through a receiver whose type gives no items (`%ptr`, `dyn`) took its own
annotation, so a raw str word read back as a union box was accepted.

Each is now rejected, or unsupported where the adapter refuses the form, and each is a control in
the suite named below. The fixes only add obligations, weaken assumptions or refuse forms; no
theorem changed. Every function of the corpus that was proved stays proved ([REPORT.md](REPORT.md)).

| Check | Asserted without proof | Could a wrong adapter accept unsafe IR? | Negative controls |
|---|---|---|---|
| [Dynamic payload reads](README.md) | Operation roles (reads, guards, slot accesses); the DynType table and class layouts the inspector exports; the frontend's `ownedcells` (a closure's cells that only their owner stores, which cannot run during its calls; the compiler's proofs trust it too); edges (terminators, `check_targets`, landing blocks, dropped landing blocks); slot privacy and pairing; box immutability; cast erasure as lowering does it | Yes: a read classified as something else, a missing edge or a slot taken for private. Layout prefixes are checked by Lean; the table's copies of runtime.c are tested, not proved | `test_lean_boundary.py`: a removed or reversed guard, a rebinding or store between test and branch, the None exclusion, a subclass read after a base test, an int read whose test admits a float, swapped and renumbered dispatch cases, an escaped slot, each edge form; `test_lean_boundary_layouts.py`; `test_lean_boundary_cells.py`: an owned cell named as another word or not named, or loaded from an env slot given another environment, a store through another address |
| [Unchecked accesses](ACCESS.md) | `RUNTIME` effects and the descriptor rule, the independent body scan (`check_lean_effects.py`), path splitting, slot, global and field naming, container contracts, the classes table's disjointness, the identity-return ABI | Yes: a write the effects omit keeps a stale length or entry | `test_lean_access.py`, `test_lean_effects.py`, `test_lean_closure_cells.py`, `test_lean_range_bounds.py`: writes between test and read, another list's or a signed test, stale entries, forged certificates, erased summaries |
| [Removed null checks](GUARDS.md#removed-checks-through-memory) | The removal inventory, matched against the pass's rewrite count; the before-pass graph; the effects above | Yes: an inventory that missed a removal; the count match fails closed | `test_lean_null_access.py`: null and aliasing stores, calls, raw stores, a reversed test, an exception edge, an escaped slot, global and cell writes; `test_lean_guards.py`'s inventory tests |
| [Closed-union reads](GUARDS.md) | Declared domains; typed union memory keys and their fixed point; that closure cells reach closures through environments alone, each closure's built at the constructions `closure_cells` finds, and the frontend's `ownedcells`; functions whose address is taken; definition flags; functions that run only after `@main.init` stores a word; initialized classes; possible box writes; the read inventory; joins and slot pairing; field and local definition flags (the runtime writes no flag word, a new object's flags are false, lowering creates a local's flag false) | Yes, at each of these | `test_lean_guards.py`, `test_lean_guard_mutations.py`, `test_lean_union_effects.py`, `test_lean_union_memory.py`, `test_lean_generators.py` (new: generator words, indirect arguments, Callable constants, definition flags, box writes through reloaded slots, machine reads of any type, flag-guarded fields and locals, words stored through an optional receiver or one whose items are unknown, a generator's returned words, a closure's union cell loaded from another word, stored null or a raw word, stored after its closure ran or not owned; `test_lean_ircheck_diff.py`: the verifier rejects only the last) |
| [Union payload bits](GUARDS.md#payload-bits-and-split-locals) | The inspector's split-local records, operand and item types, the member type of each use | Yes: a split pair the record misnames | `test_lean_union_split.py`: wrong tags, swapped phi edges, a missing test, bits of another member, unrecorded pairs |
| [Field initialization](GUARDS.md#field-initialization) | Class layouts and views; that only `alloc.fixed` makes objects of the program's classes; flags set after fields; the closure layout; escape exemptions; whether a contract lets its object escape (computed in Python) | Yes: a missed escape drops subclass fields from a call's obligation | `test_lean_fields.py`: a forgotten field, a read before its store, a flag before its field, a join, an escape before the store, calls below their contracts, closures; `test_lean_generators.py` |
| [Collector scanning](GC.md) | Type holes, key descriptors, the producer tables, the `WRITES` and `FILLS` inventory, item types, memory word typing, `relevant()`'s choice of functions, a protocol value's tables, lowering's builtin view of a list, dict, set or frozenset subclass and that its copied header words form a valid header (as field initialization trusts) | Yes, at each of these | `test_lean_gc.py`: holes, allocators, key kinds, returns, stores, arguments, `list.store`, open globals, `empty.kind`, generators, boxes (new: packed and tuple items, generator consumers, untyped globals, Callable arguments, set and frozenset subclass headers, a coroutine's result read through its handle's type: `declared_results` checks per program that each generator's `gen.ret` packs its declared `R`, and refuses a frame word stored through another address; a later header store through an optional holder) |
| [Promoting-int fit claims](INT.md) | The inventory of null-digit selects of `pys_big_op`, operator codes, the condition's atoms | Yes: a claim in another form is not inventoried | `test_lean_int.py`: swapped select arms, a remainder, a shift, a sign without its fit, a commuted mask |
| [Inline arithmetic](INT.md#actual-inline-overflow-tests) | The inventory of overflow words that reconstructions use; edges | Yes: an unchecked reconstruction outside the inventory | `test_lean_inline.py`: an unchecked reconstruction, a transport, a weakened guard, changed edges |
| [Promoting-int storage](STORAGE.md) | Layouts, decoders, container helpers' digits, batching | Yes: a decode the adapter does not recognize as one | `test_lean_storage*.py`: a bypassed fit guard, an exception bypass, a missing marker or narrowing guard |
| [Typed-IR shape](SHAPE.md) | The operation table, operand classification, the edges of the control-flow graph | Yes: an edge it omits | `test_lean_boundary_shape.py`: each malformed shape, a read before its definition on one path, a contradicted dominator tree |
| [Compiler stages](PIPELINE.md) | The Python state machine and exporter correspondence | Yes, for a report the exporter forged | `test_lean_pipeline.py`: reordered, duplicated or omitted stages, foreign snapshots, stale states |
| Reference boxing and list companions ([README](README.md#reference-aliases-and-tracing-roots)) | The C-AST and Python-AST adapters, layout extraction, allocator kinds | Yes, for a shape the adapter misreads; unknown shapes fail closed | `test_lean_boundary_alias.py`, `test_lean_boundary_companion.py`: overwritten stores, wrong offsets, atomic allocations, truncated extents |
| Wasm frames and callbacks | The emitter's section layout | Yes, for a section the binding misreads | `check_lean_wasm_frame.py`, `check_lean_wasm_dispatch.py`: changed loads, signedness, frame sizes, element targets, stores |

Every check also trusts the inspection snapshot to be the IR that lowering consumes (the
snapshot is taken at finalization; [`test_typed_ir_compile.py`](../test_typed_ir_compile.py)
compiles the text form of each program to the compiler's LLVM), the Lean compiler and runtime
that run the checkers, and the runtime contracts each document lists.

## Open points

These are trusted and have no control, or are outside what the check covers:

- Field initialization obliges only reads without an "is assigned" flag test. A read of a flagged
  field that skips its test is accepted, and no other check covers it: a compiler bug that drops a
  flag test would pass. Whether a contract lets its object escape is computed in Python; no
  control isolates it.
- Collector scanning's `WRITES` and `FILLS` tables name the runtime functions that write container
  arrays; nothing ties them to `specs.py`'s write effects (78 runtime functions with list or dict
  write effects are not listed; those read by hand remove, reorder or write side arrays). The
  weaker assumptions for words that `list.load` and `tuple.load` read, other generator frame words
  and calls outside the snapshot, and the refusal of an unknown Callable, have no control.
- Closed-union reads take a value whose static type names a member class as that member
  (`static_member`): a raw object annotated as the union, written where a union is read, passes.
- A dynamic payload read's result type is its operation's text; the descriptor table is trusted.
- Unchecked accesses and removed null checks rest on `RUNTIME`'s effects and the classes table.
  The independent body scan treats a raw machine store as writing anything, which keeps it sound
  but leaves some removals unproved (a bytearray's buffer store taken to write a global).

## Why functions stay unproved

Each function [REPORT.md](REPORT.md) left unproved at `63fdfa72` was classified on 2026-12-30 as a
gap in the checker (the IR is safe for a reason the adapter or model does not state), a compiler
defect (shown at run time) or outside the model (a resource bound or a documented limit). None is a
compiler defect: each traced read is guarded on every path or holds a value the adapter has no fact
for, and probes of the riskiest shapes ran as CPython does, also with `PYSTACHY_GC_STRESS_PROGRAM=1`,
or were rejected at compile time. Groups are functions without their specialization number.

| Check | Groups | Gap | Outside | Causes, by groups |
|---|--:|--:|--:|---|
| Removed null checks | 13 | 13 | 0 | a box payload reread after a call or field write (8; needs box immutability across calls); a protocol value's object word reloaded (5, proved since); bytearray buffer stores the effect scan takes for global writes (needs the buffer's index checks trusted); set keys hashed by identity and exception reprs whose descriptors may run user code no class of the program defines; a store through a `select` of two addresses; equality through dead temporaries |
| Closed-union reads | 89 | 86 | 3 | domains that keep null for members that cannot be null (complex, Callable, vtuple, file: 14); field reads after their own flag test (8, proved since but for template subclass factories' views, whose field is also read unflagged); boolean joins under a `with`, through `not` or `or`, or chained (11, proved since but for an `and` of two tuple items' tests, 3, which needs paths threaded through the block between two joins); closure cells (10); provenance tainted through stored values (10); bytearray buffer writes that make a program conservative (6); local definition flags (4, proved since); a class named `S` read as a generic word (4); defaults read where their store is not provably earlier (3); a global reloaded after its None test and a word read as None (6, proved since); generator yields and `vtuple.make` (4, proved since); the block bounds (3) |
| Field initialization | 22 | 11 | 11 | bound methods that hold an object under construction (2 groups in 16 programs, proved since: their binders are checked on their own IR); list and dict subclasses that pass `self` to `list.clear` or `dict.update` (8; needs a runtime contract), and set subclasses that pass `self` to a set operation before their fields are set (since alpha.2's set subclasses; the same contract, declined for v0.15); a join of possible objects (`logging.getLogger`); bounds (11), among them `re._parse` and `re._sre.sre_match` in 309 programs, whose certificates exceed the checker's 4 MiB input |
| Collector scanning | 79 | 74 | 5 | builtin container subclasses, whose headers the adapter did not connect to the container they are copied from (55, and classes named `K` or `T` read as placeholders, 2: proved since); templates' empty results typed by their callers' `empty.kind` (11); call-cycle forwarders that declare open results (4); the copy memo's pun and the bounds (5) |
| Unchecked accesses | 2 | 0 | 2 | the bound on facts at one point (both proved since) |

A gap's smallest extension needs no new trust unless the row says so; the flag-guarded reads
proved since rest on flag words being written only by compiled code (above). The largest left are
union domains computed from the classes table, threading paths through the blocks between joins,
templates' empty results and a sparser certificate for the largest functions.

## Agreement with the compiler's verifier

The compiler checks its own typed IR too ([validation](../../docs/typed-ir.md#validation):
`ircheck.py` and its union, class and dynamic proofs). [`lean_ircheck_diff.py`](../lean_ircheck_diff.py)
lists the functions one side accepts and the other rejects, where a Lean check states an obligation
the verifier states too (shape and def-before-use, dynamic payload reads, closed-union reads); the
other Lean checks' rejections are listed apart, as obligations the verifier does not state.

```sh
python3.13 tools/lean_ircheck_diff.py PROGRAM.py ...      # or --corpus [--shard I/N]
python3.13 tools/lean_ircheck_diff.py fixtures             # tools/fixtures/typed_ir
python3.13 tools/lean_ircheck_diff.py controls --report /tmp/controls.json
```

On the corpus, `lean_report.py` compiles with `PYSTACHY_IRCHECK=1`, so the verifier accepts every
function it reports on, and each disagreement is a Lean rejection. A run at `bb232132` checked
135,339 functions of the 4,362 programs: the verifier rejected none, and the overlapping Lean checks
rejected or refused 156 function records, all closed-union reads ([REPORT.md](REPORT.md)'s, which
the verifier's union proof accepts; 114 at `ed377786`, after flag-guarded reads, join
threading and paired globals), none in payload reads or shape; 537 records are rejections
of checks the verifier has no counterpart for (field initialization, removed null checks). The fixtures are the verifier's
own rejection cases; Lean's shape check accepts all 128 of them: most are type rules outside its
model, but some are structure it does not state (a phi of a block that does not branch to it, a phi
after other operations, an entry block that is not first, a cycle with two entries, repeated switch
cases). `controls` runs every Lean control and gives each corrupted snapshot to the verifier: it
detects a corruption where it rejects a function that it accepts in the unmodified program.
Of the 150 corrupted snapshots the controls made at `bb232132`, 38 lack tables the verifier
needs. The verifier detects 29 and misses 83: 63 corrupt obligations it does not state (field
initialization 37, collector scanning 26) and 20 closed-union ones. Most of those 20 corrupt what
the verifier takes from types: an argument, field, packed word or return outside its union, an
unassigned field or global, a box written through an alias. Two are gaps in it: it keeps a union
global's tag, stored before a generator suspends, after the generator resumes, though its caller may
store another member meanwhile (`test_a_suspension_may_change_a_global`); and it lets a generator
of a union yield a word that is no box of it (`test_a_generator_yields_only_words_of_its_union`).
The compiled programs test the tag again and yield boxes: neither is a miscompilation. v0.15.0-alpha.2's
verifier rejects both (`test_lean_ircheck_diff.py`'s `VerifierGapTests` asserts both sides' rejection).
