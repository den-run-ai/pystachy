# Collector scanning of container arrays

The collector (runtime.c) is conservative and scans every object except its atomic memory. A list
of ints, floats or bools keeps its items in an atomic array, a dict of such values keeps its values
in one, and a dict or set of int (or bool) keys keeps its keys in one. A pointer stored in an atomic
array is invisible to the collector, which may free the object it points to while the program
still uses it. Differential tests rarely show this: it needs a collection at the wrong moment.
[#603](https://github.com/den-run-ai/pystachy/pull/603) introduced these arrays and chose the
allocator once inference resolved an empty container's type: the property depends on that choice
agreeing with every later use.

[`check_lean_gc.py`](../check_lean_gc.py) proves with Lean, in the finite-tag model, that every use
whose type lets an array hold pointers (a list of strs, a dict of objects, a set of tuples) uses a
value whose array is scanned (or null, which has none), and that words that may be pointers are
written only into scanned arrays.

## Model

Each list or set value has one location and each dict two (its value array, and its key array as
`#keys`); a location's tag is its array's kind, `atomic` or `scanned`. What made the value gives
its tags:

| Producer | Tags |
|---|---|
| `list.new_atomic`, `list.from_const`, `range.list`, `bytes.list`, `m.ufloats` | atomic |
| `list.new`, `dict.new` and `set.new` with a type hole | as lowering allocates for the hole's resolved type (the exported `holes`): atomic items or values for a numeric type, atomic keys for int or bool keys, and an unresolved hole's key kind 0 |
| other `list.new`; `dict.new`, `dict.new_atomic`, `set.new`, `dict.fromkeys` | scanned items or values (atomic values for `dict.new_atomic`); keys by the key kind operand: 0 atomic, 1 or 3 scanned, a hash descriptor atomic where its text (the exported `key_descriptors`) begins with `i` or `b` (`keymem`) |
| a runtime copy (slices, `copy`, `+`, `*`, dict copies, set algebra) | one of its operands' (a list keeps its kind through copies: `atomic_items`) |
| `dict.keys`, `dict.values`, `set.list` | a copy of the source array's location (`col`, `pys_set_list`) |
| `dict.fromkeys_dict` | scanned values, its source's key kind |
| another runtime list | scanned (`pys_list_new`) |
| a phi, a select, a private slot (one only direct loads and stores reach) | its operands' or stored values' (copies); a slot starts null, as lowering zero-initializes it |
| `empty.kind` | a dict's keys, or a set: its old tag or the stored kind's (its next tables have that kind, a table it holds keeps its own; a set's first eight slots are scanned) |
| a parameter, a direct call's result | what its declared type allows: either for an array of numbers, scanned for one that may hold pointers; a callee's declared return type, not the use's view |
| an unpacked word, an indirect call's result | no more than each type that describes it allows (the union of their tags): its own view, the word's `*T`, a `list.load`'s list item type, a `tuple.load`'s tuple item type, the yield type of the generator whose promise it was loaded from (`gen[T]`, by the generator's view and the call that made it), the pack type of each word the generator function that a direct call made returns, else the `R` of the handle's `coro[Y,S,R]` where `declared_results` holds (for its returned word), each return type its callee may declare (below); nothing for another word of a generator's frame, a returned word of another generator or a call of a symbol outside the snapshot |
| a load of a memory word | what the program's stores of that word are checked to hold (below); nothing for an untyped word |
| `alloc.fixed` of a list, dict, set or frozenset subclass | nothing, until its last hidden header word is stored: then its source container's (below) |

A use's obligation comes from its operand's type, and also from a callee's declared parameter
type at a call, each parameter type its callee may declare at an indirect call, the pack's own
type at a `slot.pack`, the function's declared return type at a return and the memory word's type
at a store, so a view that disagrees with what it is passed to cannot hide an atomic array. An
indirect call's callee is a Callable's (`callable[R,P...]`, which its code is loaded from), or, for
a protocol method, the function at its slot in each interface table (lowering's `itab` constants)
that compiled code makes values of the protocol's class with. A container passed by an indirect
call whose callee's types the IR does not give is unsupported. A value's
type may be `S` (a runtime copy's receiver type), an optional or a bound builtin method
(`fn[d:append:list[str]]` is its list): the adapter takes its family from its definition and uses.
A list, dict, set or frozenset subclass (`class Rows(list[str])`, `class Tags(set[str])`) is its
builtin view, lowering's `builtin` type of its class or of the template it specializes (`origin`):
its values' uses, parameters, results and memory are checked and assumed as that view's. Lowering
makes one with `alloc.fixed` and stores into each of its hidden header words (` list.k`, ` dict.k`,
` set.k`, ` frozenset.k`) word k of one container's header (`mach.load` of `mach.addr` with text
`list.header`, `dict.header`, `set.header` or `frozenset.header`, the view's own builtin: a
frozenset subclass copies a new set's header as a frozenset's), with only those addresses, loads and
stores between the first load and the last store; the object then has that container's arrays
(`header_copies`). Any other store into a subclass's header (through a holder of its class or of
an optional one), and a raw store into a subclass object, is unsupported; a `field.addr` of an object uses no array. A program class whose name is a
placeholder's (`class K`, `class T`) is a class wherever the IR types a value by it, but stays open
where a runtime signature names that variable (an rt op's operand, by `spec_view`, and its result).
A container that a runtime function takes as a pointer (`%ptr`) is used at its own type: the
payload of an `Any` box that `dyn.ref` makes, `dyn.update`'s receiver, `list.keyed`'s keys and
`dyn.list_of`'s source. A box of a builtin container DynType (`pys_dyntype_list`, `_dict`, `_set`,
`_frozenset`) is also a use at its payload type (`list[dyn]`, `dict[dyn,dyn]`, `set[dyn]`), whose
arrays the runtime writes boxes into through `Any`: an int list given such a box is rejected, and
a function whose containers only become boxes is checked.

Writes are checked whatever any view of their receiver says, so a dict or set that only runtime
functions hold is checked too. An item write (`list.append`, `list.set`, `list.insert`, the
identity forms, `dict.set`, `dict.setdefault`, `dict.entry_set`, `set.add`, and `list.store`,
compiled `l[i] = x`) whose item may be a pointer needs its array scanned. The item's type is its
`*T` operand's, else what made the word: a `slot.pack`'s operand, a `tuple.load`'s item type, the
part of a container's static types that a read of it returns (`dict.pop`, `list.get`, ...), a
phi's or select's operands' or the value's own type; a constant without a global is a number or
null, and an unknown type may be a pointer. The item's own arrays are checked too: the container
a `slot.pack` packed into it needs them as the receiver's item type allows (by its view at the
write and its static types), and so does a word that `tuple.store` stores, by its text and the
tuple's item type. Another item word must have no type that allows more, else it is rejected. A
write of another container's words (`list.extend`, `list.set_slice`, `dict.update`,
`dict.update_pairs`, the `set.update`, `set.ixor`, `set.assign` and `set.union_more` forms), and a
result that takes another operand's words (`set.or`, `set.xor`, `set.and_list`, the `set.xor`
list and dict forms, `dict.fromkeys`), needs its array scanned where the source's static types may
hold pointers, or the source's array atomic: an atomic array holds no pointer, since every write
of one into it is rejected. Both are offered; the adapter keeps the one its inferred facts prove,
and Lean checks it. A set of `Any` values' method of another `Any` value (`set.update_dyn`,
`set.ixor_dyn`, `set.union_more_dyn`, and the results of `set.and_dyn`, `set.xor_dyn` and
`set.frozen_dyn`) writes that value's elements, boxes, so it is an item write of that operand. A fresh container that no other operation uses is empty and writes nothing,
and a column's, `dict.items` list's or vtuple's list's static type is its source's part.

A memory word, a module global or class variable by its symbol or a field by its word (as union
memory keys it), is typed once for the program (`memory_types`): its concrete views' arrays, the
strictest where they differ, so a store through a view the compiler left open (`*list[?]`) is
checked against what another view's load assumes (`*list[str]`). The corpus has 91 such globals. A
global every view of which is open holds what its stores hold: the adapter infers that from the
facts of the stored values (with null, since a global starts as null), Lean checks every store
against it, and its loads assume it. A container word whose address another operation uses,
or whose views are of different families, is untyped: its loads assume nothing, and each store
is checked by its own views. A list's items or a dict's values that a declared result type leaves open (a
template's empty result, which its caller types) are scanned: a function returning one is
checked for it, and a direct call's result assumes it (`pys_list_new` and `pys_dict_new` make
them).

A generator's suspension (`gen.yield`) is a use of what it yields as its declared yield type
(`gen[T]`): the value a `slot.pack` in the generator packed, or a constant (a number, or null). A
consumer's `slot.unpack` of the word it loads from the generator's promise assumes no more than
the generator's type allows, whatever its own view says, and of the word a finished generator
returned (`yield from`'s value), no more than the pack type of each word that the generator
function a direct call made returns at `gen.ret` allows. Read by a `gen.value` through a handle
of another origin (a parameter, as `_pystachy_coro`'s `peek()` and `result()` take a coroutine;
a raw load of that word, as an async generator reads a flag there, takes nothing), that word is the `R`
of the handle's static type `coro[Y,S,R]` or `gen[Y,S,R]`, or null, where the program shows it
(`declared_results`): each generator function's `gen.ret` packs only the `R` its own handle type
declares, and every other store into a frame's result word stores null (`result()` clearing it),
none into a word it does not name by a constant. A store's address that may point into a frame (a
`gen.promise` or what `mach.addr`, `field.addr`, `select` or `phi` makes of one) must be
`mach.addr(promise, k)` itself; a frame's address stored into memory, given to a call, or an address
taken of a handle makes `declared_results` false. The handle's static type is the IR's (trusted),
so a handle of type `coro[Y,S,R]` is of a generator that declares `R`. Another yielded word is unsupported where `T`'s arrays
may hold pointers. Its first resumption and its end (`gen.start`, `gen.ret`) are edges.

The assumptions at parameters, results, loads and words hold by induction over a run where every
function's obligations are proved: a program's proof needs every function accepted.

## Trust and limits

The runtime's array kinds (allocators, copies, columns and writes keeping their arrays' kinds;
`empty.kind` setting the kind of a dict's or set's next tables), lowering's zero-initialized
slots, the exported type holes and key descriptors, the IR's declared, operand and item types, a
Callable holding a function of its parameter and return types, a value of an interface class
holding one of the tables made for that class and a receiver of the type its functions take, the
generator frame's words (`GENVAL`, `GENRET`
in specs.py), lowering's `builtin` and `origin` of each class, that the words stored into a list,
dict, set or frozenset subclass's header form a valid header (as field initialization trusts it, which proves each
word stored), a value sent into a generator and
other words loaded through addresses that are no memory word's (a closure cell) being of their
reader's view, a
dynamic box's descriptor matching its payload's static type (which the payload checker's reads test;
the arrays of a container box's payload are checked here),
and the Python adapter (its static types, item types, inferred global invariants and choice of obligation)
are trusted. The check does not cover pointers stored in other atomic memory (strings,
`Buf` data, hash and index arrays), the collector's roots (stack, registers and registered globals),
`allocelide`'s deletion of reference-free objects, lifetime, or type puns that compiled library
code makes on purpose (`_pystachy_copy`'s memo keeps objects as `str` words and casts them back).
Objects and fixed tuples, `pys_new`'s included, are scanned memory. The boundary validator checks
the IR's form here up to 4,096 blocks and 16,384 instructions, reading a type name past 256
characters by its digest; a function whose graph passes the checker's 16,384 nodes, or with an
operation of more than 256 operands, is unsupported.

The tag model has no emptiness: a template's empty dict or set, typed by its caller's `empty.kind`,
keeps the old tags its open result type leaves unknown, so its keys are rejected where a use
needs them scanned (the runtime keeps them safe: a fresh dict has no table yet, a fresh set's
first table is scanned). A function that returns a call cycle's result as an open type is
checked against what its callee declares, whose numbers' arrays may be atomic.

[`examples/gc_arrays.py`](examples/gc_arrays.py) makes lists, dicts and sets of numbers, strs,
objects and tuples, copies, columns and comprehensions of them, writes items into them, keeps them
in globals and returns a template's empty list; [`test_lean_gc.py`](../test_lean_gc.py) corrupts
its IR as a compiler bug could: a type hole resolved to a list of ints for a list of strs, the
atomic allocator for pointer items, an int key kind for str keys, a set's hole resolved to ints
for tuples, a function returning an atomic list as a list of strs, an atomic list stored where
memory holds a list of strs and one passed for a parameter that is a list of strs; a dict and a
set only runtime functions hold, made atomic where strs are written into them; an int key kind for
a set or for `dict.fromkeys` keys filled with a list's strs; a str stored by `list.store` into a
list of ints; an atomic list stored in a global through an open view; an atomic list in a global
that every view leaves open, appended strs; an atomic open template result; a dict of str keys
re-kinded to int keys by `empty.kind`; a generator of lists of ints declared to yield lists of
strs, and a consumer that unpacks its lists of ints as lists of strs and appends a str; and an
atomic list in a global that a view of another family or a compared address leaves untyped. A
small program in the test's directory has the shapes the example lacks: an atomic list, every
local view of it a list of ints, packed as a list of strs, appended to a list of lists of strs,
stored as the list item of a tuple, and passed through a `Callable[[list[str]], None]`. Lean must
reject each; disabling each rule makes a control fail. The weaker assumptions for words read by
`list.load` or `tuple.load`, other generator frame words and calls outside the snapshot, and the
refusals of an unknown callee and of an item word that no `slot.pack` here made, have no control.
A second small program passes an atomic list through a protocol method whose table's function
appends strs, and returns one from a generator that `yield from` reads as a list of strs. A third
has a `list[str]` subclass whose method appends strs, a `dict[str,int]` subclass and a function
writing keys of a class `K` into its `dict[K,int]` parameter: the list subclass's header copied
from an atomic list, the dict subclass's from a dict of int keys, an int key kind for the dict of
`K` keys and a use of the new object before its header is copied are rejected, and a header word
copied from another list or not copied at all is unsupported. A fourth has a `set[str]` subclass
whose method adds strs and a `frozenset[str]` subclass: the set subclass's header copied from a set
of int keys and a use before the copy are rejected; a header word from another set, one not
copied, a frozenset subclass's header word read as a set's, and a later header store through a
holder of type `Tags` or `opt[Tags]` are unsupported. On
`coro_peek.py`, `peek()` reads its coroutine's result as a list of strs; it is rejected where the
coroutine's `gen.ret` packs a list of ints, or where another store writes a word into a frame's
result word (with that premise taken as given instead, Lean accepts the first).

## Run and coverage

`check_lean_guard_corpus.py` runs the check on each program it inspects (its `gc_*` counts), and
the CI `contracts` group's bounded selection includes `gc_arrays.py`:

```sh
python3.13 tools/inspect_compiler.py tools/lean_boundary/examples/gc_arrays.py \
  --output /tmp/gc-arrays --typed-after-only --guard-evidence
python3.13 tools/check_lean_gc.py --snapshot /tmp/gc-arrays/typed-after.json
```

A sweep on 2026-11-12 of all 2,418 differential programs and deviations (snapshots of the compiler
at `e7ec9bb8`) proved 188,950 of 189,325 obligations in 25,998 functions: 2,377 programs are
proved, 32 rejected and 9 unsupported. 12 are rejected only for the copy memo's pun, 19 for a
template's empty result that its caller types, directly or through a call cycle, and one,
`dict_union_object_keys.py`, for a generic function whose keys stay a type parameter. The
unsupported functions are `html.entities`' initializer and `class_ids_wide.py`'s module code, whose
graphs pass 16,384 nodes, and the `sqids` constructor, which makes a 358-item tuple. The generators
(504 across the corpus), the regex engine's `sre_match` and the constant tables that an earlier
sweep left unsupported raised no rejection. Designing the check found the bug `e7ec9bb8` fixes:
`list(())` allocated an atomic array that its callers typed as a list of strs. The check rejected
`generic_annotations.py` and `iterate_tuples.py` before the fix, and its regressions crash without
it.

### Alpha.1 container subclasses and open enum values

The 106 programs added from v0.6.1 to `41dffd36201e` contain 60 rejected
function records in 15 programs ([#1643](https://github.com/den-run-ai/pystachy/issues/1643)).
At 57 first failures, a subclass-typed value reaches an operation requiring
a scanned array or scanned dict keys, with no inferred allocation kind. This
includes direct calls such as `Rows.add` appending a string, and conversions
such as `Registry` used as `opt[dict[str,int]]`. Recovering the subtype's
built-in view alone is insufficient: a proof must connect its backing header
to an allocator or a verified caller contract.

Two other failures in `builtin_list_iterate` and `builtin_list_stack` have a
known atomic destination. `set.new(0)` creates a set of integers and
`set.update_list` takes a subclass as a list of integers (L183:39 and L162:39).
The model requires a scanned destination when it cannot rule out pointer
elements in that source. The sixtieth failure, in `lib_enum_boundary`, is a
different case: `_FlagType._missing_` loads a `dict[int,T]` field before
`dict.set` at L429:25. The open value type leaves the value-array kind unproved.
These diagnostics identify the missing allocation or element facts. They do
not establish a runtime collection failure. The adapter now connects each subclass object to the
container whose header lowering copies into it, and reads `T` there as the program's class
`T(IntFlag)` (as it reads `dict_union_object_keys`'s class `K`): each such record of the
2026-12-30 report is proved.

The GC adapter also reports two unsupported initializers. Candidate inference
reaches its resource bound for `getattr_hook_lookup`, and structural validation
of `getattr_hook_unbound` finds an unreachable definition (`%t188`). To repeat
the release-scoped sweep after building the Lean checkers, run:

```sh
git diff --diff-filter=A --name-only v0.6.1 41dffd36201e -- tests/programs tests/deviations \
  | grep '\.py$' | xargs python3.13 tools/lean_report.py --jobs 1 \
    --output /tmp/alpha1.md --records /tmp/alpha1.jsonl
```
