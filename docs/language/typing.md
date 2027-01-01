# Types and inference

This reference expands the [language guide](../language.md). For runtime differences and
unsupported forms, see [compatibility](compatibility.md).

## Supported types

| Type | Constraint |
|---|---|
| `int` | Signed 64-bit; overflow raises `OverflowError` |
| `float`, `bool`, `str` | Double-precision floats; strings hold UTF-8, with code-point lengths, indexing and slicing |
| `complex` | Two double-precision floats; an `int` or `float` where `complex` is declared is rejected ([complex numbers](semantics.md#complex-numbers)) |
| `bytes` | Immutable bytes, whose items are ints; also a dict key and set element |
| `list[T]`, `dict[K, V]` | One static element type, or one key and value type |
| `set[T]`, `frozenset[T]` | Elements must use the supported dict key types |
| `tuple[A, B]` | Fixed shape, up to nine items; a constant index gives the item's type, a variable one the union of the items'; slicing requires integer constants (items of one runtime-length element type also slice by run-time bounds, into a `tuple[T, ...]`) |
| `tuple[T, ...]` | Runtime length; `T` is `int`, `float`, `bool`, `str`, or one of these with `None`, or a class of the program (also a union of classes); integer indexing checked at runtime, and slicing |
| Classes, dataclasses, `NamedTuple` | Fields have static types |
| `Callable[[A, B], R]` | Fixed positional signature; also supports zero arguments |
| `A \| B` | Explicit scalar unions, or up to four non-overlapping native class/file members, with or without scalar members beside them |
| `T \| None` | Optional values, including containers, `Callable`, generators (`Generator[Y, None, None] \| None`) and exceptions (`BaseException \| None`) |
| `type[E]`, `type[E] \| None` | The class of an exception (`E` an exception class), as a context manager's `__exit__` takes it; see [context managers](semantics.md#context-managers) |
| `type[C]`, `type[C] \| None` | The class object of `C`, a class of the program, or of a class deriving from it; see [classes as values](semantics.md#classes-as-values) |
| `type[object]`, `type` | The class object of any class: an ordinary class of the program or a builtin class |
| `TextIO` | Text files |
| `IO[str]` | Native text files and, when imported, the shipped `io.StringIO` |
| `Generator[Y, S, R]`; `Iterator[T]` or `Iterable[T]` as a generator function's return | Generator objects that yield `Y` (any generator function's) and take `S` from `send()`; see [generators](semantics.md#generators). Elsewhere `Iterator[T]` and `Iterable[T]` type nothing ([iterators](semantics.md#iterators)), but in a protocol's methods and, for `Iterable[T]`, in a class body's field declarations ([stored interfaces](#protocols-and-stored-interfaces)) |
| `Coroutine[Y, S, R]` | The coroutine objects of `async def`s that return `R`, with `None` or `Any` as `Y` and `S`; see [coroutines](semantics.md#coroutines) |
| `typing.Protocol` classes | Objects of any class that defines the protocol's methods ([stored interfaces](#protocols-and-stored-interfaces)) |

A `bytes` value comes from a literal (`b"\x00ab"`, `rb"..."`), `bytes()` (empty, `bytes(n)` zero
bytes, `bytes(xs)` of ints, also of a `range()`, `map()` or generator expression, `bytes(b)`,
`bytes(s, encoding[, errors])`), `bytes.fromhex(s)`, `bytes.maketrans(frm, to)` and
`s.encode(encoding, errors)`. Indexing and iteration give ints. `len`, slicing (with a step),
`+`, `*`, comparisons, `in` (of a bytes or an int), truth tests, `hash()`, `repr()` and
printing work as in CPython. The methods are `decode`, `hex` (also with `sep` and
`bytes_per_sep`, by position or name), `translate` (with a table or `None`, and `delete`, by
position or name), `join`, `split`, `rsplit`,
`splitlines`, `strip`, `lstrip`, `rstrip`, `find`, `rfind`, `index`, `rindex`, `count`,
`startswith` and `endswith` (also of a tuple), `replace`, `partition`, `rpartition`,
`removeprefix`, `removesuffix`, `upper`, `lower`, `swapcase`, `capitalize`, `ljust`, `rjust`,
`center`, `zfill`, `isalpha`, `isalnum`, `isdigit`, `isspace`, `isupper`, `islower` and
`isascii`, with CPython's ASCII whitespace and case. `str.encode()` and `bytes.decode()` take
`encoding` and `errors` by position or name (named in that order). They and
`bytes(s, encoding)` have CPython's UTF-8, Latin-1 and ASCII codecs, found by their names and
aliases as `codecs.lookup()` finds them, with the `strict`, `replace`, `ignore`,
`backslashreplace`, `surrogateescape`, `surrogatepass` and (encoding) `xmlcharrefreplace`
handlers. Their errors are CPython's `UnicodeDecodeError` and `UnicodeEncodeError`, with its
messages and the arguments `repr(e)` shows.

`tuple(xs)` copies a supported homogeneous list or a string into an immutable
runtime-length tuple; later list mutation does not change it, and a field that `__init__`
stores from it (`self.items = tuple(items)`) has that tuple's type. A string converts to a tuple of
its code points ([text](compatibility.md#text-and-file-positions)); a set gives its items and
a dict its keys, in the order `list()` gives them. `tuple(t)` returns an
existing tuple unchanged unless an annotation requests a representation conversion
([identity limitations](compatibility.md#functions-and-object-identity)). A fixed tuple literal can initialize `tuple[T, ...]`,
including `()`, and a tuple display with a starred list makes one (`(*xs, 0)`). Supported
operations are `len`, truth tests, integer indexing, slicing, iteration (also `enumerate`,
`zip`, and `reversed`), unpacking, `list(t)`, representation and same-element-type equality
and ordering. Bounds errors raise `IndexError` at runtime. Items that are objects (not exceptions or
NamedTuples) compare as in CPython's tuples: with their `__eq__` (an item equals itself without
it) over the items both tuples have, also where their lengths differ, then by length, and with
the ordering method at the first unequal pair; `hash()` hashes each with its class's `__hash__`,
by identity where the class defines neither `__eq__` nor `__hash__`. A tuple of a subclass's
objects is one of its base class's. Objects of a [union](#native-reference-unions) of classes
are items too (`tuple[Capsule | SourceDep, ...]`), which narrow with `isinstance()` as a loop
reads them; such a tuple does not compare or `repr()` yet. A `tuple[A, ...]` where a
`tuple[A | B, ...]` is wanted converts to a new tuple of the items' union boxes.
Optional scalar elements use boxes when needed; widening an immutable tuple to
optional elements copies its slots rather than reinterpreting numeric bits as pointers.

Runtime-length tuples concatenate (`a + b`, `a += b`) with each other and with fixed tuples
into a new tuple of one item type, or return the other operand itself where one is empty, as
CPython does; items of a type and items that are `None`, or of that type or `None`, make a tuple
of that type or `None` (`nums + (None,)`). They do not
support repetition or membership yet, but are dict keys and set elements (below). Their annotation is distinct
from the fixed shape used by `*args`; `tuple()` takes a list, string, tuple, set, dict, generator
expression or `range`/`map`/`filter`/`reversed` call whose items are `int`, `float`,
`bool`, `str` or optional versions of those types, or objects, the objects of iterator classes and
generators. Direct `enumerate` and `zip` produce tuple-valued items, which runtime-length tuples cannot
hold. Project a scalar first, for example `tuple(value for index, value in enumerate("ab"))`
or `tuple(left + right for left, right in zip([1, 2], [3, 4]))`. This enables the existing `re.Match.groups()` implementation
without rewriting its capture loop or knowing the pattern's capture count at compile time.

Dict keys are `int`, `str`, `bytes`, objects of the program's classes, frozensets of supported elements, or tuples containing `int`,
`bool`, `str`, `str | None`, objects and nested tuples of these. `None` is a key type too, and
so is any of these types that may be `None`: `set[None]`, `set[str | None]` and
`dict[int | None, V]` hold `None` as CPython does, found by `hash(None)` and identity. `{None}`
is a `set[None]`, and `{None, "a"}` a `set[str | None]`. Runtime-length tuples of `int`,
`bool`, `str` or `str | None` (`tuple[bool, ...]`) are keys too, equal to a tuple of the same
items whatever its shape, as in CPython. An object whose class defines
neither `__eq__` nor `__hash__` hashes and compares by identity; one whose class defines
`__hash__` uses it and `__eq__`, which run where CPython calls them (once per insertion or
lookup, and for each key of the same hash). A class that defines `__eq__` without `__hash__` is
unhashable, as in CPython: adding or looking up its object raises `TypeError: unhashable type`.
A union of classes (`TypeInfo | TypeAlias`) is a key type where no class its objects may be of
defines `__eq__` or `__hash__`: they hash and compare by identity, whichever member's they are,
typed by their class or the union. An object key may be `None`. Floats, NamedTuples and exception objects cannot be keys or set
elements. `hash()` gives CPython's results for ints, floats, `None`, objects with `__hash__`,
frozensets and tuples and NamedTuples of these; a str's and an object's identity hash differ from CPython's,
which change from run to run, but are equal for equal strs and for the same object. A union of
`int`, `float`, `bool` and `str` members hashes as its member does, also as a tuple's item. So
does a union that holds objects of the program's classes, alone or beside those members
(`Point | int | str`, also one that may be `None`): `hash()` is the object's class's, as for a
value of that class ([union](../../tests/programs/classes/union_object_hash.py),
[tuple items](../../tests/programs/classes/union_object_hash_tuple.py),
[classes alone](../../tests/programs/classes/union_reference_hash.py)). A union that holds a
NamedTuple, an exception or a `complex` beside an object, and a tuple of such unions that may
be `None`, need narrowing first
([error test](../../tests/errors/classes/union_namedtuple_hash.py)).

`Optional[T]`, `None | T` and `Union[T, None]` are equivalent. Repeated members of
`Union[...]` collapse: `Union[T, T, None]` is optional and `Union[T]` is `T`.
Explicit closed scalar unions such as `int | str` are supported, including `None`.
Bounded native reference unions are also supported. `typing.Any` can annotate supported
function/method signatures, constructor parameters and initialized module/local variables,
which use concrete [inference](#function-and-method-templates), as does a module-level name that
`x: Any` declares without a value (it binds nothing); there is no dynamic `Any` value,
but in a module that opts in to the [dynamic `Any` prototype](../dynamic-any.md).
`None` alone can annotate a return, but cannot be a container's entire element type.

`List`, `Dict`, `Set`, `FrozenSet`, `Tuple`, `Optional`, `Union`, `Callable`, `TextIO`
and `Self` work when imported from `typing` or `typing_extensions`. String forward
references work, including `list["Node"]`. `Self` in a class's methods and fields denotes
that class or its current specialization. A type predicate's `TypeGuard[T]` or `TypeIs[T]`
is a `bool`; Pystachy narrows by the code's own tests, such as `isinstance()`, not by the
predicate's annotation ([test](../../tests/programs/generics/typeguard_returns.py)).

The supported `collections.abc` annotations use concrete container types:

| Annotation | Compiled type |
|---|---|
| `Mapping[K, V]`, `MutableMapping[K, V]` | `dict[K, V]` |
| `Sequence[T]`, `MutableSequence[T]` | `list[T]` |
| `MutableSet[T]` | `set[T]` |
| `Set[T]` | `set[T]`, or an abstract set (below) once the program gives one a frozenset |
| `Callable[[A, B], R]` | The same `Callable` as `typing` |

These types are invariant: a string is not a `Sequence` here, and a tuple is one only as a
call's argument (below). `isinstance()` and
`issubclass()` with `collections.abc`'s classes answer as CPython's do, by the value's type
([`collections.abc`](../../lib/compatibility.md#collectionsabc)).

A call may give a `Sequence[T]` parameter (also `Sequence[T] | None`) a tuple of `T`s, of a fixed
or a run-time length, or a list of objects of a subclass of `T`. The function then compiles
again for that argument, as a function without annotations does for its argument types, so its
body reads the argument itself: `tuple(xs)` is the tuple, `isinstance(xs, tuple)` is true and a
list stays the caller's list
([tuples](../../tests/programs/generics/sequence_tuple_argument.py),
[constructors](../../tests/programs/generics/sequence_tuple_constructor.py),
[subclass lists](../../tests/programs/generics/sequence_subclass_list.py),
[nested functions](../../tests/programs/generics/sequence_tuple_nested.py)).
A fixed tuple of objects of different classes converts to a `tuple[T, ...]`, a
[new object](compatibility.md#functions-and-object-identity). Code that needs the list is a
compile-time error naming the call: storing the tuple in a field that also holds a list,
returning it as a `Sequence[T]`, or adding a `T` to a subclass's list
([stored](../../tests/errors/generics/sequence_tuple_argument_stored.py),
[returned](../../tests/errors/generics/sequence_tuple_argument_returned.py),
[appended](../../tests/errors/generics/sequence_subclass_list_append.py),
[extended](../../tests/errors/generics/sequence_subclass_list_extend.py)).
Functions, constructors, nested functions and the methods of a class that has no base or
subclass among the program's classes compile again, also as a bound method's or a `partial`'s
value ([values](../../tests/programs/generics/sequence_tuple_values.py)). The list only is taken
by the methods of a class in a hierarchy, static and class methods, generators, operators
(`v == (1, 2)`), a default other than the empty tuple below, `Union[Sequence[T], None]` and a
value typed `Callable[[Sequence[T]], R]`
([overridden](../../tests/errors/generics/sequence_tuple_argument_virtual.py),
[static](../../tests/errors/generics/sequence_tuple_argument_static.py),
[`Callable`](../../tests/errors/generics/sequence_tuple_argument_callable.py),
[default](../../tests/errors/generics/sequence_tuple_argument_default.py),
[`Union`](../../tests/errors/generics/sequence_tuple_argument_union.py)).
A call through an [`Any` value](../dynamic-any.md#the-typeddynamic-contract) converts its
argument to the list, so a tuple raises the annotation's `TypeError` there
([test](../../tests/deviations/sequence_tuple_argument_any.py)).

A `Sequence[T]` parameter's
empty tuple default, `= ()`, is an empty list where the function only reads the parameter's
items: it loops over it, tests membership (last in a chain) or truth, or passes it as the
iterable that `len()`, `sorted()`, `sum()` and similar builtins read, but never indexes, compares,
stores, returns, changes or rebinds it, so nothing can tell the list from `()`
([test](../../tests/programs/generics/sequence_tuple_default.py)).

`typing.AbstractSet[T]` is an abstract set: a value that is a `set[T]` or a `frozenset[T]`,
taken without a copy. Code reads it with `len()`, `in`, loops, comparisons and the set
operators and methods that change nothing, whose results are abstract sets too, and passes
it as the other operand of a set's own operators and methods (`s -= other`). What depends on
which of the two it is, is a compile error: printing it, `isinstance()` against `set` or
`frozenset`, `type()`, the methods and in-place operators that change a set, and using it
where a `set[T]` is annotated; `set(x)` and `frozenset(x)` make one of it.
`collections.abc.Set[T]` stays a `set[T]`, which a program may change and print, while the
program gives it only sets. Once a frozenset is given where one is annotated, every
`collections.abc.Set[T]` of the program is an abstract set.

`frozenset()` that nothing types is empty for good: it is a `frozenset[T]` or an abstract set
of any `T` where one is expected, as in `_EMPTY: tuple[frozenset[Any], frozenset[Any]] =
(frozenset(), frozenset())` returned as a `tuple[AbstractSet[T], AbstractSet[T]]`. Each such
use makes a new empty frozenset, which only `is` tells from CPython's single one.
`str | os.PathLike[str]` simplifies to `str`, because paths must be strings;
`os.fspath()` returns its string argument. Other `PathLike` annotations are unsupported.

An annotated assignment whose value is a call of `collections`' `defaultdict`, `OrderedDict`
or `Counter`, which derive from `dict`, types its local, global or field as that class:
`m: dict[str, list[str]] = defaultdict(list)`, or `Dict`, `Mapping` or `MutableMapping` in
place of `dict`, gives `m` the type `defaultdict[str, list[str]]` (a `Counter`'s values must
be `int`). `m` holds the object the call makes, so a missing key calls the factory, as in
CPython. A `dict` stored to `m` later, or `m` passed where a `dict` is expected, is rejected.

## Annotations

A function whose parameters are annotated uses those types. Ordinary functions and methods
infer a missing return annotation from their supported return statements, even when every
parameter is annotated or no arguments are taken. A function without a value return keeps
its `None` result type; an explicit `-> None` still rejects returning a value.
Unannotated `__str__` and `__repr__` use their required `str` result type and `__bool__`
uses `bool`; their bodies are checked against those contracts. An unannotated `__len__` or
`__hash__` infers `int` or `bool`. Constructors keep their `None` result contract.
There is no implicit `int` to `float` conversion: an `int` given where an annotation says
`float` stays an `int`, as in CPython. A variable, a field or a return annotated `float`
then [holds an `int | float`](#int-values-in-float-locations), and a function is
[compiled for an `int` argument](#int-arguments-for-float-parameters) of a `float` parameter.
A `float` item of a container takes no `int`: write `1.0`, or convert explicitly. In the
same way, a member of an `IntEnum`, `IntFlag` or `StrEnum` class given where `int` or `str` is
annotated [stays the member](#enum-members-in-int-and-str-locations).
Arithmetic and numeric list searches may mix integers and floats. Equality also compares
closed builtin value trees with different layouts: numbers, strings, `None`, and lists, dicts
or tuples of these, including optional and union members. Each operand keeps its own layout;
empty containers can compare equal despite different item types, while numeric leaves compare
exactly. Membership supports matching list, dict and tuple shapes with different numeric item
types, including nested containers. These operations do not widen stored types; ordering
between containers with different numeric item types remains unsupported. Unboxed numeric
items retain the existing [NaN identity limitation](compatibility.md#numbers). Fixed-to-variable
length tuple conversions retain their existing item-type restrictions.

`Literal[...]` is the type of its values, which are not checked against it, as in CPython:
`Literal[False]` is `bool`, `Literal["r", "w"]` is `str`, `Literal[1, 2]` is `int`, and
`Literal["r", None]` is `str | None`. Its values are `True`, `False`, int, str and bytes literals,
`None` and nested `Literal[...]`; values of several types make their union where one exists. A
string in it is a value, not a forward reference.

Parameter, return, class-body and module-level annotations follow CPython 3.13's evaluation
timing. They are checked even in unused imported definitions. A name must be bound when its
annotation is evaluated; use `"Node"` for a forward reference or
`from __future__ import annotations` to defer evaluation. A class that an evaluated annotation
reads through a module that has not bound it yet, as during a circular import, raises
`AttributeError` there ([test](../../tests/programs/reflection/annotation_cycle.py)).

Evaluated annotations may name classes, supported typing forms, builtin generics, unions,
type variables and [type aliases](#type-aliases). Aliases of supported classes can name
those classes. Generic class subscriptions such as `Box[int]` are supported
when they use the standard `typing.Generic` hook. Calls, other operators, custom class
subscripting, and expressions that could execute user code are rejected. CPython's idiom for a
generic class, `__class_getitem__ = classmethod(types.GenericAlias)` in its body, defines
nothing: the class's subscripts at run time, generic aliases in CPython, are rejected, and its
subscripts in annotations, evaluated or not, name the class, as CPython does not check their
arguments: types, or number, `None`, `True`, `False` and `...` constants (`C[int]`, `C[1]`,
`C[int, ...]`). A string argument is a forward reference, as elsewhere in an annotation, and any
other argument must still be an annotation. `re.Pattern[str]` and `re.Match[str]` are such
annotations. `typing.Pattern[str]` and `typing.Match[str]` also name these classes when the
program imports the shipped `re` module. `os.PathLike` and the supported `collections.abc` names are
exceptions to the restriction on builtin module attributes.

`Final[T]` uses type `T` without enforcing immutability. `x: Final = value` infers the
value's type. In a class body, a constant gives a field its type, and any other value makes a
class attribute typed as an unannotated one is (`FLAGS: Final = ["a", "b"]`), also in a class
that a function running once defines ([classes inside functions](#classes-inside-functions)).
Other nested classes, dataclasses, `NamedTuple`s and classes that are not compiled (whose
creation may read the annotation, as a `TypedDict`'s does) still need a constant or `Final[T]`. `x: Final` alone
binds nothing. In the same classes, `x: ClassVar[T] = value` is the class attribute
`x: T = value`; `ClassVar` without a value, and in a dataclass, is unsupported.
`@overload` stubs are discarded when followed by their implementation; they do not create
runtime overload dispatch. Decorators accepted on unused imported definitions are not
necessarily supported on methods the program actually uses; see [module rules](modules.md).

### Where an unannotated script needs an annotation

Most small scripts compile without annotations. These are the errors they meet most, each with
the annotation that fixes it; the error itself usually names the annotation:

| Error begins with | Typical cause | Annotate |
|---|---|---|
| `expected int, got str: 'xs' holds int items` | a list or dict given a scalar of another type after its first items (ints and floats join by themselves in a variable's own container) | the container with the union the error names: `names: list[int \| str] = []` |
| `cannot infer the type of an empty list` | `[]` passed to a function (`total([])`), returned inside a display, or a branch's default | the parameter: `def total(xs: list[float]):` |
| `expected int, got float`, at a display inside another | displays in one container whose lists hold different types (`{"a": [1, 2], "b": [half]}`; rows of number literals join by themselves) | the outer container: `groups: dict[str, list[int \| float]] = {...}` |
| `cannot infer the type of field` | a field set to `None`, `[]` or `{}` in `__init__` and read before the method that fills it | the field where `__init__` sets it: `self.best: str \| None = None` |
| `cannot infer the type of 'memo', an empty dict so far` | a container read before its first fill, or filled only by a function it is passed to | the variable: `memo: dict[int, int] = {}` |
| `expected Circle[int, ...], got Circle[float, ...]` | objects of one class made with arguments of different types | the `__init__` parameter: `def __init__(self, radius: float):` |
| `deque() does not bind its type variable` | `deque()`, `Counter()` or `defaultdict(list)` made empty | the variable: `tasks: deque[str] = deque()` |

Data whose items really are of many types (records of mixed values, trees of lists and ints) may
use the module's [dynamic `Any`](../dynamic-any.md) opt-in instead.

### `object` storage

A variable, field, return, container item or `Callable` position annotated `object` holds a
value of any type, as in CPython: `items: list[object] = [1, "a", None]`, `-> object`, or a
dataclass field `value: object`. A parameter annotated `object` stays a
[template parameter](#function-and-method-templates), except in a
[protocol](#protocols-and-stored-interfaces)'s method. The value is held in the box that
[dynamic `Any`](../dynamic-any.md) uses. In a program where a module opts in to dynamic `Any`,
such storage is `Any` storage. Where no module opts in, an `object` value supports what a type
checker allows on `object`: `str()`, `repr()`, `format()` and f-strings, `==`, `!=`, `hash()`,
truth, `isinstance()`, `type()`, `callable()`, `hasattr()`, and `is` where one side cannot be
a number, a tuple or a bound method (`v is None`, `v is MISSING`): such a value gets a box of
its own where it becomes an `object` value, and those programs do not
[track the identity](../dynamic-any.md#identity-scope) of such boxes. Searches (`in`, `count()`,
`index()`) and `==` of such a container with a typed one still test each item for the same object
before `==`, as CPython does: two boxes of one number are then equal objects, and only a NaN boxed
twice is not found ([deviation](../../tests/deviations/object_nan_identity.py)). In typed lists of numbers,
bools, strs, `None`, fixed tuples of them or unions of those types, `index()`, `count()` and
`remove()` compare each item with the `object` value, including a list or a class instance.
Membership also accepts these values for a list display or comprehension or a name bound
once to one. When the compiler cannot rule out a stored dict view, membership accepts
only scalar values and bounded tuples of them
([limitations](compatibility.md#containers-and-evaluation-order)). Any other operation is a compile-time
error until `isinstance()` narrows a local that holds the value; a field or an item is copied
into a local first, as another statement may change it. A value boxed from a known type, and
`min()` or `max()` of narrowed values, need no test of their own. Modules marked
`# pystachy: static` reject `object` storage. Tests:
`tests/programs/inference/object_storage.py`, `object_narrowing.py`, `object_dynamic.py`,
`object_search.py`, `object_search_typed_list*.py`, `object_search_mixed_list.py`,
`object_search_union_list.py`, `object_search_list_needles.py`, `object_search_deque.py`,
`object_search_dict_aliases.py`, `object_search_dict_views.py`, `object_list_compare.py`, and
`tests/errors/inference/object_*.py`.

### Type aliases

A module-level name that one assignment binds to a type is a type alias: `Row = list[str]`,
`Num = int | float`, `Handler = Callable[[str], int]`, `MaybeRow = Optional[Row]`.
`Row: TypeAlias = list[str]` and PEP 695 `type Row = list[str]` statements declare aliases
too. An annotation that names an alias uses its value, also in another module (`from m import
Row`, `m.Row`, `import *`).

An assignment evaluates its value when it runs, so the names in it must be bound by then, and
an annotation that CPython evaluates can name the alias only after the assignment. A class it
reads through a module that has not bound it yet, as during a circular import, raises
`AttributeError` there ([test](../../tests/programs/reflection/type_alias_cycle.py)). Its
subscripts are checked there as CPython's `typing` checks them, even if no annotation names
the alias: `Box[int, str]` for a class with one type parameter, `Iterable[int, str]` or
`Union[()]` is an error. A subscript of a typing name other than its generic aliases
(`List`, `Iterable`, `Generator`, ...), `Optional`, `Union`, `Callable`, `Tuple`, `Literal`,
`Annotated` and the single-type forms (`ClassVar`, `Final`, ...) is unsupported there. A
`type` statement's value is evaluated lazily and may name classes defined further down; so
may a string value, `Label: TypeAlias = "Text"`, and a string in one, `list["Text"]`, which
CPython does not evaluate either.

Generic aliases take type arguments: `type Pair[T] = tuple[T, T]`, or an assignment whose
value mentions `TypeVar`s, `Pair = tuple[T, T]`, whose parameters are those variables in the
order they first appear. Both make `Pair[int]` mean `tuple[int, int]`. Named without
arguments, an assigned generic alias keeps its type variables, which make a function
annotated with it a template; a `type` statement's alias needs its arguments. Type
arguments for a `TypeVarTuple` or `ParamSpec` parameter are unsupported.

`N = NewType("N", T)` (typing's) is an alias of `T` in annotations, also in another module, and
`N(x)` returns `x` unchanged, as CPython's does: `NewType("Ratio", float)(3)` stays an `int`
([test](../../tests/programs/generics/newtype.py)). Its type is read when the assignment runs,
as a type alias's value is: a class it reads through a module that has not bound it yet, as
during a circular import, raises `AttributeError`
([test](../../tests/programs/generics/newtype_cycle.py)), and a string in it is not evaluated
([test](../../tests/programs/generics/newtype_forward_ref.py)). A function that imports `N`
binds a local, which a call where the import may not have run checks, as for an imported
function; a nested `def` that reads it is rejected. `N` is no generic alias, also where `T`
names a TypeVar: `N[int]` is CPython's `TypeError`, an error here. Other uses of `N` as a value
are rejected.

An alias whose whole value is `mypy_extensions`' `FlexibleAlias[T, X]` stands for `X`, as mypy
expands it: mypy's `Bogus = FlexibleAlias[T, T]` makes `Bogus[list[int]]` a `list[int]`.
`FlexibleAlias` takes exactly two type arguments there.

Other code can use an alias of `int`, `float`, `str` or `bool` (`Pos = int`) as that class,
to call it or pass it to `isinstance()`; using another alias as a value (`print(Row)`,
`Row.__value__`, `isinstance(x, Num)`) is rejected.
Recursive aliases outside the bounded form below and `type` statements outside a module's
top level, or for a name that another statement also binds, are unsupported, as is an
annotation whose aliases expand to more than 65,536 nodes (aliases that each name the one
before twice).

### `typing.cast()`

`cast(T, v)` returns `v` itself, as CPython's does: nothing is checked or converted, so
`cast(str, 7) + 1` is `8` and `cast(float, 1)` stays an `int`
([test](../../tests/programs/inference/typing_cast.py)). `T` is a type for checkers. Here it
types what `v` leaves open, an empty display or a call that makes a container
(`cast(list[float], [])`, `cast("dict[str, int | None]", dict.fromkeys(names))`), and it is the
type of the result where `v` is a value of `T` as it is: an object as one of a base class, a
`T` as `T | None`, a member as its union. In a module that compiles `Any` dynamically,
`cast(Any, v)` is `v` as an `Any` value, as an annotated variable holds it
([test](../../tests/programs/inference/dynany_typing_cast.py)). Otherwise the result keeps the
type of `v`: a cast to a derived class does not make the value one, and reading the derived
class's attribute from it stays an
[error](../../tests/errors/inference/typing_cast_narrow.py).

CPython builds `T` when the call runs, before it reads `v`. `T` is a class, a builtin type,
one of typing's names, a type alias, a `NewType` or a type variable, a subscript or a `|` of
these, or a string, which is not evaluated and may name what is not bound yet. A class whose
statement has not run raises `NameError`, as `isinstance()`'s does
([test](../../tests/programs/inference/typing_cast_target.py)). What would run the program's
code or raise is rejected: a variable or a call as `T`, a string inside a `|`, the wrong
number of arguments for one of typing's generics, and what CPython 3.13 takes as no type
argument: a special form without a subscript (`List[Optional]`), `Final[...]` or `ClassVar[...]`
inside another form, also behind a type alias. In a `|` or as a type argument, typing's names
that are no types (`cast | int`, `NamedTuple | None`) and a `TypeVarTuple` are rejected too;
its classes, aliases, a `NewType` and a type variable are members
([test](../../tests/programs/inference/typing_cast_members.py),
[error](../../tests/errors/inference/typing_cast_union_function.py)). One of typing's names
must be imported: `from __future__ import annotations` defers annotations, not a call's
argument, so CPython raises `NameError` for `cast(List[int], v)` where nothing imports `List`
([error](../../tests/errors/inference/typing_cast_future_unimported.py)). Subscripts of
typing's other names (`TypeGuard[int]`, `Generator[int, None, None]`) are supported quoted only
([forms](../../tests/programs/inference/typing_cast_forms.py),
[error](../../tests/errors/inference/typing_cast_final_arity.py)). The arguments are positional.

### Recursive value aliases (prototype)

A module-level PEP 695 alias may define a closed recursive union:

```python
type Value = None | bool | int | float | str | list[Value] | dict[str, Value]
type Leafed[F] = int | str | F | list[Leafed[F]] | dict[str, Leafed[F]]
type Spans = int | tuple[int, int] | list[Spans]
```

Members may be `None`, `bool`, `int`, `float`, `str`, one tuple type that does not name
the alias, `list[Self]` and `dict[str, Self]`, with at least two distinct non-`None`
alternatives and one recursive container member. `type Tree = int | list[Tree]` is also
supported. A tuple leaf follows the rules of a
[union's tuple member](#operations-on-closed-unions): `isinstance(v, tuple)` narrows to it,
and an index or a loop over the whole value needs narrowing first.

A generic alias names itself with its own parameters in their order (`Leafed[F]`), and a
parameter may be a member. Each use with type arguments names one graph: `Leafed[float]` and
`Leafed[bool]` are two types, and `Leafed[T]` in a generic class or function is the graph of
what `T` is bound to ([cases](../../tests/programs/inference/recursive_alias_generic.py)).
A type argument is a scalar, `None`, a union of them or a tuple; a class is rejected. In a
generic function, a local variable's annotation cannot name the TypeVar, and the result
type is inferred from the returns, as for other function templates.

Bare `list[Self]`, `None | list[Self]`, mutual recursion, a tuple that holds the alias
(`tuple[Self, Self]`), class members and other recursive shapes remain unsupported.
Qualified imports and ordinary aliases of an accepted alias retain the same named graph.

Recursive container slots hold existing tagged union boxes. `isinstance()` narrows
locals and parameters to the original list/dict pointer, preserving shared mutation;
existing mutable containers remain invariant. The type graph is finite and does
not prescribe a fixed data depth. Runtime traversal has recursion guards, and the
native JSON codec has its own depth/int64 limits. Two recursive aliases with the same
members are one type, as other aliases are: a decoded `json.JSONValue` is a value of a
program's own alias that lists its members
([cases](../../tests/programs/inference/recursive_alias_same_shape.py)). See the
[JSON prototype](../json.md) for representation, operations and API scope.
`Any` remains inference-only here (but in a module that opts in to
[dynamic `Any`](../dynamic-any.md)); this adds no runtime compilation.

## Variables and empty containers

An unannotated local or parameter can change type at a simple assignment at the top
level of a function body. The compiler gives the new binding its own native slot;
the right-hand side still reads the previous binding. Expressions that need a
target type retain the previous context: for example, `items = [1]` followed by
`items = ["x"]` is still rejected. The new slot is created only after the RHS has
a concrete type. This works in ordinary AOT
and JIT compilation without a flag, runtime profiling, or a dynamic value box.

```python
def parse_count(value):
    value = value.strip()
    value = int(value)
    return value + 1

print(parse_count(" 41 "))  # 42
```

An explicit local or parameter annotation remains a contract for every assignment.
Stores inside branches and loops, augmented assignments, tuple/chained assignments,
globals and object fields keep one type, which a value of another scalar type widens to
their union ([inferred unions](#inferred-unions)). A simple
assignment after a branch or loop can start a new binding when the existing
unbound-variable analysis proves the name safe.

This bounded pass leaves a function unchanged when it contains nested functions or
lambdas, comprehensions, exception handlers, context managers, imports, `global`,
`nonlocal`, assignment expressions, generators, async constructs, or pattern
matching. Closures and variadic functions retain the existing rules. `None` and
initially untyped empty bindings retain the existing inference machinery. A name
that is deleted or may be read before assignment is not retyped. Python's scoping
rules and the compiler's existing unbound-variable checks continue to apply.

Empty `[]` and `{}`, and `list()` and `dict()` without arguments, take their types from an
annotated variable, parameter, field or return context. Otherwise their first useful operation
determines the type: `append`, `insert`, `extend`, item or slice assignment, `+=`, `setdefault`,
`get(key, default)`, or reassignment.
Nested forms such as `d.setdefault(key, []).append(value)` are supported. Empty `set()`
uses the same principle with `add`, `update`, or set operators. In a tuple assignment,
`evens, odds = [], []`, each name gets its own empty container, which its own first fill types
([test](../../tests/programs/containers/empty_tuple_targets.py)). A fill whose object is a
conditional expression, `(evens if i % 2 == 0 else odds).append(i)`, fills each variable that it
may give (not an arm that the types leave out); where the other arm already holds items of
another type, the arms do not join
([test](../../tests/programs/containers/empty_ifexp_receiver.py),
[rejection](../../tests/errors/containers/empty_ifexp_receiver_typed.py)).

A dict whose first fill stores an empty container as an item, `d[k] = []` (also `{}`, `set()`,
or `d.setdefault(k, [])` on its own), takes its type from the first later use that shows what
such an item holds: a fill of an item, `d[k].append(v)`, `insert`, `extend`, `d[k] += xs`,
`d[k][k2] = v`, a set's `add` and `update`, or a store of a value that is not empty. The idiom
`if k not in d: d[k] = []` followed by `d[k].append(v)` gives `d` the type `dict[K, list[V]]`
([test](../../tests/programs/containers/empty_item_list_fill.py),
[rejection](../../tests/errors/containers/empty_item_unfilled.py)). The item's fill must read only
variables whose types are known where the dict is first used; one level of items is inferred.

A list display of `None` items (`[None, None]`, `[None] * n`) or a dict display whose values
are all `None`, assigned to a variable without an annotation, works the same way: the first
item of another type that a fill stores types it `list[T | None]` (`dict[K, T | None]`, `K`
the display's keys). `extend()` and `+=` cannot give such a list `int`, `float` or `bool`
items, whose optional form is a box; annotate it then.

Before inference succeeds, length and truth tests are allowed. A read earlier in the source
may obtain its type from a later operation when that operation's item type is known.
In a template, only code that runs for the selected argument types contributes to inference.
If a local container is never filled, its use context may supply its type. One that nothing
fills, in a function or the main module's code, that only empty displays bind, and that is read
only where what it would hold cannot matter compiles as CPython runs it. Those reads are
`print()` and one-argument `len()`, `str()`, `repr()` and `bool()`, a truth test, `==` or `!=`
with an empty display of its kind, `is` or `is not None`, and a `for` loop whose variable
nothing reads ([test](../../tests/programs/containers/empty_never_filled.py)). With any
other read, such as an alias, an argument of another call or a nested function's read, the
rules above apply ([rejection](../../tests/errors/containers/empty_never_filled_passed.py)).

A field of a class, of the main module or an imported one, works the same way when the class
assigns it an unannotated `[]`, `{}`, `set()` or list of `None` items: the first fill of the
field that the program compiles (`append`, `insert`, `extend`, `add` or item assignment,
through `self` or another object of the class, and a dict's `get(k, v)` and `setdefault(k, v)`
whose default is neither `None` nor empty) types it, also from a later method or function
([test](../../tests/programs/containers/empty_field_get_default.py)). A read that needs the
type before any code fills the field, or a fill with an empty display, is rejected; annotate the
field then (`self.items: list[int] = []`)
([test](../../tests/programs/classes/field_empty_list_fill.py),
[test](../../tests/programs/imports/field_import_holes.py),
[rejection](../../tests/errors/inference/field_empty_list_unfilled.py)).
A fill whose own operands fill the field first is checked against the type that inner fill gave
it ([rejection](../../tests/errors/inference/field_empty_fill_nested.py)). These do not type a
field yet, and need its annotation: a fill through an alias (`xs = self.xs`), a chained
assignment, a nested function or a comprehension; `extend` of a tuple or generator; `.get()`,
`.clear()` and other methods before the first fill; and an empty display stored in it
(`self.by[k] = []`, which types a local's dict only through the fill of the item that follows). A field belongs to the class that assigns it, so subclasses
that fill it with different types are rejected.

A global container can be typed by a function's first use, including a function in another
module. From-imports and module-level aliases share that inferred type. Explicit annotations
are useful when a closure fills an initially empty container, or inference depends on code
that cannot yet be typed.

## Optional values and narrowing

A local first assigned `None` becomes `T | None` when another assignment supplies a known
`T`. Earlier reads use a known later assignment or their expected type. When a loop's later
store reveals the type, inference revisits earlier reads, including truth tests on subsequent
iterations. Copies of unresolved locals participate in the same bounded inference passes.
A local assigned only `None` reads as `None`.

Module globals and fields work the same way. A global first assigned `None` becomes `T | None`
at the first other value that module code or a function gives it, and a field that `__init__`
sets to `None` (also through a parameter whose argument is `None`) at the first other value
any code stores to it. A read that needs the type before that store is compiled looks for it:
in the code being compiled and in the module-level code compiled so far; for a global, in an
arm of a value that reads the global itself (`n = 1 if n is None else n + 1`); for a field, in
the class's `self.x = v` assignments, typed as `__init__`'s are. Otherwise a function or method
that assigns it, unless it is a template (a parameter without an annotation), is compiled
first; `self.x = v` in a method of an unrelated class assigns that class's own field, not this
one. Where none of these finds it, as for a class template's method that only its call compiles,
the read is provisional: once the store that gives the field its type is compiled, the program is
compiled again with the field's `T | None` from the start, so no code reads it as `None` alone
([test](../../tests/programs/classes/none_field_template_bool.py)). A comparison with `None` by
`is` needs no type, and a test of such a field for `None` narrows nothing until its type is known. A global or field that no code gives
another value reads as `None`. If a later compiled store reveals a global's type, inference
revisits its earlier reads and copies, including across calls to template setters. This
inference does not override an explicit annotation. Where none of this finds a type in time, annotate it:
`last: str | None = None`, `self.next: Node | None = None`.

An empty container that a local, global or field given `None` is given later (`acc = None`, then
`if acc is None: acc = []`) takes its type from the first fill of the variable or field after
it in the same function (`acc.append(i)`, `acc[k] = v`, `acc.add(v)`), as an empty container
alone does, and the variable or field holds `list[int] | None` from then on, as if annotated so
([test](../../tests/programs/optional/none_then_empty_local.py),
[fields](../../tests/programs/optional/none_then_empty_field.py),
[rejection](../../tests/errors/optional/none_then_empty_unfilled.py)).

Class types already permit `None`: `C` and `C | None` use the same nullable type. Exceptions
may be optional too, builtin ones such as `Exception | None` and `BaseException | None` as well
as the program's own exception classes.

Conditional expressions combining `T` and `None`, `x or None`, mixed displays, and templates
returning both produce optional values. `d.get(key)` returns `V | None`, and
`os.getenv(name)` returns `str | None`. Their defaults can also make the result optional.

An optional argument to a supported builtin operation is checked at runtime when necessary:
calling a string method or indexing a container that is `None` raises CPython's error.
Comparisons with `None`, truth tests, formatting, `str()` and `repr()` accept it.
For a user function, field or container operation expecting a nonoptional value, narrow first:

```python
def name_length(name: str | None) -> int:
    if name is None:
        return 0
    return len(name)
```

Narrowing applies to locals and parameters in these cases:

- The appropriate branch of `x is None`, `x is not None`, truth tests, and supported
  `isinstance()` tests, including `elif` and `else`.
- The right side of `x is not None and ...`, and conditional-expression branches.
- After an assertion or a guard whose `None` branch exits with `return`, `raise`,
  `continue`, `break`, `sys.exit()` or `assert False`.
- After an assignment of a nonoptional value, or a loop where every exit proves it.

An assignment that may restore `None` ends the narrowing; loop assignments are considered
throughout the body. Comprehensions have their own variables. Globals and fields are not
narrowed, because calls can change them: copy to a local and test it.
`isinstance(x, object)` does not narrow, since `None` is also an object.

A local or parameter declared with a class keeps that type when an assignment gives it an
object of a derived class, so `[x]` is still a list of the declared class. Where the derived
class is required (an argument, a return value, a store), the variable is taken as the class it
was assigned:

```python
def describe(item: Type) -> str:
    item = get_proper_type(item)  # a ProperType, which derives from Type
    return proper_name(item)  # takes a ProperType
```

This lasts as an assignment's narrowing does: to the variable's next assignment, to a loop or a
`try` statement that assigns it, and not at all for a variable that a `nonlocal` closure assigns.
Branches keep it where each gives the variable the same class. A method or attribute that only
the derived class has still needs an `isinstance()` test
([test](../../tests/programs/inference/assigned_subclass.py);
rejected: [loop](../../tests/errors/inference/assigned_subclass_loop.py),
[branch](../../tests/errors/inference/assigned_subclass_branch.py),
[`try`](../../tests/errors/inference/assigned_subclass_try.py),
[closure](../../tests/errors/inference/assigned_subclass_nonlocal.py),
[method](../../tests/errors/inference/assigned_subclass_method.py)).

Containers are invariant: `list[T]` cannot be passed as `list[T | None]`.
Some comparisons and concatenations can combine reference-based optional item types,
such as `list[str]` and `list[str | None]`; numeric optional items need separate storage,
so a `list[int]` cannot become a `list[int | None]`. `+`, `+=`, `extend()` and slice
assignment copy items that must fit as they are: a `list[list[str]]` cannot extend a
`list[list[str | None]]`, which would share its inner lists. Tuples can convert item by item.
`join()` and `writelines()` check optional string items at runtime.

Where a dict's key type cannot be `None`, an optional lookup key equal to `None` is absent:
membership is false, `get()` and `pop()` use a supplied default, and indexing, deletion or a
required `pop()` raise `KeyError: None`. Stores require a nonoptional key. Where the key type
can be `None`, as in `dict[str | None, V]`, `None` is stored and looked up like any other key.
A bool can look up or delete its equal integer key, but cannot be inserted into a dict of
integer keys, since its printed value would differ from the integer; among `int | None` keys
it is rejected.

Sets whose element types differ only in `None` combine: the operators and comparisons of a
`set[str]` with a `set[str | None]` or a `set[None]` work on both, as `{a, b} - {None}` does
for objects. `&=`, `-=`, `intersection()` and `difference()` take a set whose elements may
also be `None`; `|=`, `^=`, `update()` and `union()` need the argument's elements to fit the
set's own type. An `int | None` element is a box, so a `set[int]` and a `set[int | None]` do
not combine. A type variable binds to `None` through a set's element or a dict's key
(`set[T]` from a `set[None]`), but not from an argument that is `None` itself.

## Closed scalar unions

Explicit `A | B` and `Union[A, B]` annotations may combine `int`, `float`, `bool`,
`str` and `complex`, optionally including `None`. Nested and repeated members normalize to
one type. These annotations are supported by default in both AOT and JIT modes.
They may appear in arguments, returns, local variables, fields and container values:

```python
def config_value(value: int | str | None) -> str:
    if value is None:
        return "missing"
    if isinstance(value, str):
        return value.upper()
    return str(value + 1)
```

A union stores an immutable tagged box; `None` is a null pointer. `isinstance()`
checks the tag and narrows a local or parameter in either branch, including through
assertions and exiting guards. `bool` remains a separate member and is an instance
of `int`, as in Python: test `bool` first if the following integer branch needs one
concrete type. Assignment updates the known type, and control-flow joins retain it
only when every incoming path agrees.

A test also narrows an attribute of a local, and of such an attribute (`e.node`,
`self.ref.node`), where each is a field:

```python
def describe(e: RefExpr) -> str:
    if isinstance(e.node, TypeInfo):
        return e.node.fullname
    return "not a type"
```

`isinstance()`, `callable()`, tests against `None` and truth tests narrow it, for optional
values, unions and objects of a class hierarchy, in the branches, `and`/`or` operands,
conditional expressions, assertions and exiting guards that narrow a local. CPython reads
the attribute again each time, so the narrowing lasts only while nothing can have stored it.
It ends at a call of the program's code (also an operator, conversion or iteration that runs
a method, a property's read, a generator's resume or `yield`), at a store to an attribute of
that name on any object or to a global, at an assignment to the local, at the start and the
end of a loop, and in an `except` or `finally` block. From there the attribute has its declared
type again: test it again, or copy it to a local first.

A closure's test of a variable of the function around it lasts until code may run that lets
that function bind the variable again: a `yield` of the closure and, where the function is a
generator, a call that may resume it (the calls listed above for attributes), also at the start
of a loop whose body does either, and in an `except` block. This holds only where the function
binds the variable after making the closure, or in a loop around it; a parameter it never
assigns, or a local it assigns once before the `def`, keeps the narrowing. From there each read
tests the value again and keeps the narrowed type, raising `TypeError` where the function bound a
value the test excludes ([deviation](compatibility.md#errors-and-control-flow)). Where the
declared type gives CPython's result, of the same type, the read takes the declared type: a
truth test, `str()`, `repr()`, `print()`, an f-string field, `isinstance()`, a comparison for
equality or identity, and, for an `X | None` tested against `None`, its arithmetic, ordering,
subscripts, iteration, `len()` and attributes, which raise CPython's error for `None`.

Globals, properties and cells assigned by a `nonlocal` closure are not narrowed. Copy their
value to an ordinary local before testing it. The copy remains
valid when the original storage is changed because the tagged box is immutable.
Container types stay invariant: `list[int]` cannot become `list[int | str]`.

Truth tests, `bool()`, `str()`, `repr()`, printing, plain f-strings and `==`/`!=`
operate on scalar unions without narrowing. Lists, dictionaries and tuples containing
scalar-union values support printing and equality; lists also support membership, `count`,
`index` and `remove`. Search queries may name another scalar type: `True` and `1.0`
find an integer `1`. Numeric equality uses the existing exact int/float comparison,
including integers above the exact range of a float. `None` equals only `None`.

Lists of numeric unions (`int`, `float` and `bool` members) also order. Two such lists
compare, and `min()`, `max()`, `sorted()` and `sort()` work, with the same exact int/float
comparison; a NaN orders with nothing. With `None` too, comparing a `None` raises CPython's
`TypeError`. Without `None`, `sum()` adds the items as CPython does: ints exactly until the
first float, then floats with CPython's compensated sum, and later ints as floats. The result
is an `int`, a `float`, or an `int | float` where both are possible. `math.fsum()` and
`math.dist()` take each item's float. A union with `str` still needs narrowing for these.

`min()` and `max()` of an int and a float, or of either beside an `int | float`, with no union
declared, compare them exactly and give the argument that wins as an `int | float`: `max(1, 2.5)` prints `2.5`, `max(3, 2.5)`
prints `3`, and of equal values the first is kept (`max(3, 3.0)` is `3`). In a module that opts
in to [promoting ints](../python-int.md), a promoting int beside a float is still rejected.

These operations select the existing native operation by the tag. A concrete value
keeps its native representation until it enters a union; widening a union reuses
its box. A concrete equality/search operand may allocate a temporary box. The boxes
do not create Python numeric object identity: the existing [NaN identity
deviation](compatibility.md#deviations-from-cpython) also applies to union payloads.
A local of a union of numbers keeps its tag and payload in two slots instead of a box
where that makes no more boxes (the `unionslots` [IR pass](../typed-ir.md#optimizations)):
a loop that updates such a total allocates nothing, and the box is made where the value
leaves, at a call or a return. A local whose values all come boxed, from a call, a parameter or
a list, keeps those boxes.

Numeric unions of `int`, `float` and `bool`, optionally including `None`, support
`+`, `-`, `*`, `/`, `//`, `%` and unary `+` or `-` without narrowing. Tag dispatch
reuses the native typed operations and their checked 64-bit integer, division and
exception behavior. Each operand evaluates once, left to right, before dispatch;
`None` raises `TypeError`. Results remain `int` or `float` according to the actual
operands; when both are possible the result is `int | float`, including when all
current calls happen to pass integers. Declare that result bound explicitly in
returns and mutable storage. Power and bitwise operations still require narrowing.
A union that also holds a str, a list or a dict takes the same operators by each
pair of member types ([operations on closed unions](#operations-on-closed-unions)).

`format(value, spec)` and f-string format specifications select the native member's
formatter after evaluating the value and specification once. Numeric and string
members retain their supported formats; `None` accepts only an empty specification.

Ordering comparisons (`<`, `<=`, `>`, `>=`) of numeric unions, and calls of builtin
functions with a scalar-union argument (`abs()`, `round()`, `int()`, `float()`, `min()` and
`max()` of values, `math` functions and others), use each member's native operation, chosen by
the tag. Each operand and argument is evaluated once, in CPython's order. Unions with a str
member order, add and call methods by the member too
([operations on closed unions](#operations-on-closed-unions)); lists of numeric union items
also order and sum, as described above, and so do lists of a union of numbers, a str, one list
type and one dict type. Recursive JSON-shaped types use the
[bounded recursive alias form](#recursive-value-aliases-prototype). Arbitrary `Any`,
runtime compilation and speculative type assumptions are out of scope.
Boxing may allocate; this feature expands supported programs and makes no performance
claim.

A `complex` member, as mypy's `int | bool | float | complex | str` holds one, narrows with
`isinstance()`; truth tests, `str()`, `repr()`, printing, `format()` and f-string
specifications, `==` and `!=` (across members, so `1 == 1+0j` is true), `+`, `-`, `*`, `/`
and `**` of numeric members, and `abs()` select its operations by the tag. Ordering, `hash()`,
other builtins, and the equality of containers that hold such a union require narrowing
first.

### Inferred unions

An unannotated location given values of several scalar types holds their union, as if it
were annotated with it: a local variable, a module global, a field that `__init__` types by
the value it assigns, and the return of a function without a return annotation. Each value
keeps its own type, as in CPython:

```python
def mean(xs):
    total = 0
    for x in xs:
        total += x
    return total / len(xs) if xs else None

def half(n: int):
    if n % 2 == 0:
        return n // 2
    return n / 2

print(mean([1.5, 2.5]), half(4), half(5))  # 2.0 2 2.5
```

`total` is an `int | float` here, which holds the int `0` and then floats, and `half()`
returns an `int | float`. So does a conditional expression whose arms are two of `int`,
`float` and `str`, where nothing expects a type (`return 1 if n == 0 else n / 2`); where an
annotation or a parameter expects one, each arm must have it
([test](../../tests/programs/inference/ifexp_scalar_union.py)). A tuple display that a `for`
loop or a comprehension steps through where it is written, `for obj in (Base(), Leap())` or
`for v in (1, 2.5, "x")`, is iterated as a list display of its items, whose types join as below;
a tuple held in a variable keeps its item types, and a loop over one of several is an error
([test](../../tests/programs/inference/tuple_display_loop.py),
[rejection](../../tests/errors/containers/tuple_variable_loop_mixed.py)). The members are `int`,
`float`, `bool` and `str`, with `None` ([optional values](#optional-values-and-narrowing)). Lists, and dicts of one key type, join
their items' types, and tuples of one length join item by item: the display
`[1, 2.5]` makes a `list[int | float]`, and `[("a", 1), ("b", 2.5)]` a
`list[tuple[str, int | float]]`. Rows of number literals, `[[1, 2], [2.5]]` or
`{"mon": [12, 15], "tue": [14, 18.5]}`, are lists of `int | float`, where the rest of the
function compiles so ([test](../../tests/programs/containers/number_rows.py),
[declined](../../tests/errors/containers/number_rows_declined.py)); a row that holds a variable
keeps the first row's type, and lists in other places do not join (`list[int]` is not a
`list[int | float]`). Tuples of other lengths join into a
[runtime-length tuple](#supported-types) of their items' one type, where it can hold them: a
function that returns `(n,)` or `()` returns a `tuple[int, ...]`, and `[("a", ()), ("b", (1,))]`
makes a `list[tuple[str, tuple[int, ...]]]` (each a new tuple, as
[conversions](compatibility.md#deviations-from-cpython) make; `(1,)` and `("a", "b")` do not join). A display whose items no inferred union holds, such as a
list or an object among scalars, is an error that names the two remedies: an annotation with
a [union that holds them](#mixed-scalar-and-container-unions), or the module's
[dynamic `Any`](../dynamic-any.md) opt-in. A list or dict whose items have a type already, from
its display or its first fill, joins a scalar of another type given later only for ints and
floats, in a local or module variable that holds a container of its own: one that a display or
comprehension of its binding made, that nothing else is given, and that no return or yield gives
back (`return sum(xs) / len(xs)` or `return xs[0]` gives back no container; `return xs`, a
conditional with it as an arm, a display holding it or a call given it may). Given a float where
it holds ints (`xs.append(2.5)` after `xs.append(1)`, `d[k] = d.get(k, 0) + 1.5`, `d[k] += 0.5`,
or `xs += [2.5]` and `xs.extend([2.5])` with number literals), or the reverse, it holds
`int | float` items, as if annotated so ([test](../../tests/programs/containers/items_join_int_float.py)). Where the program does not
compile that way, as where a later `range(xs[0])` takes no float, for a str beside numbers or a
field's container, and in a program where a module opts in to [promoting ints](../python-int.md)
(whose lists of ints hold them whole), the store is an error that names the union to annotate
the container with (`names: list[int | str] = ...`;
[rejection](../../tests/errors/containers/items_union_str.py),
[declined](../../tests/errors/containers/items_join_declined.py)), where the variable or field
holds a container of its own ([rejection](../../tests/errors/containers/items_union_alias.py)).
A module variable is not one of its own where a function, class or lambda of the module names
it, even as a local of its own.
A list made by a call of a function without a return
annotation, assigned where a list of joined items is kept or returned by a function that
returns one, makes that function return the joined list type, as a fresh result. So does a
method called on a variable (`ops.scale(u, 0.5)`, `self.scale(...)`) whose class no other
class derives from; where one does, the call may run either class's method, and the method
needs a return annotation.

The compiler finds a join where a value does not fit the type a location has so far, and
then compiles the program again with the union as that location's annotation, up to eight
times. A program without joins compiles once, as before. A chain that needs more passes, as
[nine globals](../../tests/errors/inference/join_pass_limit.py) each bound from the one before
and widened by its setter do ([eight fit](../../tests/programs/inference/join_pass_limit_fits.py)),
is an error at the first store left unjoined; it names the limit and the union to annotate the
location with. A template's function or class specialization joins its own locations:
`mean([1, 2])` keeps an `int` total, and only the specialization for a `list[float]` holds a
union. Annotated variables, parameters, constants and locations of other types do not join
(but a location annotated `float` that is [given an `int`](#int-values-in-float-locations)): a
value of a list type and a `str`, or objects of two classes, still need an annotation or are
rejected. A joined union supports the operations of an annotated one, so narrow it before
other operations; a global or a field is not narrowed by a test, as described above.

Where the only joins a function's body finds are its own unannotated locals, as with
`total` above or a local first assigned `None`, or its own inferred return, the compiler
compiles just that function again instead of the program. Joins of globals, fields and other
functions' returns, of locals in nested functions and generators or that a closure captures,
of a recursive function whose result a call already read, and of functions whose first attempt
compiled another function, class, closure or specialization still compile the program again.
In a program that opts in to [dynamic `Any`](../dynamic-any.md), so does a function whose
first attempt made a dispatcher, a boxed class or function, or another dynamic helper, or
stored an `Any` value in inferred storage. Either way, the result is that of the annotated
program.

### `int` values in `float` locations

A variable, a field or a return annotated `float` takes an `int` or a `bool`, as PEP 484
allows, and holds it unconverted, as CPython does. A location that is given one becomes an
`int | float` (with a `bool`, a `bool | float`), as if it were annotated so:

```python
from dataclasses import dataclass


@dataclass
class P:
    x: float
    y: float = 0

    def first(self) -> float:
        return self.x


p = P(3)
total: float = 0
print(p, p.x / 2, p.first(), P(0) == P(0.0), total)  # P(x=3, y=0) 1.5 3 True 0
```

This holds for module and local variables, for fields annotated in a class body (a
dataclass's and a `NamedTuple`'s too, with their defaults, `default_factory` results and the
arguments of the `__init__` they write) or at `self.x: float = ...` in `__init__`, for
annotated class attributes, and for functions and methods annotated `-> float`, whose callers
then take the union. Overrides of a method in a hierarchy all return it once one of them
does. A hand-written `__init__` given an `int` for a `float` parameter is
[compiled for it](#int-arguments-for-float-parameters), and the fields it fills join.
Tests: [dataclass fields](../../tests/programs/classes/float_field_int.py),
[their defaults](../../tests/programs/classes/float_field_factory.py),
[plain classes](../../tests/programs/classes/float_field_plain.py),
[a class template](../../tests/programs/classes/float_field_template.py),
[`NamedTuple` fields](../../tests/programs/classes/float_field_namedtuple.py),
[variables](../../tests/programs/numbers/float_var_int.py) and
[returns](../../tests/programs/numbers/float_return_int.py).

Only a store that would be an error widens a location: one that is given only floats keeps
the type `float` and its code. The compiler finds these stores as it finds
[inferred unions](#inferred-unions) and compiles the program again, so each annotated
location in a chain (a field, the method that returns it, the variable that takes the
result) costs one of the eight passes; past them, the store's error is reported.

The value is a [numeric union](#closed-scalar-unions): it prints, formats, compares and
hashes as its member does and supports `+`, `-`, `*`, `/`, `//` and `%`, and `isinstance()`
narrows a local that holds it. What a union does not support stays an error, such as `**`,
an item of a `list[float]` or a `Callable[..., float]`'s result; its message names where the
program first gave an `int` to a field, global or return annotated `float`. `float(x)`
there, or at the use, keeps a float. These keep the type `float` and reject an `int`: items
of containers and tuples (`list[float]`, `tuple[float, float]`), `float | None`, a class
attribute that only its value types (`scale = 1.5`), a store to a parameter, a property
setter's argument, a generator's yields, the result
of a special method (`__float__`) and of a function that C or CPython calls, and the
`__init__` parameters of a class template or an exception class. An `Any` value is checked
against the location's type where it is unboxed, as [dynamic `Any`](../dynamic-any.md)
describes: it does not widen the location. In a module that opts in to
[promoting ints](../python-int.md#storage-boundaries) the union's ints are 64-bit, and
arithmetic on it that could yield an `int` is rejected.

### Enum members in `int` and `str` locations

A member of an `IntEnum` or `IntFlag` class is also an `int` in CPython, and a `StrEnum`
member a `str`. Where `int` or `str` is annotated, such a member is held as it is, so its
class, `repr()`, `type()` and `isinstance()` stay CPython's:

```python
from enum import IntEnum


class Color(IntEnum):
    RED = 1


def bump(n: int) -> int:
    return n + 1


def same(n: int) -> int:
    return n


level: int = Color.RED
print(bump(Color.RED), repr(same(Color.RED)), repr(level), level + 1)  # 2 <Color.RED: 1> <Color.RED: 1> 2
```

A function with such a parameter is compiled for the member's class, as one with a `float`
parameter is [for an `int`](#int-arguments-for-float-parameters); its `-> int` or `-> str`
result is then what its returns give. A variable, a field or a return annotated `int` or `str`
that is given a member becomes an `int | Color` (or a `str | Shade`), as an
[`int` makes a `float` location](#int-values-in-float-locations) a union, in the same places
and passes. This holds for the same calls as for `float`, a hierarchy's methods and an
exception class's constructor among them
([methods](../../tests/programs/classes/enum_int_hierarchy.py),
[exceptions](../../tests/programs/exceptions/exc_init_enum_int.py)), and for a default value
that is a member (`pri: int = Pri.LO`), which a call that leaves the argument out passes as it
is ([test](../../tests/programs/classes/enum_int_default.py)). Tests:
[parameters](../../tests/programs/library/lib_enum_int_param.py),
[stores](../../tests/programs/library/lib_enum_int_store.py),
[records](../../tests/programs/library/lib_enum_int_records.py) and
[`StrEnum`](../../tests/programs/library/lib_enum_str_store.py).

The member then supports what its class supports here (see the [enum limits](../../lib/compatibility.md#enum)).
A `StrEnum` member has `str`'s operations, which give `str`s: a `str` on its left
concatenates its text (`"c:" + s`), and its methods, items, iteration and repetition read it
([test](../../tests/programs/classes/enum_str_member_ops.py)); slicing it and passing it where
a `str` is expected (`"x".find(s)`, `[s, "x"]`, `s in text`) are errors that name its `.value`.
A method of `int` or `str` it lacks is an error that names the call or the store, and so is a
method call on the union, which needs narrowing first. Its `.value` there compiles the code as
annotated. Items of containers (`list[int]`), a conditional expression of a member and an
`int`, unions such as `int | None` and the cases listed above for `float` still reject a
member ([test](../../tests/errors/library/lib_enum_int_list.py)), as does an
`object` or `Any` location, whose value would lose that the member is an `int`
([test](../../tests/errors/library/lib_enum_intenum_object_list.py)), and so does
an `int` location in a module that opts in to
[promoting ints](../python-int.md#storage-boundaries).

## Mixed scalar and container unions

Explicit unions may also combine scalar types with `list[T]` and `dict[K, V]`,
optionally including `None`. Their elements and values may themselves be unions:

```python
def count(value: int | str | list[int | str] | dict[str, int | str]) -> int:
    if isinstance(value, list):
        value.append("seen")
        return len(value)
    if isinstance(value, dict):
        return len(value)
    if isinstance(value, str):
        return len(value)
    return value

print(count([1, "event"]))
```

The tagged box holds the original container pointer. Narrowing returns that same
list or dictionary, so identity, aliases and mutations are preserved. The collector
traces the box and its container using existing allocation rules. Concrete values
keep their ordinary native representation; boxing occurs at a union boundary.

A fresh list/dict display or list/dict comprehension uses the expected union's single
matching container member, including empty displays. Existing mutable containers
remain invariant: `list[int]` cannot become `list[int | str]`, even through a union.
`isinstance(value, list)` cannot distinguish `list[int]` from `list[str]`; a union
containing both retains both members after that test and cannot be used as either
concrete list type.

These ordinary unions describe finite-depth JSON-shaped data. The
[recursive alias prototype](#recursive-value-aliases-prototype) additionally supports
`type Value = None | int | str | list[Value] | dict[str, Value]` with data depth
chosen at runtime. General `Any` is a [prototype](../dynamic-any.md) that a module opts in to.
Native class/file members
retain the separate reference-union restrictions below, and combine with scalar members only.

Truth tests, `bool()`, `str()`, `repr()`, printing and f-strings support these mixed
unions without narrowing, including nested containers and different list/dict
member types. Each operation dispatches to the original native value; truth tests
observe its current length, and formatting preserves the existing recursive
container representation guards. `format()` accepts an empty specification for
containers; a nonempty one raises the selected container's `TypeError`. A string
member uses string formatting, and a numeric member uses numeric formatting.

Equality and list membership, `count`, `index` and `remove` also work for finite
builtin value trees: scalars, lists, dictionaries and nested tuples. Each operand
retains its own descriptor, so `[1]` can equal `[1.0]` without interpreting integer
storage as floats. Separately boxing one container preserves its identity, including
when it is searched for inside another container; scalar boxes still do not create
numeric object identity. Fresh homogeneous search needles infer their own storage
type; heterogeneous displays still use explicitly declared element unions. Empty
or `None`-only displays retain context from an unambiguous declared member.

Dictionary equality keeps hashed lookup for matching key layouts. Different key
layouts compare keys pairwise, which can take quadratic time; ordinary string-keyed
JSON-shaped dictionaries use hashed lookup. User objects, files, functions and sets
inside mixed-value equality remain unsupported. Loops, method calls, arithmetic,
orderings and membership select the member's own operation
([below](#operations-on-closed-unions)). Container members are not
[inferred](#inferred-unions).

### Operations on closed unions

A union of scalars, lists and dictionaries, with or without `None`, performs an
operation by the member that its box's tag names, so JSON-shaped values need no
`isinstance()` for them:

```python
import json

doc = json.loads('{"rows": [{"id": 7, "tags": ["a", "b"]}, {"id": 8.5, "tags": []}]}')
total = 0.0
for row in doc["rows"]:
    total += row["id"] * 2
    row["tags"].append("seen")
    if "a" in row["tags"] and row["id"] < 8:
        print(row["tags"][0].upper(), int(row["id"]))  # A 7
print(total, len(doc["rows"]))  # 31.0 2
doc["count"] = 2
```

| Operation | Selected member | Another member raises |
| --- | --- | --- |
| `v[i]`, `v[i] = x`, `len(v)` | list, dict or str | `TypeError`, as below |
| `for x in v`, comprehensions, `enumerate()`, `zip()` | list items, dict keys, str characters | `TypeError: 'int' object is not iterable` |
| `for k, x in v.items()`, `keys()`, `values()` | the dict | `AttributeError` |
| `v.method(...)` | each member whose type has the method | `AttributeError: 'int' object has no attribute 'upper'` |
| `+ - * / // %`, unary `+ -`, `x += y`, `o[k] *= n` | each pair of types that has the operation | `TypeError: unsupported operand type(s) for +: 'int' and 'str'` |
| `< <= > >=`, `min()`, `max()`, `sorted()` | numbers with numbers, strs with strs, lists with lists (item by item) | `TypeError: '<' not supported between instances of 'str' and 'int'` |
| `sum()` of such values | the numbers | `TypeError: unsupported operand type(s) for +: 'int' and 'str'` |
| `x in v`, `x not in v` | list, dict or str | `TypeError: argument of type 'int' is not iterable` |
| `int(v)`, `float(v)`, `abs(v)`, `round(v)`, `ord(v)`, `chr(v)` | the types the builtin takes | the builtin's `TypeError` |

Each operand is evaluated once, in order, before the tags are read, and an
`AttributeError` is raised before a call's arguments are evaluated, as CPython looks
the method up first. `None` raises as any other member that lacks the operation does.
A result is the union of the selected members' results: `doc["n"] + 1` is an
`int | float`, and a loop's variable is the union of a list's items, a dict's keys and
`str`. A local that takes such a result becomes that union; `int(v)` or `float(v)`
gives one type. A loop steps through a list by index against its current length and
fails if a dict changes size, as those types' own loops do. `x += y` and `x *= n`
change a list in `x` in place, so another reference to it sees the new items, and
`o[k] op= y` evaluates `o` and `k` once.

What every member rejects stays an error: `x + "a"` for an `int | float` is rejected
as `int + str` is, and so is a method that no member has. A method that CPython's type
has and the compiler lacks, such as `str.translate()`, is rejected rather than raising
`AttributeError` for a str. `pop`, `index` and `count`, which a list shares with a dict
or a str, raise CPython's error for arguments the selected type does not take.

Narrowing is still needed for:

- orderings, and `min()`, `max()` and `sorted()` of the union's values, where the union holds
  two list types, two dict types, or a member that is no number, str, list or dict;
- `**`, bit operations and shifts;
- `reversed()`, `str.join()` of a union value, and `sum()` of the union's values where no
  member is a number;
- `is` where both operands may hold a number or a str (`held is rows` is compiled for a list
  `rows`: a number or str is never that list);
- methods of unions that hold two list types or two dict types, objects or tuples.

`value % number` takes the remainder of a number in `value`. A str there that holds no
conversion raises CPython's `TypeError: not all arguments converted during string
formatting`; one that holds a conversion raises `TypeError` too, where CPython formats
with it ([deviation](../../tests/deviations/union_percent_format.py)): a format string
computed at run time is not compiled. The fixtures are
`tests/programs/inference/union_value_loops.py`, `union_value_methods.py`,
`union_value_operators.py` and `union_value_inplace.py`, and
`tests/errors/inference/union_value_*.py`.

For an index, the value is evaluated first and the index, an `int`, a `bool` or a
`str`, once after it. A
member that cannot take the operation raises the error CPython raises for that object:
`'int' object is not subscriptable`, `list indices must be integers or slices, not str`,
`object of type 'float' has no len()` or `'str' object does not support item
assignment`. A dict whose keys have another type than the index raises `KeyError` on
a read. The result of an index is the union of the members' item types, which a
[recursive alias](#recursive-value-aliases-prototype) is itself, so chains such as
`doc["rows"][0]["id"]` keep one type. A display stored through a union takes that item
type, as one stored into a list or dict of the union does.

An item assigned at an index whose type the selected dict's keys do not have raises
`TypeError`, where CPython adds the key
([deviation](../../tests/deviations/union_store_key.py)): `value[0] = x` works for a
list in `value` and raises for a `dict[str, T]` there. Slices, a union that holds
objects or tuples, and other index types still need narrowing
([cases](../../tests/programs/inference/recursive_alias_index.py)).

A union may hold one `Callable[[...], R]` beside scalars, lists and dictionaries, for a
parameter that takes a value or a function that decides it:

```python
def passes(rule: bool | Callable[[str], bool], name: str) -> bool:
    if isinstance(rule, bool):
        return rule
    return rule(name)
```

A function, lambda or bound method becomes that member as it becomes a `Callable` variable's
value. `callable()` tells it from the other members and narrows as `isinstance()` does; a call
needs the narrowed value. A truth test takes any member, and a function is true. Printing and
`==` need narrowing first. `callable()` cannot tell two `Callable` types apart, so a union
holds one, and none beside classes or files.

A union may hold one tuple type beside scalars, lists and dictionaries, for a result that is
a value or a pair of it and a log:

```python
def repair(text: str, logging: bool = False) -> str | tuple[str, list[str]]:
    if logging:
        return text, []
    return text

result = repair("x", True)
if isinstance(result, tuple):
    value, log = result
```

The tuple is fixed (`tuple[A, B]`) or of any length (`tuple[T, ...]`), and a tuple display
where the union is expected takes that type, so an empty list among its items needs no
annotation. `isinstance(x, tuple)` narrows to it; an index, unpacking, a loop, arithmetic, an
ordering and a method call need the narrowed value. Truth, `len()`, `str()`, `repr()`,
printing, `==` and `!=` take any member ([cases](../../tests/programs/inference/union_tuple_member.py)).
`isinstance()` cannot tell two tuple types apart, so a union holds one, and none beside
classes or files. A tuple of promoting ints is no member.

## Native reference unions

Explicit unions can also hold up to four native class or `TextIO` types. This lets an
ordinary AOT/JIT-compiled function accept either a file or `io.StringIO`, or objects
from unrelated classes that implement the same method:

```python
from io import StringIO
from typing import TextIO

def read_character(stream: TextIO | StringIO) -> str:
    return stream.read(1)
```

A `typing.IO[str]` annotation accepts a native text file. When the program imports
the shipped `io` module, it denotes the same reference union as `TextIO | StringIO`
above, so `Optional[IO[str]]` can hold either stream or `None`. Without `io`,
the existing restrictions for `TextIO` apply, including its rejection of `None`.
Binary streams, `io.TextIOWrapper` objects and arbitrary file-like classes do not
belong to this bounded annotation.

Arguments, returns, fields, locals, list elements and dict values may use these
unions. A tagged box retains the original object or file pointer: passing through
storage preserves object identity, mutation and file position. The box and referenced
object remain reachable through normal GC roots. As with other Pystachy class types,
a union containing a class permits `None`; method calls on it raise `AttributeError`
before evaluating their arguments. A truth test of the union (`if u:`, `not u`, `and`, `or`,
`bool(u)`) is false for `None` and otherwise the object's own, by `__bool__` or else `__len__`,
and leaves out `None` where it holds.

Method calls dispatch on the union member and use ordinary native class dispatch
within that member's family. Every member must declare the requested method, and
all implementations must return the same static type. Positional and keyword
arguments run once; each selected method uses its own defaults. A subclass may be
stored under one base member, and an annotation leaves out a member derived from another,
whose type holds its objects: `Base | Child` and `datetime | date` are the base class, and
`Base | Child | Other` is `Base | Other`. `isinstance()` checks the actual subclass; narrowing to
a whole declared member is supported, while narrowing a base member to a subclass is not yet
implemented.

A union whose members all derive from one class is taken where that class is expected, as an
argument, a return value, an annotated variable, a field, a list's item or a dict's value: the
object it holds, the same object, or `None`. A tuple's item is not converted. Neither is a
variable that `isinstance(x, (A, B))` narrowed to a union: where it goes as the base class, its
function is compiled without that narrowing.

Reference unions cannot mix with exception types. Container members are limited to a
`list` or `dict` together with subclasses of that same container type, as described under
[subclasses of list and dict](#subclasses-of-list-and-dict); scalar members may join
ordinary reference unions, as [below](#objects-beside-scalars).
Callable fields, bound-method extraction and unpacked method arguments
are unsupported. Use a typed local for an empty-container argument that needs an
expected type. Field and property reads and stores dispatch on the member. A read of
an attribute a member lacks raises CPython's `AttributeError`; a store that would add
an attribute to a member's object is rejected, since a native layout has no instance
dictionary. `None`, frozen dataclasses and classes with only `__slots__` raise CPython's
errors. `is` and `is not` compare the objects themselves, `None` included. A tuple's `in`,
`count()` and `index()` find the same object first, then compare a member's object as an object
of its class compares, but for methods that cannot take the other object
([compatibility](compatibility.md#functions-and-object-identity)). Narrow a local to a member
before equality comparison, truth testing or formatting. Beside only objects, a `complex`
member makes a reference union, `complex | C`, whose `==` and `!=`, also in a tuple's
searches, compare member by member: complex numbers by value, an object by its class's
`__eq__`, else by identity. Containers remain
invariant, apart from inference at a fresh allocation of shared list/dict-subclass storage
described below; other reference unions are not [inferred](#inferred-unions). This adds deterministic
native execution, without profiles, an interpreter, runtime compilation or speculative
assumptions; boxing and dispatch have costs, so no performance improvement is claimed.

### Objects beside scalars

A union may hold `int`, `float`, `bool` and `str` members beside its class or file members,
as `int | Decimal`, `str | Path` and `TextIO | str` do. The four-member limit counts the
class and file members only. A `complex` member joins scalars in a
[closed scalar union](#closed-scalar-unions) or objects alone (`complex | C`), not both:
`int | complex | C` is rejected. The box, its tags and `isinstance()` narrowing are those of the
unions above, and such a union may hold `None` as any union with a class member may: after
`isinstance(value, Money)` is excluded, an `int | Money` is an `int | None`, so test the
scalar member (`isinstance(value, int)`) where an `int` is needed.

```python
def cents(value: int | Money) -> int:
    if isinstance(value, Money):
        return value.cents
    if isinstance(value, int):
        return value
    raise TypeError("no value")
```

Where every member has the operation, the value is used without narrowing, and the member
that the tag selects performs it:

- binary and unary arithmetic, an object's by its methods and by its reflected method for a
  number on its left; the result is the union of the members' results (`int | Money` plus a
  `Money` is a `Money` where both additions return one);
- `==`, `!=` and the orderings, an object's by its methods, with `None` for the other operand
  too, and a tuple's `in`, `count()` and `index()` by `==`; a number or `str` and an object
  whose class defines no `__eq__` are never equal;
- truth tests, `str()`, `repr()`, printing, f-strings and `format()`, an object's by its
  `__bool__`, `__str__`, `__repr__` and `__format__`;
- `int()`, `float()`, `abs()`, `round()`, `math.floor()` and the other builtin calls that
  take each member.

A `None` value raises CPython's `TypeError` there, or is `None`'s own text and truth. A `str`
member has no arithmetic to select, and members whose results have no union (two differently
typed tuples from `divmod()`) are rejected: narrow first. So are a method call, an attribute,
`callable()` where a member's class or one derived from
it defines `__call__`, and use as a set element, a dict key or in `sorted()`. `hash()` is its
member's, an object's by its class ([supported types](#supported-types)).
`is` and `is not` compare such a value with an object, as in `key.fileobj is sock` for a
`Socket | int` field: the same object or not, and never a number or str. Where both operands
may hold a number or str, as two `Socket | int` values may, `is` is rejected, because the
identity of two numbers is not modeled: narrow one operand to the class first.
A comparison method whose parameter is such a union (`other: Money | int`) takes each member.
No union with a class member is [inferred](#inferred-unions): annotate the variable, as in
`total: int | Money = 0`. [`sum()` of objects](semantics.md#sums-of-objects) returns one.
In a module that opts in to [promoting ints](../python-int.md#storage-boundaries), arithmetic
whose result would join an object with a promoting int is rejected, as its other closed unions
with one are; `sum()` of objects is not affected.

## Protocols and stored interfaces

A class whose base is `typing.Protocol` (or `Protocol[T, ...]`) is a stored interface.
A variable, field, parameter, result or container item annotated with it holds an object
of any class that defines the protocol's methods; the class does not name the protocol.
Unrelated classes then share one list, field and compiled consumer:

```python
class Shape(Protocol):
    def area(self) -> float: ...

class Square:
    def __init__(self, side: float) -> None:
        self.side = side

    def area(self) -> float:
        return self.side * self.side

shapes: list[Shape] = [Square(2.0), Circle(1.0)]  # Circle defines area() too
print(sum(s.area() for s in shapes))
```

Where a protocol is expected, a conditional expression may give objects of such classes
(`return Square(2.0) if big else Circle(1.0)` in a function that returns `Shape`): each arm's
object becomes the protocol's value ([test](../../tests/programs/classes/protocol_ifexp_arms.py)).

A protocol's methods and properties need annotated parameters and results. Calls through the
protocol pass and return these types for every implementation. An `async def` method returns
its coroutine, which `await` takes: each implementation's method is an `async def` with the same
result type ([test](../../tests/programs/generators/async_protocol_method.py)). A protocol method passes an
`object` argument as [`object` storage](#object-storage). Its implementations may annotate
that parameter with `object` or `Any`, or leave it unannotated
([test](../../tests/programs/classes/protocol_object_param_impls.py)). A narrower parameter
is a compilation error ([test](../../tests/errors/classes/protocol_object_param_narrow.py)).

For a field or `__getattr__` that supplies a callable, its corresponding `Callable` parameter
must also accept `object`. The supported builtin methods include `append` on `list[object]`,
list searches with the [usual limitations](#object-storage), and membership tests on tuples
and on dicts and sets with `int` or `object` keys
([test](../../tests/programs/classes/protocol_object_param_opaque.py)).
For example, `list[int].append` cannot store every value the protocol may pass
([test](../../tests/errors/classes/protocol_object_param_builtin.py)).

A method with a parameter or result annotated `Any` (unless the module opts in to
[dynamic `Any`](../dynamic-any.md)) or a `TypeVar` of the method alone cannot be called through
the protocol. The same limit applies to an `object` parameter in a `# pystachy: static` module.
`Protocol[T]` binds a type parameter for the protocol. Its body holds methods, properties, a
docstring, `pass` and `...`. The decorators `@runtime_checkable` and `@abstractmethod` are
accepted. Attribute members (`name: str`), `*args` and `**kwargs`, `__init__`, protocol
inheritance and naming a protocol as a
base (`class Square(Shape)`) are not supported. Such a protocol is an error where it is
declared in the main program, and where the program uses it in an imported module.

As in CPython, converting a value checks nothing: an implementation needs only the methods
that the program calls through the protocol. A called method that its class lacks, or whose
result does not convert to the protocol's result type, is a compilation error at the
conversion. So is one that takes the protocol's parameters otherwise: a call through the
protocol binds its arguments to the protocol's parameters, where CPython binds them to the
implementation's own. Each called method (an override in a subclass too) takes them in the
same places, with the same literal defaults where the protocol has defaults; extra trailing
parameters need defaults. Where a call may pass one by keyword, the method takes it under the
protocol's name and not positional-only; a positional-only parameter of the protocol (before
`/`) takes the method's parameter in its place under any name
([test](../../tests/programs/classes/protocol_signature.py)). A builtin type's method, and an
inherited one of a class that derives from a builtin, take them only if they are
positional-only (before `/`) and have no defaults. A method that a class implements by a
callable field, a property or `__getattr__` is read when a call through the protocol runs,
after the call's arguments, where CPython reads it before them. That matches CPython for a call
without arguments, and for a field or `__getattr__` where each argument is a constant or a
variable that is bound where it is read and that no inner function assigns: the function's
own, or for a field also a global variable or function
([test](../../tests/programs/classes/protocol_callable_args.py)). Other arguments,
including stars, make such a call a compilation error ([test](../../tests/errors/classes/protocol_field_lookup.py)).
The same applies to a keyword argument or an omitted default for `__getattr__`, since
the table passes the protocol's arguments by position
([test](../../tests/errors/classes/protocol_getattr_default.py)). Reading the method as
a value (`m = p.f`) runs the getter or `__getattr__` at the read, even when `m` is never
called ([test](../../tests/programs/classes/protocol_method_read.py)). If only a subclass
provides the attribute, a read through an ordinary base class uses the object's actual
class and raises `AttributeError` where the attribute is missing
([test](../../tests/programs/classes/protocol_derived_read.py)). For a callable field,
a property or `__getattr__`, using the same protocol method both as a value and
in a call is generally unsupported. The bound method retains the receiver, so a later
call could read a different callable
([test](../../tests/errors/classes/protocol_property_method.py)).

To use the result of `p.f`, every implementation of the protocol must supply a known
callable when the lookup succeeds. The compiler rejects an
[optional callable](../../tests/errors/classes/protocol_value_optional.py) or a non-callable
value supplied by a [field](../../tests/errors/classes/protocol_value_field.py),
[property](../../tests/errors/classes/protocol_value_getter.py) or
[`__getattr__`](../../tests/errors/classes/protocol_value_hook.py). Even a test like
`callable(m)` would otherwise see a bound method in place of the actual value.

A [discarded read](../../tests/programs/classes/protocol_value_discard.py) performs the
lookup without requiring a callable. This covers standalone reads, including
[`p.__bool__`](../../tests/programs/classes/protocol_bool_discard.py), and reads from a
protocol variable into fresh locals whose only uses are
[consecutive copies](../../tests/programs/classes/protocol_bool_copies.py) into other
fresh locals in the same block.

The exception for later calls is `m = p.__bool__` with signature `() -> bool`. This read
captures the object's actual `Callable[[], bool]`, so `m()` uses the original callable even
after an assignment to the field ([test](../../tests/programs/classes/protocol_bool_capture.py)).
Any use that needs this capture requires that signature. For example, an integer in the field prevents
capturing it for a [direct call](../../tests/errors/classes/protocol_bool_noncallable.py)
or [a call through a copy](../../tests/errors/classes/protocol_bool_alias_call.py).

An explicit call such as `p.__getitem__(i)` follows the same attribute lookup rules.
Operators look up the method on the class. When only a callable field or `__getattr__`
supplies it, indexing, item assignment and deletion, calling the object, `len()`, `abs()`
and unary `+`, `-`, `~` raise `TypeError` after evaluating their operands
([indexing](../../tests/programs/classes/protocol_special_lookup.py),
[unary operations](../../tests/programs/classes/protocol_special_unary.py)).
Other such operations, or ones with a possible subclass implementation, can be a
compilation error ([test](../../tests/errors/classes/protocol_special_fallback.py)).
A `list` or `dict` subclass or a named tuple inherits its base's iteration
([test](../../tests/programs/classes/protocol_iter_inherited.py)). An instance field can
shadow `p.__iter__()` while `iter(p)` still uses the inherited method
([test](../../tests/programs/classes/protocol_iter_shadow.py)).
Truth tests, `str()` and `repr()` keep their ordinary fallbacks
([test](../../tests/programs/classes/protocol_getattr_implicit.py)). An explicit comparison method
call (`p.__eq__(x)`) through a protocol that a builtin type implements needs a parameter of the
builtin's own kind, as the builtin's method returns `NotImplemented` for another
([test](../../tests/errors/classes/protocol_builtin_compare.py)); an explicit `p.__bool__()`
calls the object's `__bool__`, with CPython's `AttributeError` where it has none
([test](../../tests/programs/classes/protocol_explicit_bool.py)). Calling a method through the
protocol class itself (`P.m(p)`) is a compilation error, as CPython runs the protocol's own
body there ([test](../../tests/errors/classes/protocol_class_call.py)). Operator methods
(`__getitem__`, `__contains__`, ...) take their arguments by position, so their parameter names do not count,
and an explicit call of one through a protocol passes no keyword arguments. A method read
from a protocol value (`m = s.area`) is called there or later
([test](../../tests/programs/classes/protocol_method_value.py)) and taken as it is by `map()`,
`filter()` and a `key=` argument. Except for the captured `__bool__` above, `==` and `!=`
of it, and its conversion to `object`, `Any`
or a `Callable` (a `Callable` variable or parameter), are compilation errors: it is bound to
the protocol's value, where CPython binds it to the object, whose identity its equality
compares. A lambda that calls it (`lambda x: s.scale(x)`) converts, and compares by identity
as in CPython.

`Protocol[T]` names one interface for each binding, so `Cell[int]` and `Cell[str]`
are distinct types. In a protocol's methods, `Iterator[X]` and `Iterable[X]` annotate stored
interfaces too: a `def __iter__(self) -> Iterator[int]` accepts lists, tuples, ranges,
dictionaries, sets, generators and objects with `__iter__` alike
([test](../../tests/programs/classes/protocol_iterable.py)).

A class body's field declared `Iterable[X]` (`span: Iterable[int]`), also
through a type alias of its module, assigned or declared
([spellings](../../tests/programs/classes/class_iterable_field_alias.py),
[`TypeAlias`](../../tests/programs/classes/class_iterable_field_alias_string.py),
[`type`](../../tests/programs/classes/class_iterable_field_type_statement.py),
[bound later](../../tests/programs/classes/class_iterable_field_forward_alias.py)), or of
another module
([rebound](../../tests/programs/classes/class_iterable_field_module_alias.py),
[imported](../../tests/programs/classes/class_iterable_field_from_alias.py),
[qualified](../../tests/programs/classes/class_iterable_field_qualified_alias.py),
[chained](../../tests/programs/classes/class_iterable_field_chained_alias.py)), holds the same
stored interface: the object stored, not a copy, whatever its type
([test](../../tests/programs/classes/class_iterable_field.py)). The `Iterable` parameters of
that class's `__init__`, and of a subclass's, take the interface too, so the class is no
[class template](#class-templates-and-generic-classes), annotations can name it and it keeps its base
([inheritance](../../tests/programs/classes/class_iterable_field_inherit.py),
[bases](../../tests/programs/classes/class_iterable_field_base.py),
[secondary bases](../../tests/programs/classes/class_iterable_field_secondary.py),
[imported](../../tests/programs/classes/class_iterable_field_import.py)). Such a field was an
unsupported annotation, so it is read this way only in a second compilation, which a program
that declares one and was rejected gets: a program that compiled is compiled once, as
before, including one that leaves an imported class with such a field unused. The second
compilation reports its own errors. A dataclass, a `NamedTuple`, a generic class, an exception
class and a class that derives from a builtin type keep the earlier rule. So do an
`Iterable[Any]` field and an `Iterator[X]` field, which holds a generator. As for a
protocol's value, `isinstance()` with a builtin class and `type()` of the field's value are
compilation errors. So are an empty `()` or `[]` stored without an item type, `a or b` whose
operands have different types (annotate the parameter as the field), and an `Any` value
stored into the field.

A protocol's value is its object, whose class only the run time knows: these operations run
as the object's class runs them, each by an entry of the object's table that compiles the
operation for its implementation.

- `is` and `is not` compare the objects;
- `str()`, `repr()`, printing, f-strings, `format()` and truth tests use the object's
  `__str__`, `__repr__`, `__format__` and `__bool__` (or `__len__`);
- `==` and `!=` with a value of any type compare the object as CPython does: its class's
  method, then the other operand's reflected one, then identity, where a class defines no
  `__eq__` (a protocol's value on the other side is its object in turn);
- `in` and `not in` ask the object where the protocol declares `__iter__` and no
  `__contains__`, as an `Iterable[X]` field or result does: a `str` answers with its
  substring test, an object with its class's `__contains__`, and a set or dict whose keys
  have `x`'s type with its lookup. Any other object is iterated, each item compared by
  identity and then `==`, and an iterator keeps the items after the first match
  ([strings](../../tests/programs/classes/class_iterable_field_in_str.py),
  [`__contains__`](../../tests/programs/classes/class_iterable_field_in_contains.py),
  [builtin containers](../../tests/programs/classes/class_iterable_field_in_builtins.py),
  [results](../../tests/programs/classes/protocol_iterable_in.py),
  [iterators](../../tests/programs/classes/protocol_iterator_in.py)). A `__contains__`
  is called with an `x` that its parameter takes. Any other `x` is compared with the
  object's items instead
  ([test](../../tests/programs/classes/class_iterable_field_in_other.py)), a
  [deviation](compatibility.md#functions-and-object-identity) where the method disagrees
  with them;
- `hash()` is the object's, also inside a tuple, with CPython's `TypeError` for an
  unhashable class. For a list, dict or mutable set, [calling `p.__hash__()`](../../tests/programs/classes/protocol_explicit_hash.py)
  raises `TypeError` because the attribute is `None`.
- `isinstance(x, C)` with classes of the program (or a tuple of them) tests the object's
  class. Naming one class narrows a local, a parameter or an attribute to `C` where the
  test holds ([test](../../tests/programs/classes/protocol_narrowing.py)). A single
  [local or parameter](../../tests/programs/classes/protocol_isinstance_local.py)
  of type `type[C]` tests the class it holds at run time without narrowing `x`.

A value that is `None` stays `None`, and each operation then is `None`'s. Any two
implementations may meet at run time, so `==` and `!=` are compiled for each pair of them, as
[objects of two classes compare](semantics.md#object-protocols): plain classes, dataclasses,
NamedTuples and builtin values need nothing
([tests](../../tests/programs/classes/protocol_equality_pairs.py),
[records](../../tests/programs/classes/protocol_equality_records.py)). An implementation whose
`__eq__` is annotated to take only its own class (`other: "Money"`), which CPython would call
with any object, rejects the comparison of the protocol's values: annotate `other: object` and
test it with `isinstance()`. So does an implementation of a library class or an exception class
that has no method for another implementation.
Orderings, dict keys and set elements, searches and sorts of containers of protocol values
(`in` a list, `count()`, `index()`, `sort()`, `min()`, `max()`), `id()`, `type()` and other
reflection, `isinstance()` with a builtin type and class patterns are compilation errors.
Converting one protocol's value to another protocol, and to or from a dynamic `Any` value, is
not supported. A union's value converts once narrowed to one class; functions and `Callable`
values are not implementations (annotate a callback with `Callable[[A], R]` rather than a
protocol with `__call__`).

Protocol-annotated parameters take protocol values: a call with a `Square` converts it. To
specialize a function for each argument's class instead, leave the parameter unannotated or
annotate it with a `TypeVar` whose bound is the protocol's name as a string.

A call of a protocol's method passes its arguments as the protocol's parameters declare them,
which every implementation's table entry takes: an `int` or `bool` for a `float` parameter,
or an enum member for an `int` or `str` one, is a compilation error, where CPython passes it
on as it is. Convert it first (`float(n)`, `Color.RED.value`)
([test](../../tests/programs/classes/protocol_numeric_args.py)).

Where iterators of distinct types with one item type meet, and no other join applies, the
location holds the stored interface `Iterator[T]`, which programs did not compile before: a
list or dict display, a conditional expression, a function's returns, or a variable or field
assigned more than once (`self.it = iter(xs)`, then `self.it = gen()`), also where an
`Iterator[T]` annotation names it. `next()`, `iter()`, loops and the other consumers advance
the object itself ([tests](../../tests/programs/generators/iterator_join_display.py)).
Iterators of one type keep that type, and those of a class and its subclass meet as the base
class ([test](../../tests/programs/generators/iterator_join_base.py)). A list that `append()`
fills takes its first item's type, as for other types: annotate its items with a protocol to
hold several kinds. In a module that opts in to [promoting ints](../python-int.md), iterators
of ints and of promoting ints meet as `Iterator[int]` of promoting ints
([test](../../tests/programs/generators/iterator_join_python_int.py)). In one that opts in to
[dynamic `Any`](../dynamic-any.md), a list or dict display keeps its `Any` items, and the
other locations hold `Iterator[T]`
([test](../../tests/programs/generators/iterator_join_dynamic.py)).

A protocol value is a pointer to an immutable 16-byte box of a method table and the object,
so a conversion allocates one box. The program has one constant table for each pair of
implementation type and protocol; a call loads the table's entry and calls it indirectly with
the object. Entries are compiled only for operations that the program calls, the comparisons,
hashes, formats and class tests above among them ([internals](../internals.md#interface-values)).

## Function and method templates

A module-level function with an unannotated parameter is a template, compiled once for
each argument type combination that calls it. Annotated parameters keep their declared
types; the first value-returning statement determines an inferred return type. An
`Iterator[T]` or `Iterable[T]` annotation counts as none, an iterator's type being its class
([iterators](semantics.md#iterators)).
An ordinary function or method with fully annotated parameters, including one with no
arguments, uses the same inference when it has no return annotation and returns a value.
This also applies to `-> Any`: it requests inference, not a dynamic return value (but in a
module that opts in to [dynamic `Any`](../dynamic-any.md)).
A function that calls itself before a return statement has decided what it returns takes
the type of its returns that do not depend on the recursion: its base case, or the arm of a
conditional expression that does not recurse (`return n if n < 2 else fib(n - 1) + fib(n - 2)`).
Those values must have one type, read only variables whose types are known at the recursive
call, and none may be `None`; the function must end in a return on every path. Through
another function of its module (mutual recursion), only literal values count. A function
whose every return returns `None`, or what its own call returns, returns `None`
([test](../../tests/programs/inference/recursion_void_returns.py)). One whose every return is
arithmetic on its own calls and an operand that calls none of them, with its base case an empty
iteration (`return 1 + sum(count(k) for k in n.kids)`), returns what that operand combined with
itself gives (an int here; `[n.v] + [...]` a list), a number for any arithmetic and a str or a
container only for `+`, where compiling it so gives exactly that type at each return; otherwise,
as through another function of its module, the error stays
([test](../../tests/programs/inference/recursion_own_calls.py),
[rejection](../../tests/errors/inference/recursion_own_calls_mismatch.py)). The first
return compiled keeps to that type, as for an annotation. A generator function that
delegates to itself before its first yield takes its items' type from its other yields the
same way ([tests](../../tests/programs/inference/recursion_base_after.py),
[generator](../../tests/programs/generators/gen_recursive_first.py),
[rejection](../../tests/errors/inference/recursion_none_base.py)). Otherwise its recursive
calls can retain the existing `None` signature, and value-returning recursion before a result
type is known requires an explicit return annotation. The error names that annotation where
the other returns show it: the union of their types, with `None` where one returns `None` or
the function may end without a return (`-> int | None`). Each recursive return must return the
call's value, or the result of arithmetic on it and an int or a float that the union holds
([remedies applied](../../tests/programs/containers/items_union_remedies.py)).
Unsupported code becomes an error when that specialization needs it; syntax errors are
checked regardless of use.

```python
def double(value):
    return value + value

print(double(7))
print(double("hi"))
```

Type-dependent tests such as `isinstance(x, T)`, `hasattr(x, "name")`, tests against `None`,
and comparisons of fixed tuple or `**kwargs` length with an integer constant can eliminate
branches during compilation. Only reachable branches are compiled. `isinstance()` still
looks up its class names at runtime, so a class not yet defined can raise `NameError`.
`isinstance(f, type)` is true for a builtin class passed as a value, such as `int`, and false
for functions and `Callable` values.
Tests against `None` respect user-defined equality rather than replacing it with an identity test.
An object argument is known not to be `None` when it is a new object, or after a statement of
the function's body `if not callable(p): raise ...` (or `return`) for a parameter `p` it never
assigns; its class then decides `isinstance(p, C)`, including where a constructor's fields
get their types.

A parameter passed as `None` can be reinitialized with a statically determined type,
including `if value is None: value = default` when the specialization resolves that branch.
Assignments that require incompatible types across runtime branches or loops are rejected.
A `while` test that reads such a parameter before a `:=` in the test gives it a value reads
`None` on the first pass and that value on later ones, which run a second copy of the test
([test](../../tests/programs/language/walrus_none_while_again.py)). The loop's body follows
either copy, so it knows only what both leave
([stored types](../../tests/programs/language/walrus_none_while_facts.py),
[attributes](../../tests/programs/language/walrus_none_while_attribute.py)).
The second copy is rejected where it sets the parameter back to `None`
([error](../../tests/errors/language/walrus_none_while_cleared.py)), gives it a value of
another type ([error](../../tests/errors/language/walrus_none_while_type.py)) or gives
another such parameter its first value
([error](../../tests/errors/language/walrus_none_while_other.py)): annotate the parameter.
A test that reads the parameter only after its `:=`, and one whose loop body always ends in
`break`, `return` or `raise`, has one copy
([test](../../tests/programs/language/walrus_none_while.py)).
A template returning objects or optional values returns `None`
when it falls through; a template that always raises can use the result type expected by
its caller.

Ordinary methods with unannotated parameters, `*args` or `**kwargs` also specialize, excluding
`self` or `cls`. A parameter annotated `object` is such a parameter too, as in
`def __eq__(self, other: object) -> bool`, which `isinstance()` narrows; a class template's
`__init__` can take one too. Other non-template methods cannot. The supported binary operator, comparison, `__call__`,
`__getitem__`, `__setitem__`, `__delitem__`, `__contains__`, `__round__`, `__divmod__`, `__rdivmod__` and
`__rpow__` methods can be templates.
`__iter__` and `__next__` also infer omitted return annotations; other special methods require
concrete annotations. `__init__` is handled by class specialization below. A template method cannot change a field's
established type, and comparison methods must return `bool`.

Function annotations mentioning a module-level `TypeVar` or `TypeVarTuple` (also one
from-imported from another module), or a PEP 695 function type parameter
(`def identity[T](value: T) -> T`), make those parts of the signature inferred. Generic classes bind their type variables differently, as described below.
A `TypeVar`'s bound and constraints (`TypeVar("F", bound=FunctionLike)`,
`TypeVar("S", int, str)`) are not checked: the arguments' types bind the variable. CPython
evaluates them when the assignment runs, and Pystachy, which does not, accepts only what surely
evaluates without error there: classes, type aliases, other TypeVars, typing's types, their
subscripts and `|` of them, `None`, constants and strings (a string bound is a forward
reference). The names they read must be bound by then. A variable or a class's attribute there is
rejected, as are the errors CPython raises: `List[Union]`, `Set[int, str]`, a tuple as a bound.
When a local annotation or an otherwise-unbound stored callable needs a type
variable, the compiler can match a specialization's argument types to its saved
annotations. It retains consistent bindings for local annotations and nested
functions. For example, `def adapt(source: Iterable[T])` can define an
`advance() -> T` closure and store it as `Callable[[], T]`. The source still
specializes on its concrete representation. Matching does not enforce the erased
outer parameter or return annotations; an explicit local or stored-callable
annotation establishes its own contract. Conflicting or unavailable bindings do
not supply a type for such a contract. Bindings belong to each specialization and
are captured where a nested function is defined, independently of its later caller.

An explicit destination can also guide a fresh generic result. If a factory
declares `-> Wrapper[T]` and its caller requests `Wrapper[int]`, that result
context can reach a returned constructor or forwarding call, including a simple
local chain that retains a fresh result. The context is part of the function's
specialization key. Argument bindings keep their concrete types, and returning
an existing object keeps its established representation. This matters when a
stored callback's interface has a different integer representation from its
source; see [promoting integer callable boundaries](../python-int.md#callable-boundaries).

A PEP 695 function's `**P` and `*Ts` are such type parameters too, also in its nested defs:
`def logged[**P, R](fn: Callable[P, R]) -> Callable[P, R]` may return a nested
`def wrapper(*args: P.args, **kwargs: P.kwargs) -> R` that forwards them (also with
`Concatenate[int, P]`). A module-level `ParamSpec` is unsupported.

`typing.Any` in a parameter or return annotation, also inside another type such as `list[Any]`,
`Mapping[str, Any]`, `Callable[..., Any]` or `Any | None`, makes that part of the signature
inferred in the same way. This applies to functions, nested functions and methods that may be
templates, also under `from __future__ import annotations`. A parameter takes its argument's
type, and `*args: Any` or `**kwargs: Any` those of each call's arguments; a return is inferred
as an unannotated one is. Values keep their concrete types and are not boxed: a `list[Any]`
parameter given a `list[int]` cannot append a `str`, and a function annotated `-> Any` returns
one type for each specialization. An initialized module or local variable whose annotation
mentions `Any` is inferred as if unannotated: `x: Any = 5`, `xs: list[Any] = []` followed by
`xs.append(1)`, and `b: Box[Any] = Box(1)` use the existing assignment inference. This erases
the whole annotation, including any concrete parts. The same straight-line local retyping
and branch, loop and global type restrictions apply as for unannotated variables. A variable
declared without an initializer still needs a concrete annotation. A class template's
`__init__` parameters can also mention `Any`, with its fields inferred from the constructor's
arguments as described below. Non-generator `__iter__` and `__next__` methods also infer
returns annotated with `Any`, including `Iterator[Any]`; the iterator and its items still
have concrete types. `Any` remains unsupported in field annotations, `__init__` returns,
properties and special-method signatures outside these supported cases.

For a generator function, `Any` in `Generator[Y, S, R]`'s yield type `Y` or return type `R`
infers only that channel; the other concrete types still apply. `Iterator[Any]` and
`Iterable[Any]` infer yielded items and still require no return value. The send type `S`
cannot contain `Any`: annotate it with a concrete type that accepts `None`, such as
`str | None`. Its native layout must be known when the generator is compiled, before
future `send()` calls. A yielding `__iter__` method can also use `Iterator[Any]`.

### `int` arguments for `float` parameters

A parameter annotated `float` takes an `int` or `bool` argument as PEP 484 allows and as
CPython passes it: unconverted. The function or method is compiled again for that argument,
as if the parameter had no annotation, so its body reads the `int`:

```python
def half(x: float) -> float:
    return x / 2


def keep(x: float) -> float:
    return x


print(half(3), keep(3), keep(3.0))  # 1.5 3 3.0
```

Where the return annotation is `float`, that compilation infers its result from its returns,
so `keep(3)` is the `int` `3`. It has a template's limits: an augmented or conditional store
of a `float` to the parameter, a store of the `int` into a `list[float]` and a first return
statement that joins the `int` with a recursive call's result are errors, which name the call
and the parameter. A recursive call before the first return statement is taken to return the
annotation's `float`; where the function then returns the `int`, it is compiled again
returning it, so the call's result is that `int`
([test](../../tests/programs/numbers/int_for_float_recursive_use.py); a list subclass for a
`list[float]` parameter likewise,
[test](../../tests/programs/classes/builtin_subclass_recursive_result.py)).
Pass a `float` to compile the function as annotated. An `int | float` argument,
as a `float` field that was [given an `int`](#int-values-in-float-locations) is, compiles
the function for the union in the same way.

The body then computes with `int` operations where CPython's does, and they follow the
[`int` deviations](compatibility.md#numbers): a result past 64 bits raises `OverflowError`,
unless the module opts in to [promoting ints](../python-int.md), and `int ** negative int`
raises `ValueError`, where CPython returns the exact `int` or a `float`. Earlier releases
rejected such calls at compile time
([deviation](../../tests/deviations/int_for_float_int_ops.py)). A `float` argument, as in
`10.0`, computes in floats.

This applies to direct calls of module-level functions, of ordinary methods, of static and
class methods (`C.m(1)`, `obj.m(1)`, `cls.m(1)`, inherited too,
[test](../../tests/programs/numbers/int_for_float_static_method.py)) and of hand-written
constructors, an exception class's included, whose fields then hold the `int` too.
A method of an inheritance hierarchy is compiled so for each override that the object's class
selects, inherited or its own ([test](../../tests/programs/numbers/int_for_float_override.py)).
A default value that is an `int` or a `bool` (`x: float = 1`, or a global's `int`) is kept so
too, where a call leaves the argument out
([test](../../tests/programs/numbers/int_for_float_default.py)).
Other special methods, properties, closures, generators, cached functions, `*args`,
methods and constructors of class templates, values called through a `Callable` and methods
called through a [protocol's value](#protocols-and-stored-interfaces) keep the annotated type
and reject the `int`, as container items do.

### Variadic arguments

`*args` is a fixed tuple for each call. Iterating a nonempty tuple requires one item type.
Tuple arguments and list or tuple displays can be unpacked into any callable:
`fn(*args)` or `fn(*[a, b])`. `print()` additionally accepts a list, string or dict through `*`.
In dynamic-`Any` modules, a callable held in `Any` also accepts
[runtime argument packs](../dynamic-any.md#runtime-argument-unpacking) for fixed signatures.

A pack whose length only the run time knows (a list, a `tuple[T, ...]`, a range, a str, a dict's
keys, a set, a generator, a `bytes` (its ints), or an object whose class defines `__iter__`, as a
`bytearray` does) can be unpacked into a function, lambda, closure, bound method,
an object's method or an ordinary class's constructor: `f(*xs)`, `f(0, *xs, k=v)`,
`obj.m(*xs)`, `Point(*coords)`. The arguments are evaluated first, in order: each pack is
taken where it stands, except a sole one, which is taken once the keyword arguments are
evaluated, as CPython takes it. The items then fill the positional parameters, and a count
that the signature does not take raises CPython's `TypeError` at the call (a missing argument,
too many, a keyword given twice); a callee with `*args` receives the items past its positional
parameters as a `tuple[T, ...]`, whose item type must be one a
[runtime-length tuple](#supported-types) holds; an `*args: object` receives them as object
values, of any type that can be one (a mutable item stays the same object). The calls with each count compile apart and must
return one type. `max(*xs)` and `min(*xs)` take the items as CPython's do, for items that are
numbers, strs or objects of classes that do not iterate.

`zip(*rows)` of a run-time number of rows, which are lists, strs or tuples of one item type,
is supported where `zip()` is: as a for loop's or a comprehension's iterable, the first
iterable of a generator expression, and the argument of a consumer (`[sum(c) for c in
zip(*m)]`, `list(zip(*m))`). Its items are runtime-length tuples, made by lib's
`_pystachy_zip` generator from a new list of the rows taken at the call. `a, b = zip(*pairs)`
unpacks the columns into names, also of rows that are tuples of different item types, with
CPython's `ValueError` where the rows are empty or the counts differ. Unpacking a run-time
pack into a builtin other than `print()`, `max()`, `min()` and `zip()`, or into a decorated
function or a property, remains unsupported.

`**kwargs` has a fixed set of keyword names and value types for each call. It supports
indexing, `get()`, membership, length, truth tests, iteration and `keys()`. If its values
share one type, it also supports `values()`, `items()` and `dict(kwargs)`; otherwise indexing
or `get()` by a variable name gives the union of their types, and a list comprehension or
`str.join()` over `items()` or `values()` compiles item by item. Mutating it is
rejected; make a dict copy first. `fn(**kwargs)` forwards it, and a dict display with string
keys can also supply keyword arguments. `{**kwargs, "name": value, **other}` merges records
as a dict does: a name keeps its first place and takes its last value. Arbitrary runtime
dict expansion is supported only through that dynamic fixed-signature call path.

A fixed tuple indexed by a variable gives the item there, typed as the union of the items'
types (a tuple of one item type gives that type), and raises CPython's `IndexError` past
either end. A list comprehension or `str.join()` over a tuple variable or field whose items
have different types, and `tuple()` of a generator expression over any fixed tuple, compile
once per item, after evaluating the tuple.

For an empty variadic tuple or kwargs record, loops over items can compile when the
element type is supplied by the parameter annotation. In particular, an empty
`kwargs.values()` or `kwargs.items()` loop must use the original annotated `**kwargs: T`
parameter, rather than an alias.

Arguments are evaluated in CPython's order: the callable first, then positional and starred
arguments, then keyword arguments. Multiple positional groups expand in order; a sole
`*args` iterable is consumed after keyword evaluation.

### Contextual template results

An empty list, dict or set returned by a template can get its type from a later fill or return,
or from its caller's annotation, argument type or other expected context. If none supplies a
type, the fallback is `list[int]`, `dict[int, int]` or `set[int]`. A resulting type error identifies the
guess; annotate the receiving value to provide the intended type.
This also applies to direct `return []`, `return {}` and `return set()` results. Direct list
and dict empties can share an open-result specialization across caller container types.
Direct forwarding wrappers (`return empty(n)`) retain that result context, including through
multiple wrappers. When a forwarded empty result joins `None`, its caller context or the
same fallback supplies the optional container's layout. A recursive call may consume an
empty result before later inference only when that inference preserves the consumed layout.
A function in the cycle that returns such a call's result unchanged (`b` with `return a(n)`)
keeps it open: a use of what `b` returns consumes `a`'s layout in the same way, and once `a`
has its type, `b` returns that type.
A caller can also type fresh returned list, dict, set and tuple displays,
including homogeneous or nested displays and calls inside their items:

```python
def pair(a, b):
    return [a, b]

values: list[int | float] = pair(1, 2.5)
integers: list[int | float] = pair(1, 2)
```

Such contextual results specialize for both argument types and result context; scalar values
retain their original types. Fresh return branches can use the same explicitly named element
union; returns of other scalar types [join](#inferred-unions). Stored mutable containers and
declared function results are never widened. Context follows direct displays and calls;
other operations retain their existing inference. A comparison's context is a hint: an
incompatible fresh display keeps its own element types, preserving exact integer comparisons.

A template consisting of simple local assignments and a final return may assign a fresh
display or call to a local and return it, with up to 32 single-assignment aliases. Each alias
may only be read by the next alias or the final return. Mutations, escapes, captures,
reassignments, annotated locals and control flow retain their existing inference rules;
stored parameters, fields and globals are never widened.
User method calls, bound method values and callable fields retain the same expected result context.
A union context supplies a list or dict result's type when exactly one member has the same
container kind; ambiguous contexts retain the fallback above.

A mixed scalar list display has the [union](#inferred-unions) of its items' types, as the
annotation `xs: list[int | float] = [1, 2.5]` gives it, also within tuple fields:
`[("a", 1), ("b", 2.5)]` is a `list[tuple[str, int | float]]`.
The values keep their types; integers are not converted to floats.

### Results chosen by literal arguments

A function without a return annotation may return values of types that no union joins, such
as a `str` and a tuple, where a parameter's literal argument decides which returns run. The
function then compiles once for each literal its calls pass, and each instance has the return
type of the returns that literal reaches, as an `@overload` with `Literal[...]` parameters
describes it to a type checker (overload stubs change nothing here):

```python
def repair(s: str, logging: bool = False):
    fixed = s.strip()
    if logging:
        return fixed, ["stripped"]
    return fixed


print(repair(" a "))                        # a str
value, log = repair(" b ", logging=True)    # a tuple
```

Such a parameter, a **selector**, is one that an `if`, `elif`, `while`, assertion or
conditional expression of the body tests and that the body never binds again (by an
assignment, `del`, an import or a nested function's `nonlocal`). Its argument is `True`,
`False`, `None`, an `int` from `-(2**63 - 1)` to `2**63 - 1` or a `str` of ASCII characters,
given as a literal by position or keyword (a positional-only parameter's name as a keyword
is a `**kwargs` key), or left to its literal default. The instance decides its tests of the
selector: truth, `==`, `!=`, `<`, `<=`, `>`, `>=`, `in`, `not`, `and`, `or`, and `is` or
`is not` with `None`, `True` or `False`, but a comparison with an `int` literal outside that
range, which runs. An optional parameter given a value holds only that
value's type, so `if key is None: return xs` leaves `key` an `int` after it for the call
`find(xs, 5)`. A call inside such an instance that passes its own selector on
(`return repair(s, logging)`) makes the caller compiled for each literal too, and its caller
where that passes on its own parameter in turn. Calls through
the function as a value, as `map(repair, xs)` and a `Callable` parameter make them, leave a
selector they do not pass to its literal default.

This applies to module-level and nested functions and to instance methods of classes that
take part in no inheritance, also in modules that opt in to dynamic `Any` (where `-> Any`
still returns `Any` values) or to promoting ints. The compiler looks for selectors only where
the returns do not join, so other functions compile as before. A call that gives a selector
no literal (a variable, a module constant, `*args` or `**kwargs`) is rejected with the
parameter's name, as is one that leaves it to a default that is no literal, whose names are
bound where the `def` ran. Static and class methods, methods of classes in a hierarchy, a `match`
statement on the selector (it tests a copy) and one return of a conditional expression whose
arms have different types keep one return type.

## Class templates and generic classes

In modules opting in to [dynamic `Any`](../dynamic-any.md), a stored class can
also serve as an [annotated factory](../dynamic-any.md#class-values-and-type-keyed-registries)
without an earlier instance. This bounded path uses concrete field and initializer
annotations; it does not infer a new class-template specialization from runtime arguments.

A class specializes when its `__init__` has an unannotated parameter, a parameter annotated
`object` or mentioning `Any` (also `list[Any]`, quoted or imported annotations), variadic parameters,
a parameter or constructed field using another class template, an `Iterator[T]` or
`Iterable[T]` parameter, or an `iter()` call. In a class that takes part in inheritance, a
constructed field whose annotation, in the class body or at the store, is a type of its own
(`deps: defaultdict[str, set[str]]`, then `self.deps = defaultdict(set)`) takes the object as
that type rather than making the class a template. So does a class that the `__init__` of a
class in a hierarchy takes as a parameter (`Checker(errors: Errors)`, not `*args` or
`**kwargs`), also through another such class: it is then compiled as an ordinary class, used
or not, so each field its `__init__` assigns needs a type. Calls whose fields have
the same types share a specialization: `Box(1)` and `Box(2)` share one, while `Box("s")`
uses another. Methods compile when needed; non-template special methods compile when the
specialization is created. The template's `__name__`, `__qualname__` and `__module__` are its own
names, as are those of `type(x)` of its objects
([test](../../tests/programs/classes/template_class_qualname.py)).

An empty `[]` or `{}` argument for an unannotated parameter that `__init__` only stores, in a
top-level `self.x = p`, is made by that statement instead, so the field takes its type from its
first fill, as for `self.x = []` (`Node(pos, [])`;
[test](../../tests/programs/classes/field_fresh_arg.py)). This applies to a main-module class
without a decorator, base class, `__new__` or `__setattr__`, to a parameter without a default
that the body names nowhere else, and where `x` is no property, method or class attribute; other
cases still need an annotation ([rejection](../../tests/errors/inference/field_fresh_rebind.py)).
Calling such an object's `__init__` again is rejected
([rejection](../../tests/errors/inference/field_fresh_reinit.py)), and `Node(0, [])` and
`Node(1, [5])` make objects of different specializations.

When every initialized instance field has a concrete class-body annotation or an inline
annotation before its first unannotated store in source order,
constructor code can specialize without changing the class's layout. For example,
`__init__(self, groups: Iterable[list[str]])` can fill `self.seen: dict[str, int]`
from lists, tuples or generators. All such objects have the same static class and can
share a variable or container. This gives consumer classes concrete parameter types,
so those consumers can use ordinary inheritance without becoming class templates. Its constructor
and instance methods remain compiled on demand, including in an unused class in the
main module. Fixed-layout constructors also support ordinary inheritance, inherited
initializers and `super().__init__`, including imported and aliased classes. All generic
initializers in the hierarchy must meet the same storage rule. This path excludes
explicit `Generic` classes, inferred fields, stored
`Iterable`/`Iterator` fields (a class body that declares an `Iterable` one holds a
[stored interface](#protocols-and-stored-interfaces) instead), property stores, initialization delegated through `self`
(including aliases and helpers), callable-controlled constructor layouts,
deferred string field annotations and fields annotated with a specialization of another
class template.

A standalone template construction can discover its required fixed-layout constructor
dependencies before a subclass is used. For example, `errors = Errors(Options(...))`
can precede `Checker(errors)` when `Options` has independently annotated storage.
This retry also supports imported, aliased, qualified and quoted parameter annotations;
it does not activate unrelated imported subclasses or make variable-layout fields nominal.

A class in a hierarchy can take such a class as a constructor parameter before any code
uses that class's own subclass, as `pathlib`'s `_PurePathParents(path: PurePosixPath)` does
in a program that never names `Path`.

An imported subclass becomes available when compiled code needs it, including class
tests and annotations of a called helper. Its activation recompiles earlier dispatch sites
with the complete set of used classes. Unused imported siblings and their overrides stay
excluded; merely declaring them does not make a working base-class call compile their
bodies. An initializer whose field types depend on its arguments takes part in inheritance
only as a class template's, below. Explicit `Base.__init__(self, ...)` delegation remains
excluded from the fixed-layout proof because it passes the receiver to another callable.

If `Box.__init__(self, value: Any) -> None` assigns `self.value = value`, it behaves like
the unannotated constructor: `Box(1).value` is an `int`, and `Box("s").value` is a `str`.
Existing field types cannot change later. `Any` does not provide a shared boxed layout for
these objects. Dataclass fields annotated `Any` still require a concrete type.

Each specialization is a distinct static type. One variable or container cannot hold both
`Box[int]` and `Box[str]`, although both satisfy `isinstance(value, Box)` and use the name
`Box` in runtime messages. Class attributes are shared: one assigned through the class
(`Box.limit = 10`, `cls.limit += 1`) is read with its current value by the objects of every
specialization that have not assigned it themselves
([test](../../tests/programs/classes/template_class_variable.py),
[specializations that annotations name](../../tests/programs/classes/template_class_variable_declared.py)).
Compiler errors show the differing field types.

A bare class-template annotation such as `-> Box` lets a function infer which specialization
it uses. Inside the class's own fields and methods, `Box` or `Self` denotes the current
specialization. It cannot be used as a field annotation in another class or dataclass.
When a class stores functions, an explicit `Callable` annotation lets different functions
with the same signature share a specialization. This also works for
`Callable[[A, B], Result]` where `Result` is a class template: the actual returned specialization
determines the callable's result type.

The [stored interface tutorial](../../examples/typed_iterator/README.md) compares this
with [protocols](#protocols-and-stored-interfaces): explicit `Callable` adapters specialize
for each source, while a typed field or list retains a shared wrapper with its own identity.

### Exception classes without annotations

An exception class is not a template: a handler catches one class, whatever made the object.
An unannotated parameter of its `__init__` instead takes the type of what the program's
constructions pass, as if annotated with it: `raise E(...)`, `E(...)`, a call of the class
object, a subclass's `super().__init__(...)` and a default that a call leaves out. The
parameter's field, `e.args`, `str(e)` and `repr(e)` are then CPython's:

```python
class AppError(Exception):
    def __init__(self, code, msg, hint=None):
        super().__init__(msg)
        self.code = code
        self.hint = hint


def fail(code: int) -> None:
    if code == 404:
        raise AppError(code, "missing", "check the path")
    raise AppError(code, "failed")


for code in [404, 500]:
    try:
        fail(code)
    except AppError as e:
        print(e.code + 1, e, e.hint, e.args)
# 405 missing check the path ('missing',)
# 501 failed None ('failed',)
```

`None` joins a class or a `str`, `int`, `float`, `bool`, list, dict or tuple type (`hint` above
is a `str | None`). Scalars of several types (`int`, `float`, `bool`, `str`) join into their
union, as an [unannotated local's](#inferred-unions) do, so each value keeps its own type:
`E(1)` and `E(2.5)` make the parameter an `int | float`. Other pairs are errors that name
both constructions and the annotation to write: two classes (an `IntEnum` member's among
them), and a class or a container with another type. A parameter that no compiled
construction passes keeps its "needs a type annotation" error, as does an exception class of
an imported module. Tests: [constructions](../../tests/programs/exceptions/exc_init_join.py),
[handlers compiled first](../../tests/programs/exceptions/exc_init_join_handler_first.py),
[promoting ints](../../tests/programs/exceptions/exc_init_join_bigint.py),
[errors](../../tests/errors/exceptions/exc_init_join_classes.py).

### Subclasses of class templates

A class may derive from a class template that has no base of its own
([#962](https://github.com/den-run-ai/pystachy/issues/962)). Each specialization of the
template is a class of its own and the root of a hierarchy of its own (a template under an
ordinary class, [below](#class-templates-under-an-ordinary-class), is not):

- A subclass without an `__init__` of its own runs the template's and is a class template
  too. Each specialization of the template is made together with one specialization of each
  such subclass, for the same argument types, which derives from it: `StrStyle("x")` makes an
  object of the class that derives from the class of `Style("x")`
  ([test](../../tests/programs/classes/template_subclass_inherit.py)).
- A subclass with an annotated `__init__` of its own derives from one specialization: the one
  its `super().__init__(...)` makes. Its `__init__` calls `super().__init__(...)`, or
  `Base.__init__(self, ...)` of the base it names, once, in a statement of its own, with
  arguments whose types are known where the class is declared: literals, `None` and `()`, its
  parameters' annotations, functions and the template's defaults
  ([test](../../tests/programs/classes/template_subclass_super.py),
  [test](../../tests/programs/classes/template_subclass_explicit_init.py)).
- A subclass whose own `__init__` is a class template too calls its base's `__init__` so, and is
  a class template: each of its specializations derives from the one that this call makes for
  the types of its own arguments, as its parameters' types give them. `Dog("rex", True)` makes an
  object of the class that derives from the class of `Animal("rex")`, and `Dog(7, "x")` one of a
  class that derives from that of `Animal(7)`
  ([test](../../tests/programs/classes/template_subclass_template_init_dispatch.py),
  [test](../../tests/programs/classes/template_subclass_template_field.py)). These
  specializations are made before any code is compiled, as the others are: one that code makes
  first is made in turn, and the program is compiled again from the start. Its arguments may be
  of the types the declarations know, a module's functions too
  ([test](../../tests/programs/classes/template_subclass_template_init_function.py)), but not
  objects of a class template's specialization, lambdas, nested functions or bound methods
  ([error test](../../tests/errors/classes/template_subclass_template_init_object.py)).
- `class IntBox(Box[int])` derives from the specialization that `Box[int]` names, for a generic
  class whose `__init__` binds its type variables
  ([test](../../tests/programs/classes/template_subclass_generic.py)).

A subclass's specializations are made with the template's, and the specialization that a
subclass with an `__init__` derives from is made where the classes are declared, before any
code is compiled; its fields are typed there, one that holds an object of another class
template too, of the specialization its arguments' types make
([test](../../tests/programs/classes/template_subclass_declared_field.py)).
A variable, field or list typed by a specialization therefore holds objects
of every class that derives from it, and a call through it selects the object's override, also
inside the template's methods
([test](../../tests/programs/classes/template_subclass_override.py)). Objects of two
specializations still cannot share one location
([test](../../tests/programs/classes/template_subclass_two_specs.py)). `isinstance(x, C)`,
where `C` is the template or a subclass without an `__init__`, holds for an object of any of
its specializations or of a class that derives from one
([test](../../tests/programs/classes/template_subclass_isinstance.py)). Their objects read
a class variable of the template with its current value, as the template's objects do, until
they assign it themselves or a subclass's body binds it again
([test](../../tests/programs/classes/template_subclass_class_variable.py),
[specializations that compiled code makes](../../tests/programs/classes/template_subclass_class_variable_late.py)).
A class method inherited from a class template receives the object's actual class as `cls`,
also through a location typed by a base specialization. `cls.__name__`, `cls(...)`, and reads
of class attributes use that class
([test](../../tests/programs/classes/template_subclass_class_method.py),
[base-typed dispatch](../../tests/programs/classes/template_subclass_class_method_dispatch.py)).
Assigning an inherited attribute through `cls` gives the subclass its own value. Until that
first assignment, later changes to the base's value remain visible; instances that have
assigned the attribute themselves keep their own value. All specializations of one subclass
share its class attributes
([test](../../tests/programs/classes/template_subclass_cls_store_inherited.py),
[existing equal-value stores](../../tests/programs/classes/template_subclass_cls_store_kept.py)).

The copies share the defining method's computed defaults, evaluated once when its `def` runs,
including when the subclass belongs to another module
([test](../../tests/programs/classes/template_subclass_class_method_imported.py)). A factory
result and a later base object can share an inferred location through their common tagged
base. If `cls(...)` passes the wrong number of arguments to the subclass's constructor, that
call raises `TypeError` when reached; an untaken branch does not discard the subclass binding
([test](../../tests/programs/classes/template_subclass_class_method_factory.py)).

An inherited factory can also construct a fixed subclass with argument types that differ
from its constructor annotations. The compiler infers a separate layout for that call's
objects, including fields the constructor assigns, while keeping the class's identity and
class attributes shared. It does not change the layout of existing objects. An own field
that first reads a class default and then receives another type holds both in a union;
the class default retains its original type and value
([test](../../tests/programs/classes/template_subclass_factory_layout.py),
[constructor chains and generic bases](../../tests/programs/classes/template_subclass_factory_chain.py)).
Computed constructor defaults still run once, and factory arguments run once
([test](../../tests/programs/classes/template_subclass_factory_defaults.py)). A method lookup
on a builtin value that lacks that attribute raises `AttributeError` before the method's
arguments run ([test](../../tests/programs/classes/template_subclass_factory_missing_method.py)).
Factory arguments may themselves be template objects, including through a container.
Their constructor recipes are replayed before compiling dispatch on a base-typed location;
the runtime passes the original objects and keeps their aliases
([test](../../tests/programs/classes/template_subclass_factory_template_arguments.py)).

An inherited factory always keeps the subclass binding. Where its body cannot be compiled
for the subclass's constructor arguments or field layout, compilation reports the unsupported
operation; it cannot fall back to constructing the base class
([error test](../../tests/errors/classes/template_subclass_factory_unsupported_body.py)).
A class method defined by an ordinary class under a generic specialization keeps the
ordinary-class limits
([error test](../../tests/errors/classes/template_subclass_own_class_method.py)).
These classes are still not values: `issubclass()` and `type[C]` reject them. An immediate
`x.__class__(...)` call can construct the exact runtime subclass with normally inferred
constructor arguments ([test](../../tests/programs/classes/template_class_constructor.py));
storing that class as a value is still rejected.

The compiler rejects, with a message that names the limit: a subclass with a secondary base or a
decorator; an `__init__` that calls `super().__init__(...)` other than once at its top level, or
with arguments whose types only compiled code tells
([error test](../../tests/errors/classes/template_subclass_template_init_args.py)); a template
whose `__init__` makes an object of its subclass without an `__init__`; and `class C(Box[T])`,
which passes a type variable on. An imported module's subclass of a class template is compiled
where the program uses it, as an imported subclass of a fixed-layout class is, and left out
otherwise ([test](../../tests/programs/classes/template_subclass_imported.py),
[test](../../tests/programs/classes/template_subclass_imported_template_init.py)).

#### Class templates under an ordinary class

A class template may derive from an ordinary class, as `class T(Base)` whose `__init__` has
unannotated parameters does under a `Base` with an annotated one (#962). Each specialization of
`T` derives from `Base`: it has `Base`'s fields and methods, a call through a value of `Base`
selects its override, and a variable, field, parameter or list typed `Base` holds objects of
`Base` and of every specialization of every template under it
([test](../../tests/programs/classes/template_under_base.py)), also where `Base` derives from
another class ([test](../../tests/programs/classes/template_under_chain.py)). Its objects read
the class attributes of `Base` and of the classes it derives from, with their current values,
where `T`, a member or a subclass does not bind them again, as an ordinary subclass's objects do
([test](../../tests/programs/classes/template_under_class_attrs.py),
[test](../../tests/programs/classes/template_under_siblings.py),
[test](../../tests/programs/classes/template_under_nested_attrs.py)), and so does `T.attr`
([test](../../tests/programs/classes/template_under_class_attr.py)); assigning one through `T` is
an error, as through an ordinary subclass
([error test](../../tests/errors/classes/template_under_class_store.py)). Where `T`, a member or
a subclass does bind one again, its objects read their own class's value, also after the
program assigns the base's (`Base.y = 7`)
([test](../../tests/programs/classes/template_under_class_variable.py),
[with stores through the subclasses](../../tests/programs/classes/template_under_class_variable_stores.py)).
`type(self)` of such
an object is `T`, a class template, which is no value
([error test](../../tests/errors/classes/template_under_type_attr.py)). `isinstance(x, T)`
holds for an object of any specialization of `T` or of a class that derives from one, also those
that code makes after the test is compiled, and `isinstance(x, Base)` for all of them
([test](../../tests/programs/classes/template_under_isinstance.py)); it narrows `x` to no one
type, so a method or field of `T`'s own is read through a value of `Base` only where `Base` has
it ([error test](../../tests/errors/classes/template_under_narrow.py)). An annotation that names
`T` types nothing, as for any class template, and `Base` types a location that holds them all.
`T`'s own subclasses are those of a class template above
([test](../../tests/programs/classes/template_fixed_base.py)). The
specializations are made before any code is compiled: one that code makes first is made in turn,
and the program is compiled again, so its arguments may not be objects of a class template's
specialization, lambdas, nested functions or bound methods
([error test](../../tests/errors/classes/template_under_lambda.py)). An imported module's template
under an ordinary class is compiled where the program uses it
([test](../../tests/programs/classes/template_under_imported.py)).

The base and every class it derives from must be ordinary classes: not a dataclass
([error test](../../tests/errors/classes/template_under_dataclass.py)), a `NamedTuple`
([error test](../../tests/errors/classes/template_under_namedtuple.py)), an exception class, a
builtin type's subclass or a generic class, and with no `__slots__`
([error test](../../tests/errors/classes/template_under_slots.py)), secondary base,
`__init_subclass__`, `__class_getitem__` or `__init__` whose parameters make it a template; the
template has one base and no decorator. A template whose own fields all have annotations keeps
one class ([fixed-layout constructors](#class-templates-and-generic-classes)).

### Explicit generic classes

`Generic[T]` and `Generic[*Ts, R]` support `TypeVar` and at most one unpacked `TypeVarTuple`.
The constructor's arguments bind the variables:

```python
from typing import Generic, TypeVar

T = TypeVar("T")

class Box(Generic[T]):
    def __init__(self, value: T) -> None:
        self.value = value

print(Box(7).value)
```

PEP 695 syntax declares the same class: `class Box[T]:` is `class Box(Generic[T]):` with
type variables of its own, which hide a module-level name `T` (but where a method's `global T`
names it), and `class Row[*Ts, R]:` is `Generic[*Ts, R]`. A bound, constraints or a default
(`class Num[T: (int, float)]`) is not checked: the arguments' types bind the variable, as for
a `TypeVar`. A PEP 695 function's type parameters hide a module-level or an enclosing
function's name in its annotations and body, as a class's do in its methods; a read of one as
a value is a `TypeVar`'s error.

Supported matching forms are `T`, `list[T]`, `dict[K, V]`, `set[T]`, `frozenset[T]`,
`tuple[A, *Ts]`, `T | None`, `Iterable[T]` (or `Iterator[T]`), `Callable[[A, *Ts], R]`,
a generic class's `C[K, V]`, and unions of these. Iterable matching uses the item type of a
supported list, set, dict, string or homogeneous tuple, or of an object's iterator (what its
`__next__` returns, or the items of its supported `__iter__`); an empty tuple binds nothing.
`C[K, V]` matches an object of a specialization of `C`. In a union such as
`Iterable[tuple[K, V]] | dict[K, V]`, the first member that fits binds, trying
`Iterable[...]` members last; a named specialization types such a parameter as its first
member. A direct `None` argument binds no type variable on its own. Repeated bindings must
preserve the values' types: mixed `int` and `bool` constructor arguments can use the
direct-scalar union fallback below, but do not implicitly join to `int`. Callable matching
uses annotated positional parameters and returns, or an existing `Callable` signature. A
lambda, a builtin such as `int` or `list`, or an unannotated function binds nothing; where
the other arguments or the context bind its `Callable`'s type variables, it is passed as that
`Callable`, also to a field that `__init__` assigns it to unannotated.

The resulting fields and methods use those bindings, including `tuple[*Ts]`,
`Callable[[*Ts], R]` and `*args: *Ts`. This supports the function wrappers used by
[`functools`](../../lib/README.md#functools-pystachys-own).

`C[X, Y]` names a specialization for a generic class whose `__init__` annotates every
parameter and has no `*args`, `**kwargs` or `TypeVarTuple`. It works in variable, field,
parameter and return annotations, including nested types such as `list[C[int]]`, and in
constructor calls such as `C[int]()`. The class statement must precede the annotation.
A generic class without an `__init__` of its own, or a generic dataclass, binds nothing:
`C[int]` is `C`, and its methods' parameters annotated with its type variables take each
call's types. Its fields cannot use the type variables.

Recursive member annotations such as `self.next: Node[T] | None` share the
specialization used by `Node(value)` when their constructor layouts agree. This also
covers mutually referring members and members of another generic class. Completed
declarations prepare their class attributes before specialization. Early self-signatures
and recursive class attributes keep their provisional behavior. Equal type arguments can still have
different layouts: storing an `Iterable[T]` argument directly can retain a list or a
tuple. Recursive constructor parameter signatures remain on the existing inference
path and can still reject otherwise compatible annotations.

Constructor arguments bind first; the named specialization or surrounding annotation fills
variables the arguments leave unbound. Thus `q: Stack[int] = Stack()` and
`Stack[int]([])` can type empty containers, while `Box[float](1)` still infers `Box[int]`.
An enclosing annotation remains a contract and rejects a conflicting specialization.
Nonempty homogeneous displays infer the same types as stored arguments. Empty and nested
empty displays use contextual types where their contents do not already determine a type.
Heterogeneous displays with known item types can use an explicit union context. Opaque
calls and operations infer normally; their syntax alone does not request a union layout.
A lambda that returns `C(...)` takes the result type of the `Callable` it becomes as that
call's context: `defaultdict(lambda: defaultdict(int))` for a
`defaultdict[str, defaultdict[str, int]]`. A function needs a return annotation for this.
A variable that neither arguments nor context bind is an error.

When ordinary argument matching cannot bind the type variables consistently,
fitting named union or optional parameter types resolve the conflict:
`Pair[int | float](1, 2.5)`, `Pair[int | None](1, None)` and
`p: Pair[int | float] = Pair(1, 2.5)` bind both parameters annotated `T` to
their named type. Existing conversions preserve each value's representation,
including integer precision, and handle defaults and unpacked arguments too.
An enclosing generic annotation requires its named storage even for homogeneous
arguments: `p: Pair[int | float] = Pair(1, 2)` stores union-valued fields that can
later accept a float. This also works for annotated parameters, returns and fields,
including calls with explicit type arguments. A constructor subscription alone remains
a hint: `Box[int | str]("x")` still stores a concrete `str`, and
`Pair[int | float](1, 2)` still makes `Pair[int]`, whose field a later store of a float
[joins](#inferred-unions) to `int | float`. Use `p: Pair[int | float] = Pair(1, 2)` for
union fields from the start.
Existing objects stay invariant, and container members must fit exactly: neither `Box[int]` nor `list[int]`
can be reinterpreted with wider mutable contents.

Without a named specialization or surrounding generic annotation, conflicting direct
scalar `T` arguments can infer a closed union: `Pair(1, 2.5)` and `Pair(1, "x")`
retain both Python value types. This fallback supports `int`, `float`, `bool`, `str`
and `None`, including existing scalar unions. Ordinary consistent inference still wins.
Every constructor annotation that mentions a type variable must be a direct type
variable; nested forms such as `list[T]`, variadic bindings, and non-scalar conflicts
still need annotations. This does not add container covariance; displays and returns
of mixed scalars [join](#inferred-unions). Nested generic parameter forms still require their
arguments' container types to match; this does not infer wider mutable contents.

A method's `-> T` promises the same bound type as its fields. With
`Pair(True, 2.5)`, that type is `bool | float`; a method adding its two `T` fields
can also produce `int` (from `bool + bool`), so `-> T` is rejected. Annotate this
numeric result as `-> int | float`, or use an enclosing
`Pair[bool | int | float]` annotation when the fields and result need all three
members. The compiler does not track correlations between individual union fields.
The inferred union uses the existing tagged boxes; per-argument unboxed generic
fields are separate work, and operations outside the supported union surface
still require narrowing.

`Generic[...]` must be the class's only base, apart from generic bases that it passes its type
variables on to (below), and a PEP 695 class has no base; its type
parameters cannot be a `ParamSpec` (`**P`) or more than one `TypeVarTuple`. Use the bare
class name or `Self` inside its methods and fields, or an explicit specialization such as
`"Pair[V, K]"`. A method's separate type variables (a module-level `TypeVar`, or its own,
`def map[U](self, f: Callable[[T], U]) -> "Box[U]"`) make it a function template.

A class can derive from a generic class without an `__init__` of its own, which binds nothing:
`class TupleNameVisitor(RTypeVisitor[str])` derives from `RTypeVisitor`, whose type arguments
are checked as the annotation `RTypeVisitor[str]` checks them, as can `class V(RTypeVisitor)`.
A template method that returns its own type variable and takes a parameter annotated with it,
as visitors are written (`def accept(self, visitor: RTypeVisitor[T]) -> T`), returns `str` for
an argument whose class derives from `RTypeVisitor[str]`. That is decided before its body
compiles, so a visitor's methods may call `accept()` again, and a field stored from
`self.accept(TupleNameVisitor())` takes it too
([test](../../tests/programs/classes/generic_visitor_postponed.py)). A local of that method
annotated with the type variable, `ret: T = visitor.visit_rtuple(self)`, is a `str` there as
well ([test](../../tests/programs/classes/generic_visitor_local.py),
[optional and union bindings](../../tests/programs/classes/generic_visitor_local_optional.py)); a visitor whose class
binds nothing gives such a local no type
([error test](../../tests/errors/classes/generic_visitor_local_unbound.py)). A variable annotated with
the base holds any visitor, whose methods then dispatch to every visitor class and need one
return type ([error test](../../tests/errors/classes/generic_visitor_base_variable.py)). A class
derives from one specialization of a generic class whose `__init__` binds its type variables,
`class IntBox(Box[int])`, as a [subclass of a class template](#subclasses-of-class-templates)
does, not from `Box[T]`
([error test](../../tests/errors/classes/template_subclass_typevar.py)).

A generic class may pass its own type variables on to generic bases, as mypy's visitors do:
`class NodeVisitor(Generic[T], ExpressionVisitor[T], StatementVisitor[T])` derives from
`ExpressionVisitor` and takes `StatementVisitor` as a
[method-only secondary base](#method-only-secondary-bases). For
`class Printer(NodeVisitor[str])`, `def accept(self, visitor: StatementVisitor[T]) -> T` returns
`str`: `T` is bound through each generic base in turn
([test](../../tests/programs/classes/generic_traits.py),
[chain](../../tests/programs/classes/generic_traits_chain.py)). Each type argument of such a base
is a type or one of the class's own type variables, not a type that contains one
(`Visitor[list[T]]`, [error test](../../tests/errors/generics/generic_traits_nested_arg.py)).
Without `Generic[...]`, a class whose bases pass type variables on is generic in them, in the
order they first appear, as PEP 484 says: mypy's `class TypeQuery(SyntheticTypeVisitor[T])`
([test](../../tests/programs/generics/generic_implicit_bases.py)). Such a class binds nothing,
also with an `__init__` of its own that names none of its type variables; one whose `__init__`
names them is a class template
([error test](../../tests/errors/generics/generic_implicit_init.py)).

A method of such a class that returns the class's own type variable, `def query_types(self,
types: Iterable[Type]) -> T`, returns what its return statements give, as a method without a
return annotation does. Where it calls itself before a return statement does, as a visitor's
helpers do through `accept()`, the call returns what the receiver's class binds `T` to:
`list[int]` for `class Collect(TypeQuery[list[int]])`, through each generic base in turn
([visitor](../../tests/programs/classes/generic_visitor_query.py),
[direct](../../tests/programs/classes/generic_self_typevar_recursive.py),
[positions](../../tests/programs/classes/generic_self_typevar_positions.py)). The method's
returns then give that type as an annotation would, each subclass its own
([forwarded](../../tests/programs/classes/generic_self_typevar_forwarded.py),
[optional and union bindings](../../tests/programs/classes/generic_self_typevar_optional.py)).
A class that binds one type and returns another is compiled again returning what it returns,
and a later return of another type joins the first; one that binds `bool` or `None` is not, and
such a method needs a return annotation
([rebound](../../tests/programs/classes/generic_self_typevar_rebound.py),
[later return](../../tests/programs/classes/generic_self_typevar_later_return.py),
[`bool`](../../tests/errors/classes/generic_self_typevar_bool.py),
[`None`](../../tests/errors/classes/generic_self_typevar_none.py)). An object of the generic
class itself binds nothing, so such a method's returns that do not depend on the recursion give
what it returns, as for any function that calls itself before a return
([test](../../tests/programs/classes/generic_self_typevar_unbound.py)).

Function and class specializations share a limit of 4,096 per compilation. Additional
nesting and size limits are listed in [compatibility](compatibility.md#templates-and-empty-containers).

## Functions, callables and closures

A function value initially has the type of that particular function. This includes module
functions, supported builtins, lambdas, closures and bound methods. Calls through it use
the original signature, including keyword arguments and defaults. Passing it to a template
specializes for that function; a variable or field with an inferred function type cannot
later hold a different function.

Annotate with `Callable[[A, B], R]` to store different functions with one fixed signature.
They can be used in variables, parameters, fields, returns and containers, and as sorting
keys. A `Callable` requires positional arguments and an exact return type.
`Callable[..., R]` and keyword calls through a `Callable` are unsupported.

A typed `Callable` can also retain list/dict-subclass items in a shared nested container.
Its targets and callers use one item layout for the complete callable signature; each
argument must already have that layout or trace back to a compatible allocation whose
aliases can retain it. The original containers and items keep their identities, including
when several functions or closures share the signature
([aliases and targets](../../tests/programs/classes/builtin_subclass_storage_callable_aliases.py)).
Factories whose return is a class-template specialization infer that result before choosing
the shared signature
([inferred result](../../tests/programs/classes/builtin_subclass_storage_callable_inferred.py),
[multiple factories](../../tests/programs/classes/builtin_subclass_storage_callable_inferred_targets.py)).
An opaque call result has that layout too, as every container of the builtin type does
([opaque result](../../tests/programs/classes/builtin_subclass_storage_callable_fixed_origin.py)).

Object methods and supported string, list, dict and file methods bind their object when read:
`handler = obj.method`, `key=str.lower`, `write=file.write`. Bound methods compare equal
when they refer to the same method of the same object; their identity test is rejected.
Static and class methods, and numeric methods, cannot be stored as method values.
Function values expose `__name__` and `__qualname__` (those of the function `functools.wraps()`
wraps, where it does: [functools](../../lib/compatibility.md#functools)); printing them is
unsupported.

A lambda or nested `def` creates a closure on each execution. Captured variables are shared,
so later assignments and `nonlocal` updates are visible. Captured variables must already be
assigned and typed, except a function's own name for recursion; they cannot later be deleted
or unbound by the end of `except ... as`. A closure in a comprehension cannot capture its
iteration variable. Nonconstant defaults are evaluated when the closure is defined.

Function decorators run when their `def` executes: expressions from top to bottom, then
defaults, then decorator calls from bottom to top. The function name binds the final result.
Methods support the dedicated decorators `@staticmethod`, `@classmethod`, `@property`
with its `@value.setter` and `@value.deleter`, and recognized `@overload` stubs. Other method
decorators, including `@final` and `@override`, are unsupported when the class is used.

A property getter takes only `self`. Without a return annotation, its type is inferred from
its return statements as a method's is; a generator getter needs one. Reading `obj.value`
calls the getter each time; inherited getters, property overrides and `super().value`
use the ordinary method dispatch. A callable-valued property can be called as `obj.value(args)`.
A setter, defined after the getter under the same name, takes `self` and the value;
`obj.value = v` and `obj.value += v` call it, and `del obj.value` calls the deleter. Without
one, they raise CPython's `AttributeError` (`property 'value' of 'C' object has no setter`).
`self.value = v` in `__init__` calls the setter, and the fields it assigns (also through
another property's setter, and typed per specialization in a generic class) are fields of the
class. In a subclass, `@property def value` starts a new property without the base's setter
and deleter, while `@Base.value.setter` keeps the base's getter and deleter; a base-typed
receiver calls the methods of its object's class. `@value.getter`, `property(fget, fset)`,
property objects read through the class, `super().value = v`, and replacing a property with a
field or method are unsupported. `hasattr(obj, "value")` on a property runs the getter, and is
false where it raises `AttributeError`, as in CPython.

## Fields, dataclasses and NamedTuples

Fields come from class-body annotations or assignments to `self` in `__init__` (or, as below, in
another method). Their types can be inferred from parameters, literals, constructors, declared
function or method results, function values, and supported container displays and operations,
also through `and` and `or` when both operands have one type, or `a` without `None` has `b`'s or
`b` is an empty list or dict display (`self.dirs = dirs or []`), and from a module global that
one annotated assignment binds (`TABLE: Final[dict[str, Kind]] = {...}`), also through an item
of one (`TABLE[key]`, a dict's value or a list's item). They can also come from the fields and
properties of a parameter's object, or `self`'s, read through attributes (`arg.variable.name`),
`None if c else v`, and list comprehensions without conditions
([test](../../tests/programs/inference/field_comprehensions.py)). A tuple or list target in
`__init__` (`self.a, self.b = v`) types its fields by the items of `v`, unless a method of the
class assigns the field alone, whose value types it then
([test](../../tests/programs/inference/field_tuple_targets.py)). A field that `__init__` sets to
`None` takes `T | None` from the first other value the program gives it, or holds only `None`
(see [optional values](#optional-values-and-narrowing)). When specializing a class template, a
field can also use an ordinary generic function's inferred return type if its positional
arguments and omitted defaults have known types. This uses normal function specialization and
does not execute the helper or its defaults during inference.

In a class, of the main module or an imported one, a field that no rule here types (a helper
called with a keyword argument, an operator method's result, a global bound to values of
different types) takes the type of the value that the first store of it the program compiles
gives it, as a variable's first assignment does, and later stores join it as for other inferred fields
([test](../../tests/programs/inference/field_deferred_joins.py)). A class template's calls with
different argument types make different specializations, whose fields each call's `__init__`
types, and messages name such a specialization by those types, `Box(int)`
([test](../../tests/programs/inference/field_deferred_template_args.py)). A read compiled before any
store first compiles the functions and methods that store the field
([test](../../tests/programs/inference/field_deferred_read_first.py)), also a specialization's
`__init__` for the types of the call that made it, where a special method that the
specialization compiles as it is made reads the field
([test](../../tests/programs/inference/field_deferred_template.py)). Where none can, as where
`__init__` reads the field, through a method, before it stores it, the read is rejected
([rejection](../../tests/errors/inference/field_deferred_template_initread.py)). The value must
have a type of its own at that store: a mix of types (`n or s` of an `int` and a `str`), or an
object whose type only a later use gives (`defaultdict(set)`), is rejected; annotate the field
then ([rejection](../../tests/errors/inference/field_boolop_mixed.py)). An imported module's
class is compiled only where the program uses it, so a field of one that no store types is an error
only there, as where a call through a base class's method compiles its override
([test](../../tests/programs/imports/field_import_first_store.py),
[test](../../tests/programs/imports/field_import_unused_mixed.py),
[rejection](../../tests/errors/inference/field_import_mixed_store.py),
[rejection](../../tests/errors/inference/field_import_dispatch_mixed.py)).

In an ordinary class outside a hierarchy (no base class or subclass, and no `__slots__`,
attribute hooks, dataclass or NamedTuple), a method other than `__init__` can
assign a field first, as a `reset()` or `setup()` does (`self.score = 0`). The field is typed as
one that `__init__` assigns, and an object lacks it until such a method runs, so a read before
then raises `AttributeError`
([test](../../tests/programs/inference/field_late_setup.py),
[test](../../tests/programs/inference/field_late_reset.py)). Until the program compiles a
store of the field, `hasattr()`, `getattr()` with a default, `dir()` and `vars()` read it as
absent, as for an attribute that no code assigns
([test](../../tests/programs/inference/field_late_unrun.py)); before they do, the class's
methods that assign it and that are compiled whether called or not (no parameter or result
whose type a call decides) are compiled
([test](../../tests/programs/inference/field_late_rejoin_d3.py)). A store compiled after such
a read is rejected; declare the field in the class body then (`z: int`)
([rejection](../../tests/errors/inference/field_late_absent.py)). A store through another
object (`node.z = v`) declares no field.

A field can also be stored from a module constant: a global that one module-level assignment
binds (`WIDTH = 8`, `HAVE_IMMORTAL: Final = sys.version_info >= (3, 12)`, or a from-import of
such a name), whose value types it as that value types it in its own module
([test](../../tests/programs/inference/field_module_constants.py)). So can a global that
several module-level assignments bind, also in the branches of `if` statements, to values of
one type ([test](../../tests/programs/inference/field_global_branches.py)). A global that
values of different types or another kind of statement bind, or a constant of a module whose
ints promote, types the field at its first compiled store, as above
([test](../../tests/programs/inference/field_global_branches_differ.py)). A constant of a
module that opts in to dynamic `Any` types the field too, as `Any` where it holds an `Any`
value ([test](../../tests/programs/inference/dynany_field_constants.py)), and also where its
value reads a list, set or dict display whose items differ in type, which that module holds as
`Any` values ([test](../../tests/programs/inference/dynany_field_constant_mixed.py)).

Construction requires `__init__` to return `None`. A different result raises a catchable
`TypeError` after the initializer runs, including for inherited initializers, exception
classes and `dataclasses.replace()`. Explicit method calls such as `obj.__init__()` or
`super().__init__()` return the method's result normally.

A class-body default is a class attribute, read by instances until they assign their own
value. Later changes to the class attribute affect those instances. Unannotated class-body
assignments infer their type, except in dataclasses and NamedTuples, where annotations are
required. For example, `EPS = sys.float_info.epsilon` infers `float` and
`BITS = sys.float_info.mant_dig` infers `int`. Supported subclasses also inherit their
base's fields and class attributes.

An unannotated class attribute bound to `None` (`values = None`) takes `T | None` from the first
other value the program gives it, as a field that `__init__` sets to `None` does: the body of a
class deriving from its class that binds it again (`values = [1, 2]`), `self.values = v` or
`cls.values = v` in a method of either, or `C.values = v` of either in a method, a function or
module code ([subclasses](../../tests/programs/classes/class_attr_none_subclass.py),
[stores](../../tests/programs/classes/class_attr_none_store.py),
[class methods](../../tests/programs/classes/class_attr_none_classmethod.py)). Objects read their
own class's value until they assign their own, as for an annotated attribute
([`Any`](../../tests/programs/classes/class_attr_none_dynany.py)). Where only stores of its objects
give it values that guess does not type (`self.owner = owner` of an unannotated parameter,
`a.nxt = b`), the first of them that the program compiles types it, as it types a field that
`__init__` sets to `None` ([test](../../tests/programs/classes/class_attr_none_instance_fill.py),
[another object](../../tests/programs/classes/class_attr_none_other_object.py)); a store through
the class of such a value is rejected
([rejection](../../tests/errors/classes/class_attr_none_class_store.py)), as is a class body that
binds a value of another type
([rejection](../../tests/errors/classes/class_attr_none_types.py)). Where no code gives it another
value, it holds `None` ([test](../../tests/programs/classes/class_attr_none_only.py)). A special
method's name bound to `None` (`__hash__ = None`), which CPython reads as the absence of the
operation, and `None` that hides a method stay errors
([rejection](../../tests/errors/classes/class_attr_none_hash.py),
[rejection](../../tests/errors/classes/class_attr_none_hides.py)).

In a module-level class without decorators or a `NamedTuple` base, a later class-body value
or method default may read a name the body binds once before it, as CPython reads the class
namespace: a constant is that constant (`op_str = {ADD: "+"}`), and another value is the class
attribute it bound, the same object (`CASES = ROUNDTRIP + ("x",)`, `SAME = TAGS`;
[test](../../tests/programs/classes/class_body_reads.py),
[imported](../../tests/programs/imports/class_body_forms_import.py)). Lambdas and comprehensions
past their first iterable do not see it, and a name the body binds twice is not read so
([rejection](../../tests/errors/classes/class_body_reads_twice.py)).

A class body's chained assignment of a constant or a name (`tol = rel = 0`,
`__add__ = __radd__ = plus`) binds each name in turn, as CPython binds them all to the one value
([test](../../tests/programs/classes/class_body_chained.py)); one of another value, which binds
every name to one object (`a = b = []`), is rejected
([rejection](../../tests/errors/classes/class_body_chained_display.py)). An augmented assignment
right after the statement that binds its name to a `str`, `bytes`, `int` or `float`
(`rawdata = b"..."`, then `rawdata += bytes(range(256))`) binds the name to the result where the
other operand's builtin type keeps that type: these types have no in-place operation, so CPython
computes the same value, in the same order
([test](../../tests/programs/classes/class_body_augassign.py); in a module whose ints promote, an
int's result is a promoting int:
[test](../../tests/programs/classes/class_body_augassign_python_int.py)). The name stays bound
once: later class-body values and defaults read the result, and the augmented value reads the
class's earlier names ([test](../../tests/programs/classes/class_body_augassign_reads.py)), but not
the name itself, `x += x`
([rejection](../../tests/errors/classes/class_body_augassign_self.py)). Others, such as a list's, which
extends it in place, and one after another statement are rejected
([rejection](../../tests/errors/classes/class_body_augassign_list.py),
[rejection](../../tests/errors/classes/class_body_augassign_after.py)); an imported module's class
that holds one is left out, an error only where the program uses it
([test](../../tests/programs/imports/class_body_leftout_import.py)).

A class-body assignment of a method defined earlier in the same body (`__rmul__ = __mul__`,
`grow = scale`) names that method twice: either name calls it, through the class, an object or
`Any` ([test](../../tests/programs/classes/method_alias.py)). The method must be a plain instance
method (no decorator or property). A subclass that defines either name again is rejected, as
CPython would look each name up by itself
([rejection](../../tests/errors/classes/method_alias_override_source.py)). Names that CPython
changes where it makes the class are not aliases: it makes `__class_getitem__` and
`__init_subclass__` classmethods, and replaces `__static_attributes__`
([rejection](../../tests/errors/classes/method_alias_class_getitem.py)).

A class attribute may hold a function (`encode = enc`, as CPython's `encodings` modules bind
their codec functions). It is read and called through its class or a subclass
(`Codec.encode(s)`, `f = Codec.encode`). Through an object, a builtin function that a class
attribute holds (`size = len`) is read as itself, as in CPython, and so is a function of a
module that `lib/` stands in for a C module (`dec = codecs.utf_8_decode`), CPython's builtin,
and one of `lib/` whose CPython counterpart is a builtin or a class (`step = operator.add`,
`locate = bisect.bisect_left`): `NOBIND` in `specs.py` lists them, checked against CPython by
`tools/test_nobind.py`. A program's own module of such a name (a `heapq.py` found before `lib/`'s)
defines Python functions, which bind as in CPython.

CPython binds Python functions and lambdas to the object as methods. Pystachy rejects
that read for inferred function attributes and for a known Python function or lambda
stored as a `Callable`, including `ClassVar[Callable[...]]`, when no other
assignment can change the attribute. The same holds for an unbound `str`, `list` or
`dict` method (`low = str.lower`). Where a [subclass binds the attribute
again](../../tests/programs/classes/classvar_callable_override_binds.py) to such a
function, its objects hold that function bound to them, so a read through them or through a
base class's object binds as in CPython. Where that binding does not compile, such as for a
function taking `*args`, the subclass's objects hold the function unbound, and a read through
a base class's object is not checked
([#2073](https://github.com/den-run-ai/pystachy/issues/2073)).

When an instance can override an annotated callback, assigning `obj.go = f` stores
the plain function. A [callback saved before that assignment](../../tests/programs/classes/classvar_callable_shadow.py)
keeps its receiver. If the compiler can prove the extra receiver exceeds the
function's positional argument count, the call raises `TypeError` after evaluating
the arguments. [Reassigning the class attribute](../../tests/programs/classes/classvar_callable_rebind.py)
to another known Python function or lambda changes the method seen by instances
without their own value. Builtins and already bound methods retain their calling
convention.

If [defaults or `*args`](../../tests/programs/classes/classvar_callable_defaults.py)
allow the extra argument, Pystachy passes the receiver when it can compile that
call with the declared `Callable` signature. When a [factory chooses the callback](../../tests/programs/classes/classvar_callable_factory.py),
the selected Python function binds the receiver and a builtin stays unbound.
A [returned closure](../../tests/programs/classes/classvar_callable_closure.py)
keeps its captured variables. [Saving the method](../../tests/programs/classes/classvar_callable_factory_store.py)
keeps that closure and receiver even if the class gets a new callback later.
A call requiring incompatible types can still run unbound. Use `def` for a
method that needs the receiver.

A field or class attribute given a set display whose items all have one type takes that type
(`KEYWORDS = {"if", "else"}` is a `set[str]`); a list display gives its first item's. One
given a class attribute read through an ordinary class declared earlier, or through a
subclass that inherits it (`self.kind = Branch.BOOL`, `DEFAULT = Color.RED`), has that
attribute's declared or inferred type. An imported module's class bodies and parameter
defaults (`def show(kind: int = Branch.BOOL)`) read such attributes too, alone or as the items
of displays whose items have one type, where the value has the type annotated. A generic
class's attribute, a NamedTuple's `_fields`, a method and a class declared further down type
nothing: annotate the field.

A `@dataclass` writes `__init__` (which calls `__post_init__`), `__repr__` and `__eq__` unless
its `init`, `repr` or `eq` option is false, and with `order=True` the comparisons of the tuples
of its fields. Its options are `init`, `repr`, `eq`, `order`, `unsafe_hash`, `frozen`,
`match_args` and `kw_only`; `slots=True` is not supported.
`dataclasses.field()` takes `default`, `default_factory`, `init`, `repr`,
`compare`, `hash` and `kw_only`; a factory is a function, a class or a lambda without
parameters, called for each object that is not given the field (after the call's arguments,
in field order, also for `init=False` fields). `_: KW_ONLY` makes the
following fields keyword-only. `frozen=True` objects raise `dataclasses.FrozenInstanceError`
(an `AttributeError`) when a field or property is assigned or deleted outside the `__init__`
that `@dataclass` writes. `dataclasses.replace(obj, **changes)` makes a new object through
`__init__`. `dataclasses.fields()`, `asdict()`, `astuple()` and `is_dataclass()` are made for
each class (see [reflection](semantics.md#reflection)). A mutable default (an unhashable value: a list, dict or set, or an object whose
class defines `__eq__` without `__hash__`, as a dataclass with `eq=True` does unless it is
frozen or has `unsafe_hash=True`) is rejected with CPython's message.

An annotated `NamedTuple` class supports defaults, methods, unpacking, constant indexing,
iteration, length, comparisons with tuples, `hash()` (its fields' tuple's), `_make()` (of an
iterable with as many items as it has fields, else CPython's `TypeError`), `_replace()`, `_fields`
and `_asdict()` when all fields share a type. Only construction can assign its fields. There is
no functional `NamedTuple("Name", ...)` form, slicing, or a NamedTuple without fields. A class
that defines `__eq__` but not `__ne__` keeps tuple's `!=`, which compares a tuple and declines
another value, as an `IntEnum`'s, `IntFlag`'s or `StrEnum`'s keeps int's or str's
([test](../../tests/programs/classes/ne_builtin_base.py)).

`collections.namedtuple()` makes such a class at compile time: a module's top-level
`NAME = namedtuple(typename, field_names, *, rename=False, defaults=None, module=None)` with
literal arguments (the field names in a string, separated by commas and/or spaces, or a list or
tuple of strings; the defaults a list or tuple of constants) is a NamedTuple named `typename`
whose fields have no annotations. It is a [class template](#class-templates-and-generic-classes):
each call that makes an object types its fields, and `_replace()` with a value of another type
makes an object of another specialization. Its objects behave as above, with
`_field_defaults`, the class's own dict, through the class and its objects; CPython's errors
for invalid names (`rename=True` renames them) and for too many defaults are compile errors.
`NAME.__doc__ = "..."` and `NAME.field.__doc__ = "..."` are accepted, but Pystachy keeps no
docstrings of classes, so reading one is rejected.

Static and class methods can be called through their class or an instance, subject to the
inheritance restrictions below. See [compatibility](compatibility.md#classes-dataclasses-and-namedtuples)
for dataclass options and further restrictions.

### Slots

Literal `__slots__` strings, tuples and lists restrict instance field writes when every
base also declares slots. A subclass without slots, or with an unslotted base, may add
fields. Dynamic slots, private slot names, `__dict__` and `__weakref__` slots are
unsupported. The `__slots__` class attribute remains readable through the class or an
instance; changing its value does not change the declared slots. Instance rebinding
of `__slots__` is unsupported, as are base-typed reads when subclasses use different
metadata types, or when an exception subclass overrides the metadata (read through
the concrete class instead). Slot violations are compile errors rather than catchable
exceptions. Repeated slot declarations and class variables or methods shadowing inherited
slots are also unsupported, as are new slots shadowing inherited methods, properties or
class variables.

### Nested classes

A class statement in the body of a class statement of a module's body makes a class of the
module, as CPython's does: `Outer.Inner` reads it, also from other modules, its
`__qualname__` is `Outer.Inner` and its `__name__` `Inner`, and later statements of the outer
body (annotations, defaults, bases, a comprehension's first iterable) read it as `Inner`, as
CPython's class scope does ([scope](../../tests/programs/classes/class_nested_scope.py)), while
`Outer.Inner` raises NameError until the outer class statement ends, as CPython's attribute is
unbound until then ([test](../../tests/programs/classes/class_nested_unbound.py)). Under a
private name, `__Inner`, the outer class binds `_Outer__Inner`, as CPython mangles it
([test](../../tests/programs/classes/class_nested_private.py)). Errors about its objects name it
`Inner`, as CPython's do, also through `Any` and protocols, while its repr and a property's
errors give `Outer.Inner` ([test](../../tests/programs/classes/class_nested_names.py)). It may
nest classes itself, name itself in a quoted annotation, be a dataclass, a `NamedTuple`, an
enum class or an exception class, and other classes may derive from it
([test](../../tests/programs/classes/class_nested.py),
[enums](../../tests/programs/classes/class_nested_enum.py),
[exceptions](../../tests/programs/classes/class_nested_exc.py)). The outer class binds it as a
class attribute, so `self.Inner(...)` makes one; an enum class, and a class nested in a
dataclass or `NamedTuple`, is no class attribute, so its outer class's objects do not read it
([test](../../tests/errors/classes/class_nested_enum_attr.py)), though `hasattr()` finds it.
A nested [class template](#class-templates-and-generic-classes), whose `__init__` has
unannotated parameters, has no class object that is a value, so no class attribute holds it;
`Outer.Inner(...)`,
`self.Inner(...)` and `cls.Inner(...)` make its objects as `Inner(...)` makes them at module
level, also through a class deriving from the outer one or from another module, and
`hasattr()` finds it ([test](../../tests/programs/classes/class_nested_template.py)). So do an
alias the outer body binds (`Alias = Inner`), and a class can derive from it
([test](../../tests/programs/classes/class_nested_template_names.py)). Reading
it as a value ([test](../../tests/errors/classes/class_nested_template_value.py)), through an
object whose class may be a subclass that binds the name otherwise
([test](../../tests/errors/classes/class_nested_template_override.py)), and an instance
attribute of its name ([test](../../tests/errors/classes/class_nested_template_attr.py)) are
errors.
Pystachy makes a nested class before the class around it, so a call that CPython runs first,
in that class's decorators, bases or body before the nested class, is an error
([test](../../tests/errors/classes/class_nested_after_call.py)), as is one whose decorators or
bases read a name that the outer body binds before it, which CPython reads in that body's scope
([test](../../tests/errors/classes/class_nested_scope_base.py)), and so are a decorator of the
outer body that reads a nested class ([test](../../tests/errors/classes/class_nested_deco_name.py))
and classes nested in an enum class, a generic class of PEP 695 or a class of an `if` or `try`
statement.

### Classes inside functions

A class statement directly in the body of a function that runs at most once makes a class of the
module: the main program's function or method that one call runs, which the module's code, or
another such function, makes outside loops, comprehensions and lambdas (`main()`, or a test
method that a harness calls once). CPython makes one class object then too, which Pystachy makes
before the module statement that runs the function. Its `__qualname__` is CPython's
(`report.<locals>.Square`), and the function's code after the statement reads it, as do its own
methods, also in quoted annotations ([test](../../tests/programs/classes/local_class_once.py));
it may be a dataclass, an enum class, an exception class or a `NamedTuple`
([test](../../tests/programs/classes/local_class_test_method.py)). What the class statement does
must not tell when it runs: its decorators are `dataclass`, `total_ordering`, `final` or
`unique`, its bases and class-body values are names, attributes and literals (no calls but
`dataclasses.field()`), and its methods read none of the function's own names but the classes it
defines before.

A function that may run more than once makes a new class at each run in CPython. Pystachy makes
one class for all runs, before the function's module statement, where no object of one run's class
can meet one of another's, so that nothing tells the classes apart
([test](../../tests/programs/classes/local_class_multirun.py),
[loop](../../tests/programs/classes/local_class_called_in_loop.py)). The function is no generator,
decorated function or special method but `__init__`, and calls itself through no function or method
its code names ([rejection](../../tests/errors/classes/local_class_multirun_recursion.py)). It is
one that Pystachy compiles anyway: the module's code calls it outside an `if` statement (but
`if __name__ == "__main__"`), as does a function so compiled, or each of its parameters and its
result are annotated with builtin types (and a method's class takes part in no inheritance). A
template function that nothing calls is never compiled, so its classes stay unchecked, as CPython
never runs them ([test](../../tests/programs/classes/local_class_template_uncalled.py)). Every
run's class must be alike: its bases are the function's other classes, `object` or builtin
exceptions (not a class of the module or of lib, enum classes included, whose methods could keep
its objects: [rejection](../../tests/errors/classes/local_class_multirun_module_base.py)), its
class attributes and its methods' defaults are literal constants, or a `__slots__` tuple of them
([rejection](../../tests/errors/classes/local_class_multirun_class_global.py),
[slots](../../tests/programs/classes/local_class_multirun_slots.py)), no code stores an
attribute of the class ([rejection](../../tests/errors/classes/local_class_multirun_counter.py)),
and it defines no `__init_subclass__`. The types decide where its objects may be: in the
function's locals and in the parameters, locals, results and fields of its classes' methods
([operations](../../tests/programs/classes/local_class_multirun_ops.py)), but in no result or
parameter of the function ([rejection](../../tests/errors/classes/local_class_multirun_returned.py)),
global, field of another class, other function, lambda or closure
([rejection](../../tests/errors/classes/local_class_multirun_kept_template.py)), and as no value of
another type that could hold them unseen (a base class, `object`, `Any`, a protocol or a
`Callable`: [rejection](../../tests/errors/classes/local_class_multirun_object_field.py)). A local
exception class is raised only inside a `try` of the function that catches it, by its name, a local
base's name, or a builtin base's or bare `except` that binds no name, and does not raise it again
([test](../../tests/programs/classes/local_class_multirun_exc.py),
[rejection](../../tests/errors/classes/local_class_multirun_except_saved.py)); a raise inside an
except clause that caught one is safe while `__context__` is an error
([rejection](../../tests/errors/classes/local_class_multirun_context.py)).

The methods of a class inside a function, which runs at most once or more, may read the
function's variables that it binds once before the class statement: a parameter, or one
assignment directly in its body, which nothing binds again (no augmented assignment, loop, `del`,
walrus, `global` or `nonlocal`: [rejection](../../tests/errors/classes/local_class_capture_rebound.py),
[if](../../tests/errors/classes/local_class_capture_under_if.py)). Each object of the class takes
their values as it is made, by the function or by the class's own instance methods, and its
methods read them there, as CPython's cell holds them; a mutable value is the same object
([test](../../tests/programs/classes/local_class_capture.py),
[runs](../../tests/programs/classes/local_class_multirun_capture.py),
[collection](../../tests/programs/classes/local_class_multirun_capture_gc.py)). Only instance
methods read them, not inside a function or lambda they hold
([rejection](../../tests/errors/classes/local_class_capture_nested_def.py)), and a method whose own
parameter or local has the name reads its own
([test](../../tests/programs/classes/local_class_capture_shadow.py)); the class has no base, no
`__slots__` and no decorator but `total_ordering` or `final`, defines no `__new__`, no class derives from it,
and only calls of its name make its objects, without `*args` or `**kwargs`
([rejection](../../tests/errors/classes/local_class_capture_class_value.py)). A class attribute
that reads one stays an error ([rejection](../../tests/errors/classes/local_class_capture_class_attr.py)),
as do a class inside a loop, an `if` or a nested function, which name the reason. A program that
names functions or attributes by names it computes at run time (`getattr(o, name)`, `globals()`)
keeps them all errors ([rejection](../../tests/errors/classes/local_class_computed_getattr.py));
`getattr()`, `hasattr()`, `setattr()` and `delattr()` of a string literal do not
([test](../../tests/programs/classes/local_class_literal_getattr.py)).

## Single inheritance

An ordinary class may derive from one previously declared ordinary class, including an
imported class. Annotate its `__init__` parameters. Constructor arguments may be generic
when all fields retain one fixed concrete layout; a layout-specialized class template takes
part in a hierarchy as the [root of its specializations' hierarchies](#subclasses-of-class-templates).
A generic base without its own `__init__` supports the
[visitor subset](#explicit-generic-classes); a base whose constructor binds type variables
supports one specialization as a base (`class IntBox(Box[int])`), and subclasses passing
through their own type variables remain unsupported. Fields retain their
declared or inferred types, and the existing field-inference rules still apply.

Subclasses inherit fields, class attributes, methods and `__init__` when they do not define
their own. Instance methods can override inherited methods. Calls through a base annotation
or `list[Base]` select the receiver's concrete implementation, including calls made inside
inherited methods and bound methods. Each possible implementation must accept the call's
arguments, and its results must have a common supported type.
Converting a bound method to `Callable` also requires compatible parameter types and
annotated return types throughout that method's hierarchy, preserving method equality
across base and derived views of the same receiver.

A value that is an object of one of several classes of one hierarchy has their nearest common
base as its type: the arms of `Circle(r) if c else Square(s)` (also a comprehension's item),
the operands of `or` and `and`, and the items of a list or set display or a dict display's
values. `[Circle(1.0), Square(2.0)]` is a `list[Shape]`, which takes another subclass's
objects later. An expected type keeps its rules: where it is a class that this base is not, such
as one of the classes, the error stays, and classes with no common base need an annotation, such
as a [reference union](#native-reference-unions).

`super().method(...)` starts at the base of the class defining the method, even when a further
subclass inherits that method. `super(C, self)` may name that class or one of its ancestors;
`Base.method(obj, ...)` explicitly selects the named base's implementation. These forms keep
the concrete receiver for further method calls. Runtime `isinstance(obj, Derived)` checks the
hierarchy and narrows a base-typed local or parameter on the matching path, exposing derived
fields and methods. This also works after `assert isinstance(obj, Derived)` and a guard such
as `if not isinstance(obj, Derived): return`. The reference and its native representation stay
unchanged; calls still select the actual subclass's override. Reassignment and control-flow
joins discard refinements that no longer hold. Globals, fields and locals assigned by a
`nonlocal` closure are not refined; copy a reference to a stable local and test that local.
A tuple of derived classes, `isinstance(obj, (A, B))`, refines it to the union `A | B`, whose
fields and methods are those every member declares. Where something the function does with that
union does not compile (`hash(obj)`, or passing it where the base type is expected), or where
the union would type storage outside the function (the first value of a module global or field
that only None has held, also as a list's items, or the items of an empty global list, dict or
set), the function is compiled with the base type instead, as
without the test. Functions whose return
type is inferred, module code and programs that opt in to dynamic `Any` keep the base type.
Exception-class narrowing retains its existing restrictions.

An explicit `C.method(obj, ...)` call evaluates all arguments before entering the method,
including when the class-typed `obj` is `None`. A body that does not dereference it can
complete; a field or method lookup on it raises at that lookup. In `obj.method(...)`, the
receiver's attribute lookup still happens before argument evaluation.

A class that derives from `abc.ABC`, or whose statement passes `metaclass=abc.ABCMeta`, has
abstract methods: those decorated with `@abstractmethod` (also under `@property`,
`@classmethod` or `@staticmethod`) until a subclass defines them again. Making an object of a
class with an abstract method left raises CPython's `TypeError` once the arguments are
evaluated ([abc](../../lib/compatibility.md#abc)).

A class may derive from one of `collections.abc`'s classes, or typing's name of one, also
subscripted: `class Lower(MutableMapping[str, int])`, `class Ticks(Iterator[int])`. It defines
the abstract methods and inherits the others, which CPython's `_collections_abc.py` writes
(`Mapping.get`, `keys()`, `MutableMapping.update`, `Sequence.index`, `Set`'s operators); the
subscript types nothing, as the class's own annotations type its methods
([test](../../tests/programs/classes/abc_mutable_mapping.py),
[limits](../../lib/compatibility.md#collectionsabc)).

Instance reads of class attributes honor subclass defaults and instance assignments. A class
attribute may be rebound through its defining class; assigning an inherited attribute through
a subclass that has not declared its own default is unsupported.

A subclass may override a static or class method with one of the same kind. A call through
a class name uses that class's method, and an inherited class method's `cls.m()` calls the
method of the class it was called through. Calls are not dispatched on an object's class, so
calling an overridden static or class method through a base-typed object is rejected.

A `@dataclass` class may derive from another dataclass. Its fields follow the base's, whose
defaults, factories and options it keeps; a field it declares again, with the same type, keeps
its place and has only the new default and options. The methods `@dataclass` writes replace
inherited ones, and the comparisons it writes decline (return `NotImplemented` for) an object
of another class, so `Base(1) == Derived(1)` is false. `replace()` of a base-typed object
makes an object of its own class.

A class may also take identity decorators, which CPython applies to it unchanged:
`typing.final` (also above `@dataclass`) and [`mypy_extensions`](../../lib/README.md#runtime-services)'
`trait` and `mypyc_attr(...)` with constant arguments. The class is compiled as if
undecorated; reading their names still raises `NameError` where their imports have not run,
and `__final__` is not set (reading it is a compile-time error).

Subclasses of builtin types other than [`list` and `dict`](#subclasses-of-list-and-dict),
NamedTuple inheritance, inheritance between a dataclass and a class that is not one, other
decorated subclasses, field/method name collisions, and overriding a method with another kind
of method are unsupported. Inherited class methods using `cls` retain restrictions on default
values, imports and calls through a base-typed object. Exception classes follow the [exception
rules](semantics.md#user-exception-classes).

### Method-only secondary bases

An ordinary class can also name independent, fieldless bases after the first, as in
`class IRVisitor(ExpressionVisitor, StatementVisitor)` or
`class Square(Shape, Describable, Comparable)`, and a subclass of such a class can add more
([test](../../tests/programs/classes/inheritance_secondary_several.py)). Instance fields use the
first base's layout. A call through any base uses the concrete receiver's implementation.
All views refer to the same object. Boxed as `Any`, an object of a class with one secondary
base keeps them; one with several is rejected
([error test](../../tests/errors/classes/dynany_secondary_several.py)). An `isinstance`
test between the base types checks the receiver's class tag.

A secondary base must be a plain root class, or derive from such classes alone (below), with
ordinary instance methods, which may be
marked `@abstractmethod` (without `abc.ABCMeta`) and may name the type variables of a generic
base that binds nothing ([generic classes](#explicit-generic-classes)). Its
methods may call another method declared on the same base, for example
`self.write(data)`. These calls use the concrete receiver's override. Other uses
of the receiver, including reading a field the base does not declare (below) or capturing a
bound method, are unsupported.
A secondary base and the primary hierarchy must declare distinct method names, and so must two
secondary bases, also where the class overrides the method
([error test](../../tests/errors/classes/inheritance_secondary_conflict.py),
[overridden](../../tests/errors/classes/inheritance_secondary_override_overlap.py)). Overrides of secondary
methods must keep their parameter and return types (but those that name a generic base's type
variables). They may return a class derived from the one that the base's method returns
([test](../../tests/programs/classes/inheritance_traits_covariant.py)), and may widen
positional-only parameters to accept keywords. The primary hierarchy
and the class that combines the bases may call `super()` only for methods that no secondary
base defines: CPython's method resolution order puts the secondary bases after the primary's,
where such a call could find them. Abstract base classes (`abc.ABC`), `__slots__` in the
combined hierarchy (but with traits, below), and secondary bases with class attributes,
property setters or special methods other than `__init__` are outside this subset. Single
inheritance from the combined class works, `super()` included.

A secondary base may have an `__init__` that stores its attributes (`self.size = size`): they
are its declared attributes (below), fields of each class that combines it, whose own `__init__`
calls it as `Sized.__init__(self, ...)`, as CPython's code calls a mixin's
([test](../../tests/programs/classes/inheritance_secondary_init.py)). Where neither the class nor
its primary chain defines `__init__`, the base's makes the class's objects, as CPython's method
resolution order finds it there; where two secondary bases define one, that is an error
([test](../../tests/errors/classes/inheritance_secondary_init_two.py)). The class's own `__init__`
may take other parameters. Its `super().__init__()` would reach the next class of the combining
class's method resolution order, which depends on that class: not supported
([test](../../tests/errors/classes/inheritance_secondary_init_super.py)).

A secondary base may declare attributes by annotation alone, as mypy's plugin interfaces do
(`options: Options`, `path: str`;
[test](../../tests/programs/classes/inheritance_secondary_attrs.py)). Each is a field of the
class that combines the base, typed by the annotation; that class's code and the base's own
methods, its `@contextmanager` methods included, store and read it. A value of the base's type
reads and stores `o.name` by the object's own class, which costs a test of its class tag, and
an object that never stored the attribute raises CPython's `AttributeError`. Bases of one class
may declare an attribute alike; one that the class meets with another type, a class attribute
or a method is rejected
([error test](../../tests/errors/classes/inheritance_secondary_attr_types.py)). `del`, class
patterns and `vars()` do not reach such an attribute through the base's type, and a generic
base's attribute cannot name its type variables.

A secondary base may derive from another, as an interface that extends one does (mypy's
`TypeCheckerSharedApi(CheckerPluginInterface)`;
[test](../../tests/programs/classes/inheritance_secondary_chain.py)): the class is of both
types, each class of that chain follows the rules above, and none of them is a class of the
primary chain (that is a trait, below). A secondary base's `@property` getter, abstract or not,
is a method like its others, which the class may override with a property
([test](../../tests/programs/classes/inheritance_secondary_properties.py)). An object of a class
whose secondary base derives from another cannot be an `Any` value
([error test](../../tests/errors/classes/dynany_secondary_chain.py)).

A secondary base may also be a trait, as mypyc compiles them: a direct subclass of a class on
the primary base's chain, above the primary base itself, that adds no fields (at most
`__slots__ = ()`, no class attributes, no `__init__` and no stores to the instance), such as
mypy's `Statement(Node)` in
`class FuncDef(FuncItem, SymbolNode, Statement)`
([test](../../tests/programs/classes/inheritance_traits.py)). Objects of the combined class begin
with the fields of the class they share, so a value of the trait's type reads them. A trait's
methods may read the instance and be properties, class or static methods, abstract or not, but
may not call `super()`. Methods resolve in CPython's C3 order: the first class there whose body
defines a method, among the class, its primary chain and its traits (also those of its primary
base), gives it, and a trait's property replaces an inherited property whole, with its setter
and deleter. A class's traits, its primary base's included, derive from the same class, and a
trait's class method that overrides one of that chain's may not use `cls`. A method that a trait
and the primary chain define apart, which their shared class does not, gives bound methods that
compare equal through either base but cannot become a `Callable`. `__slots__` in such a
hierarchy needs every trait to declare `__slots__ = ()`.

### Subclasses of list and dict

A class may name `list`, `list[T]`, `dict` or `dict[K, V]` as its one base, as
`traceback.StackSummary`, `functools._HashedSeq`, the `email` package's `TokenList`,
`urllib.parse._Quoter` and pytest's `_bestrelpath_cache` do. Its objects are lists or dicts to
every operation the class does not define: indexing, slices, item stores and deletion,
`len()`, truth, iteration and the builtins that iterate, `in`, `repr()` and `str()`, the
comparisons, the operators (`+`, `*`, `+=`, `|`, `|=`) and the builtin's methods. An object
begins with the builtin's header, followed by the class's own fields, so such an operation is
the builtin's own code on the same pointer: the same runtime calls and inline paths, with no
class test (an object that may be `None` is tested for it first, as a `list[T] | None` is, and
raises CPython's error). The class keeps its methods, fields set in `__init__`, class
attributes, properties, `__slots__`, `__hash__` and any special method it defines;
`type(x).__name__` is its name, and `isinstance(x, list)` or `isinstance(x, dict)` is true.

The class's `__init__` may call `super().__init__()` or `super().__init__(items)`, and its
methods reach the builtin's own methods, and its `__getitem__`, `__setitem__`, `__delitem__`
and `__contains__`, through `super().m(...)`, `list.m(self, ...)` or `dict.m(self, ...)`, as
an `OrderedDict` or a case-insensitive dict that overrides item access does; the class's own
`__setitem__` and the others then serve `o[k] = v`, `o[k]`, `del o[k]` and `k in o`. A class
without `__init__` is made by `C()` or `C(items)` (and, for a dict, keyword arguments), as
`list()` and `dict()` make one. The builtin's own operations call none of the class's methods,
as in CPython: `C(items)`, `+=`, `extend()` and `update()` fill the object as the builtin does
where the class defines `append()`, `extend()` or `__setitem__`. Each comparison operator is
the builtin's unless the class defines that operator's method, so a class that defines
`__eq__` alone still compares `!=` as the builtin does, and a right operand whose class
defines the reflected method is asked first. Compared with an object of another class that
defines the comparison, the object is that method's argument as it is, in either operand order:
`isinstance(other, C)` holds there and `type(other)` is `C`
([test](../../tests/programs/classes/builtin_subclass_compared_operand.py)). Compatible
`list[T]` and `dict[K, V]` parameter annotations, including optional forms, ordinary
helpers and closures, retain that class by compiling the function for its actual argument
([ordinary functions](../../tests/programs/classes/builtin_subclass_compared_annotations.py),
[closures](../../tests/programs/classes/builtin_subclass_closure_parameter.py)). A reflected
method's possible `None` argument no longer forces every comparison to lose its subclass;
the method receives `None`, and an operation on it raises when that operation runs
([test](../../tests/programs/classes/builtin_subclass_compared_nullable.py),
[annotated method](../../tests/programs/classes/builtin_subclass_storage_annotated_eq.py)).
The first append in such a method may also infer a bare base's item type
([test](../../tests/programs/classes/builtin_subclass_bare_compared.py)). Shared storage is
described below.

Every comparison keeps its original object. If the method's parameter, helper or storage
cannot retain that class, compilation reports the unsupported conversion. It cannot retry
with a plain container argument that changes the method's class observations.
Supported inferred shared storage remains accepted
([stored values](../../tests/programs/classes/builtin_subclass_compared_stored.py),
[several sites](../../tests/programs/classes/builtin_subclass_compared_stored_sites.py),
[several classes](../../tests/programs/classes/builtin_subclass_compared_stored_classes.py)).
A class that defines `__eq__` but not `__ne__` keeps the container's `!=`. Tuple searches
(`in`, `count()`, `index()`) use the subclass for compatible comparison annotations and
otherwise retain their existing method-admission limits
([test](../../tests/programs/classes/builtin_subclass_tuple_search.py),
[#1763](https://github.com/den-run-ai/pystachy/issues/1763)). A slice, `+`, `*`,
`|` or `copy()` makes a plain list or dict, as in CPython. Without `__eq__` and `__hash__` the objects are unhashable, as
lists and dicts are.

A dict subclass's `__missing__` is called by `d[key]` and `d[key] op= value` where `key` is not
there, as CPython's `dict.__getitem__` calls it, and by nothing else (`get()`, `in`,
`setdefault()` and `pop()` never call it); `__missing__` may store the key and may leave its
parameter unannotated. The key must have the dict's key type: a `bool` looked up among `int`
keys is rejected there.

A bare base takes its item types from the first item stored into one of its objects, as an empty
list or dict does: an item that `C(items)`, `super().__init__(items)`, `append()`, `insert()`,
`extend()`, `update()`, `setdefault()`, `+=`, `|=`, an item or slice assignment or a `d[key]`
read whose `__missing__` returns a value stores or gives, in any function. Name the types in the
base (`class C(list[str])`, `class D(dict[str, int])`) where nothing stores an item or where
items of different types are stored; all objects of the class, and of its specializations, hold
one item type.

An object keeps its class in variables, fields, specialized parameters and containers such
as `list[C]`. A closed union may combine several subclasses with the same exact builtin
base, also with that builtin type: `Stack | Queue | list[int]`, for example. Its tagged
storage preserves the original objects and their aliases; comparisons, formatting, type
tests and method calls select the stored member. Container equality and searches test the
objects' identity before calling `__eq__`, even when separate union boxes hold the same
object; direct `==` still calls the method
([union](../../tests/programs/classes/builtin_subclass_storage_union.py),
[identity](../../tests/programs/classes/builtin_subclass_storage_identity.py)). Indexing,
iteration, slices, item mutation and deletion can borrow the common builtin payload where
all members inherit the corresponding operation
([lists](../../tests/programs/classes/builtin_subclass_storage_operations.py),
[dicts](../../tests/programs/classes/builtin_subclass_storage_mapping.py)).

A single fresh list or dict display may infer such tagged item storage from subsequent
`append()`, `insert()`, `setdefault()` or indexed stores. A simple alias chain, including
compatible annotated aliases, keeps the original allocation and its item layout; an
annotated fresh display can also retain the subclasses. Compatible nested container
parameters specialize for that actual storage, without reinterpreting tagged slots as
plain container pointers
([alias](../../tests/programs/classes/builtin_subclass_storage_alias.py),
[dict values](../../tests/programs/classes/builtin_subclass_storage_dict.py),
[annotated helper](../../tests/programs/classes/builtin_subclass_storage_annotated.py),
[annotated aliases](../../tests/programs/classes/builtin_subclass_storage_annotated_alias.py)).
A specialized helper's stores may request the same tagged storage at its caller's fresh
allocation, also through another helper; the call keeps the original container and items
([test](../../tests/programs/classes/builtin_subclass_storage_parameters.py)).

A builtin `list(...)` allocation may also acquire tagged items. Its new outer list keeps
its elements' original identities while leaving the source list's storage unchanged
([test](../../tests/programs/classes/builtin_subclass_storage_constructor.py)). An
undecorated, unannotated helper whose only executable statement returns its sole argument
or a module binding may preserve that allocation's provenance. The call still executes;
its result and the original allocation share the same item layout
([argument return](../../tests/programs/classes/builtin_subclass_storage_constructor_alias.py),
[module return](../../tests/programs/classes/builtin_subclass_storage_parameter_origin.py),
[scope and aliases](../../tests/programs/classes/builtin_subclass_storage_transparent_helpers.py)).

Instance fields and shared class defaults can infer the same tagged storage. Every
initializer and later writer must construct that layout or propagate its requirement to
the source allocation before compilation succeeds. This includes annotated constructor
parameters, replacements through class or instance attributes, and inherited fields.
All instances use the final field layout, while distinct allocations stay distinct and
existing aliases keep their original containers
([aliases and separate instances](../../tests/programs/classes/builtin_subclass_storage_field_alias.py),
[dict field](../../tests/programs/classes/builtin_subclass_storage_field_dict.py),
[constructor aliases](../../tests/programs/classes/builtin_subclass_storage_field_constructor_alias.py),
[class defaults and replacements](../../tests/programs/classes/builtin_subclass_storage_field_default_replaced.py),
[subclass writer](../../tests/programs/classes/builtin_subclass_storage_field_subclass_alias.py)).
Several assignment targets that receive one list or dict use the same layout and keep
the same object. A computed receiver and a literal-name `setattr()` retain Python's
evaluation order and check the actual destination field
([shared allocation](../../tests/programs/classes/builtin_subclass_storage_field_multiple_targets_reversed.py),
[computed receiver](../../tests/programs/classes/builtin_subclass_storage_field_call_receiver.py),
[reflective writer](../../tests/programs/classes/builtin_subclass_storage_field_literal_setattr.py)).
List and dict defaults can also infer tagged items at the definition that creates them.
The default still evaluates once when that definition runs, in its defining scope.
Omitted-argument calls and a generic function's specializations share that original
default object. Repeated calls through one closure share its default, while separate
executions of the closure's definition create separate default objects. Explicit
arguments keep their own allocations and aliases
([shared default and explicit arguments](../../tests/programs/classes/builtin_subclass_storage_default_alias.py),
[dict default](../../tests/programs/classes/builtin_subclass_storage_default_dict.py),
[evaluation order](../../tests/programs/classes/builtin_subclass_storage_default_creation_order.py),
[closure defaults](../../tests/programs/classes/builtin_subclass_storage_closure_default_alias.py),
[generic defaults](../../tests/programs/classes/builtin_subclass_storage_generic_default_unannotated.py)).

Where the program stores such an object as an item of its builtin type itself, a `Stack`
among the items of a `list[list[int]]` or the values of a `dict[str, list[int]]`, every
container of the program whose items are that builtin type holds the whole family
(`Stack | Queue | list[int]`) as tagged items, whatever allocated it: an arbitrary call's
result, a parameter and an alias then share one layout, and the compiler needs no allocation's
provenance. Reading those items tests their tag, in containers that never hold a subclass too.
Where that wider layout would reject a program, or reach dynamic `Any` where the union has no
box, the compiler drops it and widens only the containers that alias the stored one
([unrelated read](../../tests/programs/classes/builtin_subclass_storage_unrelated_read.py),
[`Any` slice](../../tests/programs/inference/dynany_builtin_subclass_storage_slice.py)).
Items inferred as one class instead (`list[Stack]`) still require a known allocation and
checked writers to hold another member; where provenance cannot be established, declare
the union at the allocation, for example `list[Stack | list[int]]`. An unsupported
conversion is reported instead of silently erasing the stored object's class.

Other conversions into a declared base-container layout, dynamic `Any` storage, and
`copy.copy()` or `copy.deepcopy()` remain rejected; `list(x)` and `dict(x)` explicitly copy
the items. Ordinary compatible parameter annotations keep the subclass, and a helper that
returns its specialized parameter returns that original object. `issubclass(C, list)` and
`issubclass(C, dict)` hold ([test](../../tests/programs/classes/builtin_subclass_issubclass.py)).
Other builtin bases than these and [`set` and `frozenset`](#subclasses-of-set-and-frozenset)
(`str`, `int`, `tuple`, ...), a class
deriving from such a class, such a class in multiple inheritance or with a decorator, a
`TypeVar` item type, `__new__`, `C.fromkeys()`, special methods called through `super()` other
than `__init__`, `__getitem__`, `__setitem__`, `__delitem__`, `__contains__`, `__len__`,
`__repr__` and `__str__` (`__iter__`, `__eq__`, ...), slices of an object whose class defines
`__getitem__`, and sequence patterns in `match` on such an object are unsupported.

### Subclasses of set and frozenset

A class may name `set`, `set[T]`, `frozenset` or `frozenset[T]` as its one base. Its objects
begin with a set's header, as those of a [list or dict subclass](#subclasses-of-list-and-dict)
begin with theirs, and are sets or frozensets to every operation the class does not define:
`len()`, truth, `in`, iteration and the builtins that iterate, the comparisons (subset tests,
also against a frozenset or a set), the operators `|`, `&`, `-` and `^`, and the builtin's
methods ([set](../../tests/programs/classes/builtin_set_basic.py),
[frozenset](../../tests/programs/classes/builtin_frozenset_basic.py),
[methods](../../tests/programs/classes/builtin_set_methods.py)). The operators, `copy()` and
`union()` make a plain set, or a plain frozenset where the left operand is a frozenset or derives
from one, as in CPython; `frozenset(x)` and `x.copy()` of a frozenset subclass's object make a new
frozenset. `set(x)`, `frozenset(x)`, `update()`, `union()`, `|=` and the other operators and
methods read the object's own elements also where its class defines `__iter__`, as CPython's do;
`in`, `len()`, iteration and `isdisjoint()` call the class's `__contains__`, `__len__` and
`__iter__` ([test](../../tests/programs/classes/builtin_set_override.py)). `|=`, `&=`, `-=` and
`^=` change a set subclass's object in place and keep it. `repr()` and `str()` name the class,
`Tags({1, 2})` or `Tags()`, as CPython's do for any object that is not exactly a set.

A set subclass is made by `C()` or `C(items)` where it defines no `__init__`; its own `__init__`
may call `super().__init__(items)`, which clears the object and adds the items, or not call it
([test](../../tests/programs/classes/builtin_set_init.py)). A frozenset subclass takes its items
from the constructor's first argument, as `frozenset.__new__` does, before its own `__init__`
receives the same arguments; `super().__init__()` there takes no arguments
([test](../../tests/programs/classes/builtin_frozenset_init.py)). A bare base takes its element
type from the first element stored by `add()`, `update()`, `|=`, `C(items)` or
`super().__init__(items)` ([test](../../tests/programs/classes/builtin_set_bare.py)).
A set subclass's objects are unhashable unless the class defines `__hash__`; a frozenset
subclass's objects hash as frozensets do, so they serve as dict keys and set elements, unless the class
defines `__eq__` alone ([test](../../tests/programs/classes/builtin_frozenset_hash.py)).
`isinstance()`, `issubclass()` and the `collections.abc` classes answer as for the builtin, and a
`set[T]` or `frozenset[T]` parameter compiles for the subclass's object
([test](../../tests/programs/classes/builtin_set_params.py)); a function that returns that
parameter returns the object itself
([test](../../tests/programs/classes/builtin_set_returned.py)), but not where another of its
returns is a plain set ([test](../../tests/errors/classes/builtin_set_returned_mixed.py)). Objects are collected as a set's
are ([test](../../tests/programs/classes/builtin_set_gc.py)).

Storing or passing such an object where a plain set, a frozenset or a dynamic `Any` value is
expected, `copy.copy()`, `copy.deepcopy()`, a class
deriving from such a class, multiple inheritance, a decorator, `__new__`, class patterns in
`match`, an in-place operator on a frozenset subclass's object (CPython rebinds the variable to a
new frozenset), `super().__init__(items)` in a frozenset subclass (CPython raises `TypeError`)
and a frozenset subclass whose `__init__` has unannotated parameters are rejected at compile time.
