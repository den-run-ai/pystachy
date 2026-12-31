"""Loader component of the self-hosting Pystachy compiler."""
from __future__ import annotations
import os
from src.pystachy_compiler import program_cache
from src.pystachy_compiler.runtime_parts import PARTS_DIR, part_module, runtime_parts
from src.pystachy_compiler.analysis import (
    accel_try,
    bind_count,
    binds,
    binds_first,
    bound_in,
    builtin_has,
    builtin_import,
    builtin_module,
    builtin_of,
    calls,
    catches_import,
    clean_doc,
    collect,
    del_line,
    declares,
    deferred_use,
    deleted,
    false_flag,
    sole_binding,
    first_use,
    fn_globals,
    global_assigns,
    globals_deep,
    globals_in,
    has_all,
    import_error,
    import_reads,
    imports_user,
    is_main_guard,
    local_names,
    local_types,
    mark,
    may_end,
    iter_fields,
    iter_names,
    module_reads,
    names_name,
    protocol_iterates,
    own_specials,
    complex_values,
    object_values,
    zip_packs,
    percent_values,
    range_values,
    read_names,
    rebound,
    refers,
    scope_globals,
    scope_names,
    special_import,
    specials,
    surely_binds,
    targets,
    top_bindings,
    walrus_names,
)
from src.pystachy_compiler.argparse_schema import lower_argparse, parser_import
from src.pystachy_compiler.ctypes_schema import ctypes_import, lower_ctypes
from src.pystachy_compiler.diagnostics import DYNFILES, FILES, FORCEDYN, INTFILES, ITERFIELDS, INTSPANS, LINES, MODDUNDERS, OBJSTORE, OPTIN, RAW, STATICBOTH, STATICFILES, STATICPRAGMA, NeedHandlers, dynamic_pragma, fail, int_pragma, leading_pragma, pragma_warnings
from src.pystachy_compiler.lexer import KEYWORDS, Lexer, host_text
from src.pystachy_compiler.module import Mod
from src.pystachy_compiler.names import ENUMCLASSES, LOCALRAISE, LOCALS, LOCALWHY, MULTIRUN, NESTED, ORDERED, owner, short
from src.pystachy_compiler.parser import Parser
from src.pystachy_compiler.specs import (
    ABC_BASES,
    ABC_TYPING,
    ABCS,
    CABCS,
    ABSTRACT_DECOS,
    ANNKINDS,
    BOPENS,
    TEMPCALLS,
    OSSTATS,
    CBUILTIN,
    CTYPES,
    GENERICS,
    GLUE,
    IDENTITY_DECOS,
    INT_HELPERS,
    ITERS,
    JSONANY,
    MODNAMES,
    PERCENT,
    MODULES,
    NOCALL,
    IMPLEMENTATION,
    OSCONST,
    PLATFORM,
    PYBUILTINS,
    COMPLEXS,
    OBJECTS,
    BYTEARRAYS,
    RANGES,
    ZIPS,
    FORMATS,
    STANDINS,
    TYPESMOD,
    IOMOD,
    TYPING,
    VERSIONINFO,
    is_excname,
    EXCBASES,
)
from src.pystachy_compiler.syntax import NOKIDS, Node, comp_names, has_kind, mentions, mk, names_in, put_kids
from src.pystachy_compiler.utils import clone, int_fits, is_const, safepoint



def cm_names(body: Node) -> list[str]:
    # the names module body imports contextlib's contextmanager as (contextmanager,
    # contextlib.contextmanager, or another as)
    out: list[str] = []
    for st in body.kids:
        for a in st.kids if st.kind == "import" else []:
            if a.kind == "alias" and len(a.kids) == 2 and a.kids[0].s == "contextlib.contextmanager" and st.s == "from":
                out.append(a.s)
            elif a.kind == "alias" and len(a.kids) == 2 and a.kids[0].s == "contextlib" and st.s != "from":
                out.append(a.s + ".contextmanager")
    return out


def abstract_cm_body(b: Node) -> bool:
    # can function body b, of an abstract @contextmanager method, only raise: it has no yield
    # and no return, and ends in a raise statement (after a docstring, as mypy's interfaces write
    # them). CPython's helper then calls a function, not a generator function, which raises
    return len(b.kids) > 0 and b.kids[-1].kind == "raise" and not has_kind(b, "yield") and not has_kind(b, "return") and not has_kind(b, "def") and not has_kind(b, "lambda")

def cm_yields_none(a: Node) -> bool:
    # is return annotation a Iterator[None] or Generator[None, None, None] (also qualified): the
    # type of the generator that stands for an abstract method's, whose one yield yields None
    if a.kind != "index" or len(a.kids) != 2:
        return False
    base = a.kids[0].s if a.kids[0].kind in ["name", "attr"] else ""
    args = a.kids[1].kids if a.kids[1].kind == "tuple" else [a.kids[1]]
    return base in ["Iterator", "Generator"] and len(args) in [1, 3] and len([x for x in args if x.kind != "None"]) == 0

def cm_root(c: str, name: str, bases: dict[str, list[str]], cms: list[str]) -> str:
    # the first class from c up its bases (classes of the module, by name) that defines the
    # @contextmanager method name, the furthest up it; "" when none does
    for b in bases.get(c, []):
        r = cm_root(b, name, bases, cms)
        if r != "":
            return r
    return c if c + "." + name in cms else ""


def cm_private_fields(n: Node) -> None:
    # The contextlib port's recreation bookkeeping is compiler storage, not public
    # attributes. Its backing function retains the visible __dict__ name "func".
    if n.kind == "attr" and n.s in ["_func", "_pys_factory", "_pys_func_changed"]:
        n.s = " " + n.s
    for kid in n.kids:
        cm_private_fields(kid)


def cm_methods(n: Node, names: list[str]) -> None:
    # a method decorated @contextmanager (names: as the module imports it) is the generator method
    # _pys_cm_NAME. Its wrapper captures self in a factory accepting packed args and kwds,
    # factory that calls C's own generator, even when self is None. The manager keeps this
    # same private factory for decorator recreation, without looking up a method on self.
    # Its existing func/args/kwds metadata remains available. cmfactory
    # converts the closure to a Callable with its inferred return type: overrides yielding
    # the same type then return one manager type despite having different closure environments.
    if len(names) == 0:
        return
    bases: dict[str, list[str]] = {}
    for st in n.kids:
        if st.kind == "subclass":
            bases[st.s] = [x.s for x in st.kids[1:] if x.kind == "name"]
        elif st.kind == "class":
            bases[st.s] = []
    cms: list[str] = []
    top: list[Node] = []
    imported = False
    for st in n.kids:
        if st.kind == "class" or st.kind == "subclass":
            b = st.kids[0] if st.kind == "class" else st.kids[0].kids[0]
            generic = st.kind == "subclass" and len([x for x in st.kids[1:] if x.kind == "typeparams"]) > 0
            kept: list[Node] = []
            for d in b.kids:
                # (@abstractmethod with it, in either order, on a method that cannot yield: its
                # body raises where CPython's helper calls it, below)
                abstract = ""
                if d.kind == "def" and len(d.kids) == 5 and not generic and d.kids[3].kind == "deco" and d.kids[4].kind == "deco" and len(d.kids[3].kids) + len(d.kids[4].kids) == 0:
                    other = d.kids[4].s if d.kids[3].s in names else d.kids[3].s if d.kids[4].s in names else ""
                    # (its parameters are those of two methods below: defaults that are literals,
                    # which evaluating twice does not show)
                    if other in ["abstractmethod", "abc.abstractmethod"] and abstract_cm_body(d.kids[2]) and cm_yields_none(d.kids[1]) and len([x for x in d.kids[0].kids if not is_const(x.kids[1])]) == 0:
                        abstract = other
                if d.kind == "def" and abstract != "" and len(d.kids[0].kids) > 0 and d.kids[0].kids[0].kind == "param":
                    # def NAME(self, ...): raise E, abstract and a context manager: CPython's helper
                    # calls it for the generator, where it raises. _pys_cm_abs_NAME_LINE is that
                    # function, which NAME calls first; _pys_cm_NAME is the generator the
                    # overrides' managers are typed with, which nothing then makes. NAME is
                    # otherwise the wrapper of the branch below, abstract
                    me = d.kids[0].kids[0].s
                    cms.append(st.s + "." + d.s)
                    root = cm_root(st.s, d.s, bases, cms)
                    reads = [st.s, root, "_pys_cm_GCM"]
                    a = "_pys_cm_args" if "args" in reads else "args"
                    while a in reads:
                        a += "_"
                    k = "_pys_cm_kwds" if "kwds" in reads else "kwds"
                    while k in reads + [a]:
                        k += "_"
                    factory = "_pys_cm_factory"
                    while factory in reads + [a, k]:
                        factory += "_"
                    held = "_pys_cm_self"
                    while held in reads + [a, k, factory]:
                        held += "_"
                    if me in reads + [a, k, factory, held]:
                        me = "_pys_cm_me"
                        while me in reads + [a, k, factory, held]:
                            me += "_"
                    if not imported:
                        top.append(Parser(Lexer("from contextlib import _GeneratorContextManager as _pys_cm_GCM\n", st.line).file()).module().kids[0])
                        imported = True
                    # (this def's body, whatever class the object is of: the method's name has the
                    # def's line, which no other def of the program has, so super().NAME() of a
                    # subclass that declares the method again, also in another module, runs this one)
                    helper = f"_pys_cm_abs_{d.s}_{d.line}"
                    own = f"{st.s}._pys_cm_{d.s}({me}, *{a}, **{k})"
                    src = (f"@{abstract}\ndef {d.s}({me}, /, *{a}, **{k}):\n    {me}.{helper}(*{a}, **{k})\n    {factory} = lambda {a}, {k}: {own}\n"
                           f"    {held}: {root} = {me}\n    return _pys_cm_GCM({held}._pys_cm_{d.s}, {a}, {k}, {factory}({a}, {k}), {factory})\n")
                    w = Parser(Lexer(src, d.line).file()).module().kids[0]
                    assignment = w.kids[2].kids[1]
                    assignment.kids[1] = mk("cmfactory", "", d.line, [assignment.kids[1], mk("name", a, d.line, []), mk("name", k, d.line, [])])
                    call = w.kids[2].kids[-1].kids[0]
                    call.kids[1].kind = "cmref"  # metadata binding, not an attribute lookup on self
                    raises = clone(d)
                    raises.s = helper
                    raises.kids = [raises.kids[0], mk("noann", "", d.line, []), raises.kids[2]]
                    if d.pyname == "":
                        d.pyname = d.s  # the generator's source name, before its hidden binding
                    d.s = "_pys_cm_" + d.s
                    d.kids = d.kids[:3]
                    d.kids[2].kids.append(Parser(Lexer("def _pys_cm_yield():\n    yield\n", d.line).file()).module().kids[0].kids[2].kids[0])
                    kept.append(raises)
                    kept.append(d)
                    kept.append(w)
                elif d.kind == "def" and len(d.kids) == 4 and d.kids[3].kind == "deco" and len(d.kids[3].kids) == 0 and d.kids[3].s in names and len(d.kids[0].kids) > 0 and d.kids[0].kids[0].kind == "param":
                    me = d.kids[0].kids[0].s
                    cms.append(st.s + "." + d.s)
                    root = cm_root(st.s, d.s, bases, cms)
                    # (NAME's own parameters are the def's names, args and kwds, but for one that
                    # would hide a name NAME reads: def scope(C) in class C, class args)
                    reads = [st.s, root, "_pys_cm_GCM"]
                    a = "_pys_cm_args" if "args" in reads else "args"
                    while a in reads:
                        a += "_"
                    k = "_pys_cm_kwds" if "kwds" in reads else "kwds"
                    while k in reads + [a]:
                        k += "_"
                    factory = "_pys_cm_factory"
                    while factory in reads + [a, k]:
                        factory += "_"
                    held = "_pys_cm_self"
                    while held in reads + [a, k, factory]:
                        held += "_"
                    if me in reads + [a, k, factory, held]:
                        me = "_pys_cm_me"
                        while me in reads + [a, k, factory, held]:
                            me += "_"
                    if not imported:
                        top.append(Parser(Lexer("from contextlib import _GeneratorContextManager as _pys_cm_GCM\n", st.line).file()).module().kids[0])
                        imported = True
                    own = f"{st.s}._pys_cm_{d.s}({me}, *{a}, **{k})"
                    cast = "" if generic else f"    {held}: {root} = {me}\n"
                    bound = f"{me if generic else held}._pys_cm_{d.s}"
                    src = f"def {d.s}({me}, /, *{a}, **{k}):\n    {factory} = lambda {a}, {k}: {own}\n{cast}    return _pys_cm_GCM({bound}, {a}, {k}, {factory}({a}, {k}), {factory})\n"
                    w = Parser(Lexer(src, d.line).file()).module().kids[0]
                    assignment = w.kids[2].kids[0]
                    assignment.kids[1] = mk("cmfactory", "", d.line, [assignment.kids[1], mk("name", a, d.line, []), mk("name", k, d.line, [])])
                    call = w.kids[2].kids[-1].kids[0]
                    call.kids[1].kind = "cmref"  # metadata binding, not an attribute lookup on self
                    if d.pyname == "":
                        d.pyname = d.s  # the generator's source name, before its hidden binding
                    d.s = "_pys_cm_" + d.s
                    d.kids = d.kids[:3]
                    kept.append(d)
                    kept.append(w)
                else:
                    kept.append(d)
            b.kids = kept
        top.append(st)
    n.kids = top


# functools' class tools that a module's class statements may use, and what @total_ordering
# makes of the first of __lt__, __le__, __gt__ and __ge__ that a class body defines: the others,
# each as CPython's functools computes it from that one (the operation, with A the object and B
# the other)
FUNCTOOLS_NAMES = ["cached_property", "total_ordering"]
# the methods functools.total_ordering() adds for a class's own one, each as CPython computes it
# from R, what that one returns for the operands A and B (functools' _gt_from_lt & co)
ORDERINGS: dict[str, list[list[str]]] = {
    "__lt__": [["__gt__", "not R and A != B"], ["__le__", "R or A == B"], ["__ge__", "not R"]],
    "__le__": [["__ge__", "not R or A == B"], ["__lt__", "R and A != B"], ["__gt__", "not R"]],
    "__gt__": [["__lt__", "not R and A != B"], ["__ge__", "R or A == B"], ["__le__", "not R"]],
    "__ge__": [["__le__", "not R or A == B"], ["__gt__", "R and A != B"], ["__lt__", "not R"]],
}


def functools_names(body: Node) -> dict[str, str]:
    # the names module body binds functools' cached_property and total_ordering as (from
    # functools import total_ordering, or as another name; import functools, or as f:
    # functools.total_ordering), each to its name in functools
    out: dict[str, str] = {}
    for st in body.kids:
        for a in st.kids if st.kind == "import" else []:
            if a.kind == "alias" and len(a.kids) == 2 and st.s == "from" and a.kids[0].s.startswith("functools.") and a.kids[0].s[10:] in FUNCTOOLS_NAMES:
                out[a.s] = a.kids[0].s[10:]
            elif a.kind == "alias" and len(a.kids) == 2 and a.kids[0].s == "functools" and st.s != "from":
                for k in FUNCTOOLS_NAMES:
                    out[a.s + "." + k] = k
    return out


def functools_calls(n: Node, names: dict[str, str]) -> None:
    # (functools_classes) a call of one of functools' names that the compiler applies as a
    # decorator, anywhere in n, is rejected: cached_property(f) makes an object that no class
    # statement's method is, and total_ordering(C) takes a class as a value
    for kid in n.kids:
        if kid.kind == "call" and dotted(kid.kids[0]) in names:
            made = names[dotted(kid.kids[0])]
            fail(f"{made}(...) as a call is not supported: the compiler applies it where it decorates a {'class statement' if made == 'total_ordering' else 'method of a class statement'} (@{dotted(kid.kids[0])})", kid.line)
        functools_calls(kid, names)


def functools_classes(n: Node, names: dict[str, str]) -> None:
    # (functools) what two decorators of functools (names: as the module imports them) make of
    # the class statements of module body n, as source: the subset has neither class decorators
    # nor descriptors.
    # A method decorated @cached_property is the method _pys_cpget_NAME, and NAME a property that
    # calls it once for an object and keeps what it returns in a field of the object, whose
    # type the method's return annotation gives; CPython keeps it in the object's __dict__.
    # A class decorated @total_ordering gets the ordering methods its body lacks, each computed
    # from the one of __lt__, __le__, __gt__ and __ge__ that CPython's total_ordering() takes of
    # those the body defines, as it computes it (ORDERINGS), with that method's parameters. The
    # method calls type(self)'s own one, and returns NotImplemented where that does
    # (__pys_ordering: Gen.ordering), else a bool. CPython's decorator also takes the ones the
    # class inherits, and those a decorator applied before it defines, which Gen.ordered_class
    # reads where it knows the class's bases (ORDERED)
    if len(names) == 0:
        return
    functools_calls(n, names)
    for st in n.kids:
        if st.kind != "class" and st.kind != "subclass":
            continue
        c = st.kids[0] if st.kind == "subclass" else st
        b = c.kids[0]
        ordered = False
        first = False  # (another decorator applied before @total_ordering: c.kids has the innermost first)
        decos: list[Node] = []
        for dn in c.kids[1:]:
            if names.get(dn.s, "") == "total_ordering" and len(dn.kids) == 0:
                ordered = True
            else:
                first = first or not ordered
                decos.append(dn)
        kept: list[Node] = []
        for d in b.kids:
            if d.kind == "def" and len(d.kids) == 4 and d.kids[3].kind == "deco" and len(d.kids[3].kids) == 0 and names.get(d.kids[3].s, "") == "cached_property":
                if len(d.kids[0].kids) != 1 or d.kids[0].kids[0].kind != "param":
                    fail(f"@cached_property method {st.s}.{d.s}() takes the object alone", d.line)
                if d.kids[1].kind == "noann":
                    fail(f"@cached_property method {st.s}.{d.s}() needs a return annotation: the type of the value it keeps", d.line)
                if len([x for x in decos if x.s == "dataclass" or x.s.endswith(".dataclass")]) > 0:
                    fail(f"@cached_property method {st.s}.{d.s}() of a dataclass is not supported", d.line)
                me = d.kids[0].kids[0].s
                flag = Parser(Lexer(f"_pys_cpset_{d.s}: bool = False\n", d.line).file()).module().kids[0]
                val = Parser(Lexer(f"_pys_cpval_{d.s}: bool\n", d.line).file()).module().kids[0]
                val.kids[1] = clone(d.kids[1])
                src = f"@property\ndef {d.s}({me}):\n    if not {me}._pys_cpset_{d.s}:\n        {me}._pys_cpval_{d.s} = {me}._pys_cpget_{d.s}()\n        {me}._pys_cpset_{d.s} = True\n    return {me}._pys_cpval_{d.s}\n"
                prop = Parser(Lexer(src, d.line).file()).module().kids[0]
                prop.kids[1] = clone(d.kids[1])
                # (an assignment replaces what the object keeps, and del forgets it, so that the
                # next read calls the method again: CPython's is no data descriptor, and these
                # write and delete the entry of the object's __dict__)
                src = f"@{d.s}.setter\ndef {d.s}({me}, _pys_cp_value: bool) -> None:\n    {me}._pys_cpval_{d.s} = _pys_cp_value\n    {me}._pys_cpset_{d.s} = True\n"
                setter = Parser(Lexer(src, d.line).file()).module().kids[0]
                setter.kids[0].kids[1].kids[0] = clone(d.kids[1])
                src = f"@{d.s}.deleter\ndef {d.s}({me}) -> None:\n    if not {me}._pys_cpset_{d.s}:\n        raise AttributeError(\"'\" + type({me}).__name__ + \"' object has no attribute '{d.s}'\")\n    {me}._pys_cpset_{d.s} = False\n"
                deleter = Parser(Lexer(src, d.line).file()).module().kids[0]
                d.s = "_pys_cpget_" + d.s
                d.kids = d.kids[:3]
                kept.append(flag)
                kept.append(val)
                kept.append(d)
                kept.append(prop)
                kept.append(setter)
                kept.append(deleter)
            else:
                kept.append(d)
        if ordered:
            root: Node | None = None
            have: dict[str, bool] = {}
            for op in ["__ge__", "__gt__", "__le__", "__lt__"]:  # (the last one found is CPython's max(roots))
                for d in kept:
                    if d.kind == "def" and d.s == op:
                        root = d
                        have[op] = True
            for d in kept:
                if (d.kind == "assign" or d.kind == "annassign") and d.kids[0].kind == "name" and d.kids[0].s in ORDERINGS:
                    fail(f"@total_ordering of class {st.s}, whose body assigns {d.kids[0].s}, is not supported (the decorator reads the methods that def statements of the body define)", d.line)
            if root is None:
                if not first and (st.kind != "subclass" or len([x for x in st.kids[1:] if x.kind != "typeparams" and dotted(x) != "object"]) == 0):
                    fail("ValueError: must define at least one ordering operation: < > <= >=", c.line)
                # (its methods are inherited, or a decorator's: Gen.ordered_class)
            elif len(root.kids[0].kids) != 2 or root.kids[0].kids[0].kind != "param" or root.kids[0].kids[1].kind != "param":
                fail(f"@total_ordering of class {st.s}: {root.s}() takes the object and the other one", root.line)
            else:
                me = root.kids[0].kids[0].s
                other = root.kids[0].kids[1].s
                for made in ORDERINGS[root.s]:
                    if made[0] in have:
                        continue
                    # (A, B and R are the table's own names: a parameter may be called any of them)
                    body = made[1].replace("A", "\x00").replace("B", "\x01").replace("R", "_pys_to_result").replace("\x00", me).replace("\x01", other)
                    w = Parser(Lexer(f"def {made[0]}({me}, {other}) -> bool:\n    _pys_to_result = __pys_ordering({me}, {other}, {root.s!r})\n    return {body}\n", root.line).file()).module().kids[0]
                    w.kids[0] = clone(root.kids[0])
                    kept.append(w)
            ORDERED[c.line] = " ".join((["+"] if first else []) + [op for op in ORDERINGS if op in have])
        b.kids = kept
        c.kids = [b] + decos


# lib/enum.py's names a module may import, and the classes of them an enum class derives from
ENUM_NAMES = ["Enum", "IntEnum", "StrEnum", "ReprEnum", "EnumType", "EnumMeta", "auto", "unique", "Flag", "IntFlag", "_simple_enum", "global_enum",
              "member", "nonmember", "property", "verify", "EnumCheck", "UNIQUE", "CONTINUOUS", "NAMED_FLAGS",
              "FlagBoundary", "STRICT", "CONFORM", "EJECT", "KEEP", "EnumDict", "_test_simple_enum"]
ENUM_BASES = ["Enum", "IntEnum", "StrEnum", "Flag", "IntFlag"]
# the methods that make or look up enum members, which the compiler makes
ENUM_HOOKS = ["__new__", "__init__", "_generate_next_value_", "__init_subclass__", "__set_name__", "_numeric_repr_"]
# a flag class's boundary=, by its FlagBoundary member's name: the member's value, which the
# class's _FlagType object keeps
ENUM_BOUNDARIES = {"STRICT": "strict", "CONFORM": "conform", "EJECT": "eject", "KEEP": "keep"}
ENUM_CHECKS = ["UNIQUE", "CONTINUOUS", "NAMED_FLAGS"]  # (verify()'s, EnumCheck's members)
# lib/enum.py's names that lib/_pystachy_enum.py holds (enum_elsewhere): FlagBoundary's and
# EnumCheck's StrEnum classes and members, and verify, which reads them
ENUM_ELSEWHERE = ["FlagBoundary", "STRICT", "CONFORM", "EJECT", "KEEP", "EnumCheck", "UNIQUE", "CONTINUOUS", "NAMED_FLAGS", "verify"]
# lib/enum.py's names that a program may import but not call, and why
ENUM_UNCALLED = {"_test_simple_enum": "enum._test_simple_enum() is not supported: CPython's compares the two classes' __dict__s, which Pystachy's enum classes do not have",
                 "EnumDict": "enum.EnumDict is not supported: it is the namespace of a class body that CPython's EnumType.__prepare__ makes, where the compiler reads an enum class's body itself"}


def nested_classes(n: Node) -> None:
    # each class statement directly in the body of a class statement C of module body n, and in
    # those in turn: a class of the module named C.N, its __qualname__ (whose last part is its
    # __name__), whose statement runs just before C's, as CPython runs it in C's body, which reads
    # it as N from then on in its class scope (nested_reads). C binds N to it, a class attribute,
    # but to an enum class, which no class attribute holds here; an enum class's body keeps its
    # nested classes, which stay errors. Other modules and later code read it as C.N
    # (Loader.nested_ref)
    enums = enum_names(n)
    kinds: dict[str, bool] = {}  # (the module's enum classes so far)
    out: list[Node] = []
    for st in n.kids:
        hoist_nested(st, out, enums, kinds)
    n.kids = out


# the names whose use reads a module's or an object's names at run time, as a string may name them:
# a function or method that one may reach runs as often as the program decides (once_functions)
ONCE_DYNAMIC = "getattr setattr hasattr delattr vars dir globals locals eval exec compile __import__ __dict__ attrgetter methodcaller getmembers".split()
# those of them that name no attribute at run time where each call gives the name as a string literal
LITERAL_REFLECTION = "getattr setattr hasattr delattr".split()
# the decorators that a function's class statement may apply to a class that local_classes hoists,
# and to its methods: what they do does not depend on when the class statement runs
LOCAL_CLASS_DECOS = "dataclass dataclasses.dataclass total_ordering functools.total_ordering final typing.final unique enum.unique".split()
LOCAL_METHOD_DECOS = "staticmethod classmethod property abstractmethod abc.abstractmethod functools.cached_property cached_property".split()


def once_walk(n: Node, scope: str, top: int, once: bool, call: bool, refs: dict[str, list[tuple[str, int, bool, bool]]]) -> None:
    # (once_functions) each name n mentions (a name, an attribute's name, a decorator's names, an
    # import's alias, a string), with its scope ("" the module's code, F a function's, K.F a
    # method's, "?" another's), the module's statement it is in (top), whether it runs at most once
    # each time its scope runs (once) and whether a call calls it (call)
    k = n.kind
    if k == "name" or k == "alias" or k == "str" or k == "attr":
        refs[n.s] = refs.get(n.s, []) + [(scope, top, once, call)]
    if k == "deco":
        for part in n.s.split("."):
            refs[part] = refs.get(part, []) + [(scope, top, False, False)]
    if k == "for" or k == "while" or k == "lambda" or k == "listcomp" or k == "setcomp" or k == "dictcomp" or k == "asynccomp":
        once = False  # (what runs again: a loop's code, a lambda's, a comprehension's)
    if k == "def" or k == "class" or k == "subclass":
        scope = "?"  # (a function's own: it may be called often)
        once = False
    for i in range(len(n.kids)):
        once_walk(n.kids[i], scope, top, once, k == "call" and i == 0, refs)


def literal_reflections(n: Node, name: str) -> int:
    # (once_functions) how many calls in n call builtin name (getattr, hasattr, setattr, delattr)
    # with a string literal as the attribute's name, name(o, "x", ...)
    k = 1 if n.kind == "call" and len(n.kids) >= 3 and n.kids[0].kind == "name" and n.kids[0].s == name and n.kids[2].kind == "str" and n.kids[1].kind != "starred" else 0
    for x in n.kids:
        k += literal_reflections(x, name)
    return k


def binds_name(n: Node, name: str) -> bool:
    # (once_functions) does n bind name otherwise than by a name node (a def, class, parameter,
    # import alias or except clause of its name), as once_walk's mentions would not show
    if n.s == name and n.kind in ["def", "class", "subclass", "param", "starparam", "dstarparam", "alias", "except", "global", "nonlocal"]:
        return True
    for x in n.kids:
        if binds_name(x, name):
            return True
    return False


def once_functions(body: Node, fns: dict[str, Node], dyn: list[str]) -> dict[str, int]:
    # the main program's functions (F, top-level defs) and methods (K.F, of its top-level classes)
    # that run at most once, each with the module statement during which it runs: the one name
    # that names it is a call that its module's code makes, outside loops, comprehensions and
    # lambdas, or one that such a function makes so in turn. fns: each function's def; dyn: the
    # names of ONCE_DYNAMIC the module uses (a method may then run through its name)
    refs: dict[str, list[tuple[str, int, bool, bool]]] = {}
    for i in range(len(body.kids)):
        st = body.kids[i]
        if st.kind == "def":
            fns[st.s] = st if st.s not in fns else body  # (bound twice: no function of its own)
            for x in st.kids[:2] + st.kids[3:]:
                once_walk(x, "", i, False, False, refs)
            once_walk(st.kids[2], st.s, i, True, False, refs)
        elif st.kind == "class" or st.kind == "subclass":
            c = st.kids[0] if st.kind == "subclass" else st
            for x in st.kids[1:] + c.kids[1:]:
                once_walk(x, "", i, False, False, refs)
            for d in c.kids[0].kids:
                if d.kind == "def":
                    key = c.s + "." + d.s
                    fns[key] = d if key not in fns else body
                    for x in d.kids[:2] + d.kids[3:]:
                        once_walk(x, "", i, False, False, refs)
                    once_walk(d.kids[2], key, i, True, False, refs)
                else:
                    once_walk(d, "?", i, False, False, refs)
        else:
            once_walk(st, "", i, True, False, refs)
    for dn in ONCE_DYNAMIC:
        # (getattr(o, "name") and the like name no function at run time: their string, a
        # mention of the function it names, is in refs, which keeps that function from running
        # once; what else mentions them, or binds their name, may)
        if dn in refs and not (dn in LITERAL_REFLECTION and len(refs[dn]) == literal_reflections(body, dn) and not binds_name(body, dn)):
            dyn.append(dn)
    out: dict[str, int] = {}
    grew = True
    while grew:
        grew = False
        for key in fns:
            nm = key[key.rfind(".") + 1 :]
            if key in out or fns[key] is body or len(fns[key].kids) > 3 or (nm.startswith("__") and nm.endswith("__")) or len(dyn) > 0:
                continue
            rs = refs.get(nm, [])
            if len(rs) != 1 or not rs[0][3] or not rs[0][2]:
                continue
            if rs[0][0] == "":
                out[key] = rs[0][1]
                grew = True
            elif rs[0][0] in out and rs[0][0] != key:
                out[key] = out[rs[0][0]]
                grew = True
    return out


def local_reads(n: Node, out: dict[str, bool]) -> None:
    # (local_classes) every name n reads or binds, also in the functions, lambdas and
    # comprehensions it nests (more than it reads from its scope: as safe)
    if n.kind == "name":
        out[n.s] = True
    for k in n.kids:
        local_reads(k, out)


def local_inert(e: Node) -> bool:
    # (local_classes) does evaluating expression e, a class body's value or a default, run no code
    # of the program's and no call: literals, names, attributes and the displays of them, and
    # dataclasses.field() of them
    k = e.kind
    if is_const(e) or k == "name" or k == "Ellipsis" or k == "bytes" or k == "noann":
        return True
    if k == "attr" or k == "tuple" or k == "list" or k == "kw" or k == "index" or (k == "binop" and e.s == "|"):
        return all(local_inert(x) for x in e.kids)  # (also the types of annotations: list[int], int | None)
    if k == "call" and e.kids[0].kind == "name" and e.kids[0].s in ["field", "dataclasses.field"]:
        return all(local_inert(x) for x in e.kids[1:])
    return k == "call" and e.kids[0].kind == "attr" and e.kids[0].s == "field" and e.kids[0].kids[0].kind == "name" and e.kids[0].kids[0].s == "dataclasses" and all(local_inert(x) for x in e.kids[1:])


def local_binds(n: Node, name: str) -> bool:
    # (local_problem) does a function, lambda, comprehension or class that code n holds bind name
    k = n.kind
    if (k == "def" or k == "class" or k == "subclass") and name in scope_names(n.kids[0] if k == "subclass" else n):
        return True
    if k == "lambda" and len([p for p in n.kids[0].kids if p.s == name]) > 0:
        return True
    if k == "listcomp":
        bound: list[str] = []
        comp_names(n, bound)
        if name in bound:
            return True
    for x in n.kids:
        if local_binds(x, name):
            return True
    return False


def attr_named(n: Node, name: str) -> bool:
    # (Loader.program) does code n read an attribute name, or hold the string name
    if (n.kind == "attr" or n.kind == "str") and n.s == name:
        return True
    for k in n.kids:
        if attr_named(k, name):
            return True
    return False


def local_rename(n: Node, names: dict[str, str]) -> None:
    # (local_classes) each read of a class a function's body defines (names: its name there, and
    # the module's), in code that runs after its statement, as the module's class; also in the
    # strings of annotations (forward references: -> "Square")
    if n.kind == "name" and n.s in names:
        n.s = names[n.s]
    if n.kind == "def":
        for p in n.kids[0].kids:
            if len(p.kids) > 0:
                local_rename_ann(p.kids[0], names)
        local_rename_ann(n.kids[1], names)
    if n.kind == "annassign" and len(n.kids) > 1:
        local_rename_ann(n.kids[1], names)
    for k in n.kids:
        local_rename(k, names)


def local_rename_ann(n: Node, names: dict[str, str]) -> None:
    # (local_rename) the strings in annotation n: each identifier of them that names one of names
    if n.kind == "str":
        out = ""
        word = ""
        for ch in n.s + " ":
            if ch.isalnum() or ch == "_" or (ch == "." and word != ""):
                word += ch
                continue
            out += names[word] if word in names else word
            out += ch
            word = ""
        n.s = out[:-1]
    for k in n.kids:
        local_rename_ann(k, names)


def local_problem(st: Node, j: int, body: list[Node], d: Node, flocals: dict[str, bool], hoisted: dict[str, str], early: dict[str, bool], caps: dict[str, bool]) -> str:
    # (local_classes) why class statement st, statement j of the body of function d (whose names
    # flocals are), cannot be a class of the module, or "": what it does tells nothing of when it
    # runs (inert decorators, header and class body), its methods read none of the function's
    # names but the classes it hoists (hoisted) and those caps takes (capture_problem decides on
    # them), and the function reads its name only after it
    c = st.kids[0] if st.kind == "subclass" else st
    if c.s.startswith("__"):
        return "a private name"
    for x in body[:j]:
        if names_name(x, c.s):
            return f"the function names {c.s} before its class statement"
    if bind_count(body, c.s) != 2:
        return f"the function binds {c.s} otherwise too"
    for x in body[j + 1 :]:
        if local_binds(x, c.s):
            return f"a function, lambda, comprehension or class after it binds {c.s}"
    for x in c.kids[1:]:
        if x.s not in LOCAL_CLASS_DECOS or not all(local_inert(a) for a in x.kids):
            return f"decorator @{x.s}"
    bases = st.kids[1:] if st.kind == "subclass" else []
    for x in bases:
        if not local_inert(x):
            return "a base that runs code"
    reads: dict[str, bool] = {}
    eager: dict[str, bool] = {}  # (what the class statement reads as it runs, which Pystachy runs earlier)
    for x in bases + c.kids[1:]:
        local_reads(x, reads)
        local_reads(x, eager)
    for x in c.kids[1:]:
        eager[x.s.split(".")[0]] = True  # (a decorator's name)
    for x in c.kids[0].kids:
        k = x.kind
        if k == "pass" or (k == "expr" and (x.kids[0].kind == "str" or x.kids[0].kind == "Ellipsis")):
            continue
        if (k == "assign" or k == "annassign") and all(t.kind == "name" for t in x.kids[:1]) and local_inert(x.kids[-1]):
            local_reads(x, reads)
            if k == "assign" or len(x.kids) == 3:
                local_reads(x.kids[-1], eager)
            continue
        if k != "def":
            return f"a {k} statement in its body"
        for dd in x.kids[3:]:
            if dd.s not in LOCAL_METHOD_DECOS and not dd.s.endswith(".setter") and not dd.s.endswith(".deleter") and not dd.s.endswith(".getter"):
                return f"method decorator @{dd.s}"
            if not dd.s.endswith(".setter") and not dd.s.endswith(".deleter") and not dd.s.endswith(".getter"):
                eager[dd.s.split(".")[0]] = True
        for p in x.kids[0].kids:
            for dv in p.kids[1:]:
                if not local_inert(dv):
                    return f"a default of {x.s}() that runs code"
                local_reads(dv, eager)
        own = scope_names(x)
        for h in hoisted:
            if h in own:
                return f"{x.s}() binds {h}"
        if c.s in own:
            return f"{x.s}() binds {c.s}"
        mr: dict[str, bool] = {}
        local_reads(x, mr)
        for nm in mr:
            if nm not in own and nm in flocals and nm not in hoisted and nm != c.s:
                caps[nm] = True
            elif nm not in own:
                reads[nm] = True
        if has_kind(x, "nonlocal"):
            return f"{x.s}() declares a nonlocal name"
    for nm in reads:
        if nm in flocals and nm not in hoisted and nm != c.s:
            return f"it reads {nm}, a name of the function"
    for nm in eager:
        if nm not in hoisted and nm not in early:
            return f"its statement reads {nm}, which the module may bind or change while the function runs (Pystachy makes the class before the module statement that runs the function)"
    return ""


def own_yield(n: Node) -> bool:
    # (multi_problem) does code n hold a yield outside the functions, lambdas and classes it defines
    if n.kind == "yield":
        return True
    if n.kind == "def" or n.kind == "lambda" or n.kind == "class" or n.kind == "subclass":
        return False
    for k in n.kids:
        if own_yield(k):
            return True
    return False


def mention_names(n: Node, names: dict[str, bool], attrs: dict[str, bool]) -> None:
    # (multi_recursive) each name code n mentions, as once_walk takes them: by a name, an import
    # alias or a decorator (names), by an attribute's name (attrs), by a string (both)
    if n.kind == "name" or n.kind == "alias" or n.kind == "str":
        names[n.s] = True
    if n.kind == "attr" or n.kind == "str":
        attrs[n.s] = True
    if n.kind == "deco":
        for part in n.s.split("."):
            names[part] = True
            attrs[part] = True
    for k in n.kids:
        mention_names(k, names, attrs)


def multi_recursive(key: str, fns: dict[str, Node], n: Node) -> bool:
    # (multi_problem) may function key call itself: is it among the main program's functions and
    # methods (fns) that the names its code mentions reach: a name, the function of its name and,
    # for a class's name, all of that class's methods (which its construction and operators may
    # call); an attribute's name, the methods of its name; and those functions' own names in turn.
    # One that the module binds more than once reaches any. A function that runs through a name no
    # code mentions (a computed getattr) is ONCE_DYNAMIC's, which multi_problem rejects first. An
    # operator's special method, or a callback a stored value holds, runs where no name shows it:
    # this is no proof that the function never runs twice at once, which Gen.multirun_of's rule
    # does not need (objects of two runs still cannot meet)
    seen: dict[str, bool] = {}
    todo = [key]
    while len(todo) > 0:
        k = todo.pop()
        names: dict[str, bool] = {}
        attrs: dict[str, bool] = {}
        mention_names(fns[k], names, attrs)
        for k2 in fns:
            at = k2.rfind(".")
            if k2 not in seen and ((at < 0 and k2 in names) or (at > 0 and (k2[at + 1 :] in attrs or k2[:at] in names))):
                if fns[k2] is n:
                    return True  # (a name bound twice: code that may be any)
                seen[k2] = True
                todo.append(k2)
    return key in seen


# the annotations whose types are the builtins' alone (no class of the program's, which a class
# template could be, and no Any or object): a function annotated so is no template
SAFE_ANNS = ["int", "float", "str", "bool", "bytes", "None", "list", "dict", "set", "frozenset", "tuple"]


def safe_ann(a: Node) -> bool:
    # (eager_def) is annotation a made of SAFE_ANNS: names, their subscripts and unions
    if a.kind == "name" or a.kind == "None":
        return a.kind == "None" or a.s in SAFE_ANNS
    if a.kind == "index" or a.kind == "tuple":
        return all(safe_ann(k) for k in a.kids)
    return a.kind == "binop" and a.s == "|" and all(safe_ann(k) for k in a.kids)


def value_return(n: Node) -> bool:
    # (eager_def) does code n hold a return of a value outside the functions it defines
    if n.kind == "return" and len(n.kids) > 0 and n.kids[0].kind != "None":
        return True
    if n.kind == "def" or n.kind == "lambda" or n.kind == "class" or n.kind == "subclass":
        return False
    for k in n.kids:
        if value_return(k):
            return True
    return False


def eager_def(d: Node, method: bool) -> bool:
    # (surely_compiled) is def d no template, which Gen compiles whether or not anything calls it:
    # undecorated, no generator, each parameter (but a method's first) annotated by SAFE_ANNS with
    # no default or a literal one, and its result annotated so or never a returned value
    ps = d.kids[0].kids
    if len(d.kids) > 3 or own_yield(d.kids[2]):
        return False
    for i in range(len(ps)):
        p = ps[i]
        if method and i == 0:
            continue
        if p.kind != "param" or not safe_ann(p.kids[0]) or not all(is_const(x) for x in p.kids[1:]):
            return False
    return safe_ann(d.kids[1]) if d.kids[1].kind != "noann" else not value_return(d.kids[2])


def seed_calls(n: Node, out: dict[str, bool]) -> None:
    # (surely_compiled) the names that code n calls, in what Gen surely compiles of it: not in the
    # functions, lambdas and classes it defines, nor in an if statement (which a constant test
    # may leave out, but if __name__ == "__main__") nor after a return, raise or sys.exit() of its
    # block, which may leave the rest unreachable
    k = n.kind
    if k == "def" or k == "lambda" or k == "class" or k == "subclass":
        return
    if k == "if":
        t = n.kids[0]
        if not (t.kind == "cmp" and t.s == "==" and t.kids[0].kind == "name" and t.kids[0].s == "__name__" and t.kids[1].kind == "str" and t.kids[1].s == "__main__"):
            return
        seed_calls(n.kids[1], out)
        return
    if k == "call" and n.kids[0].kind == "name":
        out[n.kids[0].s] = True
    for x in n.kids:
        seed_calls(x, out)
        if x.kind == "return" or x.kind == "raise" or (x.kind == "expr" and x.kids[0].kind == "call" and dotted(x.kids[0].kids[0]) in ["sys.exit", "exit", "quit"]):
            break


def surely_compiled(n: Node, fns: dict[str, Node]) -> dict[str, bool]:
    # (local_classes) the main program's functions and methods (fns) that Gen surely compiles: a
    # function that the module's code calls (seed_calls), or that such a function calls, and
    # one that is no template (eager_def); a method that is none, of a class that takes part in
    # no inheritance, is no template either (eager_def of its __init__) and has no decorator. A
    # class statement directly in one of those is compiled, and was an error before Pystachy
    # made classes of those in functions that may run more than once: making a class of one
    # elsewhere could make code of the class's an error that nothing compiled before
    out: dict[str, bool] = {}
    bases: dict[str, bool] = {}
    for st in n.kids:
        for b in st.kids[1:] if st.kind == "subclass" else []:
            bases[dotted(b)] = True
    for st in n.kids:
        if st.kind == "def" and fns.get(st.s, n) is st and eager_def(st, False):
            out[st.s] = True
        if st.kind == "class" and len(st.kids) == 1 and st.s not in bases:
            ds = [d for d in st.kids[0].kids if d.kind == "def"]
            if all(eager_def(d, True) for d in ds if d.s == "__init__"):
                for d in ds:
                    if fns.get(st.s + "." + d.s, n) is d and eager_def(d, True):
                        out[st.s + "." + d.s] = True
    calls: dict[str, bool] = {}
    seed_calls(n, calls)
    for key in out:
        seed_calls(fns[key].kids[2], calls)  # (what a function compiled anyway calls is compiled)
    grew = True
    while grew:
        grew = False
        for nm in [x for x in calls]:
            if nm in fns and fns[nm] is not n and nm not in out:
                out[nm] = True
                seed_calls(fns[nm].kids[2], calls)
                grew = True
    return out


def multi_problem(key: str, d: Node, fns: dict[str, Node], n: Node, dyn: list[str]) -> str:
    # (local_classes) why function key (def d), which may run more than once, cannot hold the
    # classes its body's class statements make, each a class of the module, or "": every call's
    # objects of them stay in that call (Gen.multirun_of), which is the only one of that function
    # running: it is no generator and calls itself through no function or method its code names
    # (a special method, which operators call, never: but __init__, which naming its class reaches)
    nm = key[key.rfind(".") + 1 :]
    if len(dyn) > 0:
        return f"the program's {dyn[0]} may reach a function by a name it computes, as getattr(o, name) does; getattr(o, 'x') with a string literal does not"
    if fns[key] is n:
        return f"the module binds {key} more than once"
    if len(d.kids) > 3:
        return f"{key}() is decorated (or async)"
    if nm.startswith("__") and nm.endswith("__") and nm != "__init__":
        return f"{key}() is a special method, which Python may call where no code names it"
    if own_yield(d.kids[2]):
        return f"{key}() is a generator, whose calls may run at once"
    if multi_recursive(key, fns, n):
        return f"{key}() may call itself, through the functions and methods its code names, so that objects of two runs of its class statement could meet"
    return ""


# the special methods whose class statement or attribute reads would run them when it runs (once,
# for each run of the class statement in CPython)
MULTI_HOOKS = ["__init_subclass__", "__set_name__", "__class_getitem__", "__prepare__"]


def class_target(t: Node, names: dict[str, str]) -> bool:
    # (class_stores) is t, a target, an attribute of a class: of one of names (a function's
    # classes), of cls, of type(...) or of an object's __class__; or a display of targets one is
    if t.kind == "attr":
        o = t.kids[0]
        return (o.kind == "name" and (o.s in names or o.s == "cls" or o.s in names.values())) or (o.kind == "call" and o.kids[0].kind == "name" and o.kids[0].s == "type") or (o.kind == "attr" and o.s == "__class__")
    if t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
        return any(class_target(k, names) for k in t.kids)
    return False


def class_stores(n: Node, names: dict[str, str]) -> int:
    # (multi_class_problem) the line of a statement of code n that stores, deletes or sets an
    # attribute of a class (class_target), or 0: a class inside a function that may run more than
    # once has one class object, which a store would change for every run of its class statement
    k = n.kind
    targets = n.kids[:-1] if k == "assign" else n.kids[:1] if k == "augassign" or k == "annassign" or k == "for" or k == "walrus" else n.kids[1:] if k == "withitem" else n.kids if k == "del" else []
    if any(class_target(t, names) for t in targets):
        return n.line
    if k == "call" and n.kids[0].kind == "name" and (n.kids[0].s == "setattr" or n.kids[0].s == "delattr") and len(n.kids) > 1 and class_target(mk("attr", "x", n.line, [n.kids[1]]), names):
        return n.line
    for x in n.kids:
        line = class_stores(x, names)
        if line != 0:
            return line
    return 0


def multi_class_problem(st: Node, hoisted: dict[str, str], early: dict[str, bool]) -> str:
    # (local_classes) why class statement st, inside a function that may run more than once, cannot
    # be one class of the module, or "", beyond local_problem's reasons: one class object serves
    # every run of the statement where nothing can tell them apart, so its bases are the
    # function's other classes, object and builtin exceptions, whose methods keep no object (a
    # class of the module's or of lib, an enum class's too, could keep one that Gen.multirun_of
    # does not see: its methods take the object as their own class's), its class attributes and
    # its methods' defaults are literal constants, which every run would make alike, and it
    # defines no hook that each run of the statement would call
    c = st.kids[0] if st.kind == "subclass" else st
    for b in st.kids[1:] if st.kind == "subclass" else []:
        nm = dotted(b)
        if nm in hoisted or nm == "object" or (is_excname(nm) and "." not in nm and nm in early):
            continue
        return f"its base {nm if nm != '' else 'expression'}, which is not one of the function's classes, object or a builtin exception, may have methods that keep its objects"
    for x in c.kids[0].kids:
        if x.kind == "def" and x.s in MULTI_HOOKS:
            return f"it defines {x.s}(), which each run of the class statement would call"
        for p in x.kids[0].kids if x.kind == "def" else []:
            for dv in p.kids[1:]:
                if not is_const(dv):
                    return f"a default of {x.s}() that is no literal constant, which each run of the class statement would evaluate again"
        if (x.kind == "assign" or (x.kind == "annassign" and len(x.kids) == 3)) and not is_const(x.kids[-1]) and not slots_tuple(x):
            return "a class attribute whose value is no literal constant, which each run of the class statement would evaluate again"
    return ""


def slots_tuple(st: Node) -> bool:
    # (multi_class_problem) is class-body statement st __slots__ = a tuple of string literals,
    # which every run of the class statement would make alike (a list could change)
    v = st.kids[-1]
    return st.kind == "assign" and st.kids[0].kind == "name" and st.kids[0].s == "__slots__" and (v.kind == "str" or (v.kind == "tuple" and all(x.kind == "str" for x in v.kids)))


def multi_raises(n: Node, excs: dict[str, dict[str, bool]], tries: list[Node], why: list[str]) -> None:
    # (local_classes) each raise of one of a function's classes that derive from a builtin
    # exception (excs: each, and the names an except clause catches it by), in the function's code
    # n inside tries (the try statements whose body holds it, innermost last; a with statement
    # around it, whose __exit__ would take the exception, is a with node): LOCALRAISE takes its
    # line where an except clause of one of those catches it, before any with statement, without
    # binding a name to it by a builtin class's name (which no type would tell holds it) and
    # without raising it again; else why takes the reason. A raise in a function or class the code holds
    # (a method of the class, which may run where no try of the function is) is an error too, as is
    # one of a name (raise e, which only Gen.exc_of's check sees)
    k = n.kind
    if k == "raise" and len(n.kids) > 0:
        e = n.kids[0].kids[0] if n.kids[0].kind == "call" else n.kids[0]
        if e.kind == "name" and e.s in excs:
            reason = caught(e.s, excs, tries) if len(n.kids) == 1 else f"raise {e.s}(...) from ..., whose cause the exception would take along"
            if reason == "":
                LOCALRAISE[n.line] = True
            elif len(why) == 0:
                why.append(reason)
        return
    if k == "def" or k == "lambda" or k == "class" or k == "subclass":
        for nm in excs:
            if raises_name(n, nm) and len(why) == 0:
                why.append(f"a function or method inside it raises {nm}, where no try of the function may catch it")
        return
    if k == "try":
        multi_raises(n.kids[0], excs, tries + [n], why)
        for x in n.kids[1:]:
            multi_raises(x, excs, tries, why)
        return
    if k == "with":
        for x in n.kids:
            multi_raises(x, excs, tries + [mk("with", "", n.line, [])], why)
        return
    for x in n.kids:
        multi_raises(x, excs, tries, why)


def raises_name(n: Node, name: str) -> bool:
    # (multi_raises) does code n hold a raise of name or of a call of it
    if n.kind == "raise" and len(n.kids) > 0 and mentions(n.kids[0], [name]):
        return True
    for k in n.kids:
        if raises_name(k, name):
            return True
    return False


def caught(name: str, excs: dict[str, dict[str, bool]], tries: list[Node]) -> str:
    # (multi_raises) why a raise of class name inside tries may leave the function, or ""
    for t in reversed(tries):
        if t.kind == "with":
            return f"a with statement around the raise of {name} would pass it to its __exit__"
        if t.s == "*":
            return f"an except* clause around the raise of {name}"
        for h in t.kids[1:]:
            if h.kind != "except":
                continue
            typ = h.kids[0]
            hit = typ.kind == "omit" or (typ.kind == "tuple" and any(dotted(x) in excs[name] for x in typ.kids)) or dotted(typ) in excs[name]
            if not hit:
                continue
            if h.s != "" and not (typ.kind == "name" and typ.s in excs):
                return f"except ... as {h.s} catches {name} by the name of a class that is not the function's, so that no type of {h.s} would tell that it holds {name}"
            if has_bare_raise(h.kids[1]):
                return f"the except clause that catches {name} raises it again"
            return ""
    return f"no try of the function catches the {name} it raises, which would leave the call that made its class"


def has_bare_raise(n: Node) -> bool:
    # (caught) does code n hold a bare raise outside the functions it defines
    if n.kind == "raise" and len(n.kids) == 0:
        return True
    if n.kind == "def" or n.kind == "lambda" or n.kind == "class" or n.kind == "subclass":
        return False
    for k in n.kids:
        if has_bare_raise(k):
            return True
    return False


# the hidden field of a class inside a function that may run more than once that holds one of the
# function's names its methods read (capture_rewrite), and its __init__'s parameter that takes it
CAPFIELD = " cap."
CAPARG = "_pys_cap_"
# the decorators of such a class whose methods read the function's names: they add no __init__
CAPTURE_DECOS = "total_ordering functools.total_ordering final typing.final".split()


def bad_class_use(n: Node, name: str) -> bool:
    # (capture_problem) does code n use class name otherwise than as a call's callee (name(...)),
    # the class of isinstance() or issubclass(), an attribute's object (name.x, but __init__,
    # __new__ and __call__), an operand of is, is not, == or !=, or in an annotation: a use that
    # could make an object of it without the names its __init__ takes (capture_rewrite)
    k = n.kind
    if k == "name":
        return n.s == name
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s == name:
        return any(bad_class_use(a, name) for a in n.kids[1:])
    if k == "call" and n.kids[0].kind == "name" and (n.kids[0].s == "isinstance" or n.kids[0].s == "issubclass") and len(n.kids) == 3:
        t = n.kids[2]
        named = (t.kind == "name" and t.s == name) or (t.kind == "tuple" and all(x.kind == "name" or not bad_class_use(x, name) for x in t.kids))
        return bad_class_use(n.kids[1], name) or (not named and bad_class_use(t, name))
    if k == "attr" and n.kids[0].kind == "name" and n.kids[0].s == name:
        return n.s == "__init__" or n.s == "__new__" or n.s == "__call__"
    if k == "cmp" and (n.s == "is" or n.s == "is not" or n.s == "==" or n.s == "!="):
        return any(not (x.kind == "name" and x.s == name) and bad_class_use(x, name) for x in n.kids)
    if k == "def":
        # (its annotations name the class: no use of it)
        for p in n.kids[0].kids:
            if any(bad_class_use(x, name) for x in p.kids[1:]):
                return True
        return bad_class_use(n.kids[2], name) or any(bad_class_use(x, name) for x in n.kids[3:])
    if k == "annassign":
        return bad_class_use(n.kids[0], name) or any(bad_class_use(x, name) for x in n.kids[2:])
    return any(bad_class_use(x, name) for x in n.kids)


def rebinds(n: Node, name: str) -> bool:
    # (capture_problem) does code n of a function rebind its variable name: in the function's own
    # scope, a del or a global declaration of it; anywhere but inside a function or lambda it
    # holds, a walrus to it (which a comprehension's binds in the function); inside one, a nonlocal
    # declaration of it. A parameter or a local of a function or lambda it holds is that one's own
    # (bind_count counts the function's own assignments)
    k = n.kind
    if k == "nonlocal" and mentions(n, [name]):
        return True
    if k == "def" or k == "lambda" or k == "class" or k == "subclass":
        return any(nested_nonlocal(x, name) for x in n.kids)
    if (k == "del" or k == "global") and mentions(n, [name]):
        return True
    if k == "walrus" and len(n.kids) > 0 and n.kids[0].kind == "name" and n.kids[0].s == name:
        return True
    return any(rebinds(x, name) for x in n.kids)


def nested_nonlocal(n: Node, name: str) -> bool:
    # (rebinds) does code n hold a nonlocal declaration of name
    if n.kind == "nonlocal" and mentions(n, [name]):
        return True
    return any(nested_nonlocal(x, name) for x in n.kids)


def names_bound(n: Node, name: str) -> bool:
    # (capture_problem) does code n bind name anywhere, also in the functions, lambdas and
    # comprehensions it holds, or declare it nonlocal or global, or delete it
    k = n.kind
    if (k == "nonlocal" or k == "global" or k == "del") and mentions(n, [name]):
        return True
    if (k == "def" or k == "class" or k == "subclass") and name in scope_names(n.kids[0] if k == "subclass" else n):
        return True
    if k == "lambda" and len([p for p in n.kids[0].kids if p.s == name]) > 0:
        return True
    if k == "listcomp" or k == "setcomp" or k == "dictcomp" or k == "asynccomp":
        bound: list[str] = []
        comp_names(n, bound)
        if name in bound:
            return True
    return any(names_bound(x, name) for x in n.kids)


def capture_problem(st: Node, j: int, body: list[Node], d: Node, caps: dict[str, bool]) -> str:
    # (local_classes) why class statement st, statement j of the body of function d (that may run
    # more than once), whose methods read d's names caps, cannot take them as hidden fields of
    # its objects (capture_rewrite), or "". CPython's methods read each such name where they run,
    # in the cell of the function's run that made their class: the same value as the one an
    # object of the class took where it was made, if d binds the name once, as a parameter or by
    # one assignment of its own before the class statement, and nothing binds it again. Only an
    # instance method reads one (self is the object that holds it), not inside a function or
    # lambda it holds; the class makes its objects by its name alone (C(...) in d after its
    # statement, or in its own instance methods), has no base and no class derives from it
    c = st.kids[0] if st.kind == "subclass" else st
    params = [p.s for p in d.kids[0].kids]
    for nm in sorted(caps):
        if nm.startswith(CAPARG):
            return f"it reads {nm}"
        if nm in params:
            if bind_count(body, nm) != 0 or any(rebinds(x, nm) for x in body):
                return f"its methods read {nm}, which {d.s}() binds again"
            continue
        at = [i for i in range(len(body)) if ((body[i].kind == "assign" and len(body[i].kids) == 2) or (body[i].kind == "annassign" and len(body[i].kids) == 3)) and body[i].kids[0].kind == "name" and body[i].kids[0].s == nm]
        if len(at) != 1 or at[0] > j or bind_count(body, nm) != (1 if body[at[0]].kind == "assign" else 2) or any(rebinds(x, nm) for x in body[:at[0]] + body[at[0] + 1 :]) or rebinds(body[at[0]].kids[-1], nm):
            return f"its methods read {nm}, which {d.s}() does not bind once, unconditionally, before the class statement (they would read it where they run)"
    for b in st.kids[1:] if st.kind == "subclass" else []:
        if dotted(b) != "object":
            return f"its methods read {', '.join(sorted(caps))}, names of the function, and it derives from {dotted(b)}"
    if any(x.kind == "assign" and x.kids[0].kind == "name" and x.kids[0].s == "__slots__" for x in c.kids[0].kids):
        return f"its methods read {', '.join(sorted(caps))}, names of the function, and its __slots__ leave no room for the fields that would hold them"
    for x in c.kids[1:]:
        if x.s not in CAPTURE_DECOS:
            return f"its methods read {', '.join(sorted(caps))}, names of the function, and it has decorator @{x.s}"
    for x in body[j + 1 :]:
        for b in x.kids[1:] if x.kind == "subclass" else []:
            if dotted(b) == c.s:
                return f"its methods read {', '.join(sorted(caps))}, names of the function, and class {x.kids[0].s} derives from it"
    for x in c.kids[0].kids:
        if x.kind != "def":
            continue
        reads: dict[str, bool] = {}
        local_reads(x, reads)
        own = scope_names(x)
        read = [nm for nm in caps if nm in reads and nm not in own]
        static = any(dd.s == "staticmethod" or dd.s == "classmethod" for dd in x.kids[3:])
        if len(read) > 0 and (static or len(x.kids[0].kids) == 0 or x.kids[0].kids[0].kind != "param"):
            return f"{x.s}() reads {read[0]}, a name of the function, but is no instance method, whose object would hold it"
        for nm in read:
            if names_bound(x.kids[2], nm) or nested_fn_reads(x.kids[2], nm):
                return f"{x.s}() reads {nm}, a name of the function, inside a function or lambda, or where a comprehension binds it"
        if (x.s == "__new__" or (x.s == "__init__" and len(x.kids) > 3)):
            return f"its methods read {', '.join(sorted(caps))}, names of the function, and it defines {x.s}() otherwise than an undecorated __init__, which would take them too"
        if constructs(x.kids[2], c.s) and (static or len(x.kids[0].kids) == 0):
            return f"{x.s}() makes an object of it, but is no instance method, whose object would give it the function's names"
        if len(x.kids[0].kids) > 0 and self_makes(x.kids[2], x.kids[0].kids[0].s):
            return f"{x.s}() makes an object of its class through cls, type() or __class__, which would not give it the function's names"
    for x in body[j + 1 :]:
        for m in [y for y in (x.kids[0].kids[0].kids if x.kind == "subclass" else x.kids[0].kids if x.kind == "class" else []) if y.kind == "def"]:
            if constructs(m, c.s):
                return f"a method of class {x.s} makes an object of it, which would not take the function's names"
    for x in body[j + 1 :] + [y for y in c.kids[0].kids if y.kind == "def"]:
        if starred_make(x, c.s):
            return f"its methods read {', '.join(sorted(caps))}, names of the function, and a call {c.s}(*...) or {c.s}(**...) makes an object of it"
        if bad_class_use(x, c.s):
            return f"its methods read {', '.join(sorted(caps))}, names of the function, and its class object is used as a value, which could make an object without them"
    return ""


def nested_fn_reads(n: Node, name: str) -> bool:
    # (capture_problem) does code n hold a function or lambda that reads name
    if n.kind == "def" or n.kind == "lambda":
        return mentions(n, [name])
    return any(nested_fn_reads(x, name) for x in n.kids)


def constructs(n: Node, name: str) -> bool:
    # (capture_problem) does code n call class name, name(...)
    if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == name:
        return True
    return any(constructs(x, name) for x in n.kids)


def self_makes(n: Node, me: str) -> bool:
    # (capture_problem) does code n call me (a class method's cls), type(...) or an __class__
    f = n.kids[0] if n.kind == "call" else None
    if f is not None and ((f.kind == "name" and f.s == me) or (f.kind == "call" and f.kids[0].kind == "name" and f.kids[0].s == "type") or (f.kind == "attr" and f.s == "__class__")):
        return True
    return any(self_makes(x, me) for x in n.kids)


def starred_make(n: Node, name: str) -> bool:
    # (capture_problem) does code n call class name with *args or **kwargs
    if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == name and any(a.kind == "starred" or a.kind == "dstarred" for a in n.kids[1:]):
        return True
    return any(starred_make(x, name) for x in n.kids)


def cap_reads(n: Node, caps: dict[str, bool], me: str) -> None:
    # (capture_rewrite) each read of one of caps in method code n as me's hidden field of it
    # (not in annotations, which are never evaluated there)
    k = n.kind
    if k == "name" and n.s in caps:
        n.kind = "attr"
        n.s = CAPFIELD + n.s
        put_kids(n, [mk("name", me, n.line, [])])
        return
    if k == "def":
        for p in n.kids[0].kids:
            for x in p.kids[1:]:
                cap_reads(x, caps, me)
        for x in n.kids[2:]:
            cap_reads(x, caps, me)
        return
    if k == "annassign":
        cap_reads(n.kids[0], caps, me)
        for x in n.kids[2:]:
            cap_reads(x, caps, me)
        return
    for x in n.kids:
        cap_reads(x, caps, me)


def cap_calls(n: Node, name: str, args: list[Node]) -> None:
    # (capture_rewrite) each call name(...) in code n as name(args..., ...)
    for x in n.kids:
        cap_calls(x, name, args)
    if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == name:
        put_kids(n, n.kids[:1] + [clone(a) for a in args] + n.kids[1:])


def capture_rewrite(st: Node, j: int, body: list[Node], d: Node, caps: dict[str, bool]) -> None:
    # (local_classes) class statement st, statement j of the body of function d, whose methods
    # read d's names caps (capture_problem): each object of it takes them as hidden fields
    # (CAPFIELD), which its __init__ stores first from parameters of its own before any other
    # (CAPARG: an __init__ of its own where it had none), from d's names where d makes it and
    # from its own fields where its methods do; its methods read the fields. A mutable value is
    # the same object, as CPython's cell holds it
    c = st.kids[0] if st.kind == "subclass" else st
    names = sorted(caps)
    line = st.line
    anns: dict[str, Node] = {}
    for p in d.kids[0].kids:
        if p.s in caps and p.kind == "param":
            anns[p.s] = p.kids[0]
    for x in body[:j]:
        if x.kind == "annassign" and x.kids[0].kind == "name" and x.kids[0].s in caps:
            anns[x.kids[0].s] = x.kids[1]
    init: Node | None = None
    for x in c.kids[0].kids:
        if x.kind != "def":
            continue
        if x.s == "__init__":
            init = x
        if any(dd.s == "staticmethod" or dd.s == "classmethod" for dd in x.kids[3:]):
            continue
        me = x.kids[0].kids[0].s
        own = scope_names(x)  # (a method's own names, its parameters among them: none of the function's)
        cap_reads(x, {nm: True for nm in caps if nm not in own}, me)
        cap_calls(x.kids[2], c.s, [mk("attr", CAPFIELD + nm, line, [mk("name", me, line, [])]) for nm in names])
    if init is None:
        noann = mk("noann", "", line, [])
        init = mk("def", "__init__", line, [mk("params", "0,-1", line, [mk("param", "self", line, [noann, clone(noann)])]), mk("None", "", line, []), mk("block", "", line, [])])
        put_kids(c.kids[0], c.kids[0].kids + [init])
    ps = init.kids[0]
    me = ps.kids[0].s
    new = [mk("param", CAPARG + nm, line, [clone(anns[nm]) if nm in anns else mk("noann", "", line, []), mk("noann", "", line, [])]) for nm in names]
    put_kids(ps, ps.kids[:1] + new + ps.kids[1:])
    marks = ps.s.split(",")
    posonly = int(marks[0])
    kwonly = int(marks[1])
    ps.s = f"{posonly + len(names) if posonly > 0 else 0},{kwonly + len(names) if kwonly >= 0 else -1}"
    stores = [mk("assign", "", line, [mk("attr", CAPFIELD + nm, line, [mk("name", me, line, [])]), mk("name", CAPARG + nm, line, [])]) for nm in names]
    blk = init.kids[2]
    doc = 1 if len(blk.kids) > 0 and blk.kids[0].kind == "expr" and blk.kids[0].kids[0].kind == "str" else 0
    put_kids(blk, blk.kids[:doc] + stores + blk.kids[doc:])
    for x in body[j + 1 :]:
        cap_calls(x, c.s, [mk("name", nm, line, []) for nm in names])


def local_classes(n: Node) -> list[str]:
    # each class statement directly in the body of a main program's function that runs at most once
    # (once_functions), whose class statement then runs at most once too: a class of the module,
    # named F._pys_locals_.C (its __qualname__, F.<locals>.C: Gen.prepare_program's RENAMED), whose
    # statement comes just before the module statement during which F runs, as nothing it does (its
    # inert decorators, bases and body: local_problem) tells when it runs; the code of F that runs
    # after it reads it by that name. One class object is all CPython makes too. The methods whose
    # running once this assumes (a module of lib calling such a name is an error: Loader.program).
    # Those of a function that may run more than once, where every run's class would be alike
    # (multi_problem, multi_class_problem) and no object of one leaves the run that made it
    # (multi_raises here; Gen.multirun_of, by the types that hold them): also one class of the
    # module (MULTIRUN), whose statement comes just before the function's module statement (its
    # bases and decorators are names bound before it: multi_class_problem)
    fns: dict[str, Node] = {}
    dyn: list[str] = []
    once = once_functions(n, fns, dyn)
    rebound: dict[str, bool] = {}
    globals_deep(n.kids, rebound)
    deleted(n.kids, rebound)
    before: dict[int, list[Node]] = {}
    assumed: list[str] = []
    at: dict[str, int] = {}  # (each function's: the module statement before which its classes come)
    surely: dict[str, bool] = {}
    if any(key not in once and fns[key] is not n and has_class(fns[key].kids[2]) for key in fns):
        surely = surely_compiled(n, fns)
    for key in once:
        at[key] = once[key]
    for key in fns:
        if key in once or fns[key] is n or not has_class(fns[key].kids[2]):
            continue
        why = multi_problem(key, fns[key], fns, n, dyn)
        if why == "" and key not in surely:
            why = f"Pystachy cannot tell that the program compiles {key}(): no code of the module calls it outside an if statement, and it is a template, whose parameters or result lack builtin annotations, or a method of a class that is"
        if why == "":
            at[key] = top_index(n, key)
            continue
        for st in fns[key].kids[2].kids:
            if st.kind == "class" or st.kind == "subclass":
                LOCALWHY[st.line] = f"{key}() is no function that runs at most once, whose one call (outside loops, comprehensions and lambdas) the module's code or such a function makes: each run of the class statement makes a new class (and {why})"
    for key in fns:
        if fns[key] is not n:
            for st in fns[key].kids[2].kids:
                nested_why(st, key, "")
    for key in at:
        d = fns[key]
        body = d.kids[2].kids
        multi = key not in once
        if len([x for x in body if x.kind == "class" or x.kind == "subclass"]) == 0:
            continue
        # (the module's names that the statements before the one that runs the function bind, and no
        # function rebinds: what they are when its class statements run; and builtins it never binds)
        early: dict[str, bool] = {}
        for i in range(at[key]):
            x = n.kids[i]
            if x.kind == "def" or x.kind == "class" or x.kind == "subclass":
                early[x.s] = True
            for a in x.kids if x.kind == "import" else []:
                early[a.s] = True
            for t in x.kids[:-1] if x.kind == "assign" else x.kids[:1] if x.kind == "annassign" and len(x.kids) == 3 else []:
                if t.kind == "name":
                    early[t.s] = True
        for nm in PYBUILTINS:
            if bind_count(n.kids, nm) == 0:
                early[nm] = True
        for nm in rebound:
            early.pop(nm, False)
        flocals = scope_names(d)
        decl: dict[str, bool] = {}
        globals_in(body, decl)
        whys: dict[int, str] = {}
        capsof: dict[int, dict[str, bool]] = {}  # (of a function that may run more than once: capture_rewrite)
        hoisted: dict[str, str] = {}
        excs: dict[str, dict[str, bool]] = {}  # (of a function that may run more than once: multi_raises)
        for j in range(len(body)):
            st = body[j]
            if st.kind != "class" and st.kind != "subclass":
                continue
            c = st.kids[0] if st.kind == "subclass" else st
            caps: dict[str, bool] = {}
            why = local_problem(st, j, body, d, flocals, hoisted, early, caps)
            if why == "" and len(caps) > 0:
                why = capture_problem(st, j, body, d, caps)
                capsof[st.line] = caps
            if why == "" and st.s in decl:
                why = f"{key}() declares {st.s} global"
            if why == "" and multi:
                why = multi_class_problem(st, hoisted, early)
            if why == "" and multi and any(x.kind == "return" or x.kind == "raise" for x in body[:j]):
                why = f"a return or raise of {key}() comes before it, so that nothing may compile it"
            if why != "":
                whys[st.line] = why
                continue
            hoisted[c.s] = key + LOCALS + c.s
            catches: dict[str, bool] = {c.s: True}
            for b in st.kids[1:] if st.kind == "subclass" else []:
                for nm in excs.get(dotted(b), exc_names(dotted(b))):
                    catches[nm] = True
            if len(catches) > 1:
                excs[c.s] = catches
        if multi and len(hoisted) > 0:
            # (what no class of the function may do, whose one class object every run shares: a
            # class's attribute stored after the class statement; a raise of one that leaves the run)
            line = class_stores(d.kids[2], hoisted)
            reasons: list[str] = []
            if line != 0:
                reasons.append(f"its code stores an attribute of a class (line {line % LINES}), which would change the class of every run")
            multi_raises(d.kids[2], excs, [], reasons)
            if len(reasons) > 0:
                for j in range(len(body)):
                    if body[j].line not in whys and (body[j].kind == "class" or body[j].kind == "subclass"):
                        whys[body[j].line] = f"{key}() may run more than once, making a new class each time, and {reasons[0]}"
                hoisted = {}
        hoisted2: dict[str, str] = {}
        keep: list[Node] = []
        for j in range(len(body)):
            st = body[j]
            if st.line in whys:
                LOCALWHY[st.line] = whys[st.line]
            if (st.kind == "class" or st.kind == "subclass") and st.line not in whys and len(hoisted) > 0:
                c = st.kids[0] if st.kind == "subclass" else st
                if st.line in capsof:
                    capture_rewrite(st, j, body, d, capsof[st.line])
                name = key + LOCALS + c.s
                hoisted2[c.s] = name
                local_rename(st, hoisted2)  # (its own name, and its siblings' before it)
                c.s = name
                st.s = name
                before[at[key]] = before.get(at[key], []) + [st]
                if multi:
                    MULTIRUN[name] = key
                elif "." in key:
                    assumed.append(key[key.rfind(".") + 1 :])
                continue
            local_rename(st, hoisted2)
            keep.append(st)
        d.kids[2].kids = keep if len(keep) > 0 else [mk("pass", "", d.line, [])]
    if len(before) > 0:
        out: list[Node] = []
        for i in range(len(n.kids)):
            out += before.get(i, [])
            out.append(n.kids[i])
        out += before.get(len(n.kids), [])
        n.kids = out
    return assumed


# the statements whose blocks a class statement inside a function may be in, by kind, as
# nested_why names them
BLOCKS = {"for": "a for loop", "while": "a while loop", "if": "an if statement", "try": "a try statement", "with": "a with statement", "match": "a match statement", "async": "an async statement"}


def nested_why(n: Node, key: str, where: str) -> None:
    # (local_classes) LOCALWHY of each class statement in code n of function key that is not
    # directly in key's body (where names what holds it: a block's statement or a function in
    # key), where none is given: CPython runs it each time that block or function runs, or never,
    # which no one class of the module serves
    k = n.kind
    if k == "class" or k == "subclass":
        if where != "" and n.line not in LOCALWHY:
            LOCALWHY[n.line] = f"its statement is inside {where}, which may run it more than once or not at all: Pystachy makes a class only of a class statement directly in a function's body"
        return
    if k == "lambda":
        return
    if k == "def":
        where = f"{n.s}(), a function in {key}()"
    elif k in BLOCKS:
        where = f"{BLOCKS[k]} of {key}()"
    for x in n.kids:
        nested_why(x, key, where)


def has_class(body: Node) -> bool:
    # (local_classes) does block body hold a class statement among its statements
    return any(x.kind == "class" or x.kind == "subclass" for x in body.kids)


def top_index(n: Node, key: str) -> int:
    # (local_classes) the module statement of n that defines function key (F, or K.F: class K's)
    name = key[: key.find(".")] if "." in key else key
    for i in range(len(n.kids)):
        st = n.kids[i]
        c = st.kids[0] if st.kind == "subclass" else st
        if (st.kind == "def" and st.s == name) or ((st.kind == "class" or st.kind == "subclass") and c.s == name):
            return i
    return len(n.kids) - 1


def exc_names(name: str) -> dict[str, bool]:
    # (local_classes) the names an except clause catches an object of builtin exception class
    # name by: its own and its bases', BaseException's last; none for another name
    out: dict[str, bool] = {}
    todo = [name] if is_excname(name) and "." not in name else []
    while len(todo) > 0:
        nm = todo.pop()
        out[nm] = True
        for b in EXCBASES.get(nm, "").split(","):
            if b != "" and b not in out:
                todo.append(b)
    return out


def enum_based(st: Node, enums: dict[str, str], kinds: dict[str, bool]) -> bool:
    # (nested_classes) does class statement st derive from one of enum's classes, as the module
    # imports them (enum_names), or from an enum class of the module before it
    for b in st.kids[1:] if st.kind == "subclass" else []:
        d = dotted(b)
        if d in kinds or enums.get(d, "") in ENUM_BASES or enums.get(d, "") == "ReprEnum":
            return True
    return False


def hoist_nested(st: Node, out: list[Node], enums: dict[str, str], kinds: dict[str, bool]) -> None:
    # (nested_classes) statement st to out, after the classes its body nests, if it is a class
    # statement: each with its qualified name, and their own nested classes before them
    if st.kind != "class" and st.kind != "subclass":
        out.append(st)
        return
    c = st.kids[0] if st.kind == "subclass" else st
    if enum_based(st, enums, kinds):
        kinds[c.s] = True
        out.append(st)
        return
    body = c.kids[0].kids
    if len([b for b in body if b.kind == "class" or b.kind == "subclass"]) == 0 or len([b for b in st.kids[1:] if b.kind == "typeparams"]) > 0:
        out.append(st)  # (but a generic class of PEP 695, whose type parameters its nested classes see, stays an error)
        return
    seen: dict[str, str] = {}  # (the nested classes so far: their names in the body, and the module's)
    scope: dict[str, bool] = {}  # (the names the body's other statements bind so far)
    kept: list[Node] = []
    ran = len([x for x in c.kids[1:] + st.kids[1:] if runs_code(x)]) > 0  # (decorators and bases, which run first)
    # (a dataclass or a NamedTuple, whose class attributes are fields unless annotated otherwise,
    # binds no class attribute to them either)
    record = len([x for x in c.kids[1:] if x.kind == "deco" and x.s in ["dataclass", "dataclasses.dataclass"]]) > 0
    record = record or len([x for x in st.kids[1:] if dotted(x) in ["NamedTuple", "typing.NamedTuple"]]) > 0
    for b in body:
        if (b.kind == "class" or b.kind == "subclass") and ran:
            fail(f"class {c.s}.{b.s} is not supported after a call in the decorators, bases or body of class {c.s}: Pystachy makes a nested class before the class around it, and CPython runs those first", b.line)
        if b.kind == "class" or b.kind == "subclass":
            nested_header(b, c.s, scope)
        ran = ran or (b.kind != "class" and b.kind != "subclass" and stmt_runs_code(b))
        nested_reads(b, seen)
        bound: list[str] = []
        for t in b.kids[:-1] if b.kind == "assign" else b.kids[:1] if b.kind == "annassign" or b.kind == "augassign" else []:
            names_in(t, bound)
        if b.kind == "def":
            bound.append(b.s)
        for x in bound:
            seen.pop(x, "")  # (the class scope binds the name to something else from then on)
            scope[x] = True
        if b.kind != "class" and b.kind != "subclass":
            kept.append(b)
            continue
        bc = b.kids[0] if b.kind == "subclass" else b
        own = bc.s  # (its binding, _C__N of a private name __N, which names its class attribute)
        bc.s = c.s + "." + (bc.pyname if bc.pyname != "" else own)  # (its __qualname__, C.__N)
        b.s = bc.s
        nested_self(bc, own, bc.s)
        enum = enum_based(b, enums, kinds)
        hoist_nested(b, out, enums, kinds)
        seen[own] = bc.s
        if not enum and not record:
            kept.append(mk("assign", "", b.line, [mk("name", own, b.line, []), mk("name", bc.s, b.line, [])]))
        elif st.line in NESTED:
            NESTED[st.line].append(own)  # (hasattr() of an object of C finds it: Gen.has)
        else:
            NESTED[st.line] = [own]
    c.kids[0].kids = kept if len(kept) > 0 else [mk("pass", "", st.line, [])]
    out.append(st)


def nested_header(b: Node, c: str, scope: dict[str, bool]) -> None:
    # (hoist_nested) nested class statement b of class c's body: an error if its decorators or
    # bases read a name that the body binds before it (scope), as CPython's class scope reads
    # it there, where Pystachy, which makes the class before c, would read the module's
    bc = b.kids[0] if b.kind == "subclass" else b
    for x in bc.kids[1:] + (b.kids[1:] if b.kind == "subclass" else []):
        r = x.s[: x.s.find(".")] if x.kind == "deco" and "." in x.s else x.s if x.kind == "deco" else ""
        r = r if r in scope else scope_read(x, scope)
        if r != "":
            fail(f"class {c}.{bc.s} is not supported: its decorators or bases read {r}, which the body of class {c} binds before it, and Pystachy makes a nested class before the class around it", b.line)


def scope_read(e: Node, scope: dict[str, bool]) -> str:
    # (nested_header) the first name of scope that expression e reads, or ""
    if e.kind == "name" and e.s in scope:
        return e.s
    for k in e.kids:
        r = scope_read(k, scope)
        if r != "":
            return r
    return ""


# the calls a class statement or body may make before a nested class (hoist_nested), which run none
# of the program's code: dataclasses' and the builtins' descriptors
QUIET_CALLS = ["field", "dataclasses.field", "dataclass", "dataclasses.dataclass", "property", "staticmethod", "classmethod"]


def runs_code(e: Node) -> bool:
    # (hoist_nested) may evaluating expression e run the program's code: a call (but QUIET_CALLS)
    # or a comprehension; not a lambda's body
    if e.kind == "call" and dotted(e.kids[0]) not in QUIET_CALLS:
        return True
    if e.kind == "listcomp" or e.kind == "asynccomp" or e.kind == "setcomp" or e.kind == "dictcomp" or e.kind == "yield" or e.kind == "await":
        return True
    if e.kind == "lambda" or e.kind == "def" or e.kind == "class" or e.kind == "subclass":
        return False
    return len([k for k in e.kids if runs_code(k)]) > 0


def stmt_runs_code(b: Node) -> bool:
    # (hoist_nested) may statement b of a class body run the program's code as CPython runs the
    # body: an expression of it that does (runs_code), a def's decorators, defaults and
    # annotations, or a statement other than these, a pass and a docstring
    if b.kind == "def":
        return len([x for x in b.kids[3:] + [b.kids[1]] + b.kids[0].kids if runs_code(x)]) > 0
    if b.kind == "pass":
        return False
    if b.kind == "assign" or b.kind == "annassign" or b.kind == "augassign" or b.kind == "expr":
        return runs_code(b)
    return True


def nested_reads(b: Node, seen: dict[str, str]) -> None:
    # (nested_classes) the reads of nested classes' names (seen: as the module names them) in
    # statement b of a class body that run in its class scope: a def's decorators, defaults and
    # annotations (also a string one that is the name), a class statement's bases and
    # decorators, the values and annotations of the body's other statements; not the bodies of
    # defs, classes, lambdas and comprehensions, which CPython's class scope does not reach
    if len(seen) == 0:
        return
    if b.kind == "def":
        for p in b.kids[0].kids:
            nested_ann(p.kids[0] if len(p.kids) > 0 else mk("noann", "", b.line, []), seen)
            for x in p.kids[1:]:
                nested_names(x, seen)
        nested_ann(b.kids[1], seen)
        for x in b.kids[3:]:
            nested_names(x, seen)
    elif b.kind == "class" or b.kind == "subclass":
        c = b.kids[0] if b.kind == "subclass" else b
        for x in c.kids[1:] + (b.kids[1:] if b.kind == "subclass" else []):
            nested_names(x, seen)
    elif b.kind == "annassign":
        nested_ann(b.kids[1], seen)
        for x in b.kids[2:]:
            nested_names(x, seen)
    elif b.kind == "assign" or b.kind == "augassign" or b.kind == "expr":
        nested_names(b.kids[-1], seen)


def nested_ann(a: Node, seen: dict[str, str]) -> None:
    # (nested_reads) annotation a: its names, and a string that is one (a forward reference)
    if a.kind == "str" and a.s.strip() in seen:
        a.s = seen[a.s.strip()]
    elif a.kind == "index" or a.kind == "tuple" or (a.kind == "binop" and a.s == "|"):
        for k in a.kids:
            nested_ann(k, seen)
    else:
        nested_names(a, seen)


def nested_names(e: Node, seen: dict[str, str]) -> None:
    # (nested_reads) the names of nested classes that expression e reads, as the module names them:
    # in a lambda's defaults and a comprehension's first iterable, which CPython evaluates in the
    # class scope, but not in their bodies, which it does not reach
    if e.kind == "name" and e.s in seen:
        e.s = seen[e.s]
        return
    if e.kind == "deco" and e.s.split(".")[0] in seen:
        fail(f"decorator @{e.s} is not supported: it reads class {seen[e.s.split('.')[0]]}, which the class body around it nests", e.line)
    if e.kind == "lambda":
        for p in e.kids[0].kids:
            for x in p.kids[1:]:
                nested_names(x, seen)
        return
    if e.kind == "listcomp" or e.kind == "asynccomp":
        nested_names(e.kids[2], seen)
        return
    if e.kind == "setcomp" or e.kind == "dictcomp":
        nested_names(e.kids[0], seen)
        return
    for k in e.kids:
        nested_names(k, seen)


def nested_self(c: Node, own: str, full: str) -> None:
    # (nested_classes) the string annotations of class c's body and its defs' signatures that are
    # its own name (own), a forward reference to the nested class it is: as the module names it
    seen = {own: full}
    for b in c.kids[0].kids:
        if b.kind == "def":
            for p in b.kids[0].kids:
                if len(p.kids) > 0 and p.kids[0].kind == "str":
                    nested_ann(p.kids[0], seen)
            if b.kids[1].kind == "str" or b.kids[1].kind == "index" or b.kids[1].kind == "binop":
                nested_quoted(b.kids[1], seen)
        elif b.kind == "annassign":
            nested_quoted(b.kids[1], seen)


def nested_quoted(a: Node, seen: dict[str, str]) -> None:
    # (nested_self) the strings of annotation a that are names in seen
    if a.kind == "str" and a.s.strip() in seen:
        a.s = seen[a.s.strip()]
    for k in a.kids:
        nested_quoted(k, seen)


def enum_names(body: Node) -> dict[str, str]:
    # the names module body binds lib/enum.py's names as (from enum import Enum, or as another
    # name; import enum, or as e: enum.Enum), each to its name in enum
    out: dict[str, str] = {}
    for st in body.kids:
        for a in st.kids if st.kind == "import" else []:
            if a.kind == "alias" and len(a.kids) == 2 and st.s == "from" and a.kids[0].s.startswith("enum.") and a.kids[0].s[5:] in ENUM_NAMES:
                out[a.s] = a.kids[0].s[5:]
            elif a.kind == "alias" and len(a.kids) == 2 and a.kids[0].s == "enum" and st.s != "from":
                for k in ENUM_NAMES:
                    out[a.s + "." + k] = k
    return out


def abc_names(body: Node) -> dict[str, str]:
    # the names module body binds the classes of collections.abc as (specs.ABC_BASES), each to its
    # name there: from collections.abc import Mapping, or as another name (also from typing, whose
    # AbstractSet is Set); import collections.abc, or import collections (collections.abc.Mapping),
    # import collections.abc as c (c.Mapping), import typing (typing.Mapping)
    out: dict[str, str] = {}
    for st in body.kids:
        for a in st.kids if st.kind == "import" else []:
            if a.kind != "alias" or len(a.kids) != 2:
                continue
            full = a.kids[0].s
            if st.s == "from":
                mod = full[: full.rfind(".")] if "." in full else ""
                nm = full[full.rfind(".") + 1 :]
                k = ABC_TYPING.get(nm, "") if mod == "typing" else nm if (mod == "collections.abc" or mod == "_collections_abc") and nm in ABC_BASES else ""
                if k != "":
                    out[a.s] = k
                continue
            prefix = a.s if full == "collections.abc" or full == "_collections_abc" or full == "typing" else a.s + ".abc" if full == "collections" else ""
            if prefix != "" and full == "typing":
                for nm in ABC_TYPING:
                    out[prefix + "." + nm] = ABC_TYPING[nm]
            elif prefix != "":
                for nm in ABC_BASES:
                    out[prefix + "." + nm] = nm
    return out


def abc_imports(body: list[Node], root: str) -> int:
    # how many top-level imports in body bind name root to a module whose ABCs abc_names reads (a
    # name that only they bind names them: import collections and import collections.abc bind the
    # one package), or to a name of collections.abc or typing, which it binds once
    n = 0
    for st in body:
        for a in st.kids if st.kind == "import" else []:
            if a.kind == "alias" and len(a.kids) == 2 and a.s == root:
                full = a.kids[0].s
                mod = full[: full.rfind(".")] if st.s == "from" and "." in full else full
                n += 1 if mod == "collections" or mod == "collections.abc" or mod == "_collections_abc" or mod == "typing" else 0
    return n


def abc_inert(e: Node, bound: dict[str, bool], rebound: dict[str, bool]) -> bool:
    # (abc_classes) can a base's subscript e be left out where the class statement runs, as reading
    # it can neither raise nor run the program's code: names that the module's statements before
    # bind (not deleted or bound by a function), builtins, strings (forward references), None and
    # ..., attributes of typing or collections.abc, and subscripts, tuples and | of those; not a
    # call, nor another module's attribute, which a circular import may not have bound yet
    k = e.kind
    if k == "name":
        return (e.s in bound or e.s in PYBUILTINS) and e.s not in rebound
    if k == "str" or k == "None" or k == "Ellipsis":
        return True
    if k == "attr":
        d = dotted(e)
        return d.startswith("typing.") or d.startswith("collections.abc.")
    if k == "index" or k == "tuple" or (k == "binop" and e.s == "|"):
        for x in e.kids:
            if not abc_inert(x, bound, rebound):
                return False
        return True
    return False


def abc_classes(n: Node, names: dict[str, str]) -> None:
    # each class statement of module body n whose one base names a class of collections.abc (names:
    # abc_names), subscripted or not (Mapping[str, int]): it derives from lib's class of that name
    # (specs.CABCS), whose methods it inherits as CPython's subclasses do; a from-import that binds
    # the compiler's name _pys_abc_NAME to it comes before the first such class. The subscript's
    # types are no class's: the methods' own annotations type them, as CPython ignores them. A
    # name that the module rebinds, or deletes, keeps the base it names (an error)
    if len(names) == 0:
        return
    rebound: dict[str, bool] = {}
    globals_deep(n.kids, rebound)
    deleted(n.kids, rebound)
    # (the module's type variables: a subscript that names one makes a generic class, which keeps
    # its base, an error)
    tvars: list[str] = []
    for st in n.kids:
        if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[1].kind == "call":
            f = dotted(st.kids[1].kids[0])
            if f.endswith("TypeVar") or f.endswith("ParamSpec") or f.endswith("TypeVarTuple"):
                tvars.append(st.kids[0].s)
    used: list[str] = []
    out: list[Node] = []
    at = -1
    bound: dict[str, bool] = {}  # (the names the module's statements before bind: a subscript may read them)
    for st in n.kids:
        bases = [i for i in range(1, len(st.kids)) if st.kind == "subclass" and st.kids[i].kind != "kw" and st.kids[i].kind != "typeparams"]
        if len(bases) == 1 and len(bases) == len(st.kids) - 1:
            b = st.kids[bases[0]]
            d = dotted(b.kids[0] if b.kind == "index" and len(b.kids) == 2 else b)
            root = d.split(".")[0]
            k = names.get(d, "")
            generic = b.kind == "index" and len(b.kids) == 2 and (mentions(b.kids[1], tvars) or not abc_inert(b.kids[1], bound, rebound))
            if k != "" and not generic and root not in rebound and bind_count(n.kids, root) == 2 * abc_imports(n.kids, root):
                st.kids[bases[0]] = mk("name", "_pys_abc_" + k, b.line, [])
                if k not in used:
                    used.append(k)
                if at < 0:
                    at = len(out)
        out.append(st)
        for x in st.kids if st.kind == "import" else []:
            bound[x.s] = True
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            bound[st.s] = True
        for t in st.kids[:-1] if st.kind == "assign" else []:
            if t.kind == "name":
                bound[t.s] = True
    if len(used) > 0:
        imp = Parser(Lexer(f"from {CABCS} import " + ", ".join([f"{k} as _pys_abc_{k}" for k in used]) + "\n", out[at].line).file()).module().kids[0]
        n.kids = out[:at] + [imp] + out[at:]


def dotted(n: Node) -> str:
    # the dotted name expression n is (enum.Enum), or "" (each attribute's base once: a chain of
    # n attributes takes n calls, not 2 ** n)
    if n.kind == "name":
        return n.s
    base = dotted(n.kids[0]) if n.kind == "attr" and len(n.kids) == 1 else ""
    return base + "." + n.s if base != "" else ""


def enum_literal(e: Node) -> list[str]:
    # an enum member's value e, a literal: [its type, a text that equal values share], or [] for
    # another expression
    neg = e.kind == "unary" and e.s == "-" and len(e.kids) == 1 and e.kids[0].kind == "int"
    if e.kind == "int" or neg:
        d = e.kids[0].s if neg else e.s  # (decimal, as the lexer gives it)
        if not int_fits(("-" if neg else "") + d) or (len(d) > 1 and d.startswith("0")):
            return []  # (past 64 bits, or a literal that a module whose ints promote keeps: Parser)
        return ["int", str(-int(d) if neg else int(d))]
    if e.kind == "float":
        return ["float", repr(float(e.s.replace("_", "")))]
    if e.kind == "str":
        return ["str", repr(e.s), e.s]
    if e.kind == "bytes":
        return ["bytes", repr(e.s)]
    if e.kind == "True" or e.kind == "False":
        return ["bool", e.kind]
    if e.kind == "None":
        return ["None", "None"]
    if e.kind == "tuple" and len(e.kids) > 0:
        ts: list[str] = []
        ks: list[str] = []
        for k in e.kids:
            r = enum_literal(k)
            if len(r) == 0:
                return []
            ts.append(r[0])
            ks.append(r[1])
        return ["tuple[" + ", ".join(ts) + "]", "(" + ", ".join(ks) + ")"]
    return []


def enum_item_types(t: str) -> list[str]:
    # the types of the arguments CPython passes an enum class's __init__ for a member whose value
    # has type t (enum_literal's): a tuple's items, else the value itself
    if not t.startswith("tuple["):
        return [t]
    out: list[str] = []
    depth = 0
    w = ""
    for ch in t[6:-1] + ",":
        if ch == "," and depth == 0:
            out.append(w.strip())
            w = ""
        else:
            depth += 1 if ch == "[" else -1 if ch == "]" else 0
            w += ch
    return out


def enum_int_op(op: str, a: int, b: int) -> list[str]:
    # a op b of two ints of the 64-bit range, as an enum_literal's [type, text]: [] where CPython's
    # result is no int of that range (or op is none of these), which the compiler does not compute
    big = 9223372036854775807
    low = -big - 1
    if op == "+":
        return [] if (b > 0 and a > big - b) or (b < 0 and a < low - b) else ["int", str(a + b)]
    if op == "-":
        return [] if (b < 0 and a > big + b) or (b > 0 and a < low + b) else ["int", str(a - b)]
    if op == "*":
        if a == 0 or b == 0:
            return ["int", "0"]
        if a == low or b == low:
            return ["int", str(a * b)] if a == 1 or b == 1 else []
        return [] if (a if a > 0 else -a) > big // (b if b > 0 else -b) else ["int", str(a * b)]
    if op == "//" or op == "%":
        if b == 0 or (a == low and b == -1):
            return []
        return ["int", str(a // b if op == "//" else a % b)]
    if op == "**":
        if b < 0 or (b > 64 and a != 0 and a != 1 and a != -1):
            return []  # (a float in CPython, or past 64 bits)
        r = ["int", "1"]
        for _ in range(b if b <= 64 else b % 2 + 2):
            r = enum_int_op("*", int(r[1]), a)
            if len(r) == 0:
                return []
        return r
    if op == "<<":
        if b < 0 or (b >= 64 and a != 0):
            return []
        if a == 0:
            return ["int", "0"]
        w = a
        for _ in range(b):
            if w > big // 2 or w < low // 2:
                return []
            w = w * 2
        return ["int", str(w)]
    if op == ">>":
        if b < 0:
            return []
        return ["int", str(a >> b if b < 64 else (0 if a >= 0 else -1))]
    if op == "|" or op == "&" or op == "^":
        return ["int", str(a | b if op == "|" else a & b if op == "&" else a ^ b)]
    return []


def enum_fold(e: Node, env: dict[str, list[str]]) -> list[str]:
    # an enum member's value e as the class body computes it, from literals (enum_literal), the
    # members before it and the module's constants (env: their values, ints and strs), with int's
    # operators and str's + and *: [its type, its text, a str's value], or []
    lit = enum_literal(e)
    if len(lit) > 0 or e.kind == "int":
        return lit
    if e.kind == "name":
        return env.get(e.s, [])
    if e.kind == "unary" and len(e.kids) == 1 and (e.s == "-" or e.s == "+" or e.s == "~"):
        a = enum_fold(e.kids[0], env)
        if len(a) == 0 or a[0] != "int":
            return []
        return a if e.s == "+" else ["int", str(~int(a[1]))] if e.s == "~" else enum_int_op("-", 0, int(a[1]))
    if e.kind != "binop" or len(e.kids) != 2:
        return []
    a = enum_fold(e.kids[0], env)
    b = enum_fold(e.kids[1], env)
    if len(a) == 0 or len(b) == 0:
        return []
    if a[0] == "int" and b[0] == "int":
        return enum_int_op(e.s, int(a[1]), int(b[1]))
    if e.s == "+" and a[0] == "str" and b[0] == "str" and len(a[2]) + len(b[2]) <= 4096:
        return ["str", repr(a[2] + b[2]), a[2] + b[2]]
    if e.s == "*" and ((a[0] == "str" and b[0] == "int") or (a[0] == "int" and b[0] == "str")):
        s = a[2] if a[0] == "str" else b[2]
        k = int(b[1] if a[0] == "str" else a[1])
        if len(s) * (k if k > 0 else 0) <= 4096:
            return ["str", repr(s * k), s * k]
    return []


def enum_node(v: list[str], line: int) -> Node:
    # the literal of enum_fold's int or str v, as a member's value
    if v[0] == "str":
        return mk("str", v[2], line, [])
    x = int(v[1])
    if x >= 0:
        return mk("int", v[1], line, [])
    if x == -9223372036854775807 - 1:
        return mk("binop", "-", line, [mk("unary", "-", line, [mk("int", "9223372036854775807", line, [])]), mk("int", "1", line, [])])
    return mk("unary", "-", line, [mk("int", str(-x), line, [])])


def enum_simple(c: Node, names: dict[str, str], kinds: dict[str, str]) -> Node:
    # (enum) class statement c, whose first decorator is @_simple_enum(etype): the statement of
    # the enum class deriving from etype that CPython's _simple_enum makes of the class's body,
    # whose members are the body's names as an enum class statement's are (with its boundary=)
    dn = c.kids[1]
    args = dn.kids[0].kids[1:] if len(dn.kids) == 1 and dn.kids[0].kind == "call" else []
    pos = [a for a in args if a.kind != "kw"]
    kws = [a for a in args if a.kind == "kw"]
    if len(pos) != 1 or pos[0].kind == "starred" or pos[0].kind == "dstar" or len([a for a in kws if a.s != "boundary"]) > 0:
        fail("@_simple_enum of a class is supported with the class of enum it makes, as @_simple_enum(IntEnum), and boundary= (no use_args=)", dn.line)
    d = dotted(pos[0])
    if names.get(d, "") not in ENUM_BASES and d not in kinds:
        fail("@_simple_enum of a class is supported with Enum, IntEnum, StrEnum, Flag, IntFlag or an enum class of its module without members", dn.line)
    c.kids = [c.kids[0]] + c.kids[2:]
    return mk("subclass", c.s, c.line, [c, pos[0]] + kws)


def enum_ref(e: Node, names: dict[str, str], cls: str, members: list[str]) -> str:
    # (enum) the name of the member of lib/enum.py's class cls (FlagBoundary, EnumCheck), one of
    # members, that expression e is, as the module's imports name it (STRICT, enum.KEEP,
    # FlagBoundary.CONFORM), or ""
    d = dotted(e)
    k = names.get(d, "")
    if k in members:
        return k
    if "." in d and names.get(d[: d.rfind(".")], "") == cls and d[d.rfind(".") + 1 :] in members:
        return d[d.rfind(".") + 1 :]
    return ""


def enum_called(n: Node, name: str) -> Node | None:
    # (enum) the first call in tree n of the function that dotted name name names, or None
    if n.kind == "call" and len(n.kids) > 0 and dotted(n.kids[0]) == name:
        return n
    for k in n.kids:
        c = enum_called(k, name)
        if c is not None:
            return c
    return None


def enum_bits(x: int) -> list[int]:
    # (enum) the bits of x >= 0, from the least (CPython's _iter_bits_lsb)
    out: list[int] = []
    while x != 0:
        b = x & -x
        out.append(b)
        x = x ^ b
    return out


def enum_int(text: str, vtype: str) -> int:
    # (enum) the int that an enum member's value of type vtype (int or bool), of text text, is
    return (1 if text == "True" else 0) if vtype == "bool" else int(text)


def enum_type_name(vtype: str) -> str:
    # (enum) the name of the type of an enum member's value of type vtype (enum_literal's)
    return "tuple" if vtype.startswith("tuple[") else "NoneType" if vtype == "None" else vtype


def enum_verify(cname: str, flag: bool, checks: list[str], mnames: list[str], canon: dict[str, str], texts: dict[str, str], vtype: str, line: int) -> None:
    # (enum) the checks that @unique ("unique") and @verify(...) (their EnumCheck members' names)
    # make of enum class cname, in the order they run, of its members' names mnames (aliases
    # included), each one's canonical member canon and its value's text texts (of type vtype):
    # CPython's ValueError, or TypeError, where the class statement runs, reported as an error
    shown = f"<{'flag' if flag else 'enum'} {cname[cname.rfind('.') + 1 :]!r}>"  # (a nested class's __name__: C.N's N)
    aliases = [m for m in mnames if canon[m] != m]
    # (the members that iterating over the class gives, a flag's single-bit canonical ones: CPython's
    # _member_names_, which the other names are aliases of for NAMED_FLAGS)
    named = [m for m in mnames if canon[m] == m and (not flag or (int(texts[m]) > 0 and int(texts[m]) & (int(texts[m]) - 1) == 0))]
    numeric = vtype == "int" or vtype == "bool"
    distinct: dict[str, bool] = {}  # (the values' texts)
    for m in named:
        distinct[texts[m]] = True
    for check in checks:
        if (check == "unique" or check == "UNIQUE") and len(aliases) > 0:
            what = "duplicate values found" if check == "unique" else "aliases found"
            fail(f"{what} in {shown}: " + ", ".join([f"{m} -> {canon[m]}" for m in aliases]), line)
        if check == "CONTINUOUS" and len(distinct) >= 2:
            if not numeric:
                why = "'float' object cannot be interpreted as an integer" if vtype == "float" else "can't concat int to bytes" if vtype == "bytes" else f'can only concatenate {enum_type_name(vtype)} (not "int") to {enum_type_name(vtype)}'
                fail(f"@verify(CONTINUOUS) of enum class {cname}: {why} (CPython's TypeError)", line)
            values = [enum_int(texts[m], vtype) for m in named]
            low = min(values)
            high = max(values)
            missing: list[int] = []
            if flag:
                for i in range(low.bit_length(), high.bit_length() - 1):
                    if (1 << i) not in values:
                        missing.append(1 << i)
            else:
                i = low + 1
                text = 0
                while i < high and text <= 256:
                    # (the message shows 256 characters: CPython's DOS limit)
                    if i not in values:
                        missing.append(i)
                        text += len(str(i)) + 2
                    i += 1
            if len(missing) > 0:
                fail(("invalid %s %r: missing values %s" % ("flag" if flag else "enum", cname, ", ".join([str(mv) for mv in missing])))[:256], line)
        if check == "NAMED_FLAGS":
            values = [enum_int(texts[m], vtype) for m in named] if numeric else []
            missing_names: list[str] = []
            missing_value = 0
            for m in mnames:
                if m in named:
                    continue
                if not numeric and vtype != "float":
                    fail(f"@verify(NAMED_FLAGS) of enum class {cname}: '<' not supported between instances of '{enum_type_name(vtype)}' and 'int' (CPython's TypeError)", line)
                if not numeric:
                    fv = float(texts[m])
                    if fv < 0 or fv == 0:
                        continue  # (negative numbers are not checked, and 0.0 has no bits)
                    fail(f"@verify(NAMED_FLAGS) of enum class {cname}: bad operand type for unary ~: 'float' (CPython's TypeError)", line)
                x = enum_int(texts[m], vtype)
                missed = [b for b in enum_bits(x) if b not in values] if x >= 0 else []
                if len(missed) > 0:
                    missing_names.append(m)
                    for b in missed:
                        missing_value = missing_value | b
            if len(missing_names) > 0:
                alias = f"alias {missing_names[0]} is missing" if len(missing_names) == 1 else f"aliases {', '.join(missing_names[:-1])} and {missing_names[-1]} are missing"
                value = f"value 0x{missing_value:x}" if missing_value & (missing_value - 1) == 0 else f"combined values of 0x{missing_value:x}"
                fail(f"invalid Flag {cname!r}: {alias} {value} [use enum.show_flag_values(value) for details]", line)


def enum_count(n: Node, cls: str) -> bool:
    # (enum) in tree n of an enum class's __new__, each len(cls.__members__), the number of names
    # the class has so far, made the name __pys_count; whether there was one
    found = False
    for i in range(len(n.kids)):
        k = n.kids[i]
        if k.kind == "call" and len(k.kids) == 2 and k.kids[0].kind == "name" and k.kids[0].s == "len" and k.kids[1].kind == "attr" and k.kids[1].s == "__members__" and len(k.kids[1].kids) == 1 and k.kids[1].kids[0].kind == "name" and k.kids[1].kids[0].s == cls:
            n.kids[i] = mk("name", "__pys_count", k.line, [])
            found = True
        elif enum_count(k, cls):
            found = True
    return found


def enum_new(d: Node, cname: str, kind: str) -> list[Node]:
    # (enum) d, the __new__ of enum class cname (of kind), in the form CPython's documentation
    # gives one: it makes the member with its data type's __new__ (object's; int's in an IntEnum,
    # str's in a StrEnum), may assign its _value_ and attributes, and returns it:
    #     def __new__(cls, code, label=""):
    #         obj = int.__new__(cls, code)
    #         obj._value_ = code
    #         obj.label = label
    #         return obj
    # [the statement that makes the member, the one that assigns its _value_ (else the former)];
    # another form is an error. EnumType calls it for each member with the items of the member's
    # value; here the compiler computes each member's _value_ from it (enum_new_value) and the
    # rest of its body initializes the member (enum_new_init)
    why = ""
    ps = d.kids[0].kids
    body = d.kids[2].kids
    if len(ps) == 0 or len([q for q in ps if q.kind != "param"]) > 0 or d.kids[0].s != "0,-1":
        why = "its parameters are the class and the items of a member's value, by position"
    made: list[Node] = []
    value: list[Node] = []
    cls = ps[0].s if len(ps) > 0 else ""
    want = "int" if kind == "IntEnum" else "str" if kind == "StrEnum" else "object"
    for s in body if why == "" else []:
        e = s.kids[1] if s.kind == "assign" and len(s.kids) == 2 else None
        if e is not None and s.kids[0].kind == "name" and e.kind == "call" and e.kids[0].kind == "attr" and e.kids[0].s == "__new__" and e.kids[0].kids[0].kind == "name":
            t = e.kids[0].kids[0].s
            if t != want or len(e.kids) != (2 if want == "object" else 3) or e.kids[1].kind != "name" or e.kids[1].s != cls or e.kids[-1].kind == "kw" or e.kids[-1].kind == "starred":
                why = f"it makes the member with {want}.__new__({cls}{'' if want == 'object' else ', value'}), as {'an Enum' if want == 'object' else 'an IntEnum' if want == 'int' else 'a StrEnum'} does"
            made.append(s)
        elif e is not None and s.kids[0].kind == "attr" and s.kids[0].s == "_value_" and s.kids[0].kids[0].kind == "name" and len(made) == 1 and s.kids[0].kids[0].s == made[0].kids[0].s:
            value.append(s)
    if why == "" and (len(made) != 1 or len(value) > 1):
        why = f"it makes the member once, with {want}.__new__(), and assigns its _value_ at most once"
    if why == "" and len(value) == 0 and want != "object":
        why = "it assigns the member's _value_ (member._value_ = value)"
    if why == "":
        obj = made[0].kids[0].s
        last = body[-1]
        returns = 0
        binds = 0
        for s in body:
            returns += 1 if has_kind(s, "return") else 0
            binds += 1 if (s.kind == "assign" or s.kind == "annassign" or s.kind == "augassign") and s.kids[0].kind == "name" and s.kids[0].s == obj else 0
        if last.kind != "return" or len(last.kids) != 1 or last.kids[0].kind != "name" or last.kids[0].s != obj or returns != 1 or binds != 1 or obj in [q.s for q in ps]:
            why = "it returns the member it made, in its last statement"
    if why == "":
        rest = [s for s in body if s is not made[0]]
        if mentions(mk("block", "", d.line, rest), [cls]) or len(made[0].kids[1].kids) > 2 and mentions(made[0].kids[1].kids[2], [cls]):
            why = f"it reads its class only to make the member and as len({cls}.__members__)"
    if why != "":
        fail(f"enum class {cname}'s __new__() is not supported: {why}", d.line)
    return [made[0], value[0] if len(value) > 0 else made[0]]


def enum_new_value(d: Node, parts: list[Node], cname: str, member: str, items: list[Node], env: dict[str, list[str]], consts: dict[str, list[str]], count: int, line: int) -> list[Node]:
    # (enum) the _value_ that __new__ d of enum class cname (parts: enum_new's) gives member, whose
    # value's items are items, the count-th name of the class: [its literal], as the body computes
    # it from its parameters (the items, or their defaults), len(cls.__members__) and the names
    # it assigns before, with int's and str's operators (enum_fold); [] where it assigns none (the
    # member's value is its _value_). An IntEnum's or a StrEnum's is the int or str it is made of
    ps = d.kids[0].kids
    if len(items) > len(ps) - 1:
        fail(f"{cname}.__new__() takes {len(ps)} positional argument{'s' if len(ps) != 1 else ''} but {len(items) + 1} were given (enum member {cname}.{member})", line)
    env2: dict[str, list[str]] = {}
    nodes: dict[str, Node] = {}
    for k in consts:
        # (the names the function's body reads are the module's constants: a class body's
        # names, the members before, are no names of a function in it)
        env2[k] = consts[k]
    env2["__pys_count"] = ["int", str(count)]
    for i in range(1, len(ps)):
        x = items[i - 1] if i - 1 < len(items) else ps[i].kids[1]
        if x.kind == "noann":
            fail(f"{cname}.__new__() missing a required positional argument: '{ps[i].s}' (enum member {cname}.{member})", line)
        lit = enum_fold(x, env if i - 1 < len(items) else {})
        if len(lit) > 0:
            env2[ps[i].s] = lit
            nodes[ps[i].s] = x
        elif ps[i].s in env2:
            del env2[ps[i].s]
    made = parts[0]
    assigned = parts[1]
    if assigned is made and len(made.kids[1].kids) == 2:
        return []
    for s in d.kids[2].kids:
        if s is assigned:
            break
        if s.kind == "assign" and len(s.kids) == 2 and s.kids[0].kind == "name" and s is not made:
            lit = enum_fold(s.kids[1], env2)
            if s.kids[0].s in nodes:
                del nodes[s.kids[0].s]
            if len(lit) > 0:
                env2[s.kids[0].s] = lit
            elif s.kids[0].s in env2:
                del env2[s.kids[0].s]
        elif s is not made:
            # (another statement, such as value += 1: a name it binds holds no value the
            # compiler computes, so a _value_ that reads it is not supported)
            rebound: dict[str, bool] = {}
            local_names([s], rebound)
            for name in rebound:
                if name in nodes:
                    del nodes[name]
                if name in env2:
                    del env2[name]
    e = assigned.kids[1]
    lit = enum_fold(e, env2)
    if len(lit) == 0:
        fail(f"enum member {cname}.{member} is not supported: the compiler computes the _value_ that __new__() gives a member from the items of its value, len(cls.__members__) and literals, with int's and str's operators", line)
    if len(made.kids[1].kids) == 3:
        of = enum_fold(made.kids[1].kids[2], env2)
        if len(of) == 0 or of[0] != lit[0] or of[1] != lit[1]:
            fail(f"enum member {cname}.{member} is not supported: __new__() makes it of another value than its _value_", line)
    if e.kind == "name" and e.s in nodes:
        return [clone(nodes[e.s])]
    if lit[0] != "int" and lit[0] != "str":
        fail(f"enum member {cname}.{member} is not supported: the _value_ that __new__() computes is an int or a str, or an item of the member's value", line)
    return [enum_node(lit, line)]


def enum_new_init(d: Node, parts: list[Node], counted: bool) -> None:
    # (enum) __new__ d of an enum class (parts: enum_new's) made the class's __init__: what its
    # body does besides making the member and assigning its _value_, which the compiler does
    # (the member is its first parameter, and the number of names before it the second where
    # the body asks for it)
    obj = parts[0].kids[0].s
    d.s = "__init__"
    first = d.kids[0].kids[0]
    first.s = obj
    ps = [first]
    if counted:
        ps.append(Parser(Lexer("def _(__pys_count: int): pass\n", d.line).file()).module().kids[0].kids[0].kids[0])
    d.kids[0].kids = ps + d.kids[0].kids[1:]
    if d.kids[1].kind != "noann":
        # (-> "C", the member __new__ returns, is no return type of the __init__, which returns
        # None: the annotation is left unannotated, kept as the kid that Loader.deftime reads, as
        # CPython evaluates it when the def statement runs)
        d.kids[1] = mk("noann", "", d.line, [d.kids[1]])
    body = [s for s in d.kids[2].kids[:-1] if s is not parts[0] and s is not parts[1]]
    d.kids[2].kids = body if len(body) > 0 else [mk("pass", "", d.line, [])]


def enum_src(e: Node) -> str:
    # (enum) the source text of literal e (a number, str, True, False, None or a tuple of them),
    # as a class statement made of it writes it, or ""
    if e.kind == "int" or e.kind == "float":
        return e.s
    if e.kind == "unary" and e.s == "-" and len(e.kids) == 1 and (e.kids[0].kind == "int" or e.kids[0].kind == "float"):
        return "-" + e.kids[0].s
    if e.kind == "str":
        return repr(e.s)
    if e.kind == "name" and (e.s == "True" or e.s == "False" or e.s == "None"):
        return e.s
    if e.kind == "tuple":
        items = [enum_src(k) for k in e.kids]
        if len([x for x in items if x == ""]) > 0:
            return ""
        return "(" + ", ".join(items) + ("," if len(items) == 1 else "") + ")"
    return ""


def enum_functional(n: Node, names: dict[str, str]) -> None:
    # (enum) NAME = Enum("NAME", names, ...) at the top of module body n, CPython's functional API,
    # becomes the class statement that EnumType._create_ makes of its literals: names as a str
    # (split at commas and spaces) or a list or tuple of strs, valued as _generate_next_value_
    # values them from start (Enum's count up, a flag's are powers of two, StrEnum's the names in
    # lower case), or as (name, value) pairs or a dict display; type=int or str as the mixin,
    # boundary=, and module=__name__, the default. The class is one line, the call's
    lines: dict[int, bool] = {}
    for i in range(len(n.kids)):
        st = n.kids[i]
        if st.kind != "assign" or len(st.kids) != 2 or st.kids[0].kind != "name" or st.kids[1].kind != "call" or len(st.kids[1].kids) == 0:
            continue
        call = st.kids[1]
        fn = dotted(call.kids[0])
        kind = names.get(fn, "")
        pos = [a for a in call.kids[1:] if a.kind != "kw"]
        if kind not in ENUM_BASES or len(pos) < 2:
            continue  # (C(value), a lookup by value)
        cname = st.kids[0].s
        if len(pos) > 2 or len([a for a in call.kids[1:] if a.kind == "starred" or a.kind == "dstar"]) > 0:
            fail(f"{fn}() of more than a name and the members' names is not supported", st.line)
        if pos[0].kind != "str" or pos[0].s != cname:
            fail(f"{cname} = {fn}(...) is supported with the class's name, {cname!r}, as its first argument", st.line)
        if st.line in lines:
            fail(f"two enum classes that {fn}() makes on one line are not supported", st.line)
        lines[st.line] = True
        start = 1
        mixin = ""
        bound = ""
        for kw in [a for a in call.kids[1:] if a.kind == "kw"]:
            v = kw.kids[0]
            if kw.s == "start" and len(enum_literal(v)) > 0 and enum_literal(v)[0] == "int":
                start = int(enum_src(v))
            elif kw.s == "type" and v.kind == "name" and (v.s == "int" or v.s == "str") and kind == "Enum":
                mixin = v.s
            elif kw.s == "boundary" and dotted(v) != "":
                bound = dotted(v)
            elif kw.s == "module" and v.kind == "name" and v.s == "__name__":
                pass  # (the module that calls it, the class statement's)
            elif kw.s == "qualname" and v.kind == "str" and v.s == cname:
                pass
            else:
                fail(f"{fn}()'s {kw.s}= is not supported here (start= an int, type=int or str with Enum, boundary=, module=__name__)", kw.line)
        spec = pos[1]
        members: list[str] = []
        texts: list[str] = []
        if spec.kind == "str" or ((spec.kind == "list" or spec.kind == "tuple") and len(spec.kids) > 0 and len([x for x in spec.kids if x.kind != "str"]) == 0):
            ms = spec.s.replace(",", " ").split() if spec.kind == "str" else [x.s for x in spec.kids]
            if mixin == "str":
                fail(f"{fn}() of an enum class of str and Enum with names alone is not supported (CPython's values are the strs of Enum's next ints)", st.line)
            last: list[int] = []
            for j in range(len(ms)):
                if kind == "StrEnum":
                    texts.append(repr(ms[j].lower()))
                    continue
                val = start
                if (kind == "Flag" or kind == "IntFlag") and j > 0:
                    val = 1 << max(last).bit_length()  # (2 ** (_high_bit(last) + 1))
                elif j > 0:
                    val = max(last) + 1
                last.append(val)
                texts.append(str(val))
            members = ms
        elif (spec.kind == "list" or spec.kind == "tuple") and len([x for x in spec.kids if x.kind != "tuple" or len(x.kids) != 2 or x.kids[0].kind != "str"]) == 0:
            members = [x.kids[0].s for x in spec.kids]
            texts = [enum_src(x.kids[1]) for x in spec.kids]
        elif spec.kind == "dict" and len(spec.kids) % 2 == 0 and len([spec.kids[j] for j in range(0, len(spec.kids), 2) if spec.kids[j].kind != "str"]) == 0:
            members = [spec.kids[j].s for j in range(0, len(spec.kids), 2)]
            texts = [enum_src(spec.kids[j + 1]) for j in range(0, len(spec.kids), 2)]
        else:
            fail(f"{fn}()'s members are supported as literals: a str of names, a list or tuple of names or of (name, value) pairs, or a dict display", spec.line)
        if len([t for t in texts if t == ""]) > 0:
            fail(f"{fn}()'s member values are supported as literals (numbers, strs, True, False, None and tuples of them)", spec.line)
        if len(members) == 0:
            fail(f"{fn}() of no members is not supported", spec.line)
        for m in members:
            if m == "" or not (m[0].isalpha() or m[0] == "_") or not m.replace("_", "a").isalnum() or m in KEYWORDS:
                fail(f"{fn}()'s member name {m!r} is not supported: the class statement made of it binds names", spec.line)
        bases = (mixin + ", " if mixin != "" else "") + fn + (", boundary=" + bound if bound != "" else "")
        body = "; ".join([members[j] + " = " + texts[j] for j in range(len(members))])
        n.kids[i] = Parser(Lexer(f"class {cname}({bases}): {body}\n", st.line).file()).module().kids[0]
    made = enum_creating(n, names)
    if made is not None:
        fn = dotted(made.kids[0])
        fail(f"{fn}() with members is supported as NAME = {fn}('NAME', ...) at the top of a module, of literals: this one makes an enum class as the code runs", made.line)


def enum_creating(n: Node, names: dict[str, str]) -> Node | None:
    # (enum) the first call in tree n of Enum, IntEnum, StrEnum, Flag or IntFlag with a name and
    # members, CPython's functional API, or None
    if n.kind == "call" and len(n.kids) > 0 and names.get(dotted(n.kids[0]), "") in ENUM_BASES and len([a for a in n.kids[1:] if a.kind != "kw"]) >= 2:
        return n
    for k in n.kids:
        c = enum_creating(k, names)
        if c is not None:
            return c
    return None


def enum_classes(n: Node, names: dict[str, str]) -> None:
    # (enum) each class statement of module body n that derives from enum's Enum, IntEnum or
    # StrEnum (names: as the module imports them), or from an enum class of the module without
    # members: an enum class, which CPython's EnumType makes from the class body, made here as a
    # class whose members are class attributes, each an object of the class ("enummember", which
    # Gen makes with its _name_ and _value_; an alias, "enumalias", is the member whose value it
    # has). Their
    # values are literals, or auto()'s, which _generate_next_value_'s rules give: one more than the
    # greatest value before (from 1), a StrEnum member's name in lower case. An Enum's _value_ is a
    # field of the type of its members' values, with the value property and _value_repr_();
    # IntEnum's and StrEnum's are int and str. After the class statement the module binds
    # _pys_enum_C to an EnumType object, which the class is as a value (iteration, len(), in,
    # C(value), C[name], __members__, repr()). An enum class that CPython's EnumType would make
    # otherwise (other members, bases, decorators and hooks) is an error
    if len(names) == 0:
        return
    for i in range(len(n.kids)):
        st = n.kids[i]
        if st.kind == "import" and st.s == "from" and len([al for al in st.kids if al.kind == "alias" and len(al.kids) == 2 and al.kids[0].s == "enum.property"]) > 0:
            # (from enum import property: lib/enum.py has no such name, and @property of it on a
            # method of an enum class body is the builtin's, below)
            st.kids = [al for al in st.kids if not (al.kind == "alias" and len(al.kids) == 2 and al.kids[0].s == "enum.property")]
            if len(st.kids) == 0:
                n.kids[i] = mk("pass", "", st.line, [])
    enum_functional(n, names)
    for nm in names:
        if names[nm] in ENUM_UNCALLED:
            called = enum_called(n, nm)
            if called is not None:
                fail(ENUM_UNCALLED[names[nm]], called.line)
    kinds: dict[str, str] = {}  # the module's enum classes so far: the class of enum they derive from
    bounds: dict[str, str] = {}  # (and a flag class's boundary, which the classes deriving from it take)
    full: dict[str, bool] = {}  # (those with members, which no class may derive from)
    top: list[Node] = []
    custom_flag_iter: dict[str, bool] = {}  # classes with a user-defined or inherited _iter_member_
    basenew: dict[str, Node] = {}  # the __new__ of each enum class without members that defines or inherits one
    imported = False
    mixed = False
    globbed = False  # (whether the module imports lib/enum.py's global_flag_repr: @global_enum of a flag class)
    rebound: dict[str, bool] = {}  # (the names a function may rebind, or a del statement unbind)
    globals_deep(n.kids, rebound)
    deleted(n.kids, rebound)
    consts: dict[str, list[str]] = {}  # (the module's constants before: names bound once to an int or str)
    for at in range(len(n.kids)):
        st = n.kids[at]
        kind = ""
        base = ""
        mixin = ""
        simple = st.kind == "class" and len(st.kids) > 1 and names.get(st.kids[1].s, "") == "_simple_enum"
        if simple:
            st = enum_simple(st, names, kinds)
        if st.kind == "subclass" and len(st.kids) == 3 and st.kids[1].kind == "name" and (st.kids[1].s == "str" or st.kids[1].s == "int") and names.get(dotted(st.kids[2]), "") == "Enum":
            # (class C(str, Enum), class C(int, Enum): a mixed-in enum class, made as a StrEnum's
            # or an IntEnum's with Enum's str() and format(): lib/enum.py's _StrMixin, _IntMixin)
            mixin = st.kids[1].s
            st.kids = [st.kids[0], mk("name", "_pys_StrMixin" if mixin == "str" else "_pys_IntMixin", st.line, [])]
            kind = "StrEnum" if mixin == "str" else "IntEnum"
            base = "Enum"
        for b in st.kids[1:] if st.kind == "subclass" and mixin == "" else []:
            d = dotted(b)
            k = names.get(d, "")
            if k == "ReprEnum":
                fail(f"enum.{k} is not supported: Pystachy's enum classes derive from Enum, IntEnum, StrEnum, Flag or IntFlag", st.line)
            if k in ENUM_BASES or d in kinds:
                kind = k if k in ENUM_BASES else kinds[d]
                base = d
        if kind == "":
            if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[0].s not in rebound and bind_count(n.kids, st.kids[0].s) == 1:
                cv = enum_fold(st.kids[1], consts)
                if len(cv) > 0 and (cv[0] == "int" or cv[0] == "str"):
                    consts[st.kids[0].s] = cv
            top.append(st)
            continue
        if base in full:
            fail(f"<enum {st.s[st.s.rfind('.') + 1 :]!r}> cannot extend <enum {base[base.rfind('.') + 1 :]!r}>", st.line)
        kws = [kn for kn in st.kids[1:] if kn.kind == "kw"]
        if len(st.kids) - len(kws) != 2 or len(kws) > 1 or len([kn for kn in kws if kn.s != "boundary"]) > 0:
            fail(f"enum class {st.s} is not supported: an enum class derives from one class, Enum, IntEnum, StrEnum, Flag, IntFlag or an enum class of its module without members, or from str or int and Enum (no other mixin type, and no keyword but boundary=)", st.line)
        # the class's boundary=, else its base's: a flag class's _FlagType object keeps it
        # (CPython's EnumType takes one for any enum class, and only a flag class uses it)
        bound = bounds.get(base, "keep" if kind == "IntFlag" else "strict")
        for kw in kws:
            bname = enum_ref(kw.kids[0], names, "FlagBoundary", [bk for bk in ENUM_BOUNDARIES])
            if bname == "":
                fail(f"enum class {st.s}'s boundary= is supported as enum's STRICT, CONFORM or KEEP", kw.line)
            if bname == "EJECT" and (kind == "Flag" or kind == "IntFlag"):
                fail(f"flag class {st.s}'s boundary=EJECT is not supported: CPython's class then gives an int, no member, for a value with bits that no member has", kw.line)
            bound = ENUM_BOUNDARIES[bname]
        st.kids = [kn for kn in st.kids if kn.kind != "kw"]
        bounds[st.s] = bound
        c = st.kids[0]
        checks: list[str] = []  # (those of @unique and @verify(...), in the order they run: enum_verify)
        glob = False
        for dn in c.kids[1:]:
            dk = names.get(dn.s, "")
            if dk == "verify" and len(dn.kids) == 1 and dn.kids[0].kind == "call":
                for ca in dn.kids[0].kids[1:]:
                    ck = enum_ref(ca, names, "EnumCheck", ENUM_CHECKS) if ca.kind != "kw" else ""
                    if ck == "":
                        fail("@verify() of an enum class is supported with enum's UNIQUE, CONTINUOUS and NAMED_FLAGS", dn.line)
                    checks.append(ck)
                continue
            if (dk != "unique" and dk != "global_enum") or len(dn.kids) > 0:
                fail(f"decorator @{dn.s} of an enum class is not supported (only @unique, @verify(...) and @global_enum)", dn.line)
            if dk == "unique":
                checks.append("unique")
            glob = glob or dk == "global_enum"
        body = c.kids[0]
        c.kids = [body]
        chained: list[Node] = []
        for s in body.kids:
            if s.kind == "assign" and len(s.kids) > 2 and len([tn for tn in s.kids[:-1] if tn.kind != "name"]) == 0:
                # (A = B = value, as CPython's re declares its flags: the class namespace binds
                # each name to the value in turn, as A = value; B = value would, where the names
                # after the first are its aliases; the one object of an auto() is the first
                # name's value, which B = A reads)
                v = s.kids[-1]
                once = v.kind == "call" and len(v.kids) > 0 and names.get(dotted(v.kids[0]), "") == "auto"
                for j in range(len(s.kids) - 1):
                    w = v if j == 0 else mk("name", s.kids[0].s, v.line, []) if once else clone(v)
                    chained.append(mk("assign", "", s.line, [s.kids[j], w]))
            elif s.kind == "assign" and len(s.kids) == 2 and s.kids[0].kind == "tuple" and len([tn for tn in s.kids[0].kids if tn.kind != "name"]) == 0:
                # (R, W, X = 4, 2, 1: the class namespace binds each name to its item in turn, once
                # CPython has evaluated the values, which therefore read no name the statement binds)
                tns = [tn.s for tn in s.kids[0].kids]
                if (s.kids[1].kind != "tuple" and s.kids[1].kind != "list") or len(s.kids[1].kids) != len(tns) or len([x for x in s.kids[1].kids if x.kind == "starred"]) > 0:
                    fail(f"enum class {st.s}'s {', '.join(tns)} = ... is supported with as many values, written as a tuple", s.line)
                for j in range(len(tns)):
                    if mentions(s.kids[1].kids[j], tns):
                        fail(f"enum class {st.s}'s {', '.join(tns)} = ... is not supported: a value reads a name the statement binds", s.line)
                    chained.append(mk("assign", "", s.line, [s.kids[0].kids[j], s.kids[1].kids[j]]))
            else:
                chained.append(s)
        body.kids = chained
        # the class's own __new__ (enum_new), which gives each member its _value_: found before
        # the members, which may precede it in the body
        news = [s for s in body.kids if s.kind == "def" and s.s == "__new__" and len(s.kids) == 3 and (kind == "Enum" or kind == "IntEnum" or kind == "StrEnum")]
        inherited = len(news) == 0 and base in basenew and len([s for s in body.kids if s.kind == "def" and (s.s == "__new__" or s.s == "__init__")]) == 0
        if inherited:
            news = [clone(basenew[base])]  # (that of the enum class without members it derives from)
        newparts: list[Node] = []
        counted = False
        pristine = clone(news[0]) if len(news) == 1 else st
        if len(news) == 1:
            if simple and kind == "Enum":
                fail(f"enum class {st.s}'s __new__() is not supported: @_simple_enum(Enum) calls it without the member's value", news[0].line)
            counted = enum_count(news[0].kids[2], news[0].kids[0].kids[0].s if len(news[0].kids[0].kids) > 0 else "")
            newparts = enum_new(news[0], st.s, kind)
        margs: dict[str, Node] = {}  # (with a __new__: each member's value as written, its arguments)
        mcount: dict[str, int] = {}
        ptypes: list[str] = []  # (and the types of those values' items, by position)
        wnodes: dict[str, Node] = {}  # each member's value as the class body holds it
        out: list[Node] = []
        mnames: list[str] = []  # the members' names, aliases included, in definition order
        canon: dict[str, str] = {}  # each one's member: itself, or for an alias the member whose value it has
        keys: dict[str, str] = {}  # the members by their values' texts
        texts: dict[str, str] = {}  # the members' values' texts
        avals: dict[str, Node] = {}  # (each alias's own value, which an __init__ is called with)
        inits: list[Node] = []  # the class's own __init__, which each member's value's items initialize
        if inherited:
            out.append(news[0])
            inits.append(news[0])
        defs: dict[str, bool] = {}
        vtype = ""
        last: list[int] = []
        rawkind = ""  # (the type of a value written for a __new__ that auto() cannot count from)
        env: dict[str, list[str]] = {}  # (the names a member's value may read: the module's constants, then the members before)
        for k in consts:
            env[k] = consts[k]
        nonmembers: dict[str, str] = {}  # (the class attributes that nonmember() makes: their values' texts)
        membered = False  # (has the body defined a member yet)
        after: list[Node] = []  # (the methods and dunder assignments after the first member)
        for s in body.kids:
            nm = s.kids[0].s if s.kind == "assign" and len(s.kids) == 2 and s.kids[0].kind == "name" else ""
            dunder = len(nm) > 4 and nm.startswith("__") and nm.endswith("__")
            if s.kind == "def":
                for deco in s.kids[3:]:
                    dk = names.get(deco.s, "") if len(deco.kids) == 0 else ""
                    if dk == "property":
                        deco.s = "property"  # (@enum.property: a property of the members, whose name no member has here)
                    elif (dk == "member" or dk == "nonmember") and simple:
                        fail(f"@{dk} in a class that @_simple_enum makes is not supported (CPython's makes the {dk} object a member's value)", deco.line)
                    elif dk == "member":
                        fail(f"enum member {st.s}.{s.s} is not supported: its value is a function (@member)", deco.line)
                    elif dk == "nonmember":
                        if s.s.startswith("_") and (s.s.endswith("_") or s.s.startswith("__") or s.s.startswith("_" + st.s.lstrip("_") + "__")):
                            fail(f"@nonmember of enum class {st.s}'s {s.s}() is not supported (CPython keeps the nonmember object of a _sunder_, __dunder__ or private name)", deco.line)
                        s.kids = [kn for kn in s.kids if kn is not deco]  # (a method: CPython's class namespace unwraps the function)
                if s.s in nonmembers:
                    fail(f"enum class {st.s}'s {s.s}() is not supported: a nonmember() of that name precedes it", s.line)
                # (__init__ of an enum class but a flag's, whose pseudo-members the run time makes:
                # called for each member with its value's items, below)
                own_init = s.s == "__init__" and (kind == "Enum" or kind == "IntEnum" or kind == "StrEnum") and len(s.kids) == 3 and s.s not in canon and not simple and len(news) == 0
                own_new = len(news) == 1 and s is news[0] and s.s not in canon
                if (s.s in ENUM_HOOKS and not own_init and not own_new) or s.s in canon:
                    fail(f"enum class {st.s}'s {s.s}() is not supported{' (a member of that name precedes it)' if s.s in canon else ': the compiler makes and looks up its members'}", s.line)
                if own_init or own_new:
                    inits.append(s)
                if s.s == "_missing_" and (kind == "Flag" or kind == "IntFlag"):
                    fail(f"flag class {st.s}'s _missing_() is not supported: Flag's own makes its pseudo-members", s.line)
                if s.s == "_missing_" and (len(s.kids) != 4 or s.kids[3].s != "classmethod" or len(s.kids[3].kids) != 0):
                    fail(f"enum class {st.s}'s _missing_() is supported as a class method (@classmethod), as EnumType calls it", s.line)
                defs[s.s] = True
                if s.s in env:
                    del env[s.s]  # (the body's name is the function's)
                if membered:
                    after.append(s)
                out.append(s)
            elif nm != "" and not dunder:
                if (nm.startswith("_") and nm.endswith("_")) or nm.startswith("__") or nm.startswith("_" + st.s[st.s.rfind(".") + 1 :].lstrip("_") + "__"):
                    fail(f"enum class {st.s}'s {nm} is not supported", s.line)  # (_ignore_, _order_; a private name)
                if nm in canon:
                    fail(f"{nm!r} already defined as {texts[nm]}", s.line)
                if nm in defs or nm == "name" or nm == "value":
                    fail(f"enum member {st.s}.{nm} is not supported: the class has an attribute {nm}", s.line)
                v = s.kids[1]
                # member(value) and nonmember(value): CPython's class namespace unwraps the value,
                # which makes a member, or a class attribute that holds the value (also as the
                # body's name, which the members after it may read)
                wrap = names.get(dotted(v.kids[0]), "") if v.kind == "call" and len(v.kids) > 0 else ""
                if (wrap == "member" or wrap == "nonmember") and simple:
                    # (CPython's _simple_enum takes the class's own namespace, which does not unwrap them)
                    fail(f"{wrap}() in a class that @_simple_enum makes is not supported (CPython's makes the {wrap} object a member's value)", v.line)
                if wrap == "member" or wrap == "nonmember":
                    if len(v.kids) != 2 or v.kids[1].kind == "kw" or v.kids[1].kind == "starred":
                        fail(f"{wrap}() of enum class {st.s}'s {nm} is supported with one value", v.line)
                    v = v.kids[1]
                if nm in nonmembers:
                    if wrap == "nonmember":
                        fail(f"enum class {st.s}'s {nm} is not supported: a nonmember() bound again", s.line)
                    fail(f"{nm!r} already defined as {nonmembers[nm]}", s.line)
                if wrap == "nonmember":
                    held = enum_literal(v)
                    if len(held) == 0:
                        held = enum_fold(v, env)
                        if len(held) > 0:
                            v = enum_node(held, v.line)  # (the value the class body computes)
                    if len(held) == 0 or held[0] == "None":
                        fail(f"enum class {st.s}'s nonmember {nm} is not supported: its value is a literal (a number, str, bytes, True, False or a tuple of them, not None) or an int or str expression of them, of the members before and of the module's constants", s.line)
                    nonmembers[nm] = held[1]
                    wnodes[nm] = v
                    if held[0] == "int" or held[0] == "str":
                        env[nm] = held
                    elif nm in env:
                        del env[nm]
                    for a in after:
                        # (its assignment goes before the first member's, below: a default value,
                        # annotation or decorator of a method between them, or a dunder assignment,
                        # would read the class attribute where CPython's reads the name before it)
                        parts = [a.kids[1]] if a.kind == "assign" else [a.kids[0], a.kids[1]] + a.kids[3:]
                        for p in parts:
                            if mentions(p, [nm]):
                                fail(f"enum class {st.s}'s nonmember {nm} is not supported after a member and a statement that reads {nm} as the class body runs (a method's default value, annotation or decorator): Pystachy binds a nonmember() before the members", s.line)
                    out.append(mk("assign", "", s.line, [mk("name", nm, s.line, []), v]))
                    continue
                # (in a class that @_simple_enum makes an enum class of, the body's name is an
                # auto object until the decorator runs: no value that a later statement reads)
                unread = simple and v.kind == "call" and names.get(dotted(v.kids[0]), "") == "auto"
                if v.kind == "call" and names.get(dotted(v.kids[0]), "") == "auto":
                    if len(v.kids) > 1:
                        fail("auto() with an argument is not supported", v.line)
                    if simple and (kind == "Flag" or kind == "IntFlag"):
                        fail("auto() in a flag class that @_simple_enum makes is not supported (CPython 3.13's raises AttributeError)", v.line)
                    if kind == "StrEnum" and mixin == "str":
                        fail("auto() in an enum class of str and Enum is not supported (CPython's is the str of Enum's next int)", v.line)
                    if (kind == "Flag" or kind == "IntFlag") and len(last) > 0:
                        # (Flag's _generate_next_value_: the power of two past the greatest value)
                        hb = 0
                        while hb < 63 and (1 << hb) <= max(last):
                            hb += 1
                        if hb >= 63:
                            fail("auto() past the 64-bit int range is not supported", v.line)
                        v = mk("int", str(1 << hb), v.line, [])
                    elif kind == "StrEnum":
                        v = mk("str", nm.lower(), v.line, [])
                    elif rawkind != "":
                        fail(f"auto() after a member whose value is written as a {rawkind} is not supported (CPython's cannot increment it)", v.line)
                    elif len(news) == 0 and vtype != "" and vtype != "int":
                        fail(f"auto() after a member whose value is a {vtype} is not supported", v.line)
                    else:
                        v = mk("int", str(max(last) + 1 if len(last) > 0 else 1), v.line, [])
                if v.kind == "name" and v.s in wnodes:
                    v = clone(wnodes[v.s])  # (NAME = MEMBER: the value the body's name holds, an alias)
                noargs = len(news) == 1 and v.kind == "tuple" and len(v.kids) == 0  # (NAME = (): __new__(cls))
                if v.kind == "tuple" and len(enum_literal(v)) == 0:
                    # (a tuple some of whose items the class body computes: of their values)
                    for j in range(len(v.kids)):
                        il = enum_fold(v.kids[j], env)
                        if len(il) > 0 and len(enum_literal(v.kids[j])) == 0:
                            v.kids[j] = enum_node(il, v.kids[j].line)
                lit = ["tuple[]", "()"] if noargs else enum_fold(v, env)
                if len(lit) == 0:
                    fail(f"enum member {st.s}.{nm} is not supported: the compiler makes an enum class's members from literal values (numbers, strs, bytes, True, False, None and tuples of them), auto(), and int or str expressions of them, of the members before and of the module's constants (names bound once)", s.line)
                if len(enum_literal(v)) == 0 and not noargs:
                    v = enum_node(lit, v.line)  # (the value the class body computes)
                written = lit  # (what the body's later statements read the name as)
                wnodes[nm] = v
                if len(news) == 1:
                    # the class's __new__ takes the value's items and gives the member its _value_
                    margs[nm] = v
                    mcount[nm] = len(mnames)
                    items = v.kids if v.kind == "tuple" else [v]
                    for j in range(len(items)):
                        it = enum_literal(items[j])[0]
                        if j < len(ptypes) and ptypes[j] != it:
                            fail(f"enum class {st.s}'s members' values have items of two types, {ptypes[j]} and {it}, where __new__() takes them: Pystachy's take one type each", s.line)
                        if j >= len(ptypes):
                            ptypes.append(it)
                    given = enum_new_value(news[0], newparts, st.s, nm, items, env, consts, len(mnames), s.line)
                    if len(given) > 0:
                        v = given[0]
                        lit = enum_literal(v)
                    elif noargs:
                        fail(f"enum member {st.s}.{nm} is not supported: its value is (), and __new__() assigns it no _value_", s.line)
                if (kind == "IntEnum" and lit[0] != "int") or (kind == "StrEnum" and lit[0] != "str"):
                    fail(f"{kind} member {st.s}.{nm} must have an {'int' if kind == 'IntEnum' else 'str'} value", s.line)
                if (kind == "Flag" or kind == "IntFlag") and (lit[0] != "int" or int(lit[1]) < 0):
                    fail(f"{kind} member {st.s}.{nm} is not supported: Pystachy's flag members have int values of 0 or more", s.line)
                if vtype != "" and lit[0] != vtype:
                    fail(f"enum class {st.s}'s members have values of two types, {vtype} and {lit[0]}: Pystachy's enum members' values have one type", s.line)
                vtype = lit[0]
                # (auto() counts from the values the body assigns, which a __new__ may give the
                # members other _value_s than)
                raw = written if len(news) == 1 else lit
                if raw[0] == "int":
                    last.append(int(raw[1]))
                elif len(news) == 1:
                    rawkind = raw[0]
                if (written[0] == "int" or written[0] == "str") and not unread:
                    env[nm] = written
                elif nm in env:
                    del env[nm]
                mnames.append(nm)
                texts[nm] = lit[1]
                if lit[1] in keys:
                    canon[nm] = keys[lit[1]]
                    avals[nm] = v
                    init = mk("enumalias", keys[lit[1]], s.line, [])
                else:
                    keys[lit[1]] = nm
                    canon[nm] = nm
                    init = mk("enummember", nm, s.line, [v])
                out.append(mk("annassign", "", s.line, [mk("name", nm, s.line, []), mk("str", st.s, s.line, []), init]))
                membered = True
            elif (s.kind == "assign" and dunder) or s.kind == "pass" or (s.kind == "expr" and s.kids[0].kind == "str"):
                if membered and s.kind == "assign":
                    after.append(s)
                out.append(s)
            else:
                fail(f"enum class {st.s}'s body is not supported: an enum class has members (NAME = value), methods and a docstring", s.line)
        if len(nonmembers) > 0:
            # CPython's class namespace holds a nonmember() before EnumType makes the members, which
            # read it as a class attribute. The compiler makes each member's object where the body
            # defines it, from the class's attributes as they are then (from their boxes, under
            # dynamic Any): a nonmember's assignment goes before the first member's
            first = -1
            early: list[Node] = []
            rest: list[Node] = []
            for o in out:
                if first < 0 and o.kind == "annassign":
                    first = len(rest)
                if first >= 0 and o.kind == "assign" and o.kids[0].kind == "name" and o.kids[0].s in nonmembers:
                    early.append(o)
                else:
                    rest.append(o)
            out = rest[:first] + early + rest[first:] if first >= 0 else rest
        if len(news) == 1 and len(mnames) == 0:
            # (a __new__ that the enum classes deriving from this one make their members with)
            basenew[st.s] = pristine
            out = [o for o in out if o is not news[0]]
            inits = []
        if len(inits) > 0:
            # __init__(self, ...) of the class: EnumType calls it for each member with the items of
            # the member's value (a tuple's, else the value), also for an alias, whose object it
            # then drops for the member of that value. A parameter without an annotation takes
            # the type of its item, which the members' values share
            if len(mnames) == 0:
                fail(f"enum class {st.s}'s {inits[0].s}() is not supported: the class that defines the members defines it", inits[0].line)
            its = enum_item_types(vtype)
            first = 1
            if len(news) == 1:
                # (its __new__, made the __init__ that does the rest of its body: enum_new_init)
                enum_new_init(news[0], newparts, counted)
                its = ptypes
                first = 2 if counted else 1
            ps = inits[0].kids[0].kids
            kwonly = int(inits[0].kids[0].s.split(",")[1])  # (the first keyword-only parameter's index, or -1)
            for i in range(first, len(ps)):
                if ps[i].kind != "param" or ps[i].kids[0].kind != "noann":
                    continue
                # (an item goes to a parameter that takes it by position; another one, which the
                # members' values never give, has the type of its default value)
                t = its[i - first] if (kwonly < 0 or i < kwonly) and i - first < len(its) else ""
                if t == "" and ps[i].kids[1].kind != "noann":
                    lit = enum_literal(ps[i].kids[1])
                    t = lit[0] if len(lit) > 0 and lit[0] != "None" else ""
                if t != "":
                    ps[i].kids[0] = Parser(Lexer(f"_: {t}\n", ps[i].line).file()).module().kids[0].kids[1]
            for o in out:
                # (a member's kids: its _value_, a mark that it is initialized, then with a
                # __new__ its value as written, the arguments, and its number where asked for)
                more: list[Node] = []
                if o.kind == "annassign" and len(o.kids) == 3 and o.kids[0].s in margs:
                    more.append(clone(margs[o.kids[0].s]))
                    if counted:
                        more.append(mk("int", str(mcount[o.kids[0].s]), o.line, []))
                if o.kind == "annassign" and len(o.kids) == 3 and o.kids[2].kind == "enummember":
                    o.kids[2].kids = o.kids[2].kids + [mk("str", "__init__", o.line, [])] + more
                elif o.kind == "annassign" and len(o.kids) == 3 and o.kids[2].kind == "enumalias":
                    o.kids[2].kids = [avals[o.kids[0].s], mk("str", o.kids[0].s, o.line, [])] + more
        flag = kind == "Flag" or kind == "IntFlag"
        enum_verify(st.s, flag, checks, mnames, canon, texts, vtype, st.line)
        fmask = 0
        smask = 0
        previous_single = 0
        ordered_singles = True
        for m in mnames:
            if flag and canon[m] == m:
                x = int(texts[m])
                fmask = fmask | x
                if x != 0 and x & (x - 1) == 0:
                    smask = smask | x
                    if x < previous_single:
                        ordered_singles = False
                    previous_single = x
        if flag and ("_iter_member_" in defs or base in custom_flag_iter):
            custom_flag_iter[st.s] = True
            if fmask != smask:
                fail(f"flag class {st.s} is not supported: unnamed bits with a custom _iter_member_()", st.line)
        if fmask != smask and not ordered_singles:
            # CPython sorts by definition order here, reading _sort_order_ even on unnamed bits.
            fail(f"flag class {st.s} is not supported: unnamed bits with single-bit members out of value order", st.line)
        if flag and len(mnames) > 0:
            made = Parser(Lexer("def _flag_type_(self):\n    return _pys_enum_\n", st.line).file()).module().kids
            made[0].kids[2].kids[0].kids[0].s = "_pys_enum_" + st.s  # (a nested class's, C.N: nested_classes)
            out = out + made
        if glob:
            # @global_enum: repr() is the module's name and the member's (a flag's, as lib/enum.py's
            # global_flag_repr() makes it), str() of a class that is no ReprEnum (Enum, Flag, or
            # one of a mixin type) the member's name (global_str()), replacing the class's own,
            # and the module binds each member's name (below)
            newstr = kind == "Enum" or kind == "Flag" or mixin != ""
            out = [o for o in out if o.kind != "def" or (o.s != "__repr__" and (o.s != "__str__" or not newstr))]
            if flag:
                src = 'def __repr__(self) -> str:\n    return _pys_global_flag_repr(self)\n'
            else:
                src = 'def __repr__(self) -> str:\n    return "%s.%s" % (type(self).__module__.split(".")[-1], self._name_)\n'
            if kind == "Flag":
                src += '\ndef __str__(self) -> str:\n    return _pys_global_str(self)\n'
            elif newstr:
                src += '\ndef __str__(self) -> str:\n    return self._name_\n'
            out = out + Parser(Lexer(src, st.line).file()).module().kids
            if flag and not globbed:
                top.append(Parser(Lexer("from enum import global_flag_repr as _pys_global_flag_repr, global_str as _pys_global_str\n", st.line).file()).module().kids[0])
                globbed = True
        if len(mnames) > 0 and kind == "Enum":
            src = f'_value_: {vtype}\n\n@property\ndef value(self) -> {vtype}:\n    """The value of the Enum member."""\n    return self._value_\n\ndef _value_repr_(self) -> str:\n    return repr(self._value_)\n'
            made = Parser(Lexer(src, st.line).file()).module().kids
            out = made[:1] + out + made[1:]
        body.kids = out if len(out) > 0 else [mk("pass", "", st.line, [])]
        ENUMCLASSES[st.line] = kind
        kinds[st.s] = kind
        if len(mnames) > 0 and not imported:
            top.append(Parser(Lexer("from enum import EnumType as _pys_EnumType, _FlagType as _pys_FlagType\n", st.line).file()).module().kids[0])
            imported = True
        if mixin != "" and not mixed:
            top.append(Parser(Lexer("from enum import _StrMixin as _pys_StrMixin, _IntMixin as _pys_IntMixin\n", st.line).file()).module().kids[0])
            mixed = True
        top.append(st)
        if len(mnames) > 0:
            full[st.s] = True
            ms = ", ".join([f"{st.s}.{m}" for m in mnames if canon[m] == m])
            mm = ", ".join([f"{m!r}: {st.s}.{canon[m]}" for m in mnames])
            if flag:
                # (the canonical members: single-bit, of distinct values, in definition order)
                ones = ", ".join([f"{st.s}.{m}" for m in mnames if canon[m] == m and int(texts[m]) != 0 and int(texts[m]) & (int(texts[m]) - 1) == 0])
                # Even an empty canonical list needs the flag's element type for pseudo-members.
                member_list = f"[{ones}]" if ones else f"[{st.s}.{mnames[0]}] * 0"
                allb = fmask  # (_all_bits_: 2 ** fmask.bit_length() - 1, as every bit below the top one)
                for sh in [1, 2, 4, 8, 16, 32]:
                    allb = allb | (allb >> sh)
                vm = ", ".join([f"{texts[m]}: {st.s}.{m}" for m in mnames if canon[m] == m])
                top.append(Parser(Lexer(f"_pys_enum_ = _pys_FlagType({st.s!r}, {member_list}, {{{mm}}}, {{{vm}}}, {fmask}, {smask}, {allb}, {bound!r})\n", st.line).file()).module().kids[0])
            else:
                top.append(Parser(Lexer(f"_pys_enum_ = _pys_EnumType({st.s!r}, [{ms}], {{{mm}}})\n", st.line).file()).module().kids[0])
            top[-1].kids[0].s = "_pys_enum_" + st.s  # (a nested class's, C.N: nested_classes)
            own_refs(top[-1], st.s)
            for m in mnames if glob else []:
                top.append(Parser(Lexer(f"{m} = {st.s}.{m}\n", st.line).file()).module().kids[0])
                own_refs(top[-1], st.s)
    n.kids = top
    enum_elsewhere(n)


def enum_moved(al: Node) -> bool:
    # (enum) is import alias al one of lib/enum.py's names that lib/_pystachy_enum.py holds
    return al.kind == "alias" and len(al.kids) == 2 and al.kids[1].s == "enum" and al.kids[0].s[5:] in ENUM_ELSEWHERE


def enum_reads(n: Node, module: str) -> bool:
    # (enum) tree n's reads module.NAME of lib/enum.py's names that lib/_pystachy_enum.py holds,
    # where the name module binds enum: each made a read of lib/_pystachy_enum.py's NAME, which
    # the module binds _pys_enum to; whether there was one
    found = False
    for k in n.kids:
        if k.kind == "attr" and len(k.kids) == 1 and k.kids[0].kind == "name" and k.kids[0].s == module and k.s in ENUM_ELSEWHERE:
            k.kids[0] = mk("name", "_pys_enum", k.kids[0].line, [])
            found = True
        if enum_reads(k, module):
            found = True
    return found


def enum_elsewhere(n: Node) -> None:
    # (enum) module body n's imports of lib/enum.py's names that lib/_pystachy_enum.py holds
    # (ENUM_ELSEWHERE), once enum_classes has applied the boundary= of flag classes and the
    # @verify(...) of enum classes: from enum import NAME, where the module reads NAME otherwise,
    # imports NAME from lib/_pystachy_enum.py, and is dropped where it does not, and the module's
    # reads of enum.NAME are reads of lib/_pystachy_enum.py's, which it imports after enum. So the
    # classes of FlagBoundary's and EnumCheck's members, which a program's enum values may hold
    # where it names one, are no classes of a program that does not
    out: list[Node] = []
    for st in n.kids:
        moved = [al for al in st.kids if enum_moved(al)] if st.kind == "import" and st.s == "from" else []
        if len(moved) == 0:
            out.append(st)
        else:
            kept = [al for al in st.kids if not enum_moved(al)]
            read = [al for al in moved if mentions(n, [al.s])]
            for al in read:
                al.kids[0].s = "_pystachy_enum." + al.kids[0].s[5:]
                al.kids[1].s = "_pystachy_enum"
            if len(kept) > 0:
                st.kids = kept
                out.append(st)
            if len(read) > 0:
                out.append(mk("import", "from", st.line, read))
        for al in st.kids if st.kind == "import" and st.s == "" else []:
            if al.kind == "alias" and len(al.kids) == 2 and al.kids[0].s == "enum" and al.kids[1].s == "enum" and enum_reads(n, al.s):
                out.append(Parser(Lexer("import _pystachy_enum as _pys_enum\n", st.line).file()).module().kids[0])
    n.kids = out


def own_refs(n: Node, cls: str) -> None:
    # (enum_classes) code made for class cls, which reads it as cls, C.N of a nested class: as
    # the class itself, which no check of C's binding guards (Loader.nested_ref's Node.outer):
    # it runs with N's statement, before C's
    if "." not in cls:
        return
    for i in range(len(n.kids)):
        k = n.kids[i]
        if k.kind == "attr" and dotted(k) == cls:
            n.kids[i] = mk("name", cls, k.line, [])
        else:
            own_refs(k, cls)


def importlib_binds(body: list[Node], out: dict[str, str], decl: dict[str, str]) -> None:
    # (scope_binds) the names that the import statements of the statements body of one scope bind,
    # not in the functions and classes in them: "m" for the module importlib (import importlib, or
    # as il; import importlib.x binds importlib too), "f" for its import_module (from importlib
    # import import_module, or as another name), "x" for anything else (a star import binds "*");
    # and in decl, the names its global ("g") and nonlocal ("n") statements declare
    for st in body:
        if st.kind == "import":
            for a in st.kids:
                k = "x"
                if a.kind == "alias" and len(a.kids) == 2 and st.s == "from" and a.kids[0].s == "importlib.import_module":
                    k = "f"
                elif a.kind == "alias" and len(a.kids) == 2 and st.s == "" and a.kids[0].s == "importlib":
                    k = "m"
                bind_kind(out, a.s, k)
        elif st.kind == "global" or st.kind == "nonlocal":
            for x in st.kids:
                decl[x.s] = "g" if st.kind == "global" else "n"
        elif st.kind != "def" and st.kind != "class" and st.kind != "subclass":
            for kid in st.kids:
                if kid.kind == "block":
                    importlib_binds(kid.kids, out, decl)
                elif kid.kind == "except":
                    importlib_binds(kid.kids[1].kids, out, decl)


def bind_kind(out: dict[str, str], nm: str, k: str) -> None:
    # (importlib_binds) one more binding of nm, of kind k: the kind of all of them, or "x"
    out[nm] = k if nm not in out or out[nm] == k else "x"


def scope_binds(body: list[Node], params: list[Node], out: dict[str, str], decl: dict[str, str]) -> None:
    # the names that the module, function or class whose statements are body binds, with a
    # function's parameters, each with the kind of its bindings (importlib_binds), and the names
    # it declares global or nonlocal (decl)
    importlib_binds(body, out, decl)
    other: dict[str, bool] = {}
    collect(body, other)  # (assignments, for and with targets, except ... as)
    deleted(body, other, True)  # (del, def and class)
    for st in body:
        bound_in(st, other)  # (:=, also in comprehensions; match captures; type statements)
    for p in params:
        other[p.s] = True
    for nm in other:
        bind_kind(out, nm, "x")


def outer_binds(body: list[Node], top: dict[str, str], nonloc: dict[str, bool]) -> None:
    # (import_module_calls) what the functions in the statements body bind in other scopes: a
    # name a global statement declares, the module's (top), and one a nonlocal statement does
    # (nonloc), whose bindings in the functions around them are not followed
    for st in body:
        c = st.kids[0] if st.kind == "subclass" else st
        own: dict[str, str] = {}
        decl: dict[str, str] = {}
        if c.kind == "def":
            scope_binds(c.kids[2].kids, c.kids[0].kids, own, decl)
        elif c.kind == "class":
            scope_binds(c.kids[0].kids, NOKIDS, own, decl)
        for nm in decl:
            if nm in own and decl[nm] == "g":
                bind_kind(top, nm, own[nm])
            elif nm in own:
                nonloc[nm] = True
        if c.kind == "def":
            outer_binds(c.kids[2].kids, top, nonloc)
        elif c.kind == "class":
            outer_binds(c.kids[0].kids, top, nonloc)
        else:
            for kid in st.kids:
                if kid.kind == "block":
                    outer_binds(kid.kids, top, nonloc)
                elif kid.kind == "except":
                    outer_binds(kid.kids[1].kids, top, nonloc)


def binding_scope(nm: str, scopes: list[dict[str, str]], kinds: list[str], decls: list[dict[str, str]]) -> int:
    # the index in scopes (the module's, then those of the functions and classes around some
    # code, its own last) of the scope whose binding of nm that code reads, as CPython resolves
    # the name: its own, an enclosing function's (not a class's: the functions in a class do not
    # see its names), or the module's; -1 where none binds it (a builtin, or a NameError)
    i = len(scopes) - 1
    while i > 0:
        d = decls[i].get(nm, "")
        if d == "g":
            break
        if d == "" and nm in scopes[i] and (kinds[i] == "def" or i == len(scopes) - 1):
            return i
        i -= 1
    return 0 if nm in scopes[0] or "*" in scopes[0] else -1


def import_name(call: Node, pkg: str, scopes: list[dict[str, str]], kinds: list[str], decls: list[dict[str, str]]) -> str:
    # the import statement that import_module(...), call, is where a string constant names the
    # module: "import a.b as" (the name it binds follows), also for a name relative to a constant
    # package or to __package__, the module's package pkg (the module that the relative name
    # resolves to, which `from . import b` would not import where the package has an attribute
    # b); else ""
    args = call.kids[1:]
    if len(args) == 0 or len(args) > 2 or args[0].kind != "str" or args[0].s == "":
        return ""
    name = args[0].s
    package = ""
    if len(args) == 2:
        p = args[1].kids[0] if args[1].kind == "kw" and args[1].s == "package" else args[1]
        if args[1].kind == "kw" and args[1].s != "package":
            return ""
        if p.kind == "str":
            package = p.s
        elif p.kind == "name" and p.s == "__package__" and binding_scope(p.s, scopes, kinds, decls) < 0:
            package = pkg  # (the module's own __package__, which nothing rebinds; "" in the main program)
        elif p.kind != "None":
            return ""
    level = len(name) - len(name.lstrip("."))
    parts = name[level:].split(".")
    for x in parts + (package.split(".") if package != "" else []):
        if x == "" or x in KEYWORDS or "0" <= x[0] <= "9" or not all([c == "_" or "A" <= c <= "Z" or "a" <= c <= "z" or "0" <= c <= "9" for c in x]):
            return ""  # (no name an import statement can write)
    if level == 0:
        return f"import {name} as"
    base = package.split(".") if package != "" else []
    if len(base) < level:
        return ""  # (beyond the top-level package, or no package: CPython's ImportError or TypeError)
    return f"import {'.'.join(base[: len(base) - level + 1] + parts)} as"


def import_calls(body: list[Node], scopes: list[dict[str, str]], kinds: list[str], decls: list[dict[str, str]], sure: dict[str, bool], nonloc: dict[str, bool], pkg: str, made: list[int]) -> None:
    # (import_module_calls) the statements body of one scope (the last of scopes, with kinds and
    # decls: binding_scope), in the order they run, sure holding the names that an import of
    # importlib or of its import_module in that scope has bound before them, surely
    for i in range(len(body)):
        st = body[i]
        call: Node | None = None
        target = ""
        if st.kind == "expr" and len(st.kids) == 1:
            call = st.kids[0]
        elif st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name":
            call = st.kids[1]
            target = st.kids[0].s
        elif st.kind == "annassign" and len(st.kids) == 3 and st.kids[0].kind == "name":
            call = st.kids[2]
            target = st.kids[0].s
        src = ""
        if call is not None and call.kind == "call" and kinds[len(kinds) - 1] != "class":
            # (a class body holds no import statement: its call stays one, which call_fn rejects)
            # import_module(...) of a name that binds the function, or il.import_module(...) of
            # one that binds the module importlib: in every place that binds it in the scope it
            # resolves to, and in the call's own scope by an import that surely ran before it
            f = call.kids[0]
            root = ""
            want = ""
            if f.kind == "name":
                root = f.s
                want = "f"
            elif f.kind == "attr" and f.s == "import_module" and len(f.kids) == 1 and f.kids[0].kind == "name":
                root = f.kids[0].s
                want = "m"
            j = binding_scope(root, scopes, kinds, decls) if root != "" else -1
            if j >= 0 and "*" not in scopes[j] and scopes[j].get(root, "") == want and not (j > 0 and root in nonloc) and (j < len(scopes) - 1 or root in sure):
                src = import_name(call, pkg, scopes, kinds, decls)
        if src != "":
            made[0] += 1
            bound = target if target != "" else "_pys_import_" + str(made[0])
            body[i] = Parser(Lexer(src + " " + bound + "\n", st.line).file()).module().kids[0]
            continue
        c = st.kids[0] if st.kind == "subclass" else st
        if c.kind == "def" or c.kind == "class":
            own: dict[str, str] = {}
            decl: dict[str, str] = {}
            if c.kind == "def":
                scope_binds(c.kids[2].kids, c.kids[0].kids, own, decl)
            else:
                scope_binds(c.kids[0].kids, NOKIDS, own, decl)
            blk = c.kids[2] if c.kind == "def" else c.kids[0]
            import_calls(blk.kids, scopes + [own], kinds + [c.kind], decls + [decl], {}, nonloc, pkg, made)
            continue
        for kid in st.kids:
            if kid.kind == "block":
                import_calls(kid.kids, scopes, kinds, decls, dict(sure), nonloc, pkg, made)
            elif kid.kind == "except":
                import_calls(kid.kids[1].kids, scopes, kinds, decls, dict(sure), nonloc, pkg, made)
        if st.kind == "import":
            for a in st.kids:
                sure[a.s] = True


def import_module_calls(n: Node, pkg: str) -> None:
    # importlib.import_module(NAME), where a string constant names the module and the call is a
    # statement of its own or the value a statement assigns to one variable, in module body n
    # (whose package is pkg), is the import statement of that module, which binds the variable:
    # mod = import_module("a.b") is import a.b as mod. It runs where the call would, and raises
    # its ImportError there. The callee is one only where CPython would find importlib's function
    # through it: its name binds importlib or its import_module in the scope it resolves to, there
    # only so, and in the call's own scope it is surely bound before the call. Pystachy resolves
    # a program's imports while it compiles the program, so a call that names the module any
    # other way stays a call of lib/importlib's function, which Gen.call_fn rejects.
    if not imports_importlib(n):
        return
    top: dict[str, str] = {}
    decl: dict[str, str] = {}
    scope_binds(n.kids, NOKIDS, top, decl)
    nonloc: dict[str, bool] = {}
    outer_binds(n.kids, top, nonloc)
    import_calls(n.kids, [top], ["module"], [decl], {}, nonloc, pkg, [0])


def imports_importlib(n: Node) -> bool:
    # (import_module_calls) does an import statement in n, also in the functions and classes in
    # it, bind importlib or its import_module
    for st in n.kids:
        if st.kind == "import":
            for a in st.kids:
                if a.kind == "alias" and len(a.kids) == 2 and ((st.s == "from" and a.kids[0].s == "importlib.import_module") or (st.s == "" and a.kids[0].s == "importlib")):
                    return True
        elif imports_importlib(st):
            return True
    return False


def module_package(name: str, path: str) -> str:
    # the __package__ of module name, whose file is path: its own name for a package's
    # __init__.py, else its parent package's ("" for a top-level module)
    if path.endswith("/__init__.py") or path == "__init__.py":
        return name
    return name[: name.rfind(".")] if "." in name else ""


def tb_import(n: Node) -> None:
    # from types import TracebackType (an __exit__'s annotation) imports lib/_pystachy_types.py's
    # TracebackType, which lib/types.py binds too, without the rest of lib/types.py
    for st in n.kids:
        if st.kind == "import" and st.s == "from" and len(st.kids) > 0 and len([a for a in st.kids if a.kind != "alias" or len(a.kids) != 2 or a.kids[0].s != "types.TracebackType" or a.kids[1].s != "types"]) == 0:
            for a in st.kids:
                a.kids[0].s = "_pystachy_types.TracebackType"
                a.kids[1].s = "_pystachy_types"
        elif st.kind != "def" and st.kind != "class" and st.kind != "subclass":
            tb_import(st)

def opens_bound(n: Node) -> bool:
    # does tree n name open other than as the function a call calls (a def, a parameter, an import,
    # an assignment, or a use as a value): then a call of open in its module may be another function.
    # A class's method named open binds the name in the class's namespace, which its methods' code
    # does not see: only the class body's other statements would find it
    if n.kind == "call" and len(n.kids) > 0 and n.kids[0].kind == "name" and n.kids[0].s == "open":
        for j in range(1, len(n.kids)):
            if opens_bound(n.kids[j]):
                return True
        return False
    method = False
    if n.kind == "class" and len(n.kids) > 0 and n.kids[0].kind == "block":
        for st in n.kids[0].kids:
            if st.kind == "def" and st.s == "open":
                method = True
                break
    if method:
        for st in n.kids[0].kids:
            if st.kind == "def":
                for k in st.kids:
                    if opens_bound(k):
                        return True
            if st.kind != "def" and (opens_bound(st) or names_open(st)):
                return True
        for j in range(1, len(n.kids)):
            if opens_bound(n.kids[j]):
                return True
        return False
    if n.s == "open" and n.kind != "attr" and n.kind != "str" and n.kind != "bytes" and n.kind != "kw":
        return True
    for k in n.kids:
        if opens_bound(k):
            return True
    return False


def names_open(n: Node) -> bool:
    # does tree n call open (opens_bound: a class body's statement, which finds the class's own)
    if n.kind == "name" and n.s == "open":
        return True
    for k in n.kids:
        if names_open(k):
            return True
    return False


def binary_calls(n: Node, used: dict[str, int]) -> None:
    # (binary_opens) each call open(file, mode) in tree n whose mode is a literal with "b" made a call
    # of the BOPENS name for the class CPython's open() makes: FileIO for buffering=0, else as the
    # mode's letters say. used: the names, each with the line of its first call. A call with arguments
    # that these do not take stays open()'s, which gen_open_ rejects only where the program reaches it
    # (code that is never compiled, as an if False: block, compiles as before)
    for k in n.kids:
        binary_calls(k, used)
    if n.kind != "call" or len(n.kids) == 0 or n.kids[0].kind != "name" or n.kids[0].s != "open":
        return
    mode = mk("None", "", n.line, [])
    buf = mk("None", "", n.line, [])
    pos = 0
    other = False
    for a in n.kids[1:]:
        if a.kind == "starred" or a.kind == "dstar":
            return
        if a.kind == "kw" and a.s == "mode":
            mode = a.kids[0]
        elif a.kind == "kw" and a.s == "buffering":
            buf = a.kids[0]
        elif a.kind == "kw":
            other = other or a.s == "closefd" or a.s == "opener"
        else:
            pos += 1
            mode = a if pos == 2 else mode
            buf = a if pos == 3 else buf
            other = other or pos > 6
    if mode.kind != "str" or mode.s.find("b") < 0:
        return
    neg = buf.kind == "unary" and buf.s == "-" and len(buf.kids) == 1 and buf.kids[0].kind == "int"
    if other or (buf.kind != "None" and buf.kind != "int" and not neg) or (buf.kind == "int" and buf.s == "1"):
        return
    m = mode.s
    raw = buf.kind == "int" and buf.s == "0"
    name = "_pys_bfile_raw" if raw else "_pys_bfile_random" if m.find("+") >= 0 else "_pys_bfile_writer" if m.find("w") >= 0 or m.find("a") >= 0 or m.find("x") >= 0 else "_pys_bfile_reader"
    n.kids[0] = mk("name", name, n.kids[0].line, [])
    if name not in used:
        used[name] = n.line


def binary_opens(n: Node) -> None:
    # module body n's open(file, mode) of a literal binary mode, where nothing in the module binds
    # open: CPython's open() makes a FileIO, or a BufferedReader, BufferedWriter or BufferedRandom
    # over one, made here by lib/_pystachy_bfile.py's open_raw(), open_reader(), open_writer() or
    # open_random(), which the call is made a call of (binary_calls), imported by the BOPENS names
    # after the module's docstring and __future__ imports
    if opens_bound(n):
        return
    used: dict[str, int] = {}
    binary_calls(n, used)
    if len(used) == 0:
        return
    at = 1 if len(n.kids) > 0 and n.kids[0].kind == "expr" and n.kids[0].kids[0].kind == "str" else 0
    while at < len(n.kids) and n.kids[at].kind == "import" and n.kids[at].s == "from" and all([a.kind == "alias" and len(a.kids) == 2 and a.kids[0].s.startswith("__future__.") for a in n.kids[at].kids]):
        at += 1
    first = min([used[k] for k in used])
    src = "from _pystachy_bfile import " + ", ".join([BOPENS[k] + " as " + k for k in BOPENS if k in used]) + "\n"
    n.kids = n.kids[:at] + [Parser(Lexer(src, first).file()).module().kids[0]] + n.kids[at:]


def tempfile_call(n: Node, mods: dict[str, bool], funcs: dict[str, str]) -> str:
    # (tempfile_calls) the TEMPCALLS name for call n of the builtin tempfile's TemporaryFile() or
    # NamedTemporaryFile() through a name of mods (tempfile.TemporaryFile(...)) or funcs (bound by
    # from tempfile import ...), whose mode is a literal or which gives none (a binary file's
    # "w+b"), of gettempdir() without arguments, of mkstemp(), or of mkdtemp() with arguments (the
    # builtin's takes none), or of TemporaryDirectory(), without a star argument; else ""
    if n.kind != "call" or len(n.kids) == 0:
        return ""
    f = n.kids[0]
    what = ""
    if f.kind == "attr" and len(f.kids) == 1 and f.kids[0].kind == "name" and f.kids[0].s in mods:
        what = f.s
    elif f.kind == "name" and f.s in funcs:
        what = funcs[f.s]
    if what == "gettempdir":
        return "_pys_tempfile_gettempdir" if len(n.kids) == 1 else ""
    if what == "mkstemp" or (what == "mkdtemp" and len(n.kids) > 1) or what == "TemporaryDirectory":
        return "" if any([a.kind == "starred" or a.kind == "dstar" for a in n.kids[1:]]) else "_pys_tempfile_" + what
    if what != "TemporaryFile" and what != "NamedTemporaryFile":
        return ""
    mode = mk("str", "w+b", n.line, [])
    pos = 0
    for a in n.kids[1:]:
        if a.kind == "starred" or a.kind == "dstar":
            return ""
        if a.kind == "kw" and a.s == "mode":
            mode = a.kids[0]
        elif a.kind != "kw":
            pos += 1
            mode = a if pos == 1 else mode
    if mode.kind != "str":
        return ""
    kind = "binary" if mode.s.find("b") >= 0 else "text"
    return "_pys_tempfile_" + ("named_" if what == "NamedTemporaryFile" else "temporary_") + kind


def tempfile_sites(n: Node, mods: dict[str, bool], funcs: dict[str, str], sites: list[Node]) -> None:
    # (tempfile_calls) the calls in tree n that tempfile_call() names
    for k in n.kids:
        tempfile_sites(k, mods, funcs, sites)
    if tempfile_call(n, mods, funcs) != "":
        sites.append(n)


def name_reads(n: Node, name: str) -> int:
    # (tempfile_calls) how many times tree n names name
    c = 1 if n.kind == "name" and n.s == name else 0
    for k in n.kids:
        c += name_reads(k, name)
    return c


def bare_calls(n: Node, name: str) -> int:
    # (tempfile_calls) how many calls in tree n call name without arguments
    c = 1 if n.kind == "call" and len(n.kids) == 1 and n.kids[0].kind == "name" and n.kids[0].s == name else 0
    for k in n.kids:
        c += bare_calls(k, name)
    return c


def tempfile_calls(n: Node) -> None:
    # module body n's calls of the builtin tempfile's TemporaryFile() and NamedTemporaryFile(), whose
    # mode is a literal or which give none, of gettempdir() and mkstemp(), of mkdtemp() with arguments
    # (without, it is the builtin's, as the compiler's own call is), and of TemporaryDirectory()
    # (lib/_pystachy_tempdir.py's class, whose module only such a call loads), through a name that a top-level
    # import binds and nothing else in the module binds (import tempfile, import tempfile as t, from
    # tempfile import NamedTemporaryFile as N), where tempfile is the builtin module (no module of
    # the program's own replaces it): each is made a call of the TEMPCALLS name for its
    # function and mode, lib/_pystachy_tempfile.py's function, imported after the module's docstring
    # and __future__ imports; a from import whose name is only called so drops it. Another call, a
    # call with a star argument or a mode that is not a literal, stays tempfile's, which the
    # compiler rejects, as it rejects the module's other names
    if "tempfile" not in MODULES:
        return  # (the program's own tempfile module replaces the builtin one: driver.prefer_program_modules)
    mods: dict[str, bool] = {}
    funcs: dict[str, str] = {}
    for st in n.kids:
        for a in st.kids if st.kind == "import" else NOKIDS:
            if a.kind != "alias" or len(a.kids) == 0:
                continue
            mod = st.s == "" and a.kids[0].s == "tempfile"
            fn = st.s == "from" and len(a.kids) == 2 and a.kids[1].s == "tempfile" and a.kids[0].s in ["tempfile.TemporaryFile", "tempfile.NamedTemporaryFile", "tempfile.gettempdir", "tempfile.mkstemp", "tempfile.mkdtemp", "tempfile.TemporaryDirectory"]
            if (not mod and not fn) or bind_count(n.kids, a.s) != 2 or local_binds(n, a.s):
                continue
            if mod:
                mods[a.s] = True
            else:
                funcs[a.s] = a.kids[0].s[len("tempfile."):]
    if len(mods) == 0 and len(funcs) == 0:
        return
    sites: list[Node] = []
    tempfile_sites(n, mods, funcs, sites)
    bare: dict[str, int] = {}
    for nm in list(funcs):
        # (a from import of mkdtemp whose name is also called without arguments keeps the builtin
        # for those calls, and stays bound)
        bare[nm] = bare_calls(n, nm) if funcs[nm] == "mkdtemp" else 0
        if name_reads(n, nm) != bare[nm] + len([c for c in sites if c.kids[0].kind == "name" and c.kids[0].s == nm]):
            del funcs[nm]  # (named other than by a call that can be made: tempfile's name, rejected as before)
    sites = [c for c in sites if c.kids[0].kind == "attr" or c.kids[0].s in funcs]
    if len(sites) == 0:
        return
    used: dict[str, int] = {}
    for c in sites:
        name = tempfile_call(c, mods, funcs)
        c.kids[0] = mk("name", name, c.kids[0].line, [])
        if name not in used or c.line < used[name]:
            used[name] = c.line
    for st in n.kids:
        if st.kind == "import" and st.s == "from":
            st.kids = [a for a in st.kids if a.kind != "alias" or a.s not in funcs or bare[a.s] > 0 or len(a.kids) != 2 or a.kids[1].s != "tempfile"]
    n.kids = [st for st in n.kids if st.kind != "import" or st.s != "from" or len(st.kids) > 0]
    at = 1 if len(n.kids) > 0 and n.kids[0].kind == "expr" and n.kids[0].kids[0].kind == "str" else 0
    while at < len(n.kids) and n.kids[at].kind == "import" and n.kids[at].s == "from" and all([a.kind == "alias" and len(a.kids) == 2 and a.kids[0].s.startswith("__future__.") for a in n.kids[at].kids]):
        at += 1
    first = min([used[k] for k in used])
    files = [k for k in TEMPCALLS if k in used and k != "_pys_tempfile_TemporaryDirectory"]
    src = "from _pystachy_tempfile import " + ", ".join([TEMPCALLS[k] + " as " + k for k in files]) + "\n" if len(files) > 0 else ""
    if "_pys_tempfile_TemporaryDirectory" in used:
        src += "from _pystachy_tempdir import TemporaryDirectory as _pys_tempfile_TemporaryDirectory\n"
    n.kids = n.kids[:at] + Parser(Lexer(src, first).file()).module().kids + n.kids[at:]


def bytearray_import(n: Node) -> None:
    # module body n whose code may read the builtin name bytearray (analysis.module_reads: nothing
    # at the module's top level binds it): the class is lib/_pystachy_bytearray.py's, which the
    # module imports after its docstring and __future__ imports, as if it had written the import.
    # A function's own bytearray hides it there, as it hides the builtin
    if not module_reads(n, "bytearray"):
        return
    at = 1 if len(n.kids) > 0 and n.kids[0].kind == "expr" and n.kids[0].kids[0].kind == "str" else 0
    while at < len(n.kids) and n.kids[at].kind == "import" and n.kids[at].s == "from" and all([a.kind == "alias" and len(a.kids) == 2 and a.kids[0].s.startswith("__future__.") for a in n.kids[at].kids]):
        at += 1
    line = n.kids[at].line if at < len(n.kids) else n.line
    src = "from " + BYTEARRAYS + " import bytearray\n"
    n.kids = n.kids[:at] + [Parser(Lexer(src, line).file()).module().kids[0]] + n.kids[at:]


def imports_datetime(n: Node) -> bool:
    # (strptime_import) does tree n import the datetime module anywhere (import datetime, import
    # datetime as d, from datetime import datetime)?
    if n.kind == "import":
        for a in n.kids:
            if a.kind == "alias" and len(a.kids) > 0 and ((n.s == "" and a.kids[0].s == "datetime") or (n.s == "from" and len(a.kids) == 2 and a.kids[1].s == "datetime")):
                return True
        return False
    for k in n.kids:
        if imports_datetime(k):
            return True
    return False


def reads_strptime(n: Node) -> bool:
    # (strptime_import) does tree n read an attribute named strptime (datetime.strptime, d.strptime)?
    if n.kind == "attr" and n.s == "strptime":
        return True
    for k in n.kids:
        if reads_strptime(k):
            return True
    return False


def strptime_import(n: Node) -> None:
    # module body n that imports datetime and reads an attribute named strptime: the module imports
    # lib/_strptime.py, after its docstring and __future__ imports, under a name of the compiler's
    # (_pys_strptime), so that the import of _strptime in lib/datetime.py's datetime.strptime(), a
    # function's, finds the module loaded, as an import in a function must (CPython imports it at
    # the first call, which runs no code of the program's: _strptime imports only library modules)
    if not imports_datetime(n) or not reads_strptime(n):
        return
    at = 1 if len(n.kids) > 0 and n.kids[0].kind == "expr" and n.kids[0].kids[0].kind == "str" else 0
    while at < len(n.kids) and n.kids[at].kind == "import" and n.kids[at].s == "from" and all([a.kind == "alias" and len(a.kids) == 2 and a.kids[0].s.startswith("__future__.") for a in n.kids[at].kids]):
        at += 1
    line = n.kids[at].line if at < len(n.kids) else n.line
    src = "import _strptime as _pys_strptime\n"
    n.kids = n.kids[:at] + [Parser(Lexer(src, line).file()).module().kids[0]] + n.kids[at:]


def os_stat_name(n: Node, mods: dict[str, bool], funcs: dict[str, str]) -> str:
    # (os_stat_calls) the OSSTATS name for call n of the builtin os's stat() or lstat() through a name
    # of mods (os.stat(...)) or funcs (bound by from os import stat), without a star argument or a
    # keyword other than path and follow_symlinks (dir_fd stays os's, which the compiler rejects); else ""
    if n.kind != "call" or len(n.kids) == 0:
        return ""
    f = n.kids[0]
    what = ""
    if f.kind == "attr" and len(f.kids) == 1 and f.kids[0].kind == "name" and f.kids[0].s in mods:
        what = f.s
    elif f.kind == "name" and f.s in funcs:
        what = funcs[f.s]
    if what != "stat" and what != "lstat":
        return ""
    for a in n.kids[1:]:
        if a.kind == "starred" or a.kind == "dstar" or (a.kind == "kw" and a.s != "path" and a.s != "follow_symlinks"):
            return ""
    return "_pys_os_" + what


def os_stat_sites(n: Node, mods: dict[str, bool], funcs: dict[str, str], sites: list[Node]) -> None:
    # (os_stat_calls) the calls in tree n that os_stat_name() names
    for k in n.kids:
        os_stat_sites(k, mods, funcs, sites)
    if os_stat_name(n, mods, funcs) != "":
        sites.append(n)


def os_stat_result_ref(n: Node, mods: dict[str, bool], funcs: dict[str, str]) -> bool:
    # (os_stat_calls) whether n reads the builtin os's stat_result: os.stat_result through a name of
    # mods, or a name of funcs that from os import stat_result binds
    if n.kind == "attr" and n.s == "stat_result" and len(n.kids) == 1 and n.kids[0].kind == "name" and n.kids[0].s in mods:
        return True
    return n.kind == "name" and n.s in funcs and funcs[n.s] == "stat_result"


def os_stat_result_refs(n: Node, mods: dict[str, bool], funcs: dict[str, str], refs: list[Node]) -> None:
    # (os_stat_result_sites) the reads of os's stat_result in annotation n
    if os_stat_result_ref(n, mods, funcs):
        refs.append(n)
        return
    for k in n.kids:
        os_stat_result_refs(k, mods, funcs, refs)


def os_stat_result_sites(n: Node, mods: dict[str, bool], funcs: dict[str, str], refs: list[Node]) -> None:
    # (os_stat_calls) the reads of os's stat_result in tree n where CPython's is a class that nothing
    # calls, subclasses or reads an attribute of: in a def's annotations and an annotated
    # assignment's, and as the second argument of isinstance() and issubclass() (or in its tuple)
    if n.kind == "def":
        for prm in n.kids[0].kids:
            os_stat_result_refs(prm.kids[0], mods, funcs, refs)
        os_stat_result_refs(n.kids[1], mods, funcs, refs)
    elif n.kind == "annassign" and len(n.kids) > 1:
        os_stat_result_refs(n.kids[1], mods, funcs, refs)
    elif (n.kind == "call" and len(n.kids) == 3 and n.kids[0].kind == "name" and (n.kids[0].s == "isinstance" or n.kids[0].s == "issubclass")
          and n.kids[1].kind not in ["kw", "starred", "dstar"] and n.kids[2].kind not in ["kw", "starred", "dstar"]):
        second = n.kids[2]
        for e in second.kids if second.kind == "tuple" else [second]:
            if os_stat_result_ref(e, mods, funcs):
                refs.append(e)
    for k in n.kids:
        os_stat_result_sites(k, mods, funcs, refs)


def os_stat_calls(n: Node) -> None:
    # the calls of the builtin os's stat() and lstat() in module body n, a module of the program's
    # (lib's, whose genericpath and posixpath call them in functions that programs using those
    # modules do not compile, keep os's), through a name that only top-level imports bind (import
    # os, import os.path, import os as o, from os import stat as s):
    # each is made a call of the OSSTATS name for its function, lib/_pystachy_osstat.py's, and each read
    # of os.stat_result as a class (os_stat_result_sites) that name for the class, imported
    # after the module's docstring and __future__ imports; a from import whose name is only called so
    # drops it. Another use stays os's, which the compiler rejects as before
    mods: dict[str, bool] = {}
    funcs: dict[str, str] = {}
    imports: dict[str, int] = {}  # (how many import statements bind each name so)
    for st in n.kids:
        for a in st.kids if st.kind == "import" else NOKIDS:
            if a.kind != "alias" or len(a.kids) != 2:
                continue
            mod = st.s == "" and (a.kids[1].s == "os" or (a.s == "os" and a.kids[1].s.startswith("os.")))
            fn = st.s == "from" and a.kids[1].s == "os" and (a.kids[0].s == "os.stat" or a.kids[0].s == "os.lstat" or a.kids[0].s == "os.stat_result")
            if not mod and not fn:
                continue
            imports[a.s] = (imports[a.s] if a.s in imports else 0) + 1
            if mod:
                mods[a.s] = True
            else:
                funcs[a.s] = a.kids[0].s[len("os."):]
    for nm in list(imports):
        if bind_count(n.kids, nm) != 2 * imports[nm] or local_binds(n, nm) or (nm in mods and nm in funcs):
            if nm in mods:
                del mods[nm]
            if nm in funcs:
                del funcs[nm]
    if len(mods) == 0 and len(funcs) == 0:
        return
    sites: list[Node] = []
    os_stat_sites(n, mods, funcs, sites)
    refs: list[Node] = []
    os_stat_result_sites(n, mods, funcs, refs)
    for nm in list(funcs):
        made = len([c for c in sites if c.kids[0].kind == "name" and c.kids[0].s == nm]) + len([r for r in refs if r.kind == "name" and r.s == nm])
        if name_reads(n, nm) != made:
            del funcs[nm]  # (named other than by a call that can be made or as a class: os's name, rejected as before)
    sites = [c for c in sites if c.kids[0].kind == "attr" or c.kids[0].s in funcs]
    refs = [r for r in refs if r.kind == "attr" or r.s in funcs]
    if len(sites) == 0 and len(refs) == 0:
        return
    used: dict[str, int] = {}
    for c in sites:
        name = os_stat_name(c, mods, funcs)
        c.kids[0] = mk("name", name, c.kids[0].line, [])
        if name not in used or c.line < used[name]:
            used[name] = c.line
    for r in refs:
        # (a class, os.stat_result: lib/_pystachy_osstat.py's, the name of r's node in place)
        r.kind = "name"
        r.s = "_pys_os_stat_result"
        r.kids = []
        if r.s not in used or r.line < used[r.s]:
            used[r.s] = r.line
    for st in n.kids:
        if st.kind == "import" and st.s == "from":
            st.kids = [a for a in st.kids if a.kind != "alias" or a.s not in funcs or len(a.kids) != 2 or a.kids[1].s != "os"]
    n.kids = [st for st in n.kids if st.kind != "import" or st.s != "from" or len(st.kids) > 0]
    at = 1 if len(n.kids) > 0 and n.kids[0].kind == "expr" and n.kids[0].kids[0].kind == "str" else 0
    while at < len(n.kids) and n.kids[at].kind == "import" and n.kids[at].s == "from" and all([a.kind == "alias" and len(a.kids) == 2 and a.kids[0].s.startswith("__future__.") for a in n.kids[at].kids]):
        at += 1
    first = min([used[k] for k in used])
    src = "from _pystachy_osstat import " + ", ".join([OSSTATS[k] + " as " + k for k in OSSTATS if k in used]) + "\n"
    n.kids = n.kids[:at] + [Parser(Lexer(src, first).file()).module().kids[0]] + n.kids[at:]


def import_family(n: Node, fam: dict[str, bool]) -> bool:
    # the names in code n that may name a subclass of ImportError (#1504), added to fam (which holds
    # ImportError, ModuleNotFoundError and the names found so far): a class one of whose bases is
    # such a name (or a module's attribute: errors.Missing), and a name assigned one (E = Missing);
    # True if it added one
    more = False
    if n.kind == "subclass" and n.s not in fam:
        for b in n.kids[1:]:
            if (b.kind == "name" or b.kind == "attr") and last_name(b.s) in fam:
                fam[n.s] = True
                more = True
                break
    if n.kind == "assign" and (n.kids[-1].kind == "name" or n.kids[-1].kind == "attr") and last_name(n.kids[-1].s) in fam:
        for t in n.kids[:-1]:
            if t.kind == "name" and t.s not in fam:
                fam[t.s] = True
                more = True
    for k in n.kids:
        more = import_family(k, fam) or more
    return more


def still(n: Node) -> bool:
    # does code n, which raises_in() finds calls nothing, also hold no call (of a builtin), attribute
    # read, raise or import: not in a function's body, nor in the annotations raises_in() passes over
    k = n.kind
    if k == "call" or k == "attr" or k == "raise" or k == "import" or k == "uimport" or k == "badimport" or k == "guard":
        return False
    for i in range(len(n.kids)):
        if (k == "def" and (i == 1 or i == 2)) or (k == "annassign" and i == 1) or (k.endswith("param") and i == 0):
            continue
        if not still(n.kids[i]):
            return False
    return True


def last_name(s: str) -> str:
    # a name without its module (errors$Missing, errors.Missing: Missing)
    return s[max(s.rfind("$"), s.rfind(".")) + 1 :]


def ascii_ident(s: str) -> bool:
    # is ASCII string s an identifier, as str.isidentifier() tells
    for i in range(len(s)):
        c = s[i]
        if not (c == "_" or ("a" <= c and c <= "z") or ("A" <= c and c <= "Z") or (i > 0 and "0" <= c and c <= "9")):
            return False
    return s != ""


class LoadedTables:
    # the file-index tables Loader.program builds with a program: an inference attempt that reuses
    # the load starts from them again (driver.compile_program), as one that loads again would
    def __init__(self) -> None:
        self.files: list[str] = []
        self.enums: dict[int, str] = {}
        self.nested: dict[int, list[str]] = {}
        self.localwhy: dict[int, str] = {}
        self.multirun: dict[str, str] = {}
        self.localraise: dict[int, bool] = {}
        self.ordered: dict[int, str] = {}
        self.dynfiles: dict[int, bool] = {}
        self.staticfiles: dict[int, bool] = {}
        self.intfiles: dict[int, bool] = {}
        self.intspans: list[list[int]] = []


def loaded_tables() -> LoadedTables:
    t = LoadedTables()
    t.files = FILES.copy()
    t.enums = ENUMCLASSES.copy()
    t.nested = NESTED.copy()
    t.localwhy = LOCALWHY.copy()
    t.multirun = MULTIRUN.copy()
    t.localraise = LOCALRAISE.copy()
    t.ordered = ORDERED.copy()
    t.dynfiles = DYNFILES.copy()
    t.staticfiles = STATICFILES.copy()
    t.intfiles = INTFILES.copy()
    t.intspans = INTSPANS.copy()
    return t


def restore_tables(t: LoadedTables) -> None:
    FILES.clear()
    FILES.extend(t.files)
    ENUMCLASSES.clear()
    ENUMCLASSES.update(t.enums)
    NESTED.clear()
    NESTED.update(t.nested)
    LOCALWHY.clear()
    LOCALWHY.update(t.localwhy)
    MULTIRUN.clear()
    MULTIRUN.update(t.multirun)
    LOCALRAISE.clear()
    LOCALRAISE.update(t.localraise)
    ORDERED.clear()
    ORDERED.update(t.ordered)
    DYNFILES.clear()
    DYNFILES.update(t.dynfiles)
    OBJSTORE.clear()
    STATICFILES.clear()
    STATICFILES.update(t.staticfiles)
    INTFILES.clear()
    INTFILES.update(t.intfiles)
    INTSPANS.clear()
    INTSPANS.extend(t.intspans)



class Loader:
    def __init__(self, dirs: list[str]):
        self.dirs = dirs  # the module search path
        self.platform: str = PLATFORM  # the program's target; a Wasm frontend sets wasi before loading
        self.ext = ""  # pystachy ext: the main program is the extension module of this name (its __name__)
        self.rtmode = False  # runtime.py's module imports are declarations; no module code runs
        self.rtparts: dict[str, str] = {}  # (runtime.py's parts as the driver read them: include_parts)
        self.libstrptime = False  # do datetime and _strptime name lib/'s modules (strptime_import)?
        self.mods: dict[str, Mod] = {}
        self.order: list[Mod] = []  # every module after those its top-level code imports
        # imports in the functions of imported modules, resolved once all module-level imports
        # are loaded: the function may never be compiled, as CPython may never run it
        self.later: list[Node] = []
        self.laterm: list[Mod] = []
        self.laterb: list[Node] = []
        self.laterd: list[str] = []
        self.latert: list[int] = []  # (the try statements each is in: intry)
        # what the imports in a function bind (for that function only), by the def's line
        self.fks: dict[str, dict[str, str]] = {}
        self.fkline: dict[str, int] = {}  # and the line of the first import that binds each name, by "<def's line> <name>"
        self.fgl: dict[str, dict[str, bool]] = {}  # and the names its global statements declare
        self.curdef = ""  # the def whose body imports() is in
        self.fk: dict[str, str] = {}  # visible function import bindings, including enclosing functions'
        self.fkey = ""  # and its def's line
        self.fkowner: dict[str, str] = {}  # the def whose import binds each visible name (closures inherit them)
        # The try statements imports() is in; module import bindings and function imports in try
        # statements ("<module> <def line, or empty> <name>"), each with its flag (import_binds(),
        # checked by Node.mchk); and the names function imports outside try statements bind
        self.intry = 0
        self.optry = False  # (in the body of one whose clauses may catch ImportError: not an optional import)
        self.fragile: dict[str, str] = {}
        self.caught_imports: list[str] = []  # module imports hidden by enclosing except ... as clauses
        self.solid: dict[str, bool] = {}
        self.first_import: dict[str, bool] = {}  # first local import site's need for a binding flag
        self.gvisit: dict[str, bool] = {}  # the classes generic_class is deciding: a recursion guard
        # the submodules that imports in try statements run, which their package has as an attribute
        # only once an import of them has run to its end (Gen.modchk), and the reads through such an
        # attribute that qmod() found in the expression being qualified (Node.mchk)
        self.trysubs: dict[str, bool] = {}
        self.subchk: list[str] = []
        # the submodules that the imports at the top level of the module being qualified, before
        # the statement being qualified, have run to their end (qstmts(), surely_ended())
        self.qended: dict[str, bool] = {}
        self.parsed: dict[str, Node] = {}  # each module file, parsed once (by "<its package>:<path>")
        # and what its code binds, surely and maybe, as scan() finds it before it is loaded
        self.rawbound: dict[str, dict[str, bool]] = {}
        # and those of the code of the module whose code is being simplified, up to statement ownpos
        self.ownkids: list[Node] = []
        self.ownpos = 0
        self.ownsure: dict[str, bool] = {}
        self.ownmaybe: dict[str, bool] = {}
        self.rawsure: dict[str, dict[str, bool]] = {}
        self.failc: dict[str, str] = {}  # what init_fails() found for a module not loaded yet
        self.missc: dict[str, str] = {}  # and the module that is not found, where its import of one fails
        self.scanning: dict[str, bool] = {}  # the modules init_fails() is looking at
        # the index of the top-level statement whose code simplify() or init_raise() is in, -1 in a
        # function, and whether simplify() is in a class body there
        self.pos = -1
        self.incls = False
        # the names that the top-level code imports() is in has surely bound by then, and those it
        # may have bound (for take())
        self.sure: dict[str, bool] = {}
        self.maybe: dict[str, bool] = {}
        # each optional import that optional() decided: s is the module whose import fails, if its
        # code raises ImportError, and the kids are the other modules whose code runs in the try;
        # with the module it is in, and the other statements that run in the try (checked by guarded())
        self.sites: list[Node] = []
        self.sitem: list[Mod] = []
        self.siterest: list[Node] = []
        # and each one's try statement, its key (its file and line) where all its imports succeed,
        # else "", and where it is (1 module code, 0 a function, -1 a class body): the optional
        # imports whose statements after the imports keep the except clauses at run time, by key,
        # each with how many of those statements run before its try statement, as an earlier load
        # found them (keep_site(), #1504), or -1 where the imports keep them too (circ_raises(),
        # #1398), unless nokeep (the compilation that kept them failed: driver.compile_program),
        # and those this load finds
        self.sitetry: list[Node] = []
        self.sitekey: list[str] = []
        self.sitetop: list[int] = []
        self.keeps: dict[str, int] = {}
        self.nokeep = False
        self.newkeeps: dict[str, int] = {}
        self.formats = False  # (whether to load lib's formatter of run-time formats: Facts.formats)
        # what raises() found for a module, where that does not depend on the modules whose code was
        # running (rcyc: a result that did); the function fn_raises() found, "?" before it looks
        self.rmemo: dict[str, int] = {}
        self.rcyc = False
        self.fn = "?"
        # each from-import of a name a package binds itself (take()), with the bindings it went to,
        # for submodules(): s is the name bound, the kids the package, the name and the copy if any
        self.taken: list[Node] = []
        self.takek: list[dict[str, str]] = []
        # each from-import of a variable (take()), with the bindings it went to, for late_takes(): s
        # is the name bound, the kids the module, the name, the copy, what bound the name before (but
        # another from-import of a variable), where ("@" and the module, or the function) and the line
        # its module's code was at (Mod.at, 0 once done), and the import's try depth. vtakem:
        # destination modules; vtook: names only such imports bound so far
        self.vtaken: list[Node] = []
        self.vtakek: list[dict[str, str]] = []
        self.vtakem: list[Mod] = []
        self.vtook: dict[str, bool] = {}
        # the modules whose code takes a function, class or variable by a from-import while the code
        # of the module that binds it runs an import above the statement that does (early_take(), #1398)
        self.early: dict[str, bool] = {}
        self.aliased: dict[str, Node] = {}  # assignment/type alias statements, by "<module> <name>"
        self.newtypes: dict[str, bool] = {}  # the qualified names that N = NewType("N", T) binds (newtype): type aliases that code may call
        # each star import of a package without __all__, with the module it is in (submodules())
        self.stars: list[Node] = []
        self.starm: list[Mod] = []
        self.qdef = False  # is qstmts() in a function
        # the type parameters of the generic classes and defs (class C[T], def f[T]) it is in, by
        # name: the names of their own that they are qualified to (class$$T or
        # def$$source-location$$T, unlike any other). A key prefixed by a space maps an original private spelling to its
        # lexical name, only for quoted annotations; qexpr never consults these aliases.
        self.qren: dict[str, str] = {}
        self.sigtps: list[str] = []  # the type parameters of the def whose signature is being qualified, which qren names only in its body
        # the function simplify() is in (own_specials()), and the names that its own imports which
        # special_import() recognizes have surely bound where simplify() is
        self.fs = Mod("", "", "")
        self.fsure: dict[str, bool] = {}
        self.inann = False  # (qualifying an annotation: Mod.tkinds binds names too, see kind())
        self.unsure: dict[str, dict[str, bool]] = {}  # what the defs and generator expressions in each def read before an import of it surely ran (import_reads())
        self.checked: dict[str, dict[str, bool]] = {}  # what each def itself reads so: its imports set a flag, which its reads check
        self.lazyann = False  # the module deftime() walks imports annotations from __future__
        self.tpnames: dict[str, bool] = {}  # the type parameters (def f[T], class C[T]) around what it reads
        self.called = 0  # and its code may have called a function by now (1), or imported a module (2)
        self.dm = Mod("", "", "")  # (that module)
        self.bdecos: dict[int, bool] = {}  # the decorators, by line, that surely name a builtin
        # the names of dm's code that deftime() has seen bound to a class without bases, decorators
        # or __class_getitem__ (a type, which CPython cannot subscript) and not bound again since
        self.known: dict[str, bool] = {}
        # the module-level statements name.__doc__ = ... that simplify() dropped, each a "docset"
        # node, with its module
        self.docsets: list[Node] = []
        self.docsetm: list[Mod] = []

    def program(self, path: str, src: str) -> list[Mod]:
        # the main program and the modules it imports, in the order their code may first run.
        # A program owns one file-index space, including its dynamic-Any opt-ins.
        # Rebuild both on every load (also runtime.py and restarted/hosted compilations):
        # the main parser starts at file zero, and old opt-ins must not apply to new files.
        program_cache.track_source(path, src)
        FILES.clear()
        ENUMCLASSES.clear()
        NESTED.clear()
        LOCALWHY.clear()
        MULTIRUN.clear()
        LOCALRAISE.clear()
        ORDERED.clear()
        DYNFILES.clear()
        OBJSTORE.clear()
        STATICFILES.clear()
        INTFILES.clear()
        INTSPANS.clear()
        m = Mod("", path, "")
        self.pragmas(src, len(FILES), 1, path)
        FILES.append(path)
        m.body = self.parse_source(src, 1)
        if self.rtmode:
            self.include_parts(m.body, path, src)
        tb_import(m.body)
        tempfile_calls(m.body)
        os_stat_calls(m.body)
        binary_opens(m.body)
        self.libstrptime = not self.rtmode and len(self.dirs) > 0 and self.lib_module("datetime") and self.lib_module("_strptime")
        if not self.rtmode and len(self.dirs) > 0:
            bytearray_import(m.body)
        if self.libstrptime:
            strptime_import(m.body)
        import_module_calls(m.body, "")
        assumed = local_classes(m.body)
        nested_classes(m.body)
        cm_methods(m.body, cm_names(m.body))
        functools_classes(m.body, functools_names(m.body))
        enum_classes(m.body, enum_names(m.body))
        abc_classes(m.body, abc_names(m.body))
        self.argparse(m.body)
        self.ctypes(m.body)
        self.prescan(m)
        self.simplify(m, m.body, {})
        self.docstring(m)
        self.bindings(m)
        self.sure = m.sure
        self.maybe = m.maybe
        self.imports(m, m.body, False)
        self.namedtuples(m)
        self.order.append(m)
        for i in range(len(self.later)):
            st = self.later[i]
            self.curdef = self.laterd[i]
            self.intry = self.latert[i]
            out: list[Node] = []
            if self.loaded(self.laterm[i], st):
                self.import_stmt(self.laterm[i], st, True, out)
            else:
                for a in st.kids:
                    p = a.kids[1].s if not st.s.startswith("from.") else self.relative(self.laterm[i], st.s, a.kids[1].s, st.line)
                    msg = f"importing module '{p}' in a function of module '{self.laterm[i].name}' is not supported: the program's module-level code does not import it"
                    if p in self.mods and st.s.startswith("from"):
                        xn = a.kids[0].s[a.kids[0].s.rfind(".") + 1 :]
                        msg = f"cannot import name '{xn}' from '{p}'"
                    out.append(mk("badimport", msg, st.line, []))
                    self.bind(self.laterm[i], a.s, "x:" + msg, True, st.line)
            b = self.laterb[i]
            for j in range(len(b.kids)):
                if b.kids[j] is st:
                    b.kids = b.kids[:j] + out + b.kids[j + 1 :]
                    break
        self.intry = 0
        for x in self.order:
            # (local_classes assumed that the main program's own call runs each such method once:
            # another module may call it through its name, or import the main program's module)
            if x is m or len(assumed) == 0:
                continue
            for nm in assumed:
                if names_name(x.body, nm) or attr_named(x.body, nm):
                    fail(f"the class statements in method {nm}() are not supported: module {x.name} may call a method named {nm}, which then runs more than once", m.body.line)
            if names_name(x.body, "__main__"):
                fail(f"the class statements in functions of the main program are not supported: module {x.name} may import it", m.body.line)
        # (each module that uses one of these modules of lib's depends on it as on an import: Mod.deps)
        users = [x for x in self.order if range_values(x.body, 0) and module_reads(x.body, "range")] if not self.rtmode and len(self.dirs) > 0 and RANGES not in self.mods else []
        if len(users) > 0:
            # range() as a value is an object of lib's class, whose module nothing imports: loaded
            # for a program that may use one (where a loop or a consumer takes the numbers at once,
            # the compiler steps through range(...) itself; the class's methods are compiled only
            # if the program calls them)
            self.load(RANGES, self.dirs[-1] + "/" + RANGES + ".py", "")
            self.order = [self.order[-1]] + self.order[:-1]
            for x in users:
                x.deps[RANGES] = True
        if self.formats and not self.rtmode and len(self.dirs) > 0 and FORMATS not in self.mods:
            # str.format() of a format computed at run time, which an attempt found (Facts.formats):
            # lib's formatter, whose module nothing imports (as range's)
            users = [x for x in self.order]
            self.load(FORMATS, self.dirs[-1] + "/" + FORMATS + ".py", "")
            self.order = [self.order[-1]] + self.order[:-1]
            for x in users:
                x.deps[FORMATS] = True
        users = [x for x in self.order if zip_packs(x.body) and module_reads(x.body, "zip")] if not self.rtmode and len(self.dirs) > 0 and ZIPS not in self.mods else []
        if len(users) > 0:
            # zip(*rows) of a run-time number of iterables is lib's generator, whose module nothing
            # imports (as range's)
            self.load(ZIPS, self.dirs[-1] + "/" + ZIPS + ".py", "")
            self.order = [self.order[-1]] + self.order[:-1]
            for x in users:
                x.deps[ZIPS] = True
        users = [x for x in self.order if object_values(x.body) and module_reads(x.body, "object")] if not self.rtmode and len(self.dirs) > 0 and OBJECTS not in self.mods else []
        if len(users) > 0:
            # object() makes an object of lib's class, whose module nothing imports (as range's)
            self.load(OBJECTS, self.dirs[-1] + "/" + OBJECTS + ".py", "")
            self.order = [self.order[-1]] + self.order[:-1]
            for x in users:
                x.deps[OBJECTS] = True
        users = [x for x in self.order if complex_values(x.body, False)] if not self.rtmode and len(self.dirs) > 0 and COMPLEXS not in self.mods else []
        if len(users) > 0:
            # an imaginary literal, complex() and the arithmetic of complex numbers make objects of
            # lib's class, whose module nothing imports (as range's)
            self.load(COMPLEXS, self.dirs[-1] + "/" + COMPLEXS + ".py", "")
            self.order = [self.order[-1]] + self.order[:-1]
            for x in users:
                x.deps[COMPLEXS] = True
        far = iter_names([x.body for x in self.order]) if ITERFIELDS[0] == 2 else []
        users = [x for x in self.order if module_reads(x.body, "iter") or protocol_iterates(x.body) or (ITERFIELDS[0] == 2 and iter_fields(x.body, far))] if not self.rtmode and len(self.dirs) > 0 and ITERS not in self.mods else []
        if len(users) > 0:
            # iter() makes iterator objects of builtin containers: of lib's classes, whose module
            # nothing imports (it imports nothing either, so it comes first). A Protocol that
            # iterates calls it in its tables (interfaces.py), as a class's Iterable field that
            # is a stored interface does (diagnostics.ITERFIELDS)
            self.load(ITERS, self.dirs[-1] + "/" + ITERS + ".py", "")
            self.order = [self.order[-1]] + self.order[:-1]
            for x in users:
                x.deps[ITERS] = True
        dyn = [FILES[k][2:] if FILES[k].startswith("./") else FILES[k] for k in DYNFILES if k < len(FILES)]
        users = [x for x in self.order if (x.path[2:] if x.path.startswith("./") else x.path) in dyn and percent_values(x.body)] if not self.rtmode and len(self.dirs) > 0 and PERCENT not in self.mods else []
        if len(users) > 0:
            # % of an Any value, or of a format only the run time knows, in a module that compiles
            # Any as dynamic values: lib's printf-style formatting (dyn_percent), whose module
            # nothing imports where logging does not (as range's)
            self.load(PERCENT, self.dirs[-1] + "/" + PERCENT + ".py", "")
            self.order = [self.order[-1]] + self.order[:-1]
            for x in users:
                x.deps[PERCENT] = True
        if not self.rtmode and len(self.dirs) > 0 and JSONANY not in self.mods and "json" in self.mods and self.mods["json"].path == self.dirs[-1] + "/json.py" and len(DYNFILES) > 0:
            # json.loads() and json.dumps() of Any values (#779), which the compiler calls in the
            # modules that compile Any as dynamic values (Gen.json_any): lib's, whose module nothing
            # imports, after lib's json, whose parser it uses (a program's own json.py keeps its
            # functions: json_any finds no helper to call)
            jm = self.load(JSONANY, self.dirs[-1] + "/" + JSONANY + ".py", "")
            at = 0
            while self.order[at] is not self.mods["json"]:
                at += 1
            self.order = self.order[: at + 1] + [jm] + self.order[at + 1 : -1]
        self.guarded()
        self.submodules()
        more = True
        while more:
            # (until no from-import of an alias is left to make one, nor an alias of a module's
            # attribute: an alias may be of one)
            made = False
            for x in self.order:
                made = self.late_aliases(x) or made
            more = self.late_takes(False) or made
        self.late_takes(True)
        for i in range(len(self.vtaken)):
            n = self.vtaken[i]
            if n.kids[2].kind == "bound" and not n.kids[4].s.startswith("@"):
                # Alias discovery may visit imports out of order. The first lexical binding
                # determines whether every successful import must set a local flag.
                key = f"{self.vtakem[i].name} {n.kids[4].s} {n.s}"
                if self.first_import[key]:
                    self.fragile[key] = n.s
                else:
                    self.fragile.pop(key, "")
        for x in self.order if not self.rtmode else []:
            for nm in x.kinds:
                if x.kinds[nm].startswith("a:") and x.name + " " + nm in self.aliased:
                    self.fragile[f"{x.name}  {nm}"] = x.q + nm
        self.doccycles()
        self.type_only()  # (the names that if TYPE_CHECKING: imports bind for annotations)
        for x in self.order:
            self.lazyann = False
            self.called = 0
            self.dm = x
            self.known = {}
            env: list[dict[str, bool]] = [{}, {}, {}, {}]  # (a package binds __path__, annotations __annotations__)
            mark((["__path__"] if x.pdir != "" else []) + (["__annotations__"] if has_kind(x.body, "annassign") else []), env[0], env[1], [])
            self.deftime(x, x.body.kids, env, "", [], True)
            x.lazyann = self.lazyann
        for i in range(len(self.docsets)):
            k = self.docsetm[i].kinds.get(self.docsets[i].s, "")
            if k.startswith("m:"):
                fail(f"assigning the __doc__ of module '{k[2:]}' is not supported", self.docsets[i].line)
        for x in self.order:
            self.singletons(x)
            self.qended = {}
            self.qstmts(x, x.body.kids, {}, False)
        self.qended = {}
        return self.order

    def singletons(self, m: Mod) -> None:
        # class C: ... directly followed by C = C() at module level (a singleton, as enum's
        # _not_given): from then on C is a variable, the instance (its kind), and the class, which
        # only that call names, is C-0, which keeps C's name (__name__, __qualname__, type(C): a
        # specialization's name is its class's so, short()). Its call runs none of the program's
        # code (no bases but object, which deftime() has dropped, decorators, __init__ or __new__),
        # which could read C still unbound
        b = m.body.kids
        for i in range(len(b) - 1):
            c = b[i]
            a = b[i + 1]
            if c.kind == "class" and len(c.kids) == 1 and a.kind == "assign" and len(a.kids) == 2 and a.kids[0].kind == "name" and a.kids[0].s == c.s and a.kids[1].kind == "call" and len(a.kids[1].kids) == 1 and a.kids[1].kids[0].kind == "name" and a.kids[1].kids[0].s == c.s:
                own = top_bindings(c.kids[0].kids)
                if "__init__" not in own and "__new__" not in own:
                    c.s = m.q + c.s + "-0"  # (qualified: qname() keeps it)
                    a.kids[1].kids[0].s = c.s

    def docstring(self, m: Mod) -> None:
        # m's __doc__ (Mod.doc): its docstring, a string literal alone in its first statement, as
        # CPython 3.13's compiler cleans it; else None. Where m's code binds __doc__ itself (what
        # simplify() left of it), it is a variable, which CPython's code assigns the docstring (or
        # None) before its first statement. So does a statement put after the docstring and the
        # from __future__ imports here, unless the first statement that names __doc__ binds it
        # before a user import can expose this module (and its value does not read it).
        # With a docstring, __doc__ = <docstring>; without one,
        # __doc__: str | None = None, where that statement is no def or class (one of whose
        # functions reads it: such a read before m's code binds it raises NameError)
        b = m.body
        if b.s == "doc" and b.kids[0].kind == "expr" and b.kids[0].kids[0].kind == "str":
            m.doc = mk("str", clean_doc(b.kids[0].kids[0].s), b.kids[0].line, [])
        if "__doc__" not in rebound(b.kids, True):
            return
        at = del_line(b, "__doc__", False)
        if at > 0:
            fail("deleting the module's __doc__ is not supported (CPython's code then reads builtins.__doc__)", at)
        i = 1 if b.s == "doc" else 0
        while i < len(b.kids) and b.kids[i].kind == "import" and b.kids[i].s == "from" and b.kids[i].kids[0].kids[1].s == "__future__":
            i += 1
        j = i
        while j < len(b.kids) and (not names_name(b.kids[j], "__doc__") or (b.kids[j].kind == "annassign" and len(b.kids[j].kids) == 2)):
            j += 1  # (__doc__: str neither binds nor reads it)
        if j == len(b.kids):
            return
        first = b.kids[j]
        direct = binds_first(first, "__doc__")
        exposed = imports_user(mk("block", "", first.line, b.kids[i : j + 1]))
        if (direct and not exposed) or (m.doc.kind != "str" and (first.kind == "def" or first.kind == "class" or first.kind == "subclass")):
            return
        line = b.kids[i].line
        v = mk(m.doc.kind, m.doc.s, line, [])
        ann = mk("name", "str", line, [])
        hasann = False
        for st in b.kids[i : j + 1]:
            if st.kind == "annassign" and st.kids[0].kind == "name" and st.kids[0].s == "__doc__":
                ann = clone(st.kids[1])
                hasann = True
        if m.doc.kind == "str":
            b.kids.insert(i, mk("assign", "doccycle" if direct else "", line, [mk("name", "__doc__", line, []), v]))
        elif direct and first.kind == "assign" and not hasann:
            # Infer the optional type from its later value in the owning module's frame before
            # a circular importer compiles; no frontend type guess is needed.
            b.kids.insert(i, mk("assign", "doccycle", line, [mk("name", "__doc__", line, []), v]))
        else:
            t = mk("binop", "|", line, [ann, mk("None", "", line, [])])
            b.kids.insert(i, mk("annassign", "doccycle" if direct else "docinit", line, [mk("name", "__doc__", line, []), t, v]))

    def doccycles(self) -> None:
        # A direct rebinding needs the initial __doc__ only if a preceding import can observe
        # it through a cycle. Drop the provisional assignment otherwise, retaining support for
        # a different type after an unrelated import. The resolved imports are available now;
        # imports_mod also follows imported functions conservatively.
        for m in self.order:
            for i in range(len(m.body.kids)):
                st = m.body.kids[i]
                if (st.kind == "assign" or st.kind == "annassign") and st.s == "doccycle":
                    j = i + 1
                    while j < len(m.body.kids) and (not names_name(m.body.kids[j], "__doc__") or (m.body.kids[j].kind == "annassign" and len(m.body.kids[j].kids) == 2)):
                        j += 1
                    prefix = mk("block", "", st.line, m.body.kids[i + 1 : j + 1])
                    if not self.imports_mod(prefix, m.name, {}, True):
                        m.body.kids = m.body.kids[:i] + m.body.kids[i + 1 :]
                    elif m.doc.kind != "str":
                        # An annotation, with or without a value, describes the same storage as
                        # the implicit initial None; preserve its check on the later value.
                        for a in m.body.kids[i + 1 : j + 1]:
                            if a.kind == "annassign" and a.kids[0].kind == "name" and a.kids[0].s == "__doc__":
                                a.kids[1] = mk("binop", "|", a.line, [a.kids[1], mk("None", "", a.line, [])])
                        st.s = "docinit"
                    else:
                        st.s = ""
                    break

    def moddoc(self, n: Node, t: Mod) -> None:
        # n, a read of module t's __doc__ where t's code binds none, becomes that constant
        n.kind = t.doc.kind
        n.s = t.doc.s
        n.kids = []

    def loaded(self, m: Mod, st: Node) -> bool:
        # are the user modules import statement st names (and from-imported submodules) loaded
        for a in st.kids:
            p = a.kids[1].s
            if st.s.startswith("from."):
                p = self.relative(m, st.s, p, st.line)
            elif builtin_import(st, a) or p == "typing_extensions":
                continue
            elif builtin_module(p):
                p = a.kids[0].s  # (import collections.abc: the package collections)
            if p not in self.mods:
                return False
            if st.s.startswith("from") and a.s != "*":
                x = a.kids[0].s[a.kids[0].s.rfind(".") + 1 :]
                if x not in self.mods[p].kinds and p + "." + x not in self.mods and x != "__doc__":
                    return False
        return True

    def modpath(self, name: str) -> str:
        # the file module name is loaded from: NAME/__init__.py or NAME.py, the first found on the
        # module path or in the parent package, else the directories of a namespace package
        # (separated by ":"); "" if there is none
        if name in STANDINS and len(self.dirs) > 0:
            return self.dirs[-1] + "/" + STANDINS[name] + ".py"  # (lib's stand-in for a C module)
        if name in CBUILTIN:
            return ""  # a module built into CPython: no file on the path replaces it (find())
        if name == ITERS or name == RANGES or name == OBJECTS or name == COMPLEXS or name == JSONANY or name == ZIPS or name == FORMATS:
            return ""  # (iter()'s classes, range's, object's, complex's, json's of Any values and zip(*rows)'s, which no program imports: see program)
        return self.filepath(name)

    def filepath(self, name: str) -> str:
        # modpath(), also of a module built into CPython
        dirs = self.dirs
        base = name
        dot = name.rfind(".")
        if dot >= 0:
            par = self.modpath(name[:dot])
            if par.endswith("/__init__.py"):
                dirs = [par[:-12]]
            elif par != "" and not par.endswith(".py"):
                dirs = par.split(":")
            else:
                return ""
            base = name[dot + 1 :]
        for d in dirs:
            p = d + "/" + base
            if program_cache.tracked_isfile(p + "/__init__.py"):
                return p + "/__init__.py"
            if program_cache.tracked_isfile(p + ".py"):
                return p + ".py"
        # the portions of a namespace package: directories, also through symbolic links; CPython
        # ignores any other file of that name, such as a text file without the .py suffix
        found: list[str] = []
        for d in dirs:
            if program_cache.tracked_isdir(d + "/" + base):
                found.append(d + "/" + base)
        return ":".join(found)

    def find(self, name: str, line: int) -> Mod:
        # the user module called name, loaded with its parent packages unless it is already
        if name == "ffi" and line >= LINES and self.in_lib(FILES[line // LINES]):
            # (a module of Pystachy's lib/, such as pyobj, that declares C functions, and a program with an
            # ffi module of its own, which the driver lets replace the builtin one, as CPython would)
            lib = FILES[line // LINES]
            fail(f"module '{lib[lib.rfind('/') + 1 : -3]}' needs Pystachy's builtin ffi module, which the program's own {self.modpath(name)} replaces: rename that module", line)
        if name in self.mods:
            return self.mods[name]
        dot = name.rfind(".")
        if dot >= 0:
            par = self.find(name[:dot], line)
            if par.pdir == "":
                fail(f"No module named '{name}'; '{par.name}' is not a package", line)
            if name in self.mods:
                return self.mods[name]  # the package's own code imported it
        p = self.modpath(name)
        if p == "":
            # (an optional import other than try: <imports> / except ImportError:, which optional() decides)
            hint = "; an optional import is supported only as try: <imports> / except ImportError: (except clauses naming only ImportError or ModuleNotFoundError, and no finally)" if self.optry else ""
            if name in CBUILTIN and self.filepath(name) != "":
                fail(f"module '{name}' is not supported: it is built into CPython, which imports it rather than the {name} module on the module path, and Pystachy does not have it{hint}", line)
            fail(f"module '{name}' is not supported: it is not a builtin module ({', '.join([k for k in MODULES.keys() if k != 'ffi' and k != TYPESMOD and k != IOMOD])}) and there is no {name[dot + 1 :]}.py on the module path{hint}", line)
        if p.endswith("/__init__.py"):
            return self.load(name, p, p[:-12])
        if p.endswith(".py"):
            return self.load(name, p, "")
        # a namespace package: a directory without __init__.py
        m = Mod(name, "", p)
        self.mods[name] = m
        self.order.append(m)
        return m

    def load(self, name: str, path: str, pdir: str) -> Mod:
        m = Mod(name, path, pdir)
        for o in self.mods.values():
            if not o.done and o.at > 0 and o.name != "":
                m.midway[o.name] = o.at  # (its code runs this import: imports())
        self.mods[name] = m
        m.body = self.parse(path, name)
        del self.parsed[module_package(name, path) + ":" + path]  # (m rewrites its tree: the file imported under another name is parsed again)
        if name in INT_HELPERS and self.in_lib(path):
            self.int_spans(m.body.kids, INT_HELPERS[name])
        self.prescan(m)
        r: list[Node] = []
        if self.init_raise(m, m.body.kids, r, True):
            if r[0].kind == "import":
                r[0] = self.missing_import(m, r[0])
            r[0].s = "init"  # (an optional import of the module returns there instead: Gen.raise_stmt)
            m.fails = import_error(r[0].kids[0])
        self.simplify(m, m.body, {})
        self.docstring(m)
        self.bindings(m)
        sure = self.sure
        maybe = self.maybe
        self.sure = m.sure
        self.maybe = m.maybe
        self.imports(m, m.body, False)
        self.namedtuples(m)
        self.sure = sure
        self.maybe = maybe
        m.done = True
        if self.in_lib(path):
            for k in m.kinds.values():
                if k == "b:ffi" or k.startswith("b:ffi."):
                    GLUE[name] = self.public(m)
        self.order.append(m)
        return m

    def int_spans(self, body: list[Node], names: list[str]) -> None:
        # the lines of the definitions names among the top-level statements body of a module of lib/,
        # whose ints promote where a module of the program opts in (specs.INT_HELPERS): each from its
        # first line to the line before the next statement's, or to the last line of its file
        for i in range(len(body)):
            st = body[i]
            if (st.kind == "def" or st.kind == "class" or st.kind == "subclass") and st.s in names:
                last = body[i + 1].line - 1 if i + 1 < len(body) else (st.line // LINES + 1) * LINES - 1
                INTSPANS.append([st.line, last])

    def lib_module(self, name: str) -> bool:
        # does an import of name find lib/'s module: does no directory before lib/ (the last) hold
        # NAME.py or NAME/__init__.py? (A namespace directory does not hide lib/'s module.)
        for d in self.dirs[:-1]:
            if program_cache.tracked_isfile(d + "/" + name + ".py") or program_cache.tracked_isfile(d + "/" + name + "/__init__.py"):
                return False
        return True

    def in_lib(self, path: str) -> bool:
        # a file of Pystachy's own lib/ (the last directory of the module path)
        lib = self.dirs[-1] if len(self.dirs) > 0 else ""
        lib = lib[2:] if lib.startswith("./") else lib
        path = path[2:] if path.startswith("./") else path
        return lib != "" and path.startswith(lib + "/")

    def include_parts(self, body: Node, path: str, src: str) -> None:
        # runtime.py's parts (runtime_parts.py): its line `from runtime_py.NAME import *` gives
        # way to the statements of runtime_py/NAME.py, a file of its own in FILES (so that a
        # diagnostic, a traceback or a line table names it and its line), but for its docstring and
        # its imports of other parts' names, which name what the parts' one module holds anyway.
        # The text of a part is rtparts' (the driver's, as it hashed it), or its file's
        names = runtime_parts(src)
        d = path[: path.rfind("/") + 1] if "/" in path else ""
        kids: list[Node] = []
        k = 0
        for st in body.kids:
            if st.kind != "import" or st.s != "from" or len(st.kids) == 0 or not part_module(st.kids[0].kids[1].s):
                kids.append(st)
                continue
            mod = st.kids[0].kids[1].s
            if len(st.kids) != 1 or st.kids[0].s != "*" or k >= len(names) or names[k] != mod.replace(".", "/") + ".py":
                fail(f"runtime.py names each part in a line of its own, from {PARTS_DIR}.NAME import *", st.line)
            full = d + names[k]
            p = full[2:] if full.startswith("./") else full
            k += 1
            text = ""
            if full in self.rtparts:
                text = self.rtparts[full]
            else:
                try:
                    f = open(p, "r", encoding=RAW)
                    text = f.read()
                    f.close()
                except OSError:
                    fail(f"cannot read {p}, a part of the runtime that runtime.py names", st.line)
            program_cache.track_source(p, text)
            j = len(FILES)
            FILES.append(p)
            part = self.parse_source(text, j * LINES + 1)
            for i in range(len(part.kids)):
                x = part.kids[i]
                if i == 0 and part.s == "doc":
                    continue
                if x.kind == "import" and x.s == "from" and len(x.kids) > 0 and part_module(x.kids[0].kids[1].s):
                    if x.kids[0].s == "*":
                        fail("only runtime.py names the parts of the runtime", x.line)
                    if x.kids[0].kids[1].s.replace(".", "/") + ".py" not in names:
                        fail(f"{x.kids[0].kids[1].s} is no part that runtime.py names", x.line)
                    continue
                kids.append(x)
        if k != len(names):
            fail(f"runtime.py names {len(names)} parts in lines from {PARTS_DIR}.NAME import *, but {k} in its statements", 1)
        body.kids = kids

    def parse(self, path: str, name: str) -> Node:
        # module name's file, parsed once for the looks before it is loaded (optional()) and the
        # load (once for each package it is imported in: import_module_calls resolves a name
        # relative to it)
        pkg = module_package(name, path)
        key = pkg + ":" + path
        if key in self.parsed:
            return self.parsed[key]
        f = open(path, "r", encoding=RAW)
        src = f.read()
        f.close()
        program_cache.track_source(path, src)
        k = len(FILES)
        FILES.append(path[2:] if path.startswith("./") else path)
        self.pragmas(src, k, k * LINES + 1, FILES[k])
        self.parsed[key] = self.parse_source(src, k * LINES + 1, self.in_lib(path))
        self.trim_missing(self.parsed[key])
        if self.in_lib(path) and path.endswith("/contextlib.py"):
            for st in self.parsed[key].kids:
                if st.kind == "subclass" and st.s == "_GeneratorContextManager":
                    cm_private_fields(st)
        tb_import(self.parsed[key])
        safepoint()
        tempfile_calls(self.parsed[key])
        if not self.in_lib(path):
            os_stat_calls(self.parsed[key])  # (lib's own, CPython's genericpath and posixpath, keep os's)
        binary_opens(self.parsed[key])
        if not self.rtmode and len(self.dirs) > 0:
            bytearray_import(self.parsed[key])
        if self.libstrptime:
            strptime_import(self.parsed[key])
        import_module_calls(self.parsed[key], pkg)
        nested_classes(self.parsed[key])
        cm_methods(self.parsed[key], cm_names(self.parsed[key]))
        functools_classes(self.parsed[key], functools_names(self.parsed[key]))
        enum_classes(self.parsed[key], enum_names(self.parsed[key]))
        if not self.in_lib(path):
            abc_classes(self.parsed[key], abc_names(self.parsed[key]))
        self.argparse(self.parsed[key])
        self.ctypes(self.parsed[key])
        return self.parsed[key]

    def trim_missing(self, body: Node) -> None:
        # the statements of a module's code after its top-level import of a module that is not
        # found never run: CPython raises ModuleNotFoundError there. They are left out before the
        # rewrites of parse() look at them, as they may use what the missing module would bind
        # (ssl's enum classes, whose members are _ssl's constants). The import itself stays: an
        # optional import of the module takes its handler (init_raise()), and any other import
        # of it is the error of this one (import_stmt())
        for i in range(len(body.kids)):
            st = body.kids[i]
            if st.kind == "import" and not st.s.startswith("from.") and self.absent(st) != "":
                del body.kids[i + 1 :]
                return

    def absent(self, st: Node) -> str:
        # the module that is not found where import statement st (no relative import) runs: the
        # one its first name asks for, or a package on the way to it; or ""
        a = st.kids[0]
        p = a.kids[1].s
        if p == "typing_extensions" or builtin_import(st, a):
            return ""
        i = 0
        while i >= 0:
            i = p.find(".", i + 1)
            q = p[:i] if i >= 0 else p
            if builtin_module(q):
                return ""
            if self.modpath(q) == "":
                return q
        return ""

    def argparse(self, body: Node) -> None:
        if any([parser_import(st) != "" for st in body.kids]) and len(self.dirs) > 0 and self.modpath("argparse") == self.dirs[-1] + "/argparse.py":
            lower_argparse(body)

    def ctypes(self, body: Node) -> None:
        if any([ctypes_import(st) for st in body.kids]) and len(self.dirs) > 0 and self.modpath("ctypes") == self.dirs[-1] + "/ctypes.py":
            lower_ctypes(body)

    def pragmas(self, src: str, k: int, line: int, path: str) -> None:
        # the opt-ins of file k, whose source is src and FILES spelling path: dynamic Any (also where
        # a fallback made it opt in: FORCEDYN), and promoting ints; each also where PYSTACHY_OPT_IN
        # gives it to every module of the program (OPTIN), but static modules dynamic Any
        static = leading_pragma(src, STATICPRAGMA)
        every = not self.rtmode and ("lib" in OPTIN or not self.in_lib(path))
        if dynamic_pragma(src) or path in FORCEDYN or (every and "dynamic-any" in OPTIN and not static):
            DYNFILES[k] = True
        if static:
            if dynamic_pragma(src):
                fail(STATICBOTH, line)
            STATICFILES[k] = True
        if int_pragma(src) or (every and "python-int" in OPTIN):
            INTFILES[k] = True

    def parse_source(self, src: str, line: int, libprims: bool = False) -> Node:
        # the module that source src, whose first line is line, holds; a module whose ints promote
        # keeps the digits of a literal past 64 bits (Parser.exact_ints)
        lx = Lexer(src, line)
        p = Parser(lx.file())
        p.exact_ints = (line // LINES) in INTFILES
        p.libprims = libprims
        m = p.module()
        pragma_warnings(src, line, lx.pragmas, lx.pragmalines)
        return m

    def bindings(self, m: Mod) -> None:
        # the names m's top-level code binds (imports of user modules are added by imports())
        count = top_bindings(m.body.kids)
        aliases: list[Node] = []
        for st in m.body.kids:
            k = st.kind
            src = m.kinds.get(st.kids[1].s, "") if k == "assign" and len(st.kids) == 2 and st.kids[1].kind == "name" else ""
            if src != "" and st.kids[0].kind == "name" and (src == "f" or src == "c" or src.startswith("a:")) and count[st.kids[0].s] == 1:
                # name = a def or class of this module (or an alias of one): an alias, if nothing
                # else binds name
                m.kinds[st.kids[0].s] = src if src.startswith("a:") else "a:" + m.q + st.kids[1].s
                aliases.append(st)
            elif k == "def" or k == "class" or k == "subclass":
                m.kinds[st.s] = "f" if k == "def" else "c"
                if k == "subclass" and (len(st.kids) == 2 or st.kids[1].kind == "typeparams") and "__class_getitem__" not in top_bindings(st.kids[0].kids[0].kids):
                    m.cbases[st.s] = st.kids[1]
                elif k == "subclass" and "__class_getitem__" not in top_bindings(st.kids[0].kids[0].kids):
                    m.cmulti[st.s] = st.kids[1:]  # (several bases: class N(Generic[T], A[T], B), S(A[T], B))
                for x in st.kids[0].kids if k == "class" else st.kids[0].kids[0].kids if k == "subclass" else []:
                    if x.kind == "assign" and len(x.kids) == 2 and x.kids[0].kind == "name" and x.kids[0].s == "__class_getitem__":
                        v = x.kids[1]
                        if v.kind == "call" and len(v.kids) == 2 and v.kids[0].kind == "name" and v.kids[0].s == "classmethod":
                            m.cgetitem[st.s] = v.kids[1]
                for d in [st] if k == "def" else st.kids[0].kids if k == "class" else st.kids[0].kids[0].kids:
                    if d.kind == "def":
                        ga: dict[str, bool] = {}
                        global_assigns(d.kids[2].kids, ga)
                        for nm in ga:
                            m.fnglobal[nm] = True
                            if nm not in m.kinds:
                                m.kinds[nm] = "v"
                                m.fnonly[nm] = True
            elif k == "typealias":
                # type X = value: a type alias if nothing else binds X (see qstmts and Gen.program)
                aliases.append(st)
                m.kinds[st.s] = m.kinds.get(st.s, "v")
            elif k != "import":
                names: dict[str, bool] = {}
                collect([st], names)
                for nm in names:
                    m.kinds[nm] = "v"
                    if nm in m.fnonly:
                        del m.fnonly[nm]
                if k == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[1].kind == "call":
                    # (T = TypeVar("T"), also more than once: see Loader.typevar)
                    if st.kids[0].s not in m.tvars:
                        m.tvars[st.kids[0].s] = []
                    m.tvars[st.kids[0].s].append(st.kids[1].kids[0])
        for nm in m.tvars:
            if len(m.tvars[nm]) != count[nm]:
                m.tvars[nm] = []  # (another statement binds it too)
        for al in aliases:
            if al.kind == "typealias":
                if count[al.s] == 1 and al.s not in m.fnglobal and len(al.kids) > 0:
                    m.kinds[al.s] = "t:" + self.qual(m, al.s)
                    m.taliases[self.qual(m, al.s)] = al
                    self.aliased[m.name + " " + al.s] = al
            elif al.kids[0].s in m.fnglobal:
                m.kinds[al.kids[0].s] = "v"  # a function's global statement rebinds it
            else:
                al.kind = "pass"
                self.aliased[m.name + " " + al.kids[0].s] = al
                self.used_before(m, al)

    def nt_func(self, m: Mod, e: Node) -> bool:
        # does e, in the top-level code of module m, name lib's collections.namedtuple
        if e.kind == "name":
            return m.kinds.get(e.s, "") == "a:collections$namedtuple"
        return e.kind == "attr" and e.s == "namedtuple" and e.kids[0].kind == "name" and m.kinds.get(e.kids[0].s, "") == "m:collections"

    def namedtuples(self, m: Mod) -> None:
        # NAME = namedtuple(...) in the top-level code of module m, a call of lib's
        # collections.namedtuple once m's imports are bound: the class statement of the class it
        # makes (nt_class). NAME.f.__doc__ = "..." of a field f of it is dropped, as simplify()
        # drops NAME.__doc__ = ...: Pystachy keeps no docstrings of classes. NAME = C of such a
        # class C is an alias, as bindings() makes one of a class statement's
        lib = self.mods.get("collections", None)
        if len(self.dirs) == 0 or lib is None or lib.path != self.dirs[-1] + "/collections/__init__.py":
            return
        if len([st for st in m.body.kids if st.kind == "assign" and st.kids[-1].kind == "call" and self.nt_func(m, st.kids[-1].kids[0])]) == 0:
            return
        count = top_bindings(m.body.kids)
        dels: dict[str, bool] = {}
        deleted(m.body.kids, dels)
        fields: dict[str, list[str]] = {}
        out: list[Node] = []
        for st in m.body.kids:
            v = st.kids[-1] if st.kind == "assign" else st
            t = st.kids[0] if st.kind == "assign" and len(st.kids) == 2 else st
            if st.kind == "assign" and v.kind == "call" and self.nt_func(m, v.kids[0]):
                if t.kind != "name" or count.get(t.s, 0) != 1 or t.s in m.fnglobal or t.s in dels:
                    fail("namedtuple() is only supported as NAME = namedtuple(...), where nothing else binds NAME", st.line)
                c = self.nt_class(t.s, v)
                fields[t.s] = [x.s for x in c.kids[1].kids[0].kids]
                m.kinds[t.s] = "c"
                if t.s in m.tvars:
                    del m.tvars[t.s]  # (no TypeVar)
                out.append(c)
                continue
            if t.kind == "attr" and t.s == "__doc__" and t.kids[0].kind == "attr" and t.kids[0].kids[0].kind == "name" and t.kids[0].kids[0].s in fields and t.kids[0].s in fields[t.kids[0].kids[0].s]:
                if v.kind != "str":
                    fail(f"assigning the __doc__ of namedtuple field {t.kids[0].kids[0].s}.{t.kids[0].s} is only supported with a string literal (Pystachy keeps no docstrings of classes)", st.line)
                continue
            if t is not st and t.kind == "name" and v.kind == "name" and v.s in fields and count.get(t.s, 0) == 1 and t.s not in m.fnglobal:
                m.kinds[t.s] = "a:" + m.q + v.s
                st.kind = "pass"
                self.aliased[m.name + " " + t.s] = st
                self.used_before(m, st)
            out.append(st)
        m.body.kids = out

    def nt_class(self, name: str, v: Node) -> Node:
        # (namedtuples) the class that NAME = namedtuple(typename, field_names, *, rename=False,
        # defaults=None, module=None), call v, makes: given literal arguments (field_names a string
        # or a list or tuple of strings; defaults None or a list or tuple of constants), the
        # statement of a class whose __init__ takes the fields, unannotated, and assigns them (a
        # class template: each call types its fields), and whose base, a "namedtuple" node, holds
        # its name, fields, defaults and module for Gen.program; CPython's errors of the call,
        # raised as the module is imported, are reported here
        line = v.line
        args: dict[str, Node] = {}
        pos = [a for a in v.kids[1:] if a.kind != "kw"]
        for a in v.kids[1:]:
            if a.kind == "starred" or a.kind == "dstar":
                fail("namedtuple() with * or ** arguments is not supported: the compiler makes the class from literal arguments", line)
        if len(pos) > 2:
            fail(f"namedtuple() takes 2 positional arguments but {len(pos)} were given", line)
        for i in range(len(pos)):
            args[["typename", "field_names"][i]] = pos[i]
        for a in v.kids[1:]:
            if a.kind == "kw" and a.s not in ["typename", "field_names", "rename", "defaults", "module"]:
                fail(f"namedtuple() got an unexpected keyword argument '{a.s}'", line)
            if a.kind == "kw" and a.s in args:
                fail(f"namedtuple() got multiple values for argument '{a.s}'", line)
            if a.kind == "kw":
                args[a.s] = a.kids[0]
        missing = [w for w in ["typename", "field_names"] if w not in args]
        if len(missing) > 0:
            fail(f"namedtuple() missing {len(missing)} required positional argument{'s' if len(missing) > 1 else ''}: '" + "' and '".join(missing) + "'", line)
        tn = args["typename"]
        fn = args["field_names"]
        if tn.kind != "str":
            fail("namedtuple() is only supported with a string literal as its typename (the compiler makes the class)", line)
        for nm in [tn.s] + [x.s for x in [fn] + fn.kids if x.kind == "str"]:
            if len([c for c in nm if ord(c) >= 128]) > 0:
                fail("namedtuple() of a typename or field name with non-ASCII characters is not supported", line)
        if (fn.kind != "str" and fn.kind != "list" and fn.kind != "tuple") or any(x.kind != "str" for x in fn.kids):
            fail("namedtuple() is only supported with field names that are a string literal or a list or tuple of string literals (the compiler makes the class)", line)
        names: list[str] = fn.s.replace(",", " ").split() if fn.kind == "str" else [x.s for x in fn.kids]
        rn = args.get("rename", mk("False", "", line, []))
        dn = args.get("defaults", mk("None", "", line, []))
        rep = 1
        if dn.kind == "binop" and dn.s == "*" and dn.kids[1].kind == "int" and (dn.kids[0].kind == "list" or dn.kids[0].kind == "tuple"):
            rep = int(dn.kids[1].s)  # ([None] * 4: dis.py's)
            dn = dn.kids[0]
        mn = args.get("module", mk("None", "", line, []))
        if rn.kind != "True" and rn.kind != "False":
            fail("namedtuple() is only supported with rename=True or rename=False", line)
        if (dn.kind != "None" and dn.kind != "list" and dn.kind != "tuple") or len([x for x in dn.kids if not is_const(x)]) > 0:
            fail("namedtuple() is only supported with defaults=None or a list or tuple of constants (numbers, strings, True, False, None)", line)
        if mn.kind != "None" and mn.kind != "str":
            fail("namedtuple() is only supported with module=None or a string literal", line)
        seen: dict[str, bool] = {}
        for i in range(len(names) if rn.kind == "True" else 0):
            nm = names[i]
            if not ascii_ident(nm) or nm in KEYWORDS or nm.startswith("_") or nm in seen:
                names[i] = f"_{i}"
            seen[nm] = True
        for nm in [tn.s] + names:
            if not ascii_ident(nm):
                fail(f"Type names and field names must be valid identifiers: {nm!r}", line)
            if nm in KEYWORDS:
                fail(f"Type names and field names cannot be a keyword: {nm!r}", line)
        seen = {}
        for nm in names:
            if nm.startswith("_") and rn.kind != "True":
                fail(f"Field names cannot start with an underscore: {nm!r}", line)
            if nm in seen:
                fail(f"Encountered duplicate field name: {nm!r}", line)
            seen[nm] = True
        if len(dn.kids) * rep > len(names):
            fail("Got more default values than field names", line)
        dn = mk("list", "", line, dn.kids * rep if rep > 0 else [])
        if len(names) == 0:
            fail("a namedtuple without fields is not supported", line)
        params = mk("params", "0,-1", line, [mk("param", "_cls", line, [mk("noann", "", line, []), mk("noann", "", line, [])])])
        body: list[Node] = []
        k = len(names) - len(dn.kids)
        for i in range(len(names)):
            params.kids.append(mk("param", names[i], line, [mk("noann", "", line, []), clone(dn.kids[i - k]) if i >= k else mk("noann", "", line, [])]))
            body.append(mk("assign", "", line, [mk("attr", names[i], line, [mk("name", "_cls", line, [])]), mk("name", names[i], line, [])]))
        init = mk("def", "__init__", line, [params, mk("noann", "", line, []), mk("block", "", line, body)])
        info = mk("namedtuple", tn.s, line, [mk("tuple", "", line, [mk("str", nm, line, []) for nm in names]), mk("tuple", "", line, [clone(x) for x in dn.kids]), mn])
        return mk("subclass", name, line, [mk("class", name, line, [mk("block", "", line, [init])]), info])

    def late_aliases(self, m: Mod) -> bool:
        # name = f where an import binds f (from m import f): an alias too, if nothing else binds
        # name; so are name = <a type> and name: TypeAlias = <a type> (type_value), type aliases,
        # and name: TypeAlias = C of a def or class (as name = C). Did it make an alias of a
        # module's attribute (name = m.C), which another such alias may name?
        count = top_bindings(m.body.kids)
        dm = self.dm
        self.dm = m
        made = False
        for st in m.body.kids:
            if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[1].kind == "attr":
                # name = m.C of an imported module's class, or of an alias of one, that is no
                # exception class (whose class object is a value already): an alias too, if nothing
                # else binds name (#804). Its statement still reads m.C, as CPython's assignment
                # does, which raises where m's code has not bound C yet (a circular import: Gen's
                # "ready"). Not where m's C is an alias and m imports this module, itself or through
                # others: m binds C where its statement runs, which may come after that import, and
                # "ready" checks only the class. Nor where code may read name before the statement
                # binds it (read_early)
                nm = st.kids[0].s
                t = self.attr_mod(st.kids[1].kids[0])
                k = self.mods[t].kinds.get(st.kids[1].s, "") if t != "" and st.kids[1].s not in self.mods[t].amb else ""
                if k.startswith("a:") and self.imports_mod(self.mods[t].body, m.name, {}, True):
                    k = ""
                q = k[2:] if k.startswith("a:") and self.class_alias(k) else self.mods[t].q + st.kids[1].s if k == "c" else ""
                if q != "" and self.plain_class(q, 0) and m.kinds.get(nm, "") == "v" and count.get(nm, 0) == 1 and nm not in m.fnglobal and not self.read_early(m, st, nm):
                    m.kinds[nm] = "a:" + q
                    self.aliased[m.name + " " + nm] = st
                    self.used_before(m, st)
                    st.kind = "ready"
                    made = True
                    continue
            if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[1].kind == "name":
                src = m.kinds.get(st.kids[1].s, "")
                nm = st.kids[0].s
                if src.startswith("a:") and m.kinds.get(nm, "") == "v" and count.get(nm, 0) == 1 and nm not in m.fnglobal:
                    m.kinds[nm] = src
                    st.kind = "pass"
                    self.aliased[m.name + " " + nm] = st
                    self.used_before(m, st)
            ann = st.kind == "annassign" and len(st.kids) == 3 and st.kids[0].kind == "name" and self.bpath(st.kids[1]) == "typing.TypeAlias"
            if not ann and not (st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name"):
                continue
            nm = st.kids[0].s
            if m.kinds.get(nm, "") != "v" or count.get(nm, 0) != 1 or nm in m.fnglobal:
                continue
            v = st.kids[-1]
            src = m.kinds.get(v.s, "") if v.kind == "name" else ""
            if ann and (src == "f" or src == "c" or src.startswith("a:")):
                m.kinds[nm] = src if src.startswith("a:") else "a:" + m.q + v.s  # (qstmts drops the statement)
                self.aliased[m.name + " " + nm] = st
                self.used_before(m, st)
            elif not ann and self.newtype(v):
                # (N = NewType("N", T): an alias of T in annotations, whose calls return their
                # argument, Gen.call; Gen.program leaves out the assignment)
                m.kinds[nm] = "t:" + self.qual(m, nm)
                m.taliases[self.qual(m, nm)] = st
                self.aliased[m.name + " " + nm] = st
                self.newtypes[self.qual(m, nm)] = True
                self.used_before(m, st)
            elif not ann and v.kind == "call" and self.typevar(st.kids[0]):
                m.kinds[nm] = "t:" + self.qual(m, nm)  # (T = TypeVar("T"): its imports name it, as a type alias's do)
                self.aliased[m.name + " " + nm] = st
            elif self.type_value(v, True) or (ann and v.kind == "str"):
                # (Gen.program leaves out the assignment unless it binds a class such as int;
                # qstmts makes name: TypeAlias = value an assignment, or a type statement for a
                # string, a forward reference)
                m.kinds[nm] = "t:" + self.qual(m, nm)
                m.taliases[self.qual(m, nm)] = st
                self.aliased[m.name + " " + nm] = st
        self.dm = dm
        return made

    def attr_mod(self, n: Node) -> str:
        # the module that n, a name or an attribute of one in module dm's top-level code, denotes
        # as qmod() finds it (a submodule that the package does not bind itself too), or "". Not
        # a package's submodule that imports dm, itself or through other modules: in that circular
        # import, CPython attaches the submodule to its package only once its code has run, so
        # dm's code may find the package without it (AttributeError: cannot access submodule)
        if n.kind == "name":
            k = self.dm.kinds.get(n.s, "")
            return k[2:] if k.startswith("m:") and k[2:] in self.mods else ""
        base = self.attr_mod(n.kids[0]) if n.kind == "attr" else ""
        if base == "" or n.s in self.mods[base].amb:
            return ""
        k = self.mods[base].kinds.get(n.s, "")
        if k.startswith("m:"):
            return k[2:] if k[2:] in self.mods else ""
        sub = base + "." + n.s
        return sub if k == "" and sub in self.mods and not self.imports_mod(self.mods[sub].body, self.dm.name, {}, True) else ""

    def plain_class(self, q: str, depth: int) -> bool:
        # is the class of qualified name q surely no exception class, and the only thing its
        # module binds to its name (not class C: ... C = C(), a singleton, nor a decorated class,
        # which its decorator may replace: @object.__new__): its class statement names no base, or
        # object, or only classes that are such classes too, by name or through a module's
        # attribute (base_class; late_aliases)
        for x in self.order:
            if depth > 64 or not q.startswith(x.q) or "$" in q[len(x.q) :]:
                continue
            if top_bindings(x.body.kids).get(q[len(x.q) :], 0) != 1 or q[len(x.q) :] in x.fnglobal:
                return False
            for st in x.body.kids:
                if (st.kind != "class" and st.kind != "subclass") or st.s != q[len(x.q) :]:
                    continue
                for d in st.kids if st.kind == "class" else st.kids[0].kids:
                    if d.kind == "deco":
                        return False
                for base in st.kids[1:] if st.kind == "subclass" else NOKIDS:
                    if base.kind == "typeparams" or (base.kind == "name" and base.s == "object" and x.kinds.get("object", "") == ""):
                        continue
                    b = self.base_class(x, base)
                    if b == "" or not self.plain_class(b, depth + 1):
                        return False
                return True
            return False
        return False

    def base_class(self, x: Mod, base: Node) -> str:
        # the qualified name of the class, or alias of one, that base, a base of a class statement
        # of module x, names: by name, or through a module's attribute as attr_mod resolves it in
        # x's code (class D(m.B)); else "" (plain_class)
        if base.kind == "name":
            k = x.kinds.get(base.s, "")
            return x.q + base.s if k == "c" else k[2:] if k.startswith("a:") else ""
        if base.kind != "attr":
            return ""
        dm = self.dm
        self.dm = x
        t = self.attr_mod(base.kids[0])
        self.dm = dm
        k = self.mods[t].kinds.get(base.s, "") if t != "" and base.s not in self.mods[t].amb else ""
        return self.mods[t].q + base.s if k == "c" else k[2:] if k.startswith("a:") else ""

    def type_value(self, e: Node, top: bool) -> bool:
        # does e, a value that module dm's top-level code assigns, surely evaluate to a type that
        # annotations can name, calling no code of the program: the builtin class int, float, str
        # or bool, a type alias or a TypeVar ("t:"); or, not alone (top), another builtin class,
        # a class, typing's names and None; a subscript of a builtin generic, of typing's or
        # collections.abc's names, of a generic class or a type alias; '|' of those
        k = e.kind
        if k == "name" or k == "attr":
            b = self.kind_of(e)
            if (k == "name" and b == "" and e.s in ["int", "float", "str", "bool"]) or b.startswith("t:"):
                return True
            if top:
                return False
            p = self.bpath(e) if b.startswith("b:") or k == "attr" else ""
            return b == "c" or b.startswith("t:") or self.class_alias(b) or self.typevar(e) or p.startswith("typing.") or (k == "name" and b == "" and e.s in GENERICS + ["object", "bytes", "complex"])
        if k == "binop" and e.s == "|":
            return self.type_value(e.kids[0], False) and self.type_value(e.kids[1], False) and not (e.kids[0].kind == "None" and e.kids[1].kind == "None")
        if k == "index":
            base = e.kids[0]
            p = self.bpath(base)
            ok = (base.kind == "name" and self.kind_of(base) == "" and base.s in GENERICS) or self.kind_of(base).startswith("t:") or self.generic_class(base) or p.startswith("typing.") or p.startswith("collections.abc.")
            return ok and self.type_item(e.kids[1])
        return k == "None" and not top

    def newtype(self, e: Node) -> bool:
        # is e, a value that module dm's top-level code assigns, typing's NewType("N", T) of a
        # name and a type that annotations can name (type_value)
        return e.kind == "call" and len(e.kids) == 3 and self.bpath(e.kids[0]) == "typing.NewType" and e.kids[1].kind == "str" and self.type_value(e.kids[2], False)

    def type_item(self, e: Node) -> bool:
        # (type_value) an item of a subscript of a type: also a string (a forward reference), a
        # literal, ..., a list of them (Callable's parameters) or *Ts
        k = e.kind
        if k == "tuple" or k == "list":
            for x in e.kids:
                if not self.type_item(x):
                    return False
            return True
        if k == "starred":
            return self.type_item(e.kids[0])
        if k == "str" or k == "bytes" or k == "int" or k == "True" or k == "False" or k == "ellipsis":
            return True
        if k == "unary" and e.s == "-" and (e.kids[0].kind == "int" or e.kids[0].kind == "float"):
            return True
        return self.type_value(e, False)

    def class_alias(self, k: str) -> bool:
        # is k, a name's kind, an alias of a class ("a:<qualified name>")
        q = k[2:]
        for x in self.order if k.startswith("a:") else []:
            if q.startswith(x.q) and "$" not in q[len(x.q) :]:
                return x.kinds.get(q[len(x.q) :], "") == "c"
        return False

    def qual(self, m: Mod, s: str) -> str:
        # the qualified name of module m's global s, as qname() makes a variable's
        return "__main__$" + s if m.name == "" and s in PYBUILTINS else m.q + s

    def is_alias(self, m: Mod, st: Node) -> bool:
        # is st, a top-level statement of m, one that binds a type alias (m.taliases)
        nm = st.s if st.kind == "typealias" else st.kids[0].s if (st.kind == "assign" or st.kind == "annassign") and st.kids[0].kind == "name" else ""
        q = self.qual(m, nm) if nm != "" else ""
        return q in m.taliases and m.taliases[q] is st

    def late_takes(self, last: bool) -> bool:
        # from t import x as name took t's variable x, which late_aliases() has since made an alias
        # of a function or class (x = f, f from-imported): name is that alias too, rather than a copy
        # of a variable that t's code no longer assigns, where all the from-imports of variables that
        # bind name there take that alias and nothing else binds it; else, once the last pass finds
        # no other alias to wait for, the import is an error. Did any import change?
        took: dict[str, str] = {}  # (by where and name: the alias they take, "!" for two)
        var: dict[str, bool] = {}  # (and whether one of them takes a variable)
        for n in self.vtaken:
            if n.kids[2].kind == "assign":
                key = n.kids[4].s + " " + n.s
                k = self.mods[n.kids[0].s].kinds.get(n.kids[1].s, "")
                if not k.startswith("a:") and not k.startswith("t:"):
                    var[key] = True
                else:
                    took[key] = k if took.get(key, k) == k else "!"
        changed = False
        for i in range(len(self.vtaken)):
            n = self.vtaken[i]
            cp = n.kids[2]
            k = self.mods[n.kids[0].s].kinds.get(n.kids[1].s, "")
            if cp.kind != "assign" or not (k.startswith("a:") or k.startswith("t:")):
                continue
            key = n.kids[4].s + " " + n.s
            was = n.kids[3].s
            now = self.vtakek[i].get(n.s, "")
            al = self.aliased.get(n.kids[0].s + " " + n.kids[1].s, n)
            msg = ""
            if al is not n and int(n.kids[5].s) > 0 and al.line > int(n.kids[5].s):
                # (taken while t's code ran an import above the alias: CPython raises ImportError)
                what = f" ({n.kids[1].s} = {al.kids[-1].s})" if k.startswith("a:") else ""
                of = "an alias of a function or class" if what != "" else "a TypeVar" if al.kind == "assign" and al.kids[1].kind == "call" else "a type alias"
                msg = f"cannot import name '{n.kids[1].s}' from '{n.kids[0].s}' here: its code binds it{what} only after the import that runs this one (not supported for {of})"
            elif was == "v" or (key in var and last):
                msg = f"'{n.s}' is bound both as a variable and by an import (not supported)"
            elif took[key] == "!" or (was != "" and was != k) or (now != "" and now != "v" and now != k):
                msg = f"'{n.s}' is bound by two imports, to different modules, functions or classes (not supported)"
            elif key in var:
                continue  # (another of them takes a variable, which may yet be found an alias)
            if msg == "":
                self.vtakek[i][n.s] = k
                cp.kind = "pass"
                if k.startswith("a:") or k[2:] in self.newtypes:
                    # The original variable copy now binds an alias (or a NewType, which code calls
                    # too). Keep the import's flag and source read, as import_stmt does for an alias
                    # known at load time: a read where the import may not have run checks the flag.
                    saved_def = self.curdef
                    saved_try = self.intry
                    self.curdef = n.kids[4].s
                    self.intry = int(n.kids[6].s)
                    cp.kind = "bound"
                    cp.s = self.import_binds(self.vtakem[i], n.s, not n.kids[4].s.startswith("@"))
                    cp.mchk = "?" + n.kids[0].s + " " + n.kids[1].s
                    cp.kids = []
                    self.curdef = saved_def
                    self.intry = saved_try
                if not n.kids[4].s.startswith("@") and n.kids[4].s + " " + n.s not in self.fkline:
                    self.fkline[n.kids[4].s + " " + n.s] = n.line  # (the function's import that binds it: qstmts())
            elif not n.kids[4].s.startswith("@"):
                cp.kind = "badimport"  # (in a function: an error where it is compiled)
                cp.s = msg
                cp.kids = []
            else:
                fail(msg, n.line)
            changed = True
        return changed

    def read_early(self, m: Mod, al: Node, nm: str) -> bool:
        # may code read nm before alias statement al of module m binds it, where CPython raises
        # NameError or AttributeError while an alias names the class for all of the program's code
        # (late_aliases)? A statement before al that names nm, also in a function, class or lambda
        # it defines, which a call may run then; or one that imports, at the top level, itself or
        # through other modules, a module whose code imports m back: in that import cycle, the
        # other module's code runs before al and may read m.nm. (As for Gen's import components,
        # imports in functions are not followed: #814)
        for st in m.body.kids:
            if st is al:
                return False
            if names_name(st, nm) or self.imports_mod(st, m.name, {}, False):
                return True
        return False

    def used_before(self, m: Mod, al: Node) -> None:
        # an alias (name = f) binds name for all of the module's code; module-level code that runs
        # before it would see name unbound in CPython (but not a type statement's value, which is
        # evaluated lazily)
        nm = al.kids[0].s
        for st in m.body.kids:
            if st is al:
                return
            if st.kind != "def" and st.kind != "class" and st.kind != "subclass" and st.kind != "typealias" and refers(st, nm):
                fail(f"name '{nm}' is used before '{nm} = {al.kids[-1].s}' binds it (not supported for an alias of a function or class)", st.line)

    def deftime(self, m: Mod, body: list[Node], env: list[dict[str, bool]], cls: str, added: list[str], top: bool) -> None:
        # CPython evaluates a def statement's decorators, defaults and annotations, a class
        # statement's decorators and bases, and runs its body, used or not: what they read must be
        # bound then. env: the names surely bound so far, those bound on some path, then a class
        # body's own (in class body cls). An annotation (unless imported from __future__) needs
        # surely bound names, and what it or a base raises is an error (reads); the rest, in an
        # imported module, may read its variables and functions that may be unbound (checked as
        # they run: Gen.effect, read). added: the names body binds that were not surely bound,
        # unbound after a block (not top) but what both if branches bind
        mod = f"when module '{m.name}' is imported" if m.name != "" else ""
        sure = env[2] if cls != "" else env[0]
        maybe = env[3] if cls != "" else env[1]
        for st in body:
            k = st.kind
            imp = top and cls == "" and m.name != "" and self.called < 2 and has_kind(st, "uimport")
            alias = top and cls == "" and self.is_alias(m, st)  # (a type alias, whose value calls nothing)
            if imp or (top and cls == "" and self.called == 0 and not alias and calls(st, m)):
                # (from a first call on, a function's global statement may bind names; from a first
                # import, a module that imports this one may also assign its builtin names: m.object = 5)
                for nm in m.kinds:
                    if nm in m.fnglobal or (imp and nm in PYBUILTINS):
                        env[1][nm] = True
                        self.known.pop(nm, False)
                self.called = 2 if imp else 1
            for a in st.kids if k == "import" else []:
                self.lazyann = self.lazyann or a.kids[0].s == "__future__.annotations"
            if k == "subclass" and len(st.kids) == 2 and st.kids[1].kind == "name" and st.kids[1].s == "object" and "object" not in env[1] and "object" not in env[3]:
                # class C(object) where object is surely still the builtin: a class without bases
                st.kind = "class"
                st.kids = st.kids[0].kids
                k = "class"
            c = st.kids[0] if k == "subclass" else st
            for x in c.kids[3:] if k == "def" else c.kids[1:] if k == "class" or k == "subclass" else []:
                if x.s.startswith("?"):
                    fail("unsupported decorator: only a dotted name or a call of one is supported (PEP 614)", x.line)
                root = x.s.split(".")[0]
                if root in PYBUILTINS and root not in env[1] and root not in env[3]:
                    self.bdecos[x.line] = True  # (the builtin, whatever the module binds later: qdeco)
                if mod != "" and x.s != "async":
                    self.reads(x.kids[0] if len(x.kids) > 0 else mk("name", root, x.line, []), env, f"CPython evaluates decorator @{x.s} {mod}", 0)
            names: list[str] = []
            plain = False  # (a class without bases, decorators or __class_getitem__: see known)
            if k == "def":
                for p in st.kids[0].kids + [mk("param", "", st.line, [st.kids[1], mk("noann", "", st.line, [])])]:
                    self.ann(p.kids[0], env, "the def statement")
                    if mod != "":
                        self.reads(p.kids[1], env, f"CPython evaluates this default value {mod}", 0)
            elif k == "class" or k == "subclass":
                inner: dict[str, bool] = {"__module__": True, "__qualname__": True}  # (and a generic class's type parameters)
                mark((st.kids[1].s if k == "subclass" and st.kids[1].kind == "typeparams" else "").split() + (["__annotations__"] if has_kind(c.kids[0], "annassign") else []), inner, {}, [])
                tps: list[str] = []
                mark((st.kids[1].s if k == "subclass" and st.kids[1].kind == "typeparams" else "").split(), env[2], {}, tps)
                tpouter = self.tpnames
                self.tpnames = dict(tpouter)
                for t in (st.kids[1].s if k == "subclass" and st.kids[1].kind == "typeparams" else "").split():
                    self.tpnames[t] = True
                for b in st.kids[1:] if k == "subclass" else []:
                    # (where the class statement is, with its type parameters; in the main program
                    # too, where a base is an error later: CPython's comes first)
                    self.reads(b, env, f"CPython evaluates the bases of class {st.s}" + (" " + mod if mod != "" else ""), 1)
                for t in tps:
                    env[2].pop(t, False)
                own = dict(inner)
                self.deftime(m, c.kids[0].kids, [env[0], env[1], inner, own], st.s, [], True)
                self.tpnames = tpouter
                plain = top and cls == "" and k == "class" and len(st.kids) == 1 and "__class_getitem__" not in own
            elif k == "annassign" or (alias and k == "assign"):
                if alias and st.kids[-1].kind == "call":
                    # (N = NewType("N", T): NewType, then T, which CPython checks is a type)
                    self.reads(st.kids[-1].kids[0], env, "CPython evaluates this NewType when the assignment runs", 0)
                    self.reads(st.kids[-1].kids[2], env, "CPython evaluates this NewType's type when the assignment runs", 3)
                elif alias and st.kids[-1].kind != "str":
                    self.reads(st.kids[-1], env, "CPython evaluates this type alias's value when the assignment runs", 3)
                if k == "annassign":
                    self.ann(st.kids[1], env, "the class body" if cls != "" else "the annotated assignment")
            elif top and cls == "" and k == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[1].kind == "call" and self.bpath(st.kids[1].kids[0]) == "typing.TypeVar":
                # T = TypeVar("T", A, B) or TypeVar("T", bound=B): CPython evaluates its constraints
                # and bound as the assignment runs, which Gen.typevar_def drops (finding it by the
                # call): they are read as an annotation is, which must be bound and run no code
                for x in st.kids[1].kids[2:]:
                    if x.kind != "kw" or x.s == "bound":
                        self.reads(x.kids[0] if x.kind == "kw" else x, env, "CPython evaluates a TypeVar's constraints and bound when the assignment runs", 3)
            first: dict[str, bool] = {}
            for i in range(len(st.kids) if k != "def" and k != "class" and k != "subclass" and k != "typealias" else 0):
                x = st.kids[i]
                tgt: list[str] = [x.s] if x.kind == "except" and x.s != "" else []
                if x.kind == "block" or x.kind == "except":
                    # (a for's, with's or except's name is bound in its block; after an if, what both bind)
                    if k == "for" and i == 2:
                        names_in(st.kids[0], tgt)
                    for w in st.kids if k == "with" else []:
                        if w.kind == "withitem" and len(w.kids) == 2:
                            names_in(w.kids[1], tgt)
                    inside: list[str] = []
                    mark(tgt, sure, maybe, inside)
                    for nm in tgt if cls == "" else []:
                        self.known.pop(nm, False)
                    self.deftime(m, x.kids if x.kind == "block" else x.kids[1].kids, env, cls, inside, False)
                    for nm in inside:
                        sure.pop(nm, False)
                        if k == "if" and i == 1:
                            first[nm] = True
                        elif k == "if" and nm in first:
                            names.append(nm)
                elif (k == "annassign" and i == 1) or k == "global" or k == "nonlocal":
                    continue
                elif ((k == "assign" or k == "pass" or k == "ready") and i < len(st.kids) - 1) or ((k == "annassign" or k == "for") and i == 0):
                    names_in(x, names if k != "for" and (k != "annassign" or len(st.kids) == 3) else tgt)  # (an alias is a "pass", or "ready")
                elif k == "import":
                    names.extend([x.s] if x.kids[0].s != "builtins." + x.s else [])  # (from builtins import len rebinds nothing)
                elif k == "del":
                    names_in(x, tgt)
                    for nm in tgt:
                        sure.pop(nm, False)
                        if cls == "":
                            self.known.pop(nm, False)
                        if top:
                            maybe.pop(nm, False)  # (surely unbound)
                else:
                    if k == "augassign" and i == 0:
                        names_in(x, names)
                    if cls != "" and mod != "":
                        # (what a class body's other statements read)
                        self.reads(x.kids[0] if x.kind == "withitem" else x, env, f"CPython runs this statement of the body of class {cls} {mod}", 0)
            bound = names + (st.s.split() if k == "def" or k == "class" or k == "subclass" or k == "uimport" or k == "typealias" else [])
            mark(bound, sure, maybe, added)
            for nm in bound if cls == "" else []:
                self.known.pop(nm, False)
            if plain:
                self.known[st.s] = True

    def ann(self, n: Node, env: list[dict[str, bool]], where: str) -> None:
        # an annotation, which CPython evaluates when where runs unless the module imports
        # annotations from __future__ (a string is a forward reference)
        if not self.lazyann:
            self.reads(n, env, f"CPython evaluates this annotation when {where} runs: quote it, or import annotations from __future__", 3)

    def reads(self, e: Node, env: list[dict[str, bool]], what: str, how: int) -> None:
        # the names expression e reads, which must be bound where CPython evaluates it (what): not
        # those of a lambda's body or of a comprehension's own scope. e is (how) 0 a value, 1 a
        # base or part of one, 2 part of an annotation, 3 an annotation. Operands come first, as
        # CPython evaluates them: in a base or an annotation, what raises then (type_error()) is
        # CPython's error; an annotation reads surely bound names and must be a type (not_type)
        k = e.kind
        nm = e.s
        tps: list[str] = []
        mark(nm.split() if k == "noann" else [], env[2], {}, tps)  # (a generic def's type parameters: Parser.funcdef)
        outer = self.tpnames
        if k == "noann":
            self.tpnames = dict(outer)
            for t in nm.split():
                self.tpnames[t] = True
        if k == "name" and "$" not in nm and nm not in env[0] and nm not in env[2] and nm not in PYBUILTINS and nm not in MODNAMES:
            maybe = nm in env[1] or nm in env[3]
            if how >= 2 or (self.dm.kinds.get(nm, "") != "v" and self.dm.kinds.get(nm, "") != "f"):
                fail(f"name '{nm}' {'may be unbound, which is not supported' if maybe else 'is not defined'} ({'import it from typing' if how >= 2 and nm in TYPING else what})", e.line)
        for kid in e.kids[2:3] if k == "listcomp" or k == "asynccomp" else [] if k == "lambda" else e.kids:
            self.reads(kid, env, what, how if how < 3 or k == "noann" else 2)
        self.tpnames = outer
        why = self.type_error(e, env) if how > 0 else ""
        for t in tps:
            env[2].pop(t, False)
        if why != "":
            fail(f"{why} ({what})", e.line)
        if how >= 2 and not (k == "name" and nm in self.tpnames) and self.not_type(e, how == 3):
            fail(f"an annotation that is not a type is not supported: only classes, typing's names, their subscripts and '|' of them ({what})", e.line)
        if how >= 2 and k == "attr":
            e.chk = True  # (an attribute a module lacks is CPython's AttributeError: qann)

    def type_error(self, e: Node, env: list[dict[str, bool]]) -> str:
        # the TypeError CPython raises evaluating e, a subscript or '|' whose operands it has
        # evaluated (as far as evaltype() knows them), or ""
        k = e.kind
        if k != "index" and not (k == "binop" and e.s == "|"):
            return ""
        ts = [self.evaltype(x, env) for x in e.kids]
        if k == "index" and ts[0] == "type":
            return f"type '{e.kids[0].s}' is not subscriptable"
        have = len(e.kids[1].kids) if k == "index" and e.kids[1].kind == "tuple" else 1
        want = {"typing.Optional": 1, "typing.List": 1, "typing.Dict": 2}.get(ts[0], have) if k == "index" else have
        if want != have and ts[0] == "typing.Optional":
            return "typing.Optional requires a single type"  # (CPython adds the arguments' reprs)
        if want != have:
            return f"Too {'many' if have > want else 'few'} arguments for {ts[0]}; actual {have}, expected {want}"
        if k == "binop" and "" not in ts and not ts[0].startswith("typing.") and not ts[1].startswith("typing.") and ("str" in ts or (ts[0] == "NoneType" and ts[1] == "NoneType")):
            return f"unsupported operand type(s) for |: '{ts[0]}' and '{ts[1]}'"
        return ""

    def evaltype(self, e: Node, env: list[dict[str, bool]]) -> str:
        # what operand e of a subscript or '|' evaluates to, as far as type_error() needs it: "type" (a
        # builtin class, or a class of the module that is in known), "str", "NoneType", a typing
        # name ("typing.Optional"), or "" if it may be anything else
        if e.kind == "str" or e.kind == "None":
            return "str" if e.kind == "str" else "NoneType"
        if e.kind != "name" or e.s in env[2] or e.s in env[3]:
            return ""  # (a class body's or a type parameter)
        if e.s in self.known or (e.s in ["int", "float", "str", "bool", "bytes", "object", "complex"] and e.s not in env[1]):
            return "type"
        b = self.kind_of(e)
        return b[2:] if b.startswith("b:typing.") else ""

    def not_type(self, e: Node, top: bool) -> bool:
        # may annotation node e (top: the whole annotation) run code of the program, or raise,
        # when CPython evaluates it: a variable (but as the whole annotation, an alias, whose value
        # is only stored), a call, an operator but '|' of types, a subscript of what is not
        # typing's or a builtin generic
        k = e.kind
        b = e.kids[0] if k == "index" or k == "binop" or k == "unary" else e
        if k == "binop":
            return e.s != "|" or b.kind not in ANNKINDS[:5] or e.kids[1].kind not in ANNKINDS[:5]
        if k == "unary":
            return e.s != "-" or (b.kind != "int" and b.kind != "float")  # (Literal[-1])
        if k == "index" and (self.kind_of(b) == "c" or self.kind_of(b).startswith("a:")) and self.generic_class(b):
            return False
        if k == "index" and (b.kind not in ANNKINDS[:2] or self.kind_of(b) == "f" or self.kind_of(b) == "c" or self.kind_of(b).startswith("a:")):
            return True
        p = self.bpath(e) if k == "attr" else ""
        if p.startswith("ffi.") and (p[4:] in CTYPES or p[4:] in ("c_buf", "c_float")):
            return False  # (the same C type as a from-ffi import, including module aliases)
        if self.rtmode and p == "_rt.Ptr":
            return False  # (runtime mode's raw address type)
        if p != "" and not p.startswith("typing.") and p != "os.PathLike" and p != "collections.abc" and not (p.startswith("collections.abc.") and p[16:] in ABCS) and p != "dataclasses.KW_ONLY":
            return True  # (a builtin module may lack the attribute)
        return k not in ANNKINDS or (self.kind_of(b) == "v" and not (top and k == "name") and not (k == "name" and self.typevar(e))) or (k == "index" and self.kind_of(b) == "" and b.s in PYBUILTINS and b.kind == "name" and b.s not in GENERICS)

    def galias_of(self, m: Mod, x: Node) -> bool:
        # is x (a name or a module's attribute, in module m) types.GenericAlias
        k = ""
        if x.kind == "name":
            k = m.kinds.get(x.s, "")
        elif x.kind == "attr" and x.kids[0].kind == "name":
            b = m.kinds.get(x.kids[0].s, "")
            k = self.mods[b[2:]].kinds.get(x.s, "") if b.startswith("m:") and b[2:] in self.mods else ""
        return k == "b:" + TYPESMOD + ".GenericAlias"

    def generic_class(self, b: Node, galias: bool = False) -> bool:
        # is b (a name, an alias such as an imported class's, or a user module's attribute, that
        # names a class) a class whose one base is typing.Generic[...], or whose body binds
        # __class_getitem__ = classmethod(GenericAlias), which makes its subscripts types too, or
        # whose one base is such a class of the idiom, which its body does not bind again
        # (CPython finds the base's classmethod). galias: by the idiom alone, its own or a base's
        m = self.dm
        name = b.s
        k = self.kind_of(b)
        if k.startswith("a:"):
            # (a:<module's prefix><name>: a def or class of that module)
            name = k[2:]
            for x in self.mods:
                q = self.mods[x].q
                if q != "" and k[2:].startswith(q) and "$" not in k[2 + len(q):]:
                    m = self.mods[x]
                    name = k[2 + len(q):]
        elif b.kind == "attr":
            k = self.kind_of(b.kids[0])
            m = self.mods[k[2:]] if k.startswith("m:") and k[2:] in self.mods else self.dm
        if name in m.cgetitem and self.galias_of(m, m.cgetitem[name]):
            return True  # (CPython's idiom for a generic class, __class_getitem__ = classmethod(GenericAlias))
        base = m.cbases.get(name, None)
        if base is not None and (base.kind == "name" or base.kind == "attr") and m.q + name not in self.gvisit:
            # (class S(C), whose body binds no __class_getitem__, of a class C of the idiom: not of a
            # Generic[...] class, whose subclass without type parameters CPython does not subscript)
            self.gvisit[m.q + name] = True
            dm = self.dm
            self.dm = m
            inherited = self.generic_class(base, True)
            self.dm = dm
            del self.gvisit[m.q + name]
            if inherited:
                return True
        if galias:
            return False
        if base is not None and base.kind == "typeparams":
            return True  # (class C[T])
        if m.q + name in self.gvisit:
            return False  # (a class whose bases name it again: CPython's NameError)
        if base is None and name in m.cmulti:
            # (several bases: generic where one is Generic[...], or a generic class's subscript that
            # passes on a type variable, if each is a class or a subscript of one, as gen_program's
            # generic_traits and implicit_tparams take them)
            bs = m.cmulti[name]
            if len([x for x in bs if x.kind != "index" and x.kind != "name" and x.kind != "attr"]) > 0:
                return False
            self.gvisit[m.q + name] = True
            r = len([x for x in bs if x.kind == "index" and self.generic_base(m, x)]) > 0
            del self.gvisit[m.q + name]
            return r
        if base is None or base.kind != "index":
            return False
        self.gvisit[m.q + name] = True
        r = self.generic_base(m, base)
        del self.gvisit[m.q + name]
        return r

    def generic_base(self, m: Mod, base: Node) -> bool:
        # is base, a subscript that a class statement of module m names as a base, typing.Generic[...],
        # or a generic class's subscript that passes on a type variable (class S(Visitor[T]))
        g = base.kids[0]
        dm = self.dm
        self.dm = m
        gm = self.mod_of(g.kids[0]) if g.kind == "attr" else ""
        gk = self.kind_of(g) if g.kind == "name" else self.mods[gm].kinds.get(g.s, "") if gm != "" else ""
        implicit = False
        if gk == "c" or gk.startswith("a:"):
            # class S(Visitor[T]), also S(pkg.visitors.Visitor[T]): generic as Visitor is, in the
            # type variables it passes on (PEP 484), its module's own or ones it imports
            if gm != "":
                self.dm = self.mods[gm]
            generic = self.generic_class(mk("name", g.s, g.line, []) if gm != "" else g)
            self.dm = m
            implicit = generic and len([x for x in (base.kids[1].kids if base.kids[1].kind == "tuple" else [base.kids[1]]) if self.tv_named(x)]) > 0
        self.dm = dm
        if gk == "c" or gk.startswith("a:"):
            return implicit
        if g.kind == "name":
            k = m.kinds.get(g.s, "")
            return k in ["b:typing.Generic", "b:typing_extensions.Generic", "b:typing.Protocol", "b:typing_extensions.Protocol"]  # (Protocol[T] too)
        if g.kind == "attr" and (g.s == "Generic" or g.s == "Protocol") and g.kids[0].kind == "name":
            k = m.kinds.get(g.kids[0].s, "")
            return k == "b:typing" or k == "b:typing_extensions"
        return False

    def bpath(self, e: Node) -> str:
        # what a name or an attribute chain on one names in a builtin module ("collections.abc.Mapping"), or ""
        k = self.kind_of(e)
        if k.startswith("b:") or e.kind == "name":
            return k[2:] if k.startswith("b:") else ""  # (also a user module's attribute: collections.abc)
        p = self.bpath(e.kids[0]) if e.kind == "attr" else ""
        return p + "." + e.s if p != "" else ""

    def mod_of(self, e: Node) -> str:
        # the user module that name or attribute e names in module dm (pkg.mod, where import
        # pkg.mod binds pkg), or ""
        if e.kind == "name":
            k = self.dm.kinds.get(e.s, "")
            return k[2:] if k.startswith("m:") and k[2:] in self.mods else ""
        p = self.mod_of(e.kids[0]) if e.kind == "attr" else ""
        k = self.mods[p].kinds.get(e.s, "") if p != "" else ""
        if k.startswith("m:") and k[2:] in self.mods:
            return k[2:]
        return p + "." + e.s if p != "" and k == "" and p + "." + e.s in self.mods else ""

    def tv_named(self, e: Node) -> bool:
        # is name e a TypeVar of module dm (typevar), or another module's that an import binds
        # there: its kind names it as its own module's records it ("t:", see bindings); or is e
        # a user module's attribute that names one there (visitors.T)
        if e.kind == "attr":
            p = self.mod_of(e.kids[0])
            if p == "":
                return False
            dm = self.dm
            self.dm = self.mods[p]
            r = self.tv_named(mk("name", e.s, e.line, []))
            self.dm = dm
            return r
        if e.kind != "name":
            return False
        if self.typevar(e):
            return True
        k = self.dm.kinds.get(e.s, "")
        if not k.startswith("t:"):
            return False
        for x in self.mods:
            q = self.mods[x].q
            if q != "" and k[2:].startswith(q) and "$" not in k[2 + len(q) :]:
                dm = self.dm
                self.dm = self.mods[x]
                r = self.typevar(mk("name", k[2 + len(q) :], e.line, []))
                self.dm = dm
                return r
        return False

    def typevar(self, e: Node) -> bool:
        # is name e a module global that only e = TypeVar(...) (or TypeVarTuple(...)) statements
        # bind, typing's (each one is Gen.typevar_def's): '|' of it and subscripts holding it run
        # typing's code
        if e.s not in self.dm.tvars or len(self.dm.tvars[e.s]) == 0 or e.s in self.dm.fnglobal:
            return False
        for c in self.dm.tvars[e.s]:
            if self.bpath(c) != "typing.TypeVar" and self.bpath(c) != "typing.TypeVarTuple":
                return False
        return True

    def kind_of(self, e: Node) -> str:
        # what a name, or an attribute of a user module (a.b), is bound to in module dm, or ""
        if e.kind == "name":
            return self.dm.kinds.get(e.s, "")
        b = self.kind_of(e.kids[0]) if e.kind == "attr" else ""
        return self.mods[b[2:]].kinds.get(e.s, "") if b.startswith("m:") and b[2:] in self.mods else ""

    def simplify(self, m: Mod, blk: Node, scope: dict[str, bool]) -> None:
        # what the loader decides about blk before anything else (scope: the names that the function
        # or class blk is in binds itself, which hide the module's): the if statements and optional
        # imports CPython decides at import time (static_if(), optional()) leave what runs in their
        # place; a module-level alias of a def or class (bisect = bisect_right) binds the same
        # function or class, and is no statement at run time
        out: list[Node] = []
        added: list[str] = []  # (what an import in blk binds is sure only within blk)
        for i in range(len(blk.kids)):
            st = blk.kids[i]
            if blk is m.body:
                self.pos = i
            if blk is m.body and st.kind == "assign" and st.kids[0].kind == "name" and st.kids[0].s in m.flagat and m.flagat[st.kids[0].s] == i:
                # (name = <a test of the platform>: the bool it is, as a literal, platform_flags())
                st.kids[1] = mk("True" if m.flagval[st.kids[0].s] == 1 else "False", "", st.line, [])
            self.fold_tests(m, st, scope)
            if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "attr" and st.kids[0].s == "__doc__" and st.kids[0].kids[0].kind == "name" and blk is m.body:
                # f.__doc__ = g.__doc__: the docstrings of functions and classes cannot be read in
                # Pystachy, so this is dropped; a read of a module's __doc__ that it assigns is an error
                self.docsets.append(mk("docset", st.kids[0].kids[0].s, st.line, []))
                self.docsetm.append(m)
                continue
            run: list[Node] = []
            tc = self.tc_test(m, st.kids[0], scope) if blk is m.body and not self.incls and st.kind == "if" else 0
            for d in (st.kids[1].kids if tc == 1 else st.kids[2].kids) if tc != 0 else NOKIDS:
                if d.kind == "import" and d not in m.tcimports:
                    m.tcimports.append(d)  # (what annotations may name: type_only())
            if self.static_if(m, st, scope, run) or self.flag_switch(st, out, run) or self.optional(m, st, run, False) or (blk is m.body and self.unbound_try(m, st, out, blk.kids[i + 1 :], run)):
                b = mk("block", "", st.line, run)
                self.simplify(m, b, scope)
                out.extend(b.kids)
            else:
                out.append(st)
                for a in st.kids if st.kind == "import" and blk is not m.body else NOKIDS:
                    if special_import(st, a) and a.s not in self.fsure:
                        self.fsure[a.s] = True
                        added.append(a.s)
                c = st.kids[0] if st.kind == "subclass" else st  # (class C(object) too: see deftime)
                inner = scope_names(c) if c.kind == "def" or c.kind == "class" else scope
                decl: dict[str, bool] = {}
                types: dict[str, Node] = {}
                held: dict[str, int] = {}
                pos = self.pos
                fs = self.fs
                fsure = self.fsure
                incls = self.incls
                if st.kind == "def":
                    globals_in(st.kids[2].kids, decl)
                    local_types(st.kids[2].kids, types)
                    self.pos = -1
                    self.fs = own_specials(st)
                    self.fsure = {}
                elif c.kind == "class":
                    self.incls = True
                    scope_globals(c.kids[0].kids, held)
                for kid in c.kids:
                    if kid.kind == "block":
                        self.simplify(m, kid, inner)
                    elif kid.kind == "except":
                        self.simplify(m, kid.kids[1], inner)
                self.pos = pos
                self.fs = fs
                self.fsure = fsure
                self.incls = incls
                if st.kind == "def":
                    self.dropped_locals(st, inner, decl, types)
                elif c.kind == "class":
                    self.dropped_globals(c, held)
        for nm in added:
            del self.fsure[nm]
        blk.kids = out

    def fold_tests(self, m: Mod, n: Node, scope: dict[str, bool]) -> None:
        # the conditional expressions in n, but in its blocks (which simplify() takes), lambdas and
        # comprehensions, whose test decide() decides with nothing else to run: what runs, in place
        for i in range(len(n.kids)):
            k = n.kids[i]
            while k.kind == "ifexp":
                pre: list[Node] = []
                r = self.decide(m, k.kids[0], scope, pre)
                if r < 0 or len(pre) > 0:
                    break
                k = k.kids[1] if r == 1 else k.kids[2]
                n.kids[i] = k
            if k.kind != "block" and k.kind != "except" and k.kind != "lambda" and k.kind != "listcomp" and k.kind != "asynccomp":
                self.fold_tests(m, k, scope)

    def dropped_globals(self, c: Node, held: dict[str, int]) -> None:
        # a global statement in class c's body holds for the whole body in CPython, also in code
        # simplify() dropped (held: the names the body declared global before, each with its
        # statement's line), so x = 2 further on binds the module's x: such a statement is kept,
        # and the class is the error that a global statement in a class body is
        now: dict[str, int] = {}
        scope_globals(c.kids[0].kids, now)
        kept: list[Node] = []
        for nm in held:
            if nm not in now:
                kept.append(mk("global", "", held[nm], [mk("name", nm, held[nm], [])]))
        c.kids[0].kids = kept + c.kids[0].kids

    def dropped_locals(self, d: Node, before: dict[str, bool], decl: dict[str, bool], types: dict[str, Node]) -> None:
        # what function d binds only in code simplify() dropped still decides its scope in CPython: a
        # global statement there holds for the whole function (it is kept), and a name bound there is
        # a local that nothing binds, so a read of it raises UnboundLocalError. It is declared, with
        # the type of a binding that was dropped (types: x: T, or x = <constant>), as x: T declares
        # it; if none gives one, it is an error where d is compiled
        now: dict[str, bool] = {}
        globals_in(d.kids[2].kids, now)
        pre: list[Node] = []  # (the statements put first, each before the ones so far)
        for nm in decl:
            if nm not in now:
                pre.append(mk("global", "", d.line, [mk("name", nm, d.line, [])]))
        now = scope_names(d)  # (without pre's global statements, which only take decl's names out: before has none)
        read: dict[str, bool] = {}
        for nm in before:
            if nm not in now:
                read_names(d.kids[2], read)  # (one walk of the body, not one for each name)
                break
        for nm in before:
            msg = f"'{nm}' is local to {d.s}() only through code that is dropped at compile time (for the platform, TYPE_CHECKING or an import that fails), so a read of it raises UnboundLocalError; that is supported only where the dropped code annotates it with a supported type or assigns it a constant"
            if nm not in now and nm in read and nm in types:
                # (where the type is not supported, the message is msg: Gen.stmt())
                t = types[nm]
                pre.append(mk("annassign", msg, t.line, [mk("name", nm, t.line, []), t]))
            elif nm not in now and nm in read:
                pre.append(mk("badimport", msg, d.line, []))
        d.kids[2].kids = [pre[len(pre) - 1 - i] for i in range(len(pre))] + d.kids[2].kids
        early: dict[str, bool] = {}
        user: dict[str, bool] = {}
        closed: dict[str, bool] = {}
        import_reads(d.kids[2], {}, early, user, closed)
        self.unsure[str(d.line)] = {}
        self.checked[str(d.line)] = {}
        for nm in closed:
            if nm in user:
                self.unsure[str(d.line)][nm] = True
        for nm in early:
            if nm in user and nm not in closed:
                # (an import that may not have run before the read: as for one in a try, the import
                # sets a flag, and where it is not set the read raises CPython's UnboundLocalError, a
                # lambda's its NameError)
                self.checked[str(d.line)][nm] = True

    def tc_test(self, m: Mod, e: Node, scope: dict[str, bool]) -> int:
        # is e, the test of a top-level if statement, TYPE_CHECKING as decide() reads it (1), or not
        # TYPE_CHECKING (-1, also through further nots); else 0
        if e.kind == "unary" and e.s == "not":
            return -self.tc_test(m, e.kids[0], scope)
        if e.kind == "attr" and e.s == "TYPE_CHECKING" and e.kids[0].kind == "name" and self.special(m, e.kids[0].s, scope) == "typing":
            return 1
        if e.kind == "name" and (self.special(m, e.s, scope) == "typing.TYPE_CHECKING" or (e.s == "TYPE_CHECKING" and m.falseat >= 0 and m.falseat < self.pos)):
            return 1
        return 0

    def type_only(self) -> None:
        # the names the imports of if TYPE_CHECKING: branches (Mod.tcimports) bind, which CPython
        # never runs, for annotations alone (Mod.tkinds, see kind()): a class, function, alias or
        # module of a module that the program loads anyway, as an import would bind it; else why an
        # annotation cannot name it. Nothing is loaded for them, and code that reads such a name
        # still finds it unbound, as CPython does; also the main module's (self.order has it)
        for m in self.order:
            for st in m.tcimports:
                for a in st.kids:
                    if a.s == "" or a.s == "*" or a.s in m.kinds or a.s in m.tkinds or a.s in TYPING or a.s in PYBUILTINS:
                        continue  # (typing's names and the builtins keep their meaning, as without the import)
                    path = a.kids[1].s
                    if st.s.startswith("from."):
                        path = self.rel_path(m, st.s, path)
                    if path == "" or path == "typing" or path == "typing_extensions" or builtin_module(path):
                        continue  # (typing's names: Gen's own fallback; builtin modules: none of their classes)
                    why = f"'{a.s}' is imported only under if TYPE_CHECKING:, from module '{path}', which the program does not import, so an annotation cannot name it"
                    if st.s == "":
                        # import a.b binds the package a, import a.b as x (also as a) the module a.b,
                        # which the parser names: a, or a.b
                        mod = a.kids[0].s
                        m.tkinds[a.s] = "m:" + mod if mod in self.mods else "x:" + why
                        continue
                    x = a.kids[0].s[a.kids[0].s.rfind(".") + 1 :]
                    src = self.mods[path] if path in self.mods else None
                    k = src.kinds.get(x, "") if src is not None else ""
                    if src is not None and (k == "f" or k == "c"):
                        m.tkinds[a.s] = "a:" + src.q + x
                    elif k.startswith("a:") or k.startswith("t:") or k.startswith("m:"):
                        m.tkinds[a.s] = k
                    elif path + "." + x in self.mods:
                        m.tkinds[a.s] = "m:" + path + "." + x
                    else:
                        m.tkinds[a.s] = "x:" + why

    def rel_path(self, m: Mod, s: str, path: str) -> str:
        # relative()'s module for from .x import y in m, or "" where it would fail (type_only(), whose
        # imports never run)
        if m.name == "" or (m.pdir == "" and "." not in m.name):
            return ""
        base = m.name if m.pdir != "" else m.name[: m.name.rfind(".")]
        for _ in range(len(s) - 5):
            if base == "":
                break
            base = base[: base.rfind(".")] if "." in base else ""
        if base == "":
            return ""
        return base + "." + path if path != "" else base

    def static_if(self, m: Mod, st: Node, scope: dict[str, bool], out: list[Node]) -> bool:
        # an if statement CPython decides at import time, as Pystachy does at compile time: a test of
        # the platform, of TYPE_CHECKING, in an imported module of __name__ == "__main__" or in module
        # code outside class bodies of False or 0 (decide()). Appends what runs to out; False if st
        # is none of these
        if st.kind != "if":
            return False
        pre: list[Node] = []
        r = self.decide(m, st.kids[0], scope, pre)
        if r < 0:
            return False
        out.extend(pre)
        out.extend(st.kids[1].kids if r == 1 else st.kids[2].kids)
        return True

    def flag_switch(self, st: Node, before: list[Node], out: list[Node]) -> bool:
        # if NAME: or if not NAME: right after NAME = True or NAME = False, in module code outside
        # class bodies (before: what runs before st in its block), as mypy's MYPYC = False then
        # if MYPYC: Bogus = ... else: Bogus = ...: nothing runs between the assignment and the
        # test, so CPython decides the test as the literal says. Only where the branch that does
        # not run assigns names, and only names that the branch that runs binds too, at its own
        # level: dropping it leaves each name a binding (an unbound global is an error: see Gen's
        # read of a name) and changes no other declaration. Appends what runs to out; False if st
        # is no such if
        if st.kind != "if" or self.pos < 0 or self.incls or len(before) == 0:
            return False
        t = st.kids[0]
        neg = t.kind == "unary" and t.s == "not"
        t = t.kids[0] if neg else t
        p = before[-1]
        if t.kind != "name" or p.kind != "assign" or len(p.kids) != 2 or p.kids[0].kind != "name" or p.kids[0].s != t.s or (p.kids[1].kind != "True" and p.kids[1].kind != "False"):
            return False
        r = 1 if (p.kids[1].kind == "True") != neg else 0
        run = st.kids[1].kids if r == 1 else st.kids[2].kids
        kept: dict[str, bool] = {}
        for x in run:
            # (only what it binds at its own level, which simplify() keeps: a binding in a block of
            # its own may be in code that simplify() drops too, as in if False: x = 1; and not
            # what a := in a value binds, which fold_tests() may drop: (x := 1) if False else 0)
            if x.kind == "assign" or (x.kind == "annassign" and len(x.kids) == 3):
                targets(x, kept, False)
            elif x.kind == "def" or x.kind == "class" or x.kind == "subclass":
                kept[x.s] = True
            elif x.kind == "import":
                binds([x], kept, True)
        for x in st.kids[2].kids if r == 1 else st.kids[1].kids:
            names: dict[str, bool] = {}
            binds([x], names, True)
            for tg in x.kids[:-1] if x.kind == "assign" else []:
                if tg.kind != "name":
                    return False
            if (x.kind != "assign" and x.kind != "pass") or len([nm for nm in names if nm not in kept]) > 0:
                return False
        out.extend(run)
        return True

    def optional(self, m: Mod, st: Node, out: list[Node], scan: bool) -> bool:
        # try: <imports, then other statements> / except ImportError: <handler> (an optional module,
        # accel_try()), decided at compile time: the imports run in order until one fails, because
        # its module is not found (the code of its packages runs first), because the module's code
        # raises ImportError at its top level (init_raise(): its code before the raise runs, guarded
        # so that it returns there), or because a from-import names what its module neither binds
        # nor has as a submodule. Then the handler that catches the exception runs; if none fails,
        # the rest of the body and the else block do. Appends what runs to out; False if st is not
        # such a try. Unless scan (init_raise() looking ahead), guarded() checks it later
        if not accel_try(st):
            return False
        line = st.line
        whole = f"{FILES[line // LINES]}:{line % LINES}"
        if self.keeps.get(whole, 0) < 0:
            # every import succeeds, and the code of the modules they import may raise ImportError
            # where it runs, which compile time cannot tell (circ_raises()): the try statement runs as
            # CPython runs it, its except clauses kept at run time for the imports too, as a try
            # statement of another kind (a pass first, so that it is not taken for an optional import)
            out.append(mk("try", st.s, line, [mk("block", "", st.kids[0].line, [mk("pass", "", line, [])] + st.kids[0].kids)] + st.kids[1:]))
            return True
        site = mk("pass", "", line, [])  # (for guarded(), which may make it an error)
        out.append(site)
        run: list[Node] = []  # the imports that succeed, then the one that fails
        bad = ""  # the module whose import fails
        exc = "ModuleNotFoundError"
        named = ""  # or the name a from-import of module bad fails to bind
        n = 0  # the import statements that run
        for x in st.kids[0].kids:
            if x.kind != "import" or bad != "":
                break
            n += 1
            ok: list[Node] = []
            p = ""
            for a in x.kids:
                p = a.kids[1].s if not x.s.startswith("from.") else self.relative(m, x.s, a.kids[1].s, x.line)
                i = 0
                while i >= 0 and bad == "" and not builtin_import(x, a) and (len(ok) == 0 or x.s == ""):
                    # each package on the way, then the module (once for a from-import), up to a
                    # builtin submodule (import collections.abc)
                    i = p.find(".", i + 1)
                    q = p[:i] if i >= 0 else p
                    if builtin_module(q):
                        break
                    f = self.init_fails(q) if self.modpath(q) != "" else "ModuleNotFoundError"
                    if f != "":
                        bad = q
                        exc = f
                    else:
                        site.kids.append(mk("str", q, line, []))
                if bad != "":
                    break
                ok.append(a)
            subs: list[int] = []  # the names that are submodules, which run their code
            gone = len(x.kids)  # the first name that is neither bound by module p nor a submodule
            for j in range(len(x.kids) if x.s != "" and bad == "" and not builtin_module(p) else 0):
                # CPython's fromlist: each name module p does not bind is imported as its submodule
                # (one that is not found is passed over), then the names are bound
                xn = x.kids[j].kids[0].s[x.kids[j].kids[0].s.rfind(".") + 1 :]
                r = 2 if bad != "" or x.kids[j].s == "*" else self.binds_name(m, p, xn)
                if r == 1:
                    # (CPython's handler runs if x is not bound by then)
                    site.kind = "badimport"
                    site.s = f"cannot tell whether module '{p}' has bound '{xn}' when this optional import runs (it binds '{xn}' in a branch, deletes it, only annotates it, binds it in a function or by a star import, or its code is still running): not supported"
                    site.kids = []
                    return True
                if r == 2:
                    continue
                if self.modpath(p + "." + xn) == "":
                    gone = min(gone, j)
                    continue
                f = self.init_fails(p + "." + xn)
                if f != "":
                    bad = p + "." + xn
                    exc = f
                else:
                    subs.append(j)
                    site.kids.append(mk("str", p + "." + xn, line, []))
            for j in range(len(x.kids) if x.s != "" and bad == "" and builtin_module(p) else 0):
                # a name that Pystachy's builtin module lacks: as one that a module does not bind
                if x.kids[j].s != "*" and not builtin_has(p, x.kids[j].kids[0].s[len(p) + 1 :]):
                    gone = min(gone, j)
            if bad == "" and gone < len(x.kids):
                bad = p
                exc = "ImportError"
                named = x.kids[gone].kids[0].s[x.kids[gone].kids[0].s.rfind(".") + 1 :]
                ok = x.kids[:gone]
            elif bad != "" and x.s != "":
                ok = x.kids[:0]  # (a submodule's ImportError comes before any name is bound)
            if len(ok) == len(x.kids):
                run.append(x)
            elif len(ok) > 0:
                run.append(mk("import", x.s, x.line, ok))
            for j in subs:
                if j >= len(ok):
                    # a submodule that runs its code, though the statement does not bind it
                    sub = p + "." + x.kids[j].kids[0].s[x.kids[j].kids[0].s.rfind(".") + 1 :]
                    run.append(mk("import", "", line, [mk("alias", "", line, [mk("str", sub, line, []), mk("str", sub, line, [])])]))
        h = 0  # the handler that catches the exception
        for j in range(1, len(st.kids)):
            if st.kids[j].kind == "except" and h == 0:
                t = st.kids[j].kids[0]
                for e in t.kids if t.kind == "tuple" else [t]:
                    if e.s == "ImportError" or e.s == exc:
                        h = j
        missing = bad != "" and exc == "ModuleNotFoundError" and self.modpath(bad) == ""
        if bad != "" and not missing and named == "":
            site.s = bad
        key = f"{FILES[line // LINES]}:{line % LINES}" if bad == "" else ""
        if not scan:
            self.sites.append(site)
            self.sitem.append(m)
            self.siterest.append(mk("block", "", line, st.kids[0].kids[n:] if bad == "" else st.kids[0].kids[:0]))
            self.sitetry.append(st)
            self.sitekey.append(key)
            self.sitetop.append(-1 if self.pos >= 0 and self.incls else 1 if self.pos >= 0 else 0)
        if key in self.keeps and n < len(st.kids[0].kids):
            # every import succeeds, and the statements after them may raise a subclass of
            # ImportError (keep_site()): they run in a try statement of their own, with the except
            # clauses and the else block, as CPython runs them (also for scan(), whose names they bind
            # only maybe). The statements up to the last def or class statement of those that run
            # nothing that may raise (keep_site()'s lead) run first, before the try statement
            at = n + self.keeps[key]
            out.extend(st.kids[0].kids[:at])
            out.append(mk("try", st.s, line, [mk("block", "", st.kids[0].line, st.kids[0].kids[at:])] + st.kids[1:]))
            return True
        if bad == "" or h == 0:
            # every import succeeds, or the exception is not caught: the body runs (the failing
            # module's raise ends the program, as in CPython), then the else block
            out.extend(st.kids[0].kids)
            for e in st.kids[1:]:
                if e.kind == "block" and e.s == "else":
                    out.extend(e.kids)
            return True
        b = st.kids[h].kids[1]
        lost = ""  # the module that is not found, where module bad fails because its own import of it does
        if not missing and named == "" and exc == "ModuleNotFoundError":
            lost = self.mods[bad].missing if bad in self.mods else self.missc.get(bad, "")
        if st.kids[h].s != "" or may_end(b, True) or ((missing or lost != "") and may_end(b, False)):
            # the handler needs the exception, or may end the program where the module is not found
            # (CPython may find it: a module of its standard library, or an installed package): the
            # module is required
            if named != "":
                msg = f"cannot import name '{named}' from '{bad}', and an except clause that re-raises or names the exception is not supported"
            elif missing:
                why = "names the exception (as " + short(st.kids[h].s) + ")" if st.kids[h].s != "" else "re-raises the exception" if may_end(b, True) else "may end the program"
                msg = f"module '{bad}' is not supported: it is not a builtin module and there is no {bad[bad.rfind('.') + 1 :]}.py on the module path; an optional import whose except clause {why} needs its module"
            elif lost != "" and st.kids[h].s == "" and not may_end(b, True):
                msg = f"module '{lost}' is not supported: it is not a builtin module and there is no {lost[lost.rfind('.') + 1 :]}.py on the module path (module '{bad}' needs it); an optional import whose except clause may end the program needs its module"
            else:
                msg = f"module '{bad}' raises {exc} as it initializes, and an except clause that re-raises or names the exception is not supported"
            out.append(mk("badimport", msg, line, []))
            return True
        out.extend(run)
        par = bad if named != "" else bad[: bad.rfind(".")] if missing and "." in bad else "" if missing else bad
        if par != "" and not builtin_module(par):
            # the code of the failing module's packages runs (and its own until its raise), binding nothing
            al = mk("alias", "", line, [mk("str", par, line, []), mk("str", par, line, [])])
            if not missing and named == "":
                al.kids.append(mk("guard", "", line, []))
            out.append(mk("import", "", line, [al]))
        out.extend(b.kids)
        return True

    def unbound_try(self, m: Mod, st: Node, before: list[Node], after: list[Node], out: list[Node]) -> bool:
        # a try that tests whether names are bound, a statement of module m's code (before: the
        # statements that run before it, where simplify() has decided them; after: those after
        # it), decided at compile time where nothing but the try itself binds them: no other
        # statement of m's code, no global statement of a function, no star import and, in a
        # package, no import of its submodule of that name. A try whose first statement reads, or
        # assigns, such a name (or a tuple or list of names among which it is) that is no builtin
        # of CPython 3.13 raises NameError before anything else of it runs (Python 2's basestring,
        # Windows' WindowsError): the first handler that catches it runs, unless it names it (as
        # e) or may re-raise it. But where the try binds the name (unicode = str in its handler),
        # another module may have assigned it through m first, if m imports a user module before
        # the try: then the try runs. A try whose statements only read builtins (or assign them to
        # names: text_type = str) raises nothing: its body runs, then its else block. Appends what
        # runs to out; False if st is no such try, or has a finally clause
        if st.kind != "try" or st.s != "" or self.incls or len(st.kids[0].kids) == 0:
            return False
        first = st.kids[0].kids[0]
        e = first.kids[-1] if first.kind == "assign" or first.kind == "expr" else first
        if e.kind != "name" and e.kind != "tuple" and e.kind != "list":
            return False
        for h in st.kids[1:]:
            if h.kind == "block" and h.s == "finally":
                return False
        other: dict[str, bool] = {}
        rest = before + after
        binds(rest, other, True)
        for x in rest:
            bound_in(x, other)
        fn_globals(mk("block", "", st.line, rest), other)
        fn_globals(st, other)
        if "*" in other:
            return False
        unbound: list[str] = []  # (the first statement's names that are surely not bound)
        pure = True  # (each statement only reads builtins, or assigns them to names)
        kept: list[Node] = []  # (and those that assign)
        for j in range(len(st.kids[0].kids)):
            x = st.kids[0].kids[j]
            e = x.kids[-1] if x.kind == "assign" or x.kind == "expr" else x
            names = [e] if e.kind == "name" else e.kids if e.kind == "tuple" or e.kind == "list" else e.kids[:0]
            pure = pure and len(names) > 0
            for t in x.kids[:-1] if x.kind == "assign" else NOKIDS:
                pure = pure and t.kind == "name"
            for nm in names:
                if nm.kind != "name" and j == 0:
                    return False
                pure = pure and nm.kind == "name" and nm.s in PYBUILTINS and nm.s not in other
                if j == 0 and not (nm.s in PYBUILTINS or nm.s in MODNAMES or nm.s.startswith("__") or nm.s in other):
                    if m.pdir == "" or self.modpath(m.name + "." + nm.s) == "":
                        unbound.append(nm.s)
            if x.kind == "assign":
                kept.append(x)
        if pure:
            out.extend(kept)  # (a read of a builtin does nothing)
            for h in st.kids[1:]:
                if h.kind == "block" and h.s == "else":
                    out.extend(h.kids)
            return True
        own: dict[str, bool] = {}
        binds([st], own, True)
        fn_globals(st, own)
        if m.name != "" and imports_user(mk("block", "", st.line, before)):
            unbound = [u for u in unbound if u not in own]
        if len(unbound) == 0:
            return False
        for h in st.kids[1:]:
            catch = False
            for x in (h.kids[0].kids if h.kids[0].kind == "tuple" else [h.kids[0]]) if h.kind == "except" else NOKIDS:
                if x.kind == "omit" or (x.kind == "name" and x.s in ["NameError", "Exception", "BaseException"] and x.s not in m.rebound):
                    catch = True
                elif x.kind != "name" or x.s not in PYBUILTINS or x.s in m.rebound:
                    return False  # (a class that may be NameError's)
            if catch and (h.s != "" or may_end(h.kids[1], True)):
                return False  # (as e, or a bare raise: the handler needs the exception)
            if catch:
                out.extend(h.kids[1].kids)
                return True
        return False

    def binds_name(self, m: Mod, p: str, x: str) -> int:
        # has module p's code bound x itself when a from-import in module m takes x from it: 2 surely,
        # 1 maybe (in a branch, by a function's global statement or a star import, ...), 0 not. A
        # module not loaded yet runs its code to its end (what static_if() and optional() leave of
        # it); one whose code is running (a circular import, or p is m) has run it up to that import
        if x == "__doc__":
            return 2  # (every module has one: Mod.doc)
        path = self.mods[p].path if p in self.mods else self.modpath(p)
        if not path.endswith(".py"):
            return 0  # (a namespace package binds nothing)
        t = self.mods[p] if p in self.mods and p != m.name else Mod(p, path, path[:-12] if path.endswith("/__init__.py") else "")
        maybe = t.maybe
        if p == m.name:
            # (what the statements before it bind, found once for all the optional imports in them)
            end = self.pos if self.pos >= 0 else len(m.body.kids)
            if self.ownkids is not m.body.kids or self.ownpos > end:
                self.ownkids = m.body.kids
                self.ownpos = 0
                self.ownsure = {}
                self.ownmaybe = {}
            for st in m.body.kids[self.ownpos : end]:
                surely_binds(st, self.ownsure, self.ownsure)
                for nm in rebound([st], True):
                    self.ownmaybe[nm] = True
            self.ownpos = end
            t.sure = self.ownsure
            maybe = self.ownmaybe
        elif p not in self.mods:
            if path not in self.rawbound:
                self.scan(t)
            t.sure = self.rawsure[path]
            maybe = self.rawbound[path]
        elif t.done or self.pos < 0:
            maybe = {x: True} if x in t.kinds else {}  # (its code has run to its end, or may have)
        return 2 if x in t.sure else 1 if x in maybe or x in t.fnglobal or "*" in maybe else 0

    def scan(self, t: Mod) -> None:
        # what module t's code binds, not loaded yet: surely (at its top level), and maybe
        self.rawbound[t.path] = {"*": True}  # (while it is scanned: a module that imports t back cannot tell)
        self.rawsure[t.path] = {}
        t.body = self.parse(t.path, t.name)
        self.prescan(t)
        pos = self.pos
        fs = self.fs
        incls = self.incls
        self.fs = Mod("", "", "")
        self.incls = False
        kept: list[Node] = []
        sure: dict[str, bool] = {}
        self.folded(t, t.body.kids, kept, sure, True)
        self.pos = pos
        self.fs = fs
        self.incls = incls
        self.rawbound[t.path] = rebound(kept, True)
        self.rawsure[t.path] = sure

    def folded(self, t: Mod, body: list[Node], kept: list[Node], sure: dict[str, bool], top: bool) -> None:
        # the statements of module t's code (body) that run where static_if() and optional() decide
        # (kept), and the names they surely bind
        for i in range(len(body)):
            if top:
                self.pos = i
            run: list[Node] = []
            if self.static_if(t, body[i], {}, run) or self.optional(t, body[i], run, True) or (top and self.unbound_try(t, body[i], kept, body[i + 1 :], run)):
                self.folded(t, run, kept, sure, False)
            else:
                kept.append(body[i])
                surely_binds(body[i], sure, sure)

    def binds_surely(self, p: str, x: str) -> bool:
        # does module p's code bind x at its top level for sure (not only in an if, try or loop)
        path = self.mods[p].path if p in self.mods else self.modpath(p)
        if not path.endswith(".py"):
            return False
        bound: dict[str, bool] = {}
        for st in self.mods[p].body.kids if p in self.mods else self.parse(path, p).kids:
            surely_binds(st, bound, bound)
        return x in bound

    def fails_missing(self, path: str) -> Mod | None:
        # where a module on the way to module path (its packages, then itself) fails because an
        # import of a module that is not found does (Mod.missing): the module whose top-level
        # import that is; or None
        i = 0
        while i >= 0:
            i = path.find(".", i + 1)
            q = path[:i] if i >= 0 else path
            if q in self.mods and self.mods[q].missing != "" and self.mods[q].done:
                # (not a module whose code is running: a circular import of it runs no code)
                t = self.mods[q]
                seen: dict[str, bool] = {}
                while t.misvia != "" and t.misvia in self.mods and t.misvia not in seen:
                    seen[t.misvia] = True
                    t = self.mods[t.misvia]  # (the module whose own import is of the missing one)
                return t
        return None

    def required(self, path: str) -> None:
        # an import that is not optional runs the code of module path and of its packages: where
        # one of them fails because a module it imports is not found, that import's error. Only
        # an optional import decides that such a module fails (missing_import())
        lost = self.fails_missing(path)
        if lost is not None:
            self.find(lost.missing, lost.missline)

    def init_fails(self, name: str) -> str:
        # the exception module name's code raises at its top level for sure (init_raise()), or ""
        if name in self.mods:
            return self.mods[name].fails
        p = self.modpath(name)
        if name in self.failc or name in self.scanning or not p.endswith(".py"):
            # (a module whose code imports it back finds it half run; a namespace package has no code)
            return self.failc.get(name, "")
        t = Mod(name, p, p[:-12] if p.endswith("/__init__.py") else "")
        t.body = self.parse(p, name)
        self.prescan(t)
        r: list[Node] = []
        pos = self.pos
        fs = self.fs
        incls = self.incls
        self.fs = Mod("", "", "")  # (t's code is not in the function or class body simplify() may be in)
        self.incls = False
        # (name stays marked as being scanned until import_missing() has run for it: a package
        # whose code imports its own submodule, whose import of a missing module fails, finds
        # the package half run, as CPython does, rather than scanning it again for ever)
        self.scanning[name] = True
        self.init_raise(t, t.body.kids, r, True)
        self.pos = pos
        self.fs = fs
        self.incls = incls
        if len(r) > 0 and r[0].kind == "import":
            self.missc[name] = self.import_missing(t, r[0])
            self.failc[name] = "ModuleNotFoundError"
        else:
            self.failc[name] = import_error(r[0].kids[0]) if len(r) > 0 else ""
        del self.scanning[name]
        return self.failc[name]

    def import_missing(self, m: Mod, st: Node) -> str:
        # the module that is not found where import statement st of module m's code runs, so that
        # the import surely raises ModuleNotFoundError, or "": the module its first name asks for,
        # a package on the way to it, or the module that one of those surely fails to import in
        # the same way at its own top level (ssl's import of _ssl, where a program imports ssl)
        a = st.kids[0]
        if a.kids[1].s == "typing_extensions" or builtin_import(st, a):
            return ""
        p = a.kids[1].s if not st.s.startswith("from.") else self.relative(m, st.s, a.kids[1].s, st.line)
        i = 0
        while i >= 0:
            i = p.find(".", i + 1)
            q = p[:i] if i >= 0 else p
            if builtin_module(q):
                return ""
            if self.modpath(q) == "":
                return q
            if self.import_fails(q):
                return self.mods[q].missing if q in self.mods else self.missc.get(q, "")
        return ""

    def import_fails(self, q: str) -> bool:
        # does an import of module q, which is found, surely raise because q's own code does: not
        # while q's code is running, as a circular import finds the module half run and succeeds
        if q in self.mods and not self.mods[q].done:
            return False
        return self.init_fails(q) != ""

    def missing_import(self, m: Mod, st: Node) -> Node:
        # st, the top-level import of module m's code that surely fails because a module is not
        # found (init_raise()), becomes what CPython's import does before it raises, then the
        # raise of ModuleNotFoundError, which load() makes the module's top-level raise: the code
        # of the packages on the way runs, and that of a module which fails in the same way, up
        # to its own raise. The statements after it never run and are left out: they may read
        # what the missing module would bind. A module that fails so can only be imported by an
        # optional import, whose handler runs then; any other import of it is the error of the
        # import that fails (import_stmt())
        line = st.line
        miss = self.import_missing(m, st)
        a = st.kids[0]
        p = a.kids[1].s if not st.s.startswith("from.") else self.relative(m, st.s, a.kids[1].s, line)
        new: list[Node] = []
        i = 0
        run = ""  # the last module on the way whose code runs: to its end, or to its own raise
        guard = False
        while i >= 0 and not guard:
            i = p.find(".", i + 1)
            q = p[:i] if i >= 0 else p
            if self.modpath(q) == "":
                break
            run = q
            guard = self.import_fails(q)
        if run != "":
            al = mk("alias", "", line, [mk("str", run, line, []), mk("str", run, line, [])])
            if guard:
                # (as an optional import of it: guarded() checks that nothing else of its code may raise ImportError)
                al.kids.append(mk("guard", "", line, []))
                site = mk("pass", "", line, [])
                site.s = run
                new.append(site)
                self.sites.append(site)
                self.sitem.append(m)
                self.siterest.append(mk("block", "", line, []))
                # (each site has an entry in every list guarded() reads: the import of run fails, so,
                # as for an optional import of a failing module, no key and no except clauses to keep)
                self.sitetry.append(mk("try", "", line, [mk("block", "", line, [])]))
                self.sitekey.append("")
                self.sitetop.append(1)
            new.append(mk("import", "", line, [al]))
        r = mk("raise", "", line, [mk("call", "", line, [mk("name", "ModuleNotFoundError", line, []), mk("str", f"No module named '{miss}'", line, [])])])
        new.append(r)
        del m.body.kids[self.pos :]
        m.body.kids.extend(new)
        m.missing = miss
        m.missline = line
        m.misvia = run if guard else ""
        # (what prescan() found of the statements left out no longer holds)
        m.spec = {}
        m.specat = {}
        self.prescan(m)
        return r

    def init_raise(self, m: Mod, body: list[Node], out: list[Node], top: bool) -> bool:
        # the raise of ImportError (or ModuleNotFoundError) that module m's code reaches for sure at its
        # top level (body, if top), where simplify() leaves it, goes to out; True if it is found
        for i in range(len(body)):
            st = body[i]
            if top:
                self.pos = i
            run: list[Node] = []
            if st.kind == "raise" and len(st.kids) > 0 and import_error(st.kids[0]) != "":
                out.append(st)
                return True
            if top and st.kind == "import" and "ModuleNotFoundError" not in m.rebound and "*" not in m.rebound and self.import_missing(m, st) != "":
                # (an import of a module that is not found raises as surely: missing_import(),
                # whose raise names the builtin exception, which the module must not rebind)
                out.append(st)
                return True
            if (self.static_if(m, st, {}, run) or self.optional(m, st, run, True) or (top and self.unbound_try(m, st, body[:i], body[i + 1 :], run))) and self.init_raise(m, run, out, False):
                return True
        return False

    def guarded(self) -> None:
        # an optional import is decided at compile time, so the code that runs in its try must not
        # raise ImportError in another way: neither what the modules it imports run at import (and
        # the modules they import) nor the statements after the imports, by a raise of their own or
        # by a call, if a function of the program may raise ImportError. The site (a pass statement
        # where the try was) becomes an error where it is compiled. A subclass of ImportError, which
        # these do not find, may be raised by the statements after the imports: keep_site() finds
        # where they keep the except clauses at run time, which the driver's next load does
        # (NeedHandlers, driver.load_program)
        back: dict[str, str] = {}  # what failing() found, by the failing module and the importing one
        fam: dict[str, bool] = {}  # (import_family(), once a site may need it)
        for i in range(len(self.sites)):
            s = self.sites[i]
            m = self.sitem[i]
            seen: dict[str, bool] = {}
            why = ""
            for x in s.kids:
                if x.s in self.mods and why == "":
                    why = self.why(self.raises(self.mods[x.s], "", seen), f"the code of module '{x.s}'")
            key = s.s + " " + m.name
            if s.s in self.mods and why == "" and key not in back:
                back[key] = self.failing(self.mods[s.s], m)
            if s.s in self.mods and why == "":
                why = back[key]
            r = 0
            if why == "":
                r = self.raises_in(self.siterest[i], m, False, seen)
                why = self.why(r, "the code that runs in the try")
            circ = why == "" and not self.nokeep and len(self.early) > 0 and self.sitekey[i] != "" and self.sitekey[i] not in self.keeps and self.sitetop[i] >= 0 and self.circ_raises(s, {})
            s.kids = []
            if why != "":
                s.kind = "badimport"
                s.s = why
            elif circ:
                self.newkeeps[self.sitekey[i]] = -1  # (the whole try statement: optional())
            elif not self.nokeep and self.sitekey[i] != "" and self.sitekey[i] not in self.keeps:
                lead = self.keep_site(i, r, fam)
                if lead >= 0:
                    self.newkeeps[self.sitekey[i]] = lead
        if len(self.newkeeps) > 0:
            raise NeedHandlers()

    def circ_raises(self, n: Node, seen: dict[str, bool]) -> bool:
        # may the code of the modules that n names (an optional import's site: the modules whose
        # code runs in its try) or imports at its top level raise ImportError where a circular import
        # runs a from-import of a function or class before its statement binds it (early_take())?
        named = n.kind == "uimport" or n.kind == "pass"  # (a site is a pass statement)
        for x in n.kids:
            if named and (x.kind == "str" or x.kind == "guard"):
                if x.s in self.mods and x.s not in seen:
                    seen[x.s] = True
                    if x.s in self.early or self.circ_raises(self.mods[x.s].body, seen):
                        return True
            elif x.kind != "def" and self.circ_raises(x, seen):
                return True
        return False

    def keep_site(self, i: int, r: int, fam: dict[str, bool]) -> int:
        # do the statements after the imports of optional import i, which all succeed, keep its
        # except clauses at run time (#1504)? Where the program may raise a subclass of ImportError
        # (a class whose bases name one, import_family()) and these statements may raise an
        # exception (r: raises_in() found a call or an operator; or a raise or an attribute's read).
        # Where the program then does not compile, it is compiled as before, keeping none
        # (driver.compile_program): so neither does a site whose try statement would not compile,
        # which these, the except clauses or the else block show, or could change what runs where
        # no exception is raised. Those are a site in a class body; statements that define a
        # function or class or import a module; names, also an except clause's as name, that the
        # imports bind (json = None), or that module code binds to anything but a variable; a
        # dunder name other than __version__, which only module code's top level binds as it means
        # (__all__); and a builtin's name (len = ...), which a read takes for a NameError where the
        # except clause has not bound it. But the statements up to the last def or class statement
        # that run nothing that may raise (quiet()) run before the try statement, where CPython runs
        # them alike, as none of them can reach an except clause: how many (the lead), or -1 where
        # the site keeps none
        rest = self.siterest[i]
        if len(rest.kids) == 0 or self.sitetop[i] < 0 or not (r > 0 or has_kind(rest, "raise") or has_kind(rest, "attr")):
            return -1
        if len(fam) == 0:
            fam["ImportError"] = True
            fam["ModuleNotFoundError"] = True
            more = True
            while more:
                more = False
                for t in self.order:
                    more = import_family(t.body, fam) or more
                    for x in t.kinds:
                        if t.kinds[x].startswith("a:") and last_name(t.kinds[x]) in fam and x not in fam:
                            fam[x] = True  # (from errors import Missing as E)
                            more = True
        if len(fam) == 2:
            return -1
        m = self.sitem[i]
        lead = 0
        for j in range(len(rest.kids)):
            if not self.quiet(rest.kids[j], m):
                break
            if rest.kids[j].kind == "def" or rest.kids[j].kind == "class":
                lead = j + 1
        if lead == len(rest.kids):
            return -1  # (nothing left that may raise: an annotation's attribute read, which runs nothing)
        body: list[Node] = list(rest.kids[lead:])
        for h in self.sitetry[i].kids[1:]:
            body.extend(h.kids[1].kids if h.kind == "except" else h.kids)
        for st in body:
            if has_kind(st, "def") or has_kind(st, "class") or has_kind(st, "subclass") or has_kind(st, "import") or has_kind(st, "uimport"):
                return -1
        names: dict[str, bool] = {}
        binds(body, names, True)
        for h in self.sitetry[i].kids[1:]:
            if h.kind == "except" and h.s != "":
                # (an except clause's as name, which CPython unbinds after the handler: where the
                # imports bind it, `except ImportError as json` would keep the module bound)
                names[h.s] = True
        imported: dict[str, bool] = {}
        binds([d for d in self.sitetry[i].kids[0].kids if d.kind == "import"], imported, True)
        for x in names:
            if (x.startswith("__") and x.endswith("__") and x != "__version__") or x in PYBUILTINS or x in imported or (self.sitetop[i] == 1 and m.kinds.get(x, "v") != "v"):
                return -1
        return lead

    def quiet(self, st: Node, m: Mod) -> bool:
        # does statement st of module m, after an optional import's imports, run nothing that may
        # raise an exception: no call, operator, attribute's read, raise or import, but for what a
        # def or class statement does not run (a function's body, and the annotations, which call
        # nothing: raises_in()). So a def or class statement without decorators or bases, whose
        # defaults and class body are such, is quiet
        if self.raises_in(st, m, False, {}) > 0:
            return False
        return still(st)

    def failing(self, t: Mod, m: Mod) -> str:
        # what keeps an optional import in module m of module t, whose code raises ImportError at its
        # top level, from being decided: t's code may raise it otherwise, or import m back (CPython's
        # import then finds m half run, and succeeds); the message, or ""
        why = self.why(self.raises(t, t.name, {}), f"the code of module '{t.name}', besides its top-level raise,")
        if why == "" and self.imports_mod(t.body, m.name, {}, False):
            return f"module '{t.name}' imports this module as its code runs, before that raises ImportError: an optional import of it here is not supported"
        if why == "" and self.imports_mod(t.body, m.name, {}, True) and self.raises_in(t.body, t, True, {}) > 0:
            return f"module '{t.name}' may import this module as its code runs (through a call), before that raises ImportError: an optional import of it here is not supported"
        return why

    def why(self, r: int, what: str) -> str:
        # the message for code that may raise ImportError (raises_in() found r), or ""
        tail = "which the except clause would catch: not supported (Pystachy decides optional imports at compile time)"
        if r == 2:
            return f"{what} may raise ImportError, {tail}"
        for t in self.order if r == 1 and self.fn == "?" else self.order[:0]:
            if self.fn == "?" or self.fn == "":
                self.fn = self.fn_raises(t, t.body)
        if r == 1 and self.fn != "":
            return f"{what} may raise ImportError through a call (function {self.fn} may raise it), {tail}"
        return ""

    def fn_raises(self, t: Mod, n: Node) -> str:
        # the first function or method in code n of module t that may raise ImportError, by a raise of
        # its own or by an import of a module whose code may: its name, or ""
        for k in n.kids:
            if k.kind == "def" and self.raises_in(k.kids[2], t, False, {}) == 2:
                return f"{t.name + '.' if t.name != '' else ''}{k.s}()"
            r = self.fn_raises(t, k) if k.kind != "def" else ""
            if r != "":
                return r
        return ""

    def raises(self, m: Mod, ok: str, seen: dict[str, bool]) -> int:
        # may module m's code, as it runs at import, raise ImportError (other than the top-level raise
        # of module ok, which an optional import guards)? As raises_in()
        if m.name != ok and m.name in self.rmemo:
            return self.rmemo[m.name]
        if m.name in seen:
            self.rcyc = True  # (its code runs already, or was counted: a result that includes it is not its own)
            return 0
        top = len(seen) == 0  # (then what it finds is all its code may run, cycles or not)
        seen[m.name] = True
        cyc = self.rcyc
        self.rcyc = False
        r = self.raises_in(m.body, m, m.name == ok, seen)
        if m.name != ok and (top or not self.rcyc):
            self.rmemo[m.name] = r
        self.rcyc = self.rcyc or cyc
        return r

    def raises_in(self, n: Node, m: Mod, ok: bool, seen: dict[str, bool]) -> int:
        # may code n of module m raise ImportError as it runs (not the bodies of the functions it
        # defines)? 2 if by a raise of its own or of a module it imports, 1 if it may call a
        # function or method of the program (any call but of a builtin with constant arguments, an
        # operator, a truth test, ...), else 0
        k = n.kind
        if k == "raise" and len(n.kids) > 0 and import_error(n.kids[0]) != "" and not (ok and n.s == "init"):
            return 2
        if k == "call" and self.plain_call(n, m):
            return 0
        if k == "assign" and n.s == "from" and n.kids[-1].kind == "name" and owner(n.kids[-1].s) in self.mods and not self.binds_surely(owner(n.kids[-1].s), short(n.kids[-1].s)):
            return 2  # (from m import x, where m's code may leave x unbound: CPython raises ImportError)
        r = 0 if k in NOCALL else 1
        if k == "uimport":
            for x in n.kids:
                if x.kind == "str" and x.s in self.mods:
                    r = max(r, self.raises(self.mods[x.s], "", seen))
        own = k == "try" and catches_import(n) and not may_end(n, True)  # (a try whose clauses catch ImportError, and do not re-raise it)
        for i in range(len(n.kids)):
            if (k == "def" and (i == 1 or i == 2)) or (k == "annassign" and i == 1) or (k.endswith("param") and i == 0) or (own and i == 0):
                continue  # (a def runs its parameters' defaults and decorators, not its body; annotations call nothing)
            if r < 2:
                r = max(r, self.raises_in(n.kids[i], m, ok, seen))
        return r

    def plain_call(self, n: Node, m: Mod) -> bool:
        # a call of a builtin (that module m does not rebind) with constant arguments: print("loaded")
        f = n.kids[0]
        if f.kind != "name" or f.s not in PYBUILTINS or f.s in m.kinds:
            return False
        for a in n.kids[1:]:
            v = a.kids[0] if a.kind == "kw" else a
            if v.kind != "str" and v.kind != "int" and v.kind != "float" and v.kind != "None" and v.kind != "True" and v.kind != "False":
                return False
        return True

    def imports_mod(self, n: Node, name: str, seen: dict[str, bool], fns: bool) -> bool:
        # does code n import module name, itself or through the modules it imports (with fns, also
        # in the functions they define)?
        if n.kind == "uimport":
            for x in n.kids:
                if x.s == name:
                    return True
                if x.s in self.mods and x.s not in seen:
                    seen[x.s] = True
                    if self.imports_mod(self.mods[x.s].body, name, seen, fns):
                        return True
        for k in n.kids if fns or n.kind != "def" else NOKIDS:
            if self.imports_mod(k, name, seen, fns):
                return True
        return False

    def submodules(self) -> None:
        # a package that binds a name x itself (util = "a string") while the program imports its
        # submodule x too: the first import of the submodule rebinds the package's x to it, at a time
        # Pystachy cannot tell, unless the package's own code imports the submodule before it binds x
        # (from .parse import parse). Such an x is ambiguous (Mod.amb): reading it from another module
        # (qmod(), take()) or in the package's functions (qexpr()) is an error where it is compiled
        for t in self.order:
            for x in t.kinds:
                sub = t.name + "." + x
                if t.pdir != "" and sub in self.mods and t.kinds[x] != "m:" + sub and not self.own_first(t, x):
                    t.amb[x] = self.imports_mod(t.body, sub, {}, True)
        for i in range(len(self.taken)):
            n = self.taken[i]
            t = self.mods[n.kids[0].s]
            x = n.kids[1].s
            if n.kind == "takemid" and not (x in t.amb and not t.amb[x] and x not in t.fnglobal):
                # (attribute x of t is the submodule only once an import of it has rebound t's own x,
                # as for the last step, below; else CPython raises ImportError)
                n.kids[2].kind = "badimport"
                n.kids[2].s = self.ambiguous(t.name, x) if x in t.amb else f"import {n.kids[3].s} as {n.s}: '{t.name}.{x}' is the package's own '{x}', not its submodule (not supported: CPython raises ImportError)"
            elif n.kind != "takemid" and x in t.amb:
                # (import t.x as y runs the submodule's code after t's, so t's x is the submodule from
                # then on, unless the submodule's code may run within t's or a function of t rebinds x)
                sure = n.kind == "takesub" and not t.amb[x] and x not in t.fnglobal
                msg = self.ambiguous(t.name, x)
                if len(n.kids) > 2:
                    n.kids[2].kind = "pass" if sure else "badimport"  # (the copy of a variable)
                    n.kids[2].s = msg
                    n.kids[2].kids = []
                self.takek[i][n.s] = "m:" + t.name + "." + x if sure else "x:" + msg
        for i in range(len(self.stars)):
            # from t import * without __all__ binds the public submodules of t that have been imported
            # by then too: one t's own code imports for sure, but another only where its import may
            # have run (an error where it is read)
            t = self.mods[self.stars[i].kids[0].s]
            m = self.starm[i]
            for sub in self.mods:
                x = sub[len(t.name) + 1 :]
                if sub.startswith(t.name + ".") and "." not in x and not x.startswith("_") and x not in t.kinds:
                    msg = f"'from {t.name} import *' binds '{x}' to the submodule '{sub}' only if an import of it has run before, and Pystachy cannot tell whether one has (not supported)"
                    sure = False
                    for st in t.body.kids:
                        for y in st.kids if st.kind == "uimport" else NOKIDS:
                            sure = sure or y.s == sub
                    k = m.kinds.get(x, "m:" + sub)
                    if sure and k == "m:" + sub:
                        m.kinds[x] = "m:" + sub
                    elif sure:
                        # (the module binds x itself too)
                        if k == "v":
                            msg = f"'{x}' is bound both as a variable and by an import (not supported)"
                        elif k == "f" or k == "c":
                            msg = f"'{x}' is bound both by an import and by a def or class (not supported)"
                        else:
                            msg = f"'{x}' is bound by two imports, to different modules, functions or classes (not supported)"
                        fail(msg, self.stars[i].line)
                    elif x in m.kinds:
                        fail(msg, self.stars[i].line)
                    else:
                        m.kinds[x] = "x:" + msg

    def own_first(self, t: Mod, x: str) -> bool:
        # does package t's top-level code import its submodule x before anything in it binds x, while
        # no function rebinds x? Then x is t's own binding once t's code has run
        if x in t.fnglobal:
            return False
        for st in t.body.kids:
            for y in st.kids if st.kind == "uimport" else NOKIDS:
                if y.s == t.name + "." + x:
                    return True
            names: dict[str, bool] = {}
            binds([st], names, True)
            if x in names:
                return False
        return False

    def ambiguous(self, p: str, x: str) -> str:
        return f"'{p}.{x}' is the package's own '{x}' until the program's first import of its submodule '{p}.{x}' replaces it, and Pystachy cannot tell which of the two this is (not supported)"

    def decide(self, m: Mod, e: Node, scope: dict[str, bool], pre: list[Node]) -> int:
        # an if condition, or a conditional expression's test, that tests the system Pystachy
        # compiles for (platform_test(); in module code also a name its module assigns such a test
        # once, platform_flags()), the version
        # (a comparison of sys.version_info, a slice, an item or an attribute of it with a
        # literal: version_cmp()), TYPE_CHECKING, an
        # imported module's __name__ == "__main__" or, in module code outside class bodies, False and
        # 0 (false), also under not/and/or: 1 or 0, after appending to pre what still runs for the
        # other operands, in CPython's order ("if x: pass" for an operand x that is evaluated and
        # tested); -1 if e is undecided
        if e.kind == "unary" and e.s == "not":
            r = self.decide(m, e.kids[0], scope, pre)
            return 1 - r if r >= 0 else -1
        if e.kind == "boolop":
            stop = 0 if e.s == "and" else 1  # the value that decides e on its own
            a: list[Node] = []
            b: list[Node] = []
            ra = self.decide(m, e.kids[0], scope, a)
            rb = self.decide(m, e.kids[1], scope, b) if ra != stop else -1
            if ra == stop or (ra >= 0 and rb >= 0):
                pre.extend(a)
                pre.extend(b)
                return ra if ra == stop else rb
            if ra < 0 and rb == stop:
                # x and False, x or True: x runs and is tested, then what the right operand runs where x
                # does not decide
                run = mk("block", "", e.line, b if len(b) > 0 else [mk("pass", "", e.line, [])])
                skip = mk("block", "", e.line, [])
                pre.append(mk("if", "", e.line, [e.kids[0], run if stop == 0 else skip, skip if stop == 0 else run]))
                return stop
            return -1
        if e.kind == "attr" and e.s == "TYPE_CHECKING" and e.kids[0].kind == "name" and self.special(m, e.kids[0].s, scope) == "typing":
            return 0
        if e.kind == "name" and self.special(m, e.s, scope) == "typing.TYPE_CHECKING":
            return 0
        if e.kind == "name" and e.s == "TYPE_CHECKING" and not self.incls and m.falseat >= 0 and m.falseat < self.pos:
            return 0  # (module code after TYPE_CHECKING = False, outside class bodies: false_flag())
        if (e.kind == "False" or (e.kind == "int" and e.s.strip("0") == "")) and self.pos >= 0 and not self.incls:
            # (in module code: in a function, what the branch binds is still local; in a class body, a
            # global statement in it still holds for the whole body)
            return 0
        if (m.name != "" or self.ext != "") and is_main_guard(e) and "__name__" not in scope and "__name__" not in m.rebound:
            return 0  # (in an imported module, or an extension module's)
        if e.kind == "name" and e.s in m.flagat and m.flagat[e.s] < self.pos and not self.incls:
            return m.flagval[e.s]  # (in module code after its name = <a test of the platform>: platform_flags())
        r = self.platform_test(m, e, scope)
        if r >= 0:
            return r
        if e.kind == "cmp" and e.s in ["<", "<=", ">", ">=", "==", "!="] and (len(self.version(m, e.kids[0], scope, True)) > 0 or len(self.version(m, e.kids[1], scope, True)) > 0):
            return self.version_cmp(e.s, self.version(m, e.kids[0], scope, False), self.version(m, e.kids[1], scope, False))
        return -1

    def platform_test(self, m: Mod, e: Node, scope: dict[str, bool]) -> int:
        # a test of the system Pystachy compiles for, which CPython makes as the code runs, with what
        # the runtime reports: sys.platform == or != a literal str (self.platform), in or not in a tuple
        # or list of those, sys.platform.startswith() of one or a tuple of those, os.name == or != a
        # literal str ("posix") and sys.implementation.name == or != one ("pystachy"): 1 or 0; -1
        # for anything else
        if e.kind == "cmp" and (e.s == "in" or e.s == "not in") and (e.kids[1].kind == "tuple" or e.kids[1].kind == "list") and self.is_platform(m, e.kids[0], scope):
            r = 0
            for x in e.kids[1].kids:
                if x.kind != "str":
                    return -1
                if x.s == self.platform:
                    r = 1
            return r if e.s == "in" else 1 - r
        if e.kind == "cmp" and (e.s == "==" or e.s == "!=") and e.kids[1].kind == "str" and e.kids[0].kind == "attr":
            a = e.kids[0]
            r = -1
            if self.is_platform(m, a, scope):
                r = 1 if e.kids[1].s == self.platform else 0
            elif a.s == "name" and a.kids[0].kind == "name" and self.special(m, a.kids[0].s, scope) == "os":
                r = 1 if e.kids[1].s == OSCONST["os.name"] else 0
            elif a.s == "name" and a.kids[0].kind == "attr" and a.kids[0].s == "implementation" and a.kids[0].kids[0].kind == "name" and self.special(m, a.kids[0].kids[0].s, scope) == "sys":
                r = 1 if e.kids[1].s == IMPLEMENTATION else 0
            return r if r < 0 or e.s == "==" else 1 - r
        if e.kind == "call" and len(e.kids) == 2 and (e.kids[1].kind == "str" or e.kids[1].kind == "tuple") and e.kids[0].kind == "attr" and e.kids[0].s == "startswith" and self.is_platform(m, e.kids[0].kids[0], scope):
            r = 0
            for x in e.kids[1].kids if e.kids[1].kind == "tuple" else [e.kids[1]]:
                if x.kind != "str":
                    return -1
                if self.platform.startswith(x.s):
                    r = 1
            return r
        return -1

    def is_platform(self, m: Mod, e: Node, scope: dict[str, bool]) -> bool:
        # is e sys.platform, of the module sys (special())
        return e.kind == "attr" and e.s == "platform" and e.kids[0].kind == "name" and self.special(m, e.kids[0].s, scope) == "sys"

    def platform_value(self, m: Mod, e: Node) -> int:
        # the value of e, in module m's top-level code, where it is built only from the tests that
        # platform_test() decides, with not, and, or (a bool, as they are): 1 or 0; else -1
        if e.kind == "unary" and e.s == "not":
            r = self.platform_value(m, e.kids[0])
            return 1 - r if r >= 0 else -1
        if e.kind == "boolop":
            a = self.platform_value(m, e.kids[0])
            b = self.platform_value(m, e.kids[1])
            if a < 0 or b < 0:
                return -1
            return min(a, b) if e.s == "and" else max(a, b)
        return self.platform_test(m, e, {})

    def platform_flags(self, m: Mod) -> None:
        # module m's top-level name = <a test of the platform> (platform_value()), the only statement
        # that binds name (sole_binding()), as _MS_WINDOWS = (sys.platform == 'win32'): its tests in
        # module code after it, outside class bodies, are decided (decide()); simplify() makes it
        # assign the literal, as which a store through the module may assign only that (Gen.store_name())
        m.flagat = {}
        m.flagval = {}
        body = m.body.kids
        pos = self.pos
        fs = self.fs
        self.fs = Mod("", "", "")
        for i in range(len(body)):
            st = body[i]
            if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[0].s != "TYPE_CHECKING" and st.kids[0].s not in m.flagat:
                self.pos = i
                r = self.platform_value(m, st.kids[1])
                if r >= 0 and sole_binding(body, i, st.kids[0].s):
                    m.flagat[st.kids[0].s] = i
                    m.flagval[st.kids[0].s] = r
        self.pos = pos
        self.fs = fs

    def version(self, m: Mod, e: Node, scope: dict[str, bool], own: bool) -> list[str]:
        # the constant that e is, if it is sys.version_info, a slice, an item or an attribute of it
        # (also, unless own, a literal int or str, or a tuple of those): its items, ints in decimal
        # and strs after a "'", after a "(" for a tuple; [] for anything else
        whole = self.is_version(m, e, scope)
        b = e.kids[0] if e.kind == "attr" or e.kind == "index" or e.kind == "slice" else e
        if whole or self.is_version(m, b, scope):
            v = ["("]
            for c in VERSIONINFO.values():
                v.append(c[:-1] if c.startswith("'") else c)
            if whole:
                return v
            fields = ["major", "minor", "micro", "releaselevel", "serial"]
            if e.kind == "attr" and e.s in fields:
                return [v[fields.index(e.s) + 1]]
            if e.kind == "attr":
                return []
            ix = [self.version(m, x, scope, False) if x.kind != "omit" else ["?"] for x in e.kids[1:]]
            for bd in ix:
                if len(bd) != 1 or bd[0].startswith("'"):
                    return []  # (a bound that is no int literal)
            if e.kind == "index" and -5 <= int(ix[0][0]) < 5:
                i = int(ix[0][0])
                return [v[i + 1 if i >= 0 else i + 6]]
            if e.kind == "index":
                return []
            if len(ix) == 2:
                return ["("] + v[1:][int(ix[0][0]) if ix[0][0] != "?" else 0 : int(ix[1][0]) if ix[1][0] != "?" else 5]
            return []
        if own:
            return []
        if e.kind == "int" and e.s.isdigit() and int_fits(e.s):
            return [str(int(e.s))]
        if e.kind == "unary" and e.s == "-" and e.kids[0].kind == "int" and e.kids[0].s.isdigit() and int_fits(e.kids[0].s):
            return [str(-int(e.kids[0].s))]
        if e.kind == "str":
            return ["'" + e.s]
        if e.kind != "tuple":
            return []
        out = ["("]
        for x in e.kids:
            item = self.version(m, x, scope, False)
            if len(item) != 1:
                return []
            out.append(item[0])
        return out

    def is_version(self, m: Mod, e: Node, scope: dict[str, bool]) -> bool:
        # is e sys.version_info, where sys is the builtin module (special())
        return e.kind == "attr" and e.s == "version_info" and e.kids[0].kind == "name" and self.special(m, e.kids[0].s, scope) == "sys"

    def version_cmp(self, op: str, a: list[str], b: list[str]) -> int:
        # a op b, of two of version()'s constants: 1 or 0, as Python compares two tuples or two
        # items; -1 where they are not both (or a comparison would raise TypeError, as of an int
        # and a str), which is decided where it runs
        if len(a) == 0 or len(b) == 0 or (a[0] == "(") != (b[0] == "("):
            return -1
        x = a[1:] if a[0] == "(" else a
        y = b[1:] if b[0] == "(" else b
        i = 0
        while i < len(x) and i < len(y) and x[i] == y[i]:
            i += 1
        c = len(x) - len(y)
        if i < len(x) and i < len(y):
            if x[i].startswith("'") != y[i].startswith("'"):
                return -1 if op != "==" and op != "!=" else 1 if op == "!=" else 0
            c = (1 if x[i] > y[i] else -1) if x[i].startswith("'") else 1 if int(x[i]) > int(y[i]) else -1
        r = c < 0 if op == "<" else c <= 0 if op == "<=" else c > 0 if op == ">" else c >= 0 if op == ">=" else c == 0 if op == "==" else c != 0
        return 1 if r else 0

    def special(self, m: Mod, name: str, scope: dict[str, bool]) -> str:
        # what name is in module m's code, where scope (the names of the function or class the code
        # is in) does not hide it, if m binds it only by imports special_import() recognizes, one of
        # them at its top level before the code (self.pos) if that is top-level code: a builtin module
        # (import sys, import os as _os: "sys", "os") or "typing.TYPE_CHECKING"; else "". In a
        # function that binds name only by such imports of its own, what they bind, where one of
        # them has surely run (self.fsure)
        if name in self.fs.spec and name not in self.fs.rebound:
            return self.fs.spec[name] if name in self.fsure else ""
        if name in scope or name in m.rebound or name not in m.specat:
            return ""
        return m.spec[name] if self.pos < 0 or m.specat[name] < self.pos else ""

    def prescan(self, m: Mod) -> None:
        # what simplify() needs to know of m's code first: the names it binds other than by the
        # imports special_import() recognizes (rebound()), and the names those imports bind
        # (Mod.spec). A star import that binds such a name otherwise is an error (bind()). And its
        # TYPE_CHECKING = False, if that is a constant (false_flag())
        m.rebound = rebound(m.body.kids, False)
        specials(m, m.body.kids, -1)
        m.falseat = false_flag(m.body.kids)
        self.platform_flags(m)

    def imports(self, m: Mod, blk: Node, infn: bool) -> None:
        # load the user modules that the import statements in blk name, and rewrite those
        out: list[Node] = []
        added: list[str] = []  # (what blk surely binds holds only within it)
        for st in blk.kids:
            if blk is m.body:
                m.at = st.line
            if st.kind == "import" and infn and m.name != "":
                self.later.append(st)
                self.laterm.append(m)
                self.laterb.append(blk)
                self.laterd.append(self.curdef)
                self.latert.append(self.intry)
                out.append(st)
            elif st.kind == "import":
                self.import_stmt(m, st, infn, out)
            else:
                out.append(st)
                saved = self.curdef
                if st.kind == "def":
                    self.curdef = str(st.line)
                    self.fks[self.curdef] = {}
                    self.fgl[self.curdef] = {}
                    globals_in(st.kids[2].kids, self.fgl[self.curdef])
                elif not infn and (st.kind == "for" or st.kind == "while"):
                    binds([st], self.maybe, True, m.name if m.pdir != "" else "")  # (an earlier pass of the loop may have run its body)
                intry = self.intry
                optry = self.optry
                self.intry = 0 if st.kind == "def" else intry + 1 if st.kind == "try" else intry
                for kid in st.kids[0].kids if st.kind == "subclass" else st.kids:
                    self.optry = optry and st.kind != "def" or (st.kind == "try" and kid is st.kids[0] and catches_import(st))
                    if kid.kind == "block":
                        self.imports(m, kid, infn or st.kind == "def")
                    elif kid.kind == "except":
                        self.imports(m, kid.kids[1], infn)
                self.intry = intry
                self.optry = optry
                self.curdef = saved
            if not infn:
                binds([st], self.maybe, True, m.name if m.pdir != "" else "", False)  # (imports() did its blocks)
                now: dict[str, bool] = {}
                surely_binds(st, now, self.sure, False)  # (and so an elif chain is not walked again for each elif)
                for nm in now:
                    if nm not in self.sure:
                        self.sure[nm] = True
                        added.append(nm)
        if blk is not m.body:
            for nm in added:
                if nm in self.sure:
                    del self.sure[nm]
        blk.kids = out

    def bind(self, m: Mod, name: str, k: str, infn: bool, line: int) -> None:
        # what an import binds name to; in a function, for that function only. One binding stands for
        # all the code, so a name that an earlier import bound to another module, function or class
        # is an error (in a function, where it is compiled)
        ks = self.fks[self.curdef] if infn else m.kinds
        old = ks.get(name, k)
        if old != k and (old.startswith("m:") or old.startswith("b:") or old.startswith("a:") or old.startswith("t:")) and not k.startswith("x:"):
            k = f"x:'{name}' is bound by two imports, to different modules, functions or classes (not supported)"
            if not infn:
                fail(k[2:], line)
        if infn and name not in ks:
            self.fkline[f"{self.curdef} {name}"] = line
        ks[name] = k

    def import_stmt(self, m: Mod, st: Node, infn: bool, out: list[Node]) -> None:
        # one import statement becomes: an import node with its builtin modules (for code
        # generation), a uimport node with the user modules to initialize (each package before
        # its submodules), and for every variable taken with from-import an assignment of its
        # current value, as CPython binds it (marked "from"). A name that has a flag (import_binds())
        # is bound where CPython binds it, by a "bound" node that sets the flag: in a plain import
        # once the code of its own modules has run (the uimport is split there), in a from-import
        # once that of all of them has, in the order of its names, among the copies
        line = st.line
        for a in st.kids if infn else []:
            key = f"{m.name} {self.curdef} {a.s}"
            if key not in self.first_import:
                self.first_import[key] = self.intry > 0 or a.s in self.checked.get(self.curdef, {})
        keep = mk("import", st.s, line, [])
        inits = mk("uimport", "", line, [])
        copies: list[Node] = []
        names: list[str] = []
        took: list[str] = []  # (the names a from-import binds in order: "" a variable it copies)
        # (a plain import: where each alias's modules start in inits, where its copies start, and
        # the flag of the name it binds; then those of the names a from-import binds)
        at: list[int] = []
        cat: list[int] = []
        flags: list[str] = []
        checks: list[str] = []  # each from-imported alias must exist in its source module too
        for a in st.kids if infn else NOKIDS:
            same = "b:" + a.kids[0].s if builtin_import(st, a) else "m:" + a.kids[0].s if st.s == "" and builtin_module(a.kids[1].s) else ""
            if a.s in self.fgl.get(self.curdef, {}) and (same == "" or m.kinds.get(a.s, "") != same):
                # (CPython binds the module's global, which then names one module or another; but
                # for a builtin module, or the package of one (import collections.abc), that the
                # module's code has bound it to already)
                out.append(mk("badimport", f"an import of '{a.s}' in a function that declares it global is not supported", line, []))
                return
        for a in st.kids:
            at.append(len(inits.kids))
            cat.append(len(copies))
            flags.append("")
            path = a.kids[1].s
            if path == "typing_extensions":
                # the typing backport: its names are typing's (those typing has)
                path = "typing"
                a.kids[1].s = path
                a.kids[0].s = "typing" + a.kids[0].s[17:]
            if st.s.startswith("from."):
                path = self.relative(m, st.s, path, line)
            elif builtin_module(path) and not builtin_import(st, a):
                # import collections.abc binds the package collections, a Python module whose code
                # runs; it binds abc itself, as CPython's does
                path = a.kids[0].s
            elif builtin_module(path):
                if path == TYPESMOD and (len(self.dirs) == 0 or m.path != self.dirs[-1] + "/types.py"):
                    fail(f"module '{TYPESMOD}' is not supported: it is Pystachy's own, which its types module imports (import types)", line)
                if path == IOMOD and (len(self.dirs) == 0 or m.path != self.dirs[-1] + "/io.py"):
                    fail(f"module '{IOMOD}' is not supported: it is Pystachy's own, which its io module imports (import io)", line)
                if not infn and m.kinds.get(a.s, "") == "v":
                    fail(f"'{a.s}' is bound both as a variable and as a function, class or import (not supported)", line)
                if a.s == "*":
                    fail(f"'from {path} import *' is not supported", line)
                if a.kids[0].s in ("ffi.track", "ffi.untrack", "ffi.collected") and not self.in_lib(m.path):
                    fail(f"cannot import name '{a.kids[0].s[4:]}' from 'ffi': it is internal to Pystachy's lib/pyobj.py", line)
                self.bind(m, a.s, "b:" + a.kids[0].s, infn, line)
                if not infn and a.kids[0].s.startswith("builtins.") and is_excname(a.kids[0].s[9:]):
                    continue  # (a builtin exception class, which qname() names itself)
                keep.kids.append(a)
                if not infn and a.kids[0].s == "builtins." + a.s:
                    continue  # the same builtin is available before the import too
                if st.s == "":
                    flags[-1] = self.import_binds(m, a.s, infn)
                else:
                    took.append(a.s)
                    checks.append("")
                continue
            if infn and not builtin_module(path) and self.modpath(path) == "":
                # a module that cannot be found, imported by a function: an error only where the
                # function is compiled, as CPython's ImportError comes only where it runs
                msg = f"module '{path}' is not supported: it is not a builtin module and there is no {path[path.rfind('.') + 1 :]}.py on the module path"
                out.append(mk("badimport", msg, line, []))
                self.bind(m, a.s, "x:" + msg, infn, line)
                continue
            src = self.find(path, line)
            lost = self.fails_missing(path) if not (a.s == "" and len(a.kids) > 2) else None
            if lost is not None and infn:
                # (in a function: an error only where the function is compiled, as for a module
                # that is not found itself)
                msg = f"module '{lost.missing}' is not supported: it is not a builtin module and there is no {lost.missing[lost.missing.rfind('.') + 1 :]}.py on the module path (module '{lost.name}' imports it)"
                out.append(mk("badimport", msg, line, []))
                self.bind(m, a.s, "x:" + msg, infn, line)
                continue
            if lost is not None:
                self.required(path)
            self.chain(path, inits)
            if a.s == "":
                # an import that fails in an optional import (optional()): its packages' code runs (and
                # the module's own until its raise, guarded), and it binds nothing
                if len(a.kids) > 2:
                    inits.kids[-1].kind = "guard"
                continue
            if st.s == "" and "." in a.kids[0].s:
                # import a.b.c as x binds x to attribute c of a.b, as from a.b import c as x does: the
                # submodule, unless a.b binds c itself. It takes attribute b of a first, which must be
                # the submodule a.b (checked by submodules() where a binds b itself)
                tgt = a.kids[0].s
                i = tgt.find(".")
                while tgt.find(".", i + 1) >= 0:
                    j = tgt.find(".", i + 1)
                    k = self.mods[tgt[:i]].kinds.get(tgt[i + 1 : j], "")
                    if k != "" and k != "m:" + tgt[:j]:
                        chk = mk("pass", "", line, [])
                        out.append(chk)
                        self.taken.append(mk("takemid", a.s, line, [mk("str", tgt[:i], line, []), mk("str", tgt[i + 1 : j], line, []), chk, mk("str", tgt, line, [])]))
                        self.takek.append(m.kinds)
                    i = j
                n = len(self.taken)
                if self.take(m, self.mods[tgt[: tgt.rfind(".")]], tgt[tgt.rfind(".") + 1 :], a.s, infn, keep, inits, copies, line) != "v":
                    flags[-1] = self.import_binds(m, a.s, infn)
                if len(self.taken) > n:
                    self.taken[n].kind = "takesub"  # (this import runs the submodule's code: submodules())
                names.append(a.s)
            elif st.s == "":
                # import a.b.c binds a; import a as x binds x to a
                self.bind(m, a.s, "m:" + a.kids[0].s, infn, line)
                names.append(a.s)
                flags[-1] = self.import_binds(m, a.s, infn)
            elif a.s == "*":
                exported = self.public(src)
                added: list[str] = []
                changes = 0
                if src.done and not infn and src.kinds.get("__all__", "") == "v" and (src.pdir == "" or has_all(src.body.kids)):
                    changes = self.export_changes(src.body.kids, added, False)
                # Conditional assignment can remove a public name. A conditional extension
                # only adds names to the unconditional exports.
                candidates = exported + [x for x in added if x not in exported] if changes > 0 else exported
                # (src's code still running, at the import above that runs this one: a circular
                # import, where CPython takes only the names src has bound so far, #2285)
                cycle = not infn and not src.done and src.at > 0 and src is not m and src.pdir == "" and "__all__" not in src.kinds
                sofar: dict[str, bool] = {}
                for done in src.body.kids if cycle else NOKIDS:
                    if done.line >= src.at:
                        break
                    surely_binds(done, sofar, sofar)
                for y in candidates:
                    ky = src.kinds.get(y, "")
                    if cycle and ky != "v" and y not in sofar and ky != "m:" + m.name and mentions(m.body, [y, m.q + y, src.q + y]):
                        # (a function, class or module that src may bind only later, which this
                        # import binds as it is, where m's code names it: CPython's read would
                        # find it unbound. Its variables are then taken as they are too)
                        cycle = False
                for x in candidates:
                    guarded = False
                    later = False
                    if changes > 0 and (changes == 2 or x not in exported):
                        guarded = src.kinds.get(x, "") == "v" and x in src.sure and m.kinds.get(x, "v") == "v"
                        if x not in exported and (not guarded or not self.can_add_export(m, src, x)):
                            # Introducing a second possible type for an existing destination
                            # can reject code that uses its original type on the untaken path.
                            continue
                    mine = self.rebinds(m, src, x, x, infn)
                    k = src.kinds[x] if mine else self.take(m, src, x, x, infn, keep, inits, copies, line)
                    if guarded:
                        name = src.q + "__all__"
                        member = mk("cmp", "in", line, [mk("str", x, line, []), mk("name", name, line, [])])
                        if changes == 2:
                            bound = mk("exportbound", name, line, [])
                            member = mk("ifexp", "", line, [bound, member, mk("False" if x.startswith("_") else "True", "", line, [])])
                        copies[-1] = mk("if", "", line, [member, mk("block", "", line, [copies[-1]]), mk("block", "", line, [])])
                    elif cycle and not mine and k == "v" and x not in sofar:
                        # (a variable src's code may not have bound yet: copied where its flag says
                        # it has, else left as it was, unbound where nothing else bound it)
                        later = True
                        copies[-1].kids[1].pyname = "*"  # (a star import's copy: Gen.read's message)
                        copies[-1] = mk("if", "", line, [mk("exportbound", src.q + x, line, []), mk("block", "", line, [copies[-1]]), mk("block", "", line, [])])
                    if not later and not mine and k == "v":
                        # (a variable copied as it is, which src's code, still running the import
                        # that runs this one, may not have bound: the copy raises ImportError
                        # there, which an optional import's handlers catch, as for a from-import
                        # of a name: early_take, guarded)
                        self.early_take(m, src, x, k, infn)
                    took.append(" " if mine else x if k != "v" else "")
                    # Aliases may acquire a flag only after late_aliases. Other imports check
                    # only existing source flags: from . import submodule must not check the
                    # destination flag that this same statement will create in its package.
                    key = f"{src.name}  {x}"
                    checks.append(f"?{src.name} {x}" if k.startswith("a:") else f"{self.fragile[key]} {x} I" if k != "v" and key in self.fragile else "")
                    if not mine and not guarded and not later:
                        names.append(x)
                if src.pdir != "" and not has_all(src.body.kids):
                    self.stars.append(mk("star", "", line, [mk("str", src.name, line, [])]))
                    self.starm.append(m)
            else:
                tgt = a.kids[0].s
                x = tgt[tgt.rfind(".") + 1 :]
                mine = self.rebinds(m, src, x, a.s, infn)
                k = src.kinds[x] if mine else self.take(m, src, x, a.s, infn, keep, inits, copies, line)
                took.append(" " if mine else a.s if k != "v" else "")
                key = f"{src.name}  {x}"
                given = f"?{src.name} {x}" if k.startswith("a:") else f"{self.fragile[key]} {x} I" if k != "v" and key in self.fragile else ""
                soon = self.early_take(m, src, x, k, infn)
                checks.append(soon if given == "" else given + ";" + soon if soon != "" else given)
                if not mine:
                    names.append(a.s)
        for sub in inits.kids:
            m.deps[sub.s] = True  # (whose code m's may read: tools/inspect_compiler.py)
        at.append(len(inits.kids))
        cat.append(len(copies))
        binds: list[Node] = []  # (a from-import's copies, and the bound nodes of its names that have flags, in order)
        c = 0
        for i in range(len(took)):
            nm = took[i]
            if nm == "":
                binds.append(copies[c])
                c += 1
                continue
            if nm == " ":
                if checks[i] != "":
                    b = mk("bound", "", line, [])  # (only the check: a def or class binds the name, rebinds())
                    b.mchk = checks[i]
                    binds.append(b)
                continue
            flags.append(self.import_binds(m, nm, infn))
            if flags[-1] != "" or checks[i] != "":
                b = mk("bound", flags[-1], line, [])
                b.mchk = checks[i]
                binds.append(b)
        inits.s = " ".join(names)  # (the names the statement binds, for deftime())
        for sub in inits.kids if self.intry > 0 else NOKIDS:
            if "." in sub.s:
                self.trysubs[sub.s] = True
        if len(keep.kids) > 0:
            out.append(keep)
        if "".join(flags) == "" and "".join(checks) == "":
            if len(inits.kids) > 0:
                out.append(inits)
            out.extend(copies)
        elif st.s != "":
            if len(inits.kids) > 0:
                out.append(inits)
            out.extend(binds)
        else:
            for i in range(len(st.kids)):
                if at[i] < at[i + 1]:
                    out.append(mk("uimport", st.kids[i].s, line, inits.kids[at[i] : at[i + 1]]))
                out.extend(copies[cat[i] : cat[i + 1]])
                if flags[i] != "":
                    out.append(mk("bound", flags[i], line, []))

    def import_binds(self, m: Mod, name: str, infn: bool) -> str:
        # Module imports bind only where they run: an earlier read, a skipped branch or a call
        # during another module's initialization may find the name unbound. Every module binding
        # gets a flag. A function's imports need one where a try may skip or fail the import, or
        # where the function reads the name where the import may not have run (checked: one in a
        # branch, a loop); a closure's early reads are rejected (import_reads(), unsure).
        if self.rtmode and not infn:
            return ""  # runtime mode accepts only unconditional module imports
        key = f"{m.name} {self.curdef if infn else ''} {name}"
        if not infn:
            self.fragile[key] = m.q + name
        elif self.intry == 0 and name not in self.checked.get(self.curdef, {}):
            self.solid[key] = True
        elif key not in self.solid:
            self.fragile[key] = name if infn else m.q + name
        # Retain local import sites until late_takes has restored their lexical flag decision.
        return "?" + self.curdef + " " + name if infn else self.fragile.get(key, "")

    def chain(self, path: str, inits: Node) -> None:
        # the modules import path initializes: a, a.b, a.b.c
        i = 0
        while i >= 0:
            i = path.find(".", i + 1)
            p = path[:i] if i >= 0 else path
            inits.kids.append(mk("str", p, inits.line, []))

    def relative(self, m: Mod, s: str, path: str, line: int) -> str:
        # from .x import y in module m: the package m is in (m itself if it is one), one level
        # up per extra dot
        base = m.name if m.pdir != "" else m.name[: m.name.rfind(".")] if "." in m.name else ""
        if m.name == "" or (m.pdir == "" and "." not in m.name):
            fail("attempted relative import with no known parent package", line)
        for _ in range(len(s) - 5):
            if base == "":
                break
            base = base[: base.rfind(".")] if "." in base else ""
        if base == "":
            fail("attempted relative import beyond top-level package", line)
        return base + "." + path if path != "" else base

    def can_add_export(self, m: Mod, src: Mod, name: str) -> bool:
        # A conditional addition can introduce a variable or recopy the same source
        # variable. Neither case widens a binding already used at another type.
        if name in PYBUILTINS:
            return False
        if name not in m.kinds:
            return True
        scope = "@" + m.name
        if scope + " " + name not in self.vtook:
            return False
        for take in self.vtaken:
            if take.s == name and take.kids[4].s == scope and (take.kids[0].s != src.name or take.kids[1].s != name):
                return False
        return True

    def export_changes(self, body: list[Node], out: list[str], branch: bool) -> int:
        # 2 if a branch may replace __all__, 1 if it only extends it, 0 if neither,
        # -1 for bindings outside this model. Membership is tested in the live list.
        changes = 0
        for st in body:
            if st.kind == "if" or st.kind == "try":
                for child in st.kids:
                    block = child.kids[1] if child.kind == "except" else child
                    if block.kind == "block":
                        nested = self.export_changes(block.kids, out, True)
                        if nested < 0:
                            return -1
                        changes = max(changes, nested)
                continue
            if not names_name(st, "__all__"):
                continue
            items: list[Node] = []
            if (st.kind == "assign" or (st.kind == "augassign" and st.s == "+")) and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[0].s == "__all__":
                seq = st.kids[1]
                if seq.kind != "list" or len(seq.kids) == 0:
                    return -1
                items = seq.kids
            elif st.kind == "expr" and st.kids[0].kind == "call" and len(st.kids[0].kids) == 2:
                call = st.kids[0]
                method = call.kids[0]
                if method.kind != "attr" or method.kids[0].kind != "name" or method.kids[0].s != "__all__":
                    return -1
                if method.s == "append":
                    items = [call.kids[1]]
                elif method.s == "extend" and call.kids[1].kind == "list":
                    items = call.kids[1].kids
                else:
                    return -1
            else:
                return -1
            for item in items:
                if item.kind != "str":
                    return -1
                if branch and item.s not in out:
                    out.append(item.s)
            if branch:
                changes = max(changes, 2 if st.kind == "assign" else 1)
        return changes

    def public(self, src: Mod) -> list[str]:
        # the names from src import * takes: those __all__ lists, else the names not starting with _
        out: list[str] = []
        found = False
        for st in src.body.kids:
            if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[0].s == "__all__":
                found = True
                out = []
                self.all_names(src, st.kids[1], out)
            elif st.kind == "augassign" and st.s == "+" and st.kids[0].kind == "name" and st.kids[0].s == "__all__":
                self.all_names(src, st.kids[1], out)
            elif st.kind == "expr" and st.kids[0].kind == "call" and st.kids[0].kids[0].kind == "attr" and st.kids[0].kids[0].kids[0].kind == "name" and st.kids[0].kids[0].kids[0].s == "__all__":
                f = st.kids[0].kids[0].s
                args = st.kids[0].kids[1:]
                if f == "append" and len(args) == 1 and args[0].kind == "str":
                    out.append(args[0].s)
                elif f == "extend" and len(args) == 1:
                    self.all_names(src, args[0], out)
                else:
                    fail(f"from {src.name} import *: __all__.{f}() is not supported (only assigning, +=, append and extend)", st.line)
        if found:
            return out
        dels: dict[str, bool] = {}
        deleted(src.body.kids, dels)
        for nm in src.kinds:
            if not nm.startswith("_") and nm not in dels and nm not in src.fnonly:
                out.append(nm)
        return out

    def all_names(self, src: Mod, v: Node, out: list[str]) -> None:
        # the strings of a list or tuple literal assigned to or added to __all__ (or a + of those)
        if v.kind == "binop" and v.s == "+":
            self.all_names(src, v.kids[0], out)
            self.all_names(src, v.kids[1], out)
        elif v.kind == "list" or v.kind == "tuple":
            for x in v.kids:
                if x.kind != "str":
                    fail(f"from {src.name} import *: __all__ must list strings", x.line)
                out.append(x.s)
        else:
            fail(f"from {src.name} import *: __all__ must be a list or tuple of strings", v.line)

    def rebinds(self, m: Mod, src: Mod, x: str, name: str, infn: bool) -> bool:
        # from src import x as name (or *) in module code, of a function or class of src's (whose
        # code has run), where only a def or class statement after it binds name besides: CPython's
        # import binds src's x until that statement rebinds name. The statement's binding
        # (m.kinds) stands for all of m's code, and the import binds nothing (it checks that src has
        # bound x, as for a name it binds), where nothing may read the import's: neither code from
        # the import on that runs before the statement binds name (its decorators, defaults,
        # annotations, bases and class body too), nor a function or class defined before it that
        # uses name, or one that does, where code before it names one (which may run it, or keep
        # it) or decorates one, nor a lambda or generator expression before it that reads name
        # (else an error). Another module's code that reads it during an import cycle finds it
        # unbound (NameError, AttributeError: docs). False where the import binds name (take())
        k = m.kinds.get(name, "")
        sk = src.kinds.get(x, "")
        if infn or (k != "f" and k != "c") or src.name == m.name or not src.done or not (sk == "f" or sk == "c" or sk.startswith("a:")):
            return False
        body = m.body.kids
        s = 0
        while s < len(body) and body[s].line != m.at:
            s += 1
        d = s + 1
        while d < len(body) and not ((body[d].kind == "def" or body[d].kind == "class" or body[d].kind == "subclass") and body[d].s == name):
            d += 1
        if d >= len(body):
            return False
        others: dict[str, bool] = {}
        binds([st for st in body[:s] + body[s + 1 : d] + body[d + 1 :] if st.kind != "import"], others, True)  # (another import is checked so too)
        if name in others or declares(body, name):
            return False
        uses: dict[str, bool] = {name: True}  # (and the functions and classes before the statement that use it)
        grew = True
        while grew:
            grew = False
            for st in body[:d]:
                if (st.kind == "def" or st.kind == "class" or st.kind == "subclass") and st.s not in uses and first_use(st, uses, False) is not None:
                    uses[st.s] = True
                    grew = True
        fns = dict(uses)
        del fns[name]
        own: dict[str, bool] = {name: True}
        what = f"'{name}' is bound both by an import and by a def or class, and "
        for i in range(d + 1):
            st = body[i]
            r = deferred_use(st, own)  # (also one made before the import, which may be kept)
            if r is not None:
                fail(what + "a lambda or generator expression here that reads it may run in between (not supported)", r.line)
            r = first_use(st, uses, True) if i >= s else first_use(st, fns, True) if len(fns) > 0 else None
            if r is not None:
                nm = r.s.split(".")[0]
                fail(what + ("is read here in between" if nm == name else f"'{nm}', which uses it, may run in between") + " (not supported)", r.line)
            c = st.kids[0] if st.kind == "subclass" else st
            for dx in c.kids[3:] if st.kind == "def" else c.kids[1:] if st.kind == "class" or st.kind == "subclass" else NOKIDS:
                if dx.kind == "deco" and dx.s != "async" and (st.s in fns or (i == d and first_use(st, uses, False) is not None)):
                    fail(what + "a decorator here may run a function or class that uses it in between (not supported)", dx.line)
        return True

    def early_take(self, m: Mod, src: Mod, x: str, k: str, infn: bool) -> str:
        # the check (Node.mchk) of from src import x in module m's code, where x is a function or class
        # (k) whose def or class statement src's code has not run yet: src's code is running an import
        # above it, which runs this one (a circular import), and CPython raises ImportError where x is
        # unbound (#1398). It reads x's flag, which its statement sets (Gen.modchk's D); "" elsewhere,
        # as where src's code has run to its end or ran the statement before the import. (A function's
        # import runs where the function is called: not checked)
        if infn or src.done or src.at <= 0 or src is m:
            return ""
        if k == "v":
            # (a variable that the statements before the import may leave unbound: the copy's read
            # checks it, Gen.copying, and raises ImportError)
            bound: dict[str, bool] = {}
            for st in src.body.kids:
                if st.line >= src.at:
                    break
                surely_binds(st, bound, bound)
            if x not in bound:
                self.early[m.name] = True
            return ""
        if k != "f" and k != "c":
            return ""
        for st in src.body.kids:
            c = st.kids[0] if st.kind == "subclass" else st
            if (c.kind == "def" or c.kind == "class") and c.s == x and st.line > src.at:
                self.early[m.name] = True
                return f"{src.q + x} {x} D"
        return ""

    def take(self, m: Mod, src: Mod, x: str, name: str, infn: bool, keep: Node, inits: Node, copies: list[Node], line: int) -> str:
        # from src import x as name; what x is in src ("" for a submodule, "v" for a variable, which
        # an assignment copies)
        if src.name in GLUE and m.name not in GLUE and x not in GLUE[src.name]:
            fail(f"cannot import name '{x}' from '{src.name}': Pystachy's {src.name} module offers {', '.join(GLUE[src.name])} (as its twin, tools/rt_cpython/{src.name}.py, does)", line)
        k = src.kinds.get(x, "")
        if src.name == m.name and not infn and x not in self.sure:
            # (from . import x in a package's own code takes the package's x if its code has bound x
            # by then, else the submodule)
            if x in self.maybe or "*" in self.maybe or x in m.fnglobal:
                fail(f"'{x}' is the package's own '{x}' if its code has bound it before this import, else the submodule '{m.name}.{x}', and Pystachy cannot tell which (not supported)", line)
            k = ""
        if not infn and (m.kinds.get(name, "") == "f" or m.kinds.get(name, "") == "c"):
            fail(f"'{name}' is bound both by an import and by a def or class (not supported)", line)
        if x == "__doc__" and k == "":
            # src's docstring or None (qexpr() reads it), copied as a variable is
            if not infn:
                if m.kinds.get(name, "v") != "v":
                    fail(f"'{name}' is bound both as a variable and by an import (not supported)", line)
                m.kinds[name] = "v"
            copies.append(mk("assign", "from", line, [mk("name", name, line, []), mk("moddoc", src.name, line, [])]))
            return "v"
        if not infn and m.kinds.get(name, "") == "v" and k != "v" and (k != "" or src.pdir != ""):
            fail(f"'{name}' is bound both as a variable and by an import (not supported)", line)
        if k == "" and src.pdir != "":
            # a submodule of the package
            sub = src.name + "." + x
            if self.modpath(sub) == "":
                fail(f"'{x}' from '{src.name}' is not supported: no definition or submodule was found on the module path", line)
            self.find(sub, line)
            self.required(sub)
            inits.kids.append(mk("str", sub, line, []))
            self.bind(m, name, "m:" + sub, infn, line)
        elif k == "":
            fail(f"cannot import name '{x}' from '{src.name}'", line)
        elif k == "f" or k == "c":
            self.bind(m, name, "a:" + src.q + x, infn, line)
        elif k.startswith("b:"):
            p = k[2:]
            self.bind(m, name, k, infn, line)
            if infn or not (p.startswith("builtins.") and is_excname(p[9:])):  # (qname() names a builtin exception class itself)
                keep.kids.append(mk("alias", name, line, [mk("str", p, line, []), mk("str", builtin_of(p), line, [])]))
        elif k != "v":
            al = self.aliased.get(src.name + " " + x, None)
            if k.startswith("t:") and al is not None and not src.done and src.at > 0 and al.line > src.at:
                # (a type statement, taken while src's code ran an import above it: CPython raises
                # ImportError; late_takes checks the other type aliases and TypeVars)
                fail(f"cannot import name '{x}' from '{src.name}' here: its code binds it only after the import that runs this one (not supported for a type alias)", line)
            self.bind(m, name, k, infn, line)
        else:
            ks = self.fks[self.curdef] if infn else m.kinds
            at = self.curdef if infn else "@" + m.name
            was = ks.get(name, "")
            if was == "v" and at + " " + name in self.vtook:
                was = ""  # (another from-import of a variable bound it: see late_takes())
            elif was != "v":
                self.vtook[at + " " + name] = True
            if not infn:
                m.kinds[name] = "v"
            copies.append(mk("assign", "from", line, [mk("name", name, line, []), mk("name", src.q + x, line, [])]))
            self.vtaken.append(mk("vtake", name, line, [mk("str", src.name, line, []), mk("str", x, line, []), copies[-1], mk("str", was, line, []), mk("str", at, line, []),
                                                       mk("int", str(src.at if not src.done else 0), line, []), mk("int", str(self.intry), line, [])]))
            self.vtakek.append(ks)
            self.vtakem.append(m)
        if src.pdir != "" and k != "" and k != "m:" + src.name + "." + x:
            # the package binds x itself, which an import of its submodule x may rebind (submodules())
            self.taken.append(mk("take", name, line, [mk("str", src.name, line, []), mk("str", x, line, [])] + (copies[-1:] if k == "v" else copies[:0])))
            self.takek.append(self.fks[self.curdef] if infn else m.kinds)
        return k

    # ---- qualification of names
    def kind(self, m: Mod, s: str) -> str:
        # what s is bound to in m, where an import in the function being qualified comes first; in
        # an annotation, also what an import that only if TYPE_CHECKING: runs binds (type_only())
        if s in self.fk:
            return self.fk[s]
        if s in m.kinds or not self.inann:
            return m.kinds.get(s, "")
        return m.tkinds.get(s, "")

    def qname(self, m: Mod, s: str, loc: dict[str, bool]) -> str:
        if s in loc or "$" in s:
            return s
        if s in self.qren:
            return self.qren[s]
        return self.qbound(m, s, self.kind(m, s), s in self.fk)

    def qbound(self, m: Mod, s: str, k: str, infn: bool) -> str:
        # the qualified name of s, which m binds as k says (infn: an import in the function being
        # qualified binds it)
        if k.startswith("b:builtins.") and is_excname(k[11:]) and not infn:
            return k[11:]  # (a builtin exception class by another name: from builtins import RuntimeError as error)
        if k == "f" or k == "c" or k == "v" or k.startswith("b:"):
            if m.name == "" and s in PYBUILTINS:
                return "__main__$" + s  # (other modules' code still sees the builtin)
            return m.q + s
        if k.startswith("a:") and k[2:] in PYBUILTINS:
            return "__main__$" + k[2:]  # (an alias of the main program's def or class that has a builtin's name, L = len)
        if k.startswith("a:") or k.startswith("t:"):
            return k[2:]
        if k == "" and m.name != "" and s not in PYBUILTINS and not s.startswith("__"):
            return m.q + s  # not defined (the main program's names are not a module's)
        return s

    def qmod(self, m: Mod, n: Node, loc: dict[str, bool]) -> str:
        # the module n denotes (a name bound to one, or a submodule attribute of one), or "";
        # an attribute of a module that is not a module is rewritten to its qualified name
        if n.kind == "name":
            k = self.kind(m, n.s) if n.s not in loc else ""
            return k[2:] if k.startswith("m:") else ""
        if n.kind != "attr":
            return ""
        base = self.qmod(m, n.kids[0], loc)
        if base == "":
            return ""
        if n.s == "__name__":
            n.kind = "str"
            n.s = base
            n.kids = []
            return ""
        t = self.mods[base]
        if n.s == "__doc__" and "__doc__" not in t.kinds:
            self.moddoc(n, t)
            return ""
        if n.s == "__file__" and "__file__" not in t.kinds and t.path != "":
            n.kind = "str"  # (module t's source file: see qexpr)
            n.s = host_text(os.path.abspath(t.path))
            n.kids = []
            return ""
        k = t.kinds.get(n.s, "")
        key = f"{base}  {n.s}"
        if key in self.fragile:
            # The importing name and the source module's attribute are distinct bindings.
            self.subchk.append(f"{self.fragile[key]} {n.s} M")
        if n.s in t.amb:
            k = "x:" + self.ambiguous(base, n.s)
        if base in GLUE and m.name not in GLUE and n.s not in GLUE[base]:
            k = f"x:{base}.{n.s} is not offered by Pystachy's {base} module, whose names are {', '.join(GLUE[base])}"
        if k.startswith("m:"):
            return k[2:]
        if k == "" and base + "." + n.s in self.mods:
            if base + "." + n.s in self.trysubs or not self.surely_ended(m, t, base + "." + n.s):
                # (CPython's import attaches a submodule to its package once its code has run to
                # its end: before that, or after it raised, the package has no such attribute)
                self.subchk.append(f"{base}.{n.s} {n.s} A")
            sub = self.mods[base + "." + n.s]
            if self.imports_mod(sub.body, m.name, {}, True):
                # a submodule that imports this module, itself or through others: in that circular
                # import this code may run while the submodule's code runs, before CPython's import
                # attaches it to its package, where the read raises AttributeError (cannot access
                # submodule); its code records where it has ended (Gen.modchk)
                self.subchk.append(f"{sub.name} {n.s} C")
                sub.endread = True
            return base + "." + n.s  # a submodule (unless the package binds the name itself)
        if k == "":
            n.kind = "badattr"
            n.s = f"module attribute '{n.s}' is not supported" if n.s in (MODDUNDERS + " __dict__ __cached__").split() or (n.s == "__path__" and t.pdir != "") else f"module '{base}' has no attribute '{n.s}'"
        elif k.startswith("x:"):
            n.kind = "badattr"
            n.s = k[2:]
        else:
            # t's own binding: no import or type parameter of the code being qualified stands for it
            n.kind = "name"
            n.s = self.qbound(t, n.s, k, False)
        n.kids = []
        return ""

    def surely_ended(self, m: Mod, t: Mod, sub: str) -> bool:
        # has an import of submodule sub of package t surely run to its end, attaching it to t,
        # wherever module m's code being qualified reads it? An import at m's top level has, before
        # the statement being qualified and the functions it defines (qended); and one at t's own
        # top level has, as the import that bound t in m ran t's code to its end, unless t's code
        # imports m (m may then run first). Reads while the submodule's code runs, in a circular
        # import, have their own check (qmod(), Gen.modchk)
        if sub in self.qended:
            return True
        if t is m or self.imports_mod(t.body, m.name, {}, True):
            return False
        for st in t.body.kids:
            for y in st.kids if st.kind == "uimport" else NOKIDS:
                if y.s == sub:
                    return True
        return False

    def qexpr(self, m: Mod, n: Node, loc: dict[str, bool]) -> None:
        k = n.kind
        if k == "name" or k == "attr":
            if k == "name" and n.s == "__name__" and (m.name != "" or self.ext != "") and n.s not in loc:
                if "__name__" in m.rebound:
                    fail(f"module '{m.name if m.name != '' else self.ext}' binds __name__, which is not supported in an imported module", n.line)
                n.kind = "str"
                n.s = m.name if m.name != "" else self.ext
                return
            if k == "name" and n.s == "__file__" and n.s not in loc and n.s not in self.qren and n.s not in self.sigtps and n.s not in m.rebound and self.kind(m, n.s) == "" and m.path != "":
                # (its source file, as CPython names it: an absolute path, which an executable
                # built ahead of time keeps from where it was built; not a type parameter of that
                # name, which a generic def's signature and body, and a generic class, may read)
                n.kind = "str"
                n.s = host_text(os.path.abspath(m.path))
                return
            if k == "name" and n.s == "__debug__":
                n.kind = "True"  # (CPython runs without -O; nothing can bind __debug__)
                return
            if k == "name" and n.s == "__doc__" and n.s not in loc and n.s not in self.fk and n.s not in m.kinds:
                self.moddoc(n, m)
                return
            root = n
            while root.kind == "attr":
                root = root.kids[0]
            if root.kind == "name" and root.s not in loc and root.s in self.fkowner and self.fkowner[root.s] != self.fkey:
                # A named closure can resolve an enclosing import, but cannot yet take its
                # possibly-unbound binding flag as a lambda does. Reject instead of reading
                # the imported value even when that import raised or was skipped.
                key = f"{m.name} {self.fkowner[root.s]} {root.s}"
                if key in self.fragile:
                    n.kind = "badattr"
                    n.s = f"a def inside a function reads enclosing import '{root.s}', which may be unbound (not supported)"
                    n.kids = []
                    return
            fc = self.fragile_chk(m, root.s, loc) if root.kind == "name" else ""
            if fc != "" and len(self.caught_imports) > 0 and fc in self.caught_imports:
                # The bare name denotes the exception. Keep resolving module
                # attributes: a fresh import can restore the module even in a
                # conditional branch of this same handler (Gen.modchk).
                first = n
                while first.kind == "attr" and first.kids[0].kind == "attr":
                    first = first.kids[0]
                modname = m.kinds[root.s][2:]
                if first.kind == "name" or (first.s not in self.mods[modname].kinds
                                            and first.s not in ["__name__", "__file__", "__doc__"]
                                            and modname + "." + first.s not in self.mods):
                    root.mchk = fc[:-1] + "E"
                    root.s = self.qbound(m, root.s, "v", False)
                    return
                fc += " " + first.s
            self.subchk.clear()  # (no list made at each read: few have a check)
            mod = self.qmod(m, n, loc)
            nested = self.nested_ref(m, n, loc) if mod == "" and n.kind == "attr" else ""
            if nested != "":
                n.kind = "name"  # (C.N of a class C whose body nests class N: nested_classes)
                n.s = nested
                n.kids = []
                n.outer = nested[: nested.find(".", nested.rfind("$") + 1)]  # (C, unbound until its statement ends)
                return
            r = n
            while r.kind == "attr":
                r = r.kids[0]  # (m.C.k: the name qmod() made of m.C is what is read)
            if (fc != "" or len(self.subchk) > 0) and (r.kind == "name" or r.kind == "str"):
                r.mchk = ";".join(([fc] if fc != "" else []) + self.subchk)
            if mod != "":
                n.kind = "badattr"
                n.s = f"module '{mod}' cannot be used as a value"
                n.kids = []
            elif k == "attr" and n.kind == "name":
                pass  # (qmod() named the module's own binding, which no name here stands for)
            elif n.kind == "name" and n.s not in loc and self.kind(m, n.s).startswith("x:"):
                n.kind = "badattr"
                n.s = self.kind(m, n.s)[2:]
            elif n.kind == "name" and n.s not in loc and n.s not in self.fk and n.s in m.amb and (self.qdef or m.amb[n.s]):
                # a package's own name that an import of its submodule may have rebound (submodules())
                n.kind = "badattr"
                n.s = self.ambiguous(m.name, n.s)
            elif n.kind == "name":
                n.s = self.qname(m, n.s, loc)
            elif n.kind == "attr":
                self.qexpr(m, n.kids[0], loc)
        elif k == "moddoc":
            self.moddoc(n, self.mods[n.s])  # (from m import __doc__: take())
        elif k == "lambda":
            # lambda params: body: its defaults are evaluated where it is, its body sees its parameters
            # and the names of the function around it
            for p in n.kids[0].kids:
                self.qexpr(m, p.kids[1], loc)
            inner = dict(loc)
            if not inner.get("__doc__", True):
                del inner["__doc__"]  # (a class body's: qstmts())
            for p in n.kids[0].kids:
                inner[p.s] = True
            walrus_names(n.kids[1], inner)  # (and the names its := bind)
            self.qexpr(m, n.kids[1], inner)
        elif k == "walrus":
            # x := v binds x where an assignment to x would (in a comprehension, around it)
            self.qexpr(m, n.kids[0], loc)
            n.s = self.qname(m, n.s, loc)
        elif k == "listcomp":
            # [element for target in iterable if condition]: the targets' names are the comprehension's
            # (added to loc while the rest is qualified, not to a copy: loc has all of a function's locals)
            self.qexpr(m, n.kids[2], loc)
            names: list[str] = []
            comp_names(n, names)
            doc = not loc.get("__doc__", True)  # (a class body's: qstmts())
            if doc:
                del loc["__doc__"]
            added: list[str] = []
            for nm in names:
                if nm not in loc:
                    loc[nm] = True
                    added.append(nm)
            for i in range(len(n.kids)):
                if i != 2:
                    self.qexpr(m, n.kids[i], loc)
            for nm in added:
                del loc[nm]
            if doc:
                loc["__doc__"] = False
        elif k == "call" and len(n.kids) == 3 and self.cast_callee(m, n.kids[0], loc) and n.kids[1].kind not in ["kw", "starred", "dstar"]:
            # typing.cast(T, v): T is a type, as an annotation is, which CPython builds when the
            # call runs; only v is a value
            self.qexpr(m, n.kids[0], loc)
            self.qcast(m, n.kids[1], loc)
            self.qexpr(m, n.kids[2], loc)
        else:
            # (a comprehension's iterable is qualified where it is, its other parts in its own scope,
            # where __doc__ is not a class body's: qstmts())
            doc = (k == "nestedcomp" or k == "asynccomp") and not loc.get("__doc__", True)
            for i in range(len(n.kids)):
                if doc and i != 2:
                    del loc["__doc__"]
                self.qexpr(m, n.kids[i], loc)
                if doc and i != 2:
                    loc["__doc__"] = False

    def qstore(self, m: Mod, t: Node, loc: dict[str, bool]) -> None:
        # an assignment target: a package's own name that an import of its submodule may rebind
        # (Mod.amb) cannot be assigned from another module, as which of the two it replaces is not known
        if t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
            for x in t.kids:
                self.qstore(m, x, loc)
            return
        b = self.modof(m, t.kids[0], loc) if t.kind == "attr" else ""
        if b != "" and t.s == "__doc__" and "__doc__" not in self.mods[b].kinds:
            t.kind = "badattr"
            t.s = f"assigning the __doc__ of module '{b}' is not supported"
            t.kids = []
            return
        if b != "" and t.s in self.mods[b].amb:
            t.kind = "badattr"
            t.s = f"assigning '{b}.{t.s}' is not supported: the program's first import of the submodule '{b}.{t.s}' binds it too"
            t.kids = []
        self.qexpr(m, t, loc)

    def modof(self, m: Mod, n: Node, loc: dict[str, bool]) -> str:
        # the module n denotes, as qmod() finds it but without rewriting n, or ""
        if n.kind == "name":
            k = self.kind(m, n.s) if n.s not in loc else ""
            return k[2:] if k.startswith("m:") else ""
        base = self.modof(m, n.kids[0], loc) if n.kind == "attr" else ""
        if base == "" or n.s in self.mods[base].amb:
            return ""
        k = self.mods[base].kinds.get(n.s, "")
        if k.startswith("m:"):
            return k[2:]
        return base + "." + n.s if k == "" and base + "." + n.s in self.mods else ""

    def nested_ref(self, m: Mod, n: Node, loc: dict[str, bool]) -> str:
        # the class that attribute n reads, C.N of a class C whose body nests class N, which
        # nested_classes() made a class of C's module named C.N (also of an imported class, and
        # C.M.N): its qualified name, or ""
        if n.kind != "attr" or len(n.kids) != 1:
            return ""
        d = dotted(n)
        if LOCALS in d and m.kinds.get(d, "") == "c" and d[: d.find(".")] not in loc:
            return m.q + d  # (F._pys_locals_.C, which a string annotation spells: local_classes)
        b = n.kids[0]
        q = ""
        if b.kind == "name" and b.s not in loc and "$" in b.s:
            q = b.s  # (a module's class, which qmod() named)
        elif b.kind == "name" and b.s not in loc:
            k = self.kind(m, b.s)
            q = m.q + b.s if k == "c" else k[2:] if k.startswith("a:") else ""
        elif b.kind == "attr":
            q = self.nested_ref(m, b, loc)
        if q == "" or (n.s.startswith("__") and not n.s.endswith("__")):
            return ""  # (C.__N outside C's body, which mangles nothing: no attribute of C, as in CPython)
        t = self.mods.get(owner(q), None) if "$" in q else m
        own = q[q.rfind("$") + 1 :]
        if t is None or t.kinds.get(own, "") != "c":
            return ""
        if t.kinds.get(own + "." + n.s, "") == "c":
            return q + "." + n.s
        # (C._C__N, the binding of a class nested under a private name, __N: the class C.__N)
        p = "_" + own[own.rfind(".") + 1 :].lstrip("_")
        if p != "_" and n.s.startswith(p + "__") and not n.s.endswith("__") and t.kinds.get(own + "." + n.s[len(p) :], "") == "c":
            return q + "." + n.s[len(p) :]
        return ""

    def qann(self, m: Mod, n: Node, loc: dict[str, bool], late: bool) -> None:
        # an annotation; a string one (a forward reference), also inside list["Node"], is parsed
        # to qualify the names in it. Its names may also be what if TYPE_CHECKING: imports bind
        # (kind()) inside strings, and outside them where CPython never evaluates it or deftime()
        # rejects what it evaluates that reads them (late)
        was = self.inann
        self.inann = late
        self.qann_names(m, n, loc)
        self.inann = was

    def qann_names(self, m: Mod, n: Node, loc: dict[str, bool]) -> None:
        was = self.inann
        if n.kind == "str":
            e = Parser(Lexer(n.s, n.line).run()).test()
            self.quoted_types(e)
            n.kind = e.kind
            n.s = e.s
            n.kids = e.kids
            self.inann = True
        if n.kind == "index" and self.literal_base(m, n.kids[0], loc):
            # Literal["r", "w"]: its arguments are values, and a string no forward reference; a
            # Literal[...] among them names typing's Literal as this one does
            self.qann_names(m, n.kids[0], loc)
            for x in n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]:
                if x.kind == "index" and self.literal_base(m, x.kids[0], loc):
                    self.qann_names(m, x, loc)
        elif n.kind == "index" or n.kind == "tuple" or (n.kind == "binop" and n.s == "|"):
            for k in n.kids:
                self.qann_names(m, k, loc)
        else:
            self.qexpr(m, n, loc)
            if n.chk and n.kind == "badattr" and " has no attribute " in n.s:
                fail(n.s, n.line)  # (an evaluated annotation: see Loader.reads)
        self.inann = was

    def qcast(self, m: Mod, n: Node, loc: dict[str, bool]) -> None:
        # typing.cast()'s first argument, or a part of it: an annotation whose names the call
        # reads when it runs (so none that only if TYPE_CHECKING: binds). A string in it stays a
        # string, which CPython does not evaluate, and holds the type it spells as its kid
        # (Gen's cast_type reads it there)
        if n.kind == "str":
            e = mk("str", n.s, n.line, [])
            self.qann(m, e, loc, True)
            n.kids = [e]
        elif n.kind == "index" and self.literal_base(m, n.kids[0], loc):
            self.qann(m, n, loc, False)
        elif n.kind == "index" or n.kind == "tuple" or n.kind == "list" or (n.kind == "binop" and n.s == "|"):
            for k in n.kids:
                self.qcast(m, k, loc)
        else:
            self.qann(m, n, loc, False)

    def cast_callee(self, m: Mod, f: Node, loc: dict[str, bool]) -> bool:
        # is f, what a call in m's code calls (not yet qualified), typing's cast: the name, as m
        # imports it, or the attribute of the module (typing.cast)
        if f.kind == "name" and f.s not in loc:
            k = self.kind(m, f.s)
            return k == "b:typing.cast" or k == "b:typing_extensions.cast"
        if f.kind == "attr" and f.s == "cast" and f.kids[0].kind == "name" and f.kids[0].s not in loc:
            k = self.kind(m, f.kids[0].s)
            return k == "b:typing" or k == "b:typing_extensions"
        return False

    def deferred(self, m: Mod) -> bool:
        # does module m import annotations from __future__: its annotations are never evaluated
        for k in m.kinds.values():
            if k == "b:__future__.annotations":
                return True
        return False

    def literal_base(self, m: Mod, b: Node, loc: dict[str, bool]) -> bool:
        # does b, the name an annotation subscripts, name typing's Literal (or typing_extensions'):
        # as the module's import binds it, or, where the module's annotations are never evaluated
        # (from __future__ import annotations), as a name nothing binds spells it, which is how an
        # import under if TYPE_CHECKING: leaves it (Gen.typing_name reads it so too)
        if b.kind == "name" and b.s not in loc:
            k = self.kind(m, b.s)
            return k == "b:typing.Literal" or k == "b:typing_extensions.Literal" or (k == "" and b.s == "Literal" and self.deferred(m))
        if b.kind == "attr" and b.s == "Literal" and b.kids[0].kind == "name" and b.kids[0].s not in loc:
            k = self.kind(m, b.kids[0].s)
            return k == "b:typing" or k == "b:typing_extensions"
        return False

    def quoted_types(self, n: Node) -> None:
        # A private type parameter's source spelling still names it in a forward annotation.
        # Other names inside the string are literal, including private-looking module names.
        if n.kind == "name":
            n.s = self.qren.get(" " + n.s, n.s)
        for k in n.kids:
            self.quoted_types(k)

    def def_typevar(self, f: Node, name: str) -> str:
        # The encoded line includes the module. Same-named nested definitions and
        # methods have distinct bindings; short() still shows the source name.
        return f.s + "$$" + str(f.line) + "$$" + name

    def qfnann(self, m: Mod, n: Node, loc: dict[str, bool], f: Node, late: bool) -> None:
        # A PEP 695 signature is kept below noann for generic inference. Its own
        # parameters have the same identities as in the body; defaults still use
        # the enclosing scope. Retain the qualified annotation for lexical bindings.
        params = f.kids[2].s.split()
        if len(params) == 0:
            self.qann(m, n, loc, late)
            return
        ren = self.qren
        self.qren = dict(ren)
        annotation_loc = dict(loc)
        for name in params:
            self.qren[name] = self.def_typevar(f, name)
            annotation_loc.pop(name, False)
        source = f.tpsource.split()
        for i in range(len(source)):
            self.qren[" " + source[i]] = params[i]
        self.qann(m, n.kids[0] if n.kind == "noann" and len(n.kids) > 0 else n, annotation_loc, late)
        self.qren = ren

    def fragile_chk(self, m: Mod, x: str, loc: dict[str, bool]) -> str:
        # the check (Node.mchk) of a read of name x in m, where an import in a try statement binds
        # it: its flag, x and whether it is a function's (L) or module code's (G); "" elsewhere
        if x in loc or len(self.fragile) == 0:
            return ""  # (and no key made where no import is fragile)
        inf = x in self.fk
        key = f"{m.name} {self.fkey if inf else ''} {x}"
        return f"{self.fragile[key]} {x} {'L' if inf else 'G'}" if key in self.fragile else ""

    def identity_decos(self, m: Mod, st: Node, loc: dict[str, bool]) -> None:
        # class statement st of m without the decorators that CPython applies to the class itself
        # as the identity (IDENTITY_DECOS), innermost first: the first other decorator but
        # @dataclass (which returns the class it takes) ends them, since what it returns, which
        # those above it take, may be no class (@final above @object.__new__ sets an object's
        # __final__). CPython still reads their names first, outermost first: st.mchk keeps the
        # checks of those an import binds (fragile_chk), which Gen runs where the class
        # statement does (modchk)
        kept = [st.kids[0]]
        checks: list[str] = []
        for i in range(1, len(st.kids)):
            d = st.kids[i]
            if self.identity_deco(m, d, loc):
                chk = self.fragile_chk(m, d.s[: d.s.find(".")] if "." in d.s else d.s, loc)
                if chk != "":
                    checks.insert(0, chk)
                if self.deco_target(m, d, loc) == "typing.final":
                    m.finals.append(st.s)  # (whose __final__ CPython sets: Gen checks that none binds one)
            elif self.deco_target(m, d, loc) == "dataclasses.dataclass":
                kept.append(d)  # (@dataclass returns the class it takes, which @final above it takes)
            else:
                kept.extend(st.kids[i:])
                break
        st.kids = kept
        st.mchk = ";".join(checks)

    def identity_deco(self, m: Mod, d: Node, loc: dict[str, bool]) -> bool:
        # is decorator d, of a class statement of m, an identity decorator (identity_decos): the
        # name an import binds to typing's final or to lib/'s mypy_extensions trait (not a
        # module of the program's of that name), or typing.final through typing's module, or a
        # call of mypy_extensions' mypyc_attr whose arguments are constants (CPython evaluates
        # them, then applies the identity it returns)
        q = self.deco_target(m, d, loc)
        if q not in IDENTITY_DECOS:
            return False
        if "$" in q and (q[: q.find("$")] not in self.mods or not self.in_lib(self.mods[q[: q.find("$")]].path)):
            return False
        if IDENTITY_DECOS[q] == "":
            return len(d.kids) == 0
        if len(d.kids) != 1 or d.kids[0].kind != "call":
            return False
        for a in d.kids[0].kids[1:]:
            v = a.kids[0] if a.kind == "kw" else a
            if v.kind not in ["int", "float", "str", "bytes", "None", "True", "False"]:
                return False
        return True

    def deco_target(self, m: Mod, d: Node, loc: dict[str, bool]) -> str:
        # what decorator d of m's code names through an import: a builtin module's name
        # (typing.final, dataclasses.dataclass) or a module's function (mypy_extensions$trait);
        # "" for anything else (a local, a module's attribute, an expression)
        if d.kind != "deco" or "?" in d.s:
            return ""
        root = d.s[: d.s.find(".")] if "." in d.s else d.s
        if root in loc:
            return ""
        k = self.kind(m, root)
        rest = d.s[len(root) :]
        return k[2:] + rest if k.startswith("b:") else k[2:] if k.startswith("a:") and rest == "" else ""

    def qdeco(self, m: Mod, d: Node, loc: dict[str, bool], fn: bool = False) -> None:
        # a decorator: the first name of its dotted name (unless it surely names a builtin
        # there: deftime), and the arguments of a call. A def's (fn), which CPython calls on the
        # function (Gen.decorate), names what it is: an imported function or class (not as written),
        # and an attribute of a module as its qualified name; a call's function is qualified too.
        # A dotted name's first name that an import in a try statement binds is checked as a read
        # of it is (Node.mchk, which Gen.decorate tests where CPython evaluates the decorator)
        root = d.s[: d.s.find(".")] if "." in d.s else d.s
        k = self.kind(m, root) if root not in loc else ""
        q = k[2:] if k.startswith("a:") and root == d.s else "abc$" + d.s[len(root) + 1 :] if k == "m:abc" and "." in d.s else ""
        if not fn and len(d.kids) == 0 and q in ABSTRACT_DECOS:
            # (a method's @abstractmethod, or one of the decorators deprecated for it, as abc's:
            # the compiler applies it, Gen.abstract_defs)
            d.s = q
            return
        alias = root not in loc and self.kind(m, root).startswith("a:") and not fn  # (shown as written: m$root)
        if fn and "." in d.s and root not in loc and self.kind(m, root).startswith("m:"):
            e = mk("name", root, d.line, [])
            for part in d.s.split(".")[1:]:
                e = mk("attr", part, d.line, [e])
            self.qexpr(m, e, loc)
            d.s = e.s if e.kind == "name" else d.s
            r = e
            while r.kind == "attr":
                r = r.kids[0]
            d.mchk = r.mchk if len(d.kids) == 0 else ""
        else:
            if fn and len(d.kids) == 0 and d.line not in self.bdecos:
                d.mchk = self.fragile_chk(m, root, loc)
            d.s = (root if d.line in self.bdecos else m.q + root if alias else self.qname(m, root, loc)) + d.s[len(root) :]
        for c in d.kids:
            if fn:
                self.qexpr(m, c.kids[0], loc)
            for a in c.kids[1:]:
                self.qexpr(m, a, loc)

    def qstmts(self, m: Mod, body: list[Node], loc: dict[str, bool], cls: bool) -> None:
        top = body is m.body.kids and not cls and not self.qdef
        for st in body:
            k = st.kind
            for y in st.kids if top and k == "uimport" else NOKIDS:
                self.qended[y.s] = True  # (its modules' code has run to its end by the next statement)
            nm = st.kids[0].s if len(st.kids) > 1 and st.kids[0].kind == "name" else ""
            if not self.qdef and not cls and not self.rtmode and nm != "" and m.kinds.get(nm, "").startswith("a:") and self.aliased.get(m.name + " " + nm, None) is st:
                # Assignment aliases still bind at their statement. Check the RHS before
                # marking the alias bound, without making a function/class into a value.
                v = st.kids[-1]
                self.qexpr(m, v, loc)
                st.kind = "bound"
                st.s = m.q + nm
                st.mchk = v.mchk if k != "ready" else ""
                st.kids = [mk("ready", "", st.line, [v])] if k == "ready" else []
            elif k == "bound":
                if st.s.startswith("?"):
                    st.s = self.fragile.get(m.name + " " + st.s[1:], "")
                if st.mchk.startswith("?"):
                    source = st.mchk[1:].split(" ")
                    key = source[0] + "  " + source[1]
                    st.mchk = f"{self.fragile[key]} {source[1]} I" if key in self.fragile else ""
            elif k == "def":
                if not cls:
                    st.s = self.qname(m, st.s, loc)
                for d in st.kids[3:]:
                    if d.s != "async":
                        self.qdeco(m, d, loc, not cls)
                # (a def in a function: CPython evaluates its annotations where the function runs
                # it, which deftime() does not check)
                late = m.lazyann or not self.qdef
                outertps = self.sigtps
                self.sigtps = st.kids[2].s.split()
                for p in st.kids[0].kids:
                    self.qfnann(m, p.kids[0], loc, st, late)
                    self.qexpr(m, p.kids[1], loc)
                self.qfnann(m, st.kids[1], loc, st, late)
                self.sigtps = outertps
                # (a def in a function sees that function's names too: those it does not bind itself
                # are the enclosing function's, which a closure reads)
                own: dict[str, bool] = {}
                for p in st.kids[0].kids:
                    own[p.s] = True
                local_names(st.kids[2].kids, own)
                inner: dict[str, bool] = dict(loc) if self.qdef and not cls else {}
                for nm in own:
                    inner[nm] = True
                decl: dict[str, bool] = {}
                globals_in(st.kids[2].kids, decl)
                for nm in decl:
                    if nm in inner:
                        del inner[nm]
                    if nm in own:
                        del own[nm]
                saved = self.fk
                owners = self.fkowner
                key = self.fkey
                indef = self.qdef
                imports = self.fks.get(str(st.line), {})
                self.fk = {}
                self.fkowner = {}
                # The closest function's import wins. Its parameters, variables and global
                # declarations hide enclosing imports just as they hide enclosing variables.
                for nm in saved:
                    if indef and not cls and nm not in own and nm not in decl:
                        self.fk[nm] = saved[nm]
                        self.fkowner[nm] = owners[nm]
                for nm in imports:
                    self.fk[nm] = imports[nm]
                    self.fkowner[nm] = str(st.line)
                    if nm in inner and nm not in own:
                        del inner[nm]  # (this import hides an enclosing function's variable)
                for nm in self.unsure.get(str(st.line), {}):
                    k = imports.get(nm, "")
                    if k.startswith("m:") or k.startswith("a:") or k.startswith("b:") or k[2:] in self.newtypes:
                        # (a function's import of a Python module, or of a NewType, binds a local,
                        # which CPython reads unbound before it runs)
                        st.kids[2].kids.insert(0, mk("badimport", f"'{nm}' is read in {st.s}() where Pystachy cannot tell that the import in it that binds '{nm}' has run (where it has not, CPython raises UnboundLocalError): not supported", st.line, []))
                        break
                for nm in imports:
                    if nm in own:
                        # (one binding per name, as in module code: CPython's import rebinds the
                        # function's variable, which every read of the name here would read)
                        at = self.fkline.get(f"{st.line} {nm}", st.line)
                        st.kids[2].kids.insert(0, mk("badimport", f"'{nm}' is bound both as a variable and by an import (not supported)", at, []))
                        break
                self.fkey = str(st.line)
                self.qdef = True
                ren = self.qren
                self.qren = dict(ren)
                for nm in st.kids[2].s.split():
                    # (a generic def's type parameters, in its body as a generic class's are in its
                    # methods: CPython's TypeVars, not the module's or an enclosing function's
                    # names, which they hide)
                    self.qren[nm] = self.def_typevar(st, nm)
                    m.deftps.append(self.qren[nm])
                    if nm not in own:
                        inner.pop(nm, False)
                source = st.tpsource.split()
                params = st.kids[2].s.split()
                for i in range(len(source)):
                    self.qren[" " + source[i]] = params[i]
                for nm in decl:
                    self.qren.pop(nm, "")  # (global T in a method of class C[T]: the module's T)
                    for raw in [x for x in self.qren if x.startswith(" ") and self.qren[x] == nm]:
                        self.qren.pop(raw, "")
                self.qstmts(m, st.kids[2].kids, inner, False)
                self.qren = ren
                self.qdef = indef
                self.fk = saved
                self.fkowner = owners
                if cls:
                    loc[st.s] = True
                self.fkey = key
            elif k == "subclass":
                # (a generic class's type parameters: in its bases, body and methods, names of
                # their own, qren's)
                outer = self.qren
                self.qren = dict(outer)
                params = st.kids[1].s.split() if st.kids[1].kind == "typeparams" else []
                for nm in params:
                    self.qren[nm] = self.qname(m, st.s, loc) + "$$" + nm
                source = st.kids[0].tpsource.split()
                for i in range(len(source)):
                    self.qren[" " + source[i]] = params[i]
                st.kids[1].s = " ".join([self.qren[nm] for nm in params]) if len(params) > 0 else st.kids[1].s
                self.qstmts(m, [st.kids[0]], loc, cls)
                st.s = st.kids[0].s
                for kid in st.kids[1:]:
                    self.qexpr(m, kid, loc)
                self.qren = outer
                if cls:
                    loc[short(st.s)] = True
            elif k == "class":
                # (a class body's own names, in loc once bound, stay unqualified where it reads them)
                st.s = self.qname(m, st.s, loc)
                self.identity_decos(m, st, loc)
                for d in st.kids[1:]:
                    self.qdeco(m, d, loc)
                # (class scopes do not nest; a class body's __doc__ is the class's docstring, which
                # cannot be read: it stays unqualified, an error in Gen. False: not in the lambdas
                # and comprehensions of the body, which read the module's)
                cloc: dict[str, bool] = {} if cls else dict(loc)
                if "__doc__" not in cloc:
                    cloc["__doc__"] = False
                self.qstmts(m, st.kids[0].kids, cloc, True)
                if cls:
                    loc[short(st.s)] = True
            elif cls and k == "assign":
                # a class attribute: the names it binds are the class's
                self.qexpr(m, st.kids[-1], loc)
                for kid in st.kids[:-1]:
                    if kid.kind != "name" and kid.kind != "tuple":
                        self.qexpr(m, kid, loc)
                collect([st], loc)
            elif cls and k == "annassign" and st.kids[0].kind == "name":
                # a field: the name is the class's, the annotation and default value the module's
                self.qann(m, st.kids[1], loc, m.lazyann or not self.qdef)
                for kid in st.kids[2:]:
                    self.qexpr(m, kid, loc)
                if len(st.kids) == 3:
                    loc[st.kids[0].s] = True
            elif k == "annassign" and not self.qdef and not cls and len(st.kids) == 3 and st.kids[0].kind == "name" and (self.is_alias(m, st) or self.kind(m, st.kids[0].s).startswith("a:")):
                # name: TypeAlias = value (late_aliases), once deftime has checked it: name = value,
                # but name = C of a class is no statement (as bindings makes it), and a string, a
                # forward reference, is as lazy as a type statement's value
                v = st.kids[2]
                if self.kind(m, st.kids[0].s).startswith("a:"):
                    st.kind = "pass"
                    st.kids = [st.kids[0], v]
                elif v.kind == "str":
                    st.kind = "typealias"
                    st.s = st.kids[0].s
                    st.kids = [mk("typeparams", "", st.line, [v])]
                    self.qstmts(m, [st], loc, cls)
                else:
                    st.kind = "assign"
                    st.s = ""
                    st.kids = [st.kids[0], v]
                    self.qstmts(m, [st], loc, cls)
            elif k == "annassign":
                # (CPython never evaluates a function's; deftime() checks module code's)
                self.qstore(m, st.kids[0], loc)
                self.qann(m, st.kids[1], loc, True)
                for kid in st.kids[2:]:
                    self.qexpr(m, kid, loc)
            elif k == "assign":
                alias = not self.qdef and not cls and self.is_alias(m, st)
                for kid in st.kids[:-1]:
                    self.qstore(m, kid, loc)
                if alias and st.kids[-1].kind == "call":
                    self.qann(m, st.kids[-1].kids[2], loc, False)  # (N = NewType("N", T): its type)
                elif alias:
                    self.qann(m, st.kids[-1], loc, False)  # (a type alias's value, where strings are forward references)
                else:
                    self.qexpr(m, st.kids[-1], loc)
            elif k == "typealias" and len(st.kids) > 0:
                # type X[T] = value: the value is an annotation that sees the type parameters
                tps = dict(loc)
                for nm in st.kids[0].s.split():
                    tps[nm] = True
                self.qann(m, st.kids[0].kids[0], tps, True)  # (CPython evaluates it lazily)
                st.s = self.qname(m, st.s, loc)
            elif k == "import" or k == "global":
                for a in st.kids:
                    a.s = self.qname(m, a.s, {})
            elif k != "uimport":
                for kid in st.kids:
                    if kid.kind == "block":
                        self.qstmts(m, kid.kids, loc, cls)
                    elif kid.kind == "except":
                        # except E as e: E is read, and e bound, like any other name
                        self.qexpr(m, kid.kids[0], loc)
                        name = kid.s
                        key = m.name + "  " + name
                        if name != "" and not self.qdef and not cls and key in self.fragile and m.kinds.get(name, "").startswith("m:"):
                            kid.mchk = self.fragile[key]
                            kid.s = self.qbound(m, name, "v", False)
                            self.caught_imports.append(f"{kid.mchk} {name} G")
                            self.qstmts(m, kid.kids[1].kids, loc, cls)
                            self.caught_imports.pop()
                        else:
                            if name != "":
                                kid.s = self.qname(m, name, loc)
                            self.qstmts(m, kid.kids[1].kids, loc, cls)
                    else:
                        self.qexpr(m, kid, loc)


# ---------------------------------------------------------------- types
# A type is a canonical string: int float bool str None file, list[T], dict[K,V],
# tuple[A,B], or a class name. LLVM view: i64, double, i1, void, everything else ptr.
