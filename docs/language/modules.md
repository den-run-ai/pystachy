# Modules and builtins

This reference covers import behavior and the builtins implemented by Pystachy.
Start with the [language guide](../language.md) for the supported subset and typing rules.
For individual library APIs, ports and limitations, use the [library reference](../../lib/README.md).

## Finding and running modules

For Python modules, `import NAME` searches for `NAME/__init__.py` or `NAME.py` in this order:

1. The directory of the main program's real file, with symbolic links resolved, as for
   CPython's `sys.path[0]`.
2. Directories on `PYSTACHY_PATH`, separated by `:`.
3. `lib/` beside the compiler.

If none has either, the directories named `NAME`, also through symbolic links, are the portions
of a namespace package, as in CPython. Any other file named `NAME`, such as a text file without
the `.py` suffix, is not a module.

[`importlib.metadata`](../../lib/compatibility.md#importlibmetadata) searches the same directories
for the metadata of installed distributions. `importlib.import_module("a.b")` of a constant
name is the import statement of that module; a computed name is a compile-time error, as the
program's modules are compiled with it.

Builtin modules such as `sys`, `os` and `math` are handled by the compiler. A program's own
`ffi.py` takes precedence over the builtin `ffi` module. A file named like a module built into
CPython, such as `_weakref.py` or `itertools.py`, is never imported, as CPython imports its own.
For `binascii`, `_codecs`, `atexit`, `_struct`, `_thread`, `unicodedata` and `itertools`,
Pystachy loads its ports of those C modules, `lib/_pystachy_binascii.py`,
`lib/_pystachy_codecs.py`, `lib/_pystachy_atexit.py`, `lib/_pystachy_struct.py`,
`lib/_pystachy_thread.py`, `lib/_pystachy_unicodedata.py` and `lib/_pystachy_itertools.py`
([library reference](../../lib/compatibility.md#binascii)), and the
end of the program runs `atexit`'s callbacks. For `abc`, which CPython imports as it starts, it
loads `lib/_pystachy_abc.py` ([abc](../../lib/compatibility.md#abc)).
`gc` loads `lib/_pystachy_gc.py` ([gc](../../lib/compatibility.md#gc)).
`_weakref` loads `lib/_pystachy_weakref.py`,
[collector-backed references](../weakref.md) to ordinary class instances, with
callbacks that run after the collection that finds a referent dead; as in CPython, a reference
has no attributes of its own, so its class's fields are the module's.
`import weakref` loads an adapted `lib/weakref.py`, whose `ref` is
this one ([weakref](../../lib/compatibility.md#_weakref-prototype)).
`_io` loads `lib/_pystachy__io.py`, which gives `io`'s classes and functions under the C module's
names ([io](../../lib/compatibility.md#io)); `FileIO` and the other binary-file classes are not there.
`_imp`, `_ast`, `_opcode` and `opcode` are unavailable. Their former adapters
were removed because they did not provide runtime importing, source parsing or
CPython bytecode execution; see [library scope](../stdlib.md#library-scope).

Packages, namespace packages, submodules, relative imports, `import a.b as x`,
`from ... import`, `from m import *` and circular imports are supported. A Python module's
top-level code runs once, when its first import executes; after a failed import, a later
import runs that code again. Its class statements still make the classes of the first run, which
CPython makes anew ([deviation](../../tests/deviations/rerun_module_class.py)).

`__name__` and `m.__name__` are the module's name, and `__debug__` is `True`.
`__doc__`, `m.__doc__` and `from m import __doc__` give the module's docstring, cleaned as
CPython 3.13 cleans it, or `None`. A module may bind its own `__doc__`, as `datetime` does;
until it does, its code reads the docstring. Without a docstring, it reads `None` only where
the first statement that names `__doc__` is module-level code; where that statement is a `def`
or `class`, a read before the module binds `__doc__` raises `NameError`. Deleting a module's
`__doc__`, assigning another module's, and reading `__doc__` in a class body (but in its
lambdas and comprehensions) are not supported. Some `lib/` modules' docstrings differ from
CPython's (see the [library reference](../../lib/compatibility.md)).
`__file__` is the absolute path of the module's source file, in the module's own code and as
`m.__file__` ([test](../../tests/programs/imports/module_file.py)); a module may bind the name
itself. A builtin module and a namespace package have none, and an executable built ahead of
time keeps the path it was built from
([deviations](compatibility.md#modules-and-libraries)). `__spec__` and CPython's other module
metadata are unsupported; [`importlib.resources.files()`](../../lib/compatibility.md#importlib)
gives the directory of a module's file.
An imported module cannot bind `__name__`.

## Module scope

A module sees its own names and the builtins. Names in the main program do not change
another module's bindings: defining `len` in the program does not change `bisect`'s `len`.
An import of a Python module inside a function binds its names in that function only.
Where the function reads such a name and the import may not have run (it is in a branch or a
loop, or comes after the read), the read checks whether it has: if not, it raises CPython's
`UnboundLocalError`, and a lambda's read, which checks when the lambda runs, its `NameError`
for a free variable. A nested `def`'s defaults and decorators are read where the `def` runs,
so they check it there; its annotations do not. Nested functions resolve enclosing
Python-module imports and from-imported functions or classes. An import that a nested `def`'s
body reads must have surely run before the `def`; enclosing imports that may remain unbound
are rejected, also where a generator expression reads them. Builtin import aliases are not
supported as closure values.
Builtin-module imports have a [documented scope deviation](../language.md#deviations-from-cpython).

| Import or binding | Behavior |
|---|---|
| `from m import x`, where `x` is a variable | Copies its value, as CPython binds it. |
| A from-import of a function or class | Names the same function or class. |
| A module-level `def` or `class` after a from-import or `import *` that bound its name to a function or class, as `socket` defines `getaddrinfo` after `from _socket import *` | Rebinds the name, as CPython does: the `def` or `class` binds it for all of the module's code, so nothing may read the import's binding in between. Code that runs from the import until the name is rebound and reads it (also the statement's decorators, defaults, annotations, bases and class body) is rejected, as is code before the `def` or `class` that names, or decorates, a function or class that uses the name, or that makes a lambda or generator expression that reads it (it may run it then). Reads during an import cycle through another module's code or a module alias (including a self-import) are not caught ([compatibility](compatibility.md#names-and-scopes)). |
| `from m import *` | Uses `__all__` when present; otherwise takes public names bound when the module's code ends. `__all__` may be extended with `+=`, `append()` and `extend()`. See the [conditional export limits](compatibility.md#modules-and-libraries) for changes inside module control flow. |
| A package's own binding, such as `from .parse import parse` | Takes precedence over a submodule with the same name. |
| A module-level alias, `name = function` | Names that function, including a from-imported function or class, for later from-imports and star imports. Its assignment checks the source binding, then marks the alias initialized. Reads from functions or through module attributes raise `NameError` or `AttributeError` until that assignment runs, including during import cycles. The check precedes call arguments; postponed annotations do not read the runtime binding. |
| A module-level alias of a class through a module's attribute, `name = m.C` (after `import m`, `import m as n` or `import a.b`, as `a.b.C`) | Names that class, as `name = C` after `from m import C` does, where nothing else binds `name`, for a class whose bases are only `object` or such classes, named directly or through a module's attribute (`class D(m.B)`). The statement still reads `m.C` where it stands, as CPython's assignment does. An exception class's name holds its class object, as before; a class with other bases, or with a decorator (which may bind its name to something else, as `@object.__new__` binds an instance), is not aliased yet. Nor is a class read where the module that `m.C` reads imports the alias's module back, itself or through others: through a package's submodule attribute (`a.b.C` after `import a.b`), as CPython attaches the submodule to its package only once its code has run, or as that module's own alias (`m.C` after `C = K` in `m`), which `m` binds only where that statement runs. Nor is it made where code may read `name` before the statement binds it, where CPython raises `NameError` or `AttributeError`: a statement before it that names `name`, also in a function, class or lambda it defines (which a call could run then), or that imports, at the top level, itself or through other modules, a module whose code imports the alias's module back (in that import cycle, that code runs first and may read `m.name`). Reads through an import in a function use the same runtime binding check. |
| A class rebound to its instance, `class C: ...` directly followed by `C = C()` at module level (a sentinel, as `enum._not_given`) | `C` is the class in that call and the instance from then on, also in functions and other modules; the class keeps its name (`type(C).__name__`, `__qualname__`, reprs and messages). The class may have no base but `object`, and no decorator, `__init__` or `__new__`, so that the call runs none of the program's code, which could read `C` before it is bound. |
| `from builtins import RuntimeError as error` at module level | Names that builtin exception class, also as `m.error` and through from-imports, in `except` clauses, `raise`, calls and `isinstance()`, as `_thread.error` names `RuntimeError`. |
| A module-level [type alias](typing.md#type-aliases), `Row = list[str]` or `type Row = ...` | Names that type in the annotations of modules that import it, as `m.Row` or by a from-import or star import. |

A global that module code may leave unbound is checked when a function or another module
reads it. This includes a global assigned only in a branch, or read during a circular
import before its assignment runs. Within its own module an unbound global can still
resolve to a [builtin function](compatibility.md#modules-and-libraries). Other missing
names raise `NameError`. A [missing module attribute](../../tests/programs/imports/import_unbound_builtin.py)
raises `AttributeError`, even if the name is a builtin.

A from-import that a circular import runs before the module it names has run the `def`,
`class` or assignment that binds the name raises `ImportError`, as CPython's does
([test](../../tests/programs/imports/import_cycle_from_class.py)); run the other way round, the
cycle binds the name first ([test](../../tests/programs/imports/import_cycle_from_order.py)). An
optional import whose modules' code may run such a from-import keeps its `except` clauses at run
time, around its imports too, so that its handler catches that `ImportError`
([test](../../tests/programs/imports/import_cycle_from_global.py)). A function's from-import of a
function or class, which runs where the function is called, is not checked
([test](../../tests/deviations/import_cycle_from_function_late.py)). A star import that a circular
import runs, of a plain module without `__all__`, takes the names that module's code has bound so
far, as CPython does: a variable it binds only later stays unbound in the importer, or keeps what
the importer bound it to ([test](../../tests/programs/imports/import_cycle_star.py)). Where the
importer names a function, class or module that the other module binds only later, the import
takes the names as they are when that module's code ends, and its variables bound only later
raise `ImportError` ([deviation](../../tests/deviations/import_cycle_star_named_late.py)), which an
optional import's handlers around it catch, as for a from-import of a name
([deviation](../../tests/deviations/import_cycle_star_handler.py),
[test](../../tests/programs/imports/import_cycle_handler.py)).

During a circular import, code may read only the constants of a module that is still being
imported: its `NAME = literal` (also `Final`) assignments, and its copies of other modules'
constants (`from m import K`, as mypy's `types.py` re-exports `type_visitor`'s `ANY_STRATEGY`).
Reading another of its globals there is a compile-time error. A submodule that is still being
imported is not yet an attribute of its package: CPython attaches it once its code has run to
its end. Reading it through the package there (`pkg.sub.K` after `import pkg.sub`) raises
CPython's `AttributeError: cannot access submodule 'sub' of module 'pkg' (most likely due to a
circular import)`, while a from-import (`from pkg import sub`) or `import pkg.sub as sub` finds
it ([test](../../tests/programs/imports/import_submodule_cycle_read.py)). Read before any
import of it has run, as a function called earlier may read it, or after its import raised, the
package has no such attribute: `AttributeError: module 'pkg' has no attribute 'sub'`
([test](../../tests/programs/imports/import_submodule_read_early.py)).

A class may derive from a class of a module that is still being imported where that module
declared the class above the import that runs the deriving class's module, as mypy's
`expandtype` derives from classes of `types.py`, which imports it last
([test](../../tests/programs/imports/import_cycle_base.py)). A generic base may take such a
class as its type argument, as mypy's `class TypeTranslator(TypeVisitor[Type])` does
([test](../../tests/programs/imports/import_cycle_base_arg.py)). CPython has made that class by
then. In a program that uses such a class, the imported modules' class statements read their
bases when they run: a function's import that runs a module earlier, before a base's statement,
raises `AttributeError`
([test](../../tests/programs/imports/import_cycle_base_early.py)). So does a class statement
whose base another module's code declares below statements that may import the class's module,
as a call of a function whose import runs it does
([test](../../tests/programs/imports/import_cycle_base_call.py)). A class declared below that
import is no base there ([test](../../tests/errors/imports/import_cycle_base_below.py)).

When a template is compiled before module code has assigned a global it reads, Pystachy
infers the global's type from its first binding in the module-level branches retained by
the compiler: an annotation, a value whose type is known, or an empty container later filled
by that code. The runtime binding check still applies.

`import pkg.util as u` binds `u` to `pkg.util`, as CPython does. Usually this is the submodule;
it can instead be a value the package binds after importing that submodule.
`import collections.abc` binds `collections` to the `lib/` package and runs its code, although
`collections.abc` itself is builtin; the package binds `abc` to that module, as CPython's does.
`_collections_abc` is that builtin module too, as in CPython, whose `collections` binds
`sys.modules['collections.abc']` to `_collections_abc`: `import _collections_abc` and
`from _collections_abc import Mapping` bind it and its ABCs, without the package. The module's other
names, such as `_check_methods`, `_type_repr` and `bytes_iterator`, are rejected, also in an
optional import, whose `except ImportError` clause CPython would not run.

## Compile-time branches

Pystachy resolves these guards while compiling:

| Guard | Treatment |
|---|---|
| `if __name__ == "__main__":` in an imported module | Drops the body. |
| `if typing.TYPE_CHECKING:` or the imported `TYPE_CHECKING` | Drops the body, including the common optional `typing` import whose handler sets `TYPE_CHECKING = False`. Annotations may still name what its imports bind: see [type-only imports](#type-only-imports). |
| Module-level `if False:` or `if 0:` | Drops the body outside functions and classes. |
| Module-level `TYPE_CHECKING = False` followed by `if TYPE_CHECKING:` | Drops the body when that is the name's only binding; other assignments, deletion, imports, star imports or `global` declarations disable this rule. |
| Module-level `NAME = True` or `NAME = False` directly followed by `if NAME:` or `if not NAME:`, as mypy's `MYPYC = False` switch | Drops the branch that does not run when it only assigns names that the other branch binds too, at its own level rather than in a nested block. Nothing runs between the assignment and the test, so `NAME` may be bound elsewhere as well. |
| Tests of the platform: `sys.platform ==` or `!=` a literal string, `in` or `not in` a tuple or list of them, `sys.platform.startswith()` of one or a tuple of them, `os.name ==` or `!=` one, `sys.implementation.name ==` or `!=` one | Resolves them for the system Pystachy compiles for, the one it runs on, with the values its runtime reports: `sys.platform` is `"linux"`, `"darwin"` or `"freebsd"`, `os.name` is `"posix"` and `sys.implementation.name` is `"pystachy"`. This also holds in conditional expressions (`sep = "\\" if sys.platform == "win32" else "/"`), in functions, and in module code for a name that the module assigns such a test once, which nothing else binds, deletes or declares global (`_MS_WINDOWS = sys.platform == "win32"`, then `if _MS_WINDOWS:`); another module may assign that name only the value it holds. |
| Version tests: `sys.version_info`, a slice, an item or an attribute of it compared with a literal int, str or tuple of those | Resolves them for CPython 3.13.16, as in `if sys.version_info < (3,):`. |
| A module-level `try:` without `finally` whose first statement reads or assigns a name (or a tuple of names) that is no builtin and that nothing but the `try` binds (no other module-level statement, `global` declaration, star import or, in a package, submodule of that name; and where the `try` binds it, no import of a Python module before the `try`, whose code could assign it through the module), with a handler that catches `NameError` without naming it or re-raising | Runs that handler instead of the `try`, as CPython does: shims such as `try: unicode` / `except NameError: unicode = str`. |
| A module-level `try:` without `finally` whose statements only read builtins or assign them to names, such as `try: text_type = str`, which nothing else binds | Runs its body and `else` block; its handlers never run. |

Except for the `NAME = True` or `False` switch, these tests work inside `not`, `and` and `or`,
while preserving the other operands' evaluation order. The branch that does not run is not
compiled at all, as CPython never runs it: its imports are not resolved and its code is not
type-checked, so `import nt` under `if sys.platform == "win32":` compiles. Its syntax is still
checked, as CPython checks a whole file before running it ([syntax
errors](../language.md#syntax-errors)). For example, `effect()` still runs in `if effect() and
os.name == "nt":`.
They apply only when a name still refers to the imported module or constant; a parameter,
local, loop variable or another import can shadow it.

Discarding a branch does not change Python scoping. A binding in discarded code still makes
a function's name local, including bindings from `:=`, `match` captures and `type` statements.
A `global` declaration still applies to its entire function. In a class body, Pystachy rejects
`global` because its class-scope behavior is unsupported.

### Type-only imports

The imports of a module-level `if TYPE_CHECKING:` branch (or the `else` branch of
`if not TYPE_CHECKING:`) never run, as in CPython, so code cannot read the names they would
bind. Annotations that CPython does not evaluate may still name what they would bind: a
class, function, type alias or module of a module that the program imports anyway, through
`from M import X [as Y]`, a relative import or `import M [as Y]`. This is how modules that
import each other, such as mypyc's `rtypes` and `class_ir`, annotate with each other's classes:

```python
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pkg.class_ir import ClassIR  # pkg.class_ir imports this module


class RInstance:
    def __init__(self, class_ir: ClassIR) -> None:
        self.class_ir = class_ir
```

CPython does not evaluate annotations in a module that imports `annotations` from
`__future__`, strings (`"ClassIR"`, `list["ClassIR"]`), local variables' annotations, or
`type` statements' values. Other annotations are evaluated where their statement runs, and
reading such a name there is rejected (`NameError` in CPython). An annotation that names a
class of a module the program never imports is rejected with an explanation. A name that
`typing` or the builtins offer too, such as `Callable`, `Type` or `int`, keeps that meaning in
annotations even where such an import binds it, as without the import; to name a class of
that name, import it under another (`from model import Type as ModelType`).

## Optional imports

An optional import of the form `try: <imports> / except ImportError:` supports fallback code,
including the standard library's optional C accelerators. The imports run in order until:

- Pystachy cannot find the module.
- The module's top-level code definitely reaches `raise ImportError(...)`, possibly after
  a compile-time platform test.
- The module's top-level code reaches its own import of a module that Pystachy cannot
  find, or of a module that fails in this way. CPython raises `ModuleNotFoundError` there,
  so the statements after that import never run and are not compiled.
- A from-import requests a name that the module has not bound yet and does not provide as
  a submodule. For a builtin module, this includes names Pystachy does not implement.

Successful earlier imports keep their bindings. A failing module runs up to its raise,
then the handler runs. A later import retries the failed module. These fallback choices can
differ from CPython when CPython has a module or accelerator that Pystachy lacks. When
Pystachy provides part of a module, such as `json` or `hashlib`, an optional import of it
succeeds, so the `try` branch's uses of names the module lacks are compile-time errors
rather than a fallback.

When every import succeeds and the program defines a subclass of `ImportError`, the
statements after the imports keep the `except` clauses wherever they may raise an exception.
The handler then catches such a subclass as CPython's does. Function and class definitions
that come before any statement that may raise, and run nothing that may raise themselves (no
decorators, bases or defaults that call or read attributes), run first, outside the kept clauses,
as nothing before them can reach the handler. The clauses are still dropped, so
that the exception ends the program, where the `try` statement is in a class body; where the
other statements, the handler or the `else` block define a function or class or import a module; or
where they, or an `except` clause's `as` name, bind a builtin's name, a dunder name other than
`__version__`, a name the imports bind (as `json = None` does) or one that module code binds
to a module, function, class or type alias. They are also dropped for the whole program where
it does not compile with them kept, which takes extra compilation passes. A subclass raised by
an imported module's own code as it runs also ends the program.

An import in another kind of `try` statement, such as one with `finally` or other exception
clauses, follows normal import rules: a missing module is a compile-time error.
Only an optional import decides that a module fails because a module it imports is missing.
Any other import of that module, before or after the optional one, is the compile-time error
of the missing module's import; a function's import is an error where the function is compiled.
A handler that may end the program makes the module required, as for a module that is not
found itself.
A module that binds the name `ModuleNotFoundError` itself, and modules that import each
other on the way to the missing import, are not decided this way: the missing import stays a
compile-time error, or the optional import is rejected.
Pystachy also rejects optional imports whose outcome or exception handling it cannot resolve;
see [rejected programs](../language.md#rejected-rather-than-miscompiled).

An import inside an imported module's function need not be resolved until that function is
compiled, unless module-level imports already load it.

## Unsupported code in imported modules

Unused functions and classes can contain unsupported features. Pystachy reports an error
when the program first needs them, with the module and the reason, for example:

```text
m.total() is not supported: parameter 'xs': unsupported type annotation
```

This permits a module to keep unsupported generator forms (such as `async` generators), unsupported annotations or classes with unsupported
inheritance beside functions that compile. An unsupported special method is rejected when an
operation needs it, including implicit use by printing, sorting or container comparisons.

The `def` or `class` statement still executes when module code reaches it. Function defaults,
the compilable items of otherwise unsupported default displays, and supported function
decorators are evaluated then. Annotations are checked according to the language's
[annotation rules](../language.md#types), even for unused definitions.

For an uncompiled class body, Pystachy evaluates a restricted set of operations that can raise
and whose behavior it reproduces exactly:

- Numeric `/`, `%` and `//`, except integer `//` that could evaluate `-2**63 // -1`.
- List and dict indexing.
- `int()` of an ASCII string literal with at most 18 digits.
- `min()` and `max()` of a list.

These operations may use literals and module variables, but not branches of the class body.
Evaluation stops at the first potentially raising operation it cannot evaluate, such as a
user call, `**`, string indexing or division using a class-body variable; later classes are
not evaluated this way either.

Code left uncompiled must not run the program's own code. It may read names, compute with
literals and builtin values, bind or delete class-body names, use `if`, and apply supported
builtin decorators: `staticmethod`, `classmethod`, `property`, `dataclass`, and `typing`'s
`overload`, `final`, `override`, `no_type_check` and `runtime_checkable`. `object.__new__` is
also allowed. A potentially unbound variable or function read by this code is still checked
when the statement executes.

A base that raises is diagnosed when the statement runs, including a subscript of a class
without bases. `class C(object)` is treated as having no bases only when `object` is certainly
the builtin at that point. Other validation of uncompiled classes is skipped:
`NamedTuple`, `TypedDict`, `Protocol` and `Generic` checks; `__slots__` conflicts;
dataclass field order and mutable defaults; and invalid bases or class-body errors
outside the evaluation rules above.

## Library code

Pystachy reuses CPython library code in several ways. Some files, such as `bisect` and
`colorsys`, are unchanged upstream sources. Others, such as `textwrap`, `fnmatch`, `difflib`,
`urllib.parse` and `datetime`, are adapted sources with marked edits. `re` substantially ports Python
and C components to the subset; `functools`, `io` and `csv` have implementations written for
Pystachy. The [library reference](../../lib/README.md) records provenance, available APIs,
restrictions and tests for each module.

The adapted sources remain valid Python, but that does not imply every upstream API compiles.
Common limitations include unsupported generator forms, binary data that must be `bytes`
rather than a `bytearray`, and homogeneous container types. Check the module's reference
before choosing an API; [binary files](../../lib/compatibility.md#binary-files) have their
own supported calls and limits.

## Builtins

These builtins are supported in the listed contexts; types and argument shapes still
determine whether a particular call compiles.

| Category | Supported functions |
|---|---|
| Output and formatting | `print`, `str`, `repr`, `ascii`, `format` |
| Conversions | `int` (including `base=`), `float`, `bool`, `ord`, `chr`, `hex`, `oct`, `bin` |
| Numeric operations | `abs`, `round`, `divmod`, `pow` (including modular powers and inverses), `sum` |
| Containers and selection | `len`, `list`, `tuple`, `dict`, `set`, `frozenset`, `sorted`, `min`, `max`, `any`, `all` |
| Iteration in supported contexts | `range` (also as a value, a [range object](semantics.md#range-objects)), `reversed`, `enumerate`, `zip`, `map`, `filter` |
| Iterators | `iter` (one argument), `next` (with or without a default) |
| Types and attributes | `isinstance`, `callable`, `getattr`, `setattr`, `hasattr`, `vars`, `dir` and `type(x)`'s names and comparisons (see [reflection](semantics.md#reflection)), `super` in supported instance methods, `hash` |
| Input and files | `input`, `open` |

`iter()` and `next()` follow the [iterator rules](semantics.md#iterators). `type(x)` as a value
(a class object) is unsupported; `type(x).__name__`, `type(a) is C` and `type(a) == type(b)` are
supported for the program's classes, builtin values and exceptions (`type(e).__name__`).
`getattr`, `setattr`, `hasattr`, `vars` and `dir` follow the [reflection rules](semantics.md#reflection);
`delattr` is unsupported. `hash()` takes the
values that can be [dict keys](typing.md#supported-types), floats and NamedTuples too, and raises CPython's
`TypeError` for a list, dict, set or unhashable object.

`print()` accepts `sep`, `end`, `file` and `flush`. Its `file` may be a file or an object with
`write()`, such as `io.StringIO`; it receives one call for each piece, as in CPython.
`min()` and `max()` accept `key=` and, of one iterable, `default=` (`None`, which makes the
result optional, or a value of the items' type); `sorted()` and `list.sort()` accept `key=` and
`reverse=`. A key is a function, a `Callable`, or an object whose class defines `__call__`, and
one that is `None` where the call runs (a `Callable | None`, or an object) is no key, as
`key=None` is.
`set()` and `frozenset()` take supported iterables of their element type. Their methods support
multiple iterable arguments where CPython's do.

The common `str`, `list`, `dict` and `tuple` methods are implemented, including:

- `find`, `index` and `count` with start and end bounds, including `None`.
- `startswith` and `endswith`, including a tuple of strings of fixed or run-time length (`tuple[str, ...]`).
- `split`, `rsplit`, `partition`, `rpartition`, `splitlines`, `removeprefix` and `removesuffix`.
  `sep=` and `maxsplit=`, `keepends=` and `expandtabs`'s `tabsize=` may be given by name, in the
  parameters' order, for a `str` or `bytes`.
- `replace` with a count, also given as `count=`.
- `center`, `ljust` and `rjust` with a fill character; `zfill`, `expandtabs`, `capitalize`,
  `title` and `swapcase`.
- `dict.pop()` with a default; `dict.popitem()`; `dict.update()` from a dict of its type, a list
  of key/value tuples, or keyword arguments for string keys; and `dict.fromkeys(xs, v)`.
- `tuple.index()` with start and stop, and `tuple.count()`, also of NamedTuples and
  runtime-length tuples.
- `int.bit_length()` and `int.bit_count()`, including on a `bool`.
- `x.to_bytes(length=1, byteorder="big", *, signed=False)` and `int.from_bytes(bytes,
  byteorder="big", *, signed=False)`, with the byte order by position or by name, of `bytes` and
  of lists and tuples of ints, also of a receiver narrowed from an `Optional`; every argument is
  evaluated before any is converted, and the errors come in CPython's order
  ([test](../../tests/programs/numbers/int_bytes.py)). Without the
  [promoting-int](../python-int.md) opt-in, a `from_bytes()` value past 64 bits raises
  `OverflowError` ([deviation](../../tests/deviations/int_from_bytes_64bit.py)).
- `x.__repr__()`, `x.__str__()`, `x.__len__()`, `x.__hash__()` and `x.__bool__()` of a builtin
  value, as `repr(x)`, `str(x)`, `len(x)`, `hash(x)` and `bool(x)`, where its type defines the
  method. A value that may be `None`, such as an `int | None`, answers for `None` as CPython
  does: `None` defines `__repr__()`, `__str__()`, `__hash__()` and `__bool__()`, and
  `x.__len__()` raises `AttributeError`. Special methods called with arguments or read as
  values are rejected.
- `str.format()` of any str, and `str.format_map()` of a string literal (see
  [formatting](semantics.md#literals-and-formatting)).

`a | b` of two dicts of one type is a new dict, and `a |= b` updates `a` as `a.update(b)` does.
`dict()` takes a dict, a list or tuple of key/value tuples, or the pairs of a generator
expression, list comprehension, `zip()`, `enumerate()`, `reversed()`, `map()` or `filter()`.
Of tuples of another length, the first item raises CPython's `ValueError` (an iterator is taken
only up to it) and none makes an empty dict, of the expected dict type or else `dict[int, int]`.
Where a dict type is expected, such tuples are a type error at compile time when `map()`,
`filter()` or `reversed()` makes them, or a display, comprehension or generator expression whose
items are not tuple displays.
`dict(k=v, ...)` is the dict of those names and values, as the display `{"k": v, ...}` is, and
`dict(source, k=v, ...)` a new dict of the source's items, then the keywords, a name already there
keeping its place and taking the keyword's value. CPython's order holds: the source, then the
keyword values, are evaluated before the source's items are taken; a lazy source (a generator
expression, `zip()`, `map()`, ...) takes only constant keyword values, and the source's values
and the keywords' must share one type. One `**` of a `dict[str, T]` whose keys only run time
knows (`dict(d, **e)`, `dict(**f())`, or of an optional dict, CPython's `TypeError` for `None`)
is merged among the keywords in their order, with CPython's `TypeError` for a key that two of
them give ([test](../../tests/programs/containers/dict_keywords_dstar.py)); a lazy source takes
none.
`collections.Counter(name=count, ...)` counts those names.

`dict.fromkeys()` can omit `v`, or use `None`, when an annotation provides an optional value
type. Its keys cannot be a generator expression, `zip()`, `enumerate()` or `reversed()`;
an empty `()` or `{}` takes the expected dict's key type.

A dict display with `**` merges dicts of one type into a new dict, or `**kwargs` records
(with string keys) into a record that prints as a dict and can be forwarded.
Unsupported operations include `a | b` of dicts of different types, `dict()` with such a `**`
and another one, and a `**` of a mapping that is not a dict. Supported iteration contexts and
other restrictions are in the [language guide](../language.md#expressions).

## Builtin modules and files

| Module | Supported surface |
|---|---|
| `sys` | `argv`, `warnoptions`, `exit`, `stdin`/`stdout`/`stderr` (files), `maxsize`, `maxunicode`, `platform`, `implementation.name` (`"pystachy"`), `prefix`/`base_prefix`/`exec_prefix`/`base_exec_prefix`; see [runtime values](compatibility.md#modules-and-libraries). `setrecursionlimit`/`getrecursionlimit` enforce [native recursion limits](compatibility.md#recursion). |
| `sys.version_info` | CPython 3.13.16's items and `major`, `minor`, `micro`, `releaselevel`, `serial`; see [representation differences](compatibility.md#modules-and-libraries). |
| `sys.float_info` | `max`, `max_exp`, `max_10_exp`, `min`, `min_exp`, `min_10_exp`, `dig`, `mant_dig`, `epsilon`, `radix`, `rounds`, matching CPython for IEEE 754 doubles. `sys.float_info` itself is not a value. |
| `os` | `system`, `execv`, `set_inheritable`, `dup`, `dup2` (two descriptors), `close`, `getpid`, `getcwd`, `chdir` (a `str` path), `getenv`, `remove`, `unlink`, `rmdir`, `mkdir`, `makedirs` (`mode` and `exist_ok` by position or by name, in that order), `listdir`, `rename`, `replace`, `fspath`, `fsdecode` and `fsencode` (a `str` or `bytes` argument; the file system encoding is UTF-8 with `surrogateescape`); `stat` and `lstat` called with a path (also `follow_symlinks=`), which are [lib/_pystachy_osstat.py](../../lib/compatibility.md#osstat)'s; `urandom`, the system's `getentropy()`; `name`, `sep`, `curdir`, `pardir`, `extsep`, `pathsep`, `linesep`, `devnull`. |
| `os.environ` | `os.environ[name]` reads (`KeyError` for a name that is not set), assignments and `del`; `name in os.environ`; `get(name)` and `get(name, default)`; direct `__setitem__(name, value)` and `pop(name, default)` calls, with `str` arguments. They read and update the process environment and `os.getenv()` together; `pop` requires an explicit `str` default. The mapping itself (iteration, `items()`, a value passed on) and saved bound methods are unsupported. |
| `os.path` | `exists`, `lexists`, `isdir`, `isfile`, `islink`, `samefile`, `realpath`, `join`, `normcase`, `getsize`, `getmtime`, `getctime`; of `str` paths, `basename`, `dirname`, `split`, `splitext`, `isabs`, `normpath`, `abspath`, `relpath`, `expanduser` and `splitdrive`; `commonprefix` and `commonpath` (of a `list[str]` or a tuple of `str`); `sep`, `curdir`, `pardir`, `extsep`, `pathsep`, `devnull`. |
| `time` | `time`, `time_ns`, `monotonic`, `perf_counter`, `process_time`, their `_ns` forms, and `sleep`. |
| `tempfile` | `mkdtemp`; `gettempdir`, `mkstemp`, `mkdtemp` with arguments, `TemporaryFile` and `NamedTemporaryFile` called with a literal mode or none, which are [lib/_pystachy_tempfile.py](../../lib/compatibility.md#tempfile)'s, and `TemporaryDirectory` called, lib/_pystachy_tempdir.py's. A program's own `tempfile.py` or `tempfile/__init__.py` in its directory or on `PYSTACHY_PATH` replaces the builtin module, as under CPython, which imports that file. |
| `errno` | The errno constants. |
| `select` | `select()` of `list[int]` file descriptors and an optional positional timeout; pass a file's `fileno()` rather than the file itself. No `poll`, `epoll`, `fileno()` objects or keyword arguments; see the [POSIX contract](../select.md). |
| `math` | Functions and constants with CPython's domain and range errors; restrictions below. |
| Type and compiler support | `typing`, `collections.abc` (also `_collections_abc`), `dataclasses`, `builtins`, `__future__`; [FFI](../ffi.md) provides `@ffi.extern` and `@ffi.export`. |

`open()` supports text modes, `buffering=`, `newline=` translation and positions for `"+"`
modes. Files provide `read`, `readline`, `readlines`, `write`, `writelines`, `flush`, `close`,
`fileno`, `seek`, `tell`, iteration, and `closed`, `name` and `mode`. See
[text encodings and positions](compatibility.md#text-and-file-positions) and
[automatic closure](compatibility.md#memory-and-resource-lifetime).

With a literal binary mode, `open()` returns a raw `FileIO` (`buffering=0`) or a buffered
binary file supporting byte I/O, `seek()`, `tell()` and `truncate()`. See
[binary files](../../lib/compatibility.md#binary-files) for the supported calls and limits.

`math.fsum()`, `math.prod()` (including `start=`) and `math.dist()` follow CPython's algorithms.
`fsum()` and `prod()` accept the iterables accepted by `sum()`; `fsum()` also accepts a tuple
mixing ints and floats. `dist()` accepts two lists or tuples of numbers, NamedTuples, or objects
with `__iter__`. It copies the first point's items before iterating the second, as CPython's
`tuple(p)` does. `prod()`'s `start` may also be a str or list, repeated by each int item in
turn, or a dict or set, returned when there are no items. Class items may supply `__index__`
for repetition or `__rmul__` returning the same type as the start; products that change the
start type are rejected. Subclasses that change the selected multiplication protocol need
`isinstance()` narrowing. With these starts, generators and `map()` are consumed one item at
a time, stopping at the first failed multiplication.

`gamma()` and `lgamma()` are CPython's own Lanczos implementation, so their results match
CPython's bit for bit. `isclose()` takes `rel_tol=` and `abs_tol=`. `gcd()`, `lcm()` and
`hypot()` take any number of arguments, `perm(n)` and `perm(n, None)` are `factorial(n)`,
and the integer functions accept bools. `sumprod` is unsupported.
