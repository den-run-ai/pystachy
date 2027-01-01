"""Interface values: Protocol classes as stored interfaces (#488).

A class whose base is typing.Protocol is an interface. A value of it is a pointer to an
immutable 16-byte box {table, object}: the object is an implementation's own pointer, never
copied, and the table a constant of adapter code pointers, one table for each implementation
type converted to the interface (null where the value is None). The interface's methods call
their table entry with the object, as a Callable's call calls its code with its env
(Gen.icall). Each entry is compiled once the program is complete, for the operations that
calls through the interface use (iface_finish): an implementation needs only what is called.
"""
from __future__ import annotations
from src.pystachy_compiler.coroutines import is_async
from src.pystachy_compiler.diagnostics import Unmade, where
from src.pystachy_compiler.ir import Data, Ins, Val
from src.pystachy_compiler.names import MULTIRUN, own_name, short
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.specs import BIG, EMPTYFS, HASATTR, SPECSHOW
from src.pystachy_compiler.syntax import Node, add_kid, mk, put_kid, put_kids
from src.pystachy_compiler.utils import clone, clsof, elem, gelem, is_aset, is_callable, is_clsval, is_const, is_dict, is_fset, is_gen, is_list, is_opt, is_set, is_sopt, is_tuple, is_union, is_vtuple, lib_file, lt, selem, takes_self, targs, tname, typestr, unopt

# the intrinsic that an interface method's body calls: its table entry (iface_call)
IFACE_CALL = "__pystachy_iface__"

# the operations that every interface has, which str(), repr() and truth tests call: appended to
# the Protocol's own methods where its body does not declare them
IMPLICIT = ["__repr__", "__str__", "__bool__"]

# An operator uses the declared signature but a separate table slot. Its
# lookup and the argument-order checks for p.__method__(...) are independent.
SPECIAL = "special|"

PROTOCOLS = ["typing.Protocol", "typing_extensions.Protocol"]

# the templates of the stored interfaces Iterator[T], which joins of distinct iterators give
# (iter_join): __next__ gives T and __iter__ an Iterator[T]; and Iterable[T], whose __iter__ gives
# an Iterator[T]. In a Protocol's methods, Iterator[X] and Iterable[X] annotate these (iface_ann)
ITERATOR = "typing$Iterator"
ITERABLE = "typing$Iterable"

# operations whose adapter uses the builtin form that CPython's own operation is, so that a
# builtin type (a list, a generator, a file) can implement them: next(o), iter(o), len(o), ...
BUILTIN_FORMS = {"__next__": "next", "__iter__": "iter", "__len__": "len", "__repr__": "repr", "__str__": "str", "__bool__": "bool", "__hash__": "hash", "__abs__": "abs"}

# and the operators that a builtin type implements: o + a, o == a, a in o, o[a] (operator_form)
BINOPS = {"__add__": "+", "__sub__": "-", "__mul__": "*", "__truediv__": "/", "__floordiv__": "//", "__mod__": "%", "__pow__": "**", "__matmul__": "@", "__and__": "&", "__or__": "|", "__xor__": "^", "__lshift__": "<<", "__rshift__": ">>"}
CMPOPS = {"__eq__": "==", "__ne__": "!=", "__lt__": "<", "__le__": "<=", "__gt__": ">", "__ge__": ">="}


class Iface:
    # an interface class (a Protocol class): its operations, in the order of its table
    def __init__(self, name: str):
        self.name = name
        self.ops: list[str] = []
        self.props: dict[str, bool] = {}  # the operations that read a property
        self.implicit: dict[str, bool] = {}  # the IMPLICIT operations its body does not declare
        self.used: dict[int, bool] = {}  # the slots that compiled code calls through
        # the slots whose method CPython reads before code that a call through the slot runs
        # first: a call with arguments or a star, or the method read as a value, p.m; of them
        # gearly, where that code may see or change what __getattr__ does (an argument other than
        # a constant or a bound local variable, iface_inert), and of those fearly, where it may
        # change a field (an argument that is not a bound global either) (iface_signature)
        self.early: dict[int, bool] = {}
        self.gearly: dict[int, bool] = {}
        self.fearly: dict[int, bool] = {}
        # the slots a call through which passes an argument by keyword or leaves out one with a
        # default, which binds them as the protocol's method does, not as what __getattr__ gives
        self.bound: dict[int, bool] = {}
        self.origin = ""  # an interface of type arguments: its template (iface_of)
        # the operations that the program's code asks of a value's object whatever its class,
        # which no method of the protocol declares (iface_op): format(), hash(), isinstance(),
        # == and != with a value of another type. By the operation's key (which no method's
        # name is): the types of its arguments after the object, its result's, the expression
        # that each implementation's entry returns, of its object _o and arguments _a0, ..., and
        # what errors name it by
        self.dargs: dict[str, list[str]] = {}
        self.dret: dict[str, str] = {}
        self.dexpr: dict[str, Node] = {}
        self.dshow: dict[str, str] = {}


class ITab:
    # the table of one implementation type's adapters for one interface
    def __init__(self, impl: str, iface: str, name: str, data: Data):
        self.impl = impl
        self.iface = iface
        self.name = name
        self.data = data
        self.codes: dict[int, str] = {}  # slot -> its adapter's symbol, once a call uses the slot
        self.early: dict[int, int] = {}  # slot -> the marks its entry was checked with (iface_level)
        self.mod = ""  # (the module of the code that converted to it)
        self.line = 0


def gen_protocol_base(self, n: Node) -> bool:
    # does a class's base n name typing.Protocol (or typing_extensions')
    return self.imported_ref(n) in PROTOCOLS


def gen_protocol_params(self, n: Node) -> list[str]:
    # the type variables of a class's base n when it is Protocol[T, U] (TypeVars, each once): a
    # generic interface (protocol_template); ["!"] for another subscript of Protocol; else []
    if n.kind != "index" or not self.protocol_base(n.kids[0]):
        return []
    out: list[str] = []
    for x in n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]:
        if x.kind != "name" or x.s not in self.typevars or x.s in self.tvtuples or x.s in out:
            return ["!"]
        out.append(x.s)
    return out


def gen_protocol_problem(self, name: str, c: Node, tvs: list[str]) -> str:
    # why class statement c of Protocol class name (generic with type variables tvs) is no
    # interface Pystachy compiles, or "": its methods take annotated parameters and give an
    # annotated result, which a table's entries take and give for every implementation; its body
    # holds methods (properties among them), a docstring, pass and ...
    if "!" in tvs:
        return "Protocol[...] takes TypeVars, each once (a TypeVarTuple is not supported)"
    for d in c.kids[1:]:
        if self.imported(d.s) not in ["typing.runtime_checkable", "typing_extensions.runtime_checkable"]:
            return f"Protocol {short(name)}: unsupported decorator @{short(d.s)}"
    seen: list[str] = []
    for d in c.kids[0].kids:
        if d.kind == "pass" or (d.kind == "expr" and (d.kids[0].kind == "str" or d.kids[0].kind == "ellipsis")):
            continue
        if d.kind != "def":
            return f"Protocol {short(name)}: a stored interface's members are its methods and properties (an attribute declaration is not supported yet: declare a property)"
        for x in d.kids[3:]:
            if x is d.kids[3] and is_async(d) and len([y for y in d.kids[4:] if y.s == "property"]) == 0:
                continue  # (an async method: one that returns a coroutine, protocol_class)
            if not (x.s == "property" and len(x.kids) == 0) and self.imported(x.s) != "abc.abstractmethod":
                return f"Protocol {short(name)}: unsupported decorator @{short(x.s)} on {d.s}"
        if d.s in seen:
            return f"Protocol {short(name)}: {d.s} is defined twice"
        if d.s == "__init__" or d.s == "__new__":
            return f"Protocol {short(name)}: {d.s} is not supported in a stored interface (a Protocol has no objects of its own)"
        seen.append(d.s)
        ps = d.kids[0].kids
        if len(ps) == 0 or ps[0].kind != "param":
            return f"method '{d.s}' of Protocol {short(name)} must take self as its first parameter"
        for p in ps[1:]:
            if p.kind != "param":
                return f"Protocol {short(name)}.{d.s}: *args and **kwargs are not supported in a stored interface's methods"
            if p.kids[0].kind == "noann":
                return f"Protocol {short(name)}.{d.s}: parameter '{p.s}' needs an annotation (a stored interface's methods take fixed types)"
        if d.kids[1].kind == "noann":
            return f"Protocol {short(name)}.{d.s}: the method needs a return annotation (a stored interface's methods give a fixed type)"
        if len([x for x in d.kids[3:] if x.s == "property"]) > 0 and len(ps) != 1:
            return f"Protocol {short(name)}.{d.s}: a property takes only self"
    return ""


def gen_protocol_class(self, name: str, c: Node, tvs: list[str], mod: str) -> None:
    # class statement c of Protocol class name, which protocol_problem accepts, as an interface
    # (see Iface): each method's body becomes the call of its table entry, and the implicit
    # operations are added. A generic one (type variables tvs) is a template whose P[X] names an
    # interface of its own (iface_spec): its statement then makes no class
    put_kids(c, c.kids[:1])
    kept: list[Node] = []
    ops: list[str] = []
    for d in c.kids[0].kids:
        if d.kind != "def":
            kept.append(d)
            continue
        aio = is_async(d)
        put_kids(d, d.kids[:3] + [x for x in d.kids[3:] if x.s == "property"])
        for p in d.kids[0].kids[1:]:
            put_kid(p, 0, self.iface_ann(p.kids[0]))
        # (an async method's entry returns the coroutine that its implementation's call makes, as
        # a method annotated Coroutine[None, None, R] does: declarations.py's corotype)
        put_kid(d, 1, mk("corotype", "", d.line, [self.iface_ann(d.kids[1])]) if aio else self.iface_ann(d.kids[1]))
        ops.append(d.s)
        kept.append(stub_def(d))
    for m in IMPLICIT:
        if m not in ops:
            kept.append(implicit_def(m, c.line))
    put_kids(c.kids[0], kept)
    if len(tvs) > 0:
        self.ifgeneric[name] = tvs
        self.ifnodes[name] = c
        self.ifmods[name] = mod
        return
    self.ifaces[name] = iface_info(name, c)


def gen_iface_ann(self, a: Node) -> Node:
    # annotation a of a Protocol's method, where Iterator[X] and Iterable[X] (typing's or
    # collections.abc's, also inside other types) annotate the stored interfaces of X: a value of
    # any iterator, or of any iterable, of X items (ITERATOR, ITERABLE)
    if a.kind == "str":
        return self.iface_ann(self.parse_expr(a.s))
    if a.kind == "index" and (a.kids[0].kind == "name" or a.kids[0].kind == "attr") and self.ann_base(a.kids[0]) in ["iterator", "iterable"]:
        return mk("ifacetype", ITERATOR if self.ann_base(a.kids[0]) == "iterator" else ITERABLE, a.line, [self.iface_ann(a.kids[1])])
    return mk(a.kind, a.s, a.line, [self.iface_ann(x) for x in a.kids])


def gen_iter_field_ann(self, a: Node) -> bool:
    # does annotation a (also as a string) name Iterable[X], also inside another type
    # (Iterable[int] | None, tuple[str, Iterable[int]]): one that iface_ann makes the stored
    # interface of X. Not one that also names Iterator (which annotates a generator there, as it
    # did), Any, a type variable or Literal (whose strings are values)
    if a.kind == "str":
        a = self.parse_expr(a.s)
    if self.any_in([a]) or self.typevar_in([a], []) != "":
        return False
    bases: list[str] = []
    ann_bases(self, a, bases)
    return "iterable" in bases and "iterator" not in bases and "literal" not in bases


def ann_bases(self, a: Node, out: list[str]) -> None:
    # what each subscripted name or attribute of annotation a is (ann_base)
    if a.kind == "index" and (a.kids[0].kind == "name" or a.kids[0].kind == "attr"):
        out.append(self.ann_base(a.kids[0]))
    for k in a.kids:
        ann_bases(self, k, out)


def iface_in(a: Node) -> bool:
    # does annotation a hold a stored interface (iface_ann's ifacetype)
    return a.kind == "ifacetype" or any([iface_in(k) for k in a.kids])


def gen_iter_field_class(self, st: Node) -> None:
    # Class statement st in a compilation that takes a class body's field annotated Iterable[X]
    # (span: Iterable[int]; diagnostics.ITERFIELDS, #1404), before admission reads its
    # annotations for its problems and for whether it is a class template. The field holds the
    # stored interface of X, a value of any iterable of X items, as a Protocol's method takes one
    # (iface_ann). So do the Iterable parameters of the __init__ of a class that declares one, or
    # derives from one that does, which then make it no class template: the object's fields are
    # typed by its class, as the declaration says, and an argument becomes the interface where
    # the call passes it. A decorated class (a dataclass), a NamedTuple, a generic class and a
    # class with a base that is no ordinary class of the program (an exception class, a builtin
    # type, Protocol) are left as they were
    node = st.kids[0] if st.kind == "subclass" else st
    if len(node.kids) != 1 or st.s in self.nts or st.s in self.tparams:
        return
    for b in st.kids[1:] if st.kind == "subclass" else []:
        if b.kind != "name" or b.s not in self.classes or self.classes[b.s].exc != "":
            return
    declares = False
    # its bases, each with its own: the first one's chain (a class template under an ordinary
    # class has its base in tbases) and the secondary ones (roles)
    todo = [b.s for b in st.kids[1:]] if st.kind == "subclass" else []
    seen: dict[str, bool] = {}
    while len(todo) > 0:
        c = todo.pop()
        if c in seen or c not in self.classes:
            continue
        seen[c] = True
        for d in self.classes[c].node.kids[0].kids:
            if d.kind == "annassign" and iface_in(d.kids[1]):
                declares = True
        todo.append(self.classes[c].base if self.classes[c].base != "" else self.tbases.get(c, ""))
        todo += self.classes[c].roles
    for d in node.kids[0].kids:
        if d.kind == "annassign" and d.kids[0].kind == "name":
            if iface_in(d.kids[1]):
                declares = True  # (as an admission that was backed out left it)
            elif self.iter_field_ann(d.kids[1]):
                declares = True
                put_kid(d, 1, self.iface_ann(d.kids[1]))
    for d in node.kids[0].kids if declares else []:
        if d.kind == "def" and d.s == "__init__" and len(d.kids) == 3:
            for p in d.kids[0].kids[1:]:
                if p.kind == "param" and self.iter_field_ann(p.kids[0]):
                    put_kid(p, 0, self.iface_ann(p.kids[0]))


def iface_copies(faces: dict[str, Iface]) -> dict[str, Iface]:
    # copies of interface records, which code compiled after mark A adds to (Iface.used, the
    # operations iface_op asks for): program.py's gen_normalized and gen_normal_carry
    out: dict[str, Iface] = {}
    for k in faces:
        f = faces[k]
        c = Iface(f.name)
        c.ops = list(f.ops)
        c.props = dict(f.props)
        c.implicit = dict(f.implicit)
        c.used = dict(f.used)
        c.early = dict(f.early)
        c.gearly = dict(f.gearly)
        c.fearly = dict(f.fearly)
        c.bound = dict(f.bound)
        c.origin = f.origin
        for x in f.dargs:
            c.dargs[x] = list(f.dargs[x])
        c.dret = dict(f.dret)
        c.dexpr = dict(f.dexpr)
        c.dshow = dict(f.dshow)
        out[k] = c
    return out


def iface_info(name: str, c: Node) -> Iface:
    # the operations of interface class name, whose class statement (stubbed) is c
    face = Iface(name)
    for d in c.kids[0].kids:
        if d.kind == "def":
            face.ops.append(d.s)
            if len(d.kids) > 3:
                face.props[d.s] = True
            if d.line == c.line and d.s in IMPLICIT:
                face.implicit[d.s] = True
    return face


def object_param(d: Node, name: str) -> bool:
    # Whether method d's parameter name is annotated object, by that name (declare_fn's test)
    if d.kind != "def" or len(d.kids) == 0:
        return False
    for p in d.kids[0].kids:
        if p.kind == "param" and p.s == name:
            return p.kids[0].kind == "name" and p.kids[0].s == "object"
    return False


def implicit_def(m: str, line: int) -> Node:
    # def m(self) -> str (bool for __bool__) of an interface that does not declare IMPLICIT m
    ret = mk("name", "bool" if m == "__bool__" else "str", line, [])
    params = mk("params", "0,-1", line, [mk("param", "self", line, [mk("noann", "", line, []), mk("noann", "", line, [])])])
    return stub_def(mk("def", m, line, [params, ret, mk("block", "", line, [])]))


def gen_iface_spec(self, c: str, a: Node) -> str:
    # P[X, Y] of generic Protocol c, annotation a's subscript: the interface whose methods take
    # and give the types its type variables are bound to (iface_make); or "!" and why not
    tvs = self.ifgeneric[c]
    xs = a.kids if a.kind == "tuple" else [a]
    if len(xs) != len(tvs):
        return f"!{short(c)}[...] takes {len(tvs)} type{'s' if len(tvs) != 1 else ''} ({', '.join([short(x) for x in tvs])}), not {len(xs)}"
    ts: list[str] = []
    for x in xs:
        t = self.ann(x)
        if t.startswith("!"):
            return t
        ts.append(t)
    return self.iface_of(c, ts)


def gen_iface_of(self, c: str, ts: list[str]) -> str:
    # the interface of template c (a generic Protocol, or ITERATOR) for types ts: one class for
    # each binding, named once for the whole compilation (Gen.ifspecs: the passes after the one
    # that made it make it again before their code, iface_respec, as a join hint may name it)
    key = c + "[" + ",".join(ts) + "]"
    if key in self.ifmade:
        return self.ifmade[key]
    if self.lazyspec:
        raise Unmade()  # (a late store's annotation: gen_late_fields, before any of it is recorded)
    self.fact_read("ifspecs")
    if key not in self.ifspecs:
        self.ifspecs[key] = [f"{c}-i{len(self.ifspecs) + 1}", c] + ts
    name = self.ifspecs[key][0]
    self.ifmade[key] = name
    line = self.line
    if c == ITERATOR:
        # Iterator[T]: __next__ gives T, __iter__ an Iterator[T] (of the same object, usually)
        node = mk("class", name, line, [mk("block", "", line, [op_def("__next__", [], ts[0], line), op_def("__iter__", [], name, line)])])
    elif c == ITERABLE:
        # Iterable[T]: __iter__ gives an Iterator[T], made of each object's own iterator
        node = mk("class", name, line, [mk("block", "", line, [op_def("__iter__", [], self.iface_of(ITERATOR, ts), line)])])
    else:
        node = clone(self.ifnodes[c])
        node.s = name
        line = node.line
        bindings: dict[str, str] = {}
        for i in range(len(ts)):
            bindings[self.ifgeneric[c][i]] = ts[i]
        for d in node.kids[0].kids:
            if d.kind == "def":
                for p in d.kids[0].kids[1:]:
                    put_kid(p, 0, self.bound_annotation(p.kids[0], bindings, name))
                if d.kids[1].kind != "noann":
                    put_kid(d, 1, self.bound_annotation(d.kids[1], bindings, name))
    for m in IMPLICIT:
        if len([d for d in node.kids[0].kids if d.kind == "def" and d.s == m]) == 0:
            add_kid(node.kids[0], implicit_def(m, node.line))
    SPECSHOW[name] = f"{short(c)}[{', '.join([typestr(t) for t in ts])}]"
    self.iface_make(name, c, node)
    self.line = line
    return name


def op_def(m: str, ps: list[str], ret: str, line: int) -> Node:
    # def m(self, _a0: A, ...) -> ret of a stored interface ITERATOR's, its types bound
    params = mk("params", "0,-1", line, [mk("param", "self", line, [mk("noann", "", line, []), mk("noann", "", line, [])])])
    for j in range(len(ps)):
        params.kids.append(mk("param", f"_a{j}", line, [mk("boundtype", ps[j], line, []), mk("noann", "", line, [])]))
    return stub_def(mk("def", m, line, [params, mk("boundtype", ret, line, []), mk("block", "", line, [])]))


def gen_iface_make(self, name: str, origin: str, node: Node) -> None:
    # interface class name, of class statement node (stubbed, its annotations bound), made while
    # declarations are made or code compiled: its methods are declared, and compiled now where
    # code is being compiled (a call compiles them otherwise: Gen.lazy)
    ci = ClassInfo(name, node)
    ci.mod = self.ifmods.get(origin, "")
    self.classes[name] = ci
    self.ifaces[name] = iface_info(name, node)
    self.ifaces[name].origin = origin
    sel = self.selfcls
    lib = self.lib
    line = self.line
    try:
        for d in node.kids[0].kids:
            if d.kind == "def":
                self.line = d.line
                self.lib = ci.mod != ""
                self.selfcls = name
                g = self.declare_fn(d, name)
                g.mod = ci.mod
                ci.methods[g.name] = g
        self.declare_fields(ci)  # (none, but the __init__ every class has: class_fields)
        self.selfcls = sel
        for f in ci.methods.values() if self.compiling else []:
            if f.ll not in self.compiled:
                fr = self.save()
                self.modlevel = False
                self.lenient = False
                try:
                    self.function(f, f.node.kids[2].kids)
                finally:
                    self.restore(fr)
    finally:
        self.selfcls = sel
        self.lib = lib
        self.line = line


def gen_iface_respec(self) -> None:
    # the interfaces of type arguments that earlier passes made (iface_of), made again in their
    # order before any code is compiled: a join hint of this pass may name one
    self.fact_read("ifspecs")
    for key in [k for k in self.ifspecs]:
        spec = self.ifspecs[key]
        if spec[1] == ITERATOR or spec[1] == ITERABLE or spec[1] in self.ifgeneric:
            self.iface_of(spec[1], spec[2:])


def gen_iface_use(self, f: FnInfo, args: list[Node]) -> None:
    # a call of method f of an interface with arguments args: its table slot is used (iface_finish
    # compiles it), and early where args are some, which CPython evaluates after it reads the
    # method, gearly and fearly as they may run code (iface_signature)
    face = self.ifaces[f.cls]
    if f.name in face.ops:
        k = face.ops.index(f.name)
        face.used[k] = True
        if len(args) > 0 and self.drying == 0:
            face.early[k] = True
            if len([a for a in args if not self.iface_inert(a, False)]) > 0:
                face.gearly[k] = True
            if len([a for a in args if not self.iface_inert(a, True)]) > 0:
                face.fearly[k] = True
        if self.drying == 0 and (len(args) < len(f.params) - 1 or len([a for a in args if a.kind == "kw" or a.kind == "dstar"]) > 0):
            face.bound[k] = True


def gen_iface_inert(self, a: Node, glob: bool) -> bool:
    # does evaluating argument a of a call through an interface run no code, and raise nothing, so
    # that it cannot change or fail before the method that CPython reads first, or (a local)
    # change where code that reading it runs, __getattr__'s, cannot see (iface_use): a constant, a
    # function's local variable that flow found bound and no closure assigns or takes from it,
    # or, where glob (the read runs no code: a field's), a global variable or function that
    # read() reads unchecked
    e = a.kids[0] if a.kind == "kw" else a
    if is_const(e):
        return True
    if e.kind != "name" or e.chk:
        return False
    f = self.curfn
    if not self.modlevel and e.s in self.ltype:
        return e.s not in self.nlw and not (f.clo >= 0 and e.s in self.closures[f.clo].caps)
    return glob and (e.s in self.gtypes or e.s in self.funcs) and not (self.foreign(e.s) and e.s in self.gflag)


def gen_iface_early(self, t: str, name: str) -> None:
    # p.name of interface t read before code that a call through it runs: read as a value
    # (method_value), where CPython reads the object's attribute and a call through the value
    # reads it later, or called with stars, whose iterables CPython evaluates after it reads it
    # (star_call: they may unpack no argument). The slot is early, gearly and fearly:
    # iface_signature
    face = self.ifaces[t]
    if name in face.ops and self.drying == 0:
        face.early[face.ops.index(name)] = True
        face.gearly[face.ops.index(name)] = True
        face.fearly[face.ops.index(name)] = True


def iface_level(face: Iface, k: int) -> int:
    # the marks of slot k of interface face that iface_signature checks, as bits: 1 early,
    # 2 gearly, 4 fearly, 8 bound
    return (1 if k in face.early else 0) + (2 if k in face.gearly else 0) + (4 if k in face.fearly else 0) + (8 if k in face.bound else 0)


def gen_iface_item(self, t: str) -> str:
    # the type of the items of an iterator of type t (a class with __next__, an interface among
    # them, a generator, a file), or "" where t is no iterator
    if is_gen(t):
        return gelem(t)
    if t == "file":
        return "str"
    if self.is_iterator(t):
        return self.next_type(t)
    return ""


def gen_iface_widens(self, body: list[Node], name: str, t: str, vt: str) -> bool:
    # may a store of a value of type vt widen variable name of type t, which code body annotates
    # (join_hint): where its annotation types nothing (Iterator[T] and Iterable[T] annotations, also
    # inside a list's or dict's, tmpl_ann) and the join is the Iterator[T] interface of distinct
    # iterators (iter_join), as the variable's value, a list's items or a dict's values
    a = ann_node(body, name)
    if a is None or not self.tmpl_ann(a):
        return False
    j = self.join_type(t, vt)
    return self.is_iface(j) or (is_list(j) and self.is_iface(elem(j))) or (is_dict(j) and self.is_iface(targs(j)[1]))


def ann_node(body: list[Node], name: str) -> Node | None:
    # the annotation of variable name in code body (into blocks, as ann_target looks), or None
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        if st.kind == "annassign" and st.kids[0].kind == "name" and st.kids[0].s == name:
            return st.kids[1]
        for kid in st.kids:
            found: Node | None = None
            if kid.kind == "block":
                found = ann_node(kid.kids, name)
            elif kid.kind == "except":
                found = ann_node(kid.kids[1].kids, name)
            if found is not None:
                return found
    return None


def gen_iter_join(self, a: str, b: str) -> str:
    # the type of a value that is an iterator of type a or one of type b, distinct types of which
    # no other join is (a class and its base class join as the base: join): the stored interface
    # Iterator[T] (iface_of), where both give items of type T, or one gives ints and the other
    # promoting ints (T is the promoting int, which the other's ints become, bigints.py); ""
    # otherwise. Its values hold either object, which calls of next(), iter() and loops advance as
    # their own. (A display in a module that compiles Any dynamically keeps its Any items: expr)
    if a == b or self.rtmode or self.join(a, b) != "":
        return ""
    ta = self.iface_item(a)
    tb = self.iface_item(b)
    t = ta if ta == tb else (BIG if (ta == BIG and tb == "int") or (ta == "int" and tb == BIG) else "")
    if t == "" or "?" in t:
        return ""
    if self.iface_impl(a) != "" or self.iface_impl(b) != "":
        return ""
    if self.is_iface(a) and self.ifaces[a].origin == ITERATOR:
        return a if not self.is_iface(b) and ta == t else ""
    if self.is_iface(b) and self.ifaces[b].origin == ITERATOR:
        return b if not self.is_iface(a) and tb == t else ""
    if self.is_iface(a) or self.is_iface(b):
        return ""
    return self.iface_of(ITERATOR, [t])


def stub_def(d: Node) -> Node:
    # def d with the body of an interface's method: return __pystachy_iface__(self, a, b), each
    # parameter passed on as the table entry's argument
    args = [mk("name", p.s, d.line, []) for p in d.kids[0].kids]
    call = mk("call", "", d.line, [mk("name", IFACE_CALL, d.line, [])] + args)
    put_kid(d, 2, mk("block", "", d.line, [mk("return", "", d.line, [call])]))
    return d


def gen_is_iface(self, t: str) -> bool:
    # is t an interface class (a value of it: a box of a table and an object, or None)
    return t in self.ifaces


def gen_iface_reflect(self, t: str, what: str) -> None:
    # an error where what (type(), isinstance(), hash(), ...) needs the class of a value of
    # static type t that an interface is: only the run time knows its object's class (#487)
    if self.is_iface(t):
        self.err(f"{what} of a value of {typestr(t)} is not supported: its object's class is known only when the program runs (#487)")


def gen_iface_call(self, args: list[Node]) -> Val:
    # __pystachy_iface__(self, a, b) in a method of an interface (protocol_class): the call of the
    # entry of its operation in self's table, with self's object and the arguments, which have
    # the method's types (self is not None: its caller checked)
    f = self.curfn
    if f.cls not in self.ifaces:
        self.err(f"name '{IFACE_CALL}' is not defined")
    k = self.ifaces[f.cls].ops.index(f.name)
    o = self.expr(args[0], "")
    vals = [self.expr(a, "") for a in args[1:]]
    tab = self.mload('%ptr', o.v)
    obj = self.mload('env', self.maddr('%ptr', o.v, '1', True))  # (its object: a closure's env's word, as icall takes it)
    code = self.mload('%ptr', self.maddr('%ptr', tab, str(k), True))
    return self.icall(code, obj, vals, f.ret)


def gen_iface_obj(self, v: Val) -> Val:
    # the object that a value of an interface holds (null for None), as identity sees it
    if not self.is_iface(v.t):
        return v
    if v.v in self.nn:
        return Val(self.mload('env', self.maddr('%ptr', v.v, '1', True)), "env")
    start = self.cur
    some = self.label()
    end = self.label()
    ph = Ins("phi", "env", "")
    self.incoming(ph, "null", start)
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, end, some)
    self.place(some)
    o = self.mload('env', self.maddr('%ptr', v.v, '1', True))
    self.incoming(ph, o, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), "env")


def gen_iface_impl(self, t: str) -> str:
    # why a value of type t cannot be held by an interface, or "": it must be a reference, whose
    # pointer the box holds
    if t == "None" or t == "dyn" or is_opt(t) or lt(t) != "ptr" or t.startswith("fn[") or t == "exc" or t == "exctype":
        return f"an interface value cannot hold a value of type {typestr(t)} (it holds objects, containers, generators and files)"
    if is_union(unopt(t)):
        # (its box would stand for the object, which is and id() must see: convert each member)
        return f"a union's value converts once narrowed to one class (isinstance() first), not as {typestr(t)}"
    if is_callable(unopt(t)):
        return f"a {typestr(t)} is not an implementation: annotate a callback with Callable[[A], R] rather than a protocol with __call__"
    return ""


def gen_to_iface(self, v: Val, t: str) -> Val:
    # v as a value of interface t: a new box of the table of v's type for t and v itself; a
    # value of a class that is None stays None (null)
    why = self.iface_impl(v.t)
    if why != "":
        self.err(f"expected {typestr(t)}, got {typestr(v.t)}: {why}")
    if len(MULTIRUN) > 0:
        self.multirun_keep(v.t, t)
    if self.is_iface(v.t):
        # (its table would call the other interface's, and its box hold the other's box, whose
        # object identity must see through: not supported yet)
        self.err(f"a value of {typestr(v.t)} as a value of {typestr(t)} is not supported: convert the object itself")
    tab = self.iface_table(v.t, t)
    if v.t not in self.classes or v.v in self.nn:
        return self.iface_box(tab, v.v, t)
    start = self.cur
    some = self.label()
    end = self.label()
    ph = Ins("phi", t, "")
    self.incoming(ph, "null", start)
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, end, some)
    self.place(some)
    b = self.iface_box(tab, v.v, t)
    self.incoming(ph, b.v, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), t)


def gen_iface_box(self, tab: str, obj: str, t: str) -> Val:
    # a new box of table tab and object obj, a value of interface t (the collector scans it: it
    # keeps the object alive)
    b = self.rt("pys_alloc", "ptr", ["i64 16"])
    self.mstore('%ptr', tab, b)
    self.mstore('%ptr', obj, self.maddr('%ptr', b, '1', True))
    self.nn[b] = True
    return Val(b, t)


def gen_iface_table(self, impl: str, t: str) -> str:
    # the symbol of the table of implementation type impl for interface t: a constant whose
    # entries iface_finish compiles, those that the program calls
    key = impl + " " + t
    if key in self.itabs:
        return self.itabs[key].name
    if self.drying > 0:
        return "null"  # (dry's code is dropped: a conversion it types needs no table)
    name = f"@it.{len(self.itabs)}"
    d = Data("itab", name)
    self.consts.append(d)
    tab = ITab(impl, t, name, d)
    tab.mod = self.curfn.mod
    tab.line = self.line
    self.itabs[key] = tab
    return name


def gen_iface_finish(self) -> bool:
    # compile the entries the tables still lack, of the slots that calls through their interfaces
    # use (which compiling them can add to); whether it compiled one
    did = False
    for key in [k for k in self.itabs]:
        tab = self.itabs[key]
        face = self.ifaces[tab.iface]
        for k in range(len(face.ops)):
            if k in face.used and k not in tab.codes:
                level = iface_level(face, k)  # (as the entry is checked: iface_signature)
                tab.codes[k] = self.iface_adapter(tab, k)
                tab.early[k] = level
                did = True
            elif k in tab.codes and (iface_level(face, k) | tab.early.get(k, 0)) != tab.early.get(k, 0) and face.ops[k] not in face.dargs and face.ops[k] not in face.props and face.ops[k] in self.classes[tab.iface].methods:
                # (an entry made before code that marks the slot further was compiled: checked again)
                op = face.ops[k]
                level = iface_level(face, k)
                why = self.iface_signature(tab, k, self.classes[tab.iface].methods[op])
                if why != "":
                    self.making.append(f"making the table of {typestr(tab.impl)} as {typestr(tab.iface)} (for {op}), converted at {where(tab.line)}")
                    self.line = tab.line
                    self.err(why)
                    self.making.pop()
                tab.early[k] = level
    return did


def gen_iface_tables(self) -> None:
    # each table's entries, once the program is complete (null for an operation nothing calls)
    for tab in self.itabs.values():
        face = self.ifaces[tab.iface]
        tab.data.refs = [tab.codes[k] if k in tab.codes else "null" for k in range(len(face.ops))]


def gen_iface_adapter(self, tab: ITab, k: int) -> str:
    # the code of entry k of table tab: a function R(ptr object, A a0, B a1) of the interface's
    # operation's types, whose body is the operation on the object, of the implementation's type:
    # o.name(a0, a1), o.name for a property, or the builtin form of an operation that has one
    # (next(o), len(o), ...). Its result is converted to R, as a return statement converts it
    face = self.ifaces[tab.iface]
    slot = face.ops[k]
    special = slot.startswith(SPECIAL)
    op = slot[len(SPECIAL):] if special else slot
    line = tab.line
    derived = op in face.dargs
    m = self.classes[tab.iface].methods[op] if not derived else None
    ps = face.dargs[op] if derived else m.ptypes[1:] if m is not None else []
    ll = f"@cv.{self.ncv}"
    self.ncv += 1
    f = FnInfo("<interface>", ll, mk("def", "<interface>", line, []), "")
    f.params = ["_o"] + [f"_a{j}" for j in range(len(ps))]
    f.ptypes = [tab.impl] + ps
    f.defaults = [mk("noann", "", line, []) for _ in f.params]
    f.dglob = ["" for _ in f.params]  # (a record built here, as gen_adapter builds its own)
    f.dtypes = ["" for _ in f.params]
    f.ret = face.dret[op] if derived else m.ret if m is not None else "None"
    f.mod = tab.mod
    o = mk("name", "_o", line, [])
    a: list[Node] = []
    for j in range(len(ps)):
        x = mk("name", f"_a{j}", line, [])
        a.append(x if m is None or m.npos < 0 or j + 1 < m.npos else mk("kw", m.params[j + 1], line, [x]))
    # Builtin operations have their own fallbacks, including object.__str__.
    # Explicit calls of methods supplied by a field or __getattr__ must
    # instead evaluate the attribute. An explicit __bool__ never falls back.
    builtin = tab.impl not in self.classes
    fallback = (op == "__str__" or op == "__repr__") and (builtin or op not in self.classes[tab.impl].ftypes)
    # Inheriting a builtin container's iteration provides a real class slot,
    # even with an unrelated __getattr__. A field can shadow only the explicit read.
    base = self.bkind(tab.impl)
    inherited_iter = op == "__iter__" and not builtin and (base != "" or tab.impl in self.nts)
    iteration = (op == "__next__" or op == "__iter__") and (special or builtin or op in self.classes[tab.impl].methods or (inherited_iter and op not in self.classes[tab.impl].ftypes))
    parts = op.split("|", 2) if derived else []
    if derived and (parts[0] == "==" or parts[0] == "!=") and self.unequal_types(parts[2], tab.impl):
        # (a number or str and an object of a class that defines no __eq__ or __ne__: CPython
        # compares them by identity, never the same, as unions' members are compared)
        e = mk("False" if parts[0] == "==" else "True", "", line, [])
    elif derived:
        e = with_line(clone(face.dexpr[op]), line)  # (an operation the protocol does not declare: iface_op)
    elif op in face.props:
        e = mk("attr", op, line, [o])
    elif op in BUILTIN_FORMS and len(ps) == 0 and (fallback or iteration or (special and op in IMPLICIT) or (builtin and op != "__bool__")):
        e = mk("call", "", line, [mk("name", BUILTIN_FORMS[op], line, []), o])
    elif not special and op == "__bool__" and base != "" and op not in self.classes[tab.impl].methods and op not in self.classes[tab.impl].ftypes and "__getattr__" in self.classes[tab.impl].methods:
        # A list or dict inherits truth through __len__, but not __bool__.
        # Its explicit __bool__() can call what the subclass's hook returns.
        lookup = mk("call", "", line, [mk("attr", "__getattr__", line, [o]), mk("str", op, line, [])])
        e = mk("call", "", line, [lookup] + a)
    elif tab.impl not in self.classes and operator_form(op, len(a)) != "":
        e = operator_expr(op, o, a, line)  # (a builtin type's operator: o[a0], a0 in o, o + a0, ...)
    else:
        e = mk("call", "", line, [mk("attr", op, line, [o])] + a)
    body = [mk("return", "", line, [e])]
    if builtin and not special and op == "__hash__" and len(ps) == 0 and op not in face.props:
        # Mutable containers set __hash__ to None. An explicit call tries
        # to call that value, whereas hash(p) has its own unhashable error.
        if is_list(tab.impl) or is_dict(tab.impl) or (is_set(tab.impl) and not is_fset(tab.impl)):
            msg = mk("str", "'NoneType' object is not callable", line, [])
            body = [mk("raise", "", line, [mk("call", "", line, [mk("name", "TypeError", line, []), msg])])]
    if (op.startswith("read|") or op.startswith("value|")) and f.ret == "None":
        # A bound method retains its receiver and needs no work here. Reading
        # a property, a possibly unassigned field or a __getattr__ result can
        # run code or raise even when the result is never called.
        attr = parts[1]
        body = []
        if builtin:
            # Reuse the builtin attribute inventory behind hasattr(). A
            # missing method raises at the read, even without a later call.
            b = tname(tab.impl)
            if b in HASATTR and attr not in HASATTR["any"].split() and attr not in HASATTR[b].split():
                msg = mk("str", f"'{b}' object has no attribute '{attr}'", line, [])
                body = [mk("raise", "", line, [mk("call", "", line, [mk("name", "AttributeError", line, []), msg])])]
        else:
            c = self.classes[tab.impl]
            # A builtin base supplies its own members only. Missing names
            # can still call the subclass's hook or raise AttributeError.
            inherited = base != "" and attr in HASATTR[base].split()
            if tab.impl in self.nts:
                inherited = attr in HASATTR["tuple"].split() or attr in ["_asdict", "_replace", "_make", "__replace__", "_fields", "_field_defaults", "__match_args__", "__annotations__", "__module__", "__slots__", "__orig_bases__", "__firstlineno__", "__static_attributes__"]
            if attr in c.ftypes or (attr in c.methods and c.methods[attr].prop):
                body = [mk("iface_read", op, line, [e])]
            elif attr not in c.methods and attr not in HASATTR["any"].split() and not inherited:
                if "__getattr__" in c.methods:
                    body = [mk("iface_read", op, line, [e])]
                elif c.tag > 0 and c.exc == "" and base == "" and tab.impl not in self.nts:
                    # Only a subclass may supply this attribute. Its getter or
                    # hook must run even if the value is never called.
                    body = [mk("iface_read", op, line, [o])]
                elif not any(x.name != tab.impl and self.derives(x.name, tab.impl) for x in self.classes.values()):
                    msg = mk("str", f"'{own_name(tab.impl)}' object has no attribute '{attr}'", line, [])
                    body = [mk("raise", "", line, [mk("call", "", line, [mk("name", "AttributeError", line, []), msg])])]
    if e.kind == "assign" or e.kind == "del":
        body = [e]  # (o[a0] = a1, del o[a0]: statements, whose operation returns None)
    if e.kind == "iface_member":
        body = [e]  # (a0 in o, as the object's class answers it: iface_member_entry returns it)
    if e.kind == "iface_lenhint":
        body = [e]  # (list(o)'s length hint, as the object's class gives it: iface_lenhint_entry)
    if ((op in face.implicit and (op == "__repr__" or op == "__str__")) or op == "format()") and (is_gen(tab.impl) or tab.impl == "file"):
        # (Pystachy prints neither: a list of the interface's values has a repr that may never
        # print one, which CPython prints by its address, <generator object f at 0x...>; and
        # format() of one is its str())
        what = "a generator" if is_gen(tab.impl) else "a file"
        msg = mk("str", f"{'format' if op == 'format()' else op[2:-2]}() of {what} held by a value of {typestr(tab.iface)} is not supported", line, [])
        body = [mk("raise", "", line, [mk("call", "", line, [mk("name", "NotImplementedError", line, []), msg])])]
    if not special and op in ["__bool__", "read|__bool__", "value|__bool__", "capture|__bool__"] and len([c for c in self.classes.values() if ("__bool__" in c.methods or "__bool__" in c.fields or "__bool__" in c.ftypes or "__getattr__" in c.methods) and (self.derives(c.name, tab.impl) or self.derives(tab.impl, c.name))]) == 0:
        # (an explicit p.__bool__ lookup: a builtin type that an interface holds, and
        # a class that defines none in its hierarchy, has no __bool__, and CPython's lookup raises;
        # a field's callable, or what __getattr__ gives, is called as o.__bool__() calls it)
        name = mk("attr", "__name__", line, [mk("call", "", line, [mk("name", "type", line, []), o])])
        msg = mk("binop", "+", line, [mk("binop", "+", line, [mk("str", "'", line, []), name]), mk("str", "' object has no attribute '__bool__'", line, [])])
        body = [mk("raise", "", line, [mk("call", "", line, [mk("name", "AttributeError", line, []), msg])])]
    self.making.append(f"making the table of {typestr(tab.impl)} as {typestr(tab.iface)} (for {face.dshow[op] if derived else op}), converted at {where(line)}")
    why = self.iface_signature(tab, k, m) if m is not None and op not in face.props else ""
    if special and not inherited_iter and op not in IMPLICIT and tab.impl in self.classes and op not in self.classes[tab.impl].methods:
        c = self.classes[tab.impl]
        if op in c.ftypes or "__getattr__" in c.methods:
            # A field or __getattr__ cannot supply a special method. Refuse
            # cases needing another fallback or a subclass's own slot.
            failure = missing_special(op, short(tab.impl))
            if failure == "" or self.bkind(tab.impl) != "" or tab.impl in self.nts or any(x.name != tab.impl and self.derives(x.name, tab.impl) for x in self.classes.values()):
                why = f"{short(tab.impl)} does not implement {typestr(tab.iface)}.{op}() on its class: an operator cannot use a field or __getattr__ (call the method explicitly)"
            else:
                why = ""
                body = [mk("raise", "", line, [mk("call", "", line, [mk("name", "TypeError", line, []), mk("str", failure, line, [])])])]
    f.node.kids = [mk("params", "-1,-1", line, []), mk("noann", "", line, []), mk("block", "", line, body)]
    if why == "" and m is not None and tab.impl not in self.classes and operator_form(op, len(a)) == "cmp" and builtin_head(ps[0]) != builtin_head(tab.impl):
        # (only an explicit call p.__eq__(x) reaches a comparison method's entry: == and != of a
        # protocol value are iface_eq's. A builtin type's method returns NotImplemented for an
        # argument of another type, None among them, where the entry's o == a0 gives a bool)
        why = f"{typestr(tab.impl)} does not implement {typestr(tab.iface)}.{op}() here: {typestr(tab.impl).split('[')[0]}.{op}() returns NotImplemented for an argument of another type, which a {typestr(ps[0])} may be, where this entry would give {CMPOPS[op]}'s result (annotate the parameter with the implementation's type, or compare with {CMPOPS[op]})"
    if m is not None and ("" in ps or f.ret == ""):
        # (a parameter or result annotated object, Any or a TypeVar of the method alone, which
        # the method's declaration leaves to each call: declare_fn. A table's entry takes and
        # gives one type for every implementation)
        what = f"parameter '{m.params[ps.index('') + 1]}'" if "" in ps else "result"
        why = f"{typestr(tab.iface)}.{op}(): its {what} has no fixed type (annotated object, Any or a TypeVar of the method alone), which a call through a stored interface needs: annotate it with a type or a union of types"
    if why != "":
        self.line = line
        self.err(why)
    fr = self.save()
    self.modlevel = False
    self.lenient = False
    self.line = line
    self.function(f, body)
    self.restore(fr)
    self.making.pop()
    return ll


def check_method_read(self, op: str, attr: str, t: str) -> None:
    # The caller represents an observed method by its receiver. A non-callable
    # would incorrectly test callable and true, and compare unequal to None.
    if op.startswith("value|") and not self.term and self.callable_type(t) != 1:
        self.err(f"reading method '{attr}' as a value requires a known callable, got {typestr(t)}")


def iface_read(self, n: Node) -> None:
    attr = n.s.split("|")[1]
    if n.kids[0].kind == "attr":
        v = self.expr(n.kids[0], "")
        check_method_read(self, n.s, attr, v.t)
        return
    # The adapter receives the concrete object, never the interface box or
    # None. Dispatch as getattr does, but the results need no common type.
    obj = self.expr(n.kids[0], "")
    end = self.label()
    for leaf in self.refl_split_class(obj):
        self.place(leaf.label)
        self.line = n.line
        c = self.classes[leaf.c]
        # A hook on a further subclass cannot run in this exact-class arm.
        if attr in c.methods and c.methods[attr].prop:
            if "__getattr__" in c.methods:
                v = self.expr(mk("attr", attr, n.line, [self.vnode(leaf.v)]), "")
            else:
                v = self.call_fn(c.methods[attr], [leaf.v], [])
            check_method_read(self, n.s, attr, v.t)
        elif attr in c.ftypes:
            if attr in c.fflag:
                self.getfield(leaf.v, self.field(leaf.v, attr), attr, "__getattr__" not in c.methods)
            check_method_read(self, n.s, attr, c.ftypes[attr])
        elif attr not in c.methods and self.has(leaf.c, attr) == 0:
            if "__getattr__" in c.methods:
                v = self.call_fn(c.methods["__getattr__"], [leaf.v], [mk("str", attr, n.line, [])])
                check_method_read(self, n.s, attr, v.t)
            else:
                self.raise_("AttributeError", self.sconst(f"'{own_name(leaf.c)}' object has no attribute '{attr}'"))
        self.br(end)
    self.place(end)


def missing_special(op: str, name: str) -> str:
    # Operations with no other fallback when the class lacks its slot.
    if op == "__getitem__":
        return f"'{name}' object is not subscriptable"
    if op == "__setitem__":
        return f"'{name}' object does not support item assignment"
    if op == "__delitem__":
        return f"'{name}' object doesn't support item deletion"
    if op == "__len__":
        return f"object of type '{name}' has no len()"
    if op == "__call__":
        return f"'{name}' object is not callable"
    if op == "__abs__":
        return f"bad operand type for abs(): '{name}'"
    if op == "__neg__" or op == "__pos__" or op == "__invert__":
        sign = "-" if op == "__neg__" else "+" if op == "__pos__" else "~"
        return f"bad operand type for unary {sign}: '{name}'"
    return ""


def builtin_accepts_object(self, op: str, j: int, t: str) -> bool:
    # A builtin has no FnInfo. Accept only slots whose lowering handles
    # an object box without first converting it to a narrower type.
    if j != 1:
        return False
    if is_list(t):
        if op == "append":
            return elem(t) == "dyn"
        return op in ["__contains__", "index", "count", "remove"] and (elem(t) == "dyn" or self.list_id_kind(t) != 0 or self.list_object_searchable(t))
    if op == "__contains__":
        if is_dict(t):
            return targs(t)[0] in ["dyn", "int"]
        if is_set(t):
            return selem(t) in ["dyn", "int"]
        return is_tuple(t) or is_vtuple(t)
    return False


def member_accepts_object(self, c: ClassInfo, op: str, j: int) -> bool:
    # Callable stores the result first, then positional parameters.
    if op in c.ftypes:
        t = c.ftypes[op]
    elif self.bkind(c.name) != "":
        return builtin_accepts_object(self, op, j, self.bbase(c.name))
    elif "__getattr__" in c.methods:
        t = c.methods["__getattr__"].ret
    else:
        return False
    if not is_callable(unopt(t)):
        return False
    ts = targs(unopt(t))
    return j < len(ts) and ts[j] == "dyn"


def gen_iface_signature(self, tab: ITab, k: int, m: FnInfo) -> str:
    # why a call of interface method m (operation op) through table tab could pass its object's
    # method other arguments than CPython passes it, or "". Each call binds its arguments to m's
    # parameters, and the table's entry passes them on (by position, or by name where m takes
    # them only so: iface_adapter). CPython binds them to the implementation's own parameters:
    # a keyword argument by its name, and a parameter left out takes the implementation's default.
    # So each method a call can reach (an override in a subclass too) takes each of m's
    # parameters in the same place, by m's name where a call may name it, with the same literal
    # default where m has one; a builtin type's method takes them by position only, and no default
    # (its defaults and names are not the protocol's). An operator method's (a dunder's) names do
    # not count: a call through the protocol passes its arguments by position (iface_kwcall)
    op = m.name
    shown = f"{typestr(tab.iface)}.{op}()"
    named = not (op.startswith("__") and op.endswith("__"))
    # Explicit calls can observe a late lookup of a field or __getattr__
    # result. Operators using the same name have their own slot and do not
    # inherit those marks. A saved method retains only the receiver, so its
    # eventual call cannot recover a previously read callable.
    face = self.ifaces[tab.iface]
    late = k in face.early
    glate = k in face.gearly
    flate = k in face.fearly
    bound = k in face.bound  # (iface_use)
    objects = [j for j in range(1, len(m.params)) if m.ptypes[j] == "dyn" and object_param(m.node, m.params[j])]
    if tab.impl not in self.classes:
        for j in objects:
            if not builtin_accepts_object(self, op, j, tab.impl):
                return f"{typestr(tab.impl)} does not implement {shown} here: the builtin method cannot take every object for '{m.params[j]}'"
        return opaque_signature(m, op, named, f"{typestr(tab.impl)} does not implement {shown} here", f"{typestr(tab.impl)}.{op}()")
    for c in self.classes.values():
        if not self.derives(c.name, tab.impl):
            continue
        if op not in c.methods:
            # (a builtin base's method, class C(list), or a field's callable: neither is a method
            # whose parameters are known here; a class that has neither lacks the method, which
            # the entry reports)
            if op in c.fields or self.bkind(c.name) != "":
                callee = f"the callable in field {short(c.name)}.{op}" if op in c.fields else f"{self.bkind(c.name)}.{op}(), a base class's method"
                why = opaque_signature(m, op, named, f"{short(c.name)} does not implement {shown} here", callee)
                if why != "":
                    return why
            field = op in c.fields or op in c.ftypes
            for j in objects:
                if not member_accepts_object(self, c, op, j):
                    return f"{short(c.name)} does not implement {shown} here: the callable for '{op}' cannot take every object for '{m.params[j]}' (define a method with an object parameter)"
            if bound and not field and self.bkind(c.name) == "" and "__getattr__" in c.methods:
                # (what __getattr__ gives takes the arguments the protocol's method binds, by
                # position, and its defaults: as a field's callable does, above)
                why = opaque_signature(m, op, named, f"{short(c.name)} does not implement {shown} here", f"what {short(c.name)}.__getattr__() gives for '{op}'")
                if why != "":
                    return why
            if (flate and field) or (glate and self.bkind(c.name) == "" and "__getattr__" in c.methods):
                # (the entry reads o.op where the call runs, after the call's arguments, and a
                # method read from the value, m = p.op, reads it where m is called: CPython reads
                # the attribute first, and an argument, or code in between, may store another)
                what = f"the callable in field {short(c.name)}.{op}" if flate and field else f"what {short(c.name)}.__getattr__() gives for '{op}'"
                return f"{short(c.name)} does not implement {shown} here: {what} is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method {op}() that calls it)"
            continue
        g = c.methods[op]
        if g.prop and not late and len(m.params) == 1:
            continue  # (the protocol's method takes no parameter: the getter's are not checked)
        if g.prop and late:
            return f"{short(c.name)} does not implement {shown} here: {short(c.name)}.{op} is a property, which is read when the call runs, after its arguments are evaluated, where CPython reads it before them (define a method {op}() that calls its value)"
        off = 0 if takes_self(g) else -1  # (a static or class method's parameters: no self)
        impl = f"{short(c.name)}.{op}()"
        for j in range(1, len(m.params)):
            name = m.params[j]
            i = j + off
            if j < m.npos:
                if i < 0 or i >= len(g.params) or i >= g.npos or i == g.vararg or i == g.kwarg:
                    return f"{impl} does not implement {shown}: it takes no positional parameter for '{name}'"
                if j >= m.posonly and named and (g.params[i] != name or i < g.posonly):
                    return f"{impl} does not implement {shown}: its parameter for '{name}' is {'positional-only' if i < g.posonly else repr(g.params[i])}, and a call through the protocol may pass '{name}' by keyword (take it as '{name}', not positional-only, or declare the protocol's parameter positional-only, before /)"
            else:
                if name not in g.params or g.params.index(name) < g.posonly or g.params.index(name) == g.vararg or g.params.index(name) == g.kwarg:
                    return f"{impl} does not implement {shown}: it takes no parameter '{name}' by keyword"
                i = g.params.index(name)
            if j in objects and g.ptypes[i] != "dyn" and g.ptypes[i] != "":
                # (the protocol's parameter annotated object: an entry passes any value, which
                # CPython hands the method unchecked, where a parameter of another type would
                # take only that type's; object storage and a template parameter take any value.
                # Only the name object, which declare_fn keeps as object storage for a protocol;
                # Any, in a module that opts in to dynamic Any, keeps its conversion to the type)
                return f"{impl} does not implement {shown} here: its parameter '{g.params[i]}' is annotated {typestr(g.ptypes[i])}, and a call through the protocol may pass any value, as the protocol's parameter '{name}' is annotated object (annotate both alike)"
            if m.defaults[j].kind != "noann" and not same_default(m.defaults[j], g.defaults[i]):
                what = "has no default value" if g.defaults[i].kind == "noann" else "has another default value"
                return f"{impl} does not implement {shown}: its parameter '{g.params[i]}' {what}, and a call through the protocol that leaves '{name}' out passes the protocol's default (CPython passes nothing; give both the same literal default)"
    return ""


def gen_iface_kwcall(self, f: FnInfo, args: list[Node]) -> None:
    # a call of interface method f, an operator method (a dunder), with arguments args: by position
    # only, as an operator passes them (an implementation's operator method, a builtin type's
    # among them, may name its parameters otherwise or take none by keyword: iface_signature)
    if f.name.startswith("__") and f.name.endswith("__") and len([a for a in args if a.kind == "kw" or a.kind == "dstar"]) > 0:
        self.err(f"{typestr(f.cls)}.{f.name}() of a protocol value takes its arguments by position (an implementation may name its parameters otherwise)")


def opaque_signature(m: FnInfo, op: str, named: bool, head: str, callee: str) -> str:
    # why a call of interface method m (operation op) could pass callee, whose parameters are not
    # known here (a builtin type's method), other arguments than CPython passes it, or "": it
    # takes m's parameters by position only (named: op is no operator method, whose arguments a
    # call passes by position: iface_kwcall), and no default (CPython passes nothing for one)
    for j in range(1, len(m.params)):
        if m.defaults[j].kind != "noann":
            return f"{head}: its parameter '{m.params[j]}' has a default value, which a call that leaves it out would pass to {callee}, where CPython passes nothing and the callee takes its own default"
        if j >= m.posonly and named:
            return f"{head}: its parameter '{m.params[j]}' may be passed by keyword, which {callee} may not take by that name (declare the protocol's parameters positional-only, before /)"
    return ""


def same_default(a: Node, b: Node) -> bool:
    # are default values a and b the same literal (a number, str, bool or None, as written)
    if not is_const(a) or not is_const(b) or a.kind == "noann" or a.kind != b.kind or a.s != b.s:
        return False
    return a.kind != "unary" or (a.kids[0].kind == b.kids[0].kind and a.kids[0].s == b.kids[0].s)


def builtin_head(t: str) -> str:
    # the builtin class of a value of type t, as its comparison methods see another operand: the
    # type's name without its items' types (a tuple of any length is a tuple); "?" for a type
    # that may hold None or values of several classes, which no one builtin class is
    if t == "" or is_opt(t) or is_union(t) or t == "dyn" or t == "None":
        return "?"
    h = t.split("[")[0]
    return "tuple" if h == "vtuple" else h


def operator_form(op: str, n: int) -> str:
    # the kind of syntax that operation op, with n arguments, is for a builtin type: "index",
    # "contains", "setitem", "delitem", "binop", "cmp", "call", or "" for a method call
    if op == "__getitem__" and n == 1:
        return "index"
    if op == "__contains__" and n == 1:
        return "contains"
    if op == "__setitem__" and n == 2:
        return "setitem"
    if op == "__delitem__" and n == 1:
        return "delitem"
    if op in BINOPS and n == 1:
        return "binop"
    if op in CMPOPS and n == 1:
        return "cmp"
    if op == "__call__":
        return "call"
    return ""


def operator_expr(op: str, o: Node, a: list[Node], line: int) -> Node:
    # operation op of object o with arguments a in its syntax (operator_form)
    k = operator_form(op, len(a))
    if k == "index":
        return mk("index", "", line, [o, a[0]])
    if k == "contains":
        return mk("cmp", "in", line, [a[0], o])
    if k == "setitem":
        return mk("assign", "", line, [mk("index", "", line, [o, a[0]]), a[1]])
    if k == "delitem":
        return mk("del", "", line, [mk("index", "", line, [o, a[0]])])
    if k == "binop":
        return mk("binop", BINOPS[op], line, [o, a[0]])
    if k == "cmp":
        return mk("cmp", CMPOPS[op], line, [o, a[0]])
    return mk("call", "", line, [o] + a)


def with_line(n: Node, line: int) -> Node:
    # n (a copy of a node made where code asked for an interface's operation: iface_op), its
    # nodes placed at line, where an implementation's table is made
    n.line = line
    for k in n.kids:
        with_line(k, line)
    return n


def gen_iface_cmp(self, op: str, a: Val, b: Val) -> Val:
    # a comparison of which an operand is a value of an interface: is and is not compare the
    # objects the boxes hold (None's null), as their identity is the objects'; == and != compare
    # the objects as Python does (iface_eq); an ordering is not supported yet
    if op == "is" or op == "is not":
        u = b.t if self.is_iface(a.t) else a.t
        if is_union(unopt(u)):
            # (a union's box is not its object, which only its member's tag tells)
            self.err(f"comparing a value of {typestr(a.t if self.is_iface(a.t) else b.t)} with a value of {typestr(u)} by '{op}' is not supported: narrow the union to one class first")
        if not self.isref(a.t) or not self.isref(b.t):
            return Val("false" if op == "is" else "true", "bool")
        return self.ptr_cmp('==' if op == 'is' else '!=', self.iface_obj(a), self.iface_obj(b))
    if op == "==" or op == "!=":
        return self.iface_eq(op, a, b)
    t = a.t if self.is_iface(a.t) else b.t
    self.err(f"comparing values of {typestr(t)} with {op} is not supported: their objects' classes are known only when the program runs (compare with ==, != or is)")
    return Val("false", "bool")


def gen_iface_op(self, v: Val, key: str, args: list[str], ret: str, e: Node, show: str, vals: list[Val]) -> Val:
    # the call of operation key of v's interface, which no method of the protocol declares (Iface's
    # dargs), with v's object and vals: each implementation's entry returns expression e of its
    # object (_o) and arguments (_a0, ...) of types args, as a value of type ret (iface_adapter;
    # show names the operation in its errors). v is known not to be None. Code that dry() types is
    # dropped, and asks for no operation
    if self.drying > 0:
        return Val("undef", ret)
    face = self.ifaces[v.t]
    if key not in face.dargs:
        face.ops.append(key)
        face.dargs[key] = args
        face.dret[key] = ret
        face.dexpr[key] = e
        face.dshow[key] = show
    return iface_invoke(self, v, key, vals, ret)


def iface_special(self, f: FnInfo, vals: list[Val]) -> Val:
    # An implicit operator with the declared signature, after argument binding.
    # Keep its class lookup separate from the ordinary attribute slot even
    # when both occur in the same function.
    if self.drying > 0:
        return Val("undef", f.ret)
    face = self.ifaces[f.cls]
    key = SPECIAL + f.name
    if key not in face.ops:
        face.ops.append(key)
    return iface_invoke(self, vals[0], key, vals[1:], f.ret)


def iface_invoke(self, v: Val, key: str, vals: list[Val], ret: str) -> Val:
    face = self.ifaces[v.t]
    k = face.ops.index(key)
    face.used[k] = True
    tab = self.mload('%ptr', v.v)
    obj = self.mload('env', self.maddr('%ptr', v.v, '1', True))
    code = self.mload('%ptr', self.maddr('%ptr', tab, str(k), True))
    return self.icall(code, obj, vals, ret)


def gen_iface_apply(self, v: Val, key: str, args: list[str], ret: str, e: Node, show: str, vals: list[Val], none: str, a: Val, b: Val) -> Val:
    # operation key (iface_op) of interface value v's object where it is one, and the operation
    # none on None itself where v is None, as CPython runs it there (iface_none), as a value of
    # type ret
    if v.v in self.nn:
        return self.iface_op(v, key, args, ret, e, show, vals)
    yes = self.label()
    no = self.label()
    end = self.label()
    ph = Ins("phi", ret, "")
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, no, yes)
    self.place(no)
    r = self.iface_none(none, a, b)
    if not self.term:
        self.incoming(ph, r.v, self.cur)
        self.br(end)
    self.place(yes)
    r = self.iface_op(v, key, args, ret, e, show, vals)
    if not self.term:
        self.incoming(ph, r.v, self.cur)
        self.br(end)
    self.place(end)
    if len(ph.a) == 0:
        self.unreachable()
        return Val("undef", ret)
    return Val(self.phi(ph), ret)


def gen_iface_none(self, none: str, a: Val, b: Val) -> Val:
    # the value of operation none (iface_apply) where the interface value is None: a == b or
    # a != b of None with the other operand ("==" or "!=", with a or b the null), hash(None),
    # format(None, spec) of spec's value a ("format"), isinstance() of None and a class ("false")
    if none == "==" or none == "!=":
        return self.cmp2(none, a, b)
    if none == "hash":
        return self.hash_value(Val("null", "None"))
    if none == "isinstance(class)":
        return self.class_value_sub("None", a)
    if none == "format":
        self.guard(self.num_cmp('!=', Val(self.mload('int', a.v), "int"), Val('0', "int")).v, "TypeError: unsupported format string passed to NoneType.__format__")
        return Val(self.sconst("None"), "str")
    return Val("false", "bool")


def gen_iface_eq(self, op: str, a: Val, b: Val) -> Val:
    # a == b or a != b (op) where an operand is a value of an interface: its object compared with
    # the other operand as Python compares them, by the entry of each implementation's table that
    # compiles that comparison for the object's class (a value of an interface for the other
    # operand is its object, compared by its own table's entry in turn: the innermost comparison
    # is of two classes, with their __eq__ or __ne__, reflected methods and identity), and None's
    # where the value is None
    left = self.is_iface(a.t)
    x = a if left else b
    other = b if left else a
    if "?" in other.t:
        self.err(f"comparing a value of {typestr(x.t)} with a {typestr(other.t)} by {op} is not supported: annotate the empty container")
    none = other.t == "None"
    line = self.line
    o = mk("name", "_o", line, [])
    y = mk("None", "", line, []) if none else mk("name", "_a0", line, [])
    e = mk("cmp", op, line, [o, y] if left else [y, o])
    key = f"{op}|{'l' if left else 'r'}|{other.t}"
    show = f"its object {op} {typestr(other.t)}" if left else f"{typestr(other.t)} {op} its object"
    nul = Val("null", "None")
    return self.iface_apply(x, key, [] if none else [other.t], "bool", e, show, [] if none else [other], op, nul if left else other, other if left else nul)


def gen_iface_member(self, op: str, a: Val, b: Val) -> Val:
    # a in b or a not in b (op) where b is a value of an interface that declares __iter__ and no
    # __contains__ (Iterable[T], Iterator[T], a Protocol with __iter__): CPython asks b's object,
    # whose class only the run time knows, for its own membership test before it iterates. The
    # entry of the object's table for a's type (iface_member_entry) answers 1 or 0 where the
    # object's class decides (a str's substring test, a class's __contains__, a set's or dict's
    # lookup), and 2 where it has no test of its own, or one that gives what iterating gives: its
    # items are then stepped through as they were before the object was asked (#2178), each
    # compared by identity and then equality, the rest staying in an iterator. b None raises
    # before anything is asked. The entry takes a's value where it is of a type that an entry's
    # parameter has (member_passed), and else only knows its type, which the operation's key
    # names. Val("", "") for an interface without __iter__: the caller's error
    if "__iter__" not in self.classes[b.t].methods:
        return Val("", "")
    none = "TypeError: argument of type 'NoneType' is not iterable"
    self.notnone(b, none)
    at = "None" if unopt(a.t) == "None" else a.t
    passed = member_passed(self, at)
    asked = self.iface_op(b, "in|" + at, [at] if passed else [], "int", mk("iface_member", b.t, self.line, [mk("str", at, self.line, [])]), "in", [a] if passed else [])
    hit = self.num_cmp("==", asked, Val("1", "int"))
    walks = self.num_cmp("==", asked, Val("2", "int"))
    walk = self.label()
    end = self.label()
    ph = Ins("phi", "bool", "")
    self.incoming(ph, hit.v, self.cur)
    self.cbr(walks.v, walk, end)
    self.place(walk)
    checked = b.v not in self.nn
    if checked:
        self.nn[b.v] = True  # (it is not None here: checked above, once)
    it = self.obj_iterator(b, none, f"argument of type '{tname(b.t)}' is not iterable")
    if checked:
        self.nn.pop(b.v, False)
    found = self.cmp2("in", a, it) if is_list(it.t) or is_gen(it.t) else self.iter_in("in", a, it)
    if not self.term:
        self.incoming(ph, found.v, self.cur)
        self.br(end)
    self.place(end)
    r = Val(self.phi(ph), "bool")
    return r if op == "in" else Val(self.scalar('xor', [r, Val('true', 'bool')]), "bool")


def member_passed(self, t: str) -> bool:
    # is t a type whose values an interface's entry for x in p takes as x (iface_member): a
    # number, bool, str or bytes, an object of a class, a list, dict, set or tuple, a generator,
    # a file, an exception, a class object, a Callable or an Any value, also one that may be
    # None. Of a value of another type (None itself, which the entry needs no value of, a
    # function as its name gives it, a container nothing has typed yet) the entry knows the
    # type alone, which is all that it needs to answer: the items are compared with the value
    # where the caller holds it
    if t == "dyn":
        return True
    u = unopt(t)
    if u == "None" or "?" in u or u == EMPTYFS or is_union(u) or is_aset(u):
        return False
    return u in ["int", "float", "bool", "str", "bytes", BIG, "file", "exc", "exctype"] or u in self.classes or is_list(u) or is_dict(u) or is_set(u) or is_tuple(u) or is_vtuple(u) or is_gen(u) or is_clsval(u) or is_callable(u)


def member_named(self, t: str) -> bool:
    # is t a type of which each value's class has the name that tname gives its exact type
    # (refl_split's leaves): what CPython's TypeError names where a str is asked for a value
    # that is no str (member_answer)
    u = unopt(t)
    if u in ["int", "float", "bool", "bytes", BIG, "None"] or is_list(u) or is_dict(u) or is_set(u) or is_tuple(u) or is_vtuple(u):
        return True
    return u in self.classes and not self.is_iface(u) and self.classes[u].exc == ""


def iface_member_entry(self, n: Node) -> None:
    # the body of a table's entry for x in p (iface_member, of interface n.s): its object _o,
    # of the implementation's type, is asked for x, _a0 (of the type n's kid names, where the
    # entry takes no value of it: None itself, or else a Val without one), by its exact class,
    # as CPython looks __contains__ up on the object's class: the entry returns 1 or 0 for its
    # answer, or 2 for the caller to iterate (member_answer)
    line = n.line
    o = self.expr(mk("name", "_o", line, []), "")
    self.nn[o.v] = True
    a = self.expr(mk("name", "_a0", line, []), "") if len(self.curfn.params) > 1 else Val("null", "None") if n.kids[0].s == "None" else Val("", n.kids[0].s)
    end = self.label()
    ph = Ins("phi", "int", "")
    for leaf in self.refl_split_class(o):
        self.place(leaf.label)
        self.line = line
        member_answer(self, n.s, leaf.v, a, ph, end)
        if not self.term:
            self.br(end)
    self.place(end)
    if len(ph.a) == 0:
        self.unreachable()
        return
    self.stmt(mk("return", "", line, [self.vnode(Val(self.phi(ph), "int"))]))


def iface_lenhint_entry(self, n: Node) -> None:
    # the body of a table's entry for the length hint that list(p), tuple(p), sorted(p) and
    # xs.extend(p) ask of an interface value p's object after its __iter__ (gen_as_list): its
    # object _o, of the implementation's type, is asked as list(_o) asks it, where its class has
    # __len__ (len_hint); a builtin type's object, whose len() runs no code of the program, and
    # a class's without __len__ are not asked
    line = n.line
    o = self.expr(mk("name", "_o", line, []), "")
    self.nn[o.v] = True
    if o.t in self.classes and not self.is_iface(o.t) and "__len__" in self.classes[o.t].methods:
        self.line = line
        self.len_hint(o)
    if not self.term:
        self.stmt(mk("return", "", line, []))

def member_answer(self, iface: str, o: Val, a: Val, ph: Ins, end: str) -> None:
    # x in o for object o of exact type o.t, held by a value of interface iface, and x's value a
    # (a.v "" where the entry has only its type, member_passed): phi ph, of the block end that
    # each path here goes on to or leaves open, takes 1 or 0 where o's class has a membership
    # test of its own whose answer may differ from iterating over o, and 2 where iterating gives
    # CPython's answer (a list, a tuple, a range, a generator, a file, a class without
    # __contains__), which the caller then does.
    # - a str: its substring test, of the text of a StrEnum's member too; CPython's TypeError for
    #   an x that is no str, which names x's exact class where its type tells (member_named) or
    #   an Any value holds it, and else its type (a value of an interface, whose object may be a
    #   str, is compared with the characters)
    # - a dict or set whose keys have x's type: its lookup, which hashes x and compares only
    #   the keys of that hash, where iterating would compare each key; CPython's TypeError for
    #   an x that is a list, a dict or (in a dict) a set, which the lookup cannot hash
    # - a class of the program with __contains__: its call, where its parameter takes a value
    #   of x's type: the type it declares, or the items' type for a parameter of no declared
    #   type. An x that may be None is passed where it is not, and an Any value where it holds
    #   one of the parameter's type. Any other x is compared with the items, as it was before
    #   the object was asked, where CPython calls the method: what a __contains__ that agrees
    #   with its __iter__ answers (docs/language/compatibility.md has the other)
    # - one of lib's classes with __contains__: its call where x has that type; x of another
    #   type is compared with the items, which is what lib's containers answer
    t = o.t
    if t == "str":
        if a.v != "" and unopt(a.t) == "str":
            self.incoming(ph, self.as_int(self.cmp2("in", a, o)).v, self.cur)
            return
        text = "'in <string>' requires string as left operand, not "
        if a.v != "" and a.t == "dyn":
            # (an Any value: a str's test where it holds one, else the TypeError, which names the
            # type of what it holds; no member of a StrEnum becomes an Any value)
            yes = self.label()
            no = self.label()
            self.cbr(self.dyn_test(a, ["str"]), yes, no)
            self.place(yes)
            self.incoming(ph, self.as_int(self.cmp2("in", self.dyn_unbox(a, "str"), o)).v, self.cur)
            self.br(end)
            self.place(no)
            self.raise_("TypeError", self.concat([Val(self.sconst(text), "str"), self.dyn_type_name(a)]).v)
            return
        if a.v == "" or not member_named(self, a.t):
            u = unopt(a.t)
            if self.is_iface(u):
                self.incoming(ph, "2", self.cur)  # (whose object may be a str: compared with the characters, as it was)
            else:
                self.raise_("TypeError", self.sconst(text + ("NoneType" if u == "None" else tname(u))))
            return
        for leaf in self.refl_split(a):
            self.place(leaf.label)
            if leaf.c in self.classes and self.enum_builtin(leaf.c) == "str":
                held = self.mem_load(Val(self.fgep(leaf.v, self.classes[leaf.c].fpos[" enum str"]), "&str"))
                self.incoming(ph, self.as_int(self.cmp2("in", held, o)).v, self.cur)
                self.br(end)
            else:
                self.raise_("TypeError", self.sconst(text + tname(leaf.c)))
        return
    if is_dict(t) or is_set(t):
        if a.v != "" and a.t == (targs(t)[0] if is_dict(t) else selem(t)):
            self.incoming(ph, self.as_int(self.cmp2("in", a, o)).v, self.cur)
        elif is_list(a.t) or is_dict(a.t) or (is_set(a.t) and not is_fset(a.t) and is_dict(t)):
            # (which the lookup cannot hash; a set looks a set up as the frozenset of its items)
            self.raise_("TypeError", self.sconst(f"unhashable type: '{tname(a.t)}'"))
        else:
            self.incoming(ph, "2", self.cur)
        return
    if t not in self.classes or "__contains__" not in self.classes[t].methods:
        self.incoming(ph, "2", self.cur)
        return
    m = self.classes[t].methods["__contains__"]
    # (the type its parameter takes: a parameter of no declared type, x: object too, is a
    # template's, which a call would compile the method again for, for whatever x's type is;
    # its body may not compile for that, where it does for the items' type)
    pt = "" if m.bad != "" or len(m.params) != 2 else m.ptypes[1] if m.ptypes[1] != "" else self.next_type(iface)
    lib = lib_file(m.node.line, self.libdir)
    if a.v == "" or pt == "" or (lib and a.t != pt):
        self.incoming(ph, "2", self.cur)
        return
    if lib:
        pass  # (x has its parameter's type)
    elif a.t == "dyn":
        # (an Any value: one of the parameter's type, which only the run time knows it to hold,
        # converted as a call converts it; any other is compared with the items)
        isa = "false" if self.is_iface(pt) or not self.dyn_unboxable(pt) else self.dyn_isa(a, pt)
        if isa == "false":
            self.incoming(ph, "2", self.cur)
            return
        if isa != "":
            takes = self.label()
            other = self.label()
            self.cbr(isa, takes, other)
            self.place(other)
            self.incoming(ph, "2", self.cur)
            self.br(end)
            self.place(takes)
        a = self.coerce(a, pt)
    elif member_takes(self, t, a.t, pt):
        if m.ptypes[1] == "":
            a = self.coerce(a, pt)
    elif is_opt(a.t) and not is_union(unopt(pt)) and member_takes(self, t, unopt(a.t), pt):
        # (it takes the value that is not None, as it is: a union's box would be a new one of
        # it; None is compared with the items)
        some = self.label()
        none = self.label()
        self.cbr(self.ptr_cmp("!=", a, Val("null", "None")).v, some, none)
        self.place(none)
        self.incoming(ph, "2", self.cur)
        self.br(end)
        self.place(some)
        a = self.deref(a)
        if m.ptypes[1] == "":
            a = self.coerce(a, pt)
    else:
        self.incoming(ph, "2", self.cur)
        return
    self.incoming(ph, self.as_int(Val(self.truth(self.call_fn(m, [o, a], [], direct=True)), "bool")).v, self.cur)


def member_takes(self, c: str, t: str, pt: str) -> bool:
    # does class c's __contains__, called with a value of type pt (member_answer), take one of
    # type t: as its declared parameter takes an operand (cmp_method), or a call boxes one (an
    # int for an int | None, a member of a union); for a parameter of no declared type, a value
    # that is one of the items' type as it is, an int as a promoting int or the other way, or
    # one that an Any item boxes
    if self.classes[c].methods["__contains__"].ptypes[1] != "":
        return self.cmp_method(c, "__contains__", t) != "" or (is_sopt(pt) and t == unopt(pt)) or (is_union(unopt(pt)) and not is_opt(t) and self.uboxes(t, pt))
    return self.widens(t, pt) or (t == "int" and pt == BIG) or (t == BIG and pt == "int") or (pt == "dyn" and self.dyn_boxable(t) == "")


def gen_iface_hash(self, v: Val) -> Val:
    # hash(v) of a value of an interface: its object's, by its class's __hash__ (TypeError for an
    # unhashable class, as CPython's) or identity; None's where it is None
    e = mk("call", "", self.line, [mk("name", "hash", self.line, []), mk("name", "_o", self.line, [])])
    return self.iface_apply(v, "hash()", [], "int", e, "hash()", [], "hash", v, v)


def gen_iface_format(self, v: Val, sv: Val) -> Val:
    # format(v, spec), spec's value sv, of a value of an interface: its object's, by its class's
    # __format__, or str() where spec is empty; None's where it is None (an empty spec only)
    line = self.line
    e = mk("call", "", line, [mk("name", "format", line, []), mk("name", "_o", line, []), mk("name", "_a0", line, [])])
    return self.iface_apply(v, "format()", ["str"], "str", e, "format()", [sv], "format", sv, sv)


def gen_iface_held(self, t: str) -> bool:
    # does tuple type t hold a value of an interface, also in a tuple it holds: its hash is then
    # its items' hashes mixed item by item, which runtime.c's walks of a descriptor cannot compute
    for x in targs(t):
        if self.is_iface(unopt(x)) or (is_tuple(unopt(x)) and self.iface_held(unopt(x))):
            return True
    return False


def gen_iface_classes(self, c: Node) -> list[str]:
    # the classes that c, isinstance()'s second argument for a value of an interface, names: a
    # class of the program (not a protocol), object, or a tuple or union of these; ["!"] for
    # another type, which an implementation's entry might not see as the caller's code does
    if c.kind == "tuple" or (c.kind == "binop" and c.s == "|"):
        out: list[str] = []
        for x in c.kids:
            xs = self.iface_classes(x)
            if "!" in xs:
                return xs
            out.extend([y for y in xs if y not in out])
        return out
    if c.kind == "name" and c.s in self.ltype:
        return ["!"]  # (a local or a parameter, which may shadow a class's name: its value's class is not named here)
    if c.kind == "name" and c.s in self.classes and not self.is_iface(c.s) and c.s not in self.ifgeneric:
        return [c.s]
    if c.kind == "name" and c.s == "object" and not self.bound("object"):
        return ["object"]
    return ["!"]


def gen_iface_isinst(self, v: Val, c: Node) -> Val:
    # isinstance(v, c) of a value of an interface: of its object, by the entry of each
    # implementation's table that tests its class (a test of the class tag where it has
    # subclasses); False for None, but isinstance(None, object)
    line = self.line
    t = self.ltype.get(c.s, "") if c.kind == "name" else ""
    if is_clsval(t) and self.class_value_named(clsof(t)) and not self.is_iface(clsof(t)):
        # A local can shadow a class and hold any of its subclasses. Read
        # its value in the caller and pass it to the implementation's test.
        # It proves no one class for narrowing (iface_classes).
        cls = self.expr(c, "")
        e = mk("call", "", line, [mk("name", "isinstance", line, []), mk("name", "_o", line, []), mk("name", "_a0", line, [])])
        pcall = self.pcall
        r = self.iface_apply(v, "isinstance(class)|" + cls.t, [cls.t], "bool", e, "isinstance()", [cls], "isinstance(class)", cls, cls)
        self.pcall = pcall
        return r
    self.isinst_reads(c)
    cs = self.iface_classes(c)
    if "!" in cs:
        self.err(f"isinstance() of a value of {typestr(v.t)} is only supported with the program's classes as its second argument (or a tuple of them): the object's class is known only when the program runs")
    if "object" in cs:
        return Val("true", "bool")
    e = mk("call", "", line, [mk("name", "isinstance", line, []), mk("name", "_o", line, []), clone(c)])
    key = "isinstance()|" + ",".join(cs)
    pcall = self.pcall
    r = self.iface_apply(v, key, [], "bool", e, "isinstance()", [], "isinstance", v, v)
    # (its entries test the object's class and run no code of the program, so an attribute that
    # the test read keeps its fact, which narrows it: unions.py's narrows_path)
    self.pcall = pcall
    return r


def gen_iface_narrow(self, c: Node) -> str:
    # the class that a value of an interface holds where isinstance(x, c) is true, which its
    # reads take (iface_narrowed): c's, where it names one class that has one layout (not a
    # class template's, whose objects' types its specializations are); "" otherwise
    cs = self.iface_classes(c)
    if len(cs) != 1 or cs[0] == "!" or cs[0] == "object" or cs[0] in self.tmpl:
        return ""
    return cs[0]


def gen_iface_narrowed(self, v: Val, nt: str) -> Val:
    # v, a value of an interface that isinstance() proved holds an object of class nt (not None):
    # that object, as a value of nt
    return Val(self.mload(nt, self.maddr('%ptr', v.v, '1', True)), nt)
