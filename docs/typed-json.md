# Explicit typed JSON decoding (prototype)

`pystachy_json.decode(text, Schema)` parses a JSON document directly into the
requested dataclasses and typed containers. The schema is explicit at the call
site. It is a separate API; `json.loads()` keeps its existing recursive
`JSONValue` and dynamic `Any` behavior.

This is a bounded first slice of [#717](https://github.com/den-run-ai/pystachy/issues/717).
It supports acyclic records with required fields. Defaults, imported schemas,
recursive records and broader unions remain work for that issue.

## Example and CPython twin

```python
from dataclasses import dataclass
from pystachy_json import decode


@dataclass
class Event:
    name: str
    score: int
    tags: list[str]
    weight: float | None


events = decode(
    '[{"name":"start","score":7,"tags":["api"],"weight":null}]',
    list[Event],
)
print(events[0].name, events[0].score, events[0].tags, events[0].weight)
```

From a source checkout, save this as `events.py` and run:

```sh
PYTHONPATH=tools/rt_cpython python3 events.py
./pystachy run events.py
./pystachy build events.py -o events
./events
```

Each prints `start 7 ['api'] None`. The CPython twin is the standalone
[`lib/pystachy_json.py`](../lib/pystachy_json.py); `tools/rt_cpython` exposes that
file without adding the rest of `lib` to CPython's search path. Applications can
distribute that standalone module on their **CPython** import path. For a native
build, leave the twin off `PYSTACHY_PATH` and out of the program's directory:
the compiler uses the decoder bundled with its selected `PYSTACHY_HOME`. An
application module named `pystachy_json` takes precedence as an ordinary import.

## Schema contract

| Schema | Accepted input and result |
|---|---|
| `str` | JSON string, including Unicode escapes, surrogate pairs and lone surrogates. |
| `bool` | Exactly JSON `true` or `false`. |
| `int` | An integer token in the signed 64-bit range. Booleans, decimal-point tokens and exponent tokens are rejected. |
| `float` | A JSON integer or fractional/exponent token converted to a finite float; integer `-0` retains a negative sign. `NaN`, infinities and overflow to infinity are rejected. |
| `None` | Exactly JSON `null`. |
| `T \| None` | Either `null` or a value accepted by `T`. This does not make a record field optional to omit. |
| `list[T]` | A JSON array producing a fresh list with elements of `T`. |
| `dict[str, T]` | A JSON object producing a fresh dictionary with values of `T`, in input order. |
| Plain dataclass | A JSON object supplying every annotated field exactly once. Fields may use the schemas above, including other supported dataclasses. |

Two combinations inherit restrictions from Pystachy's ordinary typed storage:
the native compiler cannot construct the decoder's `list[None]`, or declare a
dataclass field annotated only as `None`. The CPython twin can decode both.
These restrictions do not apply to a top-level `None` schema, a `dict[str, None]`
with null values, or optional fields and container items such as `int | None`.
`None | None` is not a valid Python type expression; use `None` for a top-level
null value. A nullable field still requires a supported non-null type.

Integer decoding stays signed 64-bit in a module that enables
[`# pystachy: python-int`](python-int.md). A successfully decoded value can then
participate in promoting arithmetic. An out-of-range token raises `OverflowError`
with `typed JSON integer exceeds signed 64-bit range`. Float schemas can consume
integer tokens beyond 64 bits when conversion produces a finite float.

Record keys can arrive in any order. Missing fields, unknown fields and duplicate
keys are errors. Duplicate detection compares decoded strings, so `"score"` and
`"sc\u006fre"` collide. A duplicate or unknown key is rejected at the start of its
value, before reading that value. Optional fields are still required: a
`float | None` field accepts an explicit `null` but has no implicit default.

Every successful decode creates new result containers and records. Fields use the
original dataclass constructor and retain the declared order and keyword-only
behavior. Normal methods and literal dataclass options such as `frozen=True` and
`kw_only=True` are allowed. An annotated field may not share a method's name:
CPython would treat that method as a default value.
Names used in a field's type annotation must also be unshadowed in the class
body. For example, a method named `int` conflicts with an `x: int` field. The
compiler checks this conservatively in both declaration orders because eager and
deferred annotations can resolve names at different times.

Defaults and `default_factory`, custom `__init__`, `__post_init__`, `__new__` or
`__setattr__`, inheritance, `ClassVar`, `InitVar`, private/repeated fields and
recursive records are rejected. Schema traversal is limited to 64 levels,
counting record, container and optional edges; it does not expand an unbounded
recursive type. The parser also caps container depth at 64.

## Native admission

The compiler generates ordinary typed parser functions before its normal type
inference. The initial implementation requires:

- A direct `decode(text, Schema)` call with exactly two positional arguments.
  `from pystachy_json import decode as read` and `import pystachy_json as tj` work.
  The decoder import must be at module level, precede the call and remain bound.
- A schema expression containing unshadowed builtin scalar/container names or a
  dataclass declared in the same module. A record declaration must precede the
  call, or the function containing the call. The record has one `dataclass`
  decorator; its options are literal booleans.
- Calls at module level or in ordinary functions. Decoder calls in class bodies,
  methods, lambdas and comprehensions are outside this first slice. An ordinary
  function's parameter can shadow the decoder name and retains its normal behavior.

Runtime schema values, schema aliases, imported record classes, quoted field
annotations, `typing.Optional`, arbitrary unions and callback use of `decode`
are not native schema forms. The CPython twin inspects types at runtime and is
more permissive about where declarations and calls occur; use the native
admission rules when the same source must compile. A leading
`from __future__ import annotations` works with concrete field names; individual
quoted annotations are not native schema expressions.

The text argument is evaluated exactly once in its original position. The
compiler does not change the user's class declaration. A user module named
`pystachy_json` retains ordinary import behavior; only the shipped API is lowered.
Schema identities and declarations are static contracts, not runtime mutation or
reflection interfaces.

## Errors and implementation

For a supported schema, syntax and value mismatches raise `ValueError` with a
`typed JSON:` message and a zero-based Unicode character position. The position
is the offending token, key's value, missing field's closing position, or end of
input as appropriate. A leading BOM retains `json.JSONDecodeError`. Integer
overflow has the separate `OverflowError` contract above. These messages are
specific to this API; they do not claim CPython `json.loads()` diagnostic parity.
Unsupported native schemas produce a compile-time diagnostic. The CPython twin
raises `TypeError` for unsupported runtime schemas or non-string input.

Generated functions read scalar tokens through the existing `json._Parser`
scanner, allocate the requested list/dict representations, hold record fields in
typed local variables, and invoke the original record constructor. They never
call `json.loads()` or `_Parser.value/array/object` and never allocate an
intermediate generic JSON container tree. The reused numeric scanner can still
produce a temporary scalar union value; this is not a claim that all scalar
boxing or allocations disappear.

The independent CPython twin uses CPython's string scanner and a JSON-number
regular expression. It builds the requested values while parsing. For record
construction it holds already-typed fields in a temporary keyword-argument
dictionary. It does not call `json.loads()` on the document or decode a generic
container tree first.

## Validation and measurements

`tests/programs/library/typed_json_*.py` are differential programs recorded from
pinned CPython, including nested records, methods/import aliases, invalid input
positions, duplicate/unknown/missing keys, number boundaries and promoting-int
callers. `tests/errors/library/typed_json_*.py` and
`tools/test_json_schema.py` cover rejected declarations, original class and
argument preservation, user-module shadows and the absence of generic tree
builders in the emitted IR. The hosted tests run in `make check-fast`.

The paired consumer in [`bench/typed_json`](../bench/typed_json/README.md)
compares direct parsing with `json.loads()` followed by explicit validation and
record construction. It verifies every output field on every measured
iteration, checks complete output against independent CPython before accepting
timings, and reports compilation, source expansion, IR/binary size and peak RSS.
It does not establish a general application speedup or complete #717's requested
comparison with other JSON libraries.
