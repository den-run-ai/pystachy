"""Declarations component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.utils import is_union, nullable_union_members, umembers
from src.pystachy_compiler.analysis import READS_ONLY_FNS, attr_fills, attr_values, called_only, calls_init, local_names, none_display, nonexpr, only_reads_items, stmt_walrus
from src.pystachy_compiler.coroutines import is_async
from src.pystachy_compiler.bigints import PROMOTES, callable_ints, narrow_type, narrowed
from src.pystachy_compiler.builtin_bases import BFAMILY_OFF, bstorage_callable
from src.pystachy_compiler.class_values import enum_meta
from src.pystachy_compiler.diagnostics import BAREANN, BARELINES, BAREOFF, EXCARGS, LINES, OBJSTORE, Rejoin, Unmade, int_lists, shown, static_file, where
from src.pystachy_compiler.dynamic import STATICMOD, comparison_record_write, comparison_storage_key
from src.pystachy_compiler.ir import Data, Ins, Val, tmpname
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.module import Mod
from src.pystachy_compiler.names import ENUMCLASSES, own_name, owner, short
from src.pystachy_compiler.reflection import hook_class, hook_derived, hook_field, hook_of, hook_problem, hook_type
from src.pystachy_compiler.specs import (
    CONTAINER_HEADERS,
    ANYUSE,
    BIG,
    BIGOPT,
    BYTEARRAYC,
    BYTEARRAYS,
    CLASSVAR,
    COMPLEXC,
    COMPLEXS,
    CTYPES,
    EXCATTRS,
    EXCFIELDS,
    EXCINIT,
    FINAL_FIELD,
    FLEXIBLE_ALIAS,
    FROZENERR,
    FLOATINFO,
    GLUE,
    IOPS,
    ITERS,
    METHODS,
    MODFUNCS,
    PYFUNCS,
    FIELDVAR,
    HOLE_FILLS,
    NONE_ITEM,
    NONEVAR,
    OBJECTC,
    OPTTYPES,
    PATHLIKE,
    PYBUILTINS,
    RANGEC,
    RANGES,
    RTPTR,
    SPECIAL,
    STUB,
    TYPEARGS,
    TYPEMODS,
    TYPEVAR,
    TYPE_SIZE,
    TYPING,
    UNARY,
    UNCALLED,
    VTUPLE_ITEMS,
    exc_derives,
    is_excname,
)
from src.pystachy_compiler.syntax import Node, comp_names, has_kind, has_value_return, mentions, mk, other_return, put_kid, put_kids, put_kind, put_s
from src.pystachy_compiler.unions import ANNTYPES, ann_site, field_home
from src.pystachy_compiler.utils import (
    holds_no_object,
    is_clsval,
    clsof,
    opaque_class,
    lib_source,
    lib_standin,
    clone,
    elem,
    empty_ann,
    empty_display,
    gelem,
    any_item,
    gsend,
    has_method,
    is_callable,
    is_const,
    is_dict,
    is_aset,
    is_fset,
    is_gen,
    is_list,
    is_opt,
    is_set,
    is_sopt,
    is_tuple,
    is_vtuple,
    kw_names,
    kw_types,
    literal_format,
    numeric_identity,
    rename,
    selem,
    takes_self,
    targs,
    template_ok,
    tname,
    typestr,
    unopt,
)


def bfamily_item(self, x: str) -> str:
    # An item of builtin container type x, once a list/dict subclass of this program was stored
    # where an x is kept (variables.inferred_container_item): every container of x holds the
    # whole family, union[C..., x], so all aliases of one allocation share its layout (#1804).
    # Normalizing reads it too, before admission finds the classes, as a recursive alias's
    # members are typed there: the fact holds the family as the pass that learned it found it
    if not (is_list(x) or is_dict(x)) or (len(self.bsubn) == 0 and not self.normalizing):
        return x
    learned = self.hint("items:" + self.stable(x), "")
    if learned == "" or learned == BFAMILY_OFF or len(self.bsubn) == 0:
        return x if learned == "" or learned == BFAMILY_OFF else learned
    family = [c for c in self.bsubn if c in self.classes and self.bbase(c) == x]
    u = self.union_type([x] + family)
    return x if u.startswith("!") or not is_union(u) else u


def gen_ctype(self, base: str, ts: list[str], canon: bool = True) -> str:
    # A composite type, checking its serialized size before join copies any children.
    # In a recursive template, a two-item tuple may double this on every instance.
    # Recursive value aliases have finite self edges in mutable storage. Only
    # fold the exact element/value type; never widen an existing container.
    # A promoting int is stored as a 64-bit int in every composite (bigints.py: NARROW), but for a
    # tuple's items and the int | None of one (BIGOPT), whose box holds it; a tuple's int | None is
    # an opt[int]
    if base == "tuple":
        ts = [x.replace(BIGOPT, "opt[int]") if BIGOPT in x else x for x in ts]
    elif not (base == "opt" and ts == [BIG]):
        ts = [x.replace(BIG, "int") if BIG in x else x for x in ts]  # (no copy of a type without one, #1181)
    if int_lists() and (base == "callable" or "callable[" in "".join(ts)):
        # (but for a Callable's parameters and result that are ints or int | None, in a program
        # whose containers hold promoting ints: promoting ints, one signature in every module and
        # in any type that holds it, which an adapter converts to and from a function's, checked
        # where it takes a 64-bit int)
        ts = targs(callable_ints(base + "[" + ",".join(ts) + "]")) if base == "callable" else [callable_ints(x) for x in ts]
    if canon and base == "list" and len(ts) == 1 and any_item(ts[0]):
        # a list of Any values or Any containers is a list[Any], whose items are boxes, and so is a
        # dict's of them a dict[Any, Any], keys boxed too: so it becomes an Any value, and an Any
        # value becomes one, as the same object, and both see it change (#777). A container of
        # tuples or typed items keeps its layout, and so does (canon False) one that holds None
        # items before its first value types it, whose None is a null pointer (refine)
        ts = ["dyn"]
    elif canon and base == "dict" and len(ts) == 2 and any_item(ts[1]) and self.dyn_boxable(ts[0]) == "":
        ts = ["dyn", "dyn"]
    if base == "list" and len(ts) == 1:
        ts = [bfamily_item(self, self.rec_fold(ts[0]))]
    elif base == "dict" and len(ts) == 2:
        ts = [ts[0], bfamily_item(self, self.rec_fold(ts[1]))]
    size = len(base) + 2 + (len(ts) - 1 if len(ts) > 0 else 0)
    for t in ts:
        size += len(t)
        if size > TYPE_SIZE:
            self.err(f"type representation exceeds {TYPE_SIZE} bytes; simplify the type or annotate template parameters")
    t = f"{base}[{','.join(ts)}]"
    # Allocation and slot accesses derive a tuple's layout from its type string.
    # Reject a broken serialization before either can use a different item count.
    if base == "tuple" and targs(t) != ts:
        self.err("internal error: tuple item types do not round-trip")
    if base == "callable":
        # Every value, adapter and indirect call of this declared signature uses
        # the same item layout. A later requirement may extend an earlier one;
        # replay the monotone chain instead of changing one adapter's parameters.
        t = bstorage_callable(self, t)
    return t

def gen_none_items(self, t: str) -> str:
    # A tuple key with str | None in place of each None item.
    if t == "None":
        return "opt[str]"
    return self.ctype("tuple", [self.none_items(x) for x in targs(t)]) if is_tuple(t) else t

def gen_subst(self, t: str, T: str, K: str, V: str, S: str) -> str:
    # Instantiate a builtin method's type without allocating an oversized replacement: its K and
    # V become the key and value types at once (a key type may name a class Val)
    if t == "T":
        return T
    if t == "S":
        return S
    if len(t) + t.count("K") * (len(K) - 1) + t.count("V") * (len(V) - 1) > TYPE_SIZE:
        self.err(f"type representation exceeds {TYPE_SIZE} bytes; simplify the type or annotate template parameters")
    out = ""
    for c in t:
        out += K if c == "K" else V if c == "V" else c
    return out

def gen_typeof(self, n: Node) -> str:
    t = self.ann(n)
    if t.startswith("!"):
        self.err(t[1:])
    return t

def gen_ann(self, n: Node) -> str:
    # the type annotation n denotes, or "!" and why Pystachy does not support it (typeof's error,
    # which a declaration in an imported module defers to where the program uses it)
    k = n.kind
    if k == "boundtype":
        return n.s  # a saved lexical annotation's already-resolved native type
    if k == "ifacetype":
        # Iterator[X] or Iterable[X] in a Protocol's method: the stored interface (interfaces.py)
        t = self.ann(n.kids[0])
        return t if t.startswith("!") else self.iface_of(n.s, [t])
    if k == "corotype":
        # R of a Protocol's async method: the coroutine that returns it (interfaces.py)
        t = self.ann(n.kids[0])
        return t if t.startswith("!") else self.coro_type(t)
    if k == "None":
        return "None"
    if k == "str":
        return self.ann(self.parse_expr(n.s))
    if k == "badattr":
        return "!" + n.s  # (why the loader could not qualify a name: an if TYPE_CHECKING: import's, ...)
    s = n.s
    if k == "attr":
        c = self.imported_ref(n)
        if self.rtmode and c == "_rt.Ptr":
            return RTPTR  # (runtime mode's raw address: docs/runtime-in-subset.md)
        if c.startswith("ffi.") and c[4:] in CTYPES:
            return "int"
        if c == "ffi.c_buf" or c == "ffi.c_float":
            return "str" if c == "ffi.c_buf" else "float"
    if k == "name":
        if s in self.tmpl and self.selfcls in self.classes and self.classes[self.selfcls].origin == s:
            return self.selfcls  # (in its specialization's methods and fields: that specialization, as Self)
        if s in self.tmpl:
            why = "namedtuple() made it, whose fields each call types" if s in self.cnts else "its __init__ takes a parameter without an annotation"
            return f"!class {shown(s)} is a class template ({why}): each call makes an object of a specialization of its own, which an annotation cannot name here; leave the annotation out"
        if s == "int" and self.int_policy(n.line):
            return BIG  # (a promoting int: bigints.py)
        if s == "int" or s == "float" or s == "bool" or s == "str" or s == "bytes" or s in self.classes:
            return s
        if s == "type":
            return "type[object]"  # (the class object of any ordinary class: class_values.py)
        if s == "object" and not self.bound("object") and static_file(n.line // LINES):
            return f"!{STATICMOD}: a variable, field, result or item annotated object would hold one; give it a type or a union of types"
        if s == "object" and not self.bound("object"):
            OBJSTORE[0] = True  # (its values are dynamic Any's, though no module opts in: pys_plain)
            return "dyn"  # (a value of any type, in a Dyn box: dynamic.py's dyn_object_only says what it supports where no module opts in)
        if s == "range" and RANGEC in self.classes:
            return RANGEC  # (the class of range objects, lib/_pystachy_range.py)
        if s == "complex" and COMPLEXC in self.classes:
            return COMPLEXC  # (the class of complex numbers, lib/_pystachy_complex.py)
        if self.imported(s).startswith("ffi.") and self.imported(s)[4:] in CTYPES:
            return "int"  # (a C integer type, in an @extern function's signature: see CTYPES)
        if self.imported(s) == "ffi.c_buf":
            return "str"  # (a str's UTF-8 bytes, NULs and all, for a C function that takes their length too)
        if self.imported(s) == "ffi.c_float":
            return "float"  # (a C float, 32 bits, in an @extern function's signature)
        if is_excname(s):
            return "exc"  # (a builtin exception class: any exception, not only those of the class)
        if s in self.taliases:
            return self.alias_ann(n)
        t = self.typing_name(s)
        if t == "TextIO" or t == "Self" or t.startswith("!"):
            return "file" if t == "TextIO" else self.self_type() if t == "Self" else t
        if t == "Any":
            # (where no call types what it annotates, see declare_fn; a dynamic value in a module
            # that compiles Any so: dynamic.py)
            return "dyn" if self.dyn_policy(n.line) else "!" + ANYUSE
        if s in self.unsupported:
            return "!" + self.unsupported[s]
        if s in self.typevars:
            t = self.tvar(s)
            if s in self.tvtuples:
                return f"!TypeVarTuple '{short(s)}' is only supported unpacked (*{short(s)}), in tuple[...], Callable[[...], R] and *args" if t != "" else f"!TypeVarTuple '{short(s)}'{TYPEVAR}"
            return t if t != "" else f"!TypeVar '{short(s)}'{TYPEVAR}"
    elif k == "attr" and self.typing_attr(n) == "TextIO":
        return "file"
    elif k == "attr" and self.typing_attr(n) == "Self":
        return self.self_type()
    elif k == "attr" and self.typing_attr(n) == "Any":
        return "dyn" if self.dyn_policy(n.line) else "!" + ANYUSE
    elif k == "binop" and n.s == "|" and self.has_path(n):
        return self.path_union(self.union_members(n, []))
    elif k == "binop" and n.s == "|" and n.kids[1].kind == "None":
        return self.opt(self.ann(n.kids[0]), n.kids[0])
    elif k == "binop" and n.s == "|" and n.kids[0].kind == "None":
        return self.opt(self.ann(n.kids[1]), n.kids[1])  # None | T
    elif k == "binop" and n.s == "|":
        ts: list[str] = narrowed([self.ann(x) for x in self.union_members(n, [])])
        for t in ts:
            if t.startswith("!"):
                return t
        fam = self.class_family(ts)
        return fam if fam != "" else self.union_type(ts)  # A | B
    elif k == "index" and n.kids[0].kind == "name" and n.kids[0].s == "type" and n.kids[1].kind == "name" and (is_excname(n.kids[1].s) or (n.kids[1].s in self.classes and self.classes[n.kids[1].s].exc != "")):
        # type[BaseException], as __exit__ takes the class of the exception: exctype, which is the
        # exception itself (its class is what it shows)
        return "exctype"
    elif k == "index" and n.kids[0].kind == "name" and n.kids[0].s == "type" and n.kids[1].kind == "name" and n.kids[1].s == "object" and "object" not in self.classes:
        # type[object] (and type alone): the class object of any ordinary class of the program
        return "type[object]"
    elif k == "index" and n.kids[0].kind == "name" and n.kids[0].s == "type" and n.kids[1].kind == "name" and self.class_value_named(n.kids[1].s):
        # type[C] of an ordinary class C of the program: its class object, or that of a class
        # deriving from it (class_values.py)
        return "type[" + n.kids[1].s + "]"
    elif k == "index" and n.kids[0].kind == "name" and n.kids[0].s in self.taliases:
        return self.alias_ann(n)
    elif k == "index" and n.kids[0].kind == "name" and n.kids[0].s in self.ifgeneric:
        return self.iface_spec(n.kids[0].s, n.kids[1])  # (P[X] of a generic Protocol: interfaces.py)
    elif k == "index" and n.kids[0].kind == "name" and n.kids[0].s in self.tparams:
        return self.generic_ann(n.kids[0].s, n.kids[1])
    elif k == "index" and (n.kids[0].kind == "name" or n.kids[0].kind == "attr") and bare_base(self, n.kids[0]) == "" and self.galias_class(self.ann(n.kids[0])):
        # (not the list of list[int], which is no such class and no annotation: BAREANN)
        # C[...] of a class whose body binds __class_getitem__ = classmethod(GenericAlias), CPython's
        # idiom for a generic class (generic_aliases), which re.Pattern and re.Match follow too, or
        # that inherits it (galias_class): the
        # class, whose fields have one type each whatever the subscript names. CPython does not
        # check the arguments: constants are any (C[1], C[None], C[int, ...]), and the others
        # annotations, whose names must be bound (a string is a forward reference: Loader.qann)
        for x in n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]:
            t = "" if is_const(x) or x.kind == "ellipsis" else self.ann(x)
            if t.startswith("!"):
                return t
        return self.ann(n.kids[0])
    elif k == "index" and (n.kids[0].kind == "name" or n.kids[0].kind == "attr"):
        base = self.ann_base(n.kids[0])
        if base.startswith("!"):
            return base
        a: list[Node] = n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]
        if base == "annotated" and len(a) >= 2 and self.dyn_policy(n.line) and self.any_in(a[:1]):
            # (Annotated[Any, ...] in a module that compiles Any as dyn: its type, Any, where other
            # modules infer what it annotates; its metadata aside, as any_in reads it, #782)
            return self.ann(a[0])
        if (base == "typeguard" or base == "typeis") and len(a) == 1:
            # TypeGuard[T], TypeIs[T] (typing's): what a type predicate returns, a bool, which tells a
            # static checker that its argument is a T; Pystachy narrows by what the code tests
            # (isinstance(), is None, ...), not by a predicate's annotation
            return "bool"
        if base == "literal":
            return self.literal_ann(a, n.line)
        if base == "annotated":
            return "!unsupported type annotation"  # (metadata is not an annotation: Annotated[int, "Any"])
        if base == "iterator" or base == "generator":
            # Iterator[T], Generator[Y, None, R] (typing's or collections.abc's): a generator object
            # (an iterator of another kind, as #477 makes them, is not one of these)
            yr = self.gen_ann_ret(n)
            return "!" + yr[0] if len(yr) == 1 else self.gen_type(yr[0], yr[2])
        if base == "coroutine":
            # Coroutine[Y, S, R] (typing's or collections.abc's): the coroutine objects of async defs
            # that return R (coroutines.py), whose Y and S are None (Any stands for None there)
            if len(a) != 3:
                return "!Coroutine[...] takes three types: Coroutine[Y, S, R]"
            for x in a[:2]:
                if x.kind != "None" and not self.any_in([x]):
                    return "!Coroutine[Y, S, R] is supported with None (or Any) as Y and S: Pystachy's coroutines yield None to the code that runs them, and are sent None"
            if self.any_in([a[2]]) and not self.dyn_policy(n.line):
                return "!Coroutine[Y, S, R] needs a concrete R, what the coroutine returns"
            r = self.ann(a[2]) if a[2].kind != "None" else "None"
            return r if r.startswith("!") else self.coro_type(r)
        if base == "callable":
            # Callable[[A, B], R] (typing's or collections.abc's): callable[R,A,B]
            if len(a) != 2 or (a[0].kind != "list" and a[0].kind != "ellipsis"):
                return "!Callable takes a list of parameter types and a return type: Callable[[A, B], R]"
            if a[0].kind == "ellipsis":
                return "!Callable[..., R] is not supported: name the parameter types (Callable[[A, B], R])"
            cts: list[str] = [self.ann(a[1])] + self.ann_items(a[0].kids)
            for ct in cts:
                if ct.startswith("!"):
                    return ct
            return self.ctype("callable", cts)
        if base == "union" and len([x for x in a if self.pathlike(x)]) > 0:
            return self.path_union(a)
        if base == "tuple" and len(a) == 2 and a[1].kind == "ellipsis":
            t = narrowed([self.ann(a[0])])[0]
            if unopt(t) == BIG or not self.vtuple_holds(t):
                return "!" + VTUPLE_ITEMS
            return self.ctype("vtuple", [t])
        # (a tuple holds promoting ints, tslots, and so does an int | None: Optional[int], Union[int, None])
        ts = self.ann_items(a) if base == "tuple" else [self.ann(x) for x in a] if base == "optional" or base == "union" else narrowed([self.ann(x) for x in a])
        for t in ts:
            if t.startswith("!"):
                return t
        if base == "io" and ts == ["str"] and self.imported_ref(n.kids[0]) == "typing.IO":
            return text_stream_type(self)
        if base in ["pattern", "match"] and ts == ["str"]:
            alias = self.imported_ref(n.kids[0])
            if alias in ["typing.Pattern", "typing.Match"]:
                # These typing aliases describe values made by the shipped re module.
                cls = "re$" + alias[7:]
                if cls in self.classes and lib_source(self.classes[cls].node.line, self.libdir, "re/__init__.py"):
                    return cls
        if base == "list" and len(ts) == 1:
            return self.ctype("list", [ts[0]])
        if base == "dict" and len(ts) == 2:
            return self.ctype("dict", ts) if self.key_problem(ts[0]) == "" else "!" + self.key_problem(ts[0])
        if (base == "set" or base == "frozenset" or base == "aset") and len(ts) == 1:
            return self.ctype(base, ts) if self.elem_problem(ts[0]) == "" else "!" + self.elem_problem(ts[0])
        if base == "tuple" and (len(ts) > 0 or n.kids[1].kind == "tuple" or n.kids[1].kind == "starred"):
            return self.ctype("tuple", ts)  # (tuple[()] is the empty tuple's, as tuple[*Ts] of no types is)
        if base == "optional" and len(ts) == 1:
            return self.opt(ts[0], a[0])
        if base == "union":
            us: list[str] = []  # (Union[int, int, None] is Optional[int], as typing collapses it)
            for t in ts:
                if t not in us:
                    us.append(t)
            if len(us) == 1:
                return us[0]  # Union[T]
            if len(us) == 2 and (us[0] == "None" or us[1] == "None"):
                return self.opt(us[0] if us[1] == "None" else us[1], [x for x in a if x.kind != "None"][0])  # Union[T, None]
            us = narrowed(us)  # (a union holds 64-bit ints)
            fam = self.class_family(us)
            return fam if fam != "" else self.union_type(us)
    if self.typing_ref(n) == "Final":
        return "!a bare Final needs a value to give its type (x: Final = v, a constant in a class body); write Final[T]"
    if self.pathlike(n):
        return "!" + PATHLIKE
    if BAREOFF[0] == 0 and BAREANN[0] == 3:
        bare = bare_container(self, n)
        if bare != "":
            return bare
    elif BAREOFF[0] == 0 and (BAREANN[0] == 1 or BAREANN[0] == 2) and bare_base(self, n) != "":
        # (unsupported, as before; where the error reported is this annotation's, at its line
        # or its statement's, the program is compiled again with the meaning: Bare)
        BAREANN[0] = 2
        BARELINES[n.line] = True
        BARELINES[self.line] = True
    if n.kind == "index" and (n.kids[0].kind == "name" or n.kids[0].kind == "attr") and self.typing_ref(n.kids[0]) in ("AsyncIterator", "AsyncIterable", "AsyncGenerator"):
        # (an async generator's object leaves no async for: coroutines.agen_call)
        return "!AsyncIterator, AsyncIterable and AsyncGenerator are supported as an async generator function's return annotation, not here: iterate an async generator where its call makes it (async for x in f(...)), or an object of a class whose __aiter__ returns one with an async def __anext__"
    return "!unsupported type annotation"

def gen_galias_class(self, c: str) -> bool:
    # do subscripts of class c make types.GenericAlias: its body binds __class_getitem__ =
    # classmethod(GenericAlias) (galias, generic_aliases), or it inherits that from the base of its
    # single inheritance, which CPython looks the classmethod up in, through classes whose bodies
    # bind no __class_getitem__ of their own and that have no secondary base
    seen: dict[str, bool] = {}
    while c in self.classes and c not in seen:
        if c in self.galias:
            return True
        seen[c] = True
        ci = self.classes[c]
        if len(ci.roles) > 0 or "__class_getitem__" in self.body_names(ci.node):
            return False
        c = ci.base
    return False


def bare_base(self, n: Node) -> str:
    # the container that annotation n names bare, in a module that compiles Any as dyn: list, dict,
    # set, frozenset or tuple, by its builtin name where the program binds no other, or by typing's
    # (List, Dict, Set, FrozenSet, Tuple); "" for any other annotation, and in other modules, where
    # nothing holds a value whose type is not known. It reads names only, and makes no type
    if not self.dyn_policy(n.line):
        return ""
    base = ""
    abc = False  # (collections.abc's Set is no builtin set: gen_ann_base)
    if n.kind == "name" and n.s in ["list", "dict", "set", "frozenset", "tuple"]:
        base = "" if self.bound(n.s) else n.s
    elif n.kind == "name":
        base = self.typing_name(n.s)
        abc = self.imported(n.s).startswith("collections.abc.")
    elif n.kind == "attr":
        base = self.typing_attr(n)
        path = ""
        m = n
        while m.kind == "attr":
            path = "." + m.s + path
            m = m.kids[0]
        abc = m.kind != "name" or self.imported(m.s + path).startswith("collections.abc.")
    if base in ["List", "Dict", "Set", "FrozenSet", "Tuple"]:
        return "" if abc else base.lower()
    return base if base in ["list", "dict", "set", "frozenset", "tuple"] else ""

def bare_container(self, n: Node) -> str:
    # A bare container as an annotation (bare_base), in a compilation that gives it typing's
    # meaning (diagnostics.BAREANN): the container of Any items (list[Any], dict[Any, Any],
    # set[Any], frozenset[Any], tuple[Any, ...]); "" for any other annotation
    base = bare_base(self, n)
    if base == "list":
        return self.ctype("list", ["dyn"])
    if base == "dict" and self.key_problem("dyn") == "":
        return self.ctype("dict", ["dyn", "dyn"])
    if (base == "set" or base == "frozenset") and self.elem_problem("dyn") == "":
        return self.ctype(base, ["dyn"])
    if base == "tuple":
        return self.ctype("vtuple", ["dyn"])
    return ""

def text_stream_type(self) -> str:
    # open() has a native file handle; io.StringIO is a fixed-layout class.
    # io.TextIOWrapper specializes on its buffer and has no single class layout.
    cls = "io$StringIO"
    if cls in self.classes and cls not in self.tmpl and lib_source(self.classes[cls].node.line, self.libdir, "io.py"):
        return self.union_type(["file", cls])
    return "file"


def gen_class_family(self, ts: list[str]) -> str:
    # the type of an annotation A | B ... whose members include classes of the program derived
    # from another member, whose type holds their objects too: the union of the others
    # (datetime | date is date, Base | Child | Other is Base | Other); "" where there are none.
    # A member that is a union or an optional counts by its members, as union_type flattens it
    # (Union[Union[Base, Other], Child], or an alias of Base | Other with Child)
    ms: list[str] = []
    for t in ts:
        t = self.rec_type(t)
        if is_opt(t):
            ms.append("None")
            t = unopt(t)
        ms.extend(umembers(t) if is_union(t) else [t])
    cs = [t for t in ms if t in self.classes and self.classes[t].exc == ""]
    drop = [c for c in cs if len([b for b in cs if b != c and self.derives(c, b)]) > 0]
    if len(drop) == 0:
        return ""
    return self.union_type([t for t in ms if t not in drop])

def gen_ann_base(self, b: Node) -> str:
    # what b of annotation b[...] is (a name or attribute): list, dict, tuple, set, frozenset, or
    # typing's name in lower case (callable, optional, union, ...), with Mapping a dict, Sequence
    # a list and MutableSet a set; or "!" and why not
    base = b.s
    abcset = False  # (collections.abc's Set, not typing's, which is the builtin set)
    if b.kind == "attr":
        base = self.typing_attr(b).lower()  # typing.List[int]
        abcset = base == "set" and self.dotted(b) != "" and self.imported(self.dotted(b)).startswith("collections.abc.")
    elif base != "list" and base != "dict" and base != "tuple" and base != "set" and base != "frozenset":
        abcset = self.imported(base) == "collections.abc.Set"
        base = self.typing_name(base)
        if base.startswith("!"):
            return base
        base = base.lower()
    if base == "abstractset":
        return "aset"  # (typing.AbstractSet[T]: a set or a frozenset, utils.is_aset)
    if abcset:
        # collections.abc.Set[T] is a set[T], as its annotation has always been taken, until the
        # program gives one a frozenset: it is then compiled again with each an AbstractSet's
        # type (coerce's hint), which programs that compile without one never see
        self.abcsets = True
        return "aset" if self.hint_has("abstract-sets") else "set"
    if base == "mapping" or base == "mutablemapping":
        return "dict"  # (collections.abc's and typing's: what a dict is)
    if base == "sequence" or base == "mutablesequence":
        return "list"
    if base == "mutableset":
        return "set"
    return "!" + CLASSVAR if base == "classvar" else base

def gen_literal_ann(self, items: list[Node], line: int) -> str:
    # Literal[v, ...] as an annotation: the type of its values, which CPython does not check
    # against it. A value is True or False, an int (also negative), a str or bytes literal, None
    # or a nested Literal[...]; values of several types make their union (Literal["r", None]:
    # str | None), where there is one. "!" and why not
    ts: list[str] = []
    for x in items:
        t = ""
        if x.kind == "True" or x.kind == "False":
            t = "bool"
        elif x.kind == "int" or (x.kind == "unary" and x.s == "-" and len(x.kids) == 1 and x.kids[0].kind == "int"):
            t = BIG if self.int_policy(line) else "int"
        elif x.kind == "str":
            t = "str"
        elif x.kind == "bytes":
            t = "bytes"
        elif x.kind == "None":
            t = "None"
        elif x.kind == "index" and (x.kids[0].kind == "name" or x.kids[0].kind == "attr") and self.ann_base(x.kids[0]) == "literal":
            t = self.literal_ann(x.kids[1].kids if x.kids[1].kind == "tuple" else [x.kids[1]], line)
        if t == "" or t.startswith("!"):
            return t if t != "" else "!Literal[...] is supported with bool, int, str and bytes literals and None"
        if t not in ts:
            ts.append(t)
    if len(ts) == 0:
        return "!unsupported type annotation"
    return ts[0] if len(ts) == 1 else self.union_type(narrowed(ts))  # (a union holds 64-bit ints, as an annotated one: ann)

def gen_ann_items(self, xs: list[Node]) -> list[str]:
    # the types annotations xs denote, those of tuple[...] or of Callable[[...], R]'s parameters:
    # *Ts and *tuple[A, B] give the types they unpack (see unpack_ann)
    ts: list[str] = []
    for x in xs:
        if x.kind == "starred":
            u = self.unpack_ann(x)
            ts.extend([u] if u.startswith("!") else targs(u))
        else:
            ts.append(self.ann(x))
    return ts

def gen_unpack_ann(self, n: Node) -> str:
    # the tuple type that *X (starred node n) unpacks in an annotation: a TypeVarTuple, which a
    # specialization of a generic class binds (see bind), or tuple[A, B]; or "!" and why not
    x = n.kids[0]
    if x.kind == "name" and x.s in self.tvtuples:
        t = self.tvar(x.s)
        return t if t != "" else f"!TypeVarTuple '{short(x.s)}'{TYPEVAR}"
    t = self.ann(x)
    if t.startswith("!") or is_tuple(t):
        return t
    return f"!*{typestr(t)} in an annotation is not supported: a TypeVarTuple (*Ts) or a tuple (*tuple[A, B]) unpacks"

def gen_tvar(self, s: str) -> str:
    # what type variable s is bound to where an annotation names it, or "": in a specialization
    # of a generic class (its fields and methods), what the call that made the object bound
    c = self.selfcls if self.selfcls != "" else self.curfn.cls
    if c in self.classes and s in self.classes[c].tvars:
        return self.classes[c].tvars[s]
    return self.fn_typevar(self.curfn, s) if self.selfcls == "" else ""


def gen_bound_annotation(self, n: Node, bindings: dict[str, str], cls: str, head: bool = False) -> Node:
    # Substitute into a private annotation tree, without changing the declaration
    # shared by other specializations or borrowing the caller's annotation scope.
    a = self.parse_expr(n.s) if n.kind == "str" else n
    if a.kind == "name" and a.s in bindings:
        return mk("boundtype", bindings[a.s], a.line, [])
    if (a.kind == "name" or a.kind == "attr") and self.typing_ref(a) == "Self":
        return mk("boundtype", cls if cls != "" else "!typing.Self is only supported in a class, for its methods and fields", a.line, [])
    if not head and a.kind == "name" and cls in self.classes and self.classes[cls].origin == a.s:
        return mk("boundtype", cls, a.line, [])  # bare own generic class, like Self
    return mk(a.kind, a.s, a.line, [self.bound_annotation(a.kids[i], bindings, cls, a.kind == "index" and i == 0) for i in range(len(a.kids))])


def gen_lexical_ann(self, n: Node, f: FnInfo) -> str:
    names: list[str] = []
    name = self.typevar_in([n], names)
    while name != "":
        names.append(name)
        name = self.typevar_in([n], names)
    bindings: dict[str, str] = {}
    for name in names:
        t = self.fn_typevar(f, name)
        if t == "":
            return ""
        bindings[name] = t
    cls = ""
    scope: FnInfo | None = f
    while scope is not None:
        if scope.cls != "":
            cls = scope.cls
            break
        scope = scope.tvouter
    t = self.ann(self.bound_annotation(n, bindings, cls))
    return "" if t.startswith("!") else t

def gen_self_type(self) -> str:
    # typing.Self: the class of the method or field it annotates (there is no inheritance)
    c = self.selfcls if self.selfcls != "" else self.curfn.cls
    return c if c != "" else "!typing.Self is only supported in a class, for its methods and fields"

def gen_pathlike(self, n: Node) -> bool:
    # is annotation n os.PathLike or os.PathLike[T]
    if n.kind == "str":
        n = self.parse_expr(n.s)
    return self.imported_ref(n.kids[0] if n.kind == "index" else n) == "os.PathLike"

def gen_imported_ref(self, n: Node) -> str:
    # what a name or an attribute chain on one refers to through the imports ("os.fspath"), or ""
    p = ""
    while n.kind == "attr":
        p = "." + n.s + p
        n = n.kids[0]
    return self.imported(n.s + p) if n.kind == "name" else ""

def gen_union_members(self, n: Node, out: list[Node]) -> list[Node]:
    # the members of a union annotation A | B | ..., in order
    if n.kind == "binop" and n.s == "|":
        self.union_members(n.kids[0], out)
        self.union_members(n.kids[1], out)
    else:
        out.append(n)
    return out

def gen_has_path(self, n: Node) -> bool:
    return any(self.pathlike(x) for x in self.union_members(n, []))

def gen_path_union(self, ms: list[Node]) -> str:
    # the type of a union (members ms) that holds os.PathLike, which is dropped: a value of
    # another path type cannot exist in Pystachy, so str | os.PathLike[str] is a str (and with
    # None, str | None), or "!" and the error
    s = False
    none = False
    for x in ms:
        if not self.pathlike(x):
            t = self.ann(x)
            if t.startswith("!"):
                return t
            if t != "str" and t != "None" and t != "opt[str]":
                return "!" + PATHLIKE.replace(" with str ", f" with str, not with {typestr(t)} ")
            s = s or t != "None"
            none = none or t != "str"
    return ("opt[str]" if none else "str") if s else "!" + PATHLIKE

def bad_attr(n: Node) -> Node | None:
    # the first read in expression n, as CPython evaluates it, of a module attribute that does
    # not exist (Loader.qexpr's badattr: CPython's AttributeError), or that a module Pystachy
    # provides does not offer; else None. A module as a value, or its __dict__, is no such read
    if n.kind == "badattr" and (" has no attribute " in n.s or " is not offered by " in n.s):
        return n
    for k in n.kids:
        r = bad_attr(k)
        if r is not None:
            return r
    return None

def gen_typevar_def(self, st: Node) -> bool:
    # is st T = TypeVar("T") or Ts = TypeVarTuple("Ts") (typing's or typing_extensions'): T is
    # then a name only annotations use
    if st.kind != "assign" or len(st.kids) != 2 or st.kids[0].kind != "name" or st.kids[1].kind != "call":
        return False
    c = st.kids[1]
    ref = self.imported_ref(c.kids[0])
    kind = ref[7:] if ref.startswith("typing.") else ""
    if kind != "TypeVar" and kind != "TypeVarTuple":
        return False
    self.line = st.line
    if len(c.kids) < 2 or c.kids[1].kind != "str":
        self.err(f"{kind}() needs the type variable's name, a string, as its first argument")
    constraints = 0
    bound = False
    for a in c.kids[2:]:
        # (constraints and a bound only restrict what binds the variable, which the arguments'
        # types do; Loader.deftime has read them as annotations, which run no code)
        if a.kind != "kw" and kind == "TypeVar":
            constraints += 1
        elif a.kind == "kw" and a.s == "bound" and kind == "TypeVar":
            bound = True
        elif a.kind != "kw" or not is_const(a.kids[0]):
            self.err(f"a {kind}'s arguments other than its name{', constraints and bound' if kind == 'TypeVar' else ''} must be constants")
        b = bad_attr(a.kids[0] if a.kind == "kw" else a) if kind == "TypeVar" and (a.kind != "kw" or a.s == "bound") else None
        if b is not None:
            # (an attribute that its module does not bind, which Loader.qexpr leaves as badattr:
            # CPython raises AttributeError there, though it checks no bound or constraint)
            self.line = b.line
            self.err(f"{b.s} (CPython evaluates a TypeVar's constraints and bound when the assignment runs)")
        if a.kind == "kw" and a.s == "default":
            self.tvdefaults[st.kids[0].s] = True
    if constraints == 1:
        self.err("A single constraint is not allowed (CPython raises this TypeError when the assignment runs)")
    if constraints > 0 and bound:
        self.err("Constraints cannot be combined with bound=... (CPython raises this TypeError when the assignment runs)")
    if kind == "TypeVarTuple":
        self.tvtuples[st.kids[0].s] = True
    return True

def gen_typevar_in(self, anns: list[Node], skip: list[str]) -> str:
    # the first TypeVar (or TypeVarTuple) annotations anns mention (also in a string) but those
    # of skip, or ""
    if len(self.typevars) == 0:
        return ""
    for a in anns:
        if a.kind == "str":
            a = self.parse_expr(a.s)
        if a.kind == "name" and a.s in self.typevars and a.s not in skip:
            return a.s
        r = self.typevar_in(a.kids, skip)
        if r != "":
            return r
    return ""

def gen_any_in(self, anns: list[Node]) -> bool:
    # do annotations anns mention typing.Any (also in a string: Any, list[Any], Mapping[str, Any],
    # Callable[..., Any]); a type alias they name is its value already (see unalias_all)
    for a in anns:
        if a.kind == "str":
            a = self.parse_expr(a.s)
        if (a.kind == "attr" or (a.kind == "name" and a.s not in self.classes)) and self.typing_ref(a) == "Any":
            return True
        if a.kind == "index" and self.typing_ref(a.kids[0]) == "Literal":
            continue  # (its strings are values: Literal["Any"])
        if a.kind == "index" and self.typing_ref(a.kids[0]) == "Annotated":
            xs = a.kids[1].kids if a.kids[1].kind == "tuple" else [a.kids[1]]
            if self.any_in(xs[:1]):
                return True
            continue  # (only its first argument is a type; later arguments are metadata)
        if a.kind != "attr" and self.any_in(a.kids):
            return True
    return False

def gen_any_variables(self, n: Node, classbody: bool, local: bool = False) -> None:
    # Initialized module/local names can use the same inference as plain assignments.
    # Do this before flow, global lookahead and local retyping inspect the statements.
    # Class fields and attribute targets keep their storage annotations; annotation-only
    # declarations of a function's names (local) also stay intact, since they establish a
    # local without assigning it, while a module's binds nothing (CPython records only its
    # annotation), so the name's assignments type it, as if unannotated (mypy's orjson: Any
    # before an optional import)
    if n.kind == "class" or n.kind == "subclass":
        for k in n.kids:
            self.any_variables(k, True, local)
        return
    if n.kind == "def":
        self.any_variables(n.kids[2], False, True)
        return
    # (In a module that compiles Any as dyn, an annotation is kept, but one that gives a class of
    # the program a type argument that mentions Any, box: Box[Any] = Box(3): a generic class's
    # specialization is its constructor call's, #782)
    generic = n.kind == "annassign" and len(n.kids) == 3 and n.kids[1].kind == "index" and n.kids[1].kids[0].kind == "name" and n.kids[1].kids[0].s in self.classes
    if not classbody and n.kind == "annassign" and len(n.kids) == 3 and n.kids[0].kind == "name" and self.any_in([n.kids[1]]) and (not self.dyn_policy(n.line) or generic):
        put_kind(n, "assign")
        put_kids(n, [n.kids[0], n.kids[2]])
    elif not classbody and not local and n.kind == "annassign" and len(n.kids) == 2 and n.kids[0].kind == "name" and self.any_in([n.kids[1]]) and not self.dyn_policy(n.line):
        put_kind(n, "pass")
        put_kids(n, [])
    for k in n.kids:
        self.any_variables(k, classbody, local)

def gen_class_params(self, st: Node) -> str:
    # class C[T, *Ts] (subclass node st, its type parameters its first base): why it cannot be a
    # generic class as class C(Generic[T, *Ts]) is, or "" once its type parameters are type
    # variables (TypeVar's or TypeVarTuple's, as typevar_def makes them)
    tp = st.kids[1]
    names = tp.s.split()  # (each a name of its own, see Loader.qren)
    kinds = [x.s.replace("=", "") for x in tp.kids]
    if len(st.kids) > 2:
        return "a generic class (class C[T]) with a base class is not supported"
    if "**" in kinds:
        return f"ParamSpec type parameters (**{short(names[kinds.index('**')])}) are not supported"
    if kinds.count("*") > 1:
        return "a generic class with more than one TypeVarTuple type parameter (*Ts) is not supported"
    for i in range(len(names)):
        self.typevars.append(names[i])
        if kinds[i] == "*":
            self.tvtuples[names[i]] = True
        if tp.kids[i].s.endswith("="):
            self.tvdefaults[names[i]] = True
    return ""

def gen_sentinel_param(self, p: Node) -> bool:
    # is parameter p annotated with a type that cannot hold the sentinel that its default names, a
    # module's object() (sentinelglobals): then only that sentinel is an object() p can be given
    if p.kind != "param" or p.kids[0].kind == "noann" or p.kids[1].kind != "name" or p.kids[1].s not in self.sentinelglobals:
        return False
    return holds_no_object(self.vtype(p.kids[0]))

def gen_alias_value(self, name: str) -> Node:
    # the value of type alias name: a type statement's, or that an assignment binds (of
    # N = NewType("N", T), T: Loader.newtype)
    st = self.taliases[name]
    if st.kind == "assign" and st.kids[1].kind == "call":
        return st.kids[1].kids[2]
    return st.kids[0].kids[0] if st.kind == "typealias" else st.kids[1]

def gen_alias_params(self, name: str) -> list[str]:
    # the type parameters of type alias name: a type statement's, or else the TypeVars its value
    # names, in order, which a subscript binds as typing's does (Pair = tuple[T, T]: Pair[int])
    st = self.taliases[name]
    if st.kind == "typealias":
        return st.kids[0].s.split()
    out: list[str] = []
    v = self.alias_whole(name)
    if v.kind != "name" or v.s not in self.typevars:  # (X = T is the TypeVar, which takes none)
        self.alias_tvars(self.alias_value(name), out, [name])
    return out

def gen_alias_whole(self, name: str) -> Node:
    # the value of assigned type alias name, past the assigned aliases it names whole (Y = X)
    v = self.alias_value(name)
    seen: list[str] = [name]
    while v.kind == "name" and v.s in self.taliases and self.taliases[v.s].kind == "assign" and v.s not in seen:
        seen.append(v.s)
        v = self.alias_value(v.s)
    return v

def gen_alias_problem(self, e: Node) -> str:
    # the TypeError CPython raises evaluating e, (part of) an assigned type alias's value, where
    # a subscript takes the wrong number of type arguments (Box[int, str]; Loader.type_value has
    # checked its form, and deftime what it reads), or "!" and why Pystachy does not support it;
    # or ""
    k = e.kind
    if k == "binop" or k == "tuple" or k == "list" or k == "starred":
        for x in e.kids:
            r = self.alias_problem(x)
            if r != "":
                return r
        return ""
    if k != "index":
        return ""
    r = self.alias_problem(e.kids[1])  # (its arguments are evaluated first)
    if r != "":
        return r
    b = e.kids[0]
    xs = e.kids[1].kids if e.kids[1].kind == "tuple" else [e.kids[1]]
    n = len(xs)
    p = self.imported_ref(b)
    nm = p[p.rfind(".") + 1 :]
    starred = len([x for x in xs if x.kind == "starred"]) > 0
    if p.startswith("typing.") and nm in ["Optional", "ClassVar", "Final", "Required", "NotRequired", "ReadOnly", "TypeGuard", "TypeIs", "Unpack"]:
        if e.kids[1].kind != "tuple" and not starred:
            return ""
        # (CPython's messages add the arguments' reprs)
        if nm == "Optional":
            return "typing.Optional requires a single type"
        return f"{nm} accepts only a single type" if nm in ["Required", "NotRequired", "ReadOnly"] else f"{p} accepts only single type"
    if b.kind == "name" and b.s == FLEXIBLE_ALIAS and (n != 2 or starred):
        return "!mypy_extensions.FlexibleAlias takes two type arguments here, FlexibleAlias[T, X]: the alias's type variables, then the type it stands for"
    if starred:
        return ""  # (*Ts: as many as it unpacks)
    if b.kind == "name" and b.s in self.taliases:
        return self.alias_args(b.s, n)
    if b.kind == "name" and b.s in self.tparams:
        tvs = self.tparams[b.s]
        lo = len([t for t in tvs if t not in self.tvdefaults and t not in self.tvtuples])
        hi = n if len([t for t in tvs if t in self.tvtuples]) > 0 else len(tvs)
        c = shown(b.s) if "$" in b.s and not b.s.startswith("__main__$") else "__main__." + shown(b.s)
        if n < lo or n > hi:
            return f"Too {'many' if n > hi else 'few'} arguments for <class '{c}'>; actual {n}, expected {'at least ' + str(lo) if n < lo else str(hi)}"
        return ""
    if nm == "Callable" and (p.startswith("typing.") or p.startswith("collections.abc.")):
        return "Callable must be used as Callable[[arg, ...], result]" if n != 2 or (xs[0].kind != "list" and xs[0].kind != "ellipsis") else ""
    if p.startswith("collections.abc."):
        return f"type '{nm}' is not subscriptable" if nm in ["Hashable", "Sized", "Buffer"] else ""  # (the others take any)
    if not p.startswith("typing."):
        return ""  # (list[...], tuple[...]: any arguments, as types.GenericAlias takes them)
    if nm in TYPEARGS:
        lo = int(TYPEARGS[nm][0])
        hi = int(TYPEARGS[nm][-1])
        if n < lo or n > hi:
            return f"Too {'many' if n > hi else 'few'} arguments for {p}; actual {n}, expected {'at least ' + str(lo) if lo != hi else str(hi)}"
        return ""
    if nm == "Union":
        return "Cannot take a Union of no types" if n == 0 else ""
    if nm == "Annotated":
        return "Annotated[...] should be used with at least two arguments (a type and an annotation)" if n < 2 else ""
    if nm == "Tuple" or nm == "Literal":
        return ""
    return f"!{p}[...] is not supported in a type alias's value"

# CPython's TypeError for N[...] of a NewType N, also of one whose type names a TypeVar
NEWTYPE_SUBSCRIPT = "'NewType' object is not subscriptable"


def gen_alias_args(self, name: str, n: int) -> str:
    # (alias_problem) CPython's TypeError for name[...] with n type arguments, name a type alias
    st = self.taliases[name]
    if st.kind == "typealias":
        return "Only generic type aliases are subscriptable" if st.kids[0].s == "" else ""  # (others take any)
    if self.newtype_name(name):
        return NEWTYPE_SUBSCRIPT  # (N = NewType("N", list[T]) too: a NewType is no generic alias)
    v = self.alias_whole(name)
    if v.kind == "name" and v.s in self.taliases:
        return self.alias_args(v.s, n)  # (X = Y of a type statement Y: that TypeAliasType)
    if v.kind == "name" and v.s in self.typevars:
        return f"'typing.{'TypeVarTuple' if v.s in self.tvtuples else 'TypeVar'}' object is not subscriptable"
    if v.kind == "name":
        return f"type '{short(v.s)}' is not subscriptable"  # (Pos = int)
    tps = self.alias_params(name)
    if len([t for t in tps if t in self.tvtuples]) > 0 and n >= len(tps) - 1:
        return ""  # (*Ts takes the others)
    return self.alias_arity(name, tps, n)

def gen_alias_arity(self, name: str, tps: list[str], n: int) -> str:
    # why type alias name, whose type parameters are tps, cannot take n type arguments, or ""
    if len(tps) == 0:
        return f"type alias '{short(name)}' is not generic: it takes no type arguments"
    if n != len(tps):
        return f"type alias '{short(name)}' takes {len(tps)} type argument{'s' if len(tps) != 1 else ''} ({', '.join([short(x) for x in tps])}), not {n}"
    return ""

def gen_alias_variadic(self, name: str) -> bool:
    # is a type parameter of type alias name a TypeVarTuple or a ParamSpec (a type statement's
    # kinds are Parser.typeparams')
    st = self.taliases[name]
    if st.kind == "typealias":
        return len([x for x in st.kids[0].kids[1:] if x.s.replace("=", "") != ""]) > 0
    return len([x for x in self.alias_params(name) if x in self.tvtuples]) > 0

def gen_alias_tvars(self, a: Node, out: list[str], seen: list[str]) -> None:
    # (alias_params) the TypeVars annotation a names, also through the aliases it names whole
    if a.kind == "name" and a.s in self.typevars and a.s not in out:
        out.append(a.s)
    if a.kind == "name" and a.s in self.taliases and a.s not in seen and self.taliases[a.s].kind == "assign":
        seen.append(a.s)  # (once: what it names again adds no TypeVar)
        self.alias_tvars(self.taliases[a.s].kids[1], out, seen)
    if a.kind == "index" and a.kids[0].kind == "name" and a.kids[0].s in self.taliases:
        self.alias_tvars(a.kids[1], out, seen)  # (its type arguments, not its own parameters)
        return
    for k in a.kids:
        self.alias_tvars(k, out, seen)

def gen_newtype_name(self, name: str) -> bool:
    # is name a module global that N = NewType("N", T) binds (Loader.newtype), a type alias of T
    # whose calls return their argument
    return name in self.taliases and self.taliases[name].kind == "assign" and self.taliases[name].kids[1].kind == "call"

def gen_ann_reads(self, e: Node) -> None:
    # CPython evaluates e, an assigned type alias's value, the T of N = NewType("N", T) or an
    # annotation of module code or a class body (def_ann_reads, an annotated assignment's), where
    # its statement runs (aliasvalue, newtype): an attribute it reads through a module (a.C),
    # which Loader.reads marks (Node.chk), may not be bound yet, as during a circular import, or
    # the import it needs may have raised: their errors, as isinstance's argument has them
    # (isinst_reads). A name alone is bound then (Loader.reads rejects one that may not be); the
    # names of a string, a forward reference, which CPython does not evaluate, are not marked
    # (Loader.qann parses it later)
    if e.kind == "name":
        if e.chk:
            self.modchk(e)
            if (e.s in self.classes or self.newtype_name(e.s)) and e.s in self.gflag:
                self.guard(self.scalar('xor', [Val(self.mload('bool', f'@g.{e.s}.def'), 'bool'), Val('true', 'bool')]), self.unbound(e.s))
        return
    for k in e.kids:
        self.ann_reads(k)

def gen_def_ann_reads(self, d: Node) -> None:
    # def statement d runs in module code or a class body: CPython evaluates its annotations
    # there (unless its module imports annotations from __future__, where Loader.ann marks none),
    # after its defaults, in the order its compiler visits them: the parameters after the
    # positional-only ones, those, *args, the keyword-only ones, **kwargs, then the return's
    # (each as ann_reads checks a type alias's value)
    ps = d.kids[0].kids
    lim = d.kids[0].s.split(",")
    posonly = int(lim[0])
    kwonly = int(lim[1])
    order: list[Node] = [ps[i] for i in range(len(ps)) if ps[i].kind == "param" and i >= posonly and (kwonly < 0 or i < kwonly)]
    order.extend(ps[:posonly])
    order.extend([p for p in ps if p.kind == "starparam"])
    order.extend([ps[i] for i in range(len(ps)) if ps[i].kind == "param" and kwonly >= 0 and i >= kwonly])
    order.extend([p for p in ps if p.kind == "dstarparam"])
    for p in order:
        self.ann_reads(p.kids[0])
    self.ann_reads(d.kids[1])

def gen_alias_kept(self, name: str) -> bool:
    # does the assignment that binds type alias name stay in the module's code: Pos = int binds
    # a class, which can be called (Pos("3")), as does an alias of such an alias; the other
    # values can only be named by annotations
    st = self.taliases[name]
    v = st.kids[1] if st.kind == "assign" else st
    if v.kind == "name" and v.s in self.taliases:
        return self.alias_kept(v.s)
    return v.kind == "name" and v.s in ["int", "float", "str", "bool"]

def gen_rec_type(self, t: str) -> str:
    # Unfold one named edge only. The result still contains finite rec[...] edges.
    if t.startswith("rec[") and t.endswith("]"):
        return self.recursive.get(t[4:-1], t)
    return t

def gen_rec_fold(self, t: str) -> str:
    # Mutable storage uses the named edge, while values expose its outer shape.
    for name in self.recursive:
        if self.recursive[name] == t:
            return "rec[" + name + "]"
    return t

def gen_rec_edge(self, n: Node, name: str, tps: list[str]) -> bool:
    # is annotation n recursive alias name itself, as its value names it: the name, or for a
    # generic alias the name with its own type parameters tps, in their order (Value[F])
    if len(tps) == 0:
        return n.kind == "name" and n.s == name
    if n.kind != "index" or n.kids[0].kind != "name" or n.kids[0].s != name:
        return False
    xs = n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]
    return len(xs) == len(tps) and all([xs[i].kind == "name" and xs[i].s == tps[i] for i in range(len(tps))])

def gen_rec_names(self, n: Node, names: list[str]) -> bool:
    # does annotation n name one of names (the recursive alias, its type parameters) at any depth
    if n.kind == "name" and n.s in names:
        return True
    return any([self.rec_names(k, names) for k in n.kids])

def gen_rec_generic(self, name: str) -> bool:
    # is name a generic PEP 695 alias whose value holds itself behind a list or a dict
    # (type Value[F] = int | F | list[Value[F]] | dict[str, Value[F]]): its uses name a graph
    # per type arguments (rec_instance), which unalias leaves whole
    st = self.taliases[name]
    if st.kind != "typealias" or st.kids[0].s == "" or self.alias_variadic(name):
        return False
    tps = self.alias_params(name)
    for n in self.union_members(self.alias_value(name), []):
        if n.kind == "index" and n.kids[0].kind == "name" and n.kids[0].s == "list" and self.rec_edge(n.kids[1], name, tps):
            return True
        if n.kind == "index" and n.kids[0].kind == "name" and n.kids[0].s == "dict" and n.kids[1].kind == "tuple" and len(n.kids[1].kids) == 2 and self.rec_edge(n.kids[1].kids[1], name, tps):
            return True
    return False

def gen_rec_members(self, name: str, tps: list[str], args: list[str]) -> list[str]:
    # the member types of recursive alias name's value, its self edges written rec[@] and its
    # type parameters tps the types args; [] where the value is not of the supported shape:
    # None, scalars, a type parameter, a tuple that names neither the alias nor a parameter,
    # list[Self] and dict[str, Self]. Self edges occur only behind those containers
    members: list[str] = []
    recursive = False
    for n in self.union_members(self.alias_value(name), []):
        if n.kind == "None":
            members.append("None")
        elif n.kind == "name" and n.s in ["int", "float", "bool", "str"]:
            members.append(n.s)
        elif n.kind == "name" and n.s in tps:
            members.append(args[tps.index(n.s)])
        elif n.kind == "index" and n.kids[0].kind == "name" and n.kids[0].s == "list" and self.rec_edge(n.kids[1], name, tps):
            members.append("list[rec[@]]")
            recursive = True
        elif n.kind == "index" and n.kids[0].kind == "name" and n.kids[0].s == "dict" and n.kids[1].kind == "tuple" and len(n.kids[1].kids) == 2 and n.kids[1].kids[0].kind == "name" and n.kids[1].kids[0].s == "str" and self.rec_edge(n.kids[1].kids[1], name, tps):
            members.append("dict[str,rec[@]]")
            recursive = True
        elif n.kind == "index" and n.kids[0].kind == "name" and n.kids[0].s == "tuple" and not self.rec_names(n, [name] + tps):
            t = self.ann(n)
            if t.startswith("!") or not (is_tuple(t) or is_vtuple(t)):
                return []
            members.append(t)
        else:
            return []
    return members if recursive else []

def gen_rec_named(self, name: str, members: list[str]) -> str:
    # make name a recursive graph of members (rec_members): the graph an earlier name has of
    # the same members, else its own. A value of json.JSONValue is then one of a program's
    # alias that lists JSONValue's members, as CPython's is. "", or why no union holds them
    for x in list(self.recursive):
        if self.union_type([m.replace("rec[@]", "rec[" + x + "]") for m in members]) == self.recursive[x]:
            self.recursive[name] = self.recursive[x]
            return ""
    t = self.union_type([m.replace("rec[@]", "rec[" + name + "]") for m in members])
    if t.startswith("!"):
        return t[1:]
    if not is_union(unopt(t)):
        return "a recursive alias needs two member types"
    self.recursive[name] = t
    return ""

def gen_recursive_aliases(self) -> None:
    # Nongeneric PEP 695 aliases of scalar/None members, tuples, list[Self] and
    # dict[str, Self]. Self edges occur only behind containers. Other recursive
    # forms keep alias_ann's diagnostic; no alias cycles or depth expansion.
    # A generic alias of that shape names a graph where its type arguments are known
    # (rec_instance).
    for name in self.taliases:
        st = self.taliases[name]
        if st.kind != "typealias" or st.kids[0].s != "":
            continue
        members = self.rec_members(name, [], [])
        if len(members) > 0:
            self.rec_named(name, members)

def gen_rec_instance(self, name: str, xs: list[Node]) -> str:
    # the type of generic recursive alias name (rec_generic) with type arguments xs: its
    # graph for those types, named by them, or "!" and why not
    args = [self.ann(x) for x in xs]
    for i in range(len(args)):
        if args[i].startswith("!"):
            return args[i]
        # (a promoting int is the 64-bit int a recursive alias's int member is: bigints.py)
        args[i] = "int" if args[i] == BIG else "opt[int]" if args[i] == BIGOPT else args[i]
    inst = name + "<" + ",".join(args).replace("[", "(").replace("]", ")") + ">"
    if inst not in self.recursive:
        members = self.rec_members(name, self.alias_params(name), args)
        if len(members) == 0:
            return f"!recursive type aliases are not supported: '{short(name)}' refers to itself"
        why = self.rec_named(inst, members)
        if why != "":
            return f"!type alias '{short(name)}': {why}"
    return self.recursive[inst]

def gen_unalias(self, a: Node, seen: list[str]) -> Node:
    # annotation a with each type alias that it names replaced by the alias's value, where a
    # generic alias's type arguments replace its type parameters; what cannot be replaced (a
    # recursive alias, seen: those being replaced; a generic alias without the type arguments
    # it needs) is left for alias_ann's error
    k = a.kind
    if k == "noann":
        return a  # (a generic def's, which types nothing)
    if k == "name" and a.s in self.recursive:
        return a  # preserve the named graph, never expand its self edge
    self.unaliased += 1  # (the nodes it has made of the annotation, which aliases of aliases can double)
    if self.unaliased > TYPE_SIZE:
        self.err(f"the type aliases this annotation names expand to more than {TYPE_SIZE} nodes (not supported: simplify them)")
    if k == "name" and a.s in self.taliases and a.s not in seen and (self.taliases[a.s].kind == "assign" or self.taliases[a.s].kids[0].s == ""):
        return self.unalias(flexible_value(clone(self.alias_value(a.s))), seen + [a.s])
    if k == "index" and a.kids[0].kind == "name" and a.kids[0].s in self.taliases and a.kids[0].s not in seen:
        name = a.kids[0].s
        tps = self.alias_params(name)
        xs = a.kids[1].kids if a.kids[1].kind == "tuple" else [a.kids[1]]
        if len(tps) == 0 or len(xs) != len(tps) or self.alias_variadic(name) or self.newtype_name(name):
            return a  # (left for alias_ann's error)
        if self.rec_generic(name):
            # (a recursive alias's graph for these type arguments, which alias_ann names: rec_instance)
            put_kid(a, 1, self.unalias(a.kids[1], seen))
            return a
        # (the type arguments replace the type parameters first: in type Pair[Row] = ..., Row is
        # the parameter, not the module's alias Row)
        v = self.subst_ann(clone(self.alias_value(name)), tps, [self.unalias(x, seen) for x in xs])
        return self.unalias(flexible_value(v), seen + [name])
    for i in range(len(a.kids)):
        put_kid(a, i, self.unalias(a.kids[i], seen))
    return a

def flexible_value(v: Node) -> Node:
    # (unalias) type alias value v, or X where v is mypy_extensions' FlexibleAlias[T, X]: mypy
    # expands such an alias to its last type argument, so mypy's Bogus = FlexibleAlias[T, T] makes
    # Bogus[list[int]] a list[int] (alias_problem rejects other numbers of type arguments)
    if v.kind == "index" and v.kids[0].kind == "name" and v.kids[0].s == FLEXIBLE_ALIAS and v.kids[1].kind == "tuple" and len(v.kids[1].kids) == 2:
        return v.kids[1].kids[1]
    return v

def gen_subst_ann(self, n: Node, tps: list[str], args: list[Node]) -> Node:
    # annotation n (a copy) with type parameters tps replaced by annotations args
    if n.kind == "name" and n.s in tps:
        return clone(args[tps.index(n.s)])
    for i in range(len(n.kids)):
        put_kid(n, i, self.subst_ann(n.kids[i], tps, args))
    return n

def gen_alias_ann(self, n: Node) -> str:
    # the type that annotation n, type alias X or X[...], denotes, or "!" and why not
    name = n.s if n.kind == "name" else n.kids[0].s
    if n.kind == "name" and name in self.recursive:
        return self.recursive[name]
    tps = self.alias_params(name)
    xs = (n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]) if n.kind == "index" else []
    if name in self.resolving:
        return f"!recursive type aliases are not supported: '{short(name)}' refers to itself"
    if n.kind == "index" and self.newtype_name(name):
        return "!" + NEWTYPE_SUBSCRIPT + " (CPython raises TypeError where it evaluates this annotation)"
    if n.kind == "index" and self.alias_variadic(name):
        return f"!type alias '{short(name)}' with a TypeVarTuple (*Ts) or ParamSpec (**P) parameter is not supported with type arguments: write its value out"
    if n.kind == "index" and self.alias_arity(name, tps, len(xs)) != "":
        return "!" + self.alias_arity(name, tps, len(xs))
    if n.kind == "name" and len(tps) > 0 and self.taliases[name].kind == "typealias":
        return f"!generic type alias '{short(name)}' needs its type arguments here ({short(name)}[{', '.join([short(x) for x in tps])}])"
    if n.kind == "index" and self.rec_generic(name):
        return self.rec_instance(name, xs)
    self.resolving.append(name)
    self.unaliased = 0
    try:
        t = self.ann(self.unalias(clone(n), []))
    finally:
        self.resolving.pop()  # (also where Unmade unwinds: gen_late_fields)
    if t.startswith("!") and not t.startswith("!type alias") and not t.startswith("!recursive type aliases") and not t.startswith("!generic type alias"):
        return f"!type alias '{short(name)}': {t[1:]}"
    return t

def gen_unalias_all(self, n: Node) -> None:
    # replace the type aliases that the annotations in code n name (unalias): its defs'
    # parameters and returns and its annotated assignments, at any depth
    if n.kind == "def" or n.kind == "annassign":
        self.line = n.line
    if n.kind == "def":
        for p in n.kids[0].kids:
            self.unaliased = 0
            put_kid(p, 0, self.unalias(p.kids[0], []))
        self.unaliased = 0
        put_kid(n, 1, self.unalias(n.kids[1], []))
    elif n.kind == "annassign":
        self.unaliased = 0
        put_kid(n, 1, self.unalias(n.kids[1], []))
    for k in n.kids:
        self.unalias_all(k)

def gen_class_tvars(self, cls: str) -> list[str]:
    # the type variables of generic class cls, or of the one it specializes ([] for another class)
    if cls in self.tparams:
        return self.tparams[cls]
    return self.tparams.get(self.classes[cls].origin, []) if cls in self.classes else []

def gen_ann_problem(self, n: Node, ret: bool) -> str:
    # why typeof(n), for a return annotation (ret), or vtype(n) fails, or "" (one that raises
    # where CPython evaluates it is the loader's error: see Loader.deftime)
    t = self.ann(n)
    if t == "None" and not ret:
        return "None is only supported as a return type; annotate an optional value as T | None"
    return t[1:] if t.startswith("!") else ""

def gen_vtype(self, n: Node) -> str:
    # the annotation of a variable, parameter or field: None alone is only a return type
    why = self.ann_problem(n, False)
    if why != "":
        self.err(why)
    return self.ann(n)

def gen_typing_attr(self, n: Node) -> str:
    # the typing name an attribute denotes (typing.Optional, t.List after import typing as t), or ""
    p = ""
    while n.kind == "attr":
        p = "." + n.s + p
        n = n.kids[0]
    p = self.imported(n.s + p) if n.kind == "name" else ""
    return p[7:] if p.startswith("typing.") else p[16:] if p.startswith("collections.abc.") else ""

def gen_typing_ref(self, n: Node) -> str:
    # the typing (or collections.abc) name that a name or attribute n refers to, or "" (no error)
    if n.kind == "attr":
        return self.typing_attr(n)
    if n.kind != "name":
        return ""
    p = self.imported(n.s)
    if p.startswith("typing.") or p.startswith("collections.abc."):
        return p[p.rfind(".") + 1 :]
    return short(n.s) if short(n.s) in TYPING and "__future__.annotations" in self.imports.values() else ""

def class_binds(body: list[Node]) -> dict[str, int]:
    # how often a class body binds each name, or {} where a statement may bind names otherwise
    # than by a name target or a def (so that class_consts resolves none)
    n: dict[str, int] = {}
    for st in body:
        if st.kind == "assign":
            for t in st.kids[:-1]:
                if t.kind != "name":
                    return {}
                n[t.s] = n.get(t.s, 0) + 1
        elif st.kind == "annassign" and len(st.kids) == 3:
            if st.kids[0].kind != "name":
                return {}
            n[st.kids[0].s] = n.get(st.kids[0].s, 0) + 1
        elif st.kind == "def":
            n[st.s] = n.get(st.s, 0) + 1
        elif st.kind == "augassign" and st.kids[0].kind == "name":
            n[st.kids[0].s] = n.get(st.kids[0].s, 0) + 1  # (x += v binds x again: class_fields' fold_aug)
        elif st.kind != "annassign" and st.kind != "pass" and st.kind != "expr":
            return {}
    return n


def split_chains(body: list[Node]) -> list[Node]:
    # class body body, where a chained assignment of a constant or a name to names (tol = rel = 0,
    # __add__ = __radd__ = plus) is an assignment for each name, in order: CPython binds each to
    # the one value, which the constant, or the name read again, is (a name that a target binds
    # holds that value by then). Not one of another value, which binds every name to one object
    # (a = b = []), nor one to other targets
    out: list[Node] = []
    for st in body:
        v = st.kids[-1] if st.kind == "assign" and len(st.kids) > 2 else None
        if v is None or not (is_const(v) or v.kind == "name") or v.kind == "noann" or len([t for t in st.kids[:-1] if t.kind != "name"]) > 0:
            out.append(st)
            continue
        for i in range(len(st.kids) - 1):
            out.append(mk("assign", st.s, st.line, [st.kids[i], v if i == 0 else clone(v)]))
    return out if len(out) > len(body) else body


def aug_run(body: list[Node], i: int) -> int:
    # (typing_forms) how many augmented assignments of the name that statement i of class body
    # body binds follow it right after it (x = v; x += w; x -= u: 2), which class_fields folds into
    # it where their values keep its type (fold_aug)
    n = 0
    x = body[i].kids[0]
    while i + 1 + n < len(body) and body[i + 1 + n].kind == "augassign" and body[i + 1 + n].kids[0].kind == "name" and x.kind == "name" and body[i + 1 + n].kids[0].s == x.s:
        n += 1
    return n


def class_consts(e: Node, consts: dict[str, Node]) -> Node:
    # class-body expression e, where each name it reads in the class scope that names one of the
    # body's constants bound before it (consts) is that constant, as CPython reads it from the
    # class namespace; a lambda's body and a comprehension past its first iterable read no class
    # names (their names stay, an error where the default is compiled: no_class_names)
    if e.kind == "name" and "$" not in e.s and e.s in consts:
        c = clone(consts[e.s])
        c.line = e.line
        return c
    if e.kind == "lambda":
        return e
    if e.kind == "listcomp" or e.kind == "asynccomp":
        put_kid(e, 2, class_consts(e.kids[2], consts))
        return e
    for i in range(len(e.kids)):
        put_kid(e, i, class_consts(e.kids[i], consts))
    return e


def gen_typing_forms(self, m: Mod, body: list[Node], cls: bool, attrs: bool = False, top: bool = False, cname: str = "") -> list[Node]:
    # what typing decides before any code runs, in the statements of body (a class body if cls,
    # the module's if top) and in those they hold: a def decorated with @overload is a stub that
    # the def after it replaces, so it is dropped (unless no def of its name follows in its
    # block, past other defs, or a default is more than a constant); x: Final = v is x = v
    # outside class bodies, and in one a field typed by the constant v, or else, where attrs (the
    # body of a module-level class without decorators or a NamedTuple base, which CPython
    # creates without reading its annotations), the class attribute x = v, its s "Final" (the
    # class has __annotations__: refl_annotated); x: Final[T] is x: T, x: ClassVar[T] = v is
    # x: T = v where attrs (a dataclass's is no field), and x: Final alone does nothing. Where
    # attrs, a name that the body binds once, to a constant, is that constant where the class
    # scope reads it further on (class_consts). A class body's chained assignment of a constant
    # or a name is one assignment for each name (split_chains)
    out: list[Node] = []
    defs: dict[str, bool] = {}
    body = split_chains(body) if cls else body
    binds = class_binds(body) if attrs else {}
    consts: dict[str, Node] = {}
    for i in range(len(body)):
        st = body[i]
        if len(consts) > 0 and (st.kind == "assign" or st.kind == "annassign"):
            put_kid(st, -1, class_consts(st.kids[-1], consts) if st.kind == "assign" or len(st.kids) == 3 else st.kids[-1])
        elif len(consts) > 0 and st.kind == "def":
            for p in st.kids[0].kids:
                if p.kind == "param":
                    put_kid(p, 1, class_consts(p.kids[1], consts))  # (a default: evaluated where the def runs)
        elif len(consts) > 0 and st.kind == "augassign" and st.kids[0].kind == "name":
            # (x += w: w reads the class's names as a value does, but x, whose folded value
            # class_fields computes in the statement that binds it, fold_aug)
            other: dict[str, Node] = {}
            for nm in consts:
                if nm != st.kids[0].s:
                    other[nm] = consts[nm]
            put_kid(st, 1, class_consts(st.kids[1], other))
        stub = self.stub(m, st)
        self.line = st.line
        if stub and st.s in defs:
            self.err(f"an @overload stub after the definition of '{short(st.s)}' is not supported (it would replace it)")
        if stub:
            # (one that nothing replaces is what a call finds, which raises NotImplementedError;
            # other defs between them run nothing that could call it)
            j = i + 1
            while j < len(body) and body[j].kind == "def" and (body[j].s != st.s or self.stub(m, body[j])):
                j += 1
            later = False  # (a def of its name past other statements, which could call the stub first)
            for k in body[j:]:
                later = later or (k.kind == "def" and k.s == st.s)
            if (j == len(body) or body[j].kind != "def") and m.name != "" and not later:
                out.append(st)  # (an imported module's, also a method: an error where it is called, see declare_fn)
                continue
            if j == len(body) or body[j].kind != "def":
                self.err(STUB.replace("NAME", short(st.s)))
            for p in st.kids[0].kids:
                if p.kids[1].kind != "ellipsis" and not is_const(p.kids[1]):
                    self.err("a default of an @overload stub that is not a constant (or ...) is not supported (CPython evaluates it where the def runs)")
            continue
        if st.kind == "def":
            defs[st.s] = True
        a = st.kids[1] if st.kind == "annassign" else st
        if a.kind == "index" and self.typing_ref(a.kids[0]) == "Final":
            put_kid(st, 1, a.kids[1])
        elif a.kind == "index" and attrs and len(st.kids) == 3 and st.kids[0].kind == "name" and a.kids[1].kind != "tuple" and self.typing_ref(a.kids[0]) == "ClassVar":
            put_kid(st, 1, a.kids[1])  # (x: ClassVar[T] = v: the class attribute x: T = v, as a class-body default is)
        elif a is not st and len(st.kids) == 3 and not cls and self.typing_ref(a) == "Final":
            put_kind(st, "assign")
            put_kids(st, [st.kids[0], st.kids[2]])
        elif a is not st and len(st.kids) == 3 and self.typing_ref(a) == "Final":
            # (a field, typed by its constant)
            v = st.kids[2]
            if v.kind == "int" or v.kind == "float" or v.kind == "str" or v.kind == "bytes":
                put_kid(st, 1, mk("name", v.kind, v.line, []))
            elif v.kind == "True" or v.kind == "False":
                put_kid(st, 1, mk("name", "bool", v.line, []))
            elif attrs and st.kids[0].kind == "name":
                # (a class attribute typed by its value, as x = v is: see class_fields; where its
                # class is not compiled, the program's class loop rejects it as before)
                put_kind(st, "assign")
                put_s(st, "Final")
                put_kids(st, [st.kids[0], v])
            else:
                self.err(FINAL_FIELD)
        elif a is not st and self.typing_ref(a) == "Final":
            put_kind(st, "pass")  # (x: Final alone binds nothing)
            put_kids(st, [])
        v = st.kids[-1] if (st.kind == "assign" and len(st.kids) == 2) or (st.kind == "annassign" and len(st.kids) == 3) else None
        if v is not None and st.kids[0].kind == "name" and binds.get(st.kids[0].s, 0) == 1 and is_const(v) and v.kind != "noann":
            consts[st.kids[0].s] = v
        elif v is not None and cname != "" and st.kids[0].kind == "name" and binds.get(st.kids[0].s, 0) == 1 + aug_run(body, i) and (aug_run(body, i) > 0 or not is_const(v)) and v.kind != "noann" and v.kind != "name" and not st.kids[0].s.startswith("__"):
            # (a value that is no constant, or one that the augmented assignments right after it
            # change, x = v; x += w, which class_fields folds into it: class cname's attribute,
            # which the class statement has bound by then, read through the class, C.x, as CPython
            # reads the namespace's value, where no binding of the class's name, still unbound, is
            # checked: class_ready; not a name, which may be a method's alias)
            cn = mk("name", cname, st.line, [])
            cn.made = True
            consts[st.kids[0].s] = mk("attr", st.kids[0].s, st.line, [cn])
        for k in st.kids:
            if k.kind == "block":
                plain = top and st.kind == "class" and len(st.kids) == 1
                put_kids(k, self.typing_forms(m, k.kids, st.kind == "class", plain, False, st.s if plain else ""))
            elif k.kind == "class":
                # (a subclass's: decorators follow its block, and its bases it)
                plain = top and len(k.kids) == 1 and len([b for b in st.kids[1:] if self.nt_base(b)]) == 0
                put_kids(k.kids[0], self.typing_forms(m, k.kids[0].kids, True, plain, False, st.s if plain else ""))
            elif k.kind == "except":
                put_kids(k.kids[1], self.typing_forms(m, k.kids[1].kids, False))
        out.append(st)
    return out if len(out) < len(body) else body

def gen_stub(self, m: Mod, st: Node) -> bool:
    # is st a def decorated with typing.overload
    r = False
    for d in st.kids[3:] if st.kind == "def" else []:
        root = d.s[: d.s.find(".")] if "." in d.s else d.s
        r = r or (self.imported(m.q + root) or self.imported(root)) + d.s[len(root) :] == "typing.overload"
    return r

def gen_typing_name(self, s: str) -> str:
    # List/Dict/Tuple/Optional/TextIO must come from typing, unless annotations are never
    # evaluated (from __future__ import annotations): the typing name s denotes, "", or "!" and
    # the error
    if self.imported(s).startswith("typing."):
        return self.imported(s)[7:]
    if self.imported(s).startswith("collections.abc."):
        return self.imported(s)[16:]
    if short(s) in TYPING and "__future__.annotations" in self.imports.values():
        return short(s)  # (also a module's name that only an if TYPE_CHECKING: block imports)
    return f"!name '{s}' is not defined (import it from typing)" if s in TYPING else ""

def gen_opt(self, t: str, x: Node) -> str:
    # T | None, Optional[T] (T annotated as x): a class type includes None already; str, int,
    # float, bool, list, dict and tuple become opt[T] (or "!" and why not)
    if t.startswith("!"):
        return t
    if t == "exc":
        return self.ctype("opt", [t])  # (an exception or None: __exit__'s exception)
    r = self.optional(t)
    return r if r != "" else f"!None/Optional is only supported for {OPTTYPES}, not {typestr(t)}"

def gen_optional(self, t: str) -> str:
    # the type of a value that is a t or None, "" if there is none (a dynamic value may be None)
    if t == "dyn":
        return t
    if t == BIG:
        return BIGOPT  # (a box of the promoting int: bigints.py)
    if self.rec_type(t) != t:
        return self.rec_fold(self.optional(self.rec_type(t)))
    if t in self.classes or is_opt(t):
        return t
    if is_union(t):
        # (a union that holds a class's objects may be None, as the class's objects may; a complex
        # number beside scalars or containers is a scalar member, whose union is optional as an
        # int's is, and beside only objects and files a reference member: complex | C)
        return t if nullable_union_members(umembers(t), self.classes) else self.ctype("opt", [t])
    if (t == "str" or t == "bytes" or t == "exc" or t == "exctype" or is_clsval(t) or self.isnum(t) or is_list(t) or is_dict(t) or is_set(t) or is_tuple(t) or is_vtuple(t) or is_callable(t) or is_gen(t)) and "?" not in t:
        return self.ctype("opt", [t])
    return ""

def gen_ann_none(self, n: Node, seen: list[str]) -> bool:
    # does annotation n make None one of its members (C | None, Optional[C], Union[C, None]; in
    # a string or a type alias's value too), which the type of a class C, including None
    # already, does not tell (see optional). seen: the aliases being looked through
    k = n.kind
    if k == "str":
        return self.ann_none(self.parse_expr(n.s), seen)
    if k == "binop" and n.s == "|":
        return self.ann_none(n.kids[0], seen) or self.ann_none(n.kids[1], seen)
    b = n.kids[0] if k == "index" else n
    if b.kind == "name" and b.s in self.taliases and b.s not in seen:
        return self.ann_none(self.alias_value(b.s), seen + [b.s])
    if k == "index" and (b.kind == "name" or b.kind == "attr") and (self.ann_base(b) == "optional" or self.ann_base(b) == "union"):
        return self.ann_base(b) == "optional" or len([x for x in (n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]) if self.ann_none(x, seen)]) > 0
    return k == "None"

def gen_join(self, a: str, b: str) -> str:
    # the type of a value that is an a or a b, where None and optional types meet (T and None
    # make T | None), or "" (a dynamic value and one that boxes: a dynamic value)
    if a == b or self.widens(b, a):
        return a
    if (a == BIG and b == "int") or (b == BIG and a == "int"):
        return BIG  # (a promoting int holds both: bigints.py)
    if (a == "dyn" and self.boxes(b, a)) or (b == "dyn" and self.boxes(a, b)):
        return "dyn"
    if self.widens(a, b):
        return b
    if a in self.classes and b in self.classes:
        c = self.classes[a].base
        while c in self.classes:
            if self.derives(b, c):
                return c
            c = self.classes[c].base
    if is_clsval(a) and is_clsval(b):
        # class objects: of the nearest base class that both classes derive from
        j = self.join(clsof(a), clsof(b)) if clsof(a) in self.classes and clsof(b) in self.classes else ""
        if j in self.classes:
            return "type[" + j + "]"
        # (classes without a common base: any class's, type[object]; a module that opts in to
        # dynamic Any keeps the Any values it makes of them, whose calls run their
        # constructors, unless one is typed so)
        return "type[object]" if clsof(a) == "object" or clsof(b) == "object" or not self.dyn_policy(self.line) else ""
    if (is_clsval(a) or self.refl_builtin_class(a) != "") and (is_clsval(b) or self.refl_builtin_class(b) != ""):
        # (builtin classes named, int and str, or one and an ordinary class's class object: any
        # class's. A module that opts in to dynamic Any keeps the Any values it makes of them
        # unless a class object is typed so)
        return "type[object]" if a == "type[object]" or b == "type[object]" or not self.dyn_policy(self.line) else ""
    if a == "None" or b == "None":
        return self.optional(b if a == "None" else a)
    if is_opt(a) or is_opt(b):
        j = self.join(unopt(a), unopt(b))
        return self.optional(j) if j != "" else ""
    if is_tuple(a) and is_tuple(b) and len(targs(a)) == len(targs(b)):
        js = [self.join(targs(a)[i], targs(b)[i]) for i in range(len(targs(a)))]  # (item by item)
        return self.ctype("tuple", js) if "" not in js else ""
    if (is_tuple(a) or is_vtuple(a)) and (is_tuple(b) or is_vtuple(b)):
        # tuples of other lengths (or one of a runtime length): a runtime-length tuple of their
        # items' join, where one can hold them (tuple[()] and tuple[C]: tuple[C, ...])
        xs = targs(a) + targs(b)
        j = xs[0] if len(xs) > 0 else ""
        for x in xs[1:]:
            j = self.join(j, x) if j != "" else ""
        return self.ctype("vtuple", [j]) if j != "" and "?" not in j and unopt(j) != BIG and self.vtuple_holds(j) else ""
    return ""

def gen_class_join(self, a: str, b: str, want: str) -> str:
    # the nearest common base of classes a and b where a value is an object of either (an
    # if-else's arms, or's operands, a display's items), or "" where that is not new: unless
    # a and b are classes of the program in one hierarchy and an a cannot already hold a b (b
    # derives from a: a value of a's type holds both), and want, what the value is expected to
    # be, is none or a class (or one or None) that the base is or derives from. Exception
    # classes keep their own rules
    if a == b or a not in self.classes or b not in self.classes or self.derives(b, a):
        return ""
    if self.classes[a].exc != "" or self.classes[b].exc != "":
        return ""
    j = self.join(a, b)
    if j not in self.classes:
        return ""
    w = unopt(want)
    if want != "" and not (w in self.classes and self.derives(j, w)):
        return ""
    return j

def gen_wider(self, a: str, b: str) -> str:
    # the type of values of types a and b as they are, where they differ only in what may be
    # None (list[str] and list[str | None]: list[str | None]), for comparisons and for new
    # containers made of both; "" if there is none (an int is no int | None as it is: that is a box)
    if self.rec_type(a) == self.rec_type(b):
        return b
    if a in self.classes and b in self.classes:
        return self.join(a, b)
    if is_clsval(a) and is_clsval(b):
        return self.join(a, b)
    if self.isnum(a) or self.isnum(b):
        return ""
    if "?" in a or "?" in b:
        return ""
    if a == "None" or b == "None":
        return self.optional(b if a == "None" else a)
    if is_opt(a) or is_opt(b):
        w = self.wider(unopt(a), unopt(b))
        return self.optional(w) if w != "" else ""
    if is_list(a) and is_list(b):
        w = self.wider(elem(a), elem(b))
        return self.ctype("list", [w]) if w != "" else ""
    if is_dict(a) and is_dict(b):
        k = self.wider(targs(a)[0], targs(b)[0])  # (tuple keys whose items may be None)
        w = self.wider(targs(a)[1], targs(b)[1])
        return self.ctype("dict", [k, w]) if k != "" and w != "" else ""
    if is_set(a) and is_set(b) and (is_fset(a) == is_fset(b) or is_aset(a) or is_aset(b)):
        w = self.wider(selem(a), selem(b))  # (tuple elements whose items may be None)
        return self.ctype("aset" if is_aset(a) or is_aset(b) else "frozenset" if is_fset(a) else "set", [w]) if w != "" else ""
    if not is_tuple(a) or not is_tuple(b) or len(targs(a)) != len(targs(b)):
        return ""
    bs = targs(b)
    ws: list[str] = []
    for x in targs(a):
        w = self.wider(x, bs[len(ws)])
        if w == "":
            return ""
        ws.append(w)
    return self.ctype("tuple", ws)

def gen_widens_items(self, a: str, b: str) -> bool:
    # can the items of list type a be copied as they are into a list of type b (list.extend(),
    # +=, a slice assignment): wider(a, b) is b, and each item is a value of b's item type, so a
    # list[str] goes into a list[str | None], but a list[list[str]] not into a list[list[str |
    # None]], whose items, shared with it, None could then be appended to
    return self.wider(a, b) == b and self.widens(elem(a), elem(b))

def gen_boxwider(self, a: str, b: str) -> str:
    # wider(a, b) for tuple types whose items differ also where one is an int, float or bool and
    # the other an int | None, float | None or bool | None: the tuple of the latter, which the
    # tuple that is not optional itself can become (coerce boxes its items); "" if there is none
    if is_opt(a) and is_opt(b):
        return ""
    if is_opt(a) or is_opt(b):
        w = self.boxwider(unopt(a), unopt(b))
        return self.optional(w) if w != "" and unopt(a if is_opt(a) else b) == w else ""
    if not is_tuple(a) or not is_tuple(b) or len(targs(a)) != len(targs(b)):
        return ""
    bs = targs(b)
    ws: list[str] = []
    for x in targs(a):
        y = bs[len(ws)]
        w = self.wider(x, y)
        if w == "" and (is_sopt(y) and x == unopt(y) or y == "None" and self.isnum(x)):
            w = self.optional(x)
        elif w == "" and (is_sopt(x) and y == unopt(x) or x == "None" and self.isnum(y)):
            w = self.optional(y)
        elif w == "" and ((x == BIG and y == "int") or (y == BIG and x == "int")):
            w = BIG  # (a promoting int holds both: bigints.py)
        elif w == "":
            w = self.boxwider(x, y)
        if w == "":
            return ""
        ws.append(w)
    return self.ctype("tuple", ws)

def gen_boxto(self, v: Val, t: str) -> Val:
    # v as a value of tuple type t = boxwider(v.t, ...), boxing its items where it needs to
    if v.t == t:
        return v
    if is_opt(t) and not is_opt(v.t):
        return Val(self.coerce(v, unopt(t)).v, t)
    return self.coerce(v, t)

def gen_widens(self, a: str, b: str) -> bool:
    # is a value of type a, as it is, a value of type b: None or T as T | None (or as an object
    # type), an object of an exception class as one of a base class (whose layout its own
    # extends), and a tuple item by item (tuples cannot change, so their items can widen)
    a = self.rec_type(a)
    b = self.rec_type(b)
    if a == b:
        return True
    if is_opt(b):
        # (an int | None is a box, also one of a promoting int where the value fits: bigints.py)
        return a == "None" or (not is_sopt(b) and self.widens(unopt(a), unopt(b))) or (b == BIGOPT and a == "opt[int]")
    if is_gen(a) and is_gen(b) and gsend(b) == "None" and gelem(a) == gelem(b):
        return True  # (a generator that takes S from send() as one that next() alone resumes)
    if is_aset(b):
        return is_set(a) and selem(a) == selem(b)  # (a set or a frozenset as an AbstractSet of its elements: the same object)
    if b in self.classes:
        return a == "None" or (a in self.classes and self.derives(a, b))
    if is_clsval(b):
        # (the class object of a class is one of its base classes' too)
        return is_clsval(a) and (clsof(b) == "object" or self.derives(clsof(a), clsof(b)))
    if is_union(b):
        # (its box: the tags are the program's, the same in every union)
        if a == "None":
            return self.optional(b) == b
        return is_union(a) and len([m for m in umembers(a) if m not in umembers(b)]) == 0
    if is_vtuple(a) and is_vtuple(b):
        # Tuples are immutable: widening str to str | None changes no slot's
        # representation. Numeric optional elements require actual boxes instead.
        return self.widens(targs(a)[0], targs(b)[0])
    if not is_tuple(a) or not is_tuple(b) or len(targs(a)) != len(targs(b)):
        return False
    bs = targs(b)
    i = 0
    for x in targs(a):
        if not self.widens(x, bs[i]):
            return False
        i += 1
    return True

def gen_seq_default(self, p: Node, d: Node) -> bool:
    # is p of function d a parameter annotated Sequence[T] whose default is the empty tuple, which
    # d's body only reads the items of (only_reads_items): its default is then an empty list, the
    # list[T] that Sequence[T] compiles to, which no code of d can tell from () or keep
    a = self.parse_expr(p.kids[0].s) if p.kids[0].kind == "str" else p.kids[0]
    if p.kind != "param" or p.kids[1].kind != "tuple" or len(p.kids[1].kids) > 0 or a.kind != "index" or self.typing_ref(a.kids[0]) != "Sequence":
        return False
    params = [q.s for q in d.kids[0].kids]
    fns = [x for x in READS_ONLY_FNS if not self.bound(x) and x not in params and called_only(d.kids[2], x)]
    return only_reads_items(d.kids[2], p.s, fns)

def gen_seq_ann(self, a: Node) -> bool:
    # is annotation a Sequence[T], or that | None (Optional[Sequence[T]]), in a string too: the
    # list[T] it compiles to (ann_base) is then what a call's list is, and a tuple of T's is the
    # other Sequence[T] that a call may give (builtin_bases.py's seq_parameter)
    if a.kind == "str":
        return self.seq_ann(self.parse_expr(a.s))
    if a.kind == "binop" and a.s == "|":
        ms = [m for m in self.union_members(a, []) if m.kind != "None"]
        return len(ms) == 1 and self.seq_ann(ms[0])
    if a.kind != "index" or (a.kids[0].kind != "name" and a.kids[0].kind != "attr"):
        return False
    if self.typing_ref(a.kids[0]) == "Optional":
        return self.seq_ann(a.kids[1])
    return self.typing_ref(a.kids[0]) == "Sequence"

def gen_declare_fn(self, d: Node, cls: str, inherited: bool = False) -> FnInfo:
    # a function or method. A module-level function with a parameter that has no annotation
    # is a template: a call compiles it, once per list of argument types, for those types
    # (see instance), and what cannot be compiled in it is an error only then
    self.line = d.line
    # (may it be a template, its unannotated parameters typed by each call: also a dict
    # subclass's __missing__, which a d[key] that misses calls, builtin_bases.py)
    tok = template_ok(d.s) or (d.s == "__missing__" and self.bkind(cls) == "dict")
    # a generic class's methods: an annotation that mentions its type variables is left out
    # where they are not bound, in the class itself (whose objects are its specializations'),
    # and in its __init__'s parameters, which each call's arguments type (they bind them, see
    # bind); the def, which its specializations share, keeps it
    tvs = self.class_tvars(cls)
    held: list[Node] = []  # (the nodes whose annotations are left out, and those annotations)
    anns: list[Node] = []
    for x in d.kids[0].kids + [d] if len(tvs) > 0 and (cls in self.tparams or d.s == "__init__") else []:
        a = x.kids[1] if x.kind == "def" else x.kids[0]
        if (x.kind != "def" or cls in self.tparams) and self.typevar_in([a], []) != "" and self.typevar_in([a], tvs) == "":
            held.append(x)
            anns.append(a)
            if x.kind == "def":
                put_kid(x, 1, mk("noann", "", d.line, []))
            else:
                put_kid(x, 0, mk("noann", "", d.line, []))
    f = FnInfo(d.s, f"@f.{d.s}" if cls == "" else f"@m.{cls}.{d.s}", d, cls)
    body = d.kids[2].kids
    if self.rtmode and cls == "" and len(body) == 1 and body[0].kind == "expr" and body[0].kids[0].kind == "ellipsis":
        # def name(...) -> T: ... is runtime.c's function of that name
        if not d.s.startswith("pys_"):
            self.err(f"'{d.s}' declares a C function: in runtime.py that is one of runtime.c's, named pys_*")
        f.ll = "@" + d.s
        f.extern = True
    elif self.rtmode and cls == "" and d.s.startswith("pys_"):
        f.ll = "@" + d.s
        f.export = True
        self.rtdefs[d.s] = f
    for x in d.kids[3:] if cls == "" and not self.rtmode else []:
        if self.imported(x.s) == "ffi.extern":
            ls = self.extern_args(x, len(d.kids) != 4)
            if len(body) != 1 or body[0].kind != "expr" or body[0].kids[0].kind != "ellipsis":
                self.err(f"{short(d.s)}() is a C function (@extern): its body must be ...")
            f.extern = True
            f.lib = ls[0]
            f.csym = "@" + (ls[1] if ls[1] != "" else short(d.s))  # (the twin's symbol or f.__name__)
        elif self.imported(x.s) == "ffi.export":
            if len(x.kids) > 0 or len(d.kids) != 4:
                self.err("@export takes no arguments, and is a function's only decorator")
            f.pyexport = True
    ps = d.kids[0].kids
    deco = ""
    stub = False  # (an imported module's that no def follows: see typing_forms)
    for x in d.kids[3:]:
        if x.s != "async" and deco == "":
            deco = x.s
        stub = stub or self.imported(x.s) == "typing.overload"
    decos = d.kids[4:] if is_async(d) else d.kids[3:]  # (its decorators: an async def's follow the async keyword's node)
    if cls != "" and len(decos) == 1 and len(decos[0].kids) == 0 and (deco == "staticmethod" or deco == "classmethod"):
        f.deco = deco  # (a method that takes no self, or its class as cls)
    f.prop = cls != "" and len(d.kids) == 4 and len(d.kids[3].kids) == 0 and deco == "property" and not is_async(d)
    if f.prop:
        for st in self.classes[cls].node.kids[0].kids:
            if st is d:
                break
            if st.s == "property" or ((st.kind == "assign" or st.kind == "annassign") and st.kids[0].kind == "name" and st.kids[0].s == "property"):
                self.err("unsupported decorator @property: the name is shadowed in the class body")
    acc = deco[deco.rfind(".") + 1 :] if cls != "" and len(d.kids) == 4 and len(d.kids[3].kids) == 0 and "." in deco else ""
    if acc == "setter" or acc == "deleter":
        # @x.setter, @Base.x.setter: the property's other method (the class checks the name, see accessor)
        f.acc = acc
        f.accof = deco[: deco.rfind(".")]
        f.name = d.s + "." + acc
        f.ll = f"@m.{cls}.{f.name}"
    deco = short(deco)
    own = 0
    for x in d.kids[3:] if self.rtmode and cls == "" else []:
        # runtime mode's own decorators. @_rt.unchecked: the function's + - * are unchecked, as
        # runtime.c's signed arithmetic on sizes and indexes is (an overflow is undefined), and
        # its << and >> shift by their count modulo 64. @_rt.cold: a slow path, which stays out of line.
        # @_rt.noinline: a call of its own that is not cold, and @_rt.inline: a copy in each caller
        if len(x.kids) == 0 and self.imported(x.s) == "_rt.unchecked":
            f.unchecked = True
            own += 1
        elif len(x.kids) == 0 and self.imported(x.s) == "_rt.cold":
            f.cold = True
            own += 1
        elif len(x.kids) == 0 and (self.imported(x.s) == "_rt.noinline" or self.imported(x.s) == "_rt.inline"):
            f.inlining = self.imported(x.s)[4:]
            own += 1
    if own > 0 and own == len(d.kids) - 3:
        deco = ""
    if deco != "" and f.deco == "" and not f.prop and f.acc == "" and not self.lib and not f.extern and not f.pyexport:
        # (CPython applies a decorator when the def runs, called or not: see decorators())
        if deco in TYPING and self.imported(deco) == "" and not self.bound(deco):
            self.err(f"name '{deco}' is not defined (import it from typing)")
        self.err(f"unsupported decorator @{deco}")
    if cls != "" and len(ps) == 0 and f.deco != "staticmethod":
        self.err(f"method '{d.s}' of class '{cls}' must take {'cls' if f.deco != '' else 'self'} as its first parameter")
    if cls in self.tparams and f.deco == "" and not f.prop and f.acc == "":
        for i in range(len(held)):
            # def query(self, xs) -> T, of generic class cls's own T: tv_self
            r = self.parse_expr(anns[i].s) if anns[i].kind == "str" else anns[i]
            if held[i] is d and r.kind == "name" and r.s in self.tparams[cls]:
                f.tvself = cls
                f.tvselfpos = self.tparams[cls].index(r.s)
    tv = self.typevar_in([p.kids[0] for p in ps] + [d.kids[1]], tvs)
    if tv != "" and (cls == "" or tok):
        # def f(x: T) with T = TypeVar("T"): what mentions a TypeVar is left unannotated, as in
        # def f[T](x: T) (a template); also *args: *Ts
        self.tv_plan(f, ps, d.kids[1], tvs)
        skip = 1 if f.deco == "classmethod" and len(ps) > 0 and ps[0].kind == "param" else 0
        f.tvparams = [clone(p) for p in ps[skip:]]
        f.tvresult = clone(d.kids[1])
        for p in f.tvparams:
            if p.kids[0].kind == "noann" and len(p.kids[0].kids) > 0:
                p.kids[0] = p.kids[0].kids[0]
        if f.tvresult.kind == "noann" and len(f.tvresult.kids) > 0:
            f.tvresult = f.tvresult.kids[0]
        name = tv
        while name != "":
            f.tvnames.append(name)
            name = self.typevar_in([p.kids[0] for p in ps] + [d.kids[1]], tvs + f.tvnames)
        for p in ps:
            if self.typevar_in([p.kids[0]], tvs) != "":
                put_kid(p, 0, mk("noann", "", d.line, []))
        if self.typevar_in([d.kids[1]], tvs) != "":
            put_kid(d, 1, mk("noann", "", d.line, []))
    init = d.s == "__init__" and (self.tmpl_of(cls) != "" or (cls in self.classes and self.classes[cls].init_only))
    # (an interface's method takes it as object storage, the one type that its table's entries
    # take for every implementation: interfaces.py's iface_adapter. Not in a static module, which
    # rejects object storage: a call through the interface reports that it has no fixed type)
    stored = self.is_iface(cls) and not static_file(d.line // LINES)
    for i in range(len(ps)):
        # x: object, as in __eq__(self, other: object): a template's parameter, which each call
        # types (any argument: isinstance() narrows it), where a template may be
        if ps[i].kind == "param" and ps[i].kids[0].kind == "name" and ps[i].kids[0].s == "object" and not (cls != "" and i == 0 and f.deco != "staticmethod") and (cls == "" or tok or init) and not stored:
            put_kid(ps[i], 0, mk("noann", "", d.line, []))
    if (cls == "" or tok or init) and not f.prop and f.acc == "" and not f.extern and not f.export and not f.pyexport and not self.dyn_policy(d.line):
        # typing.Any, also in list[Any] or Mapping[str, Any]: what it annotates is left to each
        # call, as a TypeVar's is. A parameter takes its argument's type (*args and **kwargs
        # those of each call's), the return what the function returns; no value is boxed, so
        # fields that would hold arbitrary types still need a dynamic representation
        for i in range(len(ps)):
            if not (cls != "" and i == 0 and f.deco != "staticmethod") and self.any_in([ps[i].kids[0]]):
                put_kid(ps[i], 0, mk("noann", "", d.line, []))
                f.anys.append(ps[i].s)
        if not init and self.any_in([d.kids[1]]):
            a = self.parse_expr(d.kids[1].s) if d.kids[1].kind == "str" else d.kids[1]
            # A generator has three independent channels. gen_declare infers only those
            # annotated Any, retaining the concrete send and return types of the others.
            genann = has_kind(d.kids[2], "yield") and a.kind == "index" and self.typing_ref(a.kids[0]) in ["Generator", "Iterator", "Iterable"]
            if not genann:
                put_kid(d, 1, mk("noann", "", d.line, []))
                f.anys.append("")
    elif (cls == "" or tok or init) and not f.prop and f.acc == "" and not f.extern and not f.export and not f.pyexport:
        # in a module that compiles Any as dyn: an annotation that mentions Any where no Any value
        # can stand (Callable[..., Any], whose parameters no Callable type names) requests
        # inference, as in a module that does not opt in, and so do __exit__'s and __aexit__'s,
        # which a with statement gives an exception class and an exception, which no Any value
        # holds yet
        # (#775): the comment rejects no program that compiles without it (#782)
        for i in range(len(ps)):
            pa = ps[i].kids[0]
            if not (cls != "" and i == 0 and f.deco != "staticmethod") and self.any_in([pa]) and (d.s == "__exit__" or d.s == "__aexit__" or self.ann(pa).startswith("!")):
                put_kid(ps[i], 0, mk("noann", "", d.line, []))
                f.anys.append(ps[i].s)
        if not init and self.any_in([d.kids[1]]):
            # (a generator's -> Any too, but Generator[...] and Iterator[...], whose Any items are
            # Any values: no generator object is an Any value yet, #773)
            ra = self.parse_expr(d.kids[1].s) if d.kids[1].kind == "str" else d.kids[1]
            gen = has_kind(d.kids[2], "yield")
            genann = gen and ra.kind == "index" and self.typing_ref(ra.kids[0]) in ["Generator", "Iterator", "Iterable"]
            if (gen and not genann) or (not gen and self.ann(d.kids[1]).startswith("!")):
                put_kid(d, 1, mk("noann", "", d.line, []))
                f.anys.append("")
    if cls != "" and (d.s == "__iter__" or d.s == "__next__") and not has_kind(d.kids[2], "yield") and self.any_in([d.kids[1]]) and (not self.dyn_policy(d.line) or d.s == "__iter__"):
        # These protocols already infer an omitted return from their body. An Any return
        # (also Iterator[Any]) uses that path, without making their parameters templates.
        # Generator annotations retain their separate yield, send and return channels. (So does
        # __iter__'s in a module that compiles Any as dyn: iter() takes no Any value yet, #773)
        put_kid(d, 1, mk("noann", "", d.line, []))
        f.anys.append("")
    tvbad = f"method '{d.s}' of class '{short(cls)}' mentions TypeVar '{short(tv)}', which is not supported: {d.s}() is not a template (another method whose parameters mention a TypeVar is, compiled for each call's argument types)"
    if tv != "" and cls != "" and not tok and not self.lib:
        self.err(tvbad)
    receiver = cls in self.classes and self.classes[cls].tag != 0 and f.deco == ""
    if receiver:
        # A base's inherited body must see the concrete receiver: it can call a method
        # provided by a derived class, while f.cls still anchors lexical super().
        f.generic = True
    for i in range(len(ps)):
        # a method's are too, as M2 makes them (but its self or cls; see template_ok), and a
        # class template's __init__; an annotation that names a class template types nothing
        own = cls != "" and i == 0 and f.deco != "staticmethod"
        if (cls == "" or ((tok or init) and not own)) and ((ps[i].kind == "param" and (ps[i].kids[0].kind == "noann" or self.tmpl_ann(ps[i].kids[0]) or self.sentinel_param(ps[i]))) or ps[i].kind == "starparam" or ps[i].kind == "dstarparam"):
            f.generic = True
    if (cls == "" or tok) and d.kids[1].kind != "noann" and self.tmpl_ann(d.kids[1]) and not (cls in self.classes and self.classes[cls].origin != ""):
        f.generic = True  # (-> Box: what it returns is one of the class's specializations)
    if cls in self.classes and self.classes[cls].origin != "" and (tok or init):
        f.generic = True  # (a specialization's methods: compiled where they are called, see specialize)
    gbad = self.gen_declare(f, d) if has_kind(d.kids[2], "yield") and not self.rtmode else ""
    if is_async(d) and gbad == "" and not f.gen and not self.rtmode:
        gbad = self.coro_declare(f, d)  # (a coroutine function: coroutines.py)
    elif is_async(d) and self.rtmode:
        gbad = "async functions are not supported in runtime.py"
    # an __iter__ annotated -> Iterator[T] (or Iterable[T]) that returns something other than
    # iter(x), its own object or another iterator object: its return is inferred, as an
    # unannotated one's is (an iterator class's __next__ gives the items)
    selfiter = cls != "" and d.s == "__iter__" and d.kids[1].kind != "noann" and self.iter_item(d.kids[1]) is not None and other_return(d.kids[2]) and not f.gen
    protocol = cls != "" and (d.s == "__iter__" or d.s == "__next__" or (d.s == "__aiter__" and not is_async(d))) and d.kids[1].kind == "noann" and d not in held
    if not f.gen and ((d.kids[1].kind == "noann" and (cls == "" or tok)) or selfiter or protocol) and not f.extern and not f.export and not f.pyexport and has_value_return(d.kids[2]):
        # The declared parameter types still coerce every call. Reuse return
        # inference even when all parameter types are already concrete.
        # Initializers and other implicit special methods keep their contracts.
        f.void_default = not f.generic
        f.generic = True
    marks = d.kids[0].s.split(",")
    bad = ""
    f.npos = -1
    for i in range(len(ps)):
        p = ps[i]
        if i == int(marks[1]):
            f.npos = len(f.params)
        if i == int(marks[0]):
            f.posonly = len(f.params)
        if i == 0 and f.deco == "classmethod" and p.kind == "param":
            continue  # cls: the class, which is not passed (see rename)
        if (p.kind == "starparam" or p.kind == "dstarparam") and f.generic:
            # *args: each call passes the extra positional arguments as a tuple of their types;
            # **kwargs: its extra keyword arguments as a record of their names and types
            # (kw[...]), which the instance for it is compiled with. An imported module's
            # annotation that fails is an error where a call needs the function; one that names
            # a class template types nothing, as for any other parameter (see tmpl_ann)
            typed = p.kids[0].kind != "noann" and not self.tmpl_ann(p.kids[0])
            tup = self.unpack_ann(p.kids[0]) if typed and p.kids[0].kind == "starred" else ""  # (*args: *Ts: args is that tuple)
            why = (tup[1:] if tup.startswith("!") else self.ann_problem(p.kids[0], False) if tup == "" else "") if self.lib and typed else ""
            if why != "":
                bad = f"{d.s}() is not supported: parameter '{'*' if p.kind == 'starparam' else '**'}{p.s}': {why}"
            if tup.startswith("!") and not self.lib:
                self.err(tup[1:])
            elem = self.vtype(p.kids[0]) if typed and why == "" and tup == "" else ""
            if p.kind == "starparam":
                f.vararg = len(f.params)
                f.varelem = elem
                f.vartup = tup if why == "" else ""
            else:
                f.kwarg = len(f.params)
                f.kwelem = elem
            f.params.append(p.s)
            f.defaults.append(mk("noann", "", p.line, []))
            f.dglob.append("")
            f.dtypes.append("")
            f.ptypes.append("")
            continue
        if p.kind != "param":
            bad = "**kwargs is not supported" if p.kind == "dstarparam" else "*args, **kwargs are not supported"
            continue
        f.params.append(p.s)
        if self.seq_default(p, d):
            put_kid(p, 1, mk("list", "", p.kids[1].line, []))  # (see seq_default)
        f.defaults.append(p.kids[1])
        f.dglob.append("")
        f.dtypes.append("")
        if i == 0 and takes_self(f):
            f.ptypes.append("" if receiver else cls)
        elif p.kids[0].kind == "noann":
            joined = self.exc_join_key(cls, d, p.s) if not f.generic and p not in held else ""
            if joined != "":
                # (an exception class's __init__, which its constructions type: exc_join_call)
                f.joins[len(f.ptypes)] = joined
                if not self.hint_has(joined):
                    f.joinwhy[len(f.ptypes)] = f"{self.line}|parameter '{p.s}' of '{d.s}' needs a type annotation"
                f.ptypes.append(self.hint(joined) if self.hint_has(joined) else "")
                continue
            if not f.generic and p not in held:
                # A generic class's TypeVar annotation is restored on its specializations.
                self.err(f"parameter '{p.s}' of '{d.s}' needs a type annotation")
            f.ptypes.append("")
        elif f.generic and self.tmpl_ann(p.kids[0]) and not (cls in self.classes and self.classes[cls].origin != "" and not init and not tok):
            f.ptypes.append("")  # (it names a class template: any of its specializations, see tmpl_ann)
            if self.callable_pat(p.kids[0]) != "":
                f.pats[len(f.params) - 1] = p.kids[0]
        elif self.sentinel_param(p) and f.generic and (cls == "" or tok or init):
            # p: T = S of a module's sentinel S = object(), as mypy's Bogus[...] = _dummy: a template
            # parameter that is a T (call_fn coerces a given argument to it) or S itself, where a
            # call leaves it out; p is S decides each specialization's branch (static)
            f.ptypes.append("")
            f.sentinels[p.s] = p.kids[1].s
            f.sentann[p.s] = self.vtype(p.kids[0])
        elif self.lib and self.ann_problem(p.kids[0], False) != "":
            bad = f"{cls + '.' if cls != '' else ''}{d.s}() is not supported: parameter '{p.s}': {self.ann_problem(p.kids[0], False)}"
            f.ptypes.append("")  # (any type: the def statement evaluates its default, see hoist)
        else:
            f.ptypes.append(self.vtype(p.kids[0]))
            if is_list(unopt(f.ptypes[-1])) and self.seq_ann(p.kids[0]):
                f.seqs.append(p.s)  # (see seq_parameter)
    if int(marks[0]) == len(ps) and len(ps) > 0:
        f.posonly = len(f.params)  # def f(a, b, /)
    if (f.export or f.extern) and f.generic:
        self.err(f"runtime function {d.s}() needs an annotation on every parameter, and no *args" if self.rtmode else f"C function {short(d.s)}() (@extern) needs an annotation on every parameter, and no *args")
    for x in f.defaults if self.rtmode else []:
        if not is_const(x):
            # a computed default is stored by module code, which runtime mode never runs
            self.line = x.line
            self.err(f"in runtime.py, a parameter's default value must be a literal (in {d.s}())")
    if f.npos < 0:
        f.npos = len(f.params) if f.kwarg < 0 else f.kwarg
    if f.vararg >= 0:
        f.npos = f.vararg
    if len(decos) > 0 and f.deco == "" and not f.prop and f.acc == "" and not f.extern and not f.pyexport and not (deco == "" and (f.unchecked or f.cold or f.inlining != "")):
        bad = f"unsupported decorator @{deco}"
        bad = STUB.replace("NAME", short(d.s)) if stub else bad
    if f.deco != "" and d.s.startswith("__") and d.s.endswith("__"):
        bad = f"@{f.deco} on the special method {d.s} is not supported"
    if f.prop:
        if len(ps) != 1 or ps[0].kind != "param":
            bad = f"property {d.s} must take only self"
        elif d.s.startswith("__") and d.s.endswith("__"):
            bad = f"@property on the special method {d.s} is not supported"
        elif d.kids[1].kind == "noann" and d not in held:
            if not f.gen:
                # Getters infer through the same function instances as
                # ordinary methods. They had no accepted implicit None ABI to
                # preserve, so a recursive return must be genuinely inferred.
                f.void_default = False
            else:
                bad = f"property {d.s} needs a return annotation"
    if f.acc != "" and (len(ps) != (2 if f.acc == "setter" else 1) or len([p for p in ps if p.kind != "param"]) > 0 or f.npos < len(ps)):
        bad = f"property {f.acc} {d.s} must take only self" + (" and the value, by position" if f.acc == "setter" else "")
    if not inherited and f.deco == "classmethod" and bad == "" and ps[0].kind == "param":
        # its cls parameter names the class in its body: cls(...) makes one, cls.x reads a
        # class attribute, cls.m(...) calls a static or class method
        asg: dict[str, bool] = {}
        local_names(d.kids[2].kids, asg)
        if ps[0].s in asg:
            bad = f"class method {d.s}() assigns its parameter '{ps[0].s}', which names the class: not supported"
        f.clsuse = mentions(d.kids[2], [ps[0].s])
        if f.clsuse:
            f.orig = clone(d)
        rename(d.kids[2], ps[0].s, cls)
    if bad == "" and gbad != "":
        bad = gbad  # (a generator function whose yield or annotation Pystachy does not support)
    elif bad == "" and self.rtmode and has_kind(d.kids[2], "yield"):
        bad = "generator functions are not supported in runtime.py"
    tret = d.kids[1].kind != "noann" and f.generic and self.tmpl_ann(d.kids[1]) and not (cls in self.classes and self.classes[cls].origin != "" and not tok) and not f.gen
    if bad == "" and self.lib and d.kids[1].kind != "noann" and not tret and not f.gen:
        it = self.iter_item(d.kids[1]) if cls != "" and (d.s == "__iter__" or d.s == "__reversed__") else None  # (see iter_ann)
        why = self.ann_problem(d.kids[1], True) if it is None else self.ann_problem(it, False)
        if why != "":
            bad = f"{cls + '.' if cls != '' else ''}{d.s}() is not supported: return annotation: {why}"
    if tv != "" and cls != "" and not tok:
        bad = tvbad  # (an imported module's: an error only where it is used)
    if bad != "" and not f.generic and not self.lib:
        self.err(bad)
    f.bad = bad
    if bad != "" and self.lib:
        f.ret = "None"
    elif f.gen:
        pass  # (gen_declare: gen[Y] from its annotation, or decided by its first yield)
    elif selfiter:
        f.ret = ""  # (its iterator object's class, decided by its first return)
    elif d.kids[1].kind != "noann" and cls != "" and (d.s == "__iter__" or d.s == "__reversed__") and self.iter_ann(d.kids[1]) != "":
        f.ret = self.iter_ann(d.kids[1])
        f.iters = True
    elif tret:
        f.ret = ""  # (-> Box: decided by its first return, as an unannotated one is)
    elif d.kids[1].kind != "noann":
        f.ret = self.typeof(d.kids[1])
        if f.ret in ANNTYPES:
            f.ret = self.hint(f"return:{d.line}", f.ret)  # (it returned an int or a member too: a join's type, see ann_returns)
    elif cls != "" and (d.s == "__len__" or d.s == "__hash__") and has_value_return(d.kids[2]):
        # bool is also a legal length or hash; infer it so an explicit obj.__len__()
        # keeps returning bool while len(obj) converts it to int (and so hash()).
        f.generic = True
        f.ret = ""
    elif cls != "" and d.s in ["__str__", "__repr__", "__bool__"] and has_value_return(d.kids[2]):
        # These implicit operations have a fixed result contract even without an
        # annotation; checking the body still rejects a wrong value.
        f.ret = SPECIAL[d.s][SPECIAL[d.s].find(":") + 1 :]
    elif f.generic and init:
        f.ret = "None"  # (a class template's __init__: what CPython lets it return)
    elif f.generic:
        f.ret = ""
    for i in range(len(held)):
        if held[i].kind == "def":
            put_kid(held[i], 1, anns[i])
        else:
            put_kid(held[i], 0, anns[i])
    return f

def gen_tv_plan(self, f: FnInfo, ps: list[Node], ret: Node, tvs: list[str]) -> None:
    # def accept(self, visitor: Visitor[T]) -> T: a template whose return is its own TypeVar T
    # (f.tvret), and the parameters annotated G[..., T, ...] of a generic class G (f.tvb*),
    # whose argument binds T where its class derives from G[X, ...] (tv_bound)
    r = self.parse_expr(ret.s) if ret.kind == "str" else ret
    if r.kind != "name" or r.s not in self.typevars or r.s in tvs or r.s in self.tvtuples:
        return
    # (each index is f.params', which a class method's cls is not among: declare_fn)
    skip = 1 if f.deco == "classmethod" and len(ps) > 0 and ps[0].kind == "param" else 0
    for i in range(skip, len(ps)):
        a = self.parse_expr(ps[i].kids[0].s) if ps[i].kids[0].kind == "str" else ps[i].kids[0]
        if ps[i].kind != "param" or a.kind != "index" or a.kids[0].kind != "name" or a.kids[0].s not in self.tparams:
            continue
        xs = a.kids[1].kids if a.kids[1].kind == "tuple" else [a.kids[1]]
        for k in range(len(xs)):
            if xs[k].kind == "name" and xs[k].s == r.s:
                f.tvret = r.s
                f.tvbparams.append(i - skip)
                f.tvbclass.append(a.kids[0].s)
                f.tvbpos.append(k)

def gen_tv_bound(self, f: FnInfo, ts: list[str]) -> str:
    # what an instance of template f (tv_plan) returns for arguments of types ts: X, where the
    # class of an argument for a parameter annotated G[..., T, ...] derives from G[..., X, ...]
    # (class V(G[X]): generic_subclass; also through generic bases that pass their type variables
    # on, tv_through), else "" (its returns decide, as for any template)
    for i in range(len(f.tvbparams)):
        j = f.tvbparams[i]
        c = unopt(ts[j]) if j < len(ts) else ""
        while c in self.classes:
            x = self.tv_through(c, f.tvbclass[i], f.tvbpos[i])
            if x != "" and not x.startswith("~"):
                return x
            c = self.classes[c].base
    return ""

def gen_tv_self(self, f: FnInfo, ts: list[str]) -> str:
    # what a method of generic class G that returns G's own type variable (f.tvself: declare_fn)
    # returns for a receiver of type ts[0]: X, where the receiver's class derives from
    # G[..., X, ...] (class V(G[X]), also through generic bases that pass their type variables
    # on: tv_through), else "" (its return statements decide, as for any method without a
    # return annotation)
    c = unopt(ts[0]) if f.tvself != "" and len(ts) > 0 else ""
    while c in self.classes:
        x = self.tv_through(c, f.tvself, f.tvselfpos)
        if x != "" and not x.startswith("~"):
            return x
        c = self.classes[c].base
    return ""

def gen_tv_through(self, c: str, g: str, k: int) -> str:
    # what class c's subscripted generic bases (generic_subclass) bind type variable k of generic
    # class g to, also through theirs: a type, "~T" where they pass c's own type variable T on
    # (class N(Generic[T], G[T])), or "" where they do not bind it
    bases = self.genargs.get(c, {})
    if g in bases:
        return bases[g][k] if k < len(bases[g]) else ""
    for b in bases:
        x = self.tv_through(b, g, k)
        if x.startswith("~"):
            ps = self.tparams.get(b, [])
            return bases[b][ps.index(x[1:])] if x[1:] in ps and ps.index(x[1:]) < len(bases[b]) else ""
        if x != "":
            return x
    return ""

def gen_iter_ann(self, n: Node) -> str:
    # an __iter__'s (or __reversed__'s) return annotation Iterator[T] or Iterable[T] (typing's or collections.abc's):
    # list[T], the list that the iterator it returns steps through (see iter_ret); else ""
    t = self.iter_item(n)
    return self.ctype("list", [self.vtype(t)]) if t is not None else ""

def gen_iter_item(self, n: Node) -> Node | None:
    # T, of an __iter__'s return annotation Iterator[T] or Iterable[T]; else None
    if n.kind == "str":
        n = self.parse_expr(n.s)
    if n.kind != "index" or (self.typing_ref(n.kids[0]) != "Iterator" and self.typing_ref(n.kids[0]) != "Iterable"):
        return None
    return n.kids[1]

def gen_exc_attr(self, ci: ClassInfo, name: str) -> None:
    # a field name of class ci that is an attribute of its builtin exception class (EXCATTRS): an
    # error (for an imported module's class, where the program uses it)
    for b in EXCATTRS:
        if ci.exc != "" and name in EXCATTRS[b].split() and exc_derives(ci.exc, b):
            use = "its exit status" if b == "SystemExit" else "its str() and repr()" if b == "BaseException" else "its str()"
            why = f"a field '{name}' of exception class {short(ci.name)} is not supported: it would be {b}'s own attribute {name}, which decides {use}"
            if ci.mod == "":
                self.err(why)
            ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
    for b in EXCINIT:
        if ci.exc != "" and name in EXCINIT[b].split() and exc_derives(ci.exc, b) and not self.init_after(ci, name) and not self.shadowed(ci, name):
            why = f"a field '{name}' of exception class {short(ci.name)} is not supported here: {b}.__init__() sets its attribute {name} as it runs, after what assigned the field before it (assign self.{name} in __init__, after super().__init__(...))"
            if ci.mod == "":
                self.err(why)
            ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"

def gen_bad_class(self, ci: ClassInfo, why: str) -> None:
    # why class ci cannot be compiled: an error, or for an imported module's class, one only where
    # the program uses it. Its objects cannot be made, so dispatch on a base's class tag leaves it
    # out, and the classes deriving from it too (see declare_fields)
    if ci.mod == "":
        self.err(why)
    ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
    ci.excluded = True
    ci.tag = 0

def gen_shadowed(self, ci: ClassInfo, name: str) -> bool:
    # does class ci or a base of the program give attribute name a default in its class body:
    # then CPython's instances keep it in their __dict__, apart from the slot of the builtin
    # base that its __init__ sets
    c = ci.name
    while c in self.classes:
        for st in self.classes[c].node.kids[0].kids:
            if st.kind == "annassign" and len(st.kids) == 3 and st.kids[0].kind == "name" and st.kids[0].s == name:
                return True
        c = self.classes[c].base
    return False

def gen_init_after(self, ci: ClassInfo, name: str) -> bool:
    # is field name of class ci's objects assigned after its builtin base's __init__ runs, if it
    # runs: the __init__ that runs for them (of ci or the nearest base) does not call its base's,
    # or calls it in a statement of its own after which it assigns self.name (or the base's
    # __init__ does so, for its own objects), and calls it nowhere else
    if "__init__" not in ci.methods:
        return False  # (the builtin __init__ runs as the object is made)
    f = ci.methods["__init__"]
    d = self.classes[f.cls]
    me = f.params[0] if len(f.params) > 0 else ""
    body = f.node.kids[2].kids
    last = -1
    for i in range(len(body)):
        st = body[i]
        c = st.kids[0] if st.kind == "expr" else st
        a = c.kids[0] if c.kind == "call" else c
        if a.kind == "attr" and a.s == "__init__" and ((a.kids[0].kind == "call" and a.kids[0].kids[0].kind == "name" and a.kids[0].kids[0].s == "super")
                                                     or (a.kids[0].kind == "name" and len(c.kids) > 1 and c.kids[1].kind == "name" and c.kids[1].s == me)):
            last = i
        elif calls_init(st):
            return False  # (it may call the base's __init__ in another way)
    if last < 0:
        return True
    if d.base in self.classes and self.init_after(self.classes[d.base], name):
        return True
    for st in body[last + 1 :]:
        if (st.kind == "assign" or st.kind == "annassign") and st.kids[0].kind == "attr" and st.kids[0].s == name and st.kids[0].kids[0].kind == "name" and st.kids[0].kids[0].s == me:
            return True
    return False

def field_ann(self, ci: ClassInfo, name: str, a: Node) -> str:
    # the type that annotation a in class ci's body gives its field name: where that is float and
    # an earlier pass stored an int in the field (or int or str and an enum member), their union
    # (a join's type, as if annotated: see ann_takes)
    t = self.vtype(a)
    if t in ANNTYPES:
        ci.fann[name] = True
    key = self.field_key(ci, name)
    return self.hint(key, t) if t in ANNTYPES or self.hint_has("container-items:" + key) else t

def gen_add_field(self, ci: ClassInfo, name: str, t: str) -> None:
    if name in ci.methods and ci.methods[name].prop:
        self.err(f"field '{name}' of '{short(ci.name)}' conflicts with property '{name}'")
    if name not in ci.ftypes:
        self.exc_attr(ci, name)
    if name in ci.ftypes:
        if ci.ftypes[name] != t:
            self.err(f"field '{name}' redeclared with a different type")
        return
    ci.fpos[name] = len(ci.fields)
    ci.fields.append(name)
    ci.ftypes[name] = t

def gen_declare_fields(self, ci: ClassInfo) -> None:
    # An annotation can request a specialization while signatures are still being
    # declared. Prepare its template once before it copies the class attributes.
    # Completed specializations inherit readiness and skip the shared syntax.
    # A provisional request retains the normal final declaration pass, which
    # supplies class attributes and checks metadata not available when it began.
    if ci.fields_ready or ci.fields_preparing:
        return
    # A self annotation can arrive before later properties or hooks have been
    # registered. Keep that request provisional until every own method is known.
    # Walk in declaration order, stopping before any still-unregistered accessor.
    for d in ci.node.kids[0].kids if ci.origin == "" else []:
        if d.kind == "def":
            key = d.s + self.accessor(ci, d)
            if key not in ci.methods or ci.methods[key].node is not d:
                return
    line, cls = self.line, self.selfcls
    self.selfcls = ci.name
    ci.fields_preparing = True
    try:
        self.class_fields(ci)
        ci.fields_ready = True
    finally:
        ci.fields_preparing = False
        self.line, self.selfcls = line, cls


def gen_class_fields(self, ci: ClassInfo) -> None:
    # (a class template under an ordinary class derives from no class, program.py's template_under:
    # its fields, class attributes too, begin as its base's do, as its specializations' do)
    cbase = ci.base if ci.base != "" else self.tbases.get(ci.name, "")
    noann = mk("noann", "", ci.node.line, [])
    last = ""
    if cbase in self.classes and self.classes[cbase].excluded:
        why = self.classes[cbase].bad
        self.bad_class(ci, f"its base {shown(cbase)} is not supported: {why[why.find(': ') + 2 :]}")
    # Slot names constrain layout; the declaration remains a class attribute. A
    # subclass without its own __slots__, or with an unslotted base, has a dict.
    if cbase in self.classes:
        ci.slots = list(self.classes[cbase].slots)
        if "__slots__" in self.classes[cbase].fdefault:
            ci.ftypes["__slots__"] = self.classes[cbase].ftypes["__slots__"]
            ci.fdefault["__slots__"] = self.classes[cbase].fdefault["__slots__"]
    slots_declared = False
    for st in ci.node.kids[0].kids:
        if st.kind not in ["assign", "annassign"] or st.kids[0].kind != "name" or st.kids[0].s != "__slots__":
            continue
        self.line = st.line
        if slots_declared:
            why = "multiple __slots__ declarations are not supported; use one literal declaration"
            if ci.mod == "":
                self.err(why)
            ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
        slots_declared = True
        slot_node = st.kids[-1]
        names = [slot_node] if slot_node.kind == "str" else slot_node.kids if slot_node.kind in ["tuple", "list"] else []
        own_slots: list[str] = []
        why = ""
        if slot_node.kind not in ["str", "tuple", "list"] or (st.kind == "annassign" and len(st.kids) != 3):
            why = "__slots__ needs a literal string, tuple or list of strings"
        for n in names:
            if n.kind != "str" or n.s == "" or not (n.s[0].isalpha() or n.s[0] == "_") or not n.s.replace("_", "a").isalnum():
                why = "__slots__ needs literal attribute names"
            elif n.s in ["__dict__", "__weakref__"] or (n.s.startswith("__") and not n.s.endswith("__")):
                why = f"__slots__ entry '{n.s}' is not supported"
            elif cbase in self.classes and n.s in self.classes[cbase].methods:
                why = f"slot '{n.s}' shadows an inherited method or property: not supported"
            elif cbase in self.classes and n.s in self.classes[cbase].fdefault:
                why = f"slot '{n.s}' shadows an inherited class variable: not supported"
            else:
                ci.slots.append(n.s)
                own_slots.append(n.s)
        if why != "":
            if ci.mod == "":
                self.err(why)
            ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
        # Reuse class-default globals without reserving an instance field: a
        # subclass may declare a different tuple length, or use a list/string.
        t = "str" if slot_node.kind == "str" else "list[str]" if slot_node.kind == "list" else self.ctype("tuple", ["str" for n in names])
        if st.kind == "annassign" and len(st.kids) == 3:
            why = self.ann_problem(st.kids[1], False) if ci.mod != "" else ""
            if why != "":
                ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
            else:
                t = self.vtype(st.kids[1])
        ci.ftypes["__slots__"] = t
        ci.fdefault["__slots__"] = slot_node
        if st.kind == "assign":
            put_kind(st, "annassign")
            put_kids(st, [st.kids[0], noann, slot_node])
        ci.slotlimit = ci.exc == "" and (cbase not in self.classes or self.classes[cbase].slotlimit)
        # A slot's descriptor cannot coexist with a class variable or method of
        # that name. Reject shadowing inherited descriptors too.
        for d in ci.node.kids[0].kids:
            name = d.s if d.kind == "def" else d.kids[0].s if d.kind in ["assign", "annassign"] and d.kids[0].kind == "name" and (d.kind == "assign" or len(d.kids) == 3) else ""
            if name in ci.slots:
                why = f"'{name}' in __slots__ conflicts with class variable or method" if name in own_slots else f"shadowing inherited slot '{name}' with a class variable or method is not supported"
                if ci.mod == "":
                    self.err(why)
                ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
    if len(ci.roles) > 0 and "__slots__" in ci.fdefault and len([r for r in ci.roles if not self.slotted_trait(ci.name, r)]) > 0:
        # (a secondary base without __slots__ gives CPython's objects a __dict__; a trait whose
        # classes all declare __slots__ = () does not: slotted_trait)
        self.line = ci.node.line
        self.bad_class(ci, "__slots__ in a hierarchy with a secondary base is not supported")
    if cbase in self.classes:
        # an exception class's objects begin with its base's fields (and their flags, see fl_fields)
        b = self.classes[cbase]
        for x in b.fields:
            self.add_field(ci, x, b.ftypes[x])
            if x in b.fdefault:
                ci.fdefault[x] = b.fdefault[x]
            if x in b.fopts:
                ci.fopts[x] = b.fopts[x]  # (a dataclass's: its fields come first, as they are)
            if x in b.factory:
                ci.factory[x] = b.factory[x]
    elif self.bkind(ci.name) != "":
        # Match the C header's integer and pointer widths before laying out user fields.
        kind = self.bkind(ci.name)
        for k, t in enumerate(CONTAINER_HEADERS[kind]):
            self.add_field(ci, f" {kind}.{k}", t)
    elif ci.tag != 0:
        self.add_field(ci, " class", "int")
    elif ci.exc != "":
        # what its constructor sets (exc_object): its ExcClass, str(e) and the text between repr(e)'s
        # parentheses, and a SystemExit's status and whether its code is one (None, an int or a bool)
        xs = EXCFIELDS.split()
        own = xs if exc_derives(ci.exc, "SystemExit") else xs[:3]
        if EXCARGS[0]:
            # (and e.args, in a program that reads an exception's args: the fourth, where runtime.c's
            # pys_exc_oargs finds it, which the constructor stores: exc_keep)
            own = own[:3] + ["argv:vtuple[dyn]"] + own[3:]
        for x in own:
            self.add_field(ci, " " + x[: x.find(":")], x[x.find(":") + 1 :])
    if self.enum_intlike(ci.name) and " enum int" not in ci.ftypes:
        # CPython's immutable int payload is distinct from the mutable _value_ attribute.
        # Only enum_member and enum_new initialize this slot; exit_member reads it.
        # It is absent from public field lookup, including literal reflection.
        self.add_field(ci, " enum int", "int")
    if self.derives(ci.name, "enum$StrEnum") and " enum str" not in ci.ftypes:
        # A str subclass's immutable text likewise survives changes to _value_.
        # This scanned reference is initialized only when an enum member is made.
        self.add_field(ci, " enum str", "str")
    dc = self.is_dc(ci.name) and ci.name not in self.nts
    kwmode = ci.kwonly  # (@dataclass(kw_only=True), or after _: KW_ONLY)
    kwseen = False
    flines: dict[str, int] = {}  # (a dataclass's fields its body declares, and where)
    prev: Node | None = None  # (the statement before: one that binds a name to a value is what x += v may fold into)
    for st in ci.node.kids[0].kids:
        self.line = st.line
        before = prev if prev is not None and prev.kind == "annassign" and len(prev.kids) == 3 and prev.kids[0].kind == "name" else None
        prev = st
        binds: dict[str, bool] = {}
        stmt_walrus(st, binds)
        if has_kind(st, "walrus") or len(binds) > 0:
            why = "an assignment expression (:=) in a class body is not supported (CPython binds a class attribute)"
            if ci.mod == "":
                self.err(why)
            ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
        if st.kind in ["assign", "annassign"] and st.kids[0].kind == "name" and st.kids[0].s == "__slots__":
            continue
        if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[1].kind == "name" and ci.aliases.get(st.kids[0].s, "") == st.kids[1].s:
            # (name = m that method_alias made another name of method m: not f = f, nor g = f of an
            # inherited f, where CPython reads f from the module and binds a class attribute)
            continue
        if dc and st.kind == "annassign" and st.kids[0].kind == "name" and self.imported_ref(st.kids[1]) == "dataclasses.KW_ONLY":
            # _: KW_ONLY is no field: the fields after it are keyword-only parameters of __init__
            if kwseen:
                self.err(f"'{st.kids[0].s}' is KW_ONLY, but KW_ONLY has already been specified")
            kwmode = True
            kwseen = True
            continue
        if dc and st.kind == "annassign" and st.kids[0].kind == "name":
            # (a base dataclass's field declared again has only its new default and options)
            flines[st.kids[0].s] = st.line
            ci.fopts[st.kids[0].s] = {}
            if st.kids[0].s in ci.factory:
                del ci.factory[st.kids[0].s]
        if st.kind == "annassign" and len(st.kids) == 3 and st.kids[2].kind == "call" and self.imported_ref(st.kids[2].kids[0]) == "dataclasses.field":
            if not dc:
                self.err("dataclasses.field() is only supported in the body of a @dataclass class")
            self.dc_field(ci, st)  # (its default becomes the statement's value)
        if dc and st.kind == "annassign" and st.kids[0].kind == "name":
            if st.kids[0].s in ci.fdefault and len(st.kids) < 3:
                del ci.fdefault[st.kids[0].s]
            o = ci.fopts[st.kids[0].s]
            if "kw_only" not in o and "pos" not in o and kwmode:
                o["kw_only"] = True
        if dc and st.kind == "annassign" and st.kids[0].kind == "name" and cbase in self.classes and st.kids[0].s in self.classes[cbase].ftypes:
            # (a base dataclass's field declared again, with or without a default)
            if field_ann(self, ci, st.kids[0].s, st.kids[1]) != self.classes[cbase].ftypes[st.kids[0].s]:
                self.bad_class(ci, f"field '{st.kids[0].s}' of '{short(cbase)}' declared again in '{short(ci.name)}' with another type (not supported)")
                continue
        elif st.kind == "annassign" and st.kids[0].kind == "name" and cbase in self.classes and st.kids[0].s in self.classes[cbase].ftypes:
            # (a class attribute of the base bound again, with the same type: as x = v is)
            b = self.classes[cbase]
            if len(st.kids) < 3 or st.kids[0].s not in b.fdefault or field_ann(self, ci, st.kids[0].s, st.kids[1]) != b.ftypes[st.kids[0].s]:
                self.err(f"field '{st.kids[0].s}' of '{short(cbase)}' declared again in '{short(ci.name)}' (not supported" + (", but for a class attribute of the same type" if st.kids[0].s in b.fdefault else "") + ")")
        if st.kind == "annassign" and st.kids[0].kind == "name" and ci.mod != "" and self.ann_problem(st.kids[1], False) != "":
            # an imported module's class: an error only where the program uses it
            ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {self.ann_problem(st.kids[1], False)}"
            self.add_field(ci, st.kids[0].s, "int")
            if dc:
                del ci.fopts[st.kids[0].s]  # (whose default is not checked: see below)
        elif st.kind == "annassign" and st.kids[0].kind == "name":
            name = st.kids[0].s
            self.add_field(ci, name, field_ann(self, ci, name, st.kids[1]))
            if len(st.kids) == 3:
                ci.fdefault[name] = st.kids[2]
            if len(st.kids) == 3 and st.kids[2].kind in ["enummember", "enumalias"] and ci.node.line in ENUMCLASSES:
                self.cvars[ci.name + "." + name] = True  # (an enum member: the class's, which no object holds)
            if ci.name in self.nts and len(st.kids) == 3:
                last = name
            elif last != "" and ci.name in self.nts:
                self.err(f"Non-default namedtuple field {name} cannot follow default field {last}")
        elif st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and dc and st.kids[1].kind == "call" and self.imported_ref(st.kids[1].kids[0]) == "dataclasses.field":
            self.err(f"'{st.kids[0].s}' is a field but has no type annotation")  # (CPython's TypeError where it creates the class)
        elif st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and self.is_dc(ci.name):
            self.bad_class(ci, f"a class attribute without an annotation ({st.kids[0].s} = ...), which is no field of a {'NamedTuple' if ci.name in self.nts else 'dataclass'}, is not supported: annotate it")
        elif st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name":
            # x = v: a class attribute, typed by v as a field is (and from here on read as x: T = v)
            if st.kids[1].kind == "call" and st.kids[1].kids[0].kind == "name" and st.kids[1].kids[0].s == "property" and "property" not in self.funcs:
                why = "property() called as a function is not supported: decorate the getter with @property and the setter with @x.setter"
                if ci.mod == "":
                    self.err(why)
                ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
            t = self.guess(st.kids[1], FnInfo("", "", ci.node, ""))
            key = self.field_key(ci, st.kids[0].s)
            if self.hint_has("container-items:" + key):
                t = self.hint(key, t)
            bt = self.classes[cbase].ftypes.get(st.kids[0].s, "") if cbase in self.classes else ""
            if t != "" and bt != "" and (self.widens(t, bt) or self.boxes(t, bt) or (t == "int" and bt == BIG)):
                t = bt  # (a class attribute of the base bound again, with a value of its type)
            why = ""
            if t == "" and st.kids[1].kind == "None":
                t = class_none_type(self, ci, st.kids[0].s, cbase)
                why = t[1:] if t.startswith("!") else ""
                t = "" if why != "" else t
            if t == "" and ci.mod == "":
                self.err(why if why != "" else f"cannot infer the type of class attribute '{st.kids[0].s}'; annotate it ({st.kids[0].s}: {'Final[T]' if st.s == 'Final' else 'T'} = ...)")
            if t == "":
                why = why if why != "" else f"cannot infer the type of class attribute '{st.kids[0].s}'"
                ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
                t = "int"
            self.add_field(ci, st.kids[0].s, t)
            ci.fdefault[st.kids[0].s] = st.kids[1]
            put_kind(st, "annassign")  # (its s stays "Final" where typing_forms made it of x: Final = v)
            put_kids(st, [st.kids[0], mk("noann", "", st.line, []), st.kids[1]])
        elif st.kind == "class" or st.kind == "subclass":
            # (Loader's nested_classes made the others classes of the module)
            self.err(f"class {short(ci.name)}.{st.s} is not supported: a class nests classes in the body of a class statement of a module's body (not of an if or try statement), but not of an enum class or a generic class of PEP 695")
        elif st.kind == "augassign" and before is not None and not self.is_dc(ci.name) and fold_aug(self, ci, before, st):
            prev = before  # (folded into the statement that binds the name, which the next x += v may fold into too)
        elif st.kind != "def" and st.kind != "pass" and not (st.kind == "expr" and (st.kids[0].kind == "str" or st.kids[0].kind == "ellipsis")):
            what = "an assignment to anything but one name (x = v)" if st.kind == "assign" else "an expression statement" if st.kind == "expr" else AUGBODY if st.kind == "augassign" else f"a{'n' if st.kind[0] in 'aeiou' else ''} {st.kind} statement"
            self.err(f"a class body may only contain fields, methods, a docstring, pass and ..., not {what}")
    inherited = self.classes[cbase].roles if cbase in self.classes else []
    for r in ci.roles:
        # the attributes its own secondary bases declare by annotation (role_attrs): its fields,
        # as its class body's are, which a value of the base's type reads by the object's class
        # (role_field). One that the class or its primary chain declares keeps that declaration,
        # which must be of the same type
        role = self.classes[r]
        if r in inherited or (role.base != "" and len(self.role_chain(cbase, r)) == 0):
            continue  # (a trait's fields are those of the primary chain's class it derives from)
        self.declare_fields(role)
        if not role.fields_ready and any(d.kind == "annassign" and len(d.kids) == 2 for d in role.node.kids[0].kids):
            self.line = ci.node.line
            self.bad_class(ci, f"the attributes secondary base {short(r)} declares are not known yet where '{short(ci.name)}' is declared (not supported)")
        for x in role.fields:
            if x.startswith(" ") or x in role.fdefault:
                continue
            self.line = ci.node.line
            if x in ci.methods:
                self.bad_class(ci, f"attribute '{x}' that secondary base {short(r)} declares is a method or property of '{short(ci.name)}' (not supported)")
            elif x in ci.ftypes and (ci.ftypes[x] != role.ftypes[x] or x in ci.fdefault):
                self.bad_class(ci, f"attribute '{x}' that secondary base {short(r)} declares as {typestr(role.ftypes[x])} is {'a class attribute' if x in ci.fdefault else typestr(ci.ftypes[x])} in '{short(ci.name)}' (not supported)")
            elif x not in ci.ftypes:
                self.add_field(ci, x, role.ftypes[x])
    for fl in ci.fields if dc and "no-init" not in ci.dcopts else []:
        # the positional parameters of the __init__ @dataclass writes, the base's fields first
        if fl in ci.fopts and "no-init" not in ci.fopts[fl] and "kw_only" not in ci.fopts[fl]:
            if fl in ci.fdefault or fl in ci.factory:
                last = fl
            elif last != "":
                self.line = flines[fl] if fl in flines else ci.node.line
                self.err(f"non-default argument '{fl}' follows default argument '{last}'")
    if dc and cbase in self.classes:
        # the methods @dataclass wrote for the base, after inherit() copied its others, but the
        # __init__ it writes for this class
        b = self.classes[cbase]
        if "no-init" not in ci.dcopts and "__init__" in ci.methods and ci.methods["__init__"].cls != ci.name:
            del ci.methods["__init__"]
        for m in b.methods:
            if m not in ci.methods and (m != "__init__" or "no-init" in ci.dcopts):
                ci.methods[m] = b.methods[m]
    if ci.name in self.nts and ci.name not in self.cnts:
        self.nt_class(ci)
    if self.is_dc(ci.name) and ci.name not in self.cnts:
        self.dc_methods(ci)  # (namedtuple()'s: its specializations', see specialize)
    for m in UNCALLED:
        # a def or a class attribute (CPython calls what it binds), also a base's, then named; an
        # imported module's class: an error only where the program uses it (see hoist_class)
        owner = ci.methods[m].cls if m in ci.methods else self.default_home(ci, m).name if m in ci.fdefault else ""
        if owner == "":
            continue
        why = f"the special method {m}{'' if owner == ci.name else ' of its base ' + shown(owner)} is not supported (CPython calls it {UNCALLED[m]})"
        if m == "__getattr__":
            # (a def of an ordinary class is called for the attributes it does not find: reflection.py)
            if hook_problem(self, ci) == "":
                continue
            why += hook_problem(self, ci)
        if ci.mod == "":
            self.line = ci.node.line if owner != ci.name else ci.methods[m].node.line if m in ci.methods else ci.fdefault[m].line
            self.err(why)
        ci.hook = ci.hook if ci.hook != "" else f"class {shown(ci.name)} is not supported: {why}"
    b = self.classes[cbase] if cbase in self.classes else ClassInfo("", ci.node)
    if "__init_subclass__" in b.methods or "__init_subclass__" in b.fdefault:
        # a base's (a def or a class attribute), which CPython calls when the class statement runs
        # (in an imported module, as the module is imported, whether or not the program uses the class)
        self.line = ci.node.line
        owner = short(b.methods["__init_subclass__"].cls if "__init_subclass__" in b.methods else self.default_home(b, "__init_subclass__").name)
        self.err(f"a base that defines __init_subclass__ is not supported (CPython calls {owner}.__init_subclass__() when it creates class {short(ci.name)})")
    if "__init__" not in ci.methods and cbase in self.classes and "__init__" in self.classes[cbase].methods and not (dc and "no-init" not in ci.dcopts):
        # A base with no explicit initializer acquired its empty one while its fields were
        # declared, after inherit() copied its other methods.
        ci.methods["__init__"] = self.classes[cbase].methods["__init__"]
    if "__init__" in ci.methods or ci.exc != "":
        # (an exception class without __init__ of its own takes its base's, or none)
        if "__init__" in ci.methods and ci.methods["__init__"].cls == ci.name and ci.name not in self.tmpl:
            f = ci.methods["__init__"]
            self.scan_fields(ci, f, f.node.kids[2].kids, {})
            self.dyn_fields(ci)  # (those an Any value is assigned later: dynamic.py)
    if ci.origin == "" and ci.name not in self.tmpl and ("__init__" not in ci.methods or ci.methods["__init__"].cls == ci.name):
        self.late_fields(ci)  # (then those its other methods assign first)
    if ci.tag > 0:
        for name in ci.ftypes:
            if name in ci.methods:
                self.line = ci.node.line
                owner = short(ci.methods[name].cls)
                self.bad_class(ci, f"field '{name}' of '{short(ci.name)}' conflicts with method '{owner}.{name}': method and field shadowing in an inheritance hierarchy is not supported")
                break
    if "__init__" in ci.methods or ci.exc != "":
        return
    # synthesize __init__: @dataclass takes every field as a parameter
    body: list[Node] = []
    d = mk("def", "__init__", ci.node.line, [noann, noann, mk("block", "", ci.node.line, body)])
    f = FnInfo("__init__", f"@m.{ci.name}.__init__", d, ci.name)
    me = "self" if "self" not in ci.ftypes else "__pys_self"  # (a field may be named self)
    f.params.append(me)
    f.ptypes.append("" if ci.tag != 0 else ci.name)
    f.generic = ci.tag != 0
    f.defaults.append(noann)
    f.dglob.append("")
    if self.is_dc(ci.name) and "no-init" not in ci.dcopts:
        # its parameters: the fields with init=True, the keyword-only ones last, then for each
        # init=False field with a default_factory one that no call can name (x.factory). A call
        # that leaves out such a parameter calls the field's default_factory (dglob "()"), after
        # it evaluates its arguments, in field order (see call_fn), as the __init__ @dataclass
        # writes calls each in turn. Its body assigns each field from its parameter, else from
        # its default (CPython reads it from the class); a field with neither stays unassigned
        plain: dict[str, bool] = {}  # (a NamedTuple's field, which has no options)
        dfs = self.dc_fields(ci)
        for kw in [False, True]:
            if kw and len([x for x in ci.fields if x in ci.fopts and "kw_only" in ci.fopts[x]]) > 0:
                f.npos = len(f.params)  # (self and the positional ones)
            for fl in dfs:
                o = ci.fopts[fl] if fl in ci.fopts else plain
                if "no-init" not in o and ("kw_only" in o) == kw:
                    f.params.append(fl)
                    f.ptypes.append(ci.ftypes[fl])
                    f.defaults.append(ci.fdefault[fl] if fl in ci.fdefault else mk("None", "", d.line, []) if fl in ci.factory else noann)
                    f.dglob.append("()" if fl in ci.factory else "")
        for fl in dfs:
            if fl in ci.factory and "no-init" in ci.fopts[fl]:
                f.npos = len(f.params) if f.npos < 0 else f.npos
                f.params.append(fl + ".factory")
                f.ptypes.append(ci.ftypes[fl])
                f.defaults.append(mk("None", "", d.line, []))
                f.dglob.append("()")
        cn = mk("name", ci.name, d.line, [])
        for fl in dfs:
            o = ci.fopts[fl] if fl in ci.fopts else plain
            v = mk("name", fl, d.line, [])
            if fl in ci.factory and not (fl in b.factory and b.factory[fl] is ci.factory[fl]):
                self.dc_factory(ci, fl)  # (else the base's, which it inherits)
            if "no-init" in o and fl in ci.factory:
                v = mk("name", fl + ".factory", d.line, [])
            elif "no-init" in o and fl in ci.fdefault:
                v = mk("attr", fl, d.line, [cn])
            elif "no-init" in o:
                continue
            body.append(mk("assign", "", d.line, [mk("attr", fl, d.line, [mk("name", me, d.line, [])]), v]))
        if "__post_init__" in ci.methods:
            # (then calls __post_init__, as the __init__ @dataclass writes does)
            post = mk("attr", "__post_init__", d.line, [mk("name", me, d.line, [])])
            body.append(mk("expr", "", d.line, [mk("call", "", d.line, [post])]))
    ci.methods["__init__"] = f

def class_none_type(self, ci: ClassInfo, name: str, cbase: str) -> str:
    # the type of class attribute name that class ci's body binds to None without an annotation
    # (name = None, which guess does not type), as if annotated: where base cbase binds it as a
    # class attribute that may be None, its type (the class sets it back to None); else T | None
    # for the first value of another type that the program gives it, as guess types it: in the
    # body of a class deriving from ci (a test mixin's values = None, which its subclasses bind
    # again), self.name = v or cls.name = v in a method of ci or of such a class, and C.name = v
    # of such a class C in a method, a function or a module's code; NONEVAR, a pointer that reads
    # as None (none_field), where no code of the program may give it another value (maxDiff =
    # None); else "" (annotate it). Never for a special method's name, which CPython reads as the
    # absence of the operation (__hash__ = None, __iter__ = None), or a method's, which None
    # hides (test_x = None in a subclass): "!" and why
    if cbase in self.classes and name in self.classes[cbase].ftypes:
        b = self.classes[cbase]
        bt = b.ftypes[name]
        return bt if name in b.fdefault and name not in b.methods and self.widens("None", bt) else ""
    if name.startswith("__") and name.endswith("__"):
        how = "a class that defines __eq__ without __hash__ is unhashable already: remove the statement" if name == "__hash__" else "write a method that raises TypeError instead"
        return f"!{name} = None in the body of class {short(ci.name)} is not supported: CPython reads None bound to a special method's name as the absence of the operation ({how})"
    if name in ci.methods:
        return f"!class attribute '{name}' = None hides method {name}() of {short(ci.methods[name].cls)} (not supported: CPython's lookup finds None, not the method)"
    fam = [ci] + [c for c in self.classes.values() if c is not ci and self.derives(c.name, ci.name)]
    names: dict[str, bool] = {}
    for c in fam:
        names[c.name] = True
    for c in fam[1:]:
        for st in c.node.kids[0].kids:
            v = st.kids[-1] if (st.kind == "assign" and len(st.kids) == 2) or (st.kind == "annassign" and len(st.kids) == 3 and st.kids[1].kind == "noann") else None
            if v is not None and st.kids[0].kind == "name" and st.kids[0].s == name and v.kind != "None":
                t = self.guess(v, FnInfo("", "", c.node, ""))
                if none_fill(self, t):
                    return self.optional(t)
    for c in fam:
        for m in c.methods.values():
            if m.node.kind != "def" or m.bad != "":
                continue
            # (a class method's cls is its class's name in its body: declare_fn)
            me = m.params[0] if takes_self(m) and len(m.params) > 0 else ""
            found: list[Node] = []
            attr_fills(m.node.kids[2].kids, name, found)
            for i in range(0, len(found), 2):
                x = found[i]
                e = found[i + 1]
                if x.kind == "name" and (x.s == me or x.s in names) and e.kind != "None" and e.kind != "index" and not empty_display(e):
                    t = self.guess(e, m)
                    if none_fill(self, t):
                        return self.optional(t)
    outer: list[FnInfo] = [f for f in self.funcs.values() if f.cls == "" and f.node.kind == "def" and f.bad == ""]
    for f in outer + [self.inits[mod] for mod in self.inits]:
        found = []
        attr_fills(f.node.kids[2].kids if f.node.kind == "def" else f.node.kids, name, found)
        for i in range(0, len(found), 2):
            x = found[i]
            e = found[i + 1]
            if x.kind == "name" and x.s in names and e.kind != "None" and e.kind != "index" and not empty_display(e):
                t = self.guess(e, f)
                if none_fill(self, t):
                    return self.optional(t)
    for c in fam[1:]:
        for st in c.node.kids[0].kids:
            if (st.kind == "def" and st.s == name) or ((st.kind == "assign" or st.kind == "annassign") and st.kids[0].kind == "name" and st.kids[0].s == name and st.kids[-1].kind != "None"):
                return ""  # (a class deriving from ci binds it again, to a value guess does not type)
    for mod in self.inits:
        if class_store(self.inits[mod].node, name, names):
            return ""  # (C.name = v, C.name += v or setattr(C, "name", v) of a value guess does not type)
    # (else only None so far: what the objects store, self.name = v of an unannotated parameter
    # or a.name = b, types it where that store is compiled, none_field, as it types a field that
    # __init__ sets to None; and where no code stores to it, it holds None)
    return NONEVAR

def class_store(n: Node, name: str, names: dict[str, bool]) -> bool:
    # (class_none_type) does code n, everywhere in it, store a value but None to attribute name of
    # a class in names through the class's name: C.name = v, C.name += v, a for or with target, or
    # setattr(C, "name", v)
    ts: list[Node] = n.kids[:-1] if n.kind == "assign" and n.kids[-1].kind != "None" else [n.kids[0]] if (n.kind == "augassign" or n.kind == "for" or (n.kind == "annassign" and len(n.kids) == 3 and n.kids[2].kind != "None")) and len(n.kids) > 0 else [n.kids[-1]] if n.kind == "withitem" and len(n.kids) == 2 else []
    while len(ts) > 0:
        t = ts.pop()
        if t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
            ts.extend(t.kids)
        elif t.kind == "attr" and t.s == name and t.kids[0].kind == "name" and t.kids[0].s in names:
            return True
    if n.kind == "call" and len(n.kids) == 4 and n.kids[0].kind == "name" and n.kids[0].s == "setattr" and n.kids[1].kind == "name" and n.kids[1].s in names and n.kids[2].kind == "str" and n.kids[2].s == name and n.kids[3].kind != "None":
        return True
    for k in n.kids:
        if class_store(k, name, names):
            return True
    return False

# (class_fields) an augmented assignment in a class body that fold_aug does not fold
AUGBODY = "an augmented assignment (x op= v) other than one right after x = w that keeps the type of w, a number, a str or a bytes (x += 1, x *= 2)"


def fold_aug(self, ci: ClassInfo, b: Node, st: Node) -> bool:
    # x op= w in class ci's body right after statement b, which binds class attribute x to a value
    # v of type t (b: x = v, as class_fields leaves it): b binds x = v op w instead, and st does
    # nothing, where t is a str, bytes, int or float, which has no in-place operation, and w a
    # value of a builtin type for which v op w has type t (bytes + bytes, int - int, float * int;
    # in a module whose ints promote, int - int is a promoting int, as guess types it, which the
    # attribute then holds): CPython computes the same value, in the same order, as nothing runs
    # between the two
    x = st.kids[0]
    if x.kind != "name" or x.s != b.kids[0].s or x.s not in ci.fdefault or ci.fdefault[x.s] is not b.kids[2] or x.s not in ci.ftypes or x.s in ci.methods:
        return False
    t = ci.ftypes[x.s]
    w = st.kids[1]
    made = w.kind == "call" and w.kids[0].kind == "name" and w.kids[0].s == "bytes" and not self.bound("bytes")
    wt = "bytes" if made else self.guess(w, FnInfo("", "", ci.node, ""))
    op = st.s
    arith = op == "+" or op == "-" or op == "*"
    big = self.int_policy(st.line)
    ints = arith and (t == "int" or (big and t == BIG)) and (wt == "int" or wt == "bool" or (big and wt == BIG))
    # (str * int, bytes * int: repeated, a str or a bytes)
    repeat = (t == "str" or t == "bytes") and op == "*" and (wt == "int" or wt == "bool")
    if not ((t == "str" or t == "bytes") and op == "+" and wt == t) and not repeat and not ints and not (t == "float" and arith and (wt == "int" or wt == "bool" or wt == "float")):
        return False
    v = mk("binop", op, st.line, [b.kids[2], w])
    put_kid(b, 2, v)
    ci.fdefault[x.s] = v
    if ints and big:
        ci.ftypes[x.s] = BIG  # (as add_field types it: no code is compiled yet)
    put_kind(st, "pass")
    put_kids(st, [])
    return True

def none_fill(self, t: str) -> bool:
    # (class_none_type) is t, which guess gives a value stored to a class attribute that its class
    # body binds to None, a type that T | None makes of it
    return t != "" and t != "None" and t != "dyn" and t != NONEVAR and not t.startswith("!") and "?" not in t and self.optional(t) != ""

def gen_nt_class(self, ci: ClassInfo) -> None:
    # class P(NamedTuple): a dataclass (its __init__ and __repr__) whose fields are never
    # assigned after __init__, read in order where it is unpacked, indexed or iterated, and
    # compared, concatenated and %-formatted as the tuple of its fields (see ntop); tuple's
    # other methods are not there
    self.line = ci.node.line
    for m in "__new__ __init__ __slots__ __getnewargs__ _fields _field_defaults _make _replace _asdict _source".split():
        if m in ci.methods:
            self.err(f"Cannot overwrite NamedTuple attribute {m}")
    for m in ["__getitem__", "__iter__"]:
        if m in ci.methods:
            self.err(f"a NamedTuple that defines {m} is not supported (Pystachy reads its fields where CPython would call it)")
    for fl in ci.fields:
        if fl.startswith("_"):
            self.err(f"Field names cannot start with an underscore: '{fl}'")
    if len(ci.fields) == 0:
        self.err("a NamedTuple without fields is not supported")

def gen_generic_base(self, n: Node) -> list[str]:
    # the type variables of a class's base n when it is typing.Generic[T, *Ts]: TypeVars and at
    # most one TypeVarTuple, unpacked, each once; else []
    if n.kind != "index" or self.imported_ref(n.kids[0]) != "typing.Generic":
        return []
    out: list[str] = []
    for x in n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]:
        v = x.kids[0] if x.kind == "starred" else x
        if v.kind != "name" or v.s not in self.typevars or (v.s in self.tvtuples) != (x.kind == "starred") or v.s in out:
            return []
        out.append(v.s)
    return out if len([v for v in out if v in self.tvtuples]) < 2 else []

def gen_nt_base(self, n: Node) -> bool:
    # does a class's base n name typing.NamedTuple
    return (n.kind == "name" and self.imported(n.s) == "typing.NamedTuple") or (n.kind == "attr" and self.typing_attr(n) == "NamedTuple")

def gen_nt_fields(self, c: str) -> list[str]:
    # the fields of NamedTuple class c: those its "namedtuple" node names where namedtuple() made
    # it, a class template, whose specializations declare them (see specialize)
    if c in self.cnts:
        return [x.s for x in self.cnts[c].kids[0].kids]
    return self.classes[c].fields

def gen_nt_defaults(self, c: str) -> Val:
    # C._field_defaults of namedtuple()'s class C (also through an object of C): the dict of its
    # fields' defaults that its class statement makes (hoist_class) and that C keeps, as CPython's
    # class attribute is kept
    if c not in self.cnts:
        self.err(f"{short(c)}._field_defaults is not supported (of a typing.NamedTuple class)")
    t = self.nt_dflt_type(c)
    if t == "":
        self.err(f"{short(c)}._field_defaults is not supported where its defaults are all None (a dict of None values)")
    return Val(self.mload(t, f"@d.c.{c}._field_defaults"), t)

def gen_nt_dflt_type(self, c: str) -> str:
    # (nt_defaults) the type of the _field_defaults of namedtuple()'s class c, whose global it
    # declares: a dict whose values have the types of its constants (a union of them, with None an
    # optional; of no defaults, a dict[str, int]); "" where there is no such type (all None)
    if c not in self.ntdflts:
        ks: list[str] = []
        for x in self.cnts[c].kids[1].kids:
            ks.append(x.kids[0].kind if x.kind == "unary" else "bool" if x.kind == "True" or x.kind == "False" else x.kind)
        t = self.union_type(ks) if len(ks) > 0 else "int"
        self.ntdflts[c] = "" if t.startswith("!") or t == "None" else self.ctype("dict", ["str", t])
        if self.ntdflts[c] != "":
            self.global_var(f"@d.c.{c}._field_defaults", self.ntdflts[c])
    return self.ntdflts[c]

def gen_nt_dflt_display(self, c: str) -> Node:
    # (nt_defaults) a dict display of the fields of namedtuple()'s class c that have defaults,
    # and their constants
    line = self.cnts[c].line
    d = mk("dict", "", line, [])
    fs = self.nt_fields(c)
    ds = self.cnts[c].kids[1].kids
    for i in range(len(ds)):
        d.kids.extend([mk("str", fs[len(fs) - len(ds) + i], line, []), clone(ds[i])])
    return d

def gen_dc_fields(self, ci: ClassInfo) -> list[str]:
    # the fields of dataclass (or NamedTuple) ci that @dataclass knows: those with options (not
    # a base's other attributes, which its own __init__ assigns, nor the class tag)
    return [x for x in ci.fields if x in ci.fopts or ci.name in self.nts]

def gen_dc_field(self, ci: ClassInfo, st: Node) -> None:
    # x: T = field(...) in the body of dataclass ci: the field's options (ci.fopts) and its
    # default_factory (ci.factory); its default, if any, becomes the statement's value, which
    # the class statement evaluates where CPython evaluates field()'s arguments
    call = st.kids[2]
    name = st.kids[0].s
    o: dict[str, bool] = {}
    dflt: list[Node] = []
    for a in call.kids[1:]:
        if a.kind != "kw":
            n = len([x for x in call.kids[1:] if x.kind != "kw"])
            if a.kind == "starred" or a.kind == "dstar":
                self.bad_class(ci, "star arguments are not supported")
                continue
            self.err(f"field() takes 0 positional arguments but {n} {'was' if n == 1 else 'were'} given")
        v = a.kids[0]
        if a.s == "default":
            dflt.append(v)
        elif a.s == "default_factory":
            ci.factory[name] = v
        elif a.s == "init" or a.s == "repr" or a.s == "compare" or a.s == "kw_only":
            if v.kind != "True" and v.kind != "False":
                self.bad_class(ci, f"field({a.s}=...) needs True or False")
            if a.s == "kw_only":
                o["kw_only" if v.kind == "True" else "pos"] = True
            elif v.kind == "False":
                o["no-" + a.s] = True
        elif a.s == "hash":
            if v.kind != "True" and v.kind != "False" and v.kind != "None":
                self.bad_class(ci, "field(hash=...) needs True, False or None")
            if v.kind == "True" or v.kind == "False":
                o["hash" if v.kind == "True" else "no-hash"] = True
        elif a.s == "metadata":
            self.bad_class(ci, "field(metadata=...) is not supported")
        else:
            self.err(f"field() got an unexpected keyword argument '{a.s}'")
    if len(dflt) > 0 and name in ci.factory:
        self.err("cannot specify both default and default_factory")  # (CPython's ValueError)
    ci.fopts[name] = o
    put_kids(st, st.kids[:2] + dflt)

def gen_dc_factory(self, ci: ClassInfo, fl: str) -> None:
    # field fl's default_factory: a static method of the class, fl.factory, compiled if called,
    # that returns what it gives (a function's or class's call, or a lambda's body). The
    # __init__ @dataclass writes calls it for each object it is not given fl for
    line = ci.factory[fl].line
    x = ci.factory[fl]
    if x.kind == "lambda" and len(x.kids[0].kids) == 0:
        v = x.kids[1]
    elif x.kind == "name" or x.kind == "attr":
        v = mk("call", "", line, [x])
        later = (x.s in self.funcs and self.funcs[x.s].mod == ci.mod and self.funcs[x.s].node.line > ci.node.line) or (x.s in self.classes and self.classes[x.s].mod == ci.mod and self.classes[x.s].node.line >= ci.node.line)
        if x.kind == "name" and later:
            self.line = line
            self.err(f"name '{short(x.s)}' is not defined (CPython reads a default_factory when it creates the class, before this def or class statement runs)")
    else:
        self.line = line
        self.bad_class(ci, "default_factory= is only supported as a function, a class or a lambda without parameters")
        v = mk("None", "", line, [])
    f = FnInfo(fl + ".factory", f"@m.{ci.name}.{fl}.factory", mk("def", fl, line, [mk("noann", "", line, []), mk("noann", "", line, []), mk("block", "", line, [mk("return", "", line, [v])])]), ci.name)
    f.deco = "staticmethod"
    f.ret = ci.ftypes[fl]
    f.synthetic = True
    f.mod = ci.mod
    ci.methods[f.name] = f
    self.lazy[f.ll] = f

def gen_frozen_store(self, o: Val, name: str, delete: bool = False) -> bool:
    # o.name = v (delete: del o.name) of a field of a @dataclass(frozen=True) object: CPython's
    # __setattr__ (__delattr__) raises FrozenInstanceError, but in the __init__ @dataclass
    # writes, which sets the fields as object.__setattr__ does. True when it raises
    ci = self.classes[o.t]
    if "frozen" not in ci.dcopts or (not delete and self.curfn.name == "__init__" and self.derives(o.t, self.curfn.cls) and self.curfn.node.kids[0].kind == "noann"):
        return False
    self.notnone(o, f"AttributeError: 'NoneType' object has no attribute '{name}' and no __dict__ for setting new attributes")
    self.raise_(FROZENERR, self.sconst(f"cannot {'delete' if delete else 'assign to'} field '{name}'"))
    return True

def gen_frozen(self, t: str, name: str) -> None:
    # a NamedTuple's fields are assigned only by its __init__, a range object's by none (as
    # CPython's start, stop and step are read-only)
    if (t == RANGEC and self.curfn.mod != RANGES) or (t == COMPLEXC and self.curfn.mod != COMPLEXS):
        self.err("readonly attribute")
    if t in self.nts and not (self.curfn.name == "__init__" and self.curfn.cls == t):
        self.err(f"cannot assign to field '{name}' of NamedTuple {short(t)} (AttributeError: can't set attribute); make a new one with _replace({name}=...)")
    if t in self.classes and name in self.classes[t].fconst and not (self.curfn.name == "__init__" and self.curfn.cls == t):
        self.err(f"cannot assign to field '{name}' of {short(t)}: it holds a constant of the literal arguments the object was made with")

def gen_synth(self, ci: ClassInfo, name: str, ret: str, body: list[Node]) -> None:
    # a method the compiler writes for a dataclass, generated only if the program calls it
    line = ci.node.line
    noann = mk("noann", "", line, [])
    f = FnInfo(name, f"@m.{ci.name}.{name}", mk("def", name, line, [noann, noann, mk("block", "", line, body)]), ci.name)
    f.params.append("self")
    f.ptypes.append(ci.name)
    if name in ["__eq__", "__lt__", "__le__", "__gt__", "__ge__"]:
        f.params.append("other")
        f.ptypes.append(ci.name)
    for _ in f.params:
        f.defaults.append(noann)
        f.dglob.append("")
    f.ret = ret
    f.synthetic = True
    ci.methods[name] = f
    self.lazy[f.ll] = f

def gen_dc_methods(self, ci: ClassInfo) -> None:
    # @dataclass: __repr__ is Name(field=repr(value), ...), __eq__ compares the fields in order,
    # and order=True's __lt__, __le__, __gt__ and __ge__ compare the tuples of their values; a
    # field(repr=False) is left out of __repr__, a field(compare=False) out of the comparisons
    line = ci.node.line
    me = mk("name", "self", line, [])
    other = mk("name", "other", line, [])
    # (what it writes replaces what the class inherits, but not what its body defines)
    own: dict[str, bool] = {}
    for m in ci.methods:
        if ci.methods[m].cls == ci.name:
            own[m] = True
    reprs = [x for x in self.dc_fields(ci) if x not in ci.fopts or "no-repr" not in ci.fopts[x]]
    cmps = [x for x in self.dc_fields(ci) if x not in ci.fopts or "no-compare" not in ci.fopts[x]]
    if "no-repr" in ci.dcopts and "__repr__" in ci.methods and ci.methods["__repr__"].synthetic and "__repr__" not in own:
        self.line = line
        self.bad_class(ci, f"repr=False in a dataclass whose base's __repr__ is the one @dataclass writes is not supported (CPython's shows the object's class, {short(ci.name)})")
    if "__repr__" not in own and "no-repr" not in ci.dcopts:
        parts: list[Node] = []
        # (a dataclass's __qualname__, Outer.Inner for a nested class, a NamedTuple's __name__)
        lit = (own_name(ci.name) if ci.name in self.nts else short(ci.name)) + "("
        for i in range(len(reprs)):
            parts.append(mk("str", lit + (", " if i > 0 else "") + reprs[i] + "=", line, []))
            parts.append(mk("call", "", line, [mk("name", "__pys_repr", line, []), mk("attr", reprs[i], line, [me])]))
            lit = ""
        parts.append(mk("str", lit + ")", line, []))
        # like reprlib.recursive_repr: an object already being printed shows as ...
        enter = mk("call", "", line, [mk("name", "__pys_repr_enter", line, []), me])
        busy = mk("block", "", line, [mk("return", "", line, [mk("str", "...", line, [])])])
        r = mk("name", "r", line, [])
        if ci.name in self.nts:
            # (a tuple's repr has no guard: a cycle through a field shows where a list's repr stops it)
            self.synth(ci, "__repr__", "str", [mk("return", "", line, [mk("fstr", "", line, parts)])])
        else:
            self.synth(ci, "__repr__", "str", [mk("if", "", line, [mk("unary", "not", line, [enter]), busy, mk("block", "", line, [])]),
                                              mk("assign", "", line, [r, mk("fstr", "", line, parts)]),
                                              mk("expr", "", line, [mk("call", "", line, [mk("name", "__pys_repr_leave", line, []), me])]),
                                              mk("return", "", line, [r])])
    isnone = mk("cmp", "is", line, [other, mk("None", "", line, [])])
    if "__eq__" not in own and ci.name not in self.nts and "no-eq" not in ci.dcopts:  # (a NamedTuple's is tuple's, see ntop)
        test = mk("True", "", line, [])
        for i in range(len(cmps)):
            c = mk("cmp", "==", line, [mk("attr", cmps[i], line, [me]), mk("attr", cmps[i], line, [other])])
            test = c if i == 0 else mk("boolop", "and", line, [test, c])
        same = mk("cmp", "is", line, [other, me])
        yes = mk("block", "", line, [mk("return", "", line, [mk("True", "", line, [])])])
        no = mk("block", "", line, [mk("return", "", line, [mk("False", "", line, [])])])
        self.synth(ci, "__eq__", "bool", [mk("if", "", line, [same, yes, mk("block", "", line, [])]),
                                        mk("if", "", line, [isnone, no, mk("block", "", line, [])]), mk("return", "", line, [test])])
    if "unsafe_hash" in ci.dcopts and "__hash__" in own:
        self.err(f"Cannot overwrite attribute __hash__ in class {short(ci.name)}")
    if "__hash__" not in own and ci.name not in self.nts and ("unsafe_hash" in ci.dcopts or ("frozen" in ci.dcopts and "no-eq" not in ci.dcopts)):
        # unsafe_hash=True, or frozen=True with eq: the hash of the tuple of the fields that
        # field(hash=True) names, or whose hash is None and that compare (CPython's _hash_add)
        hs = [x for x in self.dc_fields(ci) if x in ci.fopts and ("hash" in ci.fopts[x] or ("no-hash" not in ci.fopts[x] and "no-compare" not in ci.fopts[x]))]
        hs = [x for x in self.dc_fields(ci) if x not in ci.fopts or x in hs]
        tup = mk("tuple", "", line, [mk("attr", x, line, [me]) for x in hs])
        self.synth(ci, "__hash__", "int", [mk("return", "", line, [mk("call", "", line, [mk("name", "__pys_hash", line, []), tup])])])
    for m in ["__lt__", "__le__", "__gt__", "__ge__"] if "order" in ci.dcopts else []:
        if m in own:
            self.err(f"Cannot overwrite attribute {m} in class {short(ci.name)} Consider using functools.total_ordering")
        op = {"__lt__": "<", "__le__": "<=", "__gt__": ">", "__ge__": ">="}[m]
        mine = mk("tuple", "", line, [mk("attr", x, line, [me]) for x in cmps])
        theirs = mk("tuple", "", line, [mk("attr", x, line, [other]) for x in cmps])
        msg = mk("str", f"'{op}' not supported between instances of '{short(ci.name)}' and 'NoneType'", line, [])
        bad = mk("block", "", line, [mk("raise", "", line, [mk("call", "", line, [mk("name", "TypeError", line, []), msg])])])
        self.synth(ci, m, "bool", [mk("if", "", line, [isnone, bad, mk("block", "", line, [])]), mk("return", "", line, [mk("cmp", op, line, [mine, theirs])])])

def gen_scan_fields(self, ci: ClassInfo, f: FnInfo, body: list[Node], known: dict[str, bool]) -> None:
    # fields are the attributes assigned on self inside __init__; after a guard that exits where
    # a parameter is not callable (known), the parameter's type decides its isinstance() tests,
    # and only the branch that runs gives fields their types
    for st in body:
        self.line = st.line
        k = st.kind
        if k == "if" and self.callable_guard(st, f) != "":
            known[self.callable_guard(st, f)] = True
        x = st.kids[0] if k == "if" else st
        neg = x.kind == "unary" and x.s == "not"
        x = x.kids[0] if neg else x
        if k == "if" and x.kind == "call" and len(x.kids) == 3 and x.kids[0].kind == "name" and x.kids[0].s == "isinstance" and x.kids[1].kind == "name" and x.kids[1].s in known:
            r = self.isinst(f.ptypes[f.params.index(x.kids[1].s)], x.kids[2])
            r = 1 if r == -2 else 0 if r == -3 else r
            if r >= 0:
                self.scan_fields(ci, f, st.kids[1].kids if (r == 1) != neg else st.kids[2].kids, known)
                continue
        if (k == "assign" or k == "annassign") and st.kids[0].kind == "attr" and st.kids[0].kids[0].kind == "name" and st.kids[0].kids[0].s == f.params[0]:
            name = st.kids[0].s
            ms = self.classes[ci.origin].methods if ci.origin != "" else ci.methods  # (a specialization's are declared after its fields)
            if name not in ci.ftypes and not (name in ms and ms[name].prop):  # (a property's setter takes it)
                self.exc_attr(ci, name)
                # (Iterator[T] or Iterable[T] types nothing: the field's is its value's, see tmpl_ann)
                k = "assign" if k == "annassign" and len(st.kids) == 3 and self.iter_item(st.kids[1]) is not None else k
                why = self.ann_problem(st.kids[1], False) if k == "annassign" and ci.mod != "" else ""
                t = "" if why != "" else self.mapping_ann(self.vtype(st.kids[1]), st.kids[-1]) if k == "annassign" and len(st.kids) == 3 else self.vtype(st.kids[1]) if k == "annassign" else self.guess(st.kids[-1], f)
                if t.startswith("!"):
                    why = t[1:]  # (a call of a function Pystachy cannot compile: its error)
                given = t
                t = "" if t == "None" or why != "" else t  # (f() that returns None: a field has a value type)
                if t == "" and why == "" and ci.origin in self.cnts:
                    why = f"field '{name}' of namedtuple {short(ci.name)} given {'None' if given == 'None' else 'a value whose type cannot be inferred'} is not supported (the call that makes an object types its fields)"
                if k == "annassign" and t in ANNTYPES:
                    ci.fann[name] = True  # (annotated float, int or str: what it is given may widen it too, see ann_takes)
                key = self.field_key(ci, name)
                kept_items = self.hint_has("container-items:" + key)
                key = key if kept_items else f"field:{self.stable(ci.name)}.{name}"
                jh = self.hint(key) if k == "assign" or name in ci.fann or kept_items else ""
                if jh != "":
                    t = jh  # (a join's type: as if annotated, see join_hint)
                    why = ""
                if k == "assign":
                    ci.fguess[name] = True  # (inferred, as join_hint may widen it)
                if t == "" and why == "" and k == "assign" and ci.origin not in self.cnts and (self.empty_of(st.kids[-1]) != "" or none_display(st.kids[-1]) == "list" or none_comp(st.kids[-1])):
                    # an empty container, or a list of None items, so far: the first fill that the
                    # program compiles gives it its type, as it gives a variable's (field_hole_fill)
                    ek = self.empty_of(st.kids[-1])
                    t = "dict[?,?]" if ek == "dict" else f"{ek}[?]" if ek != "" else self.ctype("list", [NONE_ITEM])
                    self.fholes[name] = True
                if t == "" and why == "" and (given == "None" or nonexpr(st.kids[-1])):
                    # None so far: the first value of another type that the program gives it
                    # gives it its type, T | None, as for a variable (see none_field)
                    t = NONEVAR
                    ci.fnone[name] = st.kids[-1]
                if t == "" and why == "" and k == "assign" and ci.origin not in self.cnts:
                    # a value whose syntax shows no type: the first store of the field that the
                    # program compiles, which types its value, gives the field its type
                    # (deferred_field_store)
                    t = FIELDVAR
                    ci.fdeferred[name] = st.kids[-1]
                if t == "" and why == "":
                    why = f"cannot infer the type of field '{name}'; annotate it (self.{name}: T = ...)"
                if t == "" and ci.mod == "":
                    self.err(why)
                if t == "":
                    # an imported module's class: an error only where the program uses it
                    ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
                    t = "int"
                self.add_field(ci, name, t)
            elif name not in ci.ftypes and name + ".setter" in ms and ms[name + ".setter"].cls == (ci.origin if ci.origin != "" else ci.name) and ci.name + "." + name not in self.scanning:
                # self.x = v of property x in __init__ (or in a setter it calls so): the fields
                # its setter assigns too
                g = ms[name + ".setter"]
                if ci.origin != "":
                    # (a specialization's, whose value has the type of v, unless annotated with
                    # no type variable, as its __init__'s parameters have the arguments')
                    h = FnInfo(g.name, g.ll, g.node, ci.name)
                    h.params = g.params
                    h.ptypes = [ci.name, g.ptypes[1] if g.ptypes[1] != "" else self.guess(st.kids[-1], f)]
                    h.acc = g.acc
                    g = h
                # (a chained assignment the setter makes leaves a target to a statement that runs
                # after this one and declares it, as one of this method does: see below)
                at = len(self.scanlater)
                caller: list[Node] = []
                scan_order(f.node.kids[2].kids, caller)
                for x in stmts_after(caller, st):
                    self.scanlater.append(x)
                    self.scanme.append(f.params[0])
                self.scanning[ci.name + "." + name] = True
                try:
                    self.scan_fields(ci, g, g.node.kids[2].kids, {})
                finally:
                    # (also where a compile restarts from a raise in the scan: Rejoin)
                    del self.scanning[ci.name + "." + name]
                    self.scanlater = self.scanlater[:at]
                    self.scanme = self.scanme[:at]
                ci.setscans[name] = True
                self.line = st.line
        if k == "assign" and len(st.kids) > 2:
            # self.a = self.b = v (#757): each target, left to right as CPython stores them,
            # declares its field as self.b = v alone would (the first attribute target is declared
            # above). Fields that one empty container or list of None items would give holes stay
            # untyped: a fill through one would decide the type of the object the other holds too.
            # A property target is no field: its setter takes the value, as for self.b = v alone
            v = st.kids[-1]
            ms = self.classes[ci.origin].methods if ci.origin != "" else ci.methods
            fs = [y.s for y in st.kids[:-1] if y.kind == "attr" and self_target(y, f.params[0]) and not (y.s in ms and ms[y.s].prop)]
            ek = self.empty_of(v) if len(fs) > 1 else ""
            ek = ek if ek != "" or len(fs) < 2 or (none_display(v) != "list" and not none_comp(v)) else "list of None items"
            order: list[Node] = []
            scan_order(f.node.kids[2].kids, order)
            later = stmts_after(order, st)
            for y in st.kids[:-1]:
                mine = y.kind == "attr" and self_target(y, f.params[0]) and y.s in fs
                if y is st.kids[0] and y.kind == "attr" and y.kids[0].kind == "name" and y.kids[0].s == f.params[0]:
                    continue  # (declared above, or its setter scanned there: once, or nested setters would double the scans at each level)
                if mine and y.s in ci.ftypes or y.kind == "name":
                    continue
                if mine and len([x for x in later if declares_field(x, f.params[0], y.s, ms, [])]) > 0:
                    continue  # (left to a later statement of the method that declares it)
                if mine and len([i for i in range(len(self.scanlater)) if declares_field(self.scanlater[i], self.scanme[i], y.s, ms, [])]) > 0:
                    continue  # (or to one that runs after the store whose setter this is)
                if not mine and y.kind == "attr" and self_target(y, f.params[0]) and y.s in ms and ms[y.s].prop and y.s + ".setter" in ms:
                    # (a property target is left unscanned, as on main, where its setter has been
                    # scanned for this class already, or every field that it, or a setter that one
                    # runs, assigns is declared: a target repeated in the chain, or a property that
                    # two targets' setters both assign, would be scanned again at each level of
                    # nested setters, also where a field they assign is never declared. So is one
                    # whose setter assigns a field that such a statement declares: that statement
                    # types the field)
                    owner = ci.origin if ci.origin != "" else ci.name
                    sets: list[str] = []
                    if ms[y.s + ".setter"].cls == owner:
                        setter_fields(ms[y.s + ".setter"], ms, owner, [y.s], sets)
                    undeclared = [n for n in sets if n not in ci.ftypes]
                    if y.s in ci.setscans or len(undeclared) == 0 or len([n for n in undeclared if len([x for x in later if declares_field(x, f.params[0], n, ms, [])]) > 0 or len([i for i in range(len(self.scanlater)) if declares_field(self.scanlater[i], self.scanme[i], n, ms, [])]) > 0]) > 0:
                        continue
                if mine and ek != "":
                    ns = ", ".join(["'" + n + "'" for n in fs[:-1]]) + " and '" + fs[-1] + "'"
                    why = f"cannot infer the types of fields {ns}, which a chained assignment gives one empty {ek}; annotate them (self.{y.s}: T = ...)"
                    if ci.mod == "":
                        self.err(why)
                    ci.bad = ci.bad if ci.bad != "" else f"class {shown(ci.name)} is not supported: {why}"
                    continue
                at = len(self.scanlater)
                for x in later:
                    self.scanlater.append(x)
                    self.scanme.append(f.params[0])
                try:
                    self.scan_fields(ci, f, [Node("assign", "", st.line, [y, v])], known)
                finally:
                    self.scanlater = self.scanlater[:at]
                    self.scanme = self.scanme[:at]
                self.line = st.line
        if k == "assign" and len(st.kids) == 2 and (st.kids[0].kind == "tuple" or st.kids[0].kind == "list") and self_target(st.kids[0], f.params[0]):
            # self.a, self.b = v: fields typed by the items of v, all of whose types come first
            # (CPython evaluates v before it assigns the targets)
            xs: list[Node] = []
            ts: list[str] = []
            self.target_types(f, st.kids[0], st.kids[1], "", xs, ts)
            for i in range(len(xs)):
                self.scan_target(ci, f, xs[i], ts[i])
        for kid in st.kids:
            if kid.kind == "block":
                self.scan_fields(ci, f, kid.kids, known)
            elif kid.kind == "except":
                self.scan_fields(ci, f, kid.kids[1].kids, known)

def scan_order(body: list[Node], out: list[Node]) -> None:
    # the statements of body, nested ones included, in the order scan_fields visits them
    for st in body:
        out.append(st)
        for kid in st.kids:
            if kid.kind == "block":
                scan_order(kid.kids, out)
            elif kid.kind == "except":
                scan_order(kid.kids[1].kids, out)

def stmts_after(order: list[Node], st: Node) -> list[Node]:
    # the statements of order that follow st (none if st, a statement made up, is not one)
    at = [i for i in range(len(order)) if order[i] is st]
    return order[at[0] + 1:] if len(at) > 0 else []

def declares_field(st: Node, me: str, name: str, ms: dict[str, FnInfo], seen: list[str]) -> bool:
    # does statement st declare field name of me as scan_fields reads it: me.name = v, alone,
    # chained or in a tuple target, me.name: T = v, or me.p = v of a property whose setter does.
    # seen: the properties whose setters this search has entered, each once (one searched
    # already declares no name, or the search would have ended), or setters that each store
    # through the next property twice would double the search at each level
    xs = st.kids[:-1] if st.kind == "assign" else st.kids[:1] if st.kind == "annassign" else []
    for x in xs:
        if attr_named(x, me, name):
            return True
        if x.kind == "attr" and x.kids[0].kind == "name" and x.kids[0].s == me and x.s in ms and ms[x.s].prop and x.s + ".setter" in ms and x.s not in seen:
            seen.append(x.s)
            g = ms[x.s + ".setter"]
            body: list[Node] = []
            scan_order(g.node.kids[2].kids, body)
            if len(g.params) > 0:
                for y in body:
                    if declares_field(y, g.params[0], name, ms, seen):
                        return True
    return False

def setter_fields(g: FnInfo, ms: dict[str, FnInfo], owner: str, seen: list[str], out: list[str]) -> None:
    # the fields that setter g assigns, me.x = v or me.x: T = v among its statements (nested
    # ones too, and in tuple or list targets), and those that the setters of the properties it
    # assigns assign where class owner defines them, as scan_fields scans them: each setter once
    # (seen: the properties visited)
    if len(g.params) == 0:
        return
    me = g.params[0]
    body: list[Node] = []
    scan_order(g.node.kids[2].kids, body)
    for st in body:
        xs = st.kids[:-1] if st.kind == "assign" else st.kids[:1] if st.kind == "annassign" else []
        ys: list[Node] = []
        for x in xs:
            target_attrs(x, ys)
        for y in ys:
            if y.kids[0].kind != "name" or y.kids[0].s != me:
                continue
            if y.s in ms and ms[y.s].prop:
                if y.s + ".setter" in ms and ms[y.s + ".setter"].cls == owner and y.s not in seen:
                    seen.append(y.s)
                    setter_fields(ms[y.s + ".setter"], ms, owner, seen, out)
            elif y.s not in out:
                out.append(y.s)

def target_attrs(x: Node, out: list[Node]) -> None:
    # the attribute targets of assignment target x: x itself, or those of tuple or list target x
    if x.kind == "attr":
        out.append(x)
    elif x.kind == "tuple" or x.kind == "list":
        for y in x.kids:
            target_attrs(y, out)

def attr_named(x: Node, me: str, name: str) -> bool:
    # is assignment target x, or a target of tuple or list target x, me.name
    if x.kind == "attr":
        return x.s == name and x.kids[0].kind == "name" and x.kids[0].s == me
    return (x.kind == "tuple" or x.kind == "list") and len([y for y in x.kids if attr_named(y, me, name)]) > 0

def self_target(x: Node, me: str) -> bool:
    # is assignment target x, or a target of tuple or list target x, an attribute of me
    if x.kind == "attr":
        return x.kids[0].kind == "name" and x.kids[0].s == me
    return (x.kind == "tuple" or x.kind == "list") and len([y for y in x.kids if self_target(y, me)]) > 0

def gen_target_types(self, f: FnInfo, x: Node, v: Node | None, t: str, out: list[Node], types: list[str]) -> None:
    # the targets in assignment target x, a tuple or list target, also nested, that take an item
    # of value v (or, where v is None, of a value of type t), and the types of their items as
    # guess infers them ("" where it cannot): a display's items one by one, a tuple's items by
    # their positions, another iterable's all alike; none for a starred target
    if x.kind != "tuple" and x.kind != "list":
        out.append(x)
        types.append(self.guess(v, f) if v is not None and x.kind == "attr" else t if v is None else "")
        return
    if len([y for y in x.kids if y.kind == "starred"]) > 0:
        return
    if v is not None and (v.kind == "tuple" or v.kind == "list") and len(v.kids) == len(x.kids) and len([y for y in v.kids if y.kind == "starred"]) == 0:
        for i in range(len(x.kids)):
            self.target_types(f, x.kids[i], v.kids[i], "", out, types)
        return
    t = self.guess(v, f) if v is not None else t
    ts = targs(t) if is_tuple(t) else []
    et = "int" if t == RANGEC else self.iter_elem(t)
    for i in range(len(x.kids)):
        self.target_types(f, x.kids[i], None, (ts[i] if len(ts) == len(x.kids) else "") if is_tuple(t) else et, out, types)

def plain_binds(body: list[Node], me: str, name: str) -> bool:
    # does a statement of body, or of a block in it as scan_fields reads them, assign me.name
    # alone (me.name = v, me.name: T = v, me.name: T), not as an item of a tuple or list target
    for st in body:
        if (st.kind == "assign" or st.kind == "annassign") and st.kids[0].kind == "attr" and st.kids[0].s == name and st.kids[0].kids[0].kind == "name" and st.kids[0].kids[0].s == me:
            return True
        for kid in st.kids:
            if kid.kind == "block" and plain_binds(kid.kids, me, name):
                return True
            if kid.kind == "except" and plain_binds(kid.kids[1].kids, me, name):
                return True
    return False

def gen_scan_target(self, ci: ClassInfo, f: FnInfo, x: Node, t: str) -> None:
    # a target x = self.k of a tuple or list target in __init__ (scan_fields), whose item has
    # type t (target_types): a field k of type t, unless an earlier statement gave k its type,
    # or a statement of a method of the class assigns self.k alone, whose value then types k
    # wherever it is, as before tuple targets typed fields: an A first and a base class's object later keep
    # the field the base's type, a named function first and a Callable later the Callable's.
    # Where t is unknown (None, or an item guess cannot type), k is left to a later self.k = v,
    # with no error here, as it was
    ms = self.classes[ci.origin].methods if ci.origin != "" else ci.methods
    if x.kind != "attr" or x.kids[0].kind != "name" or x.kids[0].s != f.params[0] or x.s in ci.ftypes or (x.s in ms and ms[x.s].prop):
        return
    for g in list(ms.values()) + [f]:
        # (a statement of any method of the class: __init__ may run a property's setter that
        # assigns the field alone, or the tuple target be in that setter, scan_fields)
        if g.node is not None and g.node.kind == "def" and len(g.params) > 0 and plain_binds(g.node.kids[2].kids, g.params[0], x.s):
            return
    jh = self.hint(f"field:{self.stable(ci.name)}.{x.s}")
    t = jh if jh != "" else t  # (a join's type: as if annotated, see join_hint)
    if t != "" and t != "None" and t != NONEVAR and not t.startswith("!") and "?" not in t and ci.origin not in self.cnts:
        ci.fguess[x.s] = True  # (inferred, as join_hint may widen it)
        self.add_field(ci, x.s, t)

LATEHOOKS = ["__getattr__", "__getattribute__", "__setattr__", "__delattr__"]


def gen_late_fields(self, ci: ClassInfo) -> None:
    # the fields that a method other than __init__ assigns first, self.x = v among its own
    # statements, which CPython's object has once that method runs: declared as __init__'s are
    # (scan_fields), and flagged, as __init__ leaves them unassigned (fl_fields), so that a read
    # before the first assignment raises AttributeError. Until the program compiles a store of
    # one (late_store), a reflection that asks whether an object has it (hasattr(), getattr()
    # with a default, dir(), vars()) reads it as absent, as for an attribute no code assigns,
    # which no store compiled after that may contradict (late_absent). Only for an ordinary class
    # of the program outside a hierarchy whose objects keep their attributes in their fields
    t = self.classes[ci.origin] if ci.origin != "" else ci
    if t.exc != "" or self.is_dc(t.name) or t.name in self.nts or t.name in self.cnts or t.name in self.tparams:
        return
    if ci.specnamed or "<factory>(" in ci.speckey or self.dyn_policy(t.node.line) or t.node.line in ENUMCLASSES:
        return
    if t.slotlimit or len(t.slots) > 0 or t.hook != "" or len([m for m in LATEHOOKS if m in t.methods]) > 0:
        return
    if t.base != "" or ci.base != "" or len(t.roles) > 0 or t.name in self.tbases:
        return
    for c in self.classes.values():
        if c.base == t.name or c.base == ci.name or t.name in c.roles or self.tbases.get(c.name, "") == t.name:
            return
    fs: list[FnInfo] = []
    sts: list[Node] = []
    for d in t.node.kids[0].kids:
        if d.kind != "def" or d.s in ["__init__", "__new__", "__init_subclass__", "__class_getitem__"] or d.s not in ci.methods:
            continue
        f = ci.methods[d.s]
        if f.node is not d or f.cls != ci.name or not takes_self(f) or f.prop or len(f.params) == 0 or late_rebinds(d.kids[2].kids, f.params[0]):
            continue
        mine: list[Node] = []
        late_stores(d.kids[2].kids, f.params[0], mine)
        for st in mine:
            fs.append(f)
            sts.append(st)
    # (typed by their syntax, as a class's that no template makes, with no code compiled for
    # them: a helper's or a template's value leaves its field to the first store compiled,
    # deferred_field_store, as a method that the program never calls compiles nothing)
    was = self.compiling
    self.compiling = False
    try:
        for known in [True, False]:
            # (the stores whose values show their types first: a parameter's, one store of
            # several, leaves the field's type to the first store compiled, deferred_field_store)
            for i in range(len(sts)):
                f = fs[i]
                st = sts[i]
                # (a store whose annotation names a class template's specialization that no code has
                # made yet, Box[int], makes none, as a method that the program never calls makes
                # nothing: its field is left to the store, when compiled, as a helper's value is)
                unmade = False
                self.lazyspec = True
                try:
                    if st.kind == "annassign" and self.ann_problem(st.kids[1], False) != "":
                        st = mk("assign", "", st.line, [st.kids[0], st.kids[2]])  # (an annotation Pystachy cannot read: its store's error, if compiled)
                    g = self.guess(st.kids[-1], f)
                except Unmade:
                    st = mk("assign", "", st.line, [st.kids[0], st.kids[-1]])
                    g = "!"
                    unmade = True
                finally:
                    self.lazyspec = False
                if known != (st.kind == "annassign" or (g != "" and not g.startswith("!") and g != "None" and "?" not in g)):
                    continue
                names: list[str] = []
                for tg in st.kids[:1] if st.kind == "annassign" else st.kids[:-1]:
                    late_targets(tg, f.params[0], names)
                if len([x for x in names if x in t.methods or (x.startswith("__") and x.endswith("__"))]) > 0:
                    continue  # (a property's, whose setter the store runs, or a method's name)
                had = [x for x in names if x in ci.ftypes]
                if g.startswith("!"):
                    for nm in names:
                        if nm not in ci.ftypes:
                            if not unmade:
                                ci.fguess[nm] = True  # (an annotation's type is no guess, as scan_fields has it)
                            self.add_field(ci, nm, FIELDVAR)  # (a value of a call Pystachy cannot compile: its store's error, if compiled)
                else:
                    self.lazyspec = True
                    try:
                        self.scan_fields(ci, f, [st], {})
                    except Unmade:
                        for nm in names:
                            if nm not in ci.ftypes:
                                self.add_field(ci, nm, FIELDVAR)  # (x: dict[K, V] = Counter(): see above)
                    finally:
                        self.lazyspec = False
                for nm in names:
                    if nm in ci.ftypes and nm not in had and nm not in ci.flate:
                        ci.flate[nm] = ""
    finally:
        self.compiling = was


def late_stores(ns: list[Node], me: str, out: list[Node]) -> None:
    # the assignments self.x = v (also through a tuple or list target) and self.x: T = v among
    # statements ns, but those of the functions and classes they define
    for st in ns:
        if st.kind == "def" or st.kind == "lambda" or st.kind == "class" or st.kind == "subclass":
            continue
        if st.kind == "assign" and len([x for x in st.kids[:-1] if self_target(x, me)]) > 0:
            out.append(st)
        elif st.kind == "annassign" and len(st.kids) == 3 and self_target(st.kids[0], me):
            out.append(st)
        for k in st.kids:
            if k.kind == "block":
                late_stores(k.kids, me, out)
            elif k.kind == "except":
                late_stores(k.kids[1].kids, me, out)


def late_targets(x: Node, me: str, out: list[str]) -> None:
    if x.kind == "attr" and x.kids[0].kind == "name" and x.kids[0].s == me:
        out.append(x.s)
    elif x.kind == "tuple" or x.kind == "list":
        for k in x.kids:
            late_targets(k, me, out)


def late_rebinds(ns: list[Node], me: str) -> bool:
    # does a statement of ns (but of a function or class it defines) bind name me
    for st in ns:
        if st.kind == "def" or st.kind == "lambda" or st.kind == "class" or st.kind == "subclass":
            if st.s == me:
                return True
            continue
        if (st.kind == "assign" or st.kind == "annassign" or st.kind == "augassign" or st.kind == "for") and mentions_name(st.kids[0] if st.kind != "assign" else mk("tuple", "", st.line, st.kids[:-1]), me):
            return True
        if st.kind == "withitem" and len(st.kids) == 2 and mentions_name(st.kids[1], me):
            return True
        if late_rebinds(st.kids, me):
            return True
    return False


def mentions_name(x: Node, me: str) -> bool:
    # is me among the names target x binds
    if x.kind == "name":
        return x.s == me
    return (x.kind == "tuple" or x.kind == "list" or x.kind == "starred") and len([k for k in x.kids if mentions_name(k, me)]) > 0


def gen_late_absent(self, ci: ClassInfo, name: str) -> bool:
    # is field name of class ci one that a method other than __init__ assigns first, of which
    # the program has compiled no store (late_fields): a reflection reads it as absent then, and
    # it stays so (logged, late_state), so that no store compiled later contradicts that read.
    # The methods of the class that assign it and that the program compiles whether called or
    # not (not generic: no parameter or result whose type a call decides) are compiled first, but
    # an imported module's, which are compiled only where the program calls them
    if name not in ci.flate or ci.flate[name] == "s":
        return False
    key = "late " + ci.name + "." + name
    if ci.flate[name] == "" and ci.origin == "" and ci.mod == "" and key not in self.fieldbusy:
        self.fieldbusy[key] = True
        for m in list(ci.methods.values()):
            if ci.flate[name] != "":
                break
            if m.cls != ci.name or m.generic or m.bad != "" or m.ll in self.compiled or m.node.kind != "def" or not takes_self(m) or m.prop or len(m.params) == 0:
                continue
            sts: list[Node] = []
            late_stores(m.node.kids[2].kids, m.params[0], sts)
            names: list[str] = []
            for st in sts:
                for tg in st.kids[:1] if st.kind == "annassign" else st.kids[:-1]:
                    late_targets(tg, m.params[0], names)
            if name not in names or self.unready(m.node.kids[2], m.mod, {}):
                continue
            self.making.append(f"compiling {short(ci.name)}.{m.name}() for field '{name}' at {where(self.line)}")
            fr = self.save()
            self.nonecmp = False
            self.modlevel = False
            self.lenient = False
            self.function(m, m.node.kids[2].kids)
            self.restore(fr)
            self.making.pop()
        del self.fieldbusy[key]
    if ci.flate[name] == "s":
        return False
    if ci.flate[name] == "":
        self.late_state(ci, name, where(self.line))
    return True


def gen_late_store(self, ci: ClassInfo, name: str) -> None:
    # a store of field name of class ci, a late field (late_fields), compiled here
    if name not in ci.flate or ci.flate[name] == "s":
        return
    if ci.flate[name] != "":
        self.err(f"'{shown(ci.name)}' object has no attribute '{name}' (a reflection at {ci.flate[name]} read it as absent, before any store of it: declare it in the class body, {name}: T)")
    self.late_state(ci, name, "s")


def gen_late_state(self, ci: ClassInfo, name: str, state: str) -> None:
    self.latelog_ci.append(ci)
    self.latelog_key.append(name)
    self.latelog_old.append(ci.flate[name])
    ci.flate[name] = state


def gen_guess_args(self, init: FnInfo, args: list[Node], f: FnInfo) -> list[str]:
    # the types of the arguments (but self) that the call of class template __init__ init with
    # args passes, as guess infers them ([] for none); ["!"] where it cannot (a keyword or
    # star argument, *args, a type it cannot infer)
    ts: list[str] = []
    if (init.vararg >= 0 or init.kwarg >= 0) and init.vartup == "":
        return self.guess_varargs(init, args, f)
    if init.vararg >= 0 or init.kwarg >= 0 or len(args) > len(init.params) - 1:
        return ["!"]
    for i in range(1, len(init.params)):
        if i - 1 < len(args):
            a = args[i - 1]
            if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar":
                return ["!"]
            t = self.guess(a, f)
        elif init.defaults[i].kind == "noann":
            return ["!"]
        else:
            t = "None" if init.defaults[i].kind == "None" else self.guess(init.defaults[i], FnInfo("", "", init.node, ""))
        if t == "" or t.startswith("!"):
            return ["!"]
        ts.append(t)
    return ts

def gen_guess_varargs(self, init: FnInfo, args: list[Node], f: FnInfo) -> list[str]:
    # guess_args for an __init__ that takes *args or **kwargs: the types call_fn binds, the extra
    # positional arguments' a tuple, the extra keyword arguments' a record (kw[...])
    np = len(init.params)
    ts = [""] * (np - 1)
    extra: list[str] = []
    names: list[str] = []
    types: list[str] = []
    pos = 1
    for a in args:
        if a.kind == "starred" or a.kind == "dstar":
            return ["!"]
        t = self.guess(a.kids[0] if a.kind == "kw" else a, f)
        if t == "" or t.startswith("!"):
            return ["!"]
        if a.kind == "kw":
            j = init.params.index(a.s) if a.s in init.params else -1
            if init.kwarg >= 0 and (j < 0 or j < init.posonly or j == init.kwarg or j == init.vararg):
                if a.s in names:
                    return ["!"]
                names.append(a.s)
                types.append(init.kwelem if init.kwelem != "" else t)
            elif j < 1 or ts[j - 1] != "":
                return ["!"]
            else:
                ts[j - 1] = t
        elif init.vararg >= 0 and pos >= init.vararg:
            extra.append(init.varelem if init.varelem != "" else t)
        elif pos >= np or pos == init.kwarg or (init.npos >= 0 and pos >= init.npos):
            return ["!"]
        else:
            ts[pos - 1] = t
            pos += 1
    for i in range(1, np):
        if i == init.vararg:
            ts[i - 1] = self.ctype("tuple", extra)
        elif i == init.kwarg:
            ts[i - 1] = "kw[" + ",".join([names[j] + ":" + types[j] for j in range(len(names))]) + "]"
        elif ts[i - 1] == "" and init.defaults[i].kind == "noann":
            return ["!"]
        elif ts[i - 1] == "":
            t = "None" if init.defaults[i].kind == "None" else self.guess(init.defaults[i], FnInfo("", "", init.node, ""))
            if t == "" or t.startswith("!"):
                return ["!"]
            ts[i - 1] = t
    return ts

def guess_scope(f: FnInfo) -> list[Node]:
    # the statements whose bindings hide a function from gen_guess: those of the function f, or
    # of the class body whose attribute declare_fields types (f.node is then the class's node),
    # or of a module's code (the block, for a global's value: see gen_guess)
    return f.node.kids[0].kids if f.node.kind == "class" else f.node.kids if f.node.kind == "block" else f.node.kids[2].kids


def attr_root(e: Node) -> Node:
    # what attribute chain e (a.b.c) reads its first attribute of: a's node (a call's, ...)
    while e.kind == "attr":
        e = e.kids[0]
    return e


def reads_stream_text(self, call: Node, f: FnInfo) -> bool:
    # Follow only methods with a fixed str result, back to an unrebound text-stream parameter.
    while call.kind == "call" and call.kids[0].kind == "attr":
        method = call.kids[0]
        source = method.kids[0]
        if source.kind == "name":
            if source.s not in f.params or not METHODS.get("file." + method.s, "").startswith("str:"):
                return False
            t = f.ptypes[f.params.index(source.s)]
            if t != "file" and not (self.reference_union(t) and t == text_stream_type(self)):
                return False
            rebound: dict[str, bool] = {}
            local_names(guess_scope(f), rebound)
            return source.s not in rebound
        if not METHODS.get("str." + method.s, "").startswith("str:"):
            return False
        call = source
    return False


def gen_guess(self, e: Node, f: FnInfo) -> str:
    k = e.kind
    if k == "int" or k == "float" or k == "str" or k == "bytes":
        return k
    if k == "complex" and COMPLEXC in self.classes:
        return COMPLEXC
    if k == "True" or k == "False":
        return "bool"
    if k == "fstr" or (k == "call" and literal_format(e.kids[0])):
        return "str"
    if (k == "call" and e.kids[0].kind == "attr" and (e.kids[0].s == "format" or e.kids[0].s == "format_map")) or (k == "binop" and e.s == "%"):
        # ("...".format(...), FMT.format(...), str.format(FMT, ...) and FMT % x of a module's
        # FMT = "...")
        o = e.kids[0].kids[0] if k == "call" else e.kids[0]
        if k == "call" and o.kind == "name" and o.s == "str" and not self.bound("str") and len(e.kids) > 1:
            o = e.kids[1]
        if o.kind == "str" or (o.kind == "name" and o.s in self.strglobals and o.s not in f.params):
            return "str"
    if k == "unary" and e.s != "not":
        t = self.guess(e.kids[0], f)
        if e.s == "-" and (t == "int" or t == "bool") and self.int_policy(e.line):
            return BIG  # (as unary() computes it in a module whose ints promote: bigints.py)
        # (-True is -1, as unary() computes it; -o is what o.__neg__ returns, unknown as for o + o,
        # but a complex number's: complex_arith)
        if t == COMPLEXC and e.s != "~":
            return t
        return "int" if t == "bool" else "" if t in self.classes and UNARY[e.s] in self.classes[t].methods else t
    if k == "name" and e.s in self.guessvars and self.guessowner[e.s] is f:
        # (a variable of a comprehension of f: an item of its iterable, see below; not of another
        # function, whose fields or instance the comprehension's element may need guessed)
        return self.guessvars[e.s]
    if k == "name" and e.s in f.params:
        t = f.ptypes[f.params.index(e.s)]
        if t == "" and takes_self(f) and e.s == f.params[0] and self.classes[f.cls].tag != 0:
            return f.cls  # field inference precedes specialization of the concrete receiver
        return t if t != "" or f.bad == "" else "!" + f.bad  # (a parameter whose annotation failed)
    if k == "name" and e.s in self.globanns:
        # a module global that one annotated assignment binds (x: T = v, also x: Final[T] = v:
        # analysis.module_anns), unless a local of the function has its name: T
        shadows: dict[str, bool] = {}
        if f.name != "<module>":
            local_names(guess_scope(f), shadows)  # (a module's own names are its globals)
        decl = self.globanns[e.s]
        decl = decl.kids[1] if decl.kind == "index" and self.typing_ref(decl.kids[0]) == "Final" else decl
        t = self.ann(decl) if e.s not in shadows and self.ann_problem(decl, False) == "" else ""
        if t != "" and not t.startswith("!"):
            return t  # (else as for any other name, with no error here: TABLE: TypeAlias = ...)
    if k == "index":
        # x[i] of a dict, a list or a str x: a value of the dict, an item of the list, a str
        t = self.guess(e.kids[0], f)
        if is_dict(t):
            return targs(t)[1]
        if is_list(t):
            return targs(t)[0]
        return "str" if t == "str" else ""  # (else unknown, as before: no new error here)
    if k == "name" and (e.s in self.funcs or (e.s in PYBUILTINS and e.s[0].islower() and not self.bound(e.s))):
        # a function, which the field then holds (unless a local of the method has its name)
        asg: dict[str, bool] = {}
        local_names(guess_scope(f), asg)
        if e.s not in asg:
            return f"fn[f:{e.s}]" if e.s in self.funcs else f"fn[b:{e.s}]"
    if k == "name" and ((e.s in self.classes and self.classes[e.s].exc != "") or (is_excname(e.s) and e.s not in self.funcs and e.s not in self.classes and e.s not in self.mvars)):
        # an exception class: its class object (unless a local of the method has its name)
        asg = {}
        local_names(guess_scope(f), asg)
        if e.s not in asg:
            return "exctype"
    if k == "name" and self.class_value_named(e.s) and (not self.dyn_policy(e.line) or self.class_value_static(e.s, f.mod, e.line)):
        # an ordinary class: its class object (unless a local of the method has its name)
        asg = {}
        local_names(guess_scope(f), asg)
        if e.s not in asg:
            return "type[object]" if enum_meta(self, e.s) else "type[" + e.s + "]"  # (lib's EnumType: class_value)
    if k == "name" and e.s in self.classes and self.classes[e.s].node.line in ENUMCLASSES and (self.compiling or f.node.kind == "class"):
        # an enum class: its EnumType object (a _FlagType's, of a flag class), which its module
        # binds after the class statement (Loader's enum_classes), of the specialization of
        # lib/enum.py's class template that that call's arguments pick: the class's name, its
        # members, by name (and a flag's by value, its masks and its boundary). A class attribute
        # needs that same specialization during field declaration. Its value is loaded later,
        # when the class body runs. In a method, wait for the compilation of its specialization
        # (stores_enum_class). In either scope a local binding can hide the class name.
        asg = {}
        local_names(guess_scope(f), asg)
        g = e.s[: e.s.rfind("$") + 1] + "_pys_enum_" + short(e.s)
        v = self.globvalues[g] if g in self.globvalues else mk("pass", "", e.line, [])
        tc = v.kids[0].s if v.kind == "call" and len(v.kids) > 0 and v.kids[0].kind == "name" else ""
        if e.s not in asg and (tc == "enum$EnumType" or tc == "enum$_FlagType") and tc in self.tmpl and "__init__" in self.classes[tc].methods:
            ets = ["str", "list[" + e.s + "]", "dict[str," + e.s + "]"]
            if tc == "enum$_FlagType":
                ets = ets + ["dict[int," + e.s + "]", "int", "int", "int", "str"]
            return self.specialize(tc, ets, {}, False, {})
    p = self.imported_ref(e) if k == "name" or k == "attr" else ""
    if p in MODFUNCS or p in FLOATINFO:
        # A builtin function or a numeric sys.float_info field read through an import.
        # A binding in the enclosing scope can shadow the imported name.
        root = e
        while root.kind == "attr":
            root = root.kids[0]
        asg = {}
        local_names(guess_scope(f), asg)
        if root.s not in asg:
            if p in MODFUNCS:
                return f"fn[b:{p}]"
            if root.s not in f.params:
                return self.modattr(p).t  # (a literal float or int, with no emitted operation)
    if k == "name" and e.s in self.globvalues and e.s not in f.params and e.s not in self.guessing:
        # a module global that one assignment binds (a constant: analysis.module_values), or one
        # in each branch that binds it, unless a local of the function has its name: the type of
        # its value (of each, where they agree), typed in its own module's code. Not where that
        # module's ints promote or its values may be Any's, whose types the value's spelling does
        # not give
        asg = {}
        if f.name != "<module>":
            local_names(guess_scope(f), asg)  # (a module's own names are its globals)
        v = self.globvalues[e.s]
        vs = [v]
        if e.s in self.globalts:
            vs = vs + self.globalts[e.s]
        if e.s not in asg and len([x for x in vs if self.int_policy(x.line)]) == 0:
            if len(self.guessing) == 0:
                self.globguess = {}  # (each guess of a constant's value starts afresh: see below)
            if e.s in self.globguess:
                return self.globguess[e.s]
            home = self.globowners[e.s]
            init = FnInfo("<module>", "", home.body, "")
            init.mod = home.name
            self.guessing[e.s] = True  # (a value that reads the global itself: not again)
            cuts = self.guesscuts
            t = ""
            try:
                t = self.guess(v, init)
                for x in vs[1:]:
                    # (bindings in other branches: their type where they agree, else none, but the
                    # error of one that guess finds a call it cannot compile in)
                    tx = self.guess(x, init) if not t.startswith("!") else t
                    t = tx if tx.startswith("!") else t if tx == t else ""
                if not t.startswith("!") and len([x for x in vs if self.dyn_policy(x.line) and mixed_display(self, x, init)]) > 0:
                    t = ""  # (a display that a module opting in to dynamic Any holds as Any values: none)
            finally:
                del self.guessing[e.s]  # (also where an error unwinds to the next pass: Rejoin)
            if self.guesscuts == cuts:
                # (its type wherever the same guess reads it again, as A1 = A0 + A0 reads A0: once
                # per constant, not once per path to it; but not where a recursion was cut, whose
                # type depends on what was being guessed)
                self.globguess[e.s] = t
            return t
    if k == "name" and e.s in self.guessing:
        self.guesscuts += 1  # (a constant whose value reads itself: typed as any other name below)
    # self.k, self.m(...) and self(...) before the names below: self shadows a function, class,
    # import or builtin of its name
    me = f.params[0] if takes_self(f) else ""
    if k == "attr" and e.kids[0].kind == "name" and e.kids[0].s == me:
        ci = self.classes[f.cls]
        if e.s in ci.methods and ci.methods[e.s].prop:
            return ci.methods[e.s].ret
        if e.s not in ci.ftypes and e.s in ci.methods and ci.methods[e.s].deco == "":
            return f"fn[m:{f.cls}.{e.s}]"  # (self.m: the method bound to the object)
        return ci.ftypes[e.s] if e.s in ci.ftypes else hook_type(self, f.cls, e.s)
    if k == "attr" and not (e.kids[0].kind == "name" and e.kids[0].s == me) and attr_root(e).kind == "name" and (attr_root(e).s in f.params or (attr_root(e).s in self.guessvars and self.guessowner[attr_root(e).s] is f)):
        # p.k of a parameter p holding an object (also of a comprehension's variable, or of an
        # attribute of either or of self's: p.j.k, self.j.k): the type of its field k, or what its
        # property k returns (its class's fields are declared first: a class declared later, as a
        # forward reference or a TYPE_CHECKING import names it)
        t = self.guess(e.kids[0], f)
        chain: list[str] = []
        c = t
        while c in self.classes and c not in chain:
            chain.append(c)
            c = self.classes[c].base
        for j in range(len(chain) - 1, -1, -1):
            # (its bases' first, as their declarations order them: class_fields copies a base's
            # slots and fields, so a class whose base is not ready yet waits for its turn)
            if j == len(chain) - 1 or self.classes[chain[j + 1]].fields_ready:
                self.declare_fields(self.classes[chain[j]])
        if t in self.classes and e.s in self.classes[t].ftypes and e.s not in self.classes[t].methods:
            return self.classes[t].ftypes[e.s]
        if t in self.classes and e.s in self.classes[t].methods and self.classes[t].methods[e.s].prop and self.classes[t].methods[e.s].bad == "":
            return self.classes[t].methods[e.s].ret
        if hook_type(self, t, e.s) != "":
            return hook_type(self, t, e.s)
    if k == "dictstar":
        # {**a, **b} of **kwargs records: their record, each name with its last value's type
        names: list[str] = []
        types: list[str] = []
        for x in e.kids:
            t = self.guess(x.kids[0], f) if x.kind == "dstar" else ""
            if not t.startswith("kw["):
                return t if t.startswith("!") else ""
            for j in range(len(kw_names(t))):
                if kw_names(t)[j] in names:
                    types[names.index(kw_names(t)[j])] = kw_types(t)[j]
                else:
                    names.append(kw_names(t)[j])
                    types.append(kw_types(t)[j])
        return "kw[" + ",".join([names[j] + ":" + types[j] for j in range(len(names))]) + "]"
    if k == "attr" and e.kids[0].kind == "name" and e.kids[0].s in self.classes and e.kids[0].s not in f.params and e.kids[0].s not in self.tmpl and e.kids[0].s not in self.nts:
        # C.k of a class C: the type of the class attribute k that its body, or a base's, binds
        # (class_attr reads it), unless a local of the method, or a name of the class body whose
        # attribute this types, has the class's name
        ci = self.classes[e.kids[0].s]
        asg = {}
        local_names(guess_scope(f), asg)
        if e.kids[0].s not in asg and ci.bad == "" and e.s in ci.fdefault and e.s not in ci.methods and "?" not in ci.ftypes.get(e.s, "?"):
            return ci.ftypes[e.s]
    if k == "call" and e.kids[0].kind == "attr" and e.kids[0].kids[0].kind == "name" and e.kids[0].kids[0].s == me:
        ms = self.classes[f.cls].methods
        m = e.kids[0].s
        if m in ms and ms[m].prop:
            return targs(ms[m].ret)[0] if is_callable(ms[m].ret) else ""
        if m in ms and ms[m].bad == "" and ms[m].ret == "" and ms[m].tvret != "" and len([x for x in e.kids[1:] if x.kind == "kw" or x.kind == "starred" or x.kind == "dstar"]) == 0:
            # self.accept(Visitor()) of a method -> T that a visitor's class binds (tv_bound); a
            # static or class method's parameters do not include self
            return self.tv_bound(ms[m], ([f.cls] if ms[m].deco == "" else []) + [self.guess(x, f) for x in e.kids[1:]])
        ft = self.classes[f.cls].ftypes.get(m, "")
        if m not in ms and is_clsval(ft) and clsof(ft) in self.classes and clsof(ft) not in self.tmpl:
            return clsof(ft)  # (self.N(...) of a class attribute that holds a class, as a nested class's: an object of it)
        return "" if m not in ms else ms[m].ret if ms[m].bad == "" else "!" + ms[m].bad
    if k == "call" and e.kids[0].kind == "name" and e.kids[0].s == me:
        ms = self.classes[f.cls].methods  # self(...): self.__call__(...)
        return "" if "__call__" not in ms else ms["__call__"].ret if ms["__call__"].bad == "" else "!" + ms["__call__"].bad
    if k == "call" and len(e.kids) == 2 and (self.imported_ref(e.kids[0]) == "os.fspath" or self.imported_ref(e.kids[0]) == "os.path.normcase") and unopt(self.guess(e.kids[1], f)) == "str":
        return "str"  # (a str path is its own file system path, and its own posixpath normcase())
    if k == "call" and len(e.kids) == 2 and (self.imported_ref(e.kids[0]) == "os.fsdecode" or self.imported_ref(e.kids[0]) == "os.fsencode") and unopt(self.guess(e.kids[1], f)) in ["str", "bytes"]:
        return "str" if self.imported_ref(e.kids[0]) == "os.fsdecode" else "bytes"
    if k == "call" and e.kids[0].kind == "name":
        c = e.kids[0].s
        if c in ["__pys_mpz_from_int", "__pys_mpz_from_str", "__pys_mpz_binop", "__pys_mpz_unary", "__pys_mpz_shift", "__pys_mpz_pow"] and f.mod == "mpz" and lib_source(f.node.line, self.libdir, "mpz.py"):
            return "mpzhandle"
        if c == "__pys_weakref_new" and f.mod == "_weakref" and (len(e.kids) == 2 or len(e.kids) == 3):
            t = self.guess(e.kids[1], f)
            return "weakhandle[" + t + "]" if t != "" and not t.startswith("!") else t
        if c == "__pys_weakref_fired" and f.mod == "_weakref" and len(e.kids) == 1:
            return "opt[callable[None]]"
        if c in self.tmpl:
            # a class template's object: of the specialization its arguments' types pick, once
            # code is being compiled (a specialization compiles its special methods), or while
            # template_bases makes a template hierarchy's specializations before that (tbasing:
            # one made then compiles its special methods later, as one an annotation makes)
            ts: list[str] = self.guess_args(self.classes[c].methods["__init__"], e.kids[1:], f) if self.compiling or self.tbasing > 0 else ["!"]
            lits = self.literal_args(self.classes[c].methods["__init__"], e.kids[1:]) if self.literal_class(c) and "!" not in ts else {}
            return self.specialize(c, ts, {}, False, lits) if "!" not in ts else ""
        if c in self.classes or c in self.unsupported:
            return c if c in self.classes else "!" + self.unsupported[c]
        if c in self.funcs:
            helper = self.funcs[c]
            if helper.bad != "":
                return "!" + helper.bad
            if self.compiling and helper.generic and helper.ret == "" and helper.cls == "" and helper.clo < 0 and helper.vararg < 0 and helper.kwarg < 0 and not helper.extern and not helper.pyexport:
                # A constructor field can keep the return type of an ordinary
                # helper specialized for its known argument types. This compiles
                # the existing template; it neither evaluates source nor guesses
                # the return from one branch of the helper's body.
                assigned: dict[str, bool] = {}
                local_names(guess_scope(f), assigned)
                args = e.kids[1:]
                if c in f.params or c in assigned or len(args) > len(helper.params) or (helper.npos >= 0 and len(args) > helper.npos):
                    return ""
                ts = []
                for i in range(len(helper.params)):
                    if i < len(args):
                        arg = args[i]
                        if arg.kind == "kw" or arg.kind == "starred" or arg.kind == "dstar":
                            return ""
                        t = "None" if arg.kind == "None" else self.guess(arg, f)
                    elif helper.defaults[i].kind == "noann":
                        return ""
                    else:
                        t = helper.dtypes[i]
                        if t == "":
                            t = "None" if helper.defaults[i].kind == "None" else self.guess(helper.defaults[i], FnInfo("", "", helper.node, ""))
                    if t == "" or t.startswith("!"):
                        return ""
                    target = helper.ptypes[i]
                    if target != "" and t != target:
                        if not self.widens(t, target) and not (is_sopt(target) and t == unopt(target)):
                            return ""
                        t = target
                    ts.append(t)
                return self.instance(helper, ts, []).ret
            return helper.ret
        if c == "str" or c == "int" or c == "float" or c == "bool":
            return c
        if c == "range" and RANGEC in self.classes and not self.bound(c):
            return RANGEC  # (where it is a value)
        if c == "object" and OBJECTC in self.classes and not self.bound(c):
            return OBJECTC  # (object(): an object of lib/_pystachy_object.py's class)
        if c == "complex" and COMPLEXC in self.classes and not self.bound(c):
            return COMPLEXC  # (complex(): an object of lib/_pystachy_complex.py's class)
        if c == "len" or c == "ord":
            return "int"
        if c in ["any", "all", "callable", "isinstance", "issubclass", "hasattr"] and not self.bound(c):
            return "bool"  # (whatever their arguments: self.amb = any(t.x for t in ts))
        if c == "input" or c == "repr" or c == "chr" or c == "ascii" or c == "hex" or c == "oct" or c == "bin":
            return "str"
        if c == "open":
            return "file"
        if c == "iter" and len(e.kids) == 2 and not self.bound(c) and self.compiling:
            return self.guess_iter(e.kids[1], f)
        if c == "next" and (len(e.kids) == 2 or len(e.kids) == 3) and not self.bound(c) and self.compiling:
            # (what the iterator's __next__ returns, or a file's line; with a default, both's)
            t = unopt(self.guess(e.kids[1], f))
            r = "str" if t == "file" else self.next_type(t) if self.is_iterator(t) else gelem(t) if is_gen(t) else ""
            return r if r == "" or len(e.kids) == 2 else self.join(r, self.guess(e.kids[2], f))
    if k == "call" and e.kids[0].kind == "attr" and e.kids[0].kids[0].kind == "name" and e.kids[0].kids[0].s in self.classes:
        ms = self.classes[e.kids[0].kids[0].s].methods  # C.m(...): a static or class method
        return ms[e.kids[0].s].ret if e.kids[0].s in ms and ms[e.kids[0].s].deco != "" else ""
    if k == "call" and e.kids[0].kind == "attr" and reads_stream_text(self, e, f):
        return "str"
    if k == "cmp" or (k == "unary" and e.s == "not"):
        return "bool"
    if k == "ifexp" and e.kids[1].kind == "None":
        # None if c else v: v's type or None
        t = self.guess(e.kids[2], f)
        return t if t.startswith("!") else self.optional(t) if t != "" and t != "None" and "?" not in t else ""
    if k == "ifexp":
        return self.guess(e.kids[1], f)
    if k == "boolop":
        # a or b, a and b: one of its operands, so the type both have; for a or b, also a's type
        # without None where b has it or is an empty list or dict display (items or [])
        a = self.guess(e.kids[0], f)
        b = self.guess(e.kids[1], f)
        if a.startswith("!") or b.startswith("!"):
            return a if a.startswith("!") else b
        if a != "" and (a == b or (a == BIG and b == "int")):
            return a  # (an int literal is a promoting int where ints promote: bigints.py)
        if e.s == "or" and is_opt(a):
            other = e.kids[1]
            if unopt(a) == b or (unopt(a) == BIG and b == "int") or (len(other.kids) == 0 and ((other.kind == "list" and is_list(unopt(a))) or (other.kind == "dict" and is_dict(unopt(a))))):
                return unopt(a)
        return ""
    if k == "walrus":
        return self.guess(e.kids[0], f)
    if k == "list" and len(e.kids) > 0:
        t = self.guess(e.kids[0], f)
        return self.ctype("list", [t]) if t != "" and not t.startswith("!") else t
    if k == "listcomp" and e.s == "" and len(e.kids) == 3 and e.kids[1].kind == "name":
        # [v for x in xs]: a list of v's type, where x is an item of xs (a list's, a tuple's, a
        # set's, a str's, a range's, or a dict's key), as guessvars binds it while v is typed
        arg = e.kids[2]
        rng = arg.kind == "call" and arg.kids[0].kind == "name" and arg.kids[0].s == "range" and not self.bound("range")
        t = "list[int]" if rng else self.guess(arg, f)
        et = "int" if t == RANGEC else self.iter_elem(t)
        if t.startswith("!") or et == "" or "?" in et:
            return t if t.startswith("!") else ""
        cv = e.kids[1].s
        had = cv in self.guessvars
        outer = self.guessvars[cv] if had else ""
        outerf = self.guessowner[cv] if had else f
        self.guessvars[cv] = et
        self.guessowner[cv] = f
        vt = ""
        try:
            vt = self.guess(e.kids[0], f)
        finally:
            if had:
                self.guessvars[cv] = outer
                self.guessowner[cv] = outerf
            else:
                del self.guessvars[cv]
                del self.guessowner[cv]
        return vt if vt.startswith("!") else self.ctype("list", [vt]) if vt != "" and vt != "None" and "?" not in vt else ""
    if k == "tuple" and 0 < len(e.kids) <= 9:
        ts = [self.guess(x, f) for x in e.kids if x.kind != "starred"]
        bad = [t for t in ts if t.startswith("!")]
        if len(bad) > 0:
            return bad[0]
        return self.ctype("tuple", ts) if "" not in ts and len(ts) == len(e.kids) else ""
    if k == "set" and len(e.kids) > 0 and len([x for x in e.kids if x.kind == "starred"]) == 0:
        # {a, b, ...}: a set of its items' type, where they all have one (set_display compiles
        # them as items of the first's: items of other types type nothing, so that a class the
        # program does not use is left out as it was, not compiled into an error). A promoting
        # int is an item as a 64-bit int is (ctype narrows it: -3 beside 1, bigints.py)
        t = self.guess(e.kids[0], f)
        if t == "" or t.startswith("!"):
            return t
        for x in e.kids[1:]:
            if narrow_type(self.guess(x, f)) != narrow_type(t):
                return ""
        return self.ctype("set", [t]) if "?" not in t and t != "None" and self.elem_problem(t) == "" else ""
    if k == "dict" and len(e.kids) > 0 and len(e.kids) % 2 == 0:
        kt = self.guess(e.kids[0], f)
        vt = self.guess(e.kids[1], f)
        if kt.startswith("!") or vt.startswith("!"):
            return kt if kt.startswith("!") else vt
        return self.ctype("dict", [kt, vt]) if kt != "" and vt != "" and self.key_problem(kt) == "" else ""
    if k == "call" and e.kids[0].kind == "name" and (e.kids[0].s == "set" or e.kids[0].s == "frozenset") and len(e.kids) == 2 and e.kids[1].kind not in ["kw", "starred", "dstar"] and not self.bound(e.kids[0].s):
        # set(xs), frozenset(xs): a set of the items of a list, tuple, set, string or range, or of
        # a dict's keys, of the type set_new gives it
        arg = e.kids[1]
        rng = arg.kind == "call" and arg.kids[0].kind == "name" and arg.kids[0].s == "range" and not self.bound("range")
        t = "list[int]" if rng else self.guess(arg, f)
        et = "int" if t == RANGEC else self.iter_elem(t)
        if t.startswith("!") or et == "":
            return t if t.startswith("!") else ""
        et = self.none_items(et)
        return self.ctype(e.kids[0].s, [et]) if "?" not in et and self.elem_problem(et) == "" else ""
    if k == "call" and e.kids[0].kind == "name" and (e.kids[0].s == "list" or e.kids[0].s == "sorted") and len(e.kids) == 2 and not self.bound(e.kids[0].s):
        # list(range(n)), list(xs), sorted(xs): a list of the items
        arg = e.kids[1]
        if arg.kind == "call" and arg.kids[0].kind == "name" and arg.kids[0].s == "range" and not self.bound("range"):
            return "list[int]"
        t = self.guess(arg, f)
        return t if is_list(t) or t.startswith("!") else "list[int]" if t == RANGEC else ""
    if k == "call" and e.kids[0].kind == "name" and e.kids[0].s == "tuple" and len(e.kids) == 2 and e.kids[1].kind not in ["kw", "starred", "dstar"] and not self.bound("tuple"):
        # tuple(xs) of a list: a runtime-length tuple of its items, as tuple() makes it (of a
        # string, of its characters; a tuple is itself)
        t = self.guess(e.kids[1], f)
        if t == "str" or (is_list(t) and unopt(elem(t)) != BIG and self.vtuple_holds(elem(t))):
            return self.ctype("vtuple", [elem(t) if is_list(t) else "str"])
        return t if is_vtuple(t) or is_tuple(t) or t.startswith("!") else ""
    if k == "binop":
        a = self.guess(e.kids[0], f)
        b = self.guess(e.kids[1], f)
        if (self.isnum(a) or a == BIG) and (self.isnum(b) or b == BIG) and (a == BIG or b == BIG or (a != "float" and b != "float" and e.s in PROMOTES and self.int_policy(e.line))):
            # (a promoting int, as arith() computes it: bigints.py)
            return "float" if e.s == "/" or a == "float" or b == "float" else BIG
        if self.isnum(a) and self.isnum(b):
            if e.s == "/" or a == "float" or b == "float":
                return "float"
            return "bool" if a == "bool" and b == "bool" and e.s in IOPS else "int"
        if (a == COMPLEXC or b == COMPLEXC) and (a == COMPLEXC or self.isnum(a) or a == BIG) and (b == COMPLEXC or self.isnum(b) or b == BIG) and e.s in ["+", "-", "*", "/", "**"]:
            return COMPLEXC  # (complex_arith's)
        if a == b and (a == "str" or is_list(a)):
            return a
        if e.s == "+" and a.startswith("tuple[") and b.startswith("tuple["):
            return self.ctype("tuple", targs(a) + targs(b))
        if e.s == "*" and (is_list(a) or a == "str") and b in ["int", "bool", BIG]:
            return a  # [n] * n
        if e.s == "*" and (is_list(b) or b == "str") and a in ["int", "bool", BIG]:
            return b
    return ""

def gen_class_reads(self, e: Node, f: FnInfo, t: str) -> bool:
    # is e, a class-body or parameter default of an imported module, made only of constants and
    # of class attributes read through their classes (C.k, as class_attr reads it), alone or in
    # displays whose items guess types alike, and of the type t expected ("": any)? Such a value
    # compiles as guess types it, so default_problem need not refuse it for the class's name (a
    # class is no value, but C.k names none), and its class or function is compiled, not left out
    g = self.guess(e, f) if reads_only(self, e, f) else ""
    return g != "" and not g.startswith("!") and "?" not in g and (t == "" or g == t)

def mixed_display(self, e: Node, f: FnInfo) -> bool:
    # (guess of a constant) does e hold a list, set or dict display whose items (a dict's keys, or
    # its values) guess types differently: one that a module opting in to dynamic Any compiles as
    # a container of Any values, where guess would type it by its first item
    if e.kind == "list" or e.kind == "set" or e.kind == "dict":
        for i in range(len(e.kids)):
            j = i % 2 if e.kind == "dict" else 0
            if i > j and self.guess(e.kids[i], f) != self.guess(e.kids[j], f):
                return True
    for x in e.kids:
        if mixed_display(self, x, f):
            return True
    return False

def reads_only(self, e: Node, f: FnInfo) -> bool:
    # (class_reads) a constant but None, C.k of a class attribute k that class C's body or a
    # base's binds, a tuple of such values, or a list, set or dict display of them whose items
    # (a dict's keys, and its values) all have the type guess gives the first
    if e.kind == "attr":
        c = e.kids[0]
        return c.kind == "name" and c.s in self.classes and c.s not in self.nts and c.s not in self.tmpl and e.s in self.classes[c.s].fdefault and e.s not in self.classes[c.s].methods
    if e.kind != "tuple" and e.kind != "list" and e.kind != "set" and e.kind != "dict":
        return is_const(e) and e.kind != "None" and e.kind != "noann"
    if len(e.kids) == 0:
        return False
    for i in range(len(e.kids)):
        if not reads_only(self, e.kids[i], f):
            return False
        j = i % 2 if e.kind == "dict" else 0
        if e.kind != "tuple" and i > j and self.guess(e.kids[i], f) != self.guess(e.kids[j], f):
            return False
    return True

def gen_guess_iter(self, a: Node, f: FnInfo) -> str:
    # the type of iter(a) (guess, see iter_): a file itself, an object's iterator object, or the
    # specialization of lib/_pystachy_iterators.py's class for a builtin container
    if a.kind == "call" and a.kids[0].kind == "name" and a.kids[0].s == "range" and not self.bound("range"):
        c = ITERS + "$range_iterator"
        return self.specialize(c, ["int", "int", "int"], {}, False, {}) if c in self.tmpl else ""
    m = a.kids[0].s if a.kind == "call" and len(a.kids) == 1 and a.kids[0].kind == "attr" else ""
    t = unopt(self.guess(a.kids[0].kids[0] if m == "keys" or m == "values" or m == "items" else a, f))
    name = ""
    if t.startswith("!") or t == "file" or is_gen(t):
        return t
    if t == RANGEC and m == "":
        c = ITERS + "$range_iterator"
        return self.specialize(c, ["int", "int", "int"], {}, False, {}) if c in self.tmpl else ""
    if is_dict(t) and (m == "keys" or m == "values" or m == "items"):
        name = "dict_keyiterator" if m == "keys" else "dict_valueiterator" if m == "values" else "dict_itemiterator"
    elif m == "keys" or m == "values" or m == "items":
        return ""
    elif t in self.classes and t not in self.nts and "__iter__" in self.classes[t].methods:
        it = self.classes[t].methods["__iter__"]
        if it.iters and it.bad == "":
            name = "list_iterator"
            t = it.ret
        else:
            r = self.instance(it, [t], []).ret if it.bad == "" and it.generic and it.ret == "" else it.ret
            return r if it.bad == "" and (self.is_iterator(r) or is_gen(r)) else ""
    elif is_list(t):
        name = "list_iterator"
    elif t == "str":
        name = "str_ascii_iterator"
    elif is_tuple(t) and t != "tuple[]" and len([x for x in targs(t) if x != targs(t)[0]]) == 0:
        name = "tuple_iterator"
        t = self.ctype("list", [targs(t)[0]])
    elif is_dict(t):
        name = "dict_keyiterator"
    elif is_set(t):
        name = "set_iterator"
    c = ITERS + "$" + name
    return self.specialize(c, [t], {}, False, {}) if name != "" and c in self.tmpl else ""

def gen_field_root(self, ci: ClassInfo, name: str) -> ClassInfo:
    # the class that declares field name of class ci: ci, or the base it inherits the field from
    while ci.base in self.classes and name in self.classes[ci.base].ftypes:
        ci = self.classes[ci.base]
    return ci

def type_words(t: str) -> list[str]:
    # the words of type t, its constructors' and classes' names (list, Box-1), split at its
    # brackets, commas, bars and spaces
    out: list[str] = []
    w = ""
    for ch in t:
        if ch == "[" or ch == "]" or ch == "," or ch == "|" or ch == " ":
            if w != "":
                out.append(w)
            w = ""
        else:
            w += ch
    if w != "":
        out.append(w)
    return out

def gen_holds_union(self, t: str, seen: list[str]) -> bool:
    # does type t hold a union anywhere: itself or its parts, or a field of a class template's
    # specialization it names (Box-1, whose value field a call Box(x) of narrowed x types A | B)
    if "union[" in t:
        return True
    for c in type_words(t):
        if c in self.classes and self.classes[c].origin != "" and c not in seen:
            seen.append(c)
            for ft in self.classes[c].ftypes.values():
                if self.holds_union(ft, seen):
                    return True
    return False

def gen_refine_field(self, ci: ClassInfo, name: str, t: str) -> None:
    # field name of class ci, which only None has been given so far (NONEVAR), holds a t from
    # here on: so does the field of the class that declares it and of each class deriving from
    # that one, whose objects begin with its fields. Its stores of None compiled so far store a
    # null pointer, which t's None is too (see optional)
    if self.xtry.startswith("narrow:") and self.holds_union(t, []):
        # (a union isinstance(x, (A, B)) narrowed x to would type the field for code outside
        # the attempt, also as a container's items ([x]), whether a store gives it its type or a
        # read's lookahead finds it (if self.x is None: self.x = [x]): declined, see narrows)
        self.err(f"field '{name}' would take a union that a narrowing made")
    if t == "dyn":
        # (an Any value's None is a box: those stores, and the tests of the field by is None
        # compiled so far, see a null pointer, dynamic.py)
        self.err(f"field '{name}' of {shown(ci.name)} holds None until it is given an Any value here; annotate it (self.{name}: Any = None)")
    root = self.field_root(ci, name)
    if "pending " + root.name + "." + name in self.nonereads:
        # (code compiled before read the field provisionally, none_field: the next pass declares
        # it t from the start, as a join does, and compiles that code again; #2283)
        self.newhints[f"field:{self.stable(root.name)}.{name}"] = t
    for c in self.classes.values():
        if c.ftypes.get(name, "") == NONEVAR and (c is root or self.derives(c.name, root.name)):
            self.set_ftype(c, name, t)

def gen_none_field(self, cls: str, name: str, cmp: bool) -> str:
    # the type of field name of class cls, which only None has been given so far, read here:
    # T | None for the first value of another type that a store gives it, found in this
    # function's source (field_fill), the module-level code compiled so far (field_modfill), a
    # function that stores it, compiled now (field_early), or else self.name = v in a method of
    # its class (field_guess); None where no code of the program may give it another value
    # (set_elsewhere); NONEVAR, still unknown, where it is compared with None by is or is not
    # (cmp), which tests the pointer only; else an error
    ci = self.classes[cls]
    root = self.field_root(ci, name)
    key = root.name + "." + name
    t = ""
    if "fill " + key not in self.fieldbusy:
        self.fieldbusy["fill " + key] = True  # (a value that reads the field itself, self.x = self.x or v)
        t = self.field_fill(root, name)
        if t == "":
            t = self.field_modfill(root, name)
        del self.fieldbusy["fill " + key]
    if t == "" and key not in self.fieldbusy:
        self.fieldbusy[key] = True  # (a function compiled for its type reads it too: field_fill there)
        t = self.field_early(root, name)
        if t == "":
            t = self.field_guess(root, name)
        del self.fieldbusy[key]
    if t != "":
        if ci.ftypes[name] == NONEVAR:
            self.refine_field(ci, name, t)
        return ci.ftypes[name]
    if not self.set_elsewhere(root, name):
        self.nonereads[key] = where(self.line)
        return "None"
    if cmp:
        return NONEVAR
    if not self.last_pass() and not self.rtmode and self.xtry == "" and not self.hint_has(f"none-field-strict:{self.stable(root.name)}.{name}"):
        # a read whose type a store compiled later gives: provisional, as a global's is
        # (none_global). That store asks for the next pass, which declares the field with its
        # type from the start (none_field_store), as if annotated, so no code compiled before
        # it reads the field as None (#2283). An error before that store asks for a pass in
        # which this read is an error again (gen_err_retry: none-field-strict)
        self.nonereads["pending " + key] = where(self.line)
        return NONEVAR
    self.err(f"cannot infer the type of field '{name}' from None here, before a value of another type is assigned to it; annotate it (self.{name}: T | None = None)")
    return ""

def gen_field_fill(self, root: ClassInfo, name: str) -> str:
    # T | None for the first value of another type than None that a store in this function's
    # source gives field name of root (or of a class deriving from it), where the store's object
    # and value can be typed here and call no template being compiled (as none_type finds a
    # variable's values); "" if there is none
    body = self.curfn.node.kids[2].kids if self.curfn.node.kind == "def" else self.curfn.node.kids
    found: list[Node] = []
    attr_fills(body, name, found)
    for i in range(0, len(found), 2):
        x = found[i]
        e = found[i + 1]
        if e.kind == "None" or self.empty_of(e) != "" or not self.typed_now(x) or not self.typed_now(e) or self.calls_open(x, {}) or self.calls_open(e, {}):
            continue  # (an empty container, set() as [], shows nothing: none_field_empty types it where it is stored)
        c = unopt(self.dry(x))
        if c not in self.classes or name not in self.classes[c].ftypes or self.field_root(self.classes[c], name) is not root:
            continue
        t = self.dry(e)
        if t != "" and t != "None" and t != NONEVAR and "?" not in t and self.optional(t) != "":
            return self.optional(t)
    return ""

def gen_field_modfill(self, root: ClassInfo, name: str) -> str:
    # field_fill's type from the module-level code of the program's modules that the store's
    # object and value can be typed in where that code is compiled so far (a = Node(1), a.f(),
    # a.next = Node(2): the object made before the call); "" if there is none
    for mod in self.inits:
        body = self.inits[mod].node.kids
        found: list[Node] = []
        attr_fills(body, name, found)
        if len([i for i in range(1, len(found), 2) if found[i].kind != "None" and self.empty_of(found[i]) == ""]) == 0:
            continue
        fr = self.modframe(mod, self.line)
        t = ""
        for i in range(0, len(found), 2):
            x = found[i]
            e = found[i + 1]
            if t != "" or e.kind == "None" or self.empty_of(e) != "" or not self.typed_now(x) or not self.typed_now(e) or self.calls_open(x, {}) or self.calls_open(e, {}):
                continue
            c = unopt(self.dry(x))
            if c in self.classes and name in self.classes[c].ftypes and self.field_root(self.classes[c], name) is root:
                v = self.dry(e)
                t = self.optional(v) if v != "" and v != "None" and v != NONEVAR and "?" not in v else ""
        self.restore(fr)
        if t != "":
            return t
    return ""

def gen_field_early(self, root: ClassInfo, name: str) -> str:
    # the type of field name of root (none_field's), read before the function that gives it a
    # value of another type than None is compiled: each function or method that stores to an
    # attribute name a value other than None, and that is no template, is compiled now (the
    # methods of root and of the classes deriving from it first), as early compiles a function
    # for a global, until one of them gives the field its type; "" if none does. As for
    # set_elsewhere, self.name = v in a method of a class that neither derives from root nor is a
    # base of it stores that class's own field, so such a method is not compiled for it
    fam = [root] + [c for c in self.classes.values() if c is not root and self.derives(c.name, root.name)]
    rel: dict[str, bool] = {}  # (the names of root's family and of its bases)
    for c in fam:
        rel[c.name] = True
    b = root.base
    while b in self.classes:
        rel[b] = True
        b = self.classes[b].base
    fs: list[FnInfo] = []
    for c in fam:
        fs.extend([m for m in c.methods.values() if m.cls == c.name])
    for c in self.classes.values():
        if c.name not in self.tmpl and c.origin == "" and len([x for x in fam if x is c]) == 0:
            fs.extend([m for m in c.methods.values() if m.cls == c.name])
    fs.extend([f for f in self.funcs.values()])
    pending = root.ftypes[name]  # (NONEVAR, or FIELDVAR: deferred_field)
    for m in fs:
        if root.ftypes[name] != pending:
            return root.ftypes[name]
        spec = spec_init_types(self, m) if pending == FIELDVAR else []
        if (m.generic and len(spec) == 0) or m.bad != "" or m.ll in self.compiled or m.node.kind != "def":
            continue
        if len([j for j in m.joins if m.ptypes[j] == ""]) > 0:
            self.exc_join_early(m)  # (an exception class's __init__ that its constructions type first)
            if len([j for j in m.joins if m.ptypes[j] == ""]) > 0 or m.ll in self.compiled:
                continue
        found: list[Node] = []
        # (a late field's annotated store too, whose annotation no class it names was made for:
        # gen_late_fields)
        attr_fills(m.node.kids[2].kids, name, found, pending == FIELDVAR and name in root.flate)
        me = m.params[0] if takes_self(m) and len(m.params) > 0 and m.cls not in rel else ""
        if len([i for i in range(1, len(found), 2) if found[i].kind != "None" and not empty_display(found[i]) and not (found[i - 1].kind == "name" and found[i - 1].s == me)]) == 0 or self.unready(m.node.kids[2], m.mod, {}):
            continue
        self.making.append(f"compiling {short(m.name) if m.cls == '' else short(m.cls) + '.' + m.name}() for the type of field '{name}' at {where(self.line)}")
        fr = self.save()
        self.nonecmp = False  # (the read being compiled may be compared with None, not that function's)
        self.modlevel = False
        self.lenient = False
        if len(spec) > 0:
            # (the __init__ of a class template's specialization, whose instance for the types
            # that made it the call that makes the object compiles; its special methods compile
            # as it is made, specialize, before that call)
            self.instance(m, spec, [m.params[0]] if self.dispatches(m, m.params[0]) else [])
        else:
            self.function(m, m.node.kids[2].kids)
        self.restore(fr)
        self.making.pop()
    return root.ftypes[name] if root.ftypes[name] != pending else ""

def spec_init_types(self, m: FnInfo) -> list[str]:
    # the types of the call that made m's class, where m is the __init__ of a class template's
    # specialization made by a call of the template itself (not an annotation's, a factory's or
    # a template hierarchy member's) and is a template: [its class] + those types; else []
    ci = self.classes.get(m.cls, None)
    if not m.generic or m.name != "__init__" or ci is None or ci.origin not in self.tmpl or ci.specnamed:
        return []
    if "<factory>(" in ci.speckey or self.tmpl_member(self.classes[ci.origin]) or len(m.params) != len(ci.specargs) + 1:
        return []
    return [ci.name] + ci.specargs

def gen_field_type(self, c: str, name: str) -> str:
    # the type that field name of class c is read as here: deferred_field's, where no store has
    # typed it yet, and none_field's, where only None has been given to it so far
    if self.classes[c].ftypes[name] == FIELDVAR:
        self.deferred_field(c, name)
    t = self.classes[c].ftypes[name]
    return self.none_field(c, name, False) if t == NONEVAR else t

def gen_field_guess(self, root: ClassInfo, name: str) -> str:
    # T | None for the first value of another type than None that self.name = v in a method of
    # root (or of a class deriving from it) gives field name, as guess types v (as it types the
    # values of __init__'s fields); "" if there is none
    fam = [root] + [c for c in self.classes.values() if c is not root and self.derives(c.name, root.name)]
    for c in fam:
        ms = self.classes[c.origin].methods if c.origin != "" else c.methods
        for m in ms.values():
            if not takes_self(m) or m.node.kind != "def" or m.bad != "" or len(m.params) == 0:
                continue
            found: list[Node] = []
            attr_fills(m.node.kids[2].kids, name, found)
            for i in range(0, len(found), 2):
                x = found[i]
                e = found[i + 1]
                if x.kind != "name" or x.s != m.params[0] or e.kind == "None" or e.kind == "index" or empty_display(e):
                    continue
                t = self.guess(e, m)
                if t != "" and t != "None" and t != NONEVAR and not t.startswith("!") and "?" not in t and self.optional(t) != "":
                    return self.optional(t)
    return ""

def gen_set_elsewhere(self, root: ClassInfo, name: str) -> bool:
    # may the program give field name of class root a value other than None: does any of its
    # code store a value that is not the literal None to an attribute of that name, but where
    # __init__ gave the field its None (ClassInfo.fnone), and self.name = v in a method of a class
    # that neither derives from root nor is a base of it
    if len(self.attrvals) == 0:
        self.attrvals[""] = []  # (once: every module's code, its functions and classes too)
        self.attrown[""] = []
        for m in self.inits.values():
            attr_values(m.node, self.nokey, "", self.attrvals, self.attrown, self.nokey)
    fam = [c.node for c in self.classes.values() if c is root or self.derives(c.name, root.name)]
    b = root.base
    while b in self.classes:
        fam.append(self.classes[b].node)
        b = self.classes[b].base
    given = root.fnone.get(name, None)
    vals = self.attrvals.get(name, [])
    owns = self.attrown.get(name, [])
    for i in range(len(vals)):
        if vals[i].kind == "None" or vals[i] is given:
            continue
        if owns[i] is not self.nokey and len([c for c in fam if c is owns[i]]) == 0:
            continue  # (self.name = v of another class's object)
        return True
    return False

def none_comp(e: Node) -> bool:
    # is e a list comprehension of None items ([None for _ in range(n)])
    return e.kind == "listcomp" and e.s == "" and e.kids[0].kind == "None"

def attr_fill_sites(n: Node, name: str, out: list[Node], comp: bool = False, own: list[str] | None = None) -> None:
    # the fills of attribute name in n, in source order (outside the functions and classes it
    # defines), as field_hole_fill and field_hole_store decide a field's hole: for o.name[k] = v
    # the index target and v, for o.name.append(v), insert(i, v), extend(xs) and add(v) the call
    # and its last argument. In a comprehension (comp), whose names (own) are its own, the item is
    # a lambda, which no look-ahead types (field_lookahead), "own" if the fill's object reads one
    # of them, which nothing outside the comprehension can type either
    if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
        return
    names: list[str] = [] if own is None else own
    if n.kind == "assign":
        for t in n.kids[:-1]:
            if t.kind == "index" and t.kids[0].kind == "attr" and t.kids[0].s == name:
                out.append(t)
                out.append(mk("lambda", "own" if mentions(t.kids[0].kids[0], names) else "", n.line, []) if comp else n.kids[-1])
    elif n.kind == "call" and n.kids[0].kind == "attr" and n.kids[0].s in HOLE_FILLS and n.kids[0].kids[0].kind == "attr" and n.kids[0].kids[0].s == name and len(n.kids) == (3 if n.kids[0].s == "insert" else 2) and len([a for a in n.kids[1:] if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) == 0:
        out.append(n)
        out.append(mk("lambda", "own" if mentions(n.kids[0].kids[0].kids[0], names) else "", n.line, []) if comp else n.kids[-1])
    if n.kind == "listcomp" or n.kind == "asynccomp":
        names = list(names)
        comp_names(n, names)
    for k in n.kids:
        attr_fill_sites(k, name, out, comp or n.kind == "listcomp" or n.kind == "asynccomp", names)


def gen_field_fills(self, body: list[Node], name: str, out: list[Node]) -> bool:
    # field_lookahead's fills of attribute name in body: attr_fill_sites of each statement in
    # order, into blocks, but in the branch of an if (or the else block of a while or a for over
    # the empty tuple) that the types decide only, as fills searches a local's. True if body ends
    # in a return, raise, break or continue (also in such a branch), after which nothing runs
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        k = st.kind
        s = self.static_whole(st.kids[0], st.line) if k == "if" or k == "while" else -1
        if k == "return" or k == "raise" or k == "break" or k == "continue":
            attr_fill_sites(st, name, out)
            return True
        if k == "if" and s >= 0:
            if self.field_fills(st.kids[1 if s == 1 else 2].kids, name, out):
                return True
        elif (k == "if" or k == "while") and self.unsure:
            # (a test that types not known yet may decide: which branch runs is not known)
            sites: list[Node] = []
            attr_fill_sites(st, name, sites)
            if len(sites) > 0:
                out.append(sites[0])
                out.append(mk("lambda", sites[1].s if sites[1].kind == "lambda" else "", st.line, []))
        elif (k == "for" and st.kids[1].kind == "name" and self.qtype(st.kids[1].s) == "tuple[]") or (k == "while" and s == 0):
            if st.kids[-1].s == "else":
                self.field_fills(st.kids[-1].kids, name, out)
        elif len([kid for kid in st.kids if kid.kind == "block" or kid.kind == "except"]) == 0:
            attr_fill_sites(st, name, out)
        else:
            for kid in st.kids:
                if kid.kind == "block":
                    self.field_fills(kid.kids, name, out)
                elif kid.kind == "except":
                    self.field_fills(kid.kids[1].kids, name, out)
                else:
                    attr_fill_sites(kid, name, out)
    return False


def fill_target(site: Node) -> Node:
    # the o.name node of a fill that attr_fill_sites found
    return site.kids[0] if site.kind == "index" else site.kids[0].kids[0]


def gen_hole_early(self, cls: str, name: str) -> None:
    # field name of class cls, which holds an empty container or a list of None items so far,
    # read where its type is needed before the code that fills it is compiled: each function or
    # method that fills an attribute name and is no template is compiled now (the methods of the
    # field's root class and of the classes deriving from it first), as early compiles one for a
    # global, until one decides the hole. As in field_early, a method of an unrelated class that
    # fills only self.name fills its own class's field, and is not compiled for it
    root = self.field_root(self.classes[cls], name)
    key = "hole " + root.name + "." + name
    if key in self.fieldbusy:
        return
    self.fieldbusy[key] = True
    fam = [root] + [c for c in self.classes.values() if c is not root and self.derives(c.name, root.name)]
    rel: dict[str, bool] = {}
    for c in fam:
        rel[c.name] = True
    b = root.base
    while b in self.classes:
        rel[b] = True
        b = self.classes[b].base
    fs: list[FnInfo] = []
    for c in fam:
        fs.extend([m for m in c.methods.values() if m.cls == c.name])
    for c in self.classes.values():
        if c.name not in self.tmpl and c.origin == "" and len([x for x in fam if x is c]) == 0:
            fs.extend([m for m in c.methods.values() if m.cls == c.name])
    fs.extend([f for f in self.funcs.values()])
    for m in fs:
        if "?" not in root.ftypes[name]:
            break
        if m.generic or m.bad != "" or m.ll in self.compiled or m.node.kind != "def":
            continue
        sites: list[Node] = []
        attr_fill_sites(mk("block", "", 0, m.node.kids[2].kids), name, sites)
        objs = [fill_target(sites[i]).kids[0] for i in range(0, len(sites), 2)]
        me = m.params[0] if takes_self(m) and len(m.params) > 0 and m.cls not in rel else ""
        if len([o for o in objs if not (o.kind == "name" and o.s == me)]) == 0 or self.unready(m.node.kids[2], m.mod, {}):
            continue
        self.making.append(f"compiling {short(m.name) if m.cls == '' else short(m.cls) + '.' + m.name}() for the type of field '{name}' at {where(self.line)}")
        fr = self.save()
        self.nonecmp = False
        self.modlevel = False
        self.lenient = False
        self.function(m, m.node.kids[2].kids)
        self.restore(fr)
        self.making.pop()
    del self.fieldbusy[key]


def gen_field_lookahead(self, cls: str, name: str) -> None:
    # field name of class cls, which holds an empty container or a list of None items so far,
    # read in this function before the fill that types it (if x not in self.xs: self.xs.append(x)):
    # the first fill in this function's source of the field of an object of its class family
    # decides it now, where the expressions it reads have types here, as lookahead does a local's
    root = self.field_root(self.classes[cls], name)
    key = "look " + root.name + "." + name
    if self.curfn.node.kind != "def" or key in self.fieldbusy:
        return  # (typing a fill's operands reads the field again: xs.extend(ys), ys.extend(xs))
    self.fieldbusy[key] = True
    sites: list[Node] = []
    self.field_fills(self.curfn.node.kids[2].kids, name, sites)
    del self.fieldbusy[key]
    for i in range(0, len(sites), 2):
        s = sites[i]
        x = fill_target(s)
        v = sites[i + 1]
        if v.kind == "lambda" and v.s == "own":
            return  # (a comprehension's fill of an object its own variables name: [o.xs.append(1) for o in os])
        if not hole_receiver(x.kids[0]) or not self.typed_now(x.kids[0]):
            continue  # (not a fill that types the field: hole_field)
        self.fieldbusy[key] = True
        c = unopt(self.dry(x.kids[0]))
        del self.fieldbusy[key]
        if c not in self.classes or name not in self.classes[c].ftypes or self.field_root(self.classes[c], name) is not root:
            continue
        if v.kind == "lambda":
            return  # (a comprehension's fill, or one in a branch that types not known yet decide)
        if s.kind == "call" and s.kids[0].s == "extend" and v.kind == "attr" and v.s == name:
            # (o.name.extend(o.name) adds items of the type it holds; p.name of an object of
            # another class family, whose field has its type, adds items of that type)
            vc = ""
            if hole_receiver(v.kids[0]) and self.typed_now(v.kids[0]):
                self.fieldbusy[key] = True
                vc = unopt(self.dry(v.kids[0]))
                del self.fieldbusy[key]
            if vc not in self.classes or name not in self.classes[vc].ftypes or "?" in self.classes[vc].ftypes[name] or self.field_root(self.classes[vc], name) is root:
                continue
        if empty_display(v) or v.kind == "None" or not self.typed_now(v) or self.calls_open(v, {}) or (s.kind == "index" and (not self.typed_now(s.kids[1]) or self.calls_open(s.kids[1], {}))):
            return
        self.fieldbusy[key] = True
        cur = root.ftypes[name]
        m = "set" if s.kind == "index" else s.kids[0].s
        vt = self.dry(v)
        kt = self.dry(s.kids[1]) if s.kind == "index" and is_dict(cur) else ""
        del self.fieldbusy[key]
        if "?" not in root.ftypes[name]:
            return  # (decided by what typing the fill's operands compiled)
        t = ""
        if is_list(cur) and (m == "append" or m == "insert" or (m == "set" and NONE_ITEM in cur)):
            t = self.ctype("list", [vt], NONE_ITEM not in cur)
        elif is_list(cur) and m == "extend" and NONE_ITEM not in cur and is_list(vt):
            t = vt
        elif is_dict(cur) and m == "set":
            t = self.ctype("dict", [kt, vt])
        elif is_set(cur) and m == "add":
            t = self.ctype("set", [vt])
        if t == "" or "?" in t or "None" in targs(t):
            return
        here = self.line
        self.line = v.line  # (a type the container cannot hold is the fill's error)
        self.refine_field_hole(c, name, t)
        self.line = here
        return


def hole_receiver(e: Node) -> bool:
    # is e an object whose field a fill may type (hole_field): a name, or an attribute or a constant
    # or name index of one (o, self.child, items[0]), which typing compiles nothing else for. Not a
    # call or another expression, which typing compiles whole, holes and all: b.xs.pop().xs.pop()
    # would type each receiver once more for every call around it
    if e.kind == "name":
        return True
    if e.kind == "attr":
        return hole_receiver(e.kids[0])
    return e.kind == "index" and len(e.kids) == 2 and hole_receiver(e.kids[0]) and (e.kids[1].kind == "name" or e.kids[1].kind == "int" or e.kids[1].kind == "str")


def gen_hole_field(self, x: Node) -> str:
    # the class of the object whose field attribute x (o.name) reads, where that field holds an
    # empty container or a list of None items so far (its type has a "?": scan_fields), else ""
    if x.kind != "attr" or x.s not in self.fholes or not hole_receiver(x.kids[0]) or not self.typed_now(x.kids[0]):
        return ""
    c = unopt(self.dry(x.kids[0]))
    return c if c in self.classes and "?" in self.classes[c].ftypes.get(x.s, "") else ""

def gen_field_empty(self, x: Node, val: Node) -> Val:
    # o.name = [], {}, set() or a list of None items, of a field that holds no type yet: the
    # container, whose hole (an empty one's) the field's first fill decides (refine_field_hole)
    c = self.hole_field(x)
    ek = self.empty_of(val)
    if none_comp(val):
        return self.expr(val, self.ctype("list", [NONE_ITEM]))
    if ek == "":
        return self.none_container(val)
    i = self.hole(ek)
    key = self.field_root(self.classes[c], x.s).name + "." + x.s
    self.set_fkk(key, self.fkk.get(key, "") + f" {i.k}")
    return Val(tmpname(i.r[0]), i.t)

def gen_set_fkk(self, key: str, toks: str) -> None:
    # the holes of the containers stored to field key ("Class.name" of its root class) so far are
    # toks ("": none), logged, as compiling a function again gives them back (tried_back)
    self.fklog_key.append(key)
    self.fklog_old.append(self.fkk.get(key, "\x00"))
    if toks != "":
        self.fkk[key] = toks
    elif key in self.fkk:
        del self.fkk[key]

def gen_refine_field_hole(self, c: str, name: str, t: str) -> None:
    # field name of class c, which held an empty container or a list of None items so far, holds
    # a t from here on, the type its first fill shows (as refine types a variable's): so does
    # the field of its root class and of each class deriving from it, and the hole of each
    # container stored to it (field_empty)
    ci = self.classes[c]
    cur = ci.ftypes[name]
    if NONE_ITEM in cur:
        it = elem(t) if is_list(t) else ""
        if it == "None":
            return  # (another None)
        if "?" not in it and it != "" and self.optional(it) == "":
            self.err(f"field '{name}' holds None and {typestr(it)}, and None/Optional is only supported for {OPTTYPES}")
        t = self.ctype("list", [self.optional(it)]) if "?" not in it and it != "" else t
    if "?" in t or "None" in targs(t):
        self.err(f"cannot infer the type of field '{name}' from this use; annotate it (self.{name}: T = ...)")
    if is_dict(t) and self.key_problem(targs(t)[0]) != "":
        self.err(self.key_problem(targs(t)[0]))
    if is_set(t) and self.elem_problem(selem(t)) != "":
        self.err(self.elem_problem(selem(t)))
    root = self.field_root(ci, name)
    for d in self.classes.values():
        if "?" in d.ftypes.get(name, "") and (d is root or self.derives(d.name, root.name)):
            self.set_ftype(d, name, t)
    toks = self.fkk.get(root.name + "." + name, "")
    self.set_fkk(root.name + "." + name, "")
    for h in toks.split():
        self.decide_hole(int(h), t)
    if is_dict(t) or is_set(t):
        self.key_kind(targs(t)[0] if is_dict(t) else selem(t), is_dict(t))

def gen_field_hole_fill(self, x: Node, m: str, args: list[Node]) -> Val:
    # x.append(v), x.insert(i, v), x.extend(xs) or x.add(v) on field x (o.name) that holds an
    # empty container or a list of None items so far: the items decide its type, as fill's do a
    # variable's
    if self.drying > 0:
        return Val("null", "None")  # (dry() types the call: what it decides is the compiled fill's)
    c = self.hole_field(x)
    if (m == "get" or m == "setdefault") and len(args) == 2 and self.classes[c].ftypes[x.s] == "dict[?,?]" and self.field_default_typed(c, x, args):
        return self.method(self.expr(x, ""), m, args)  # (typed now: the dict's own call)
    self.allowq = True
    o = self.expr(x, "")
    self.allowq = False
    if len([a for a in args if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) == 0:
        if is_list(o.t) and (m == "append" or m == "insert" or (m == "extend" and NONE_ITEM not in o.t)) and len(args) == (2 if m == "insert" else 1):
            if empty_display(args[-1]):
                self.err(f"cannot infer the type of field '{x.s}', an empty list so far, from .{m}() of an empty container; annotate it (self.{x.s}: list[T] = [])")
            i = self.ival(args[0], "", False) if m == "insert" else Val("0", "int")
            v = self.expr(args[-1], "")
            if m == "extend" and not is_list(v.t):
                self.err(f"cannot infer the type of field '{x.s}', an empty list so far, from the items of {typestr(v.t)}; annotate it (self.{x.s}: list[T] = [])")
            nones = NONE_ITEM in o.t
            if "?" in self.classes[c].ftypes[x.s]:
                self.refine_field_hole(c, x.s, v.t if m == "extend" else self.ctype("list", [v.t], not nones))
            # (else code in the operands decided it: b.xs.extend(f(b)), where f fills b.xs)
            t = self.classes[c].ftypes[x.s]
            if m == "extend":
                v = self.coerce(v, t)
            else:
                # (as the list holds it: a promoting int as it is where the list may hold one, a
                # tuple of ints in the held layout, T | None into a list of None, an Any value's
                # box: list_hold, as a list whose type is known stores an item)
                v = self.list_hold(v, elem(t))
            if m == "append":
                self.list_store(Val(o.v, t), v, "append")
            elif m == "insert":
                self.list_store(Val(o.v, t), v, "insert", i.v)
            else:
                self.rt("pys_list_extend", "void", [f"ptr {o.v}", f"ptr {v.v}"])
            return Val("null", "None")
        if is_set(o.t) and m == "add" and len(args) == 1:
            v = self.expr(args[0], "")
            if "?" in self.classes[c].ftypes[x.s]:
                self.refine_field_hole(c, x.s, self.ctype("set", [v.t]))
            t = self.classes[c].ftypes[x.s]
            self.set_store(o.v, self.set_coerce(v, selem(t)), selem(t))
            return Val("null", "None")
    kind = "list of None" if NONE_ITEM in o.t else "list" if is_list(o.t) else "set" if is_set(o.t) else "dict"
    self.err(f"cannot infer the type of field '{x.s}', an empty {kind} so far, from .{m}(); annotate it (self.{x.s}: {empty_ann(o.t) if kind != 'list of None' else 'list[T | None] = ...'})")
    return Val("null", "None")

def gen_field_default_typed(self, c: str, x: Node, args: list[Node]) -> bool:
    # x.get(k, v) or x.setdefault(k, v) on field x (o.name) of class c that holds an empty dict so
    # far: do k and v type it, as they type a variable's dict (fill), where both read only typed
    # variables (typed_now) and v is not None or an empty container? Then it is typed now
    if len([a for a in args if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) > 0 or self.empty_of(args[1]) != "" or args[1].kind == "None":
        return False
    for a in args:
        if not self.typed_now(a) or self.calls_open(a, {}):
            return False
    kt = self.dry(args[0])
    vt = self.dry(args[1])
    if kt == "" or vt == "" or "?" in kt + vt or "None" in [kt, vt] or NONEVAR in [kt, vt]:
        return False
    self.refine_field_hole(c, x.s, self.ctype("dict", [kt, vt]))
    return True

def gen_field_hole_store(self, t: Node, v: Val) -> None:
    # x[k] = v on field x (o.name) that holds an empty dict or a list of None items so far: k and
    # v decide its type (v is evaluated first, then x, then k, as CPython does)
    x = t.kids[0]
    c = self.hole_field(x)
    self.allowq = True
    o = self.expr(x, "")
    self.allowq = False
    if is_dict(o.t):
        kval = self.expr(t.kids[1], "")
        if "?" in self.classes[c].ftypes[x.s]:
            self.refine_field_hole(c, x.s, self.ctype("dict", [kval.t, v.t], NONE_ITEM not in o.t))
        # (else the key's code decided it: b.d[f(b)] = v, where f fills b.d)
        ft = self.classes[c].ftypes[x.s]
        kv = targs(ft)
        # (k and v as the dict holds them, as d[k] = v stores them where d's type is known: a
        # promoting int key by its entry, a promoting int value as it is, a tuple of ints in the
        # held layout: key_coerce, list_hold)
        kc = self.key_coerce(kval, kv[0])
        self.dict_put(Val(o.v, ft), kc, self.key_slot(kc), self.list_hold(v, kv[1]), kv)
        return
    if not is_list(o.t):
        self.err(f"cannot infer the type of field '{x.s}', an empty set so far, from an item assignment; annotate it (self.{x.s}: T = ...)")
    ix = self.ival(t.kids[1], "", True, None, "", True)
    if "?" in self.classes[c].ftypes[x.s]:
        self.refine_field_hole(c, x.s, self.ctype("list", [v.t], NONE_ITEM not in o.t))
    ft = self.classes[c].ftypes[x.s]
    self.list_store(Val(o.v, ft), self.list_hold(v, elem(ft)), "set", ix.v)

def gen_deferred_field(self, cls: str, name: str) -> None:
    # field name of class cls, which no compiled store has given a type yet, read here: each
    # function that stores it and is no template is compiled now (field_early), until one does;
    # else an error
    ci = self.classes[cls]
    root = self.field_root(ci, name)
    key = "defer " + root.name + "." + name
    if key not in self.fieldbusy:
        self.fieldbusy[key] = True
        self.field_early(root, name)
        del self.fieldbusy[key]
    if ci.ftypes[name] == FIELDVAR:
        self.err(f"cannot infer the type of field '{name}' here, before the program assigns it; annotate it (self.{name}: T = ...)")

def gen_deferred_field_store(self, o: Val, name: str, v: Val) -> None:
    # o.name = v, where field name of o's class has no type yet (FIELDVAR): v's type is its type
    # from here on, for the field of its root class and of each class deriving from it (None's:
    # a first None's, NONEVAR, which none_field_store refines)
    if o.t not in self.classes or self.classes[o.t].ftypes.get(name, "") != FIELDVAR:
        return
    t = NONEVAR if v.t == "None" or v.t == NONEVAR else v.t
    if t != NONEVAR and "?" in t:
        self.err(f"cannot infer the type of field '{name}' from an empty container; annotate it (self.{name}: T = ...)")
    if self.xtry.startswith("narrow:") and self.holds_union(t, []):
        self.err(f"field '{name}' would take a union that a narrowing made")
    root = self.field_root(self.classes[o.t], name)
    for c in self.classes.values():
        if c.ftypes.get(name, "") == FIELDVAR and (c is root or self.derives(c.name, root.name)):
            self.set_ftype(c, name, t)
    if t == NONEVAR:
        # (the value of __init__ that gave it its None, where this store is that value's, as for a
        # None there: set_elsewhere; a read that finds only None makes a later store of another
        # value an error, none_field_store)
        given = root.fdeferred[name] if name in root.fdeferred else self.nokey
        root.fnone[name] = given if given is not self.nokey and holds_node(self.curfn.node, given) else self.nokey

def holds_node(n: Node, x: Node) -> bool:
    # is node x n or a node within it
    if n is x:
        return True
    for k in n.kids:
        if holds_node(k, x):
            return True
    return False

def gen_none_field_store(self, o: Val, name: str, v: Val) -> None:
    # o.name = v, where only None has been given to field name of o's class so far: a value of
    # another type gives the field its type from here on, T | None, as a variable's first other
    # value gives the variable its type
    if o.t not in self.classes or self.classes[o.t].ftypes.get(name, "") != NONEVAR or v.t == "None" or v.t == NONEVAR:
        return
    ci = self.classes[o.t]
    root = self.field_root(ci, name)
    key = root.name + "." + name
    if key in self.nonereads:
        self.err(f"field '{name}' of {shown(o.t)} was read as None at {self.nonereads[key]}, where nothing seemed to give it another value; annotate it (self.{name}: T | None = None)")
    if "?" in v.t:
        self.err(f"cannot infer the type of field '{name}' from None and an empty container; annotate it (self.{name}: T | None = None)")
    t = self.optional(v.t)
    if t == "":
        self.err(f"field '{name}' is assigned None and {typestr(v.t)}, and None/Optional is only supported for {OPTTYPES}")
    self.refine_field(ci, name, t)  # (and a provisional read's hint: refine_field)

def gen_field(self, o: Val, name: str, store: bool = False) -> Val:
    if is_clsval(unopt(o.t)):
        self.err(f"the attributes of a class object ({typestr(o.t)}) other than its names and its class's attributes, the names the class body binds, are not supported (.{name})")
    if o.t == "exctype":
        self.err(f"the attributes of the class of an exception (type[BaseException]) other than __name__ are not supported (.{name})")
    if name == "__class__" and (o.t == "exc" or (o.t in self.classes and self.classes[o.t].exc != "")):
        self.err("e.__class__ of an exception is not supported; type(e).__name__ is")
    if o.t == "exc" and name == "args" and store:
        self.err("assigning an exception's args (e.args = ...) is not supported; reading them is")
    if o.t == "exc":
        # (isinstance() does not change the type of the name an except clause binds)
        fl = [c for c in self.classes.values() if c.exc != "" and name in c.ftypes]
        hint = f" (to read the fields of {short(fl[0].name)}, catch it by its class: except {short(fl[0].name)} as e)" if len(fl) > 0 else ""
        self.err(f"the attributes of an exception (e.{name}) are not supported; str(e) and repr(e) are{hint}")
    if o.t not in self.classes:
        t = unopt(o.t)
        base = "list" if is_list(t) else "dict" if is_dict(t) else "int" if t == "bool" else t
        if base + "." + name in METHODS:
            self.err(f"{tname(t)}.{name} is a method: call it, {name}(...) (methods are not values)")
        if t == "str" and (name == "format" or name == "format_map"):
            self.err(f'str.{name} is a method: call it on a string literal, "...".{name}(...) (methods are not values; map() takes "...".{name})')
        self.err(f"type {typestr(o.t)} has no attribute '{name}'")
    ci = self.classes[o.t]
    if o.t == RANGEC and self.curfn.mod != RANGES and name not in ci.ftypes:
        # (CPython's range has no other attributes, and its methods cannot be assigned)
        self.err(f"'range' object attribute '{name}' is read-only" if store and name in ci.methods else f"'range' object has no attribute '{name}'" + (" and no __dict__ for setting new attributes" if store else ""))
    if o.t == BYTEARRAYC and self.curfn.mod != BYTEARRAYS and (store or name in ci.ftypes):
        # (CPython's bytearray has its methods and no attribute of its own: lib's class keeps its
        # buffer and length in fields that only its module reaches)
        self.err(f"'bytearray' object attribute '{name}' is read-only" if store and name in ci.methods else f"'bytearray' object has no attribute '{name}'" + (" and no __dict__ for setting new attributes" if store else ""))
    if o.t == COMPLEXC and self.curfn.mod != COMPLEXS and (store or (name not in ci.ftypes and name not in ci.methods)):
        # (CPython's complex has real, imag and its methods, all read-only)
        self.err("readonly attribute" if name in ci.ftypes else f"'complex' object attribute '{name}' is read-only" if name in ci.methods else f"'complex' object has no attribute '{name}'")
    if name in ci.methods and ci.methods[name].prop:
        self.err(f"property '{name}' of '{short(o.t)}' is read-only")
    if store and ci.slotlimit and name not in ci.slots:
        self.err(f"field '{name}' is outside __slots__ of '{short(ci.name)}'")
    if name in ci.ftypes and self.nested_class(o.t, name) != "":
        # (an object's attribute of the name its class binds to a nested class template, which
        # CPython reads where the object's own is not set: program.nested_templates)
        self.err(f"attribute '{name}' of '{short(o.t)}' objects is not supported: their class binds {name} to a nested class template ({short(self.nested_class(o.t, name))}), which CPython reads where the object's own is unset; rename the attribute")
    if name not in ci.ftypes or (name == " enum int" and self.enum_intlike(o.t)) or (name == " enum str" and self.derives(o.t, "enum$StrEnum")):
        if name in ci.methods:
            self.err(f"{shown(o.t)}.{name} is a method: call it, {name}(...) (methods are not values)")
        if not store and self.nested_class(o.t, name) != "":
            self.err(self.class_value_problem(self.nested_class(o.t, name)))  # (a nested class template: program.nested_templates)
        if ci.exc != "":
            sub = [c for c in self.classes.values() if c.name != o.t and name in c.ftypes and self.derives(c.name, o.t)]
            if len(sub) > 0:
                self.err(f"'{short(o.t)}' object has no attribute '{name}' (it is a field of {short(sub[0].name)}, which derives from {short(o.t)}: isinstance() does not change the type of a value)")
            if name == "args" and store:
                self.err("assigning an exception's args (e.args = ...) is not supported; reading them is")  # (as of an except clause's e)
            for b in EXCATTRS:
                if name in EXCATTRS[b].split() and exc_derives(ci.exc, b):
                    self.err(f"'{short(o.t)}' object has no attribute '{name}': {b}'s attribute {name} is not supported (str(e) and repr(e) are)")
            for b in EXCINIT:
                if name in EXCINIT[b].split() and exc_derives(ci.exc, b):
                    self.err(f"'{short(o.t)}' object has no attribute '{name}': {b}'s attribute {name} is not supported (a field of the class assigned in __init__, after super().__init__(...), is)")
            self.err(f"'{short(o.t)}' object has no attribute '{name}' (of an exception object, only the fields of its class are supported; str(e) and repr(e) are)")
        if o.t in self.nts and name == "__doc__":
            self.err(f"reading the __doc__ of NamedTuple {short(o.t)} is not supported (Pystachy keeps no docstrings of classes)")
        self.err(f"'{shown(o.t)}' object has no attribute '{name}'" + self.nested_hint(o.t, name) + self.tmpl_hint(o.t, name))
    extra = " and no __dict__ for setting new attributes" if store else ""
    if self.rolex != o.v and self.role_field(o.t, name):
        # (the object may be a combining class's, whose layout holds the attribute elsewhere:
        # o.name and its stores go by the exact class first)
        self.err(f"attribute '{name}', which secondary base {short(o.t)} declares, is read and stored as o.{name} alone through that base (not supported here: use the combining class's type)")
    self.notnone(o, f"AttributeError: 'NoneType' object has no attribute '{name}'{extra}")
    if name in ci.fextra and ci.tag != 0:
        overrides = [sub for sub in self.classes.values() if sub.name != ci.name and self.derives(sub.name, ci.name) and (name in sub.methods or (name in sub.ftypes and name not in sub.fextra))]
        if len(overrides) > 0:
            # Exact comparison arms retain the actual operand's layout. A new
            # base-typed access cannot silently use the hidden prefix when a
            # descendant already has a different attribute at its own offset.
            tag = self.mem_load(Val(self.fgep(o, ci.fpos[" class"]), "&int"))
            for override_ci in overrides:
                self.guard(self.num_cmp("==", tag, Val(str(override_ci.tag), "int")).v,
                           f"TypeError: comparison-created attribute '{name}' of {short(ci.name)} is shadowed by {short(override_ci.name)}; narrow to the concrete class")
    if name == "__slots__" and name not in ci.fpos:
        if store:
            self.err("rebinding __slots__ through an instance is not supported")
        self.class_default(ci, name)
        return Val(ci.fglob[name], ci.ftypes[name])
    if store and name in ci.flate:
        self.late_store(ci, name)
    if not store and ci.ftypes[name] == FIELDVAR:
        self.deferred_field(o.t, name)
    if not store and ci.ftypes[name] == NONEVAR:
        self.none_field(o.t, name, self.fieldcmp)  # (a field only None has been given so far)
    if not store and not self.allowq and name in self.fholes and "?" in ci.ftypes[name]:
        # read where its type is needed, before a fill that the program compiles types it: a
        # fill further on in this function (field_lookahead), else a function that fills it,
        # compiled now (hole_early)
        self.field_lookahead(o.t, name)
        if "?" in ci.ftypes[name]:
            self.hole_early(o.t, name)
        if "?" in ci.ftypes[name]:
            kind = "list of None" if NONE_ITEM in ci.ftypes[name] else tname(ci.ftypes[name])
            ann = "list[T | None] = ..." if NONE_ITEM in ci.ftypes[name] else empty_ann(ci.ftypes[name])
            self.err(f"cannot infer the type of field '{name}', an empty {kind} so far, where it is read here before code that fills it; annotate it (self.{name}: {ann})")
    return Val(self.fgep(o, ci.fpos[name]), ci.ftypes[name])

def gen_glue_field(self, o: Val, name: str) -> None:
    # a field of an object of a class of GLUE (pyobj.Object) is that module's own: its twin has others;
    # one of OPAQUE's (weakref.ReferenceType, mappingproxy) too, as CPython's object has no such
    # attribute (named as CPython names its type: with the module of TYPEMODS, or a builtin's alone)
    ci = self.classes.get(unopt(o.t), None)
    if ci is not None and ci.mod in GLUE and self.curfn.mod != ci.mod:
        self.err(f"'{short(ci.name)}' object has no attribute '{name}' that a program may use: the fields of Pystachy's {ci.mod}.{short(ci.name)} are its own (its methods are not)")
    if ci is not None and opaque_class(ci, self.libdir) and self.curfn.mod != ci.mod:
        tshown = TYPEMODS[ci.mod] + "." + short(ci.name) if TYPEMODS.get(ci.mod, "builtins") != "builtins" else short(ci.name)
        self.err(f"'{tshown}' object has no attribute '{name}'")

def binds_receiver(self, t: str) -> bool:
    # (a builtin here that CPython implements in Python binds as a def does: PYFUNCS)
    return (t.startswith("fn[f:") and not lib_standin(t[5:-1], self.funcs, self.libdir)) or t.startswith("fn[c:") or t.startswith("fn[u:") or (t.startswith("fn[b:") and t[5:-1] in PYFUNCS)


def gen_callback_source(self, ci: ClassInfo, field: str) -> tuple[str, str]:
    # A Callable adapter erases the difference between functions and builtins.
    # Recover the source type and any class prefix for a lambda's name.
    h = self.default_home(ci, field)
    e = h.fdefault[field]
    mod = h.mod
    prefix = short(h.name) + "."
    seen: dict[str, bool] = {}
    while e.kind == "name" or e.kind == "attr":
        name = e.s
        if e.kind == "attr":
            c = e.kids[0].s
            key = c + "." + name
            if e.kids[0].kind == "name" and (c == "str" or c == "list" or c == "dict") and c not in self.classes and c not in self.globvalues and c not in self.gtypes and c not in h.fdefault and has_method(c, name):
                # str.lower: a method descriptor, which binds as a function does (method_value's fn[u:])
                return f"fn[u:{c}.{name}]", ""
            if e.kids[0].kind != "name" or c not in self.classes or name not in self.classes[c].fdefault or key in self.cvars or key in seen:
                return "", ""
            seen[key] = True
            h = self.default_home(self.classes[c], name)
            e = h.fdefault[name]
            mod = h.mod
            prefix = short(h.name) + "."
            continue
        if name in seen:
            return "", ""
        seen[name] = True
        prefix = ""
        if name in self.globvalues and name not in self.globalts:
            e = self.globvalues[name]
            mod = self.globowners[name].name
            continue
        # An annotated alias may itself have erased the function's type.
        if name in self.globanns and owner(name) in self.inits:
            mod = owner(name)
            for st in self.inits[mod].node.kids:
                if st.kind == "annassign" and len(st.kids) == 3 and st.kids[0].kind == "name" and st.kids[0].s == name:
                    e = st.kids[2]
                    break
            continue
        if name in self.gtypes:
            return self.gtypes[name], ""
        return f"fn[f:{name}]" if name in self.funcs else "", ""
    if e.kind == "lambda":
        # The class statement may not have compiled this closure yet.
        key = f"{self.inits[mod].ll} {e.line}:{e.s}"
        return self.closures[self.clokeys[key]].t if key in self.clokeys else "lambda", prefix
    return "", ""


def gen_fn_attr_read(self, o: Val, name: str) -> None:
    # o.name read through object o, where its class binds name to a function in its body
    # (name = f): CPython binds o to the function's first parameter there, as for a method, which
    # is not supported. A builtin function (fn[b:...]) or a bound method that a class attribute
    # holds is read as itself through an object, as in CPython, and so is a function of a
    # stand-in for a C module (STANDINS: encodings.utf_8's _buffer_decode = codecs.utf_8_decode)
    # or one of NOBIND (operator.add), which are CPython's builtins (lib_standin: those of lib/, not of
    # a program's own module of that name)
    ci = self.classes[o.t]
    if name not in ci.fdefault:
        return
    if not default_binds(self, ci, name):
        return
    # (an object of a subclass whose class body binds name again holds that subclass's function
    # bound to it where the binding compiles: instance_callback. Where it does not, such as a
    # function taking *args, a read through a base's object is not checked here: that object may
    # never be one of the subclass's)
    source, _ = self.callback_source(ci, name)
    held = source[5:-1].split(".") if source.startswith("fn[u:") else []
    if len(held) == 2 and held[0] == self.bkind(o.t):
        # (list.append in a class deriving from list: CPython's method descriptor applies to the
        # object, which it binds as for a method; not supported here, as such an object is not
        # passed as its base yet, so neither is a read through the class)
        self.err(f"class attribute '{name}' of '{short(o.t)}' holds a method of its base {held[0]} ({name} = {held[0]}.{held[1]}): reading it through an object is not supported (CPython binds the object to the method, as for a method defined with def); call the method itself (x.{held[1]}(...))")
    elif source.startswith("fn[u:"):
        # (str.lower: CPython's method descriptor, which raises where an object of another class
        # reads it, and there is no def to suggest)
        self.err(f"class attribute '{name}' of '{short(o.t)}' holds an unbound method ({name} = {source[5:-1]}): reading it through an object is not supported (CPython raises TypeError, as the method does not apply to a '{short(o.t)}' object); read it through the class ({short(o.t)}.{name})")
    else:
        self.err(f"class attribute '{name}' of '{short(o.t)}' holds a function ({name} = ...): reading it through an object is not supported (CPython binds the object to the function's first parameter, as for a method); read it through the class ({short(o.t)}.{name}), or define {name} with def")


def gen_class_override(self, ci: ClassInfo, name: str) -> bool:
    # does the class body that binds class attribute name of ci (default_home) bind it over a
    # base's: an object read through that base finds this class's value
    h = self.default_home(ci, name)
    b = h.base if h.base != "" else self.tbases.get(h.name, "")
    while b in self.classes:
        x = self.classes[b]
        if name in x.fdefault:
            return True
        b = x.base if x.base != "" else self.tbases.get(x.name, "")
    return False


def default_binds(self, ci: ClassInfo, name: str) -> bool:
    # does the class attribute name that ci's class body binds hold a function that CPython binds
    # to an object read through (gen_fn_attr_read), which ci's objects do not hold bound to them
    t = ci.ftypes.get(name, "")
    if is_callable(unopt(t)) and not self.is_dc(ci.name):
        # (an optional Callable's function binds as a Callable's: instance_callback)
        # Instance assignments shadow the descriptor (instance_callback). Objects of a class
        # whose function replaces a base's hold it bound to them where the binding compiles.
        source, _ = self.callback_source(ci, name)
        return (source == "lambda" or binds_receiver(self, source)) and not self.set_elsewhere(ci, name) and not (self.class_override(ci, name) and self.instance_bound(ci, name))
    return binds_receiver(self, t)


def gen_fgep(self, o: Val, i: int) -> str:
    # Keep the declared object layout and member type until lowering. The address
    # remains in IFn.fa so native and machine memory operations have identical effects.
    ci = self.classes[o.t]
    t = ci.ftypes[ci.fields[i]] if i < len(ci.fields) else "dyn" if i in ci.fbox.values() else "bool"
    op = Ins("field.addr", "&" + t, "")
    op.k = i
    op.a = [o]
    self.put(op, 1)
    if t == NONEVAR:
        self.fn.build.settle = True  # (a field that only None was given yet: Gen.settle, gen_settle_program)
    r = tmpname(op.r[0])
    self.fn.fa[r] = True
    return r

def gen_getfield(self, o: Val, p: Val, name: str, plain: bool = False) -> Val:
    # load a field (p = self.field(o, name)); a field __init__ may leave unassigned is checked
    # (where its class has a __getattr__, CPython calls that instead: hook_field, unless plain)
    ci = self.classes[o.t]
    r = ""
    bad = ""
    box = self.fgep(o, ci.fbox[name]) if name in ci.fbox and numeric_identity(p.t) and self.idhere() else ""
    if name == "__slots__" and name not in ci.fpos:
        if ci.exc != "":
            # Exceptions use their runtime class identity rather than ordinary
            # object tags. Do not silently read the static base's metadata.
            for sub in self.classes.values():
                if sub.name != ci.name and self.derives(sub.name, ci.name) and name in sub.fdefault and self.default_home(sub, name) is not self.default_home(ci, name):
                    self.err(f"reading __slots__ through exception base {short(ci.name)} is not supported when a subclass overrides it; read it through the concrete class")
        r = self.mem_load(Val(p.v, "&" + p.t)).v
        if ci.tag != 0:
            tag = self.mem_load(Val(self.fgep(o, ci.fpos[" class"]), "&int")).v
            for sub in self.classes.values():
                if sub.tag != 0 and sub.name != ci.name and self.derives(sub.name, ci.name) and name in sub.fdefault:
                    if sub.ftypes[name] != p.t:
                        self.err(f"reading __slots__ through {short(ci.name)} is not supported when subclasses use different declaration types; read it through the concrete class")
                    self.class_default(sub, name)
                    dv = self.mem_load(self.class_slot(sub, name))
                    r = self.select(self.num_cmp("==", Val(tag, "int"), Val(str(sub.tag), "int")).v, dv, Val(r, p.t))
        return Val(r, p.t)
    if o.t + "." + name in self.cvars:
        # a class variable: the object's own value once it has assigned one, else the class's
        own = self.mem_load(Val(self.fgep(o, ci.fflag[name]), "&bool")).v
        fv = self.mem_load(Val(p.v, "&" + p.t))
        code = "null"
        if ci.tag != 0:
            # Each concrete class may shadow its base's class attribute. All related
            # mutable defaults share the inherited instance-assignment flag, but their
            # fallback globals still belong to the classes that define those defaults.
            tag = self.mem_load(Val(self.fgep(o, ci.fpos[" class"]), "&int")).v
            cv = fv
            cb = box
            assigned = own
            for sub in self.classes.values():
                if sub.tag != 0 and self.derives(sub.name, ci.name) and name in sub.fdefault:
                    match = self.num_cmp('==', Val(tag, "int"), Val(str(sub.tag), "int")).v
                    if sub.name + "." + name in self.cvars or not is_const(sub.fdefault[name]) or box != "":
                        self.class_default(sub, name)
                        dv = self.coerce(self.mem_load(self.class_slot(sub, name)), p.t)
                        if is_callable(unopt(p.t)) and sub.ftypes[name] == p.t and sub.name + "." + name in self.cvars:
                            bound = self.mem_load(self.class_slot(sub, name, binding=True))
                            code = self.select(match, bound, Val(code, RTPTR))
                    else:
                        dv = self.coerce(self.expr(sub.fdefault[name], p.t), p.t)
                    cv = Val(self.select(match, dv, cv), p.t)
                    if box != "":
                        cb = self.select(match, Val(self.class_slot(sub, name, True).v, "%ptr"), Val(cb, "%ptr"))
                    assigned = self.scalar('or', [Val(assigned, 'bool'), Val(match, 'bool')])
            bad = self.scalar('xor', [Val(assigned, 'bool'), Val('true', 'bool')])
            r = self.bind_callback(o, p.t, own, code, self.select(own, fv, cv))
            if box != "":
                box = self.cast(Val(self.select(own, Val(box, "%ptr"), Val(cb, "%ptr")), "%ptr"), "&dyn", "bits").v  # (the identity box's address)
        else:
            self.class_default(ci, name)
            r = self.select(own, fv, self.coerce(self.mem_load(self.class_slot(ci, name)), p.t))
            if is_callable(unopt(p.t)):
                code = self.mem_load(self.class_slot(ci, name, binding=True)).v
                r = self.bind_callback(o, p.t, own, code, r)
            if is_opt(p.t) or is_union(p.t):
                self.wide[self.curfn.ll + r] = True  # (not narrowed, see coerce)
            v = Val(r, p.t)
            if box != "":
                box = self.cast(Val(self.select(own, Val(box, "%ptr"), Val(self.class_slot(ci, name, True).v, "%ptr")), "%ptr"), "&dyn", "bits").v  # (the identity box's address)
                self.dyn_id_read(v, box)
            return v
    shadows = self.exc_shadows(ci, name) if name in ci.fflag and name not in ci.fsure else []
    if len(shadows) > 0:
        # an object of an exception class whose class variable shadows the field (exc_shadows)
        # reads that class's value until it assigns the field itself: found, as for a tagged
        # class's objects above, by the object's class, here the ExcClass it holds
        own = self.mem_load(Val(self.fgep(o, ci.fflag[name]), "&bool")).v
        fv = self.mem_load(Val(p.v, "&" + p.t))
        cls = self.mem_load(Val(self.fgep(o, ci.fpos[" cls"]), "&str")).v
        cv = fv
        cb = box
        assigned = own
        for x in shadows:
            if x.ftypes[name] != p.t:
                self.err(f"class variable {short(x.name)}.{name} ({typestr(x.ftypes[name])}) shadowing field '{name}' of {short(ci.name)} ({typestr(p.t)}) is not supported")
            self.xcls[x.name] = True  # (its ExcClass, which its objects hold)
            match = self.ptr_cmp('==', Val(cls, "str"), Val(f"@x.{x.name}", "str")).v
            self.class_default(x, name)
            cv = Val(self.select(match, self.mem_load(Val(x.fglob[name], "&" + p.t)), cv), p.t)
            if box != "":
                cb = self.select(match, Val(x.fglob[name] + ".box", "%ptr"), Val(cb, "%ptr"))
            assigned = self.scalar('or', [Val(assigned, 'bool'), Val(match, 'bool')])
        bad = self.scalar('xor', [Val(assigned, 'bool'), Val('true', 'bool')])
        r = self.select(own, fv, cv)
        if box != "":
            box = self.cast(Val(self.select(own, Val(box, "%ptr"), Val(cb, "%ptr")), "%ptr"), "&dyn", "bits").v  # (the identity box's address)
    if name in ci.fflag and name not in ci.fsure:
        f = self.fgep(o, ci.fflag[name])
        if bad == "":
            bad = self.scalar('xor', [Val(self.mem_load(Val(f, '&bool')).v, 'bool'), Val('true', 'bool')])
        hooked = 0 if plain else hook_of(self, o.t)
        if hooked == 2 and hook_class(self, o.t, name) != "":
            hook_derived(self, o.t, hook_class(self, o.t, name), f"reading field '{name}', which may be unassigned,")
        if hooked == 1:
            return hook_field(self, o, p, name, bad)
        subs = [x for x in self.classes.values() if x.base == o.t]
        if len(subs) > 0 and (ci.exc != "" or ci.tag != 0):
            # CPython's missing-attribute error names the concrete object's class.
            l1 = self.label()
            l2 = self.label()
            self.cbr(bad, l1, l2)
            self.place(l1)
            if ci.exc != "":
                c = self.rt("pys_exc_cls", "ptr", [f"ptr {o.v}"])
            else:
                tag = self.mem_load(Val(self.fgep(o, ci.fpos[" class"]), "&int")).v
                if not self.fieldnames:
                    # Positive tags are assigned before discovery and never reused; templates
                    # are untagged. Share one immutable table rather than a subclass-name select
                    # chain at every missing-field check (#786). Like sconst, it survives dry().
                    d = Data("fieldnames", "@pys.field.names")
                    d.refs = ["null"]
                    for sub in self.classes.values():
                        if sub.tag > 0:
                            while len(d.refs) <= sub.tag:
                                d.refs.append("null")
                            d.refs[sub.tag] = self.sconst(own_name(sub.name))
                    self.consts.append(d)
                    self.fieldnames = True
                c = self.mload("str", self.maddr("%ptr", "@pys.field.names", tag))
            q = self.sconst("'")
            t = self.sconst("' object has no attribute '" + name + "'")
            m = self.rt("pys_str_add", "ptr", [f"ptr {q}", f"ptr {c}"])
            m = self.rt("pys_str_add", "ptr", [f"ptr {m}", f"ptr {t}"])
            self.raise_("AttributeError", m)
            self.place(l2)
        else:
            self.guard(bad, f"AttributeError: '{tname(o.t)}' object has no attribute '{name}'")
    if p.t == NONEVAR and not self.fieldcmp:
        return Val("null", "None")  # (a field that is always None, see none_field)
    if r == "":
        r = self.mem_load(Val(p.v, "&" + p.t)).v
    if is_opt(p.t) or is_union(p.t):
        self.wide[self.curfn.ll + r] = True  # (not narrowed, see coerce)
    v = Val(r, p.t)
    if box != "":
        self.dyn_id_read(v, box)
    return v

def gen_setfield(self, o: Val, p: Val, name: str, v: Val) -> None:
    # (its stores are of attribute name, which voids the facts of narrowed paths through an
    # attribute of that name and no others: unions.py's path_event)
    was = self.pfield
    self.pfield = name
    try:
        self.setfield_store(o, p, name, v)
    finally:
        self.pfield = was

def gen_setfield_store(self, o: Val, p: Val, name: str, v: Val) -> None:
    ci = self.classes[o.t]
    if name in ci.fextra and self.drying == 0 and v.t != "dyn":
        # Only newly reserved storage may widen here. Keep each concrete value
        # whole in a closed union; widening a list's item type would lose aliases.
        # A generated setter's Any input is coerced to this field, not evidence
        # that its storage should change to Any (numeric identity boxes depend on it).
        storage = self.field_root(ci, name)
        key = "cmpfield:" + comparison_storage_key(self, storage) + "." + name
        inferred = self.hint(key, p.t)
        combined = self.union_type([inferred, v.t])
        if not combined.startswith("!") and combined != inferred and not (combined == "dyn" and self.dyn_boxable(p.t) != ""):
            if self.hint(key) != combined:
                self.newhints[key] = combined
                comparison_record_write(self, name, combined)
                raise Rejoin()  # layout discovery is not a failed comparison body
    what = f"the value assigned to field '{name}' ({typestr(p.t)})" if is_opt(v.t) else ""
    # (a value of another type than an inferred field's may widen it, and an int a field's that
    # is annotated float, an enum member one annotated int or str: join_hint)
    was = self.join_at("field" if name in self.field_root(ci, name).fguess else "ann:field" if ann_site(p.t) and name in field_home(self, ci, name).fann else "", self.field_key(ci, name), p.t)
    cv = self.coerce(v, p.t, what)
    self.join_at(was[0], was[1], was[2])
    self.mem_store(Val(p.v, "&" + p.t), cv)
    if name in ci.fbox and (numeric_identity(p.t) or p.t == NONEVAR):
        box = self.fgep(o, ci.fbox[name])
        if len(self.fn.build.lazyflag) == 0 or not self.lazy_store(o, box, name):
            self.dyn_id_store(box, v, p.t)
    if name in ci.fflag:
        self.mem_store(Val(self.fgep(o, ci.fflag[name]), "&bool"), Val("true", "bool"))

def gen_is_prop(self, t: str, name: str) -> bool:
    # is attribute name of objects of type t a property (of the class or its specialization's template)
    if t not in self.classes:
        return False
    ci = self.classes[t]
    ms = self.classes[ci.origin].methods if ci.origin != "" else ci.methods
    return name in ms and ms[name].prop

def gen_prop_store(self, o: Val, name: str, v: Val | None) -> None:
    # o.name = v, or del o.name (v None), of a property: its setter (deleter), selected by the
    # object's class as a method call is; a class whose property has none raises CPython's
    # AttributeError, which names the object's class
    kind = "deleter" if v is None else "setter"
    key = name + "." + kind
    none = f"AttributeError: 'NoneType' object has no attribute '{name}' and no __dict__ for setting new attributes"
    args: list[Node] = []
    if v is not None:
        args.append(self.vnode(v))
    if self.frozen_store(o, name, v is None):
        return  # (a frozen dataclass's __setattr__ raises first)
    ci = self.classes[o.t]
    cs = [c for c in self.classes.values() if c.tag > 0 and self.derives(c.name, o.t)] if ci.tag > 0 else [ci]
    if len([c for c in cs if key not in c.methods]) == 0:
        self.call_fn(ci.methods[key], [o], args, none=none)
        return
    self.notnone(o, none)
    tag = self.mload('int', o.v) if len(cs) > 1 else ""
    end = self.label()
    reached = False
    narrow = dict(self.narrowed)
    for i in range(len(cs)):
        c = cs[i]
        nxt = self.label() if i + 1 < len(cs) else ""
        if nxt != "":
            arm = self.label()
            self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(c.tag), "int")).v, arm, nxt)
            self.place(arm)
        self.narrowed = dict(narrow)
        if key in c.methods:
            self.call_fn(c.methods[key], [Val(o.v, c.name)], args, direct=True)
        else:
            self.raise_("AttributeError", self.sconst(f"property '{name}' of '{short(c.name)}' object has no {kind}"))
        if not self.term:
            reached = True
            self.br(end)
        if nxt != "":
            self.place(nxt)
    self.narrowed = narrow
    if reached:
        self.place(end)

# ---- variables
