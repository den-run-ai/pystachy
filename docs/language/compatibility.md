# CPython compatibility

Known differences and compile-time restrictions, using CPython 3.13 as the reference.
This is a guide to known limits, not a guarantee that every other Python program compiles.

| Find | Reference |
|---|---|
| Code that compiles but behaves differently | [Deviations](#deviations-from-cpython) below |
| Code rejected at compile time | [Restrictions](#rejected-rather-than-miscompiled) below |
| Supported language rules | [Types](typing.md), [execution](semantics.md), [modules](modules.md) |
| Module-specific APIs and gaps | [Library compatibility](../../lib/compatibility.md) |
| Experimental opt-ins | [Dynamic `Any`](../dynamic-any.md), [promoting ints](../python-int.md) |
| WebAssembly exception handling and host limits | [Wasm backend](../../wasm/README.md#what-differs-from-a-native-build) |
| How compatibility is checked | [Testing](../testing.md) |

## Deviations from CPython

These programs can compile and run with different results, errors or timing of effects.

### Numbers

| Case | Pystachy behavior |
|---|---|
| Ordinary `int` | Signed 64-bit. Oversized results, intermediates and `int()` conversions raise `OverflowError`. Use explicit [`mpz`](../mpz.md) or opt in to [promoting ints](#promoting-ints-opt-in-prototype). |
| `int ** negative int` | `ValueError`; `0 ** -1` still raises `ZeroDivisionError`. |
| An `int` for a `float` parameter | The function is [compiled for the `int`](typing.md#int-arguments-for-float-parameters), so where CPython computes with the `int` its body follows the two rows above: `w * h` of `2**40` and `2**40` raises `OverflowError`, and `base ** exp` of `10` and `-3` raises `ValueError`. Earlier releases rejected these calls at compile time ([deviation](../../tests/deviations/int_for_float_int_ops.py)). |
| Negative float to a fractional power | `ValueError`; CPython returns a complex number. |
| `typing.cast()` to an unbound alias | [`cast(T, v)`](typing.md#typingcast) does not check that a type alias, `NewType` or type variable named by `T` is bound where the call runs; CPython raises `NameError` when its statement, or the import that binds it there, has not run yet ([deviation](../../tests/deviations/typing_cast_alias_unbound.py)). A class is checked. |
| `complex` identity | Each imaginary literal, operation and `complex()` of a number makes a new object; CPython shares a module's equal constants, so `x = 1j; y = 1j; x is y` is true there ([deviation](../../tests/deviations/complex_identity.py)). A NaN part hashes as a NaN does (below). |
| `None` as `complex` in a union | A `complex` that holds `None`, stored where a union without `None` is declared, raises `TypeError`; CPython stores `None`, which mypy rejects ([deviation](../../tests/deviations/complex_union_none.py)). |
| NaN identity | Unboxed NaNs have no identity, including inside scalar union boxes and, where no module opts in to dynamic `Any`, a NaN boxed into `object` storage ([deviation](../../tests/deviations/object_nan_identity.py)): `nan in [nan]` is false. Container equality and sorting treat a shared NaN as distinct values. `hash(nan)` is 0, rather than an identity hash. |
| Empty `list[float]` | `sum(xs)` returns `0.0`, `sum(xs, 1)` returns `1.0`, and `math.prod(xs)` returns `1.0`; CPython preserves the integer start. |
| Native JSON | Typed `JSONValue` rejects integers outside 64 bits; dynamic `Any` decoding promotes them. Nesting is limited by recursion depth and a 2,000-container cap. See [JSON limits](../../lib/compatibility.md#json). |

**Masked arithmetic:** in `x & y`, a tree of `+`, `-`, `*` and `<<` under either
operand (including nested `&`, `|`, `^`) retains the low 64 bits at each step; shift
counts stay checked. With an exact, nonnegative opposite operand,
`(k * 0xCC9E2D51) & 0xFFFFFFFF` matches CPython. An oversized final masked result
raises only after the whole expression is evaluated
([deviation](../../tests/deviations/int_masked_overflow.py)).

<a id="bytearray"></a>

**bytearray:** a class of the subset (`lib/_pystachy_bytearray.py`) whose buffer no other code
holds: `bytes(b)`, a slice and a method's result are copies, and two names of one bytearray share
its changes. It has CPython's constructor forms, items, slices (read, assigned and deleted, with
steps; a generator assigned to one is read as CPython reads it), `append`, `extend`, `insert`,
`pop`, `remove`, `reverse`, `+`, `+=`, `*` (`int * bytearray` too), comparisons with `bytes` and
bytearrays on either side, and the methods `bytes` has here. Rejected as the program compiles:
`bytes + bytearray` (a reflected operator), `bytes | bytearray` annotations, `%` formatting, `title()`,
`istitle()` and `expandtabs()` (which `bytes` lacks too), a `range(...)` passed to `extend()` and a
`range()`, `map()`, `filter()` or `reversed()` assigned to a slice (pass `list(...)`), and a
bytearray given to `struct`, a file or another library function, which take `bytes(b)`. There is no
`memoryview`.

### Text and file positions

#### Unicode

`str` uses UTF-8 storage. Length, indexing, slicing, iteration, search offsets,
replacement, padding, formatting, tab expansion and text `read(n)` count **code
points**, not visible characters: combining marks count separately. `chr()`, escapes,
`ord()` and `repr()` use the same code points. Whitespace stripping/splitting, `splitlines()`
and `isspace()` recognize CPython's Unicode whitespace and line breaks.
`isalpha()`, `isalnum()`, `isdecimal()`, `isdigit()` and `isnumeric()` use Unicode
15.1.0 properties, matching the pinned CPython. Decimal digits, digits and numeric
characters are distinct: `"²".isdigit()` is true and `"²".isdecimal()` is false;
`"Ⅳ".isnumeric()` is true and `"Ⅳ".isdigit()` is false. Combining marks are not
letters, so `"e\u0301".isalpha()` is false. Bytes character tests remain ASCII-only.
See [storage and indexing costs](../internals.md#values-and-runtime).

`upper()`, `lower()`, `swapcase()`, `capitalize()`, `title()`, `casefold()`,
`isupper()`, `islower()` and `istitle()` use the same Unicode 15.1.0 data, as the
pinned CPython applies it to each character. A mapping may give two or three
characters (`"ß".upper()` is `"SS"`), titlecase letters keep their own form
(`"ǆ".title()` is `"ǅ"`), and a capital sigma lowers to its final form after a cased
letter where none follows (`"ΟΔΟΣ".lower()` is `"οδος"`). As in CPython, no locale
applies. Bytes case methods remain ASCII-only.

- **Invalid UTF-8:** a builtin UTF-8 text file's reads raise CPython's
  `UnicodeDecodeError`. A regular file raises where CPython does: when a read
  first reaches the 8 KiB chunk that holds the bytes, with CPython's position in
  that chunk ([test](../../tests/programs/io/io_utf8_decode_errors.py)). A pipe,
  terminal or device file raises at the read that returns the bytes, with their
  position in that read's text. After the error, reads go on after the chunk, as
  in CPython, but without a partial character or `\r` that CPython keeps from the
  chunk before. `sys.stdin` reads unchecked bytes, since CPython's handling there
  depends on the locale, and writes are unchecked. In a string holding such a
  byte, each invalid byte counts as one character
  for length, widths, padding, precision and `expandtabs()`, and in encodes: ASCII
  rejects it and Latin-1 writes the byte. Case methods keep such
  a byte and give it no case. `sys.stdin.read(n)` counts
  non-continuation bytes instead, so malformed input can return `len(text) > n`.
- **Surrogates:** U+D800–U+DFFF retain their three-byte encoding and can be printed
  or written to UTF-8 files; CPython normally raises `UnicodeEncodeError`.
  `sys.stderr` escapes them (including uncaught errors and `sys.exit()` messages).
  Their `repr()`, `ascii()` and `ord()` match CPython.

#### Codecs and files

- **Conversions:** `str.encode()`, `bytes.decode()` and `bytes(s, encoding)` support
  UTF-8, Latin-1 and ASCII, including codec aliases. Other codecs and the
  `namereplace` error handler raise `LookupError`.
- **Builtin text files:** UTF-8 and Latin-1 only. An unsupported constant encoding
  is rejected; one computed at runtime raises `NotImplementedError` on opening.
  Latin-1 reads convert bytes to UTF-8 strings; writing a character above U+00FF
  raises `UnicodeEncodeError` before any text is written. `write()` returns the
  character count for both encodings. [`TextIOWrapper`](../../lib/compatibility.md#io)
  has its own codec and buffering contract.
- **Text update modes (`+`):** in a UTF-8 file, a write after reads goes where
  CPython's read-ahead ended, including the longer chunks of a large `read(n)`. A
  Latin-1 file approximates it in 8 KiB chunks. After early exit from file iteration,
  CPython 3.13 retains read-ahead across a write, so its next read can return
  pre-write text
  ([Latin-1 large read](../../tests/deviations/io_rplus_big_read_latin1.py),
  [iteration](../../tests/deviations/io_iter_write_read.py)).

- **Text positions:** a text file's `tell()` is a position in bytes, which `seek()` takes
  back, as are 0 and `seek(0, 2)`; other offsets from the position or the end raise
  `io.UnsupportedOperation`, and a loop's `next()` makes `tell()` raise `OSError` until a
  `next()` finds the end or `seek()` runs, as in CPython
  ([test](../../tests/programs/io/file_text_seek_tell.py),
  [iteration](../../tests/programs/io/file_text_tell_next.py)). `tell()` right after a read
  that ended at a `\r`, with `newline` `None` or `""`, raises `NotImplementedError`: CPython's
  position then carries its decoder's state past 64 bits
  ([deviation](../../tests/deviations/file_text_tell_after_cr.py)).

- **Binary files:** `open()` supports literal binary modes. A computed binary mode
  raises `NotImplementedError` at runtime. See [binary file limits](../../lib/compatibility.md#binary-files)
  for argument/type restrictions and append buffering differences.

#### Formatting limits

- Width or precision above `10**8` raises
  `ValueError: Too many decimal digits in format string`. CPython accepts widths
  and most precisions up to `2**63 - 1`, and float precision up to `2**31 - 1`;
  its overflow messages differ (`width too big` / `precision too big`).
- `str.format()` of a format string computed at run time does not read an attribute or an
  item of an argument: a field such as `{0.real}`, `{0[1]}` or `{cfg[host]}` raises
  `NotImplementedError`, naming the field, where the formatter reaches it, after the fields
  before it are formatted; CPython reads the attribute or item. A malformed field name still
  raises CPython's `ValueError`
  ([deviation](../../tests/deviations/str_format_runtime_fields.py)).

### Containers and evaluation order

- **Dict views are snapshots.** `keys()`, `values()` and `items()` produce lists
  when evaluated: they print/compare as lists and miss later mutations, including
  those in later call arguments. `enumerate`, `zip`, `reversed`, and `in`/`min`/`max`
  over values can therefore miss size changes that CPython detects. Plain `for`
  loops and `iter()` over `d.items()` traverse the dict and detect size changes.
  Written directly in a test, `d.keys()` or `d.items()` of a dict variable, field or
  display is looked up by `in` and compared with another such view as a set, as
  CPython does: `{1: 0, 2: 0}.keys() == {2: 0, 1: 0}.keys()` is true.
- **Some typed lists restrict searches for an `object` value.** Lists of numbers, bools,
  strs, `None`, fixed tuples of these and unions of those types compare each item with the
  value for `index()`, `count()` and `remove()`. Membership tests do too when the compiler
  can identify a list display or comprehension, including a variable bound once to one.
  A stored `dict.keys()` or `dict.items()` view also has list storage, but CPython hashes
  the key. When the container might be a view (including a parameter or a reassigned
  variable), membership still raises `TypeError` for a class instance, a list, or a tuple
  containing one or more than 64 boxed values. Lists of `list[int]` items compare each item
  with the value in all four operations. Other list item types (including classes, bytes
  and other nested lists) and direct tests of `d.keys()` or `d.items()` still convert the
  value to the item type and may raise `TypeError` instead of comparing it
  ([deviation](../../tests/deviations/object_search_other_items.py)).
- **Set order differs.** String hashes are not CPython's randomized hashes;
  constant displays do not reuse CPython's frozenset constants or `.pyc` layouts.
  Identity-hashed objects depend on addresses in both runtimes. Use `sorted()`
  when order matters.
- **Set callbacks may run later.** `min()`/`max()` snapshot a set before calling
  `key=`, so size changes are not detected. `intersection()` and
  `intersection_update()` consume a generator expression before testing its items;
  CPython interleaves generation and testing.
- **An object meets each `int` key of its hash once, in the keys' order.** An object of a class
  looked up in a dict of `int` keys, such as a `dict[int, str]`, is compared by `__eq__` once
  with each key of its hash, in the order the keys were added. CPython follows its table's slots:
  it may compare a key again, and a key added after a deletion may come first. A counting or
  mutating `__eq__` can run fewer times
  ([deviation](../../tests/deviations/object_dict_int_key_eq_count.py)), and an object equal to
  several keys can find another of them
  ([deviation](../../tests/deviations/object_dict_int_key_order.py)). A program that opts in to
  dynamic `Any` keeps CPython's hashes and slots for such dicts.
- **A closed union's dict keeps its key type.** An item assigned through a
  [closed union](typing.md#operations-on-closed-unions) at an index of another type than
  the selected dict's keys raises `TypeError`; CPython adds the key
  ([deviation](../../tests/deviations/union_store_key.py)).
- **A closed union's str is no run-time format.** `value % number`, where a
  [closed union](typing.md#operations-on-closed-unions)'s value is a str that holds a
  conversion (`"%d items"`), raises `TypeError`; CPython formats with it
  ([deviation](../../tests/deviations/union_percent_format.py)). A number there takes the
  remainder, and a str without a conversion raises CPython's own `TypeError`.
- **`reversed()` of a NamedTuple calls `__len__` once.** Where its class defines `__len__`
  but not `__reversed__`, `list()`, `tuple()` and `sorted()` of that `reversed()` take no
  length hint from it, while CPython's ask the iterator for one, which calls `__len__` again.
  The items are the same
  ([deviation](../../tests/deviations/namedtuple_reversed_len_hint.py)).
- **Hash callbacks can repeat.** `dict.fromkeys(set_of_objects)` recomputes user
  hashes; CPython reuses the set's hashes. `cache()`/`lru_cache()` may hash an
  argument more than once per call; CPython does so once.
- **Some consumers materialize inputs.** `min()`/`max()` stream scalar generator
  expressions and iterator objects (`int`, `float`, `bool`, `str`) without keywords,
  and iterator objects with `key=`. Other types and generator expressions with
  `key=` materialize first. With `default=`, lists and dynamic inputs stay live;
  other inputs materialize, as do those of `math.prod()`. `math.fsum()` streams the
  `int`, `float` and `bool` items of generators, generator expressions and iterator
  objects; items of a union of those types materialize.
  Later input effects or exceptions can therefore
  precede a comparison error or `fsum()` overflow
  ([deviation](../../tests/deviations/min_generator_objects.py)).

### Functions and object identity

- **Private names:** supported classes use lexical name mangling: `__field` written
  in class `C` names `_C__field`, including in inherited method bodies. String arguments
  to reflection and call keyword labels retain their literal spelling. Direct reads of
  statically missing attributes remain compile-time errors; private `__slots__` entries
  remain unsupported.
- **Tuple constants:** literal-only displays share a module constant; `()` is
  shared everywhere. CPython also folds operator expressions such as `(1 + 2, 3)`.
  Pystachy recreates those tuples, and tuples whose annotations retype/box items.
- **Tuple conversions:** fixed-shape to runtime-length tuples, scalar to
  optional-element tuples, or objects to union-item tuples create new objects, also where
  tuples of other lengths [join](typing.md#inferred-unions) into a runtime-length tuple
  ([test](../../tests/deviations/tuple_runtime_join_identity.py),
  [test](../../tests/deviations/tuple_runtime_union_identity.py)). Empty runtime-length tuples are
  not interned. `tuple(t)` preserves identity only when its representation fits.
  In graphs with dynamic `Any`, numeric runtime-tuple items retain their identity
  when widened to optional items; the outer tuple can still be a new object.
- **Callables:** `is` compares the function and its environment/bound object, as
  `==` does. Two reads of `o.m` converted to `Callable` compare identical; CPython
  creates separate bound-method objects
  ([test](../../tests/deviations/classvar_bound_read_is.py)).
- **Functions bound through a class attribute:** a function that a class attribute holds is
  bound to the object it is read through, as in CPython, where its bound call compiles. Where
  it does not, as for `def neg(*args: int)`, which cannot take the object, calling it through
  such a read raises `NotImplementedError`. This covers a subclass's replacement read through
  a base class, a default kept beside another object's own assignment, a class store and a
  default made by a call. CPython passes the object as the first argument. Such a read
  compares with `==` as CPython's bound function does, closures included; `is` follows the
  Callables entry above, except that reads of a closure a `ClassVar` holds through different
  objects, or after a store to the class attribute, are distinct, as in CPython. Two reads
  through one object otherwise compare identical. Reads through the replacing class itself are
  rejected at compile time
  ([test](../../tests/deviations/classvar_unbindable_subclass.py),
  [test](../../tests/deviations/classvar_unbindable_factory.py),
  [test](../../tests/deviations/classvar_unbindable_closure.py)).
  A def whose first parameter takes the object but not the `Callable`'s first argument, as
  `def neg(first: "G", *rest: int)` held as a `Callable[[int], int]`, binds where it is read
  through an object; called through the class (`H.f(-3)`), it raises `NotImplementedError`,
  where CPython calls it unbound
  ([test](../../tests/deviations/classvar_unbound_first.py)).
  A builtin method descriptor such as `str.lower`, made by a call and read through an object
  whose class is not a `str`: CPython raises `TypeError` (descriptor 'lower' for 'str' objects
  doesn't apply to a 'C' object) at the read itself, so code between the read and a call does not
  run. Pystachy raises the same `TypeError` only when the method read is called, after its
  arguments ([test](../../tests/deviations/classvar_descriptor_read.py)).
- **Missing return:** a value-returning function or coroutine reaching its end raises
  `RuntimeError` ([coroutine](../../tests/deviations/coro_missing_return.py)). Supported optional returns and templates returning objects or
  optional values return `None`; see [typing](typing.md#function-and-method-templates).
- **Operators on `None`:** an optional left operand whose class defines an
  arithmetic/bitwise operator raises `TypeError` when it is `None`, even if
  CPython would call the right operand's reflected method.
- **Tuple search over objects:** a tuple's `in`, `count()` and `index()` call
  `__eq__` for each pair of classes that objects of a union, or of a class with
  subclasses, may be of. A method whose parameter annotation does not take the
  other operand, or a template whose body does not compile for it, declines that
  pair, which then compares unequal unless identical. CPython calls the method,
  which may return true or raise.
- **Direct dataclass comparisons:** generated `__eq__`/ordering methods called
  directly compare fields or raise `TypeError` for another class; `__eq__(None)`
  is false. CPython returns `NotImplemented`. Operator syntax declines such
  operands as CPython does.
- **Optional method arguments:** `None` selects a builtin method's default,
  including padding fill characters for which CPython raises `TypeError`.
- **Optional sort keys:** a callable object that is `None` normally means no key.
  For object items, closed unions or functions, it is instead called and raises
  `TypeError`; a `Callable | None` key for these items is rejected at compile time.
- **Reflection text:** runtime-name `getattr()` prints substitute addresses for
  method wrappers, builtin methods and static methods; there are no corresponding
  Python type/function objects. See [reflection](semantics.md#reflection).
- **Protocol values of generators and files:** `repr()`, `str()` or `format()` (also an
  f-string) of a generator or file held by a [protocol](typing.md#protocols-and-stored-interfaces)
  value raises `NotImplementedError`; CPython prints its address. Pystachy prints neither type
  directly.
- **Membership in protocol values:** `x in p` asks the object that a protocol value without
  `__contains__` holds, such as an `Iterable[T]` field. A class's `__contains__` is called
  only with an `x` that its parameter takes: a value of its declared type, or of the items'
  type `T` for a parameter annotated `object` or left without an annotation, also an `x`
  that may be `None` and is not. Any other `x`, such as a `bool`, a `float` or a `None`
  where the parameter is an `int`, is compared with the object's items and `__contains__`
  is not called, where CPython calls it with `x`. The answer differs only where the method
  disagrees with `__iter__`; declare a parameter type that takes `x`, such as `int | None`,
  to have it called ([test](../../tests/deviations/protocol_iterable_in_narrow.py)). A held
  `str` raises CPython's `TypeError` for an `x` that is no `str`; the message names `x`'s
  static type where only the run time knows its class, and an `x` that is itself a protocol
  value is compared with the characters.
- **str iterators:** `iter()` of any str is a `str_ascii_iterator`, where CPython 3.13 makes a
  non-ASCII str's iterator a `str_iterator`: `type()` of the two differs there, and its
  `__name__` ([deviation](../../tests/deviations/str_iterator_name.py)).

### Errors and control flow

- **Earlier errors:** statically invalid operations (such as ordering dicts or a
  constant tuple index out of range) fail compilation, before any program output.
- **Uncaught errors:** an executable (`build`, or `run` with the program cache)
  and a directly emitted WebAssembly program under Node print CPython's traceback,
  without its `~^` markers, name suggestions or the tracebacks of chained exceptions;
  JIT-run programs, LLVM-built WebAssembly and `PYSTACHY_DEBUG_LINES=0` print only
  its final line. stdout is flushed and exit status is 1. Compile-time
  `SyntaxWarning`s are omitted.
- **Process failures:** out-of-memory, Ctrl-C and unguarded stack exhaustion end
  execution without `except`/`finally` cleanup. Explicitly raised `MemoryError`
  or `KeyboardInterrupt` remains an ordinary exception.
- **A closure's stale test:** a closure tested a variable of the function around it, then
  yielded, or, in a generator function's closure, called code that may resume that generator,
  and the function bound the variable again. So too where the function tested the variable
  before a stored generator expression that reads it, and bound it again before the generator
  read it. Pystachy tests the value again where it is read and
  raises `TypeError` if the test no longer holds; CPython passes the new value on, as to an
  annotated parameter ([test](../../tests/deviations/closure_rebound_typed_sink.py),
  [generator expression](../../tests/deviations/gen_expression_narrowed_typed_sink.py)), and fails
  later or not at all. A read of an attribute only the narrowed class has raises CPython's
  `AttributeError`; a store to one raises `TypeError`, where CPython gives the object the
  attribute. Reads whose result does not depend on the test, such as a new test of the variable
  or `str()`, take the variable's own type, as CPython does
  ([narrowing](typing.md#optional-values-and-narrowing)).

#### Recursion

`sys.setrecursionlimit()` enforces a default limit of 1,000 in JIT and AOT, raising
catchable `RecursionError` with normal cleanup. Nonpositive limits raise
`ValueError`, values outside C `int` raise `OverflowError`, and lowering to/below
active native depth raises `RecursionError` without changing the limit.

Depth starts at one for module execution. Only potentially re-entered source
functions, lambdas, methods and running generator bodies count; this includes
indirect calls and runtime callbacks. Non-recursive helpers, suspended generators,
dispatch adapters and runtime helpers do not count. A resumed generator uses its
current caller's depth. Inlining and tail-call optimization preserve these rules.
CPython counts every Python frame, so bounded recursion can fail at a different
call; exact depths and messages differ
([deviation](../../tests/deviations/recursion_uncounted_frames.py)).

Counted entries also check the native stack. A raised recursion limit can still
produce `RecursionError` where CPython completes, because native frames use stack
space ([deviation](../../tests/deviations/recursion_native_stack.py)). This is not
protection for foreign code, exhausted guard margins, unknown/switched stacks, custom Linux
kernel guard gaps, or mappings and stack-limit changes after initialization. On Linux,
extensions and glibc's bounds fallback inspect mappings once and allow the default 256-page
guard gap above an accessible predecessor; failed `/proc/self/maps` inspection retains the
platform bounds. Extensions use the importing thread's bounds. See [native recursion depth](../internals.md#native-recursion-depth)
for margins, platform limits and implementation details. Recursive aliases retain
a separate budget; JSON retains its 2,000-container cap (roughly 500 decoded or
1,000 encoded containers at the default recursion limit).

#### Exception contents

Exception arguments are formatted at construction, after all arguments are
evaluated. CPython formats `args` when needed. Later mutations are invisible;
argument `__str__`/`__repr__` failures replace the intended exception. Missing-key
`KeyError` similarly calls the key's `__repr__` immediately. Single-argument
`SyntaxError`, `IndentationError` and `TabError` also test the argument's truth
immediately ([deviation](../../tests/deviations/exc_syntax_error_truth.py)).

`e.args` holds object values ([semantics](semantics.md#exceptions)). A `UnicodeDecodeError`'s
args hold the `bytes` it could not decode, which no object value holds: reading them raises
`NotImplementedError`, though catching, `str(e)` and `repr(e)` are CPython's
([deviation](../../tests/deviations/exc_args_decode_error.py)). So do the args of a `KeyError`
the runtime raises for a key that no object value holds (an object of the program's classes,
also in a tuple, or a `bytes`), those of lib's exceptions whose ports do not keep CPython's args (decimal's
signals and the classes of configparser, smtplib, http.client and urllib.error, whose CPython
`__init__` assigns `self.args`), and those of an exception lib's code makes of an argument that
cannot be an object value (subprocess's `CalledProcessError` of its command list)
([deviation](../../tests/deviations/exc_args_unknown.py)). A program that reads `args` is
rejected where an exception's argument cannot be an object value, and where a name that can only
hold such an exception (`except UnicodeDecodeError as e`, `except decimal.DivisionByZero as e`)
has its `args` read.

For user exceptions, redundant formatting is omitted when `__init__` is proven
to replace it: its first initializer call must be `super().__init__(...)` or
`Base.__init__(self, ...)`, an unconditional standalone statement without starred arguments;
earlier code and arguments may use `self` only for plain field reads/writes,
cannot return/yield or name `locals`, `vars`, `eval`, `exec`, `dir`, `breakpoint`
or `super`, and any user base must meet the same rules.
`OSError`/`SystemExit` subclasses, classes defining `__new__`, `__del__`,
`__getattr__`, `__getattribute__`, `__setattr__` or `__delattr__`, and decorated
or generator/async initializers retain eager formatting
([coverage](../../tests/programs/exceptions/exc_keep_repr_effects.py)).

- Assigning an exception class's `__module__ = "builtins"` raises
  `NotImplementedError`; other names work
  ([deviation](../../tests/deviations/exc_class_module_builtins.py)).
- `__exit__` receives `None` for the traceback unless that parameter is annotated
  `TracebackType | None`. With that annotation it receives an attribute-free
  placeholder ([deviation](../../tests/deviations/with_traceback_none.py)).

### Modules and libraries

- **Builtin imports** bind names program-wide, even inside functions. Python
  module imports (including re-exported builtins) keep normal function scope.
- **Pure-Python libraries** can differ from CPython's C accelerators in errors,
  accepted keywords and callback order; see the [shared library differences](../../lib/compatibility.md#pure-python-accelerators).
  A program's `stat.py` or `posixpath.py` can shadow a module CPython loads at startup.
- **Uncompiled code** omits some import-time errors: uncompiled imported classes are
  not created, and uncalled templates are not type-checked. Syntax errors remain
  errors. See [import-time scope](modules.md#unsupported-code-in-imported-modules).
- **Optional imports** can take the fallback where CPython finds an installed
  module or API, also where a module that the imported module needs is missing here
  (CPython's `ssl` without `_ssl`). A failed module retains globals already assigned;
  a later import reruns its code over them. A subclass of `ImportError` ends the program
  instead of reaching the handler when an imported module's code raises it, or when the
  statements after resolved imports raise it but cannot keep the `except` clauses, as where a
  `def` follows a statement that may raise ([test](../../tests/deviations/optional_subclass_def_after.py)).
  See [optional imports](modules.md#optional-imports).
- **Classes of a rerun module:** where a failed import's module runs its code again at the next
  import, CPython's class statements make new classes, and objects made during the failed run
  keep the old ones; Pystachy keeps one class per class statement, so `isinstance()`,
  `issubclass()`, `type(x) is C` and `except` clauses take such an object for an instance of the
  rerun's class ([test](../../tests/deviations/rerun_module_class.py)).
- **Unbound globals** read as `m.x` raise `AttributeError` without CPython's
  circular-import/renaming hints. `from m import x` raises `ImportError`, using the
  file path from compilation rather than a runtime installation; a function's from-import of a
  function or class that a circular import runs before its statement takes it without that error
  ([test](../../tests/deviations/import_cycle_from_function_late.py)). A star import in an
  import cycle raises `ImportError` for a variable that the other module binds only later, where
  CPython leaves it unbound, if the importer names a function, class or module that the other
  module also binds only later, or that module is a package or has `__all__`
  ([test](../../tests/deviations/import_cycle_star_named_late.py)); an optional import's
  `except ImportError` around it then runs its handler on that error, which CPython does not
  raise ([test](../../tests/deviations/import_cycle_star_handler.py)).
- **Unbound globals that shadow builtin functions** fall back to the builtin for
  [calls](../../tests/programs/language/unbound_builtin_except.py) that compile for both
  bindings and [saved reads](../../tests/programs/language/unbound_builtin_if.py) with a
  shared `Callable` annotation. A [single-assignment alias](../../tests/programs/language/unbound_builtin_saved.py)
  can infer that signature from direct positional calls in the same scope with scalar
  literals or unchanged parameters. Other inferred function values and incompatible
  signatures can still raise `NameError` on an unbound read
  ([#1512](https://github.com/den-run-ai/pystachy/issues/1512)).
- **Star imports** check the live `__all__` for ordinary module variables named by
  literal string lists assigned or extended with `+=`, `append()` or `extend()` in
  `if` and `try` suites. This includes packages that assign `__all__` at the top level.
  A name added to a top-level list this way can bind a new variable. An existing
  destination keeps its binding when that list did not originally name it.
  Packages without a top-level export list, conditional function or class exports, and changes outside these literal
  forms retain the top-level export rules
  ([#1513](https://github.com/den-run-ai/pystachy/issues/1513)).
- **`except E as name` at module level** deletes a Python module import of that name
  when the handler exits ([test](../../tests/programs/imports/import_except_as.py)).
  [Reimporting](../../tests/programs/imports/import_except_rebind.py) in the handler
  restores module attribute access until the handler exits. A bare read after that
  import raises `NotImplementedError` because the module cannot be used as a
  value. A function called while the exception hides the module can still raise
  `NameError` where CPython reads the exception. Builtin module name conflicts
  remain rejected.
- **`except E as name` binding a module's global of another type** binds a variable of its own
  for the handler. It is rejected where a function reads the global, or where the handler
  calls a lambda, or iterates a generator expression, of module code that reads it: those
  would read the global, not the exception
  ([test](../../tests/errors/exceptions/except_as_global_genexpr.py)). A name that a statement
  before the `try`, in the same block, binds again to a value made only of builtins and
  constants no longer holds such code there, if every later binding of it up to the `try` is
  such a value too
  ([test](../../tests/programs/exceptions/except_as_global_genexpr_kept.py)). A lambda or generator
  that the handler reaches another way (through another name, a container or a function) is
  not seen, and reads the global's value from before the clause. After the handler, a
  lambda or a generator that reads the global raises CPython's `NameError`
  ([test](../../tests/programs/exceptions/except_as_global_genexpr.py)).
- **Module `__doc__`:** without a docstring, if its first mention is in a `def` or
  `class` and module code later assigns it, an earlier read raises `NameError`
  instead of returning `None`.
- **Module `__file__`:** the absolute path of the source file the module was compiled
  from. An executable built ahead of time keeps that path wherever it runs, also once
  the source has moved. A `lib/` module names Pystachy's file, not CPython's. A builtin
  module (`os`, `sys`, `math`) has no `__file__`, where CPython's `os` and extension
  modules have one, and neither has a namespace package, whose `__file__` is `None` in
  CPython: both are rejected
  ([error test](../../tests/errors/io/file_name.py)).
- **`datetime.strptime()`** imports `_strptime` before the code of a module that imports
  `datetime` and reads an attribute named `strptime`, where CPython imports it at the first
  call; `_strptime`'s module code prints and raises nothing. Where the local time zone is not
  UTC, a `%Z` of its names raises `NotImplementedError`
  ([deviation](../../tests/deviations/lib_strptime_local_zone.py)), and the warning of a day
  without a year shows at `<sys>`, line 0
  ([deviation](../../tests/deviations/lib_strptime_warning.py)); see
  [`datetime`](../../lib/compatibility.md#datetime).
- **`mypy_extensions`:** Pystachy's own module makes the native integer names (`i64`,
  `u8`, ...) aliases of `int`, so `i64 is int` and `i64.__name__ == "int"`; the package's
  are classes whose calls return an `int`. Its `FlexibleAlias` is the generic class that
  typeshed declares, whose subscripts at run time are rejected; the package's is an object.

| Runtime value | Difference |
|---|---|
| `sys.warnoptions` | `[]`; `PYTHONWARNINGS` and `PYTHONDEVMODE` are ignored. Extension modules use the host's value. |
| `sys.prefix`, `base_prefix`, `exec_prefix`, `base_exec_prefix` | The build-time Pystachy home, also in AOT executables; no virtual-environment distinction. `gettext` finds no bundled catalog there. |
| `sys.version_info` | One shared immutable tuple for CPython 3.13.16. Attributes/comparisons work, but `str()`/`repr()` show `(3, 13, 16, 'final', 0)`. |
| `sys.stdin`, `sys.stdout`, `sys.stderr` | Always files. When descriptor 0, 1 or 2 is closed at startup, CPython's stream is `None` for the whole run. `input()` raises CPython's `RuntimeError: lost sys.stdin` (`stdout`, `stderr`); other uses reach the closed descriptor, or the file a later `open()` gets with that number. Reading `sys.stdin` raises `OSError` or reads that file, and `print()` can raise `OSError` or write there. In CPython the stream methods raise `AttributeError`, and `print()` treats a `None` file as `sys.stdout`, writing nothing if that is `None` too. |

### Memory and resource lifetime

- **Collection is conservative and batched.** There is no reference counting or
  `__del__` execution. Allocation elision can delay collection, file closing,
  weak-reference clearing and `ffi.track` release; only unretained objects/fixed
  tuples containing `int`, `float` and `bool` are eligible. See [optimization](../internals.md#whole-program-optimization).
- **Locals keep their objects until return** in a program that makes weak
  references or whose own modules take `id()` of an `Any` value. CPython keeps
  them only until the name is rebound or the function returns. Comprehension variables, names unbound
  by `del` or `except ... as`, a binding that a value of another type ends
  ([#2164](https://github.com/den-run-ai/pystachy/issues/2164)) and generator locals
  ([#2154](https://github.com/den-run-ai/pystachy/issues/2154)) are not kept and may be
  collected earlier; see [weak references](../weakref.md#collection-timing).
- **Close files explicitly.** Dropped files close on collection or exit; buffers
  contribute to collection pressure. Temporary files used in one expression close
  immediately, and opening a file with an existing writer first triggers collection.
  Conservative roots can still retain a dropped writer, delaying writes or
  reordering appends.
- **Dropped suspended generators never close**, including at exit, so their
  `finally`/`with` cleanup is lost. A generator created as a `for` iterable closes
  when that loop exits, as do its `yield from` delegates when it is closed
  ([deviation](../../tests/deviations/gen_finalization.py)); one that a class's `__iter__`
  returns does not ([deviation](../../tests/deviations/iter_returns_generator_close.py)).
- **Dropped coroutines are silent and never close.** A coroutine that is never awaited writes
  no `RuntimeWarning: coroutine '...' was never awaited`, and one dropped while suspended keeps
  its `finally` cleanup unrun; `close()` closes it as CPython does
  ([never awaited](../../tests/deviations/coro_never_awaited.py),
  [dropped](../../tests/deviations/coro_finalization.py)).
- **Coroutine return values:** the `StopIteration` of a coroutine that returns a value other
  than a number, a bool or a str shows no value in `str()` and `repr()`; `e.value` gives the
  value where [it is supported](semantics.md#coroutines)
  ([deviation](../../tests/deviations/coro_stop_repr.py)).
- **Generator-expression cleanup can be early.** When an exception escapes a
  consumer's generator expression, its inner generator closes before the handler;
  CPython retains it through the handler's traceback ([deviation](../../tests/deviations/gen_genexp_close_timing.py)).
- **PEP 479:** without any `try`/`with` in the program, a helper's escaping
  `StopIteration` terminates as `StopIteration`, not `RuntimeError`. A direct
  `raise StopIteration`/`next()` in the generator body, or any program with
  `try`/`with`, uses normal conversion ([deviation](../../tests/deviations/gen_pep479_no_try.py)).
- **Generator return values:** the `StopIteration` that `next()`/`send()`/`throw()` raise
  shows no value in `str()` and `repr()` ([deviation](../../tests/deviations/gen_stop_value.py));
  its `e.args` and `e.value` hold the value, but a value that no object value holds (an
  exception object, an object of a class deriving from a builtin container) raises
  `NotImplementedError` where they are read ([deviation](../../tests/deviations/gen_stop_args.py)).
- **Generator-expression setup:** the first iterable is evaluated immediately,
  but `range`/`enumerate`/`zip`/`reversed` validate arguments and dict/set iterators
  record size only on the first resume.

### Dynamic `Any` (opt-in prototype)

`# pystachy: dynamic-any` enables runtime-typed boxes. Concrete annotations and
native storage still impose checks: incompatible values raise `TypeError`, while
CPython ignores annotations. A native `list[int]` can share its object and storage
with `Any`; dynamic writes reject incompatible items before storing them. `extend`
and `+=` retain a successful prefix, while slice replacement checks all its items
before writing. The native descriptor also enforces the integer-container policy. Existing
boxed lists stay unrestricted, and `isinstance(value, list)` does not prove their
item layout. See the [native-list deviation](../../tests/deviations/dynany_native_int_list_store.py).
Unsupported selected comparison bodies also raise
`TypeError`; they do not silently fall back to identity or a lower-priority method.

Runtime argument packs support fixed user callables and prepared constructors.
Variadic targets, erased callable signatures, custom mappings, builtin methods,
unprepared classes and adapters whose bodies cannot compile raise
`NotImplementedError` when selected. See the
[runtime-call boundaries](../../tests/deviations/dyn_star_reducer_boundaries.py)
and [unavailable-body case](../../tests/deviations/dyn_star_reducer_unsupported_body.py).

The prototype's [operation matrix](../dynamic-any.md#operations),
[typed/dynamic boundary](../dynamic-any.md#the-typeddynamic-contract) and
[deviations](../dynamic-any.md#deviations) define comparison adapters, field writes,
iteration, reflection and identity limits.
Every module of a program that uses dynamic `Any` tracks numeric identity
([identity scope](../dynamic-any.md#identity-scope)), so a number keeps its object across
modules, as in CPython.

Attribute names known only at run time take an `Any` object's names as the literal names do.
`dir()` of a class or function held in `Any` raises `NotImplementedError`, where CPython lists its
namespace ([case](../../tests/deviations/dynany_dir_class_any.py)), and so does a call through
`Any` of a `str`'s `encode` method held in `Any`, where CPython returns its `bytes`, which no
`Any` value holds ([case](../../tests/deviations/dynany_bound_encode_call.py)). The literal
names' limits on class objects and on new attributes stay
([cases](../../tests/deviations/dynany_attr_runtime_limits.py)).
`vars()` and `__dict__` of a class or function held in `Any`, of an object whose attribute order
typed `vars()` does not know, or of one holding a typed container that cannot become an `Any`
value raise `NotImplementedError`, where CPython gives its `__dict__`
([cases](../../tests/deviations/dynany_vars_limits.py)).
An operation through `Any` whose object's class gives a result that cannot become an `Any` value,
such as a `__getitem__` returning a `dict[str, int]`, a typed list field or an `IntEnum` member,
raises `NotImplementedError` where that object's case runs, where CPython gives the result; the
operation on every other `Any` value compiles
([case](../../tests/deviations/dynany_unboxable_result.py),
[others](../../tests/programs/inference/dynany_unboxable_arm_others.py)).
`|` of a typed dict such as a `dict[str, int]` and an object of a class held in `Any` raises
`NotImplementedError`, where CPython passes the dict itself to the object's `__or__` or `__ror__`,
as does `p | d` of a mapping proxy `p` held in `Any`, whose merge reads `d`'s items one by one;
with a dict, a mapping proxy on the right or a value that is no mapping it is CPython's
([case](../../tests/deviations/dynany_typed_dict_or_object.py),
[others](../../tests/programs/inference/dynany_mappingproxy_or.py)). A mapping proxy held in
`Any` whose dict's items no `Any` value can hold, such as a `dict[str, list[str]]`, raises
`NotImplementedError` where its `|` with an `Any` value runs
([case](../../tests/deviations/dynany_mappingproxy_unboxed.py)). In `x | d` of a dict `x`
held in `Any`, a key's `__eq__` that adds a key to `d` mid-merge raises `RuntimeError` with
CPython's message for iteration, not its "dict mutated during update"
([case](../../tests/deviations/dynany_typed_dict_or_grow.py)).
`==` and `!=` of a typed dict such as a `dict[str, int]` and an object held in `Any` whose class
has a comparison method of the program's own raise `NotImplementedError`, where CPython passes
the dict itself to that method. With one of lib's mappings (`OrderedDict`, `Counter`,
`defaultdict`, a mapping proxy) the comparison reads a new dict of the typed dict's items, so a
value's `__eq__` that changes the typed dict during it is not seen; with a dict or any other value
it is CPython's ([case](../../tests/deviations/dynany_typed_dict_eq_object.py),
[others](../../tests/programs/inference/dynany_typed_dict_eq.py)).
A sequence pattern of an `Any` subject does not match an object of a `deque` subclass whose class
defines its own `__len__`, `__iter__` or `__getitem__`: CPython unpacks it through its iterator
after `len()`, where items are read by index here, so it falls through to a later case
([cases](../../tests/deviations/dynany_match_deque_override.py),
[unparameterized subclass](../../tests/deviations/dynany_match_deque_template.py)).
`isinstance(x, k)` where `Any` value `k` holds a tuple of classes raises `NotImplementedError`,
where CPython tests each class; the tuple written as the argument is supported
([case](../../tests/deviations/dynany_isinstance_any_tuple.py)).

`send()` through `Any` of a value other than `None` to a generator whose send type is `None` (no
`Generator[Y, S, R]` annotation) raises `TypeError` where a generator function of its type uses a
yield's value or yields from another; CPython delivers the value. See the
[direct](../../tests/deviations/dynany_generator_send_lost.py) and
[`yield from`](../../tests/deviations/dynany_generator_send_lost_from.py) cases.

### Promoting ints (opt-in prototype)

`# pystachy: python-int` enables integer promotion past 64 bits. The
[promoting-int guide](../python-int.md) defines supported storage and operations.
Remaining [64-bit boundaries](../python-int.md#64-bit-boundaries) raise
`OverflowError`; modules without the opt-in keep their own integer policy.

Typed-int `is` is rejected. Converting a 64-bit tuple containing `-2**63` to
promoting ints creates a new tuple. Combining both opt-ins preserves wide integer
values across `Any`, but [typed-container and generator identity gaps](../dynamic-any.md#deviations)
remain. See all [promoting-int deviations](../python-int.md#deviations).

## Rejected rather than miscompiled

These constructs fail at compile time with a `file:line: error:` diagnostic, including cases
where CPython would raise only when the code runs. The linked references describe supported
alternatives.

### The compiler's check of its own code

The compiler [verifies the typed IR](../typed-ir.md#validation) that it generates for every
program. When that check finds code it cannot prove, such as a union's payload read without a test
of its tag, the compilation stops with an error that has no `file:line`: the fault is the
compiler's, not the program's.

```text
pystachy: error: internal check failed in @f.main (block L4: ...). This is the compiler's own check of the code it generated, not an error in your program: please report it at https://github.com/den-run-ai/pystachy/issues. To keep working, set PYSTACHY_IRCHECK=warn, which compiles the program anyway, though the compiled program may misbehave; PYSTACHY_IRCHECK=0 turns the check off.
```

`PYSTACHY_IRCHECK=warn` prints the same finding as a warning and compiles the program as it would
without the check, but does not [cache](../program-cache.md) it. `PYSTACHY_IRCHECK=0` turns the
check off. Neither changes the compiled code. `PYSTACHY_IRCHECK=1` is stricter: it verifies after
each pass, which the tests use ([settings](../internals.md#environment-variables)).

### Generators

See [generator semantics](semantics.md#generators).

- **Delegation and returns:** a `yield from` result used except as `r = yield from g()`;
  obtaining that result from anything but a direct generator-function call; a non-`None`
  return under `Iterator[T]` or `Iterable[T]`; unannotated recursive delegation before the
  first `yield` establishes the item type.
- **Sending:** a non-`None` value when the send type is `None`; a send type excluding `None`;
  forwarding to a different send type, or to a non-generator iterator while accepting send values.
- **Methods:** using `close()`'s result, `throw()` with multiple arguments, or `send` / `throw`
  as method values.
- **Other forms:** return annotations outside `Iterator`, `Iterable` and `Generator`; async
  generators; printing, comparing, `reversed()`, `len()` or `dict()` of a generator; passing
  one where a list is required. A dict comprehension works.
- **A generator expression's first iterable** of a set or a dict has its size taken where the
  expression is made, as CPython's `iter()` takes it, so a change of size before its first item
  raises `RuntimeError` ([test](../../tests/programs/generators/genexp_first_size.py)). Over
  `d.keys()`, `d.values()` or `d.items()`, or over `enumerate()`, `zip()` or `reversed()` of a
  set or a dict, the size is taken when the generator first runs: a change in between raises
  nothing. Over an `OrderedDict`, a `defaultdict` or a `Counter`, whose iteration is a snapshot,
  the keys are those where the expression is made, and a later change raises nothing either
  ([deviation](../../tests/deviations/genexp_first_view_size.py)).
- **Stored generator expressions:** capturing a surrounding comprehension variable, a variable
  of an outer function, or a local that may be unbound. A variable that the function may bind
  again after the expression is [read when the generator runs](semantics.md#generators), from the
  function's cell, except in the cases listed there: a local bound again is then rejected, and a
  parameter bound once more silently gives the value from where the expression is written
  ([#2269](https://github.com/den-run-ai/pystachy/issues/2269)). So does a parameter that an
  `except ... as` clause binds where the generator may run in the clause
  ([test](../../tests/deviations/gen_expression_except_as_during.py)); where it runs only
  outside such clauses, a read after the clause raises CPython's `NameError`.
  A `:=` in one may bind a local that the function also reads only if the function assigns
  that local first.

### Coroutines

See [coroutine semantics](semantics.md#coroutines).

- **Not supported:** an async generator's object outside the `async for` that iterates it as
  the call makes it, so `asend()`, `athrow()` and `aclose()` of a stored one, which would need a
  type of its own; a `yield` whose value is read or that is in a `try` statement or a `with` or
  `async with` block of one; an asynchronous generator expression outside the `async for` that
  iterates it, also one stored and iterated later, `g = (await f(x) for x in xs)` then
  `[y async for y in g]` ([error tests](../../tests/errors/generators/agen_stored.py),
  [stored expression](../../tests/errors/generators/agen_genexp_stored.py)); `@types.coroutine`;
  the attributes of a coroutine object (`cr_await`, `cr_frame`, `__name__`); `await` in a
  parameter's default. `asyncio` is a [port](../../lib/compatibility.md#asyncio) of its event
  loop, futures, tasks, runners and timeouts, without task groups, which need exception groups.
- **Protocols:** an `async with` manager or `async for` iterable that is no object of the
  program's classes, or whose class lacks `__aenter__` and `__aexit__`, or `__aiter__` (whose
  result's class lacks `__anext__`): CPython raises `TypeError` as the program runs.
- **Yielded and sent values:** an `__await__` that yields a value (a coroutine yields `None` to
  the code that runs it), or that returns an iterator object instead of yielding; `send()` of a
  value other than `None`; `Coroutine[Y, S, R]` with a `Y` or `S` other than `None` or `Any`.
- **Awaited values:** an `Any` value, a union, or an object of a class from which another class
  that defines its own `__await__` derives.
- **Return types:** an unannotated coroutine that awaits itself before a return decides its
  type. One that returns a number and also `None`, by `return None` or a bare `return`, returns
  `int | None` as a `def` does ([test](../../tests/programs/generators/async_return_optional_int.py));
  one whose end its code reaches after returning a number elsewhere raises `RuntimeError` there,
  where CPython returns `None` (annotate `-> int | None`).
- **`StopIteration.value`** where a class of the program derives from `StopIteration` (catch it
  by that class), and using `close()`'s result.

### Context managers

See [context-manager semantics](semantics.md#context-managers) and
[`contextlib` coverage](../../lib/compatibility.md#contextlib).

- `with` values outside files and program classes defining both `__enter__` and `__exit__`,
  including unions of such classes; `with suppress(...) as x`; `nullcontext(None)`.
- Exception class-object attributes other than `__name__`, `__qualname__` and `__module__`.
- Unported `redirect_stdout`, `redirect_stderr`, `chdir`, `aclosing`,
  `asynccontextmanager` and `AsyncExitStack`.

### Names and scopes

- **Static errors:** unbound names, impossible attributes, operations or format specs, even
  inside a handler for the corresponding runtime error. Module-level
  [feature tests](modules.md#compile-time-branches) are an exception.
- **Rebinding:** duplicate function, class, method or import bindings; mixing those names with
  variables, including parameters or locals rebound by imports. The exceptions are Python
  variable from-imports, immediate `C = C()` rebinding and module-level definitions replacing
  imports under the [module-scope rules](modules.md#module-scope).
- **Class scope:** defaults referring to earlier class attributes, even builtin-like names or
  `__name__`, except those a module-level class without decorators binds once
  ([class scope](typing.md#fields-dataclasses-and-namedtuples)); class-body `__doc__`; `:=`,
  including in a lambda default evaluated there; class-body statements other than fields,
  methods, a docstring and `pass`, but for a chained assignment of a constant or a name and an
  augmented assignment of a `str`, `bytes`, `int` or `float` right after its name's binding.
- **Local scope:** reads textually before the first assignment, or where only discarded code
  binds the local. `del`, `def`, `class`, `:=`, match captures and `type` also establish locals.
  Declare the type before an early read: `x: int`.
- **Comprehensions:** reading a variable from its own or a later `for` clause, including in
  an assignment target; retyping an earlier loop variable after an intervening loop and read,
  as in `[y for b in [[1, 2]] for y in b if len(b) > 1 for b in [3]]`.
- Calling a builtin that the module also binds as a variable (`sum = 0; sum(xs)`).

Import-rebinding checks miss intervening reads through import cycles or module aliases,
including self-imports. These may raise `NameError` / `AttributeError` instead of reading the
imported value ([test](../../tests/deviations/star_rebound_self.py)).

### Modules and imports

See [module initialization](modules.md#finding-and-running-modules),
[optional imports](modules.md#optional-imports) and [module scope](modules.md#module-scope).

- **Unproven bindings:** a nested function or generator expression reading an enclosing
  function's module import before it is known to have run; globals typed only by a template
  not yet compiled; from-imports of globals assigned only by functions; early global reads
  whose first binding is a `for` / `with` target or still has an unknown type. Declare globals
  at module level, or use `m.x` for function-assigned globals.
- **Import order:** another module's nonconstant globals read while it is importing; package
  attributes colliding with submodules when their meaning depends on import timing; module-level
  aliases used before assignment, including cyclic from-import aliases. Function and
  module-attribute alias reads use runtime guards; `A = m.C` still uses a conservative
  early-read check.
- **Optional imports:** a possible `ImportError` or `ModuleNotFoundError` raised under that name,
  other than a definite module-top-level raise;
  a possibly unbound from-import; handlers using `as e`, re-raising, or potentially ending
  the program when the module, or one it needs, is missing; a failing module importing its
  caller back; an import that is not optional of a module that needs a missing one.
  Optional from-imports also require a definite binding, excluding conditional, deleted,
  annotation-only, function-created or star-imported names.
- **Module structure:** imported modules binding `__name__`; syntax errors even in imports
  that never run; module-level `def` / `class` inside compound statements; compiled class
  bodies beyond fields, methods, docstrings, `pass` and `...`.
- **Mutation:** `__all__` changes beyond `+=`, `append` and `extend`; star imports from builtin
  modules; deleting another module's attributes, assigning its `__doc__`, or deleting one's
  own `__doc__`; deleting or assigning anything but literal `False` to a module's
  compile-time `TYPE_CHECKING` flag, including through self-import.
- **Uncompiled definitions:** code outside the
  [restricted import-time evaluation](modules.md#unsupported-code-in-imported-modules),
  including user calls/callbacks, user-valued attributes/operands/container keys, attribute or
  item assignment, comprehensions, unsupported class statements/decorators or metaclasses
  (except `abc.ABCMeta`), base hooks (`__init_subclass__`, `__class_getitem__`), descriptors
  with `__set_name__`, and unbound or conditional names. Decorators must be dotted names or
  calls thereof; evaluated annotations must use [supported forms](typing.md#annotations).
  Rebound `object` or decorator names cannot stand in for the builtins.
- Imported functions, lambdas, classes or tuple displays nested beyond CPython's marshal limit.

### Templates and empty containers

Compilation rejects programs exceeding these limits:

| Resource | Limit |
|---|---:|
| Serialized type | 65,536 bytes |
| One template signature | 1,048,576 bytes |
| Active signatures combined | 1,048,576 bytes |
| Nested template compilations | 100 |
| Specializations across all functions and imports | 4,096 |
| Retained signature bytes | 16,777,216 |
| Inference/join passes | 8 |

Completed specializations count; reused ones add nothing. Size checks precede allocation,
including tuple repetition. Finite type-changing recursion works within these bounds.
Diagnostics summarize large types; retained-size errors name the largest template.

Other rejections:

- **Empty containers:** first filling one with `[]` / `{}` (`d[k] = []`) where no later fill of
  that item shows what it holds; unresolved empty
  literals; an empty field read before code that fills it; empty template returns whose
  default `list[int]` / `dict[int, int]` type does not fit and whose context supplies none. See
  [inference](typing.md#variables-and-empty-containers) and
  [contextual results](typing.md#contextual-template-results).
- **Type joins:** incompatible storage/return types, a joined union used where it is not
  accepted, `None` joined with an unfilled empty container, or a chain of joins longer than
  the eight passes allow (the error names the union to annotate). Returns that a parameter's
  literal argument chooses between compile once per literal instead
  ([results chosen by literal arguments](typing.md#results-chosen-by-literal-arguments)).
  Recursive calls must follow the returns establishing the complete return type, including
  optionality, unless the returns that do not depend on the recursion all have one type that
  is not `None` ([inference](typing.md#function-and-method-templates)).
  See [inferred unions](typing.md#inferred-unions) and, for an `int` given where `float` is
  annotated, [`int` values in `float` locations](typing.md#int-values-in-float-locations).
- **`None` specialization:** unsupported operations such as `p.upper()` or `p[0]`, even
  inside runtime branches or catching handlers; incompatible rebinding across runtime
  branches, loops or a `for` target. `len`, `int`, `float` and `ord` raise at runtime.
  Statically resolved branches can reinitialize the parameter; see [templates](typing.md#function-and-method-templates).
- **Class templates:** fields specialized from `None`; unspecialized class annotations where
  context cannot select a specialization; mixing two specializations in one variable or
  container.
- **Exception classes:** an unannotated `__init__` parameter given types that no one type holds
  (two classes, or a class or a container with another type), given none by a compiled
  construction, or in an imported module's class ([exception classes without annotations](typing.md#exception-classes-without-annotations)).

### Objects and operators

See [object protocols](semantics.md#object-protocols) and
[callables and closures](typing.md#functions-callables-and-closures).

- **Calls:** arguments incompatible with parameters, including `raise E` when `E.__init__`
  requires arguments; methods missing `self` / `cls`.
- **Protocol results:** non-`bool` comparisons or `__bool__`; non-`str` `__str__` / `__repr__`;
  `__len__` returning neither `int` nor `bool`.
- **Iteration:** non-generator `__iter__` returning a noniterator; `Iterator[T]`-annotated
  `__iter__` returning `iter(x)` beyond lists, tuples, strings and similarly annotated
  classes, or calling that method directly. Omit the annotation for iterator-object returns.
  Non-generator `__reversed__` has the same source restriction and must return `iter(xs)`
  or `reversed(xs)`.
- **Iterator operations:** `iter(callable, sentinel)`; `iter()` of `enumerate`, `zip`, `map`,
  `filter` or `reversed`; `next(it, default)` without a common item/default type; iterator
  classes lacking `__iter__` in comprehensions or `str.join`; inheritance-hierarchy
  constructors storing an iterator whose concrete class depends on their arguments.
  Fixed-field constructors may consume `Iterator[T]` / `Iterable[T]`.
- **Fallbacks and power:** `__getitem__`-only iteration/membership; `__len__` / `__getitem__`
  fallback for `reversed`; reflected arithmetic between two objects; `int(o)` through
  `__trunc__`; `NotImplemented` outside a
  [comparison method's `return`](semantics.md#object-protocols); optional numeric power
  exponents; `__ipow__` with an object exponent; three-argument object `pow`. Before `**=`,
  narrow a base-typed receiver if only its subclass defines `__ipow__`. The other in-place
  operators call a subclass's method through a base-typed value only where its result and
  the base class's operator's result have a common type.
- **Comparisons:** equality between an object of a library class or an exception class and
  an unrelated object or builtin value when the left operand has no applicable comparison
  method ([objects of the program's classes compare](semantics.md#object-protocols));
  methods whose parameter type excludes a possible operand. The method restriction covers direct
  base-typed comparisons, container membership/equality/sorting, subclass overrides,
  and nested dataclass or NamedTuple fields. Printing these containers works.
- **Tuples and slices:** constant out-of-range fixed-tuple indices; nonliteral fixed-tuple /
  NamedTuple slices unless a homogeneous runtime tuple can hold the result; slice mutation
  outside lists; noniterable or incompatible list-slice values (`list.extend` likewise requires
  homogeneous tuple items); unpacking noniterables or wrong-arity tuples; heterogeneous
  starred remainders without a compatible annotation; object slicing through slice-protocol
  methods; nonconstant tuple repetition.
- **Specific builtins:** `sum(..., start)` with a bool start (use `int(start)`); `sum()` of
  objects whose class has no `__radd__` without a start, or whose sum changes type after the
  first addition; a
  `startswith` / `endswith` tuple containing anything beyond `str` / `str | None`.
- **Function values:** mixing functions without a `Callable` annotation; `Callable[..., R]`;
  keyword calls, wrong arity or incompatible return types through `Callable`; printing
  functions, including inside containers; comparing containers of functions.
- **Closures:** capturing possibly unassigned or later-unbound enclosing variables, or
  comprehension variables; a decorated nested function capturing its own name; classes
  defined in functions but those directly in one that runs at most once, or in one that may run
  more than once whose objects stay in each run, whose methods read only names it binds once
  before the class statement ([classes inside functions](typing.md#classes-inside-functions)). An
  undecorated nested function may reference itself.

### Classes, dataclasses and NamedTuples

See [fields and records](typing.md#fields-dataclasses-and-namedtuples) and
[single inheritance](typing.md#single-inheritance).

- **Inheritance:** multiple bases outside the [method-only secondary bases](typing.md#method-only-secondary-bases) subset; hierarchies involving layout-specialized templates
  outside the [template hierarchy subset](typing.md#subclasses-of-class-templates) (a subclass
  whose `super().__init__(...)` arguments' types its declaration does not tell; one whose own
  `__init__` is a template, given an object of a template's specialization, a lambda, a nested
  function or a bound method; a template under a dataclass, `NamedTuple`, exception or builtin
  type's subclass, or under a class with `__slots__`, a secondary base, a class hook or a template
  `__init__`),
  NamedTuple or builtins; a `collections.abc` base beside other bases or a keyword, naming a type
  variable (`Sequence[T]`), or rebound by its module, and the [mixin forms](../../lib/compatibility.md#collectionsabc)
  that differ (`reversed()` of a `Mapping`, `pop(k, default=d)`, a class-method `_from_iterable`); generic inheritance outside the [visitor subset](typing.md#explicit-generic-classes)
  (bases whose constructor binds type variables, but one specialization, `Box[int]`, or a type
  variable inside a base's type
  argument: `Visitor[list[T]]`); mixed dataclass/ordinary hierarchies; decorated subclasses except
  dataclass-from-dataclass and [identity decorators](typing.md#single-inheritance); changing method kind; incompatible virtual call signatures or
  results; overridden static/class methods called through base-typed objects; reads of the
  declared class's members after `isinstance()` narrows a value to a secondary base of one
  of its subclasses ([#1602](https://github.com/den-run-ai/pystachy/issues/1602)). Independent
  classes and ordinary hierarchies with fixed concrete fields may specialize constructor
  arguments without specializing their layouts ([class templates](typing.md#class-templates-and-generic-classes)).
- **Nested classes:** those of an enum class's body, of a generic class of PEP 695 or of a class
  in an `if` or `try` statement; one after a call in the outer class's decorators, bases or
  earlier body, or whose decorators or bases read a name that body binds before it; a decorator
  in that body that reads a nested class; reading a nested enum class, or a class nested in a
  dataclass or `NamedTuple`, through an object or `getattr()`
  ([nested classes](typing.md#nested-classes)).
- **Builtin bases:** a base other than `list`, `list[T]`, `dict`, `dict[K, V]`, `set`,
  `set[T]`, `frozenset` or `frozenset[T]` (`str`, `int`, `tuple`, ...); for a [list or dict
  subclass](typing.md#subclasses-of-list-and-dict), storing or passing its object where a
  dynamic `Any` value is expected, `copy.copy()` and
  `copy.deepcopy()` of it, a class deriving from it, multiple inheritance or a decorator with
  it, a `TypeVar` item type, `__new__`, special methods other than `__init__`, `__getitem__`,
  `__setitem__`, `__delitem__`, `__contains__`, `__len__`, `__repr__` and `__str__` through
  `super()`, a slice of an object whose class defines `__getitem__`, `C.fromkeys()`, `match`
  sequence patterns, a key that `__missing__` would see converted (a `bool` among `int` keys),
  and a bare base whose objects receive no item, or items of different types (name the types
  in the base). For a [set or frozenset subclass](typing.md#subclasses-of-set-and-frozenset),
  the same storage, copy, inheritance and decorator limits, a function returning both its
  specialized `set[T]` parameter and a plain set, class patterns in `match`, an in-place operator on a frozenset subclass's object,
  `super().__init__(items)` in a frozenset subclass and a frozenset subclass whose `__init__`
  has unannotated parameters.
- **Inherited members:** outside the [template-class method support](typing.md#subclasses-of-class-templates),
  assigning inherited class attributes through subclasses without their own defaults, or
  inherited `cls`-using classmethods through base-typed objects, across modules or with
  nonconstant defaults; changing field types; derived-only fields without supported narrowing;
  `super` outside supported instance-method contexts, with an unrelated class or a different receiver.
- **Methods and hooks:** assigning `cls`; static/class decorators on special
  methods; a class-body alias of a decorated method or property, and a subclass defining
  either name of a [method alias](typing.md#fields-dataclasses-and-namedtuples) again; `C.__init__(o)` outside ordinary inheritance; decorators beyond staticmethod, classmethod,
  property/setter/deleter, abstractmethod, contextmanager, functools.cached_property,
  functools.total_ordering, dataclass and overload. Defining or inheriting `__new__` (but in an
  [enum class](../../lib/compatibility.md#enum), in the form CPython's documentation gives),
  `__getattribute__`, `__setattr__` or `__delattr__`, or a base defining
  `__init_subclass__`, is rejected. `__getattr__` is called for the attributes a class does
  not define ([attribute fallback](semantics.md#attribute-fallback)); it is rejected in an
  exception class, a `NamedTuple`, an enum, a generic class, a class template and a class
  with a secondary base, as a class attribute, and with parameters other than `(self, name)`.
- **Properties and attributes:** getter decorators, duplicate/misnamed setters or deleters,
  `property()` calls, assigning `super().x`, deleting nonproperty attributes; unannotated
  dataclass/NamedTuple class attributes, writes to them through their classes or to other class
  attributes lacking a class-body binding; reading a Python-function class attribute through an instance;
  an unannotated class attribute bound to `None` that no other value types, a special method's
  name bound to `None` (`__hash__ = None`) and `None` that hides a method
  ([`None` class attributes](typing.md#fields-dataclasses-and-namedtuples)).
- **Dataclass options:** `slots=True`, `weakref_slot`, nonliteral boolean options,
  `field(metadata=...)`, `InitVar`, factories beyond functions/classes/zero-argument lambdas;
  `fields()` outside loop iteration; custom factories or incompatible field joins in
  `asdict` / `astuple`; `object.__setattr__` in frozen records; `FrozenInstanceError` outside
  handlers; hashing; field retyping; `repr=False` under a generated base `__repr__`.
- **NamedTuple operations:** no fields; assigning fields outside `__init__`; custom `__getitem__`
  / `__iter__`; custom comparison/addition with another type; `hasattr` for absent names;
  wrong-arity `_make`; heterogeneous `_asdict`; annotated `_field_defaults`; hashing with
  custom `__eq__` / `__hash__`; functional `NamedTuple(...)`.
- **Record creation errors:** underscored NamedTuple fields, invalid default order or overridden
  `__init__`;
  dataclass nondefault fields after defaults (including inherited ones), mutable defaults,
  `order=True` without `eq`, generated-method conflicts and frozen/nonfrozen inheritance.
- **`collections.namedtuple`:** forms beyond a uniquely bound, module-top-level
  `NAME = namedtuple(...)` with literal arguments; argument unpacking, nonboolean `rename`,
  non-ASCII names, no fields or inheritance; reading `__doc__` or `NAME.field`
  (literal `NAME.field.__doc__ = "..."` works); `None` fields, mixed specializations or
  all-`None` `_field_defaults`.

### Optional values

See [optional operations and narrowing](typing.md#optional-values-and-narrowing).

- `is` between `int | None` values; converting or adding scalar
  containers to containers of boxed optional items (`int`, `float`, `bool`); unnarrowed
  optional values where the operation does not accept them. Tuples can copy-box items.
- Passing or assigning `list[T]` / `dict[K, T]` as optional-element containers, including
  through `Sequence` / `Mapping` aliases; optional builtin arguments beyond `len`, `int`,
  `float`, `ord`, `hex`, `oct`, `bin`, `dict`, `sum`, `round`, `os.system`, `os.path.exists`,
  `os.path`'s one-path string functions and functions accepting `None`; `round(float, n)`
  with optional `n`.
- Reads needing the type of a local/global/field assigned only `None` when neither later
  assignments nor context can supply it yet, including assignments in uncompiled templates
  or later module code. Annotate the optional type.
- Unannotated empty containers assigned after `None` that no fill after them in the same
  function types; all-`None` displays without context or
  a typed fill before use; filling such lists with scalar `extend` / `+=`; first filling an
  empty list with `append(None)`. Annotate the container.

### Dict keys, set elements and `bool` values

- Nullable keys/elements except user objects; tuple keys containing unsupported members
  such as floats, lists, NamedTuples or frozensets; NamedTuple or exception keys/elements;
  hashing these types except NamedTuples and frozensets; classes with nonmethod `__hash__` /
  `__eq__`; unions of classes as keys/elements where a member's classes define `__hash__` or
  `__eq__`, and such unions as tuple-key items or as the keys of dicts compared with `==`.
- Bool stored as int, including set elements, dict keys, tuple-key members, `setdefault` and
  displays. Bool-key lookup, `pop` and `del` work; augmented assignment requires an RHS that
  runs no user code and mutates no dict. Only `get` and `in` also accept optional bool keys.
- Set-display unpacking; operators with nonsets or different element types; unresolved
  empty `set()` / `frozenset()`.

### Typing forms

See [annotations](typing.md#annotations), [aliases](typing.md#type-aliases) and
[generic classes](typing.md#explicit-generic-classes).

- **Type variables:** `ClassVar`, except `x: ClassVar[T] = value` in an ordinary module-level
  class; `PathLike` outside a union with `str`; unbound `TypeVar` in a local or
  nested annotation (class and function-specialization bindings can supply it);
  `TypeVarTuple` outside unpacking in tuple, Callable or `*args`; unbound class type variables.
- **Generic classes:** `Generic[...]` alongside a base other than a generic base that takes its
  type variables; PEP 695 classes with bases, `ParamSpec` or multiple `TypeVarTuple`s; explicit
  `C[X]` with a `TypeVarTuple` or unannotated / variadic constructor parameters.
- **Declarations:** bare `Final` outside assignments (a class's needs `Final[T]` or a value
  typed as in an unannotated class attribute, and a constant in a dataclass or `NamedTuple`);
  missing imports for typing names even in local annotations; overload stubs not followed in
  the same block by their implementation with only intervening `def`s, or nonconstant
  stub defaults. Imported missing/late implementations fail when called.
- **Aliases:** runtime use except aliases of `int`, `float`, `str` or `bool`; recursion outside
  the [bounded value-union form](typing.md#recursive-value-aliases-prototype); non-top-level or
  rebound `type` names; generic aliases without arguments; arguments for `TypeVarTuple` /
  `ParamSpec` aliases; alias expansion beyond 65,536 nodes. Assigned aliases only subscript
  supported generic aliases, `Optional`, `Union`, `Callable`, `Tuple`, `Literal`, `Annotated`
  and single-type forms. Invalid forms (such as `Generic[T]` / `Concatenate[...]`) and invalid
  string expressions in `type` statements fail even when unused.
- **Protocols:** attribute members, `*args` or `**kwargs`, `__init__`, protocol inheritance, a
  protocol as a class's base, unannotated method parameters or results, `TypeVarTuple`
  parameters, a call through a protocol of a method whose parameter or result is annotated
  `Any` (unless the module opts in to dynamic `Any`) or a `TypeVar` of the method alone, or
  whose parameter is annotated `object` in a `# pystachy: static` module; an implementation
  that narrows an `object` parameter, including a callable field, a hook or an unsupported
  [builtin method](typing.md#protocols-and-stored-interfaces), orderings, dict keys,
  set elements, list searches and sorts,
  `id()`, `type()` and reflection of protocol values, `isinstance()` of one with a builtin
  type or a tuple containing a local class value, and `==` or `!=` where two implementations' classes do
  not compare; a call through the protocol class (`P.m(p)`); a method implemented by a
  callable field, a property or `__getattr__` where a call through the protocol passes a star
  or an argument other than a constant or a bound variable that no inner function assigns
  (for a property, any argument; for `__getattr__`, a global too, an argument by keyword or a
  left-out default), or code both reads the method as a value and calls it through the protocol.
  A [non-callable member](../../tests/errors/classes/protocol_value_getter.py) cannot be
  used as a method value, even to test `callable()` or truth.
  Reading `p.__bool__` with signature `() -> bool` captures the callable and supports later
  calls. A [standalone read](../../tests/programs/classes/protocol_bool_discard.py) or a read
  from a protocol variable into [fresh, unused locals](../../tests/programs/classes/protocol_bool_copies.py)
  accepts a non-callable, including consecutive copies in one block. Other uses, including
  a [call](../../tests/errors/classes/protocol_bool_noncallable.py) or copying an incompatible
  value across blocks, are a compilation error.
  An implicit operator supplied only by a field or `__getattr__` can be rejected when it
  needs a fallback or a subclass may supply a method. When a class inherits its
  comparison or hash method from `object`, an explicit call such as
  [`p.__eq__(x)`](../../tests/errors/classes/protocol_inherited_eq.py) or
  [`p.__hash__()`](../../tests/errors/classes/protocol_inherited_hash.py) can be rejected.
  [`==`, `!=` and `hash(p)`](../../tests/programs/classes/protocol_object_slots.py) use
  the inherited method without invoking `__getattr__`.
  Other restrictions include an explicit comparison method call through a protocol
  that a builtin type implements, with a parameter
  of another kind, and conversions between
  protocols and to or from dynamic `Any`; a closed union's, function's or `Callable`'s value as
  an implementation; an implementation whose called method takes the protocol's parameters
  under other names, kinds or defaults (a builtin type's method: unless they are
  positional-only, without defaults), keyword arguments in an explicit call of a protocol's
  operator method, an `int`, `bool` or enum member for a protocol method's `float`, `int` or
  `str` parameter (convert it first), and `==`, `!=` or a conversion to `object`, `Any` or a
  `Callable` (such as a `Callable` parameter) of a method read from a protocol value, except
  for the captured `__bool__` above (a lambda that calls the method converts). See [stored interfaces](typing.md#protocols-and-stored-interfaces).
- **Dynamic `Any`:** typed mutable containers other than the supported native `list[int]`
  boundary becoming `Any`, unimplemented prototype operations,
  runtime `**` expansion of native dictionaries with non-str keys, or None-first storage
  that cannot select `Any` initially:
  generator/closure locals, function-assigned globals, fields assigned outside their class's
  methods, and all-`None` displays. See the [prototype contract](../dynamic-any.md).
- **`object` values:** where no module opts in to dynamic `Any`, operations that `object` does
  not have (arithmetic, ordering, `len()`, iteration, subscripts, attributes, calls) before
  `isinstance()` narrows a local that holds the value; `is` between a value that may be a number,
  a tuple or a bound method and another, and `id()` of one; storage annotated `object` in a `# pystachy: static`
  module; a set of `None` (`{None}`) combined with a set of `object` or `Any` values, such as
  `{None} <= s` or `s.update({None})`
  ([test](../../tests/errors/containers/object_none_set_subset.py)).
  See [`object` storage](typing.md#object-storage).

### Exceptions and exception classes

See [user exception classes](semantics.md#user-exception-classes) and
[class objects](semantics.md#exception-classes-as-values).

- **Raising/catching:** raising nonexceptions; handlers naming nonclasses, or class objects
  that may be `None`; nested handler tuples; `except*`; function handlers binding globals
  with `as`, or module handlers rebinding differently typed globals read by functions.
- **Class-object calls:** multiple arguments or keywords; equality with program objects.
  A mismatched user-constructor argument type raises `TypeError` instead of constructing
  ([test](../../tests/deviations/exc_class_call_init_type.py)); calling the `NoneType` class
  object obtained from an optional exception raises instead of returning `None`
  ([test](../../tests/deviations/exc_class_call_nonetype.py)).
- **Equality:** builtin exceptions (including against `None`) when a user exception defines
  `__eq__` / `__ne__`; unrelated user exception classes when neither hierarchy defines
  comparisons but another exception class does. Use `is`. Narrow comparison annotations
  have the [object-comparison restrictions](#objects-and-operators).
- **Storage:** mixing builtin and user exceptions in typed storage, or unrelated user
  exception classes in one list. Annotate a common user base, or catch the concrete class.
- **Inheritance:** multiple bases; `SyntaxError` hierarchies, Unicode decode/encode/translate
  errors or exception groups as bases; decorators; overriding base methods except
  `__init__`, `__str__` and `__repr__`; `cls`-using methods through potentially subclassed
  receivers, or inherited across modules or with nonconstant defaults.
- **Fields and class attributes:** assigning inherited class attributes through subclasses;
  rebinding a class attribute also rebound elsewhere in its hierarchy; redeclaring inherited
  fields except same-type class defaults; reserved builtin fields (`args`, `SystemExit.code`,
  `OSError.errno/strerror/filename/filename2`, `ImportError.msg`). Fields set by builtin
  initialization (`StopIteration.value`, `AttributeError.name/obj`, `NameError.name`,
  `ImportError.name/path/name_from`) must be assigned after it or given class-body defaults.
- **Attributes:** exception metadata beyond `args` and `__cause__`; user-exception `__cause__` (catch as
  a builtin exception); absent builtin fields; BaseException methods beyond `__str__` /
  `__repr__`; derived fields after `isinstance`, which does not narrow exception values.
- **Initialization:** `x.__init__()` when a subclass overrides it; explicit calls naming
  anything but the immediate base; base-field reads or other uses of `self` before base
  fields initialize, including through methods, `super` or closures. Call
  `super().__init__()` first. Without a user
  constructor, keywords must be accepted by the builtin base; `OSError` takes at most three
  positional arguments here.
- **`super`:** outside exception methods, in parameterless static methods, without arguments
  in classmethods, with anything but the method's own class and `self`, or calling a base
  classmethod that uses `cls`.
  When an explicit class call passes `None` as `self`, the temporary unbound super object's
  own initializer evaluates arguments and validates supported class/receiver pairs. A
  non-`None` replacement receiver requiring a runtime-selected non-exception class, dynamic
  receiver, builtin class without a supported instance check, or overridden `__class__`
  raises `NotImplementedError` in that null arm; this
  does not restrict the base initializer call when the original receiver is non-null.
  A replacement receiver of `None` remains valid after checking the first argument is a type.

### Builtins

- **Iterator wrappers:** nested `enumerate`, `zip` or `reversed` wrappers; `zip(strict=...)`.
  Materialize the inner iterator first. `reversed(range(...))` works, and so does
  `enumerate(zip(...))` in a `for` loop or a comprehension.
- **Ranges:** ordering, attribute assignment, non-int/bool membership, non-int indexing /
  `index` / `count`, equality with optional nonranges, `dir` and `vars`.
- **Sentinels:** `object()` arguments, attribute assignment, equality with user/exception
  objects, mixed-type variables/returns/`dict.get` defaults, or aliases / `type(x) is object` without any
  module calling `object()`. See [sentinels](semantics.md#sentinels).
- **`Ellipsis`:** the `...` value outside annotations and statement bodies, including the
  `= ...` defaults that stubs and protocol methods write
  ([test](../../tests/errors/classes/protocol_ellipsis_default.py)).
- **Complex numbers:** ordering, `//`, `%`, `divmod()`, `round()`, `int()`, `float()` and `math`
  of one; an `int` or `float` where `complex` is declared; `sum()`; ordering, `hash()` or
  container equality of unions that hold one; attribute assignment and subclasses. See
  [complex numbers](semantics.md#complex-numbers).
- **Reserved modules:** `_pystachy_iterators`, `_pystachy_range`, `_pystachy_object`,
  `_pystachy_complex`, `_pystachy_json_any`.
- **Arguments:** unsupported keywords; optional `key=` when items lack a supported natural
  order; `open()` encoding constants beyond UTF-8 and Latin-1.
- **Dict methods:** `update` with different key/value types, pair iterables beyond lists of
  matching tuples, or keyword arguments for nonstring keys; `fromkeys` with generators or
  implicit `None` values without a contextual type.
- **Bytes:** `memoryview`, `expandtabs`, `title`, `istitle`, `%`
  formatting, integer search arguments, method keywords except `hex` / `translate`, and
  equality with strings.
- **Formatting:** format strings beyond literals or uniquely bound module literals whose
  names are never shadowed; format methods as values except literal `"...".format` in `map`;
  unpacked strings, or unpacked lists followed by positional arguments; multiple dict expansions with
  runtime keys; statically impossible field-item keys.
- **Caching:** `lru_cache` / `cache` on unannotated functions, `None` returns, variadic arguments,
  non-key parameter types, builtins, methods or lambdas; required keyword-only parameters or
  explicitly supplied keyword-only arguments; `cache_parameters`.

<a id="reflection"></a>

### Reflection

See [reflection rules](semantics.md#reflection).

- **Types:** stored `type(x)` values of anything but objects of the program's classes and
  exceptions, outside the
  [dynamic-Any class registry prototype](../dynamic-any.md#class-values-and-type-keyed-registries);
  dynamic class calls beyond ordinary reconstruction
  and the bounded annotated-factory path, runtime class creation and metaclasses. Type names of files
  remain unsupported.
- **[Class objects](semantics.md#classes-as-values):** those of classes without a base class in
  common in one variable or container; of class templates, generic classes and builtin types;
  `typing.Type[C]`; an instance method called through one (`k.m(o)`), a method read as a value
  (`k.m`), an assignment through one (`k.x = v`) and other attributes than its names and its
  class's attributes; a call with `*` / `**` arguments, or with arguments that the constructor of a class it
  may be does not take; `k == o`
  where the class of object `o` defines `__eq__` outside a hierarchy. A class whose body assigns
  `__module__` or `__qualname__`, and one read from a module in a circular import with the reader,
  are not values. Tuples of class objects in `isinstance()` and `issubclass()` are limited
  to the [supported forms](semantics.md#classes-as-values).
- **Runtime names:** retaining, passing, calling, comparing or sorting by a `getattr` result;
  formatting its text with a spec, or obtaining that text for dataclasses, generics, classes
  with annotated class attributes or builtins; `setattr` without slots, with values incompatible with any
  slot or with slots no code assigns; `delattr` and field deletion.
- **Instance dictionaries:** `vars` / `__dict__` beyond printing, iteration, formatting or
  copying; ambiguous insertion order from multiple new fields in branches/loops, field
  additions through setters, outside `__init__` or in `__post_init__`, or later assignment to a potentially
  uninitialized nonlast field; class attributes also assigned through objects.
- **Targets:** `getattr`, `setattr`, `hasattr` and `dir` on exceptions; `dir` on files/functions.
- **`__getattr__`:** a read of a field that an object may lack (an `__init__` that may leave
  it unassigned, also a derived one that does not call its base's) where the method's return
  type is not the field's; where only a derived class defines the method, a base-typed read
  of a property, or of a field that an object of that class may lack; an object of such a
  class as a dynamic `Any` value, in a class pattern or copied with `copy`; a module's
  `__getattr__` is never called ([attribute fallback](semantics.md#attribute-fallback)).
- **Expansion:** constant-name loops defining functions/lambdas/classes, reassigning the loop
  variable or expanding the body over 256 times; `dataclasses.replace` with runtime dict keys.

### Source text

- Named Unicode escapes (`\N{...}`, including f-strings), non-ASCII identifiers, and source
  encodings outside UTF-8, Latin-1 and ASCII.
- Nesting over 5,000 source levels (`**` and `lambda` count twice), or the 6,000-level CPython
  parser-stack budget. Grammar weights follow CPython 3.13: brackets 24–33, f-string fields
  33, blocks 7 and comparison operands 3. The check can stop a few dozen levels earlier.
