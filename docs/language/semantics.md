# Execution and expressions

This reference expands the [language guide](../language.md). Types, function specialization,
closures and class fields are described in [typing](typing.md); imports and builtin APIs are in
[modules](modules.md).

## Statements

| Category | Supported statements |
|---|---|
| Assignment | Simple, chained, annotated and augmented assignment; tuple/list unpacking, with one starred target or none, and swaps |
| Control flow | `if` / `elif` / `else`, bounded `match`, `while`, `for`, loop `else`, `break`, `continue`, `return` |
| Scope and definitions | `global`, `nonlocal`, `def`, nested function definitions, lambdas, supported class definitions |
| Runtime checks | `assert`, `raise`, `try` / `except` / `else` / `finally` |
| Resources | `with` over files and [context managers](#context-managers) of the program's classes, several items, with or without parentheses |
| Deletion | `del` of a local, list item, dict key or supported object's item |
| Other | Imports, docstrings, `pass` and `...` |

`+=` on a list extends it in place. Object in-place operators use `__iadd__` and the
corresponding methods when supported. Deleting a variable makes later reads raise
`NameError` or `UnboundLocalError`; deleting a global from a function is unsupported. A
generator expression has its own scope, as CPython's does: where its element or a later clause
reads a variable of the function around it that is unbound, it raises `NameError` for a free
variable, while its first iterable, read where the expression is, and a comprehension's clauses
raise `UnboundLocalError`
([test](../../tests/programs/language/genexp_unbound_free.py)).

A starred target, as in `head, *body, tail = xs`, gets a new list of the items the other targets
leave. It takes what a `for` loop iterates, and `range()`, `enumerate()`, `zip()`, `map()`,
`filter()` and generator expressions; every item is taken before the first target is assigned.
Too few items raise CPython's `ValueError`. Of a tuple, the starred list holds its items'
common type; items of types no one type holds need an annotation (`body: list[int | str]`).

Loops can consume ranges, lists, strings, dictionaries, sets, files, homogeneous tuples and
NamedTuples, supported objects, and dictionary `items()`, `keys()` and `values()`.
`enumerate(..., start=...)`, `zip()` and `reversed()` work in supported contexts.
A loop or a comprehension also takes `enumerate(zip(...))`, with or without `start`, as in
`for i, (a, b) in enumerate(zip(xs, ys), 1)`; other nested wrappers need a list first.
A dictionary or set whose size changes while its iterator is active raises `RuntimeError`.
`zip()` creates its operands' iterators in order, before iteration starts, then takes one
item of each in turn and stops at the first exhausted one.

Restrictions on nested iterator-like expressions, snapshots and mutation are listed in
[compatibility](compatibility.md).

### Structural patterns

`match` supports literal values (`None`, booleans, integers, floats, strings and bytes),
wildcards, captures, `as`, alternatives (`|`), guards, sequence patterns of tuples and lists,
with or without a starred subpattern, plain fields of statically known dataclasses, and mapping
patterns of dicts. The
subject is evaluated once. Cases and alternatives run
in source order. Captured values are staged until the whole pattern succeeds, then bound
before its guard runs. A failed later subpattern leaves existing user bindings unchanged;
a successful pattern followed by a false guard keeps its captures. A capture that never
executes retains ordinary unbound-local behavior. Closures capture these variables as
they do assignments.

```python
def classify(point: tuple[int, int]) -> str:
    match point:
        case (0, y) if y > 0:
            return "positive axis"
        case (x, y):
            return str(x + y)
```

Tuple lengths and known subject types select branches during compilation. Dataclass
positional fields follow generated `__match_args__`, including `init=False`, `kw_only`
and `match_args=False`; keywords can select initialized plain fields. Field values are
obtained before their subpatterns run, so an equality callback cannot change a later
field's already selected value. A class that is not a dataclass matches the same way when it
has no base class, no subclasses and no attribute hooks: positional subpatterns follow its
`__match_args__`, a literal tuple of attribute names, and keywords select attributes that every
object of it has ([test](../../tests/programs/language/match_plain_class.py)). A mapping pattern
matches a dict whose keys are strings or ints: each of its literal keys is looked up in turn, and
every key's value is taken before any subpattern runs. After the subpatterns succeed, `**rest` merges
the subject into an empty dict and removes the matched keys ([test](../../tests/programs/language/match_mapping.py),
[order](../../tests/programs/language/match_mapping_order.py),
[iteration](../../tests/programs/language/match_mapping_rest.py)). A key of another type than the
dict's keys, such as an int key of a dict with string keys, matches nothing, and no scalar,
sequence or set subject matches a mapping pattern. Captures retain their concrete storage; the lowering
uses ordinary assignments and branches, without a runtime pattern matcher. Where a case's
test is true its captures are bound, so its guard and body read them without an
unbound-local check.

Mapping patterns of a subject that is no dict (an optional dict, a dict subclass's object or a
dynamic `Any` value), of a dict whose keys are of another type, with a key that is a dotted name,
a number of another type than the dict's keys or an int past 64 bits; complex literals, class
patterns of a class hierarchy, a class template or a
class with a base, a dataclass's custom `__match_args__`, another class's `__match_args__` that is
no literal tuple of names, and classes with attribute hooks (also `__getattr__`) remain unsupported; the
error names the statement's first such pattern.
A class body rejects a `match` statement as it rejects an `if` statement there. For a dynamic
`Any` or [`Protocol` subject](../../tests/programs/language/match_protocol_class.py), a class
pattern tests `isinstance()` and reads the typed fields of the object it finds. In its case,
a Protocol subject's local and an `as` capture [narrow](../../tests/programs/language/match_protocol_narrow.py)
to that class, as after `isinstance()`, until assigned again, where the function needs that to
compile, also one whose [return is inferred](../../tests/programs/language/match_protocol_narrow_inferred.py);
an earlier case's capture or guard that may bind the local again leaves it unnarrowed,
and a function that [compiles without it](../../tests/programs/language/match_protocol_narrow_joins.py)
keeps the Protocol's type. A subject read from an [attribute](../../tests/programs/language/match_protocol_narrow_paths.py)
(`match self.r:`) or, in module code, from a [module variable](../../tests/programs/language/match_protocol_narrow_module.py)
narrows that attribute's or variable's reads in the case as `isinstance()` of an attribute does, until a
call, a `yield` or a [store](../../tests/errors/language/match_protocol_path_rebound.py) that may
change it (in module code, a store to any module variable), also where the program
[uses dynamic `Any`](../../tests/programs/language/match_protocol_narrow_dynany.py); code that
[compiles without it](../../tests/programs/language/match_protocol_narrow_paths_joins.py) keeps the
Protocol's type there too. A union
subject or a pattern naming a protocol as its class is rejected.
A sequence pattern decides a fixed tuple's length during compilation and tests a list's, a
runtime-length tuple's or a `range`'s where the match runs. `*rest` captures a new list of the items between
those before and after it, and `*_` captures nothing. A dict, set, string, bytes or scalar subject,
including a promoting integer, matches no sequence pattern. As in CPython, a list's items are
taken before any subpattern runs, or each just before its subpattern after a `*_`; a nested
sequence or class pattern of a list subject therefore needs `*_`. A starred capture of no items
of a fixed tuple is an empty list of the type its items have in common, or is rejected if they
have none. Optional and union sequence subjects
need explicit narrowing before matching ([#1305](https://github.com/den-run-ai/pystachy/issues/1305)).
A dynamic `Any` subject matches a sequence pattern where it holds a list, a tuple (a NamedTuple's
object too), a `range` or a `collections.deque` (a subclass's object too, unless its class defines
its own `__len__`, `__iter__` or `__getitem__`: a [deviation](compatibility.md#dynamic-any-opt-in-prototype));
its items are read through `Any`, and since it may be a list, a nested sequence or class pattern
needs `*_` there too ([test](../../tests/programs/inference/dynany_match_patterns.py),
[deque](../../tests/programs/inference/dynany_match_deque.py)). A NamedTuple whose class defines
`__len__` matches by it; unless the pattern has `*_` or only wildcards, fields that do not then fit
it raise CPython's `ValueError` before any subpattern runs ([test](../../tests/programs/inference/dynany_match_nt_len.py)).
Literal and capture patterns can still consume dynamic `Any`. Boolean singleton patterns require concrete
`bool` or dynamic `Any` when the subject could hold more than one scalar type. Existing
equality and inference restrictions apply to value patterns and capture joins.

## Literals and formatting

Numeric literals support decimal, hexadecimal, octal, binary and underscore separators.
Strings support raw and triple-quoted literals, implicit concatenation and escapes other
than `\N{...}`.

F-strings support `!r`, `!s`, `!a`, debug `=`, nested format specifications and the
format-spec mini-language. Replacement fields follow Python 3.12's grammar (PEP 701): they may
reuse the f-string's quote, nest f-strings, and hold backslashes, newlines and comments.

`%` formatting requires a literal format string, or a module global that one module-level
assignment binds to one (`FMT = "%8.3f"`, also `Final`) where nothing else in the program, not
even a function's local, binds its name. It supports `s r a d i u x X o e E f F g G c`, flags,
widths and precisions, but not `*` widths or precisions, or integer precisions. A dict, or an
object with `__getitem__`, on the right takes conversions that name keys, `"%(name)s: %(count)d"
% row`: each key is looked up as its conversion comes, and a missing one raises `KeyError`.
As in CPython, any right operand but a tuple or a str that has `__getitem__` (a list, a `bytes`,
a dict) is such a mapping, so a format without conversions uses none of it and raises nothing
(`"a" % ["x"]` is `"a"`); a closed union or an `| None` value that may be one still raises
`TypeError` there
([test](../../tests/programs/strings/percent_mapping_argument.py)).
Every conversion of such a format names a key. A variable format string such as `fmt % value` is rejected. A literal format of
only `%s`, `%r` and `%a` conversions, whose widths and precisions have at most two digits,
applied to a tuple display with one item for each, is evaluated as CPython 3.11+ compiles it,
as an f-string: each item just before its conversion. Any other `%` evaluates all its
arguments first.

`str.format()` and `str.format_map()` (also `str.format(FMT, ...)`) of a literal format string or
such a module global are compiled like an f-string: automatic and manual numbering, keyword
fields, `.attr` and `[key]` lookups, `!r`, `!s`, `!a` and nested fields in a spec. The arguments
are evaluated first, then the fields are formatted left to right; a malformed format, mixed
numbering, a missing argument or an unknown conversion raises CPython's error when that field is
reached. `*` unpacks a tuple, or a list after the other positional arguments; `**` unpacks a
function's `**kwargs`, a dict display with string keys or one `dict[str, T]`. `"...".format` can
be `map()`'s function, but neither method is otherwise a value.

`fmt.format(...)` (and `str.format(fmt, ...)`) of a format string computed at run time is
formatted by lib's `_pystachy_format`, a port of CPython's parser of format strings: the same
fields, conversions, nested specs and errors, each field parsed and formatted in turn, so that a
malformed later field raises after an earlier field's `__format__` has run. The receiver is
evaluated first, then the arguments in order (a sole `*` pack once the keywords are evaluated);
they are passed as [`object` values](typing.md#object-storage), which `format()`, `str()` and
`repr()` format as their own types do, a class's own `__format__`, `__str__` and `__repr__`
included. An argument that cannot be an `object` value (a typed list, dict or set held in a
variable, `bytes`) is a compile-time error that names `str(x)` or `repr(x)` as the remedy. `**`
takes a function's `**kwargs`, a dict display with string keys, or one `dict[str, T]` alone; a
name given twice raises CPython's `TypeError`. Attribute and item fields raise
`NotImplementedError` ([deviation](compatibility.md#formatting-limits)). `format_map()` of a
computed format is rejected.

## Operators and containers

Supported operations include arithmetic, bitwise operations, chained comparisons,
`in` / `not in`, boolean operations returning operands, conditional expressions, negative
indices, string, list and tuple slices with optional steps, and assignment to and deletion
of list slices. Integer `//` and `%` floor as in Python;
true division is correctly rounded, and int/float comparisons are exact within the
supported types.

Container expressions include list, dict, set and tuple displays; list, set and dict
comprehensions; and tuple concatenation or repetition by a constant. Set and frozenset
operations support union, intersection, difference, symmetric difference, subset ordering
and in-place forms.

A comprehension or generator expression may have several `for` and `if` clauses. As in
CPython, its first iterable is evaluated once in the enclosing scope; each later iterable and
condition is evaluated for every item of the clauses before it, and the clauses' variables
belong to the comprehension: a later `for` clause that binds an earlier clause's variable
binds the same variable. A dict comprehension evaluates each key before its value; a repeated
key keeps its first position and takes the last value. A clause or `for` target that reads a
variable which only its own or a later `for` clause binds is rejected (CPython raises
`UnboundLocalError`), as is a rebinding to another type that a clause between the two can read.
A starred item in a list or tuple display, `[a, *xs, *range(n)]`, takes the iterable's items
where it stands. A tuple display whose starred items are tuples is a tuple of their items;
with another iterable, it is a runtime-length tuple.

An assignment expression, `x := v`, assigns `v` to `x` as `x = v` would, in the function or
module code around it, also from a comprehension or generator expression (PEP 572); its value is
`v`. Tests such as `if (m := pattern.match(s)) is not None:` narrow `x` as a test of the name
does. Where the expression may not have run (after `and` or `or`, in one arm of a conditional
expression, in a comprehension over nothing), a later read of `x` raises `UnboundLocalError` or
`NameError`. This also covers assignment expressions in lambda defaults: the defaults run when
the lambda is created. Where an `if` statement's test is true, each operand of its `and` has
run, so the branch reads what they bound without that check. A comprehension's filters run
before its element. An unannotated template parameter specialized to `None` cannot be rebound by
a conditional assignment expression; annotate that parameter as `T | None` to allow both values.

`is` and `is not` are supported for identity-bearing values, not numbers.
Booleans use their two fixed values, so `flag is True` behaves as equality. A number or bool is
never an object of a class, so `x is obj` is `False` for one (`is not` `True`), as in CPython.
For one that may be `None` (`x: int | None`), `x is obj` is `True` only where both are `None`.
Comparisons with `None` are supported where the static types permit them.

## Iterator-like expressions

Generator expressions, `range()`, `reversed()`, `enumerate()`, `zip()`, `map()` and
`filter()` can be direct arguments of `list`, `sorted`, `sum`, `min`, `max`, `any`,
`all`, `math.fsum`, `math.prod`, `str.join` and `list.extend`, those that give key/value pairs
of `dict`, the value assigned to a list slice or to a starred target, a `*` item of a list
or tuple display, or (but for `range()`, a value, and generator expressions, generators) a
starred argument of a call, `f(*map(g, xs))`, whose items are taken where the star stands,
subject to each consumer's item types. A sole starred one beside keyword arguments that are not
constants is rejected: CPython takes its items only after it evaluates them (pass
`*list(...)`). `tuple()` also accepts generator
expressions and `range`/`map`/`filter`/`reversed` calls producing supported scalar or optional
scalar items. Direct `enumerate`/`zip` items are tuples; project a scalar in a generator
expression first ([runtime-length tuples](typing.md)).

These expressions are compiled for their consumer rather than creating a general generator.
`map()` and `filter()` evaluate their function before iteration.
`any()` and `all()` stop at the deciding item, including over files.
`list.extend()` appends each generated item as it is produced; a slice assignment takes the
items once the list and the slice's bounds are evaluated.
`x in range(...)` is also supported.

Some consumers materialize input before processing it; see the
[evaluation-order differences](compatibility.md#containers-and-evaluation-order).

## Range objects

`range()` anywhere else is a range object, CPython's: a value to assign, pass, return or store
(`r: range` annotates one), as in `codecs.make_identity_dict(range(256))`. It is an object of the
class in [`lib/_pystachy_range.py`](../../lib/_pystachy_range.py), which the compiler loads for a
program that may use one: one that reads the builtin `range` other than as a `range(...)` it steps
through itself, as above. A `for` loop or comprehension over a range object, and the consumers
above, step through its numbers as through `range(...)` itself; `enumerate()`, `zip()` and
generator expressions take them one at a time, and `range()` may be nested in `enumerate()` and
`zip()`. `len()`, `bool()`, `x in r` of an int (an `int | None` that is None is in no range),
`r[i]` with negative indices, slices (ranges), `r.start`, `r.stop` and `r.step`, `==` and `!=`
(as sequences: `range(0) == range(5, 5)`, and never equal to a value of another builtin type),
`hash()`, `r.index(x)`, `r.count(x)`, `reversed(r)` where `reversed()` is supported, `iter(r)`,
`repr()` and `str()`, `isinstance(r, range)`, `type(r).__name__` and `type(r) is range` behave
as in CPython. A range of 2**63 numbers or more is held, but `len()` of it raises CPython's
`OverflowError`, and an item or slice bound beyond 64 bits raises Pystachy's
([integers](compatibility.md#numbers)). The compiler rejects the operations that CPython would
reject at run time (ordering comparisons, assigning an attribute), `in` of other than an int or a
bool, `r[i]`, `index()` and `count()` of other than an int (also of a bool), `==` with a value
that may be `None` but is not a range, `type(r)` as a value, and the reflection of `dir()` and
`vars()`.

## Sentinels

`object()` makes a new object of the builtins' `object` type at each call, as a sentinel is made
(`_MISSING = object()`, a parameter's default tested with `x is _MISSING`). It is an object of the
class in [`lib/_pystachy_object.py`](../../lib/_pystachy_object.py), which the compiler loads for a
program that may call `object()`. `is`, `is not`, `==` and `!=` compare identities (a value of a
builtin type, such as an int, a str, a list, a range, a generator or a function, is never equal to
one), `hash()`, dict keys and set elements use the identity, `bool()` is true, `repr()` and `str()`
give `<object object at 0x...>` with Pystachy's address, `type(x).__name__` is `object` and
`type(x).__module__` is `builtins`, and `isinstance(x, object)` and `type(x) is object` are true.
The compiler rejects `object()` with arguments (CPython's `TypeError`), assigning an attribute of
such an object, `==` and `!=` between such an object and an object of a class or an exception
(whose `__eq__` CPython may call), and a variable, return value or `dict.get()` default that would
hold either such an object or a value of another type, as no union holds one yet
([#251](https://github.com/den-run-ai/pystachy/issues/251)). It loads the class for a program one of
whose modules calls the name `object`, so in a program none of whose modules calls `object()` it
also rejects a call by another name (`builtins.object()`, or an alias that an import or an
assignment binds, `obj = object`) and `type(x) is object`; in any other program such a call makes a
sentinel too.

A parameter annotated with a type `T` whose default is such a module-level sentinel
(`def copy(self, items: list[int] = _MISSING)`, as mypy's `Bogus[...] = _dummy`) takes a `T`, or
the sentinel itself where a call leaves it out or passes it. Each call is compiled for the case it
is, which decides `items is _MISSING`: only the branch that runs is compiled, in
`x if items is _MISSING else items` and in `if items is _MISSING: items = ...`. Another `object()`
as the argument is an error, and a `T` that can hold an `object()` (such as `object`) keeps the
test for run time ([test](../../tests/programs/classes/object_sentinel_params.py)), as does a
parameter that a nested function assigns (`nonlocal items`). With dynamic `Any`, a sentinel
annotated `Final[Any]` reaches the parameter as the sentinel too, so a `list` of objects need not
become `Any` ([test](../../tests/programs/classes/object_sentinel_items_dynamic.py)); a function
that does not compile so, such as one storing an `Any` value in the parameter, takes the dynamic
value and tests it at run time ([test](../../tests/programs/classes/object_sentinel_any_store_dynamic.py)).

## Complex numbers

`complex` is CPython's: imaginary literals (`1.5j`), `complex()` of a number, of a string (with
CPython's grammar and `ValueError`s) or of two parts, by position or by keyword (a string with a
second argument raises CPython's `TypeError` when called), `c.real`, `c.imag` and `c.conjugate()`,
and `+`, `-`, `*`, `/` and `**` with another complex number, an `int`, a `bool` or a `float` on
either side, which CPython 3.13 converts to `float(x)` and `0.0` (an int too large raises its
`OverflowError`). A complex number is an object of the class in
[`lib/_pystachy_complex.py`](../../lib/_pystachy_complex.py), which the compiler loads for a
program that may use one: an imaginary literal or a read of the name `complex`. Division, power and
`abs()` are runtime.c's ports of CPython 3.13's, with the same IEEE results and errors
(`ZeroDivisionError: complex division by zero`, `OverflowError: complex exponentiation`). `==` and
`!=` compare exactly, also with an int (`complex(2**53) == 2**53 + 1` is false), and `hash()` is
CPython's, so a complex number equal to an int or a float hashes as it does. `bool()`, unary `-`
and `+`, `repr()`, `str()`, `format()` and f-string format specifications,
`isinstance(c, complex)`, `type(c).__name__`, `type(c) is complex`, dict keys, set elements and
`copy` behave as in CPython. The compiler rejects what CPython rejects at run time (ordering, `//`,
`%`, `divmod()`, `round()`, `int()`, `float()` and `math` functions of one, assigning an
attribute), an `int` or a `float` where `complex` is declared (write `2+0j` or `complex(2)`),
`sum()` of complex numbers, and subclasses of `complex`. Unions with other scalars
are [closed scalar unions](typing.md#closed-scalar-unions), and unions with only objects of
classes, `complex | C`, [native reference unions](typing.md#native-reference-unions). In a module
that opts in to dynamic `Any`, an `Any` value may hold a complex number, whose operations are
the class's methods (`__add__` and the others, a reflected one for an `int`, `float` or `bool`
on the left), as CPython's are. There is no `cmath`.

Direct `c.__eq__(other)` calls that may return `NotImplemented` are rejected under the
[bounded comparison return contract](#object-protocols), including calls through `Any`.

## Iterators

`iter(x)` returns an iterator object that shares its position with every use, as CPython's:

```python
it = iter(lines)
header = next(it)
for line in it:  # the lines after the header
    print(line)
```

`iter()` accepts lists, strings, homogeneous tuples, dictionaries and their `keys()`,
`values()` and `items()`, sets, `range(...)` and range objects, files and objects with
`__iter__`. A file is its own iterator. A builtin container's iterator is an object of a class in
[`lib/_pystachy_iterators.py`](../../lib/_pystachy_iterators.py): it reads a list's current
length at each step, fails if a dictionary or set changes size, and stays exhausted once
`StopIteration` is raised. `next(it)` calls `it.__next__()` (a file's next line);
`next(it, default)` returns the default instead of raising `StopIteration`, and has the type
of both, such as `T | None` for a `None` default. `iter(callable, sentinel)` and `iter()` of
`enumerate()`, `zip()`, `map()`, `filter()`, `reversed()` or a generator expression are
unsupported.

An iterator's type is its class. `Iterator[T]` and `Iterable[T]` annotations (`typing`'s or
`collections.abc`'s) therefore type nothing, as a class template's name does: a function with
such a parameter or return is compiled for each call's argument types, a class whose
`__init__` takes one or calls `iter()` is a class template, and an annotated variable or field
has its value's type. A `Generic[T]` class's `Iterable[T]` parameter binds `T` to the items.
A class may derive from `typing`'s or `collections.abc`'s `Iterator[...]` or `Iterable[...]` (or
the unsubscripted name), where the subscript names only types (no call or attribute of a module).
Where it names no type variable, the class derives from lib's port of that ABC, as from any of
[`collections.abc`'s classes](typing.md#single-inheritance), and inherits `Iterator`'s `__iter__`;
a missing `__next__` raises CPython's `TypeError` where an object is made
([test](../../tests/programs/classes/iterator_base_no_next.py)). Where it names one and the class
defines the methods that abstract base requires, `__iter__` and `__next__` (`__iter__`), the
class is a class of its own, generic in those type variables, as with `Generic[T]`
(`class topsort(Iterator[set[T]])`), whose abstract methods keep its objects from being made, as
`ABCMeta` makes it. Reflection of either's objects (`dir()`, `hasattr()` of the attributes
`ABCMeta` and the base give it) is not supported
([test](../../tests/programs/classes/iterator_base.py)).
Where iterators of distinct types with one item type meet in one location, and no other join
applies (as a class's and its subclass's do: the base class), it holds the
stored interface `Iterator[T]`, whose value is the iterator itself; a protocol's methods can
also declare `Iterator[T]` and `Iterable[T]` values
([stored interfaces](typing.md#protocols-and-stored-interfaces)).

## Generators

A function or method whose body contains `yield` or `yield from` is a generator function.
Calling one runs none of its body: it makes a generator object, which runs to its next `yield`
each time a consumer asks for an item. Generator functions that yield one type and take one
type from `send()` share one static type (`Generator[T]` in messages, `Generator[T, S]` where
the send type `S` is not `None`). A generator function's return annotation is `Iterator[T]`,
`Iterable[T]` or `Generator[Y, S, R]`, from `typing` or `collections.abc`; elsewhere
`Iterator[T]` and `Iterable[T]` type nothing (see [iterators](#iterators)), so a parameter
annotated so takes generators as well as iterator objects, and `Generator[T, None, None]` names
a generator's type (`holder: list[Generator[int, None, None]] = []`). A generator that takes `S`
is also one that takes `None`. An unannotated generator function is a template: its first
`yield` gives the type for each call's argument types, and its send type is `None`. An
`__iter__` or `__reversed__` that yields makes the generator that iterates its object.

| Use | Behavior |
|---|---|
| `for` loops, `enumerate()`, `zip()`, comprehensions | Each item as the generator yields it; a finished generator yields nothing |
| `next(g)`, `next(g, default)`, `g.__next__()` | The next item; `StopIteration` (or the default) once it has finished |
| `iter(g)`, `g.__iter__()`, `iter(o)` | `g` itself; the generator `o.__iter__()` makes |
| `sum`, `min`, `max`, `any`, `all`, `math.fsum`, `math.prod` | The items as they come; `any()` and `all()` stop at the deciding item |
| `list`, `tuple`, `sorted`, `set`, `frozenset`, `str.join`, `list.extend` | All the items |
| `x in g` | Iterates until an item equals `x` |
| `a, b = g`, `a, *rest = g` | One item for each target, then one more step that must find `g` finished; with a starred target, all the items |
| `yield from x` | Each item of `x`; for a generator, delegation (PEP 380: `send()`, `throw()` and `close()` go on to `x`), and `r = yield from g()` is `g`'s return value |
| `g.send(v)` | Resumes `g` with `v` as the value of the `yield` where it is suspended; returns the next item, or raises `StopIteration` once it has finished; `send(None)` is `next(g)`, and another value cannot start `g` (`TypeError`) |
| `g.throw(e)` | Raises `e` (an exception, an exception class or a call of one) at the suspended `yield`; returns the next item if `g` handles it, raises `StopIteration` if `g` finishes, and the exception if it leaves `g`. Into a generator that has not started or has finished, `e` is raised as it is |
| `g.close()` | Raises `GeneratorExit` at the suspended `yield` where a `try`, `with` or `yield from` there may see it, else finishes `g` at once; what `g` raises then comes out of `close()`, and a `yield` after `GeneratorExit` raises `RuntimeError: generator ignored GeneratorExit` |
| `x = yield v` | The value `send()` gave as it resumed the generator: `None` from `next()`, a loop or `throw()`. In a generator annotated `Generator[Y, S, R]` its type is `S \| None`; with a send type of `None`, `None` |

A generator expression that no consumer takes directly, such as one stored in a variable or
returned, is an anonymous generator: its first iterable is evaluated where it is written and the
rest as it runs. Globals are read when it runs. A variable of the enclosing function that it
reads must be assigned where it is written. Where the function may bind the variable again after
the expression (by an assignment, an augmented assignment, a `for` or `with` target, a `:=`,
also in a comprehension or in a nested function's or lambda's default, or a `match` capture),
the generator reads it when it runs, from the function's cell, as in CPython, if its type is
known where the expression is written and is not `None`, the function declares it neither
`global` nor `nonlocal`, and no binding makes it a dynamic `Any` variable. Where a `del` or the
end of an `except ... as` clause unbinds it, the function keeps its "is bound" flag in its cell,
and a read after that raises CPython's `NameError` for a free variable, if no lambda in the
expression names it and the expression does not read it once as it starts (below); for an
`except ... as` clause, also if the generator can run only outside such clauses: a statement of
the function's own body assigns the expression to one name, which no statement that holds such
a clause names, and the statements before the last of those name it only as the one argument of
a builtin such as `next()` or `list()`. Where one of
the function's tests narrowed it there (a `None` test of an optional, an `isinstance()` test of
a union or of a class with subclasses), each read in the generator's own code tests it again, as
a closure does whose test is stale ([compatibility](compatibility.md#errors-and-control-flow)),
if no lambda in the expression names it and the expression does not test it itself where such a
test may not hold, as described below (in an `if` clause before a `for` clause, or anywhere in a
generator function). Two more conditions apply. No generator expression inside it that is itself
made a value (yielded, passed to a function, iterated by a `for` clause) reads the variable in
its own code, which is all of it but its first iterable: where one does, each stored generator
expression of the function takes that variable's value. One that a consumer such as `sum()` or
`sorted()` iterates in place reads the variable as the expression around it does. And, for a
variable whose type a test can narrow (an optional, a union, a class with subclasses, a
protocol), the generator's own test of it must still hold where the generator reads it. It does
where the generator cannot start before the variable is bound for the last time: a statement of
the function's own body assigns the expression, or one that it is the first iterable of (or an
argument of the `zip()` or `enumerate()` call that is), to one name, nothing else in the
function names that name until the statement that binds the variable last has run (the only
statement after that one to bind it, binding it once), and neither a `match` capture nor a `:=`
in the function, or in a function or lambda nested in it, has the variable's name as its target.
Elsewhere no `for` clause of the expression may follow an `if` clause that names the variable
(such a loop runs again after the generator has yielded), and, where the enclosing function is a
generator, the expression may test the variable nowhere: not in an `if` clause, a conditional
expression's condition or an operand of `and` or `or`. Where these conditions do not hold, the
expression is rejected where the bindings other than `:=` and `match` captures (a loop's
counting twice) bind a parameter more than once or a local twice or more. Otherwise the
generator reads the value that the variable has where the expression is written, which differs
from CPython's result where the generator runs after the rebinding. Each expression decides for
itself, and for each variable, so one that reads a variable when it runs may iterate one that
took its value
([#2269](https://github.com/den-run-ai/pystachy/issues/2269); deviations:
[the test may be out of date](../../tests/deviations/gen_expression_param_narrowed_early.py),
[the generator may start first](../../tests/deviations/gen_expression_param_narrowed_reached.py),
[an inner generator expression is made a value](../../tests/deviations/gen_expression_param_inner_stored.py),
[also among a display's items](../../tests/deviations/gen_expression_param_inner_stored_dynamic.py),
[two expressions decide differently](../../tests/deviations/gen_expression_param_rebound_mixed.py),
[the generator may run in an `except ... as` clause](../../tests/deviations/gen_expression_except_as_during.py)).

A `for` loop over a generator that its iterable expression has just made (a call of a generator
function, or of an `__iter__` or `__reversed__` that yields, also inside `enumerate()`, `zip()`
or `reversed()`) closes the generator when the loop is left by its
end, `break`, `return` or an exception, before the code after the loop runs. Closing raises
`GeneratorExit` at the suspended `yield`, so `finally` blocks, `with` blocks and
`except GeneratorExit` run, as in CPython. What the close raises, and a `yield` after
`GeneratorExit`, are reported on stderr as CPython reports exceptions it ignores, and the loop's
exit goes on. Exceptions raised in a loop's body never enter the generator. An exception that
leaves a generator's body finishes the generator; a `StopIteration` becomes
`RuntimeError: generator raised StopIteration` (PEP 479). A generator that resumes itself raises
`ValueError: generator already executing`.

A generator suspended inside a `with` block keeps its context manager: closing it, or throwing
into it, runs the manager's `__exit__` as CPython does, and `contextlib.contextmanager` drives a
generator through these calls (see [context managers](#context-managers)).

`close()` is supported as a statement; its value (what a generator returns as it closes, in
CPython 3.13) is not. `throw(type, value, traceback)` and frame introspection are not
supported, nor `yield from` of an iterator that is no generator in a
generator that takes a value from `send()` (CPython sends the value on to the iterator, which has
no `send()`). A generator the program drops while it is suspended is not closed (see
[deviations](compatibility.md#memory-and-resource-lifetime)).

## Coroutines

`async def`, `await`, `async with`, `async for` and asynchronous comprehensions compile natively
(PEP 492, PEP 530). A coroutine runs on the program's one thread and suspends only where it
awaits; `asyncio` runs coroutines as tasks on that thread, without I/O
([differences](../../lib/compatibility.md#asyncio)). An async generator (PEP 525) compiles where
`async for` iterates the object its call makes, and so does an asynchronous generator expression
(`(x async for x in it)`, or an `await` in a generator expression) where `async for` iterates it.

| Form | Behavior |
|---|---|
| `async def f(...) -> R` | A call makes a coroutine object and runs none of the body. Its type is `Coroutine[None, None, R]`: `R` is the annotation, or what the coroutine's returns return; methods, static and class methods and nested `async def`s compile too |
| `await x` | Runs `x` until it returns; the value is what `x` returns. `x` is a coroutine, or an object whose `__await__` is a generator method: each bare `yield` of that generator suspends every coroutine that awaits it, and its `return` value is the await's |
| `await` of another object | CPython's `TypeError`, as the program runs: `object int can't be used in 'await' expression`; `__await__() returned a coroutine`; `__await__() returned non-iterator of type 'int'` |
| `c.send(None)`, `c.throw(e)`, `c.close()` | Run, throw into or close `c` through each await (PEP 380). `send()` returns `None` while `c` suspends and raises `StopIteration` once it returns; a finished coroutine's `send()` and `throw()` raise `RuntimeError: cannot reuse already awaited coroutine`; a `StopIteration` that leaves a coroutine is `RuntimeError: coroutine raised StopIteration` |
| A coroutine awaited where it is suspended, or resumed while it runs | `RuntimeError: coroutine is being awaited already`; `ValueError: coroutine already executing` |
| `except StopIteration as e: ... e.value ...` | What the coroutine returned, where the `try` statement's body is `N.send(None)` or `N.throw(E)` of one coroutine variable `N` (`E` a builtin exception, or a call of one with literal arguments), `x += k` and `x -= k` of a local number and an int literal, `print()` of literals and of local numbers, bools and strs, `pass` and `while True:` loops of those: nothing else there can raise `StopIteration`. The clause must not bind `e` again |
| `Coroutine[Y, S, R]` | An annotation of a variable, parameter, field or list item (`typing`'s or `collections.abc`'s) with `None` or `Any` as `Y` and `S` |
| `async with A() as a, B() as b:` | Awaits `__aenter__()`, binds its value, then awaits `__aexit__()` as the block ends: with the exception that leaves it (`type, value, tb`), which a true result suppresses, or with `None, None, None` at its end and where it `break`s, `continue`s or `return`s. The managers are objects of the program's classes that define both methods, which CPython looks up before `__aenter__()` runs |
| `async for x in it: ... else: ...` | Calls `it.__aiter__()` once, then awaits its `__anext__()` for each item until that raises `StopAsyncIteration`, which ends the loop as exhaustion does (the `else` block runs); a `StopAsyncIteration` that the body raises goes on. `it` is an object of a class that defines `__aiter__`, which returns one whose class defines `__anext__` |
| `async def g(...)` that yields, in `async for x in g(...)` | An async generator: each step runs `g` to its next `yield` (the item) or its end (exhaustion), suspending the loop's coroutine where `g` awaits, and passing what is thrown into that coroutine (a task's cancellation) into `g`'s await. A `StopAsyncIteration` or `StopIteration` that leaves `g` is `RuntimeError: async generator raised StopAsyncIteration` (or `StopIteration`). Its type comes of `AsyncGenerator[Y, None]`, `AsyncIterator[Y]` or `AsyncIterable[Y]`, or of its first `yield`. Where the loop is left with `g` suspended (`break`, `return`, an exception, a cancellation), `g` is dropped: nothing of `g` runs then, as no `yield` of `g` may be where closing it would run code. CPython closes it later, through the event loop |
| `[e async for x in it if c]`, `{...}`, `{k: v ...}` | Asynchronous comprehensions: `async for` clauses, first or later, mixed with `for` and `if` clauses, and `await` in the element and conditions |
| An object without the protocol | CPython 3.13's message, at compile time where the manager's or iterable's class lacks a method (`'X' object does not support the asynchronous context manager protocol (missed __aexit__ method)`, `'async for' requires an object with __aiter__ method, got list`), and as the program runs where `__aenter__()`, `__aexit__()` or `__anext__()` gives something that is not awaitable (`'async for' received an invalid object from __anext__: int`) |

A coroutine yields `None` to the code that runs it, and is sent `None`: an `__await__` that
yields a value, `send()` of a value other than `None`, `@types.coroutine` generators and the
coroutine's attributes (`cr_await`, `cr_frame`, `__name__`) are compile-time errors, and so are
`await` of an `Any` value and of a union, `e.value` of a `StopIteration` anywhere else, an
asynchronous generator expression anywhere but the `async for` that iterates it (`list()`,
`sum()` and the other consumers of an iterable take none, as CPython raises `TypeError`: an async
generator is no iterable; nor may one be stored first, `g = (await f(x) for x in xs)` before
`[y async for y in g]`, which CPython runs), and an async generator's object anywhere but the `async for` that
iterates it as the call makes it (stored, passed, returned or awaited; its `__anext__()`, `asend()`, `athrow()` and
`aclose()`; `aiter()` and `anext()` of it), a `yield` whose value is read, and a `yield` in a
`try` statement or a `with` or `async with` block of one.
 A coroutine whose return type
cannot hold `None` and that reaches its end, as where an `async with`'s `__aexit__` suppresses
what its block raises, raises `RuntimeError`, as such a function does. A
coroutine that is never awaited writes no `RuntimeWarning`, one that the program drops while it
is suspended is not closed, and the `StopIteration` of one that returns a value other than a
number, a bool or a str shows no value in `str()` and `repr()` (see
[deviations](compatibility.md#memory-and-resource-lifetime)). Tests:
`tests/programs/generators/coro_*.py`, `tests/errors/generators/coro_*.py` and
`tests/deviations/coro_*.py`.

<a id="context-managers"></a>

## Context managers

A `with` statement takes a file (`with open(...) as f:`) or an object of a class of the program
that defines `__enter__` and `__exit__` (PEP 343). `__enter__()` gives the `as` target; an
exception in the block goes to `__exit__(type, value, traceback)`, which suppresses it by
returning a true value, and leaving the block otherwise (its end, `break`, `continue`,
`return`) calls `__exit__(None, None, None)`. Several items nest as CPython nests them, and a
name the block binds may be unbound after a suppressed exception. A class without `__enter__`
or `__exit__` is a compile-time error with CPython's message; a manager that is `None` raises
CPython's `TypeError`.

`__exit__` may be annotated as typeshed annotates it, left unannotated (each of its two calls is
compiled for its arguments), or take `*args`:

| Parameter | Annotation | Value |
|---|---|---|
| The exception's class | `type[BaseException] \| None` | `None`, or the class's [class object](#exception-classes-as-values) |
| The exception | `BaseException \| None` | `None`, or the exception: `str()`, `repr()`, `isinstance()`, `is`, `raise` |
| The traceback | `TracebackType \| None` (`from types import TracebackType`) | `None`, or an object with none of a traceback's attributes |

`type(e)` of an exception is such a class object, and `sys.exception()` the exception being
handled (or `None`). `e.__cause__` is the cause that `raise ... from c` gave, or the
`StopIteration` that PEP 479's `RuntimeError` replaced.

`lib/contextlib` provides `contextmanager` (also as a decorator, `@cm()`), `closing`,
`nullcontext`, `suppress` (as a `with` statement's item, or kept as a value) and
`AbstractContextManager`; `io.StringIO`, `io.BytesIO`, `io.TextIOWrapper` and `_thread`'s locks are context managers too
([library](../../lib/compatibility.md#contextlib)).

## Object protocols

Object operations use the following methods. In supported ordinary hierarchies, instance-method
overrides dispatch on the concrete receiver; the static type still controls which operations
and fields are available. See [single inheritance](typing.md#single-inheritance).

| Operation | Methods |
|---|---|
| Binary operators `+ - * / // % @ & \| ^ << >>` | `__add__` and the corresponding methods |
| `o ** n`, `pow(o, n)` with a builtin `int`, `float` or `bool` exponent or an object exponent | `__pow__` |
| `n ** o`, `pow(n, o)` with a builtin number base | `__rpow__` |
| `o **= n` with a builtin numeric exponent | `__ipow__`, otherwise `__pow__` |
| In-place operators | `__iadd__` and counterparts, otherwise the binary method |
| Unary `-`, `+`, `~` | `__neg__`, `__pos__`, `__invert__` |
| `abs(o)`, `divmod(o, x)`, `divmod(x, o)` for a builtin number `x` | `__abs__`, `__divmod__`, `__rdivmod__` |
| `int(o)`, `float(o)` | `__int__` or `__float__`, otherwise `__index__`, of the object's own class: a derived class's method is chosen through a base-typed reference, and a class with neither raises `TypeError`; the method's result type is checked when the call is compiled |
| `round(o)`, `round(o, n)` | `__round__`, which may be a template: each call types its result |
| `math.floor(o)`, `math.ceil(o)`, `math.trunc(o)` | `__floor__`, `__ceil__`, `__trunc__` |
| A `math` function's float argument, as in `math.sqrt(o)` or `math.isfinite(Decimal("1.5"))` | `__float__`, otherwise `__index__` as a float, of the object's own class, as `float(o)`; a class with neither raises CPython's `TypeError` (`must be real number, not X`) |
| A builtin number on the left, as in `2 * o` | `__radd__` and the other reflected arithmetic and bitwise methods |
| Equality and ordering | `__eq__`, `__ne__` and rich comparisons; `x == o` asks `o.__eq__(x)` where `x` is a value of a builtin type or an object whose class has no such method, as described below |
| `sum(objects)`, `sum(objects, start)` | `__add__`, and `__radd__` for the first addition to a number; see [sums of objects](#sums-of-objects) |
| Truth and length | `__bool__`, `__len__` |
| An index: `xs[o]`, a slice bound, `seq * o`, `range(o)`, `enumerate(xs, o)`, an integer argument of a list, tuple or str method (`xs.pop(o)`, `s.find(sub, o)`), `hex(o)`, `oct(o)`, `bin(o)`, `%x`, `%o`, `%c` | `__index__`, which must return an `int`; `%d` asks `__int__` first, and `%e`, `%f`, `%g` ask `__float__` first |
| Representation | `__str__`, `__repr__`, `__format__` |
| Call, indexing, assignment, deletion | `__call__`, `__getitem__`, `__setitem__`, `__delitem__` |
| Membership and iteration | `__contains__`, or supported `__iter__` |
| `reversed()` | Supported `__reversed__` |
| `o.name` of an attribute that ordinary lookup does not find | `__getattr__` ([attribute fallback](#attribute-fallback)) |

Rich comparisons use reflection, such as trying `b.__gt__(a)` for `a < b`.
Reflected arithmetic methods run only for a builtin `int`, `float` or `bool` on the left, whose
own method declines an object: `2 * o` calls `o.__rmul__(2)`, with both operands evaluated first.
Between two objects they remain unsupported, as does an augmented
assignment that would rebind a number to an object (`n *= o`); a variable annotated with both
types (`n: int | Money`) takes the method's result. `o ** p` of two objects calls
`o.__pow__(p)`, unless `p` may be of a subclass with its own `__rpow__`, which CPython asks
first; `o **= p` is `o = o ** p` where no class `o` may be of defines `__ipow__`. Power
dispatch with an optional numeric exponent, an object exponent of `__ipow__`, or the
three-argument `pow(o, n, modulus)` is unsupported. A power method may declare an optional
modulus parameter; two-argument power leaves it at its default.

`==` and `!=` between an object of a class of the program and an object of another class or a
value of a builtin type run in CPython's order: the left operand's method, else the right
operand's reflected one (`__ne__`, or `__eq__` negated, for `!=`), else identity. An object
that no method compares equals nothing but itself, so `Plain() == [1]` and `Plain() == Other()`
are `False` ([tests](../../tests/programs/classes/eq_object_reflected.py),
[builtin values](../../tests/programs/classes/eq_object_value.py)). The `__eq__` that
`@dataclass` writes declines an object of another class and a builtin value, as CPython's does
([test](../../tests/programs/classes/eq_object_records.py)). A method annotated to take only
its own class (`__eq__(self, other: "Money")`) rejects a comparison that would pass it another
class's object, which CPython would call it with: annotate `other: object` and test it with
`isinstance()`. An object of a library class, which stands for a type of CPython's with an
equality of its own, and an exception's object stay rejected beside an object that has no
method for them.

A comparison method (`__eq__`, `__ne__`, `__lt__`, `__le__`, `__gt__`, `__ge__`) may
`return NotImplemented`. The comparison then calls the other operand's reflected method, and
after both decline, `==` and `!=` compare identity and an ordering raises `TypeError`, as in
CPython ([test](../../tests/programs/classes/cmp_notimplemented_hierarchy.py)). `NotImplemented`
is not a value otherwise: an arithmetic method cannot return it, and neither can a `return`
inside a `try` statement with a `finally` block or a `with` statement. Only a comparison reads
it, so a call that takes the method's result as it is (`a.__eq__(b)`,
`super().__eq__(other)`) is rejected where the method may return it for those operands. Such
a call compiles where the method's `isinstance()` test of its operand is decided at compile
time: for a new object, and for an operand the calling comparison method has passed on unchanged.
Power methods require a positional `self`; following arguments may use `*args`.
For `**=`, a base-typed receiver whose subclass introduces an `__ipow__` that the base
lacks must be narrowed to the concrete receiver type; otherwise compilation rejects the
operation rather than skipping the subclass method.
Objects in containers compare, sort and print through their methods.
Lists and tuples test items with equality before ordering them, then compare length if all
common items are equal. Sorting and `min()` use `<`; `max()` uses `>`.

Object calls accept the keyword and default arguments of `__call__`.
For `o[k] += value`, both indexing and assignment methods are used.
Membership uses `__contains__`, taking its result's truth; without it, membership searches
the supported iterator.

An `__iter__` returns an iterator object: its own object or another class's object with a
`__next__` method, whose return type gives the items, or a generator, as `itertools.chain(...)`
or a generator expression makes one; a loop over the object does not own such a generator, which
something else may hold, and so does not close it where it stops early
([test](../../tests/programs/classes/iter_returns_generator.py),
[deviation](../../tests/deviations/iter_returns_generator_close.py)). Its return annotation may be
omitted (the returns decide it), name the class (`-> "C"`, `-> Self`) or be `Iterator[T]`. Loops,
comprehensions, unpacking, `x in o`, `math.dist()` and the consumers above call `__next__`
until it raises `StopIteration` or a subclass, also from a nested `next()`; any other
exception propagates.
`__iter__` runs once before the loop, and `__next__` once per item. A comprehension also calls
the iterator's own `__iter__`, as CPython 3.13 does. `any()`, `all()`, `sum()`, `min()`,
`max()` and `in` take items as they come; `list()`, `tuple()`, `sorted()`, `str.join()` and
`set()` take them all first. `list()`, `tuple()`, `sorted()`, `list.extend()`, `bytes()` and a
list or tuple display's `*x` call the iterable's `__len__`, if present, as a length hint, also
that of an object a protocol value holds
([test](../../tests/programs/classes/obj_len_hint_protocol.py),
[displays](../../tests/programs/classes/obj_len_hint_star.py)); a slice assignment, a starred
assignment target and `bytearray()` do not, as in CPython.
These consumers ignore `TypeError` (including subclasses) from that optional hint, but
preserve other exceptions and a negative length's `ValueError`. Direct `len()` calls and
exceptions from iteration still propagate normally.

An `__iter__` annotated `-> Iterator[T]` or `-> Iterable[T]` whose returns are all `iter(xs)`
of a list, tuple, string or object with such an `__iter__` keeps a faster form: a loop
steps through that list directly. A supported `__reversed__` has that form, or returns
`reversed(xs)`, whose items it copies when it returns; every consumer of `reversed(o)` steps
through the iterator it returns. Direct calls to these optimized iterator methods are
unsupported. Generator implementations follow the [generator rules](#generators).

A missing protocol method produces a compilation error using CPython's message.
An object that is `None` when the operation executes raises the corresponding runtime error.

### Sums of objects

`sum()` adds a class's objects as CPython does: `start + first`, then `sum + item` for each
next item, in order, each item taken from the iterable just before its addition. With no
start the first addition is `0 + first`, the item's `__radd__(0)`; no operand is dropped or
swapped, so a method that records its operands sees CPython's. `sum(items, start=s)` is
`sum(items, s)`, for numbers too.

The first addition gives the sum's type, which each later addition must keep. `sum()` of no
items is the start itself: with an object start (`sum(prices, Decimal(0))`) the result has
that one type, and without a start it is the `int` 0, so `sum(prices)` is an
[`int | Decimal`](typing.md#objects-beside-scalars), which prints, formats, compares and
adds as it is and is narrowed with `isinstance()` where a `Decimal` is needed. A class with
no `__radd__` needs a start. The items may be a list, tuple, set, dict, generator or
iterator object, and a start may be an object for a sum of numbers.

Floats beside objects in the items (`list[float | Money]`) are rejected unless the start is an
object: CPython adds floats with a compensated sum until the first object
(`sum([1e16, 1.0, -1e16], 0.0)` is `1.0`), which additions one by one would not reproduce
([error test](../../tests/errors/containers/sum_objects_float_items.py)).

<a id="attribute-fallback"></a>

### Attribute fallback: `__getattr__`

CPython calls a class's `__getattr__(self, name)` for an attribute that ordinary lookup does
not find. Pystachy knows every field, method, property and class attribute of a class, so
`o.name` of a name the class and its bases lack compiles to a direct call with that name as a
constant, typed by the method's return annotation
([test](../../tests/programs/reflection/getattr_hook.py)). The read's value can be used as any
other: in arithmetic, called (the method runs before the call's arguments are evaluated), in an
f-string, or inside the class's own methods as `self.name`. A defined attribute never reaches
the method, and an `AttributeError` it raises is the read's. A class object (`type[C]`,
`type(o)`, `o.__class__`) reads its class's attributes, which no `__getattr__` answers, and
makes objects that read as `C()`'s
([test](../../tests/programs/reflection/getattr_hook_class_values.py)).

```python
class Conf:
    def __init__(self) -> None:
        self.data = {"port": 80}

    def __getattr__(self, name: str) -> int:
        return self.data[name]

print(Conf().port)  # 80
```

The method is also called where ordinary lookup fails for a name the class has, as in CPython
([test](../../tests/programs/reflection/getattr_hook_unbound.py)):

| Lookup | Behavior |
|---|---|
| A field that `__init__` may leave unassigned, or that the class body only annotates | Its "is assigned" flag is tested; an unassigned field calls `__getattr__`. The value must be one of the field's type, so a return type that the field does not take is a compile-time error. Such a read is a call, as a property's is: a test of it narrows no later read of it, and it ends what tests of other attributes narrowed ([test](../../tests/programs/reflection/getattr_hook_narrowing.py)). |
| A property whose getter raises `AttributeError` | The getter runs in a `try` block of its own, and its `AttributeError` calls `__getattr__`. The read has the common type of both return types; where they differ it is their union, which `isinstance()` narrows. |
| `getattr(o, "name", default)`, `hasattr(o, "name")` | The lookup above; an `AttributeError` from `__getattr__` gives the default or `False`, and any other exception propagates. |
| `hasattr(o, name)` and the text of `getattr(o, name[, default])` with a [run-time name](#names-only-the-run-time-knows) | The class's name table first, then `__getattr__(name)` ([test](../../tests/programs/reflection/getattr_hook_lookup.py)). |

In a [single-inheritance hierarchy](typing.md#single-inheritance) a class inherits or overrides
the method, and the object's class selects it as for any method
([test](../../tests/programs/reflection/getattr_hook_inherit.py)). Through a base-typed value,
a name that only a derived class defines is that class's attribute for its objects and the
method's value for the others. A derived `__init__` that does not call its base's leaves the
base's fields unassigned, and reading one calls the method, as above
([test](../../tests/programs/reflection/getattr_hook_skip_init.py)). Where the method's value
is not of the field's type, a read is a compile-time error if an object of the value's class,
or of a class derived from it, may lack the field when it is read; a field that every such
`__init__` assigns, also through `super().__init__()`, is read as in a class without the
method.

The method must be a `def` with annotated `name` and return types, in an ordinary class or a
dataclass ([test](../../tests/programs/reflection/getattr_hook_classes.py)). These remain
compile-time errors:

- `__getattr__` in an exception class, a `NamedTuple`, an enum, a generic class, a class
  template or a class with a secondary base; one bound as a class attribute, decorated, or
  with other parameters.
- `__getattribute__`, `__setattr__`, `__delattr__`, and a module's `__getattr__` (PEP 562),
  which is compiled as a function that no lookup calls.
- Where only a derived class defines `__getattr__`, a base-typed read of a property, or of a
  field that an object of that class may lack; define the method in the base or narrow the
  value with `isinstance()`.
- An object of such a class as a [dynamic `Any`](../dynamic-any.md) value, in a class pattern,
  or passed to `copy.copy()` or `copy.deepcopy()`, which ask CPython's object for
  `__setstate__` and `__deepcopy__`.
- Assigning or deleting an attribute that the class does not declare, as for any class. A
  method that caches its result in an attribute needs the field declared in the class body
  (`rows: list[int]`): the field then reaches the method until it is assigned.

<a id="reflection"></a>

## Reflection

Reflection works on values whose possible classes the compiler knows: one class, an ordinary
hierarchy (the object's class tag selects its class), or a reference union (its member tag,
then the class tag). The program's own classes and dataclasses are supported, and so are the
builtin types where noted; exception objects, NamedTuples and file objects are not.
An identifier `__x` written inside class `C` uses the spelling `_C__x`, including in its
methods. Reflection strings remain literal, so `getattr(c, "_C__x")` names
that attribute and `getattr(c, "__x")` does not. What Pystachy cannot
match is a compile-time error that names the missing feature: a value whose type only the run
time knows (#487) or names that need per-object storage (#489). Opted-in modules
also support [class values and type-keyed registries](../dynamic-any.md#class-values-and-type-keyed-registries).
The compiler's side is described in [internals](../internals.md#reflection).

### Types and their names

`type(x).__name__`, `__qualname__` and `__module__`, and `x.__class__.__name__` (also
`self.__class__.__name__` in a method), give CPython's names: the class's own name, `int`,
`str`, `bytes`, `list`, `NoneType`, ... for builtin values, and `builtins` as their module. Inside an
expression, `type(a) is C`, `type(a) == type(b)`, their negations and `x.__class__ is C` compare
the exact classes (`type(True) is bool`, `type(True) is int` is false). `str()` and `repr()` of a
reference union print each object as its own class prints it. `type(x)` of an object of the
program's classes is a [value](#classes-as-values), as [exception classes](#exception-classes-as-values)
are, and so is `type(x)` of any other value: its builtin class's class object. Calls of a
builtin class held as a value and bounded reconstruction through boxed instance adapters need
the [dynamic-Any prototype](../dynamic-any.md#class-values-and-type-keyed-registries).

### Classes as values

A class of the program is a value: `k = Button`, a default (`kind=Widget`), an argument, a field,
an item of a list, tuple or set, a dict's key or value (`{Leaf: 1}`). `type[C]`, with `| None`,
annotates it: the class object of `C` or of a class deriving from `C`. Class objects of
different classes in a conditional expression or a display have the type of the nearest base
class those classes share, or `type[object]` where they share none. `type(x)` and `x.__class__` of an object are its class's class
object, so `type(self)(...)` makes an object of the object's own class; `cls` in a class method
is the class it was called on. Each class has one class object: `is`, `==` and `hash()` compare
and hash it by identity ([test](../../tests/programs/classes/class_values.py)).

- `str()`, `repr()` and formatting give CPython's text (`<class '__main__.Leaf'>`); `__name__`,
  `__qualname__` and `__module__` are its names, also through the class's name
  (`Leaf.__module__`). Ordering raises CPython's `TypeError`; `callable(k)` and
  `isinstance(k, type)` are true.
- A call makes an object of the class the value is, with that class's constructor
  ([test](../../tests/programs/classes/class_value_calls.py)). The class object is evaluated
  first, then each argument once. A value that is `None`, or an abstract class's class object,
  raises CPython's `TypeError`. Every class the value may be (`C` and the classes deriving from
  it) must take the call's arguments: another signature is a compile error.
- `k.attr` reads a class attribute, a name the class body binds, of the class `k` is, and
  `k.m(args)` calls that class's class method or static method, as `type(x).attr` and
  `x.__class__.m()` do through an object's class; a class method's `cls` is that class
  ([test](../../tests/programs/classes/class_value_attrs.py)). The calls through each class
  `k` may be share one result type.
- `type[object]`, also written `type`, is the class object of any ordinary class of the
  program: a registry of unrelated classes, a dict keyed by `type(node)`, and `type(x)` of an
  object of a union of classes. It is compared, hashed, named and printed as any class object,
  and `isinstance(x, k)` and `issubclass(k, C)` test it
  ([test](../../tests/programs/classes/class_value_any.py)). `k.attr` and `k.m(args)` read
  the class attribute, or call the class method or static method, of the class it is, where
  the classes that have the name agree on one type; the class object of a class without it
  raises CPython's `AttributeError`, before a call's arguments are evaluated
  ([test](../../tests/programs/classes/class_value_any_attrs.py)). A name that a builtin class
  has itself (`from_bytes`, `join`, `mro`) is a compile error there, as the value may be that
  class's class object. Its class is not known where
  the program is compiled, so a call of it is a compile error: hold a `type[C]` of a base class
  for that. Exception classes and enum classes are no such values.
- A builtin class is such a value too: `int`, `str`, `list` and the others, `type(x)` of a
  value that is no object of the program, and `type(None)`
  ([test](../../tests/programs/classes/class_value_builtin.py)). A location typed `type` takes
  one, and a list, dict, set or conditional expression of several builtin classes, or of one
  beside a class object, holds them as `type[object]`; one as a dict key or a set element is
  its class object. A builtin class named alone stays the function a call of it compiles
  (`f = int; f("3")`), which prints, compares and hashes as its class object.
- `isinstance(x, k)` and `issubclass(k, b)` take a class object `k`; `b` is a class object,
  names a class, or is a tuple of them ([test](../../tests/programs/classes/class_value_tests.py)).
  A builtin class named as `k` (`issubclass(bool, int)`) derives from itself and `object`,
  `bool` from `int` too, and from no class of the program or exception class
  ([test](../../tests/programs/classes/builtin_class_issubclass.py)). A value of another type is an instance of no class of the program. Where `k` is any class's
  (`type[object]`), a value is an instance of its builtin class's class object, a `bool` of
  `int`'s too, `None` of `NoneType`'s and every value of `object`'s
  ([test](../../tests/programs/classes/class_value_builtin_isinstance.py)).
- For an object of an ordinary class, `isinstance(x, (k, B))` accepts a flat tuple
  of class objects that includes a local or parameter `k` of type `type[C]`.
  A name that shadows a class tests the local value and does not narrow `x` to
  the global class ([test](../../tests/programs/classes/isinstance_shadowed_tuple.py)).
  All entries are evaluated in order before the test. An optional entry holding
  `None` raises `TypeError` only if no earlier entry matches
  ([test](../../tests/programs/classes/isinstance_class_tuple_order.py)).
- `type(x)` of an `x` that is `None` is `NoneType`'s class object, `type(None)`: a call of it
  without arguments returns `None`, and one with arguments raises CPython's `TypeError`
  ([test](../../tests/programs/classes/class_value_type_of.py)).
- A class is unbound until its class statement runs: reading it as a value before raises
  `NameError` ([test](../../tests/programs/classes/class_value_unbound.py)). A name assigned
  another module's class that a function rebinds, or reads before the assignment, is a variable
  holding the class object ([test](../../tests/programs/imports/import_attr_class_alias_fnbefore.py)).

The [rejected forms](compatibility.md#reflection) include class objects of unrelated classes in
one variable, instance methods called through a class object and calls of a builtin class held as a value. In a module
that opts in to dynamic `Any`, a class object stored as `Any` is that prototype's
[class value](../dynamic-any.md#class-values-and-type-keyed-registries).

### Attribute names the compiler knows

`getattr(o, "name")`, `setattr(o, "name", value)` and `hasattr(o, "name")` with a literal name
read, assign and test the attribute as `o.name` would; `setattr()` evaluates `o` and the value
first, as CPython evaluates its arguments, and then assigns through a property's setter, checks
`__slots__` and raises `FrozenInstanceError` as an assignment does. `getattr(o, "name", default)`
evaluates the default first, then gives the attribute where the object's exact class has it
(a field that `__init__` may leave unassigned: where its flag says it is set) and the default
where it has not; a property's getter that raises `AttributeError` gives the default, as
CPython catches it. `hasattr()` of a property runs its getter likewise, and `hasattr()` of a value
that may be an object of one of several classes (a union of classes) answers for its class. On a
hierarchy's base,
`getattr(o, "name")` of an attribute only a subclass has reads it where the object has it and
raises CPython's `AttributeError` elsewhere. Where the object's class defines `__getattr__`,
each of these lookups calls it as CPython does ([attribute fallback](#attribute-fallback)).
`hasattr()` of a text file (also `sys.stdout`) answers as CPython's `TextIOWrapper` for the
attributes Pystachy's file has (`name`, `mode`, `closed`, its methods, iteration and `with`) and
for names CPython's lacks; one CPython's has that Pystachy's lacks, such as `encoding`, is a
compile-time error ([test](../../tests/programs/io/file_hasattr.py)).

A `for` loop, or a list comprehension, over a constant set of names unrolls where its body uses
the name with `getattr`, `setattr`, `hasattr` or `operator.attrgetter`/`methodcaller`: a tuple
or list display of `str` literals, a variable bound once to one and only iterated (a local, or a
variable of the main program), `dir(x)` and `sorted(dir(x))`, `dataclasses.fields(X)` (whose
items' `.name` is the field's name) and `vars(x).items()`. The body is compiled once per name
with the name read as that literal; the loop variable is still assigned, and `continue`, `break`
and an `else` block keep their meaning. Tests of the literal (`name.startswith("test_")`,
`name == "x"`, `name in ("a", "b")`) are decided in each copy. A function's parameter is not a
variable bound once (a loop may iterate its argument before the function binds it again). Over
`dir(x)` and `vars(x)`, one run of copies is compiled per exact class `x` may have, with a
variable `x` narrowed to that class; `dir(x)`'s list is made as the loop starts, a field
`__init__` may leave unassigned in it where it is set then. One loop, and the loops nested in
it, compile at most 256 copies of a body.

### `vars()`, `__dict__` and `dir()`

`vars(x)` and `x.__dict__` are supported where they are consumed at once: printed (`print()`,
`str()`, `repr()`, f-strings), iterated (`for k, v in vars(x).items()`, `.keys()`,
`.values()`), formatted (`"%(name)s" % vars(x)` and `"...".format_map(vars(x))` of a constant
format) or copied (`dict(vars(x))`, `vars(x).copy()`). Its keys are the attributes the object
holds in CPython's order: the order its `__init__` (a dataclass's: its fields) first assigns
them, with a field `__init__` may leave unassigned only where it is set; a class attribute is not
in it. Iteration reads each attribute as its turn comes, as CPython's iterator over the live
`__dict__` does: where the body assigns a field that was unassigned as the loop began, the next
step raises `RuntimeError: dictionary changed size during iteration`. Its values (where the loop
binds them, and in a copy) have the join of the fields' types; a loop over the names alone takes
fields of any types. A `__dict__` kept as a value, an order that depends on the run (two
attributes first assigned in one branch, or a field `__init__` may leave unassigned that other
code may assign, which CPython then inserts last, unless it is last anyway), an attribute
`__post_init__` adds, a class with `__slots__` (CPython raises) and a class attribute that the
program may also assign through an object are rejected. `hasattr(x, "__dict__")` and `"__weakref__"` are false for a class whose
names `__slots__` closes.

`dir(x)` makes a new sorted list of the names CPython lists for the object: its fields and
slots, the methods, properties and class attributes of its class and bases, the attributes
every object has, and those a class body or `@dataclass` adds (`__module__`, `__dict__`,
`__weakref__`, `__firstlineno__`, `__static_attributes__`, `__annotations__` where a class body
annotates a name, `__dataclass_fields__`, a generic class's `__orig_bases__`, `__parameters__`,
`__class_getitem__` and, with PEP 695's syntax, `__type_params__`, ...). A slot is listed whether
or not it is assigned (its descriptor is the class's). It also takes `int`, `float`, `bool`, `str`,
`bytes`, containers and `None`.

### `dataclasses`

`dataclasses.fields(X)` (of a class or an object) is supported as the iterable of a `for` loop or
list comprehension that reads each field's `.name`. `asdict()` and `astuple()` are made for the
class: they copy recursively into nested dataclasses (also of a hierarchy, by the object's
class), lists, dicts and tuples, as CPython's `_asdict_inner` does, and keep `None`, numbers,
strings and `bytes` (immutable: `copy.deepcopy()` returns them themselves);
`asdict()`'s values of different types join in a union, so a dataclass holding two tuple
types, or objects and scalars, is rejected; one tuple type beside scalars, lists and
dictionaries is a [member of that union](typing.md#operations-on-closed-unions). `is_dataclass()` is decided by the static
type. `dict_factory=` and `tuple_factory=` are not supported.

`string.Formatter().format()` of a constant template whose fields read attributes (`"{0.x}"`)
formats as `str.format()` does, which the base `Formatter`'s methods do; a loop over a constant
list of templates unrolls.

### Names only the run time knows

A `str` name computed at run time (read from input, taken from a list) is supported where its
consumer needs no value of the attribute, for objects whose possible classes are known:

- `hasattr(o, name)`: true for the names `dir()` lists, but for a field `__init__` may leave
  unassigned (its flag), a slot no code assigns (false) and a property (its getter runs;
  `AttributeError` means false).
- the text of `getattr(o, name)` and `getattr(o, name, default)` in `print()`, `str()`, `repr()`
  and f-string fields without a format spec: a field's or property's value, a bound method
  (`<bound method C.m of ...>`, with the object's `repr()`), the attributes of the object and its
  type (`__class__`, `__module__`, `__doc__` as CPython 3.13 cleans a docstring, `__dict__`,
  `__firstlineno__`, `__static_attributes__`: the sorted names its functions store as `self.x`,
  method wrappers), the default for a name the object does not have, and CPython's
  `AttributeError` otherwise. The lookup runs where the argument is evaluated, and the text is
  made where `print()` converts it, as CPython does. Dataclasses, generic classes, classes with
  annotated class attributes and builtin values are rejected (their `__annotations__`,
  `__dataclass_fields__`, `__orig_bases__` and methods are not printed).
- `setattr(o, name, value)` on objects whose class closes its names with `__slots__`: a slot
  field stores the value, which must fit every slot field (a run-time check would raise where
  CPython does not), a property calls its setter, a method's or other attribute's name raises
  `AttributeError: 'P' object attribute 'm' is read-only`, `__class__` raises CPython's
  `TypeError`, and a name the class does not have raises `AttributeError: 'P' object has no
  attribute 'z' and no __dict__ for setting new attributes`.

Each name is found by a binary search of the sorted name table in the class's reflection
record, and the site then switches on its index. A name the table lacks, an unassigned field
and a getter's `AttributeError` call the class's `__getattr__` where it defines one
([attribute fallback](#attribute-fallback)). Any other use of a run-time name (its value
kept or passed on, `setattr()` that may add an attribute, `delattr()`), and
`dataclasses.replace(obj, **changes)` of a `dict[str, T]`, is a compile-time error.

## Exceptions

### Builtin exceptions

`try` supports `except`, `else` and `finally` in CPython's combinations, except
`except*`. Handlers can name a builtin or user exception class, a tuple of classes, or use
a bare `except:`, with or without `as name`.

Handlers follow CPython 3.13's hierarchy: `LookupError` catches `KeyError`, whereas
`Exception` does not catch `SystemExit`. `IOError` is an alias for `OSError`.
Handlers catch runtime failures, explicitly raised exceptions, failures from another
function or module, and failures in callbacks such as a sort comparison.

An exception class is looked up when the handler is reached or before the exception is
constructed. If its class statement has not executed, lookup raises `NameError`.
The `as` binding is cleared on every exit from its handler and can have another type before
or after that handler.

Calling a builtin exception class produces an exception value. Values can be stored,
printed, converted to `str` / `repr`, formatted, raised, compared by identity, and tested
with `isinstance()` or `type(e).__name__`; `isinstance()` takes exception classes in nested
tuples, and other types beside them, as CPython searches them
([test](../../tests/programs/exceptions/isinstance_exception_nested.py)). An annotation such
as `Exception` names the builtin exception value type; it does not accept arbitrary user
exception objects.
`BaseException | None` (any exception class with `| None`) is an exception that may be
`None`, which `raise` raises as CPython does (`TypeError` for `None`), and
`type[BaseException]` an exception class's class object ([exception classes as
values](#exception-classes-as-values)).

`OSError(errno, strerror[, filename])` selects the subclass associated with the errno.
`UnicodeDecodeError(encoding, object, start, end, reason)` (of a bytes object) and
`UnicodeEncodeError(...)` (of a str, whose characters `start` and `end` count) take CPython's
five arguments and give its message, which names the byte or character at `start` or the range
to `end`. `ImportError`, `AttributeError` and `NameError` accept their supported keyword
arguments. Other exception attributes are unsupported; `__cause__` is supported.

`e.args` is CPython's: the constructor's positional arguments (`BaseException.__new__`,
also for a user class whose `__init__` does not call `super().__init__()`), then what
`super().__init__(...)` passes; `()` for `raise E`; an `OSError`'s first two of three
arguments where the filename is not `None`. An exception the runtime raises has its message
as its one argument, a `KeyError` its key, an `OSError` its `(errno, strerror)`, a
`UnicodeEncodeError` its five arguments and a `SystemExit` its code. Re-raising, chaining and
storing keep them. The value is a `tuple[object, ...]` of
[object values](typing.md#object-storage) (`Any` values in a module that opts in to dynamic
`Any`). A program that reads `.args` of an exception keeps every exception's arguments that
way; one that never reads them compiles as if `args` did not exist. In such a program an
argument that cannot be an object value (a typed `dict`, a `bytes`) is a compile error. Args
that hold a value no object value holds raise `NotImplementedError` where they are read: a
`UnicodeDecodeError`'s `bytes`
([deviation](../../tests/deviations/exc_args_decode_error.py)), the key of a `KeyError` the
runtime raises for an object of the program's classes or a `bytes` key, and the args of
lib's exceptions that differ from CPython's
([deviation](../../tests/deviations/exc_args_unknown.py)). A name that can only hold such an
exception (`except UnicodeDecodeError as e`) has its `args` read rejected at compile time.

### Control flow

`finally` runs on normal completion, exceptions, `return`, `break` and `continue`.
A return value is computed before `finally`; a return, break or continue in `finally`
discards the exception in flight.

Bare `raise` re-raises the currently handled exception, with the prior handler restored
when an inner handler exits; `sys.exception()` returns it. `raise ... from ...` evaluates and
validates its cause, which `e.__cause__` reads, but the abbreviated error output does not show
exception chaining. A cause that is not an exception raises `TypeError`.

An exception leaving a file context closes the file. If closing fails, its `OSError`
replaces the exception being handled. A failed Python-module import leaves its imported
names unbound and is retried on a later import; see [module initialization](modules.md).

Actual memory exhaustion, native stack exhaustion outside the recursion checks (recursion
that the stack cannot hold raises `RecursionError` first) and Ctrl-C bypass ordinary handlers
and cleanup. Uncaught exceptions have abbreviated output. These are documented in
[errors and control flow](compatibility.md#errors-and-control-flow).

### User exception classes

A user exception class can derive from one supported builtin exception or another
exception class in the program. It can also derive directly from two independent builtin
exceptions with ordinary `Exception` behavior, as in `class BadMonth(ValueError, IndexError)`.
Catching either base or one of its ancestors (such as `LookupError`) catches the exception
and its subclasses. The supported pairs use two of `ArithmeticError`, `FloatingPointError`,
`OverflowError`, `ZeroDivisionError`, `AssertionError`, `BufferError`, `EOFError`,
`LookupError`, `IndexError`, `ReferenceError`, `RuntimeError`, `NotImplementedError`,
`RecursionError`, `TypeError` and `ValueError`; neither may derive from the other.
Pairs involving e.g. `OSError` (additional fields) or `KeyError` (special string
conversion) are not supported. One or both bases may be exception classes of the program, as
in `class DivisionByZero(DecimalException, ZeroDivisionError)` and
`class Overflow(Inexact, Rounded)`: the first base gives the object its fields, methods and
text, and the second, which must define none of its own (below an ancestor the first base
shares), adds only what catches the exception and what `isinstance()` and `issubclass()`
report. Exception classes support fields, constructors, class-body defaults,
methods, docstrings and custom `__str__` / `__repr__`.

A subclass inherits fields and methods and can override `__init__`, `__str__` and
`__repr__`. String conversion, comparisons and uncaught error output use the object's actual
class: `x == y` of `E`-typed values runs `__eq__` of a subclass that defines it. Where that
method is annotated to take only its subclass (`__eq__(self, other: "F")`), CPython would call
it with an `E`, so the comparison, and `in`, `count()`, `index()`, `==` and sorting of
containers of `E` (or of dataclass or NamedTuple objects with an `E` field), are rejected at
compile time, as for ordinary classes. Printing such a container compiles and works.
`super().__init__`, `super().__str__`, `super().__repr__`, explicit base calls and
`super(E, self)` are supported within the documented restrictions.

Positional constructor arguments are retained for default string and repr output.
`super().__init__(...)` resets them. Without a constructor in the user class or a user
base, positional arguments are forwarded to the builtin base. An `OSError` or `SystemExit`
subclass with its own constructor keeps no builtin args (and `SystemExit` code is `None`)
until `super().__init__` is called.

An `except E as e` binding uses the nearest common user exception base of the handler's
classes, otherwise the builtin exception type. An uncaught user exception prints
`module.E: message` (`E` in the main program) and exits with status 1; a `SystemExit`
subclass exits using its code. Exception values keep identity when raised.

`E.__module__ = name` gives the class another module's name, as a package does for the
exceptions of its submodules ("Pretend this exception was created here", as `tomllib` does): from
then on `E.__module__`, `type(e).__module__`, `repr(E)` and an uncaught exception's line show it
(`E` alone for `"__main__"`), while what was read before and the subclasses keep their own. The
name must be a `str`, and `"builtins"` raises `NotImplementedError`
([test](../../tests/programs/exceptions/exc_class_module_assign.py)). An ordinary class's
`__module__` is not assigned this way.

Additional inheritance, constructor and attribute restrictions are in
[exception restrictions](compatibility.md#exceptions-and-exception-classes).

<a id="exception-classes-as-values"></a>

### Exception classes as values

An exception class, builtin or of the program, is a value: `k = KeyError`, a default
(`category=UserWarning`), an argument, a field, an item of a list, tuple or set, a dict's key
or value (`{KeyError: 1}`, `(text, category, lineno)`). `type[E]`, with `| None`, annotates it.
Each class has one class object, so `is`, `==` and `hash()` compare and hash it by identity
(`IOError is OSError`). `type(e)` of an exception, and the class an `__exit__` takes, are its
class's class object. `type(e)` of an exception that is `None` is `NoneType`'s, which is
`type(None)`; raising it raises CPython's `TypeError`, and calling it raises `TypeError` too
([deviation](compatibility.md#exceptions-and-exception-classes)).

- `str()`, `repr()` and formatting give CPython's text (`<class 'KeyError'>`,
  `<class '__main__.E'>`); `__name__`, `__qualname__` and `__module__` are its names (`builtins`,
  `io`, or the module of a class of the program). Ordering raises CPython's `TypeError`.
- `issubclass(c, b)` and `isinstance(x, b)` take as `b` a class object (also one that an
  expression gives: `type(e)`, `kinds[0]`, a call, a conditional expression), a tuple of them
  (nested ones too) or classes named. `issubclass(c, b)` also takes builtin, ordinary and enum
  classes named in `b`, alone or beside exception classes: `c` derives from `object` and from
  none of the others ([test](../../tests/programs/exceptions/exception_class_issubclass.py)).
  A tuple's classes are tested in turn, as CPython tests them: the first that matches
  stops, and a `None` reached raises `TypeError`. `isinstance(c, type)` is true, and
  `isinstance(x, b)` of a value that is no exception (a `str`, a class object) is false, but
  `None` is an instance of `NoneType`'s class object, which derives from no exception class
  (`BaseException` included). `type(c).__name__` is `type`.
- A class object is callable (`callable(c)` is true). A call of it makes an object of its class
  from none or one positional argument, as CPython's call does (a `KeyError`'s `str()` is its
  argument's `repr()`, a `SystemExit`'s status its `int`); `raise c` raises `c()`, as
  `raise X from c` takes `c()` as the cause (none where `c` is `None`, as `from None`). A class
  of the program runs its `__init__`, which raises CPython's `TypeError` where it takes another
  number of arguments; one that takes another type than the argument's raises `TypeError`
  instead ([deviation](compatibility.md#exceptions-and-exception-classes)).
- `contextlib.suppress()` given class objects (`suppress(type(e))`), or kept as a value, tests
  its classes as CPython's does.

An `except` clause names its classes, or takes class objects from a
variable such as `StatisticsError = statistics.StatisticsError`, a parameter, a field, a call
or a flat tuple of them with classes named ([test](../../tests/programs/exceptions/except_class_values.py)).
As in CPython, the clause's expression is evaluated only when an exception gets to that clause,
then every class is checked to derive from `BaseException` before matching begins. A `NoneType`
class object from `type(e)` where `e` is `None` raises `TypeError`, even after a class that would
match ([test](../../tests/programs/exceptions/except_class_value_validation.py)). Nested tuples
are rejected; `isinstance()` still accepts them. A class object that may be `None` is rejected, since CPython
raises `TypeError` where it tests `None` ([error test](../../tests/errors/exceptions/except_class_value_optional.py)).

## Syntax errors

Source checks apply to the whole file, including unused templates, imported definitions and
branches dropped at compile time. Pystachy checks tokenization, grammar, name binding and
statement placement, aiming to match CPython's error location and message.

Checks include bracket and indentation limits, unterminated literals, invalid targets,
argument-list errors, invalid `global` / `nonlocal`, misplaced control-flow statements,
late future imports and excessive statically nested blocks. A `match` statement's patterns
follow CPython's grammar and its compiler's checks (a capture or `_` before the last case,
alternatives that bind different names, a name bound twice, duplicate mapping keys).
Execution supports the [bounded structural patterns](#structural-patterns) above;
unsupported patterns are rejected when their statement is compiled. Error selection
follows the parser, tokenizer where reached, symbol table, then compiler checks.

Some messages fall back to `invalid syntax` where CPython is more specific, and the supported
source syntax has [additional restrictions](compatibility.md#source-text).
`tools/syntax_sweep.py` compares `pystachy check` with CPython's `compile()`;
`pystachy check` checks parsing and syntax, not whether a program can compile.

