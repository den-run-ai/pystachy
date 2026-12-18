"""Reflection component of the self-hosting Pystachy compiler.

Reflection over values whose possible classes the compiler knows (docs/internals.md#reflection):
type(x)'s names and identity, getattr/setattr/hasattr with names that are literals or come from a
constant set (#486), and with names known only at run time for consumers that need no value of
the attribute (#489's first version). Where a run-time choice is needed, the code dispatches on
the value's exact class (union tag, then class tag) and reads the class's reflection record: an
internal constant global (Data "classrec", lowered in lower_module.py) emitted only for classes
that reach such a site, which LLVM's globaldce and llvm-link --only-needed drop otherwise.
"""
from __future__ import annotations
from src.pystachy_compiler.diagnostics import LINES, dynamic_program, int_program, shown
from src.pystachy_compiler.analysis import clean_doc, local_names
from src.pystachy_compiler.bigints import converts
from src.pystachy_compiler.ir import Data, Ins, Loop, Val, tmpname
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.names import ENUMCLASSES, own_name, short
from src.pystachy_compiler.specs import BIG, BIGOPT, BYTEARRAYC, COMPLEXC, EMPTYFS, FIELDVAR, GLUE, HASATTR, ITERS, NONEVAR, OBJECTC, RANGEC, STANDIN_TYPES, TYPEMODS, is_excname
from src.pystachy_compiler.syntax import Node, mk
from src.pystachy_compiler.utils import (
    elem,
    is_const,
    is_clsval,
    lib_file,
    lib_source,
    opaque_class,
    targs,
    is_callable,
    is_dict,
    is_fn,
    is_fset,
    is_gen,
    is_kw,
    is_list,
    is_opt,
    is_set,
    is_tuple,
    is_union,
    is_vtuple,
    numeric_identity,
    tname,
    typestr,
    umembers,
    unopt,
)

# the record's flags (word 3): the class's objects have an instance __dict__, it is a dataclass, a
# frozen one, it is in an inheritance hierarchy (class tag), it is a builtin type
RF_DICT = 1
RF_DATACLASS = 2
RF_FROZEN = 4
RF_TAGGED = 8
RF_BUILTIN = 16

# the builtin types type(x) names for a statically typed value, by the start of its type
BUILTIN_TYPES: list[str] = ["int", "float", "bool", "str", "bytes", "None"]
# Builtin class names still use fn[b:...] for statically resolved constructor calls.
# At an Any boundary they denote class objects, not builtin function objects.
CLASS_BUILTINS: list[str] = "bool bytearray bytes classmethod complex dict enumerate filter float frozenset int list map memoryview object property range reversed set slice staticmethod str super tuple type zip".split()


class RLeaf:
    # one concrete case of a dispatch on a value's exact type (refl_split): its type ("None" for
    # None), the block where it starts and the value narrowed to it there
    def __init__(self, c: str, label: str, v: Val):
        self.c = c
        self.label = label
        self.v = v


# ---- __getattr__ (#1536): the method CPython calls for an attribute that ordinary lookup does not
# find. The compiler knows every attribute of a class, so a read of a name that the class and the
# classes derived from it lack is a direct call (hook_call); a field that may be unassigned calls
# it where its flag is clear (hook_field, in getfield), and a property's getter that raises
# AttributeError where the getter's try block lands (hook_prop). Where the method's value cannot
# stand for the field's, the read is an error if an object may be read without the field
# (hook_class, by flow.py's funset)
def hook_problem(self, ci: ClassInfo) -> str:
    # why Pystachy does not call the __getattr__ that class ci defines or inherits, or "": it
    # calls a def of an ordinary class that takes the object and the name by position
    if "__getattr__" not in ci.methods:
        return " as a class attribute (define it with def)"
    f = ci.methods["__getattr__"]
    if ci.exc != "":
        return " in an exception class"
    if ci.name in self.nts or ci.node.line in ENUMCLASSES:
        return " in a NamedTuple or an enum"
    if ci.name in self.tmpl or ci.origin != "":
        return " in a generic class or a class template (whose __init__ has an unannotated parameter)"
    if len(ci.roles) > 0 or ci.isrole:
        return " in a hierarchy with a secondary base"  # (it has one, also through its base, or is one)
    if f.node.kind != "def" or f.deco != "" or f.prop or f.acc != "" or f.gen or len(f.params) != 2 or f.vararg >= 0 or f.kwarg >= 0 or (f.npos >= 0 and f.npos < 2):
        return " unless it is an instance method def __getattr__(self, name)"
    return ""


def has_hook(self, t: str) -> bool:
    # does each object of static type t have a __getattr__ that Pystachy calls: class t defines
    # or inherits it (hook_problem rejects the others where they are used)
    return t in self.classes and "__getattr__" in self.classes[t].methods


def hook_reads(self, t: str, name: str) -> bool:
    # may the read of field name of an object of static type t call its class's __getattr__
    # (getfield's hook_field: a field with a flag, which a class variable outside a hierarchy is
    # not tested by): a call, as a property's read is, which no attribute path follows (unions.py)
    if not has_hook(self, t):
        return False
    ci = self.classes[t]
    return name in ci.fflag and name not in ci.fsure and not (t + "." + name in self.cvars and ci.tag == 0)


def hook_of(self, t: str) -> int:
    # which objects of static type t have such a __getattr__: 1 each (has_hook), 2 only those of
    # a class derived from t, 0 none
    if has_hook(self, t):
        return 1
    if t in self.classes and self.classes[t].tag > 0:
        for c in self.classes.values():
            if c.tag > 0 and "__getattr__" in c.methods and self.derives(c.name, t):
                return 2
    return 0


def hook_type(self, t: str, name: str) -> str:
    # what field inference (guess) takes o.name to be where class t has a __getattr__ and lacks
    # name: the method's return type; else ""
    if t not in self.classes or "__getattr__" not in self.classes[t].methods or (name.startswith("__") and name.endswith("__")):
        return ""
    ci = self.classes[t]
    return ci.methods["__getattr__"].ret if name not in ci.ftypes and name not in ci.methods else ""


def hook_class(self, t: str, name: str) -> str:
    # the class (t, else one derived from it) whose objects, of static type t, may ask its
    # __getattr__ for field name: one that has the method and whose __init__ may leave the field
    # unassigned (flow.py's funset; a class it has not analysed may). With name "", any class
    # that has the method. "" if there is none
    for c in [t] + [x.name for x in self.classes.values() if x.name != t and self.derives(x.name, t)]:
        ci = self.classes[c]
        if "__getattr__" in ci.methods and (name == "" or name in ci.funset or not ci.flowed):
            return c
    return ""


def hook_derived(self, t: str, sub: str, what: str) -> None:
    # what, a lookup that may fail for an object of static type t, is not supported where only a
    # class derived from t (sub) has a __getattr__ (hook_of gives 2) that may answer it: CPython
    # calls it for that class's objects, and the code compiled for t would not
    self.err(f"{what} of a {short(t)} is not supported where {short(sub)}, which derives from it, defines __getattr__ (CPython calls it for an object of that class): define __getattr__ in {short(t)}, or narrow the object with isinstance()")


def hook_missing(self, t: str, name: str) -> bool:
    # does ordinary lookup of name fail for an object of class t itself, which has a
    # __getattr__: neither t nor object has the attribute (a class derived from t may: hook_read)
    ci = self.classes[t]
    return name not in ci.ftypes and name not in ci.methods and self.has(t, name) == 0


def hook_node(self, x: Val, name: Node) -> Node:
    # the call x.__getattr__(name), as the program may write it: the method of x's class
    return mk("call", "", self.line, [mk("attr", "__getattr__", self.line, [self.vnode(x)]), name])


def hook_call(self, o: Val, name: str) -> Val:
    # o.__getattr__("name") for the attribute name that ordinary lookup does not find: a direct
    # call of the method of o's class (of the object's class in a hierarchy, as any call)
    return self.call_fn(self.classes[o.t].methods["__getattr__"], [o], [mk("str", name, self.line, [])], "", f"AttributeError: 'NoneType' object has no attribute '{name}'")


def hook_read(self, o: Val, name: str) -> Val:
    # o.name where o's class, which has a __getattr__, lacks name (hook_missing): the method's
    # value, unless a class derived from o's has the attribute, whose objects read their own
    # (by the object's exact class: refl_getattr)
    for c in self.refl_concrete(o.t):
        if name in self.classes[c].ftypes or name in self.classes[c].methods:
            return self.refl_getattr([self.vnode(o), mk("str", name, self.line, [])], "", True)
    return hook_call(self, o, name)


def hook_field(self, o: Val, p: Val, name: str, bad: str) -> Val:
    # field name of o, an object of a class with a __getattr__, where bad says it is unassigned:
    # __getattr__(name)'s value there, as the field's type, else the field's
    no = self.label()
    yes = self.label()
    end = self.label()
    vals: list[Val] = []
    blocks: list[str] = []
    self.cbr(bad, no, yes)
    self.place(no)
    line = self.line
    ci = self.classes[o.t]
    hv = hook_call(self, o, name)
    fits = hv.t == p.t or hv.t == "dyn" or self.widens(hv.t, p.t) or self.boxes(hv.t, p.t) or converts(hv.t, p.t)
    c = hook_class(self, o.t, name) if not fits else ""
    if not self.term and not fits and c == "":
        # (no object of o's class or of one derived from it is read without the field, whose
        # flag a hierarchy keeps all the same: a check that does not fail)
        self.raise_("TypeError", self.sconst(f"__getattr__ returned {typestr(hv.t)} for field '{name}' of a {short(o.t)} object, which is unassigned and holds {typestr(p.t)} (not supported)"))
    if not self.term and not fits:
        on = "" if c == o.t else f" (an object of {short(c)}, which derives from it, may lack it)"
        self.err(f"field '{name}' of {short(o.t)} may be unassigned where it is read{on}, and CPython then calls __getattr__, which returns {typestr(hv.t)}, not the field's {typestr(p.t)}: not supported (assign the field on every path of each __init__, before the object is used)")
    if not self.term:
        # (as a value assigned to the field: of an inferred int, a promoting int makes it one)
        was = self.join_at("field" if name in self.field_root(ci, name).fguess else "", self.field_key(ci, name), p.t)
        vals.append(self.coerce(hv, p.t))
        self.join_at(was[0], was[1], was[2])
        blocks.append(self.cur)
        self.br(end)
    self.place(yes)
    self.line = line
    vals.append(self.getfield(o, p, name, True))
    blocks.append(self.cur)
    self.br(end)
    r = self.refl_phi(vals, blocks, end, f"field '{name}'")
    if is_opt(p.t) or is_union(p.t):
        self.wide[self.curfn.ll + r.v] = True  # (not narrowed, as getfield's)
    return r


def hook_prop(self, f: FnInfo, o: Val, name: str) -> Val:
    # o.name of property name (getter f): where o's class has a __getattr__, the getter in a try
    # block of its own, and __getattr__(name) where it raises AttributeError, as CPython calls it
    k = hook_of(self, o.t)
    if k == 0:
        return self.call_fn(f, [o], [])
    if k == 2:
        hook_derived(self, o.t, hook_class(self, o.t, ""), f"reading property '{name}', whose getter may raise AttributeError,")
    if not self.eh:
        self.err("internal error: exception handling is off, which Gen.program decides from the program before it compiles any code")
    c = self.stop_catch()
    outer = self.handler
    self.handler = c.landing
    c.tr.body = self.label()
    self.place(c.tr.body)
    line = self.line
    vals: list[Val] = [self.call_fn(f, [o], [])]
    blocks: list[str] = [self.cur]
    end = self.label()
    self.handler = outer
    if self.term:
        vals = []
        blocks = []
    else:
        self.br(end)
    e = self.landing(c.landing, c.slot, c.mark)
    yes = self.label()
    no = self.label()
    self.cbr(self.exc_match(e, self.catch_set(mk("name", "AttributeError", line, []))), yes, no)
    self.place(no)
    self.throw(e)
    self.place(yes)
    self.rt("pys_exc_restore", "void", [f"ptr {c.old}"])
    c.tr.exit = end
    self.line = line
    hv = hook_call(self, o, name)
    if not self.term:
        vals.append(hv)
        blocks.append(self.cur)
        self.br(end)
    return self.refl_phi(vals, blocks, end, f"property '{name}' and __getattr__")


def gen_refl_typeof(self, n: Node) -> Node | None:
    # the operand x of type(x) (the builtin, one positional argument) or of x.__class__ (an
    # object's: not a class or module name), or None
    if n.kind == "call" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s == "type" and not self.bound("type") and n.kids[1].kind != "kw" and n.kids[1].kind != "starred":
        return n.kids[1]
    if n.kind == "attr" and n.s == "__class__" and self.dotted(n) == "":
        x = n.kids[0]
        if x.kind == "name" and x.s in self.classes and x.s not in self.ltype:
            return None  # (C.__class__: the class's metaclass, type)
        if self.dyn_policy(n.line):
            t = self.dry(x)
            if t == "dyn" or any(c in self.classes and ("__class__" in self.classes[c].ftypes or "__class__" in self.classes[c].methods) for c in self.refl_concrete(t)):
                return None  # (an ordinary attribute may shadow object.__class__)
        return x
    return None


def gen_refl_concrete(self, t: str) -> list[str]:
    # the exact types a value of static type t may have, but None: its class and the classes
    # derived from it in a hierarchy, each member of a union (expanded alike), or t itself
    t = unopt(t)
    self.iface_reflect(t, "reflection")  # (an interface's: its objects' classes are the run time's)
    if is_union(t):
        out: list[str] = []
        for m in umembers(t):
            for c in self.refl_concrete(m):
                if c not in out:
                    out.append(c)
        return out
    if t in self.classes and self.classes[t].tag > 0:
        return [c.name for c in self.classes.values() if c.tag > 0 and self.derives(c.name, t) and c.name not in self.tmpl]
    return [t]


def gen_refl_may_none(self, v: Val) -> bool:
    # may value v be None at run time (an optional value, an object or a union that may be null)
    if v.t == "None":
        return True
    if v.v in self.nn:
        return False
    return is_opt(v.t) or v.t in self.classes or (is_union(v.t) and self.optional(v.t) == v.t)


def gen_refl_split(self, v: Val, nonnull: bool = False, guarded: bool = False) -> list[RLeaf]:
    # dispatch on the exact type of v: None (where it may be, unless nonnull), then the union's
    # member tag and an object's class tag. Each leaf's block is left open for the caller to
    # place and fill; the blocks that test end here
    leaves: list[RLeaf] = []
    if v.t == "None":
        l0 = self.label()
        self.br(l0)
        return [RLeaf("None", l0, Val("null", "None"))]
    if self.refl_may_none(v) and not nonnull:
        ln = self.label()
        nn = self.label()
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, ln, nn)
        leaves.append(RLeaf("None", ln, Val("null", "None")))
        self.place(nn)
    t = unopt(v.t)
    if is_opt(v.t):
        v = self.deref(v)  # (an int's, float's or bool's box read: the value it holds)
    if is_union(t):
        tag = Ins("union.tag", "int", "")
        tag.a = [Val(v.v, t)]
        self.put(tag, 1)
        ms = umembers(t)
        for i in range(len(ms)):
            hit = self.label()
            miss = self.label() if guarded or i + 1 < len(ms) else ""
            if miss != "":
                self.cbr(self.num_cmp('==', Val(tmpname(tag.r[0]), "int"), Val(str(self.utag(ms[i])), "int")).v, hit, miss)
            else:
                self.br(hit)
            self.place(hit)
            x = self.uget(Val(v.v, t), ms[i])
            leaves.extend(self.refl_split_class(x))
            if miss != "":
                self.place(miss)
                if guarded and i + 1 == len(ms):
                    self.unreachable()
        return leaves
    leaves.extend(self.refl_split_class(v))
    return leaves


def gen_refl_split_class(self, v: Val) -> list[RLeaf]:
    # the leaves of a value known not to be None: by its class tag in a hierarchy, else its type
    cs = self.refl_concrete(v.t)
    out: list[RLeaf] = []
    if len(cs) == 1:
        l1 = self.label()
        self.br(l1)
        return [RLeaf(cs[0], l1, Val(v.v, cs[0]))]
    tag = self.mload('int', v.v)
    for i in range(len(cs)):
        hit = self.label()
        miss = self.label() if i + 1 < len(cs) else ""
        if miss != "":
            self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(self.classes[cs[i]].tag), "int")).v, hit, miss)
        else:
            self.br(hit)
        out.append(RLeaf(cs[i], hit, Val(v.v, cs[i])))
        if miss != "":
            self.place(miss)
    return out


def gen_refl_type_name(self, c: str, what: str) -> str:
    # what type(x).<what> is (__name__, __qualname__ or __module__) for a value of exact type c,
    # or "" where Pystachy does not know it
    if c.startswith("%class:"):
        n = c[7:]
        if "." in n:
            # (a type of a module other than builtins: STANDIN_TYPES')
            return n[: n.rfind(".")] if what == "__module__" else n[n.rfind(".") + 1 :]
        return "builtins" if what == "__module__" else n
    if self.refl_builtin_class(c) != "":
        return "builtins" if what == "__module__" else "type"  # (a builtin class named: its class is type)
    if dynamic_program() and (is_fn(c) or is_gen(c)):
        return "builtins" if what == "__module__" else tname(c)
    if c == BIG:
        c = "int"  # (a promoting int's class is int: bigints.py)
    if c.startswith("aset["):
        self.err("type() of an AbstractSet value is not supported: it is a set or a frozenset, which its type does not tell")
    if c == EMPTYFS:
        return "builtins" if what == "__module__" else "frozenset"
    if is_clsval(c):
        return "builtins" if what == "__module__" else "type"  # (an ordinary class's class object: class_values.py)
    if c == "None" or c in BUILTIN_TYPES or is_list(c) or is_dict(c) or is_tuple(c) or is_vtuple(c) or is_set(c) or is_kw(c):
        b = "NoneType" if c == "None" else "list" if is_list(c) else "dict" if is_dict(c) or is_kw(c) else "tuple" if is_tuple(c) or is_vtuple(c) else c[: c.find("[")] if is_set(c) else c
        return "builtins" if what == "__module__" else b
    if c in self.classes and self.classes[c].exc == "":
        c = enum_type_of(self, c)
        ci = self.classes[c]
        q = shown(ci.origin if ci.origin != "" else c)
        if c.startswith("_pystachy_iterators$") or c == RANGEC or c == OBJECTC or c == BYTEARRAYC or c == COMPLEXC:
            return "builtins" if what == "__module__" else short(c)
        own = self.classes[ci.origin] if ci.origin != "" else ci
        if dynamic_program() and what in ["__module__", "__qualname__"] and what in own.fdefault and self.default_home(own, what) is own and own.fdefault[what].kind == "str":
            return own.fdefault[what].s
        mod = q[: len(q) - len(short(c)) - 1] if len(q) > len(short(c)) else "__main__"  # (q: the module, then the class's __qualname__)
        mod = TYPEMODS.get(mod, mod)  # (_weakref's ReferenceType is CPython's weakref.ReferenceType)
        o = ci.origin if ci.origin != "" else c
        if o in self.cnts and self.cnts[o].kids[2].kind == "str":
            mod = self.cnts[o].kids[2].s  # (namedtuple(..., module=...)'s)
        # (a class nested in another's body, Outer.Inner, is named by its __qualname__, whose last
        # part is its __name__: Loader's nested_classes)
        return mod if what == "__module__" else short(c) if what == "__qualname__" else own_name(c)
    return ""


def gen_refl_record(self, c: str) -> str:
    # the reflection record of exact type c (a class's specialization: its template's, which is
    # the class CPython has): an internal constant made once, the first time a site needs it.
    # Words: name, qualified name, module (strs), flags, the number of names and the sorted
    # name table (#489's run-time names, null until a site needs them), the number of fields and
    # the field table (names in __dict__ order, descriptors, offsets: null until needed)
    if c in self.classes and self.classes[c].origin != "":
        c = self.classes[c].origin
    c = enum_type_of(self, c)
    key = refl_record_key(self, c)
    name = "@pys.refl." + key
    if name in self.reflrecs:
        return name
    d = Data("classrec", name)
    d.refs = [self.sconst(self.refl_type_name(c, "__name__")), self.sconst(self.refl_type_name(c, "__qualname__")), self.sconst(self.refl_type_name(c, "__module__")), "null", "null"]
    flags = RF_BUILTIN if c not in self.classes else 0
    if c in self.classes:
        ci = self.classes[c]
        flags += 0 if ci.slotlimit else RF_DICT
        flags += RF_DATACLASS if self.is_dc(c) and c not in self.nts else 0
        flags += RF_FROZEN if "frozen" in ci.dcopts else 0
        flags += RF_TAGGED if ci.tag > 0 else 0
    d.items = [Val(str(flags), "int"), Val("0", "int"), Val("0", "int")]
    self.consts.append(d)
    self.reflrecs[name] = d
    return name


def refl_record_key(self, c: str) -> str:
    # what names the record of exact type c (refl_record) and dynamic.py's DynRefl of its boxes:
    # its Python class, a template's for its specializations, a builtin type's by its name
    if c in self.classes and self.classes[c].origin != "":
        c = self.classes[c].origin
    c = enum_type_of(self, c)
    builtin = c not in self.classes or (dynamic_program() and (c == OBJECTC or c == RANGEC or c == BYTEARRAYC or c == COMPLEXC or c.startswith(ITERS + "$")))
    # (a stand-in's type, "%class:" with its module: by its dotted name, apart from a builtin's)
    return ("b." + (c[7:] if c.startswith("%class:") else self.refl_type_name(c, "__name__"))) if builtin else ("c." + c)


def enum_type_of(self, c: str) -> str:
    # the class whose reflection record names class c: lib's EnumType for its _FlagType, the class
    # of a flag class as a value, since CPython has one EnumType, the class of every enum class
    # (#1974). _FlagType and its specializations keep their own layouts (refl_layout_record)
    o = self.classes[c].origin if c in self.classes and self.classes[c].origin != "" else c
    return "enum$EnumType" if o == "enum$_FlagType" and "enum$EnumType" in self.classes else c


def gen_refl_builtin_class(self, t: str) -> str:
    # The Python class a statically resolved builtin constructor denotes. The
    # prefix distinguishes a builtin's record request from a user class name.
    return "%class:" + t[5:-1] if t.startswith("fn[b:") and t[5:-1] in CLASS_BUILTINS else ""


def gen_refl_class_problem(self, c: str) -> str:
    # The prototype's canonical record is immutable. A class's own literal
    # metadata is safe; inherited defaults do not replace its automatic names.
    # Runtime metadata would require a live class namespace, not a snapshot.
    if c not in self.classes:
        return ""
    ci = self.classes[c]
    if ci.origin != "":
        ci = self.classes[ci.origin]
    # A body entry named __name__ does not rename a Python class, but a later
    # class assignment does. The immutable record cannot follow that mutation.
    if ci.name + ".__name__" in self.cvars:
        return f"class values with mutable {short(ci.name)}.__name__ are not supported"
    for a in ["__module__", "__qualname__"]:
        if a in ci.methods and ci.methods[a].cls == ci.name:
            return f"class values with nonliteral {short(ci.name)}.{a} are not supported"
        if a in ci.fdefault and self.default_home(ci, a) is ci:
            if ci.fdefault[a].kind != "str":
                return f"class values with nonliteral {short(ci.name)}.{a} are not supported"
            if ci.name + "." + a in self.cvars:
                return f"class values with mutable {short(ci.name)}.{a} are not supported"
    return ""


def gen_refl_class_value(self, c: str) -> Val:
    # An immutable class object: the outer DynType is type, never the instance
    # type, and its identity/hash payload is the canonical reflection record.
    # Constants refer only to other constants, so need no collector root.
    if self.refl_type_name(c, "__name__") == "":
        self.err(f"a class value for {typestr(c)} is not supported")
    problem = self.refl_class_problem(c)
    if problem != "":
        self.err(problem)
    rec = self.refl_record(c)
    name = "@dbc." + rec[1:]
    if name not in self.dynboxes:
        self.dynboxes[name] = True
        box = Data("dynbox", name)
        box.refs = [self.rtdata("pys_dyntype_type"), rec]
        self.consts.append(box)
    return Val(name, "dyn")


def gen_refl_standin_of(self, v: Val) -> Val:
    # the STANDIN_TYPES index of v's type where v is a generator that lib's stand-in for C code's
    # iterators made (gen_standin_index), else 0: of an Any value, by its box (@dyn.standin)
    if len(self.gen_standins()) == 0:
        return Val("0", "int")
    if v.t == "dyn":
        return self.dyn_call(self.dyn_dispatcher("standin", ["dyn"], "int", ""), [v])
    t = unopt(v.t)
    if not is_gen(t):
        return Val("0", "int")
    if not is_opt(v.t):
        return self.gen_standin_index(v)
    e0 = self.cur
    some = self.label()
    end = self.label()
    self.cbr(self.ptr_cmp("==", v, Val("null", "None")).v, end, some)
    self.place(some)
    k = self.gen_standin_index(Val(v.v, t))
    e1 = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", "int", "")
    self.incoming(ph, "0", e0)
    self.incoming(ph, k.v, e1)
    return Val(self.phi(ph), "int")


def gen_refl_standin_pick(self, k: Val, what: str, default: Val) -> Val:
    # of a generator whose type has STANDIN_TYPES index k (refl_standin_of), what of its type
    # CPython's type() gives: its reflection record ("record"), its class object ("value") or a
    # name (__name__, __qualname__ or __module__); default where k is 0 (a generator's own type)
    refs = self.gen_standins()
    seen: dict[str, bool] = {}
    r = default
    for ref in refs:
        c = refs[ref]
        if c in seen:
            continue
        seen[c] = True
        cls = "%class:" + c
        x = Val(self.refl_record(cls), default.t) if what == "record" else self.refl_class_value(cls) if what == "value" else Val(self.sconst(self.refl_type_name(cls, what)), "str")
        r = Val(self.select(self.num_cmp("==", k, Val(str(STANDIN_TYPES.index(c) + 1), "int")).v, x, r), default.t)
    return r


def gen_refl_type_value(self, v: Val) -> Val:
    # Stored type(v), with the same record for every physical layout of a
    # Python type. Taking a type never boxes or copies a typed container.
    if v.t == "dyn":
        return self.dyn_call(self.dyn_dispatcher("typevalue", ["dyn"], "dyn", ""), [v])
    cs = self.refl_concrete(v.t) if self.enum_typed(v.t) else []
    if len(cs) == 1 and self.enum_viewed(cs[0]):
        # (a member of an enum class: the class as a value, its EnumType object (a _FlagType's),
        # as Any holds it and the class's name gives it (#1932); NoneType's of None. Also an
        # IntEnum's, StrEnum's or IntFlag's, whose members, which calls and subscripts of that
        # object give, cannot be Any: those raise NotImplementedError (dyn_arm, #1940))
        if v.v in self.nn or not self.refl_may_none(v):
            return enum_type_value(self, cs[0])
        member = self.label()
        none = self.label()
        end = self.label()
        ph = Ins("phi", "dyn", "")
        self.cbr(self.ptr_cmp("==", v, Val("null", "None")).v, none, member)
        self.place(none)
        self.incoming(ph, self.refl_class_value("None").v, self.cur)
        self.br(end)
        self.place(member)
        self.incoming(ph, enum_type_value(self, cs[0]).v, self.cur)
        self.br(end)
        self.place(end)
        return Val(self.phi(ph), "dyn")
    if len(cs) > 0 and self.dyn_boxable(v.t) == "":
        # (of a base class that its members' classes derive from, or of a union of them: by the
        # member's box)
        return self.dyn_call(self.dyn_dispatcher("typevalue", ["dyn"], "dyn", ""), [self.dyn_box(v)])
    if is_callable(unopt(v.t)):
        self.err("type() of a Callable value is not supported: its Python callable identity was erased")
    if self.refl_builtin_class(v.t) != "" or unopt(v.t) == "exctype":
        if is_opt(v.t):
            return Val(self.select(self.ptr_cmp("==", v, Val("null", "None")).v,
                                   self.refl_class_value("None"), self.refl_class_value("%class:type")), "dyn")
        return self.refl_class_value("%class:type")
    known = v.v in self.nn
    cs = self.refl_type_of(v, "__name__", known)
    if len(cs) == 1 and is_gen(cs[0].c) and len(self.gen_standins()) > 0:
        # (a stand-in's generator's type: CPython's, refl_standin_pick)
        return self.refl_standin_pick(self.refl_standin_of(v), "value", self.refl_class_value(cs[0].c))
    if len(cs) == 1:
        return self.refl_class_value(cs[0].c)
    for leaf in cs:
        problem = self.refl_class_problem(leaf.c)
        if problem != "":
            self.err(problem)
    rec = self.refl_class_of(v, known)
    return Val(self.rt("pys_dyn_ref", "ptr", [f"ptr {self.rtdata('pys_dyntype_type')}", f"ptr {rec.v}"]), "dyn")


# The Python types of the function values a Callable may be made from (calls.py's to_callable),
# which its box's DynType does not tell apart (gen_dyn_fn_type). Its code does: an adapter made for
# one function value type and one Callable type (gen_adapter)
CALLABLE_KINDS = ["function", "method", "builtin_function_or_method", "type", "method_descriptor"]


def gen_refl_callable_source(self, ft: str) -> int:
    # the CALLABLE_KINDS index of the type of function value type ft's values: a def's, a lambda's,
    # a closure's or a static method's function; a bound method, or a class method bound to its
    # class; a builtin function, or a builtin type's method bound to a value ("".join); a builtin
    # class (int); a builtin type's method read through it (str.lower)
    if self.refl_builtin_class(ft) != "":
        return 3
    if ft.startswith("fn[u:"):
        return 4
    if ft.startswith("fn[m:") or ft.startswith("fn[k:"):
        return 1
    if ft.startswith("fn[b:") or ft.startswith("fn[d:"):
        return 2
    return 0


def gen_refl_callable_kinds(self) -> dict[str, int]:
    # the adapters of the program's Callables that were not made from a function, by code: their
    # CALLABLE_KINDS indexes (a code is one function value type's, gen_adapter)
    out: dict[str, int] = {}
    for key in self.adapters:
        k = self.refl_callable_source(key[: key.find(" ")])
        if k != 0:
            out[self.adapters[key]] = k
    return out


def refl_callable_present(self) -> list[int]:
    # the CALLABLE_KINDS indexes, other than a function's, of what the program's Callables are made from
    kinds = self.refl_callable_kinds()
    found = [kinds[ll] for ll in kinds]
    return [j for j in range(1, len(CALLABLE_KINDS)) if j in found]


def gen_refl_callable_kind(self, c: Val) -> Val:
    # the CALLABLE_KINDS index of the type of what Callable c (not None) was made from, by its code
    # (its {code, env} object's first word); a function's where no other kind's adapter has it
    code = Val(self.mload("%ptr", c.v), "%ptr")
    r = Val("0", "int")
    kinds = self.refl_callable_kinds()
    for ll in kinds:
        # (code addresses, compared as Callable identity compares them: expressions.py)
        r = Val(self.select(self.scalar_cmp("eq", code, Val(ll, "%ptr")), Val(str(kinds[ll]), "int"), r), "int")
    return r


def gen_refl_callable_dyntype(self, v: Val) -> None:
    # Body of the callabletype dispatcher: the DynType of Any value v's box, but for a Callable's,
    # which names a function whatever it was made from (gen_dyn_fn_type), the DynType of the type of
    # what it was made from (dyn_kind_type), which pys_dyn_same_type compares by name and
    # type(v).__name__ reads
    typ = Val(self.dyn_typeof(v), "dyntype")
    present = refl_callable_present(self)
    for ft in [t for t in self.dynfuncs if is_callable(t) and len(present) > 0]:
        hit = self.label()
        miss = self.label()
        self.cbr(self.ptr_cmp("==", typ, Val(self.dynfnt[ft], "dyntype")).v, hit, miss)
        self.place(hit)
        k = self.refl_callable_kind(self.dyn_payload(v, ft))
        r = typ
        for j in present:
            r = Val(self.select(self.num_cmp("==", k, Val(str(j), "int")).v, Val(self.dyn_kind_type(CALLABLE_KINDS[j]), "dyntype"), r), "dyntype")
        self.ret_(r)
        self.place(miss)
    self.ret_(typ)


def gen_refl_callable_type(self, v: Val) -> str:
    # the DynType a comparison of type(v) takes for value v (refl_dyn_type_cmp): a Callable's, or an
    # Any value's that may hold one, as the type of what it was made from (refl_callable_dyntype)
    if v.t == "dyn" or is_callable(unopt(v.t)):
        return self.dyn_call(self.dyn_dispatcher("callabletype", ["dyn"], "dyntype", ""), [self.dyn_box(v)]).v
    return self.dyn_value_type(v)


def enum_type_value(self, c: str) -> Val:
    # type() of a member of enum class c (enum_viewed): its EnumType object, which the module binds
    # once it has made the class's members; before then, as a member's __init__ may take
    # type(self), the class's record, as type() of another class's object gives it (its name and
    # module CPython's class has: the names it binds, its members among them, are not yet bound)
    g = self.expr(self.enum_view(c, self.line), "")
    made = self.label()
    early = self.label()
    end = self.label()
    ph = Ins("phi", "dyn", "")
    self.cbr(self.ptr_cmp("==", g, Val("null", g.t)).v, early, made)
    self.place(early)
    self.incoming(ph, self.refl_class_value(c).v, self.cur)
    self.br(end)
    self.place(made)
    self.incoming(ph, self.dyn_box(g).v, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), "dyn")


def gen_refl_dynamic_type(self, v: Val) -> None:
    # Body of the typevalue dispatcher: a builtin type's class by its DynType's kind, a class's
    # the box its DynType holds (dynamic.py's dyn_type_words, which the dispatcher fixed point
    # runs again for classes boxed later), and function and iterator types' by name
    typ = Val(self.dyn_typeof(v), "dyntype")
    kind = Val(self.mload("int", typ.v), "int")
    builtin = ["None", "bool", "int", "float", "str", "list[int]", "dict[int,int]", "tuple[int]"]
    sets = ["set[int]", "frozenset[int]"]  # (DK_SET and DK_FSET, after DK_TYPE: dynamic.py)
    labels = [self.label() for _ in builtin]
    setlabels = [self.label() for _ in sets]
    meta = self.label()
    other = self.label()
    self.switch(kind, [str(i) for i in range(len(builtin))] + ["12", "13", "14"], labels + [meta] + setlabels, other)
    for i in range(len(builtin)):
        self.place(labels[i])
        self.ret_(self.refl_class_value(builtin[i]))
    for i in range(len(sets)):
        self.place(setlabels[i])
        self.ret_(self.refl_class_value(sets[i]))
    self.place(meta)
    self.ret_(self.refl_class_value("%class:type"))
    self.place(other)
    for c in [x for x in self.dynclasses if self.enum_viewed(x)]:
        # (a member of an enum class: the class as a value, its EnumType object (#1932))
        hit = self.label()
        miss = self.label()
        self.cbr(self.ptr_cmp("==", typ, Val(self.dyntypes[c], "dyntype")).v, hit, miss)
        self.place(hit)
        g = self.expr(self.enum_view(c, self.line), "")
        made = self.label()
        self.cbr(self.ptr_cmp("==", g, Val("null", g.t)).v, miss, made)  # (as enum_type_value)
        self.place(made)
        self.ret_(self.dyn_box(g))
        self.place(miss)
    box = Val(self.mload("dyn", self.maddr("dyntype", typ.v, "8")), "dyn")
    found = self.label()
    unboxed = self.label()
    self.cbr(self.ptr_cmp("!=", box, Val("null", "dyn")).v, found, unboxed)
    self.place(found)
    self.ret_(box)
    self.place(unboxed)
    # (a class whose metadata no record can hold has no box: CPython's type() would give it)
    classes = [c for c in self.dynclasses if self.refl_class_problem(c) != ""]
    arms = [self.label() for _ in classes]
    rest = self.label()
    if len(classes) > 0:
        cid = Val(self.mload("int", self.maddr("dyntype", typ.v, "3")), "int")
        self.switch(cid, [str(self.ocls[c]) for c in classes], arms, rest)
    for j in range(len(classes)):
        self.place(arms[j])
        self.raise_("NotImplementedError", self.sconst(self.refl_class_problem(classes[j])))
    self.place(rest)
    for ft in [t for t in self.dynfuncs if is_callable(t)]:
        hit = self.label()
        miss = self.label()
        self.cbr(self.ptr_cmp("==", typ, Val(self.dynfnt[ft], "dyntype")).v, hit, miss)
        self.place(hit)
        # (a Callable's: the type of what it was made from, refl_callable_kind)
        present = refl_callable_present(self)
        arms = [self.label() for _ in present]
        function = self.label()
        if len(present) > 0:
            self.switch(self.refl_callable_kind(self.dyn_payload(v, ft)), [str(j) for j in present], arms, function)
        else:
            self.br(function)
        for j in range(len(present)):
            self.place(arms[j])
            self.ret_(self.refl_class_value("%class:" + CALLABLE_KINDS[present[j]]))
        self.place(function)
        self.ret_(self.refl_class_value("%class:function"))
        self.place(miss)
    if len(self.gen_standins()) > 0:
        # (a stand-in's generator's type: CPython's, refl_standin_pick)
        for t in [x for x in self.dyntypes if is_gen(x)]:
            hit = self.label()
            miss = self.label()
            self.cbr(self.ptr_cmp("==", typ, Val(self.dyntypes[t], "dyntype")).v, hit, miss)
            self.place(hit)
            k = self.gen_standin_index(self.dyn_payload(v, t))
            self.ret_(self.refl_standin_pick(k, "value", self.refl_class_value("%class:generator")))
            self.place(miss)
    # Function, generator and builtin iterator layouts have canonical Python
    # names. User classes were tested by their dense class IDs above, never name.
    names = "function method builtin_function_or_method generator list_iterator tuple_iterator dict_keyiterator str_ascii_iterator list_reverseiterator dict_reversekeyiterator reversed range_iterator set_iterator".split()
    name = self.dyn_type_name(v)
    for n in names:
        hit = self.label()
        miss = self.label()
        self.cbr(self.cmp2("==", name, Val(self.sconst(n), "str")).v, hit, miss)
        self.place(hit)
        self.ret_(self.refl_class_value("%class:" + n))
        self.place(miss)
    self.raise_("NotImplementedError", self.sconst("type() of this dynamic value is not supported"))


def gen_refl_type_of(self, v: Val, what: str, nonnull: bool = False) -> list[RLeaf]:
    # the exact types v may have (None too, unless nonnull), each checked to have a name type(x)
    # gives (else an error)
    cs = self.refl_concrete(v.t)
    if self.refl_may_none(v) and not nonnull and "None" not in cs:
        cs = ["None"] + cs
    for c in cs:
        if self.refl_type_name(c, what) == "":
            self.err(f"type(x).{what} of {typestr(c)} is not supported (#486: user classes and the builtin types int, float, bool, str, bytes, list, dict, tuple, set and frozenset)")
    return [RLeaf(c, "", Val("", c)) for c in cs]


def gen_refl_class_of(self, v: Val, nonnull: bool = False, t: str = "%ptr") -> Val:
    # the reflection record of v's exact type (CPython's type(v)), as a machine pointer or as the
    # class object of type t (type[C]), which it is: one record where its static type decides,
    # else a phi over the dispatch's leaves (LLVM makes a switch, or a lookup table, of the chain)
    cs = self.refl_type_of(v, "__name__", nonnull)
    standin = len(self.gen_standins()) > 0
    if len(cs) == 1 and is_gen(cs[0].c) and standin:
        # (a stand-in's generator's type: CPython's, refl_standin_pick)
        return self.refl_standin_pick(self.refl_standin_of(Val(v.v, cs[0].c)), "record", Val(self.refl_record(cs[0].c), t))
    if len(cs) == 1:
        return Val(self.refl_record(cs[0].c), t)
    leaves = self.refl_split(v, nonnull)
    end = self.label()
    ph = Ins("phi", t, "")
    for lf in leaves:
        self.place(lf.label)
        rec = self.refl_record(lf.c)
        if is_gen(lf.c) and standin:
            rec = self.refl_standin_pick(self.refl_standin_of(Val(lf.v.v, lf.c)), "record", Val(rec, t)).v
        self.incoming(ph, rec, self.cur)
        self.br(end)
    self.place(end)
    return Val(self.phi(ph), t)


def gen_refl_type_attr(self, x: Node, what: str) -> Val:
    # type(x).__name__ (__qualname__, __module__) and x.__class__.__name__: a constant where x's
    # type decides it, else the name in the record of its exact class (refl_class_of)
    v = self.expr(x, "")
    known = self.knownobj(x)
    if v.t == "dyn":
        if what == "__qualname__":
            r = self.dyn_call(self.dyn_dispatcher("qualname", ["dyn"], "str", "__qualname__"), [v])
        elif what == "__name__":
            # (its box's DynType's, as refl_type_name gives a class's: dynamic.py; a Callable's, the
            # type's of what it was made from, refl_callable_type)
            r = Val(self.mload("str", self.maddr("dyntype", self.refl_callable_type(v), "2", True)), "str")
        else:
            r = self.dyn_type_module(v)
        if len(self.gen_standins()) > 0:
            r = self.refl_standin_pick(self.refl_standin_of(v), what, r)  # (a stand-in's generator's)
        return r
    if v.t == "exc" or (v.t in self.classes and self.classes[v.t].exc != ""):
        if what == "__module__":
            # (its class's, which pys_exc_module reads in an exception as in a class object;
            # NoneType's, builtins, for None)
            e = v if v.t == "exc" else self.exc_type_of(v)
            return Val(self.rt("pys_exc_module", "ptr", [f"ptr {e.v}"]), "str")
        if what == "__qualname__":
            # (its class's: the end of its displayed name, Outer.Inner of a nested class)
            e = v if v.t == "exc" else self.exc_type_of(v)
            return Val(self.rt("pys_exc_qualname", "ptr", [f"ptr {e.v}"]), "str")
        if v.t == "exc":
            return Val(self.rt("pys_exc_name", "ptr", [f"ptr {v.v}"]), "str")
        return Val(self.rt("pys_exc_cls", "ptr", [f"ptr {v.v}"]), "str")
    if unopt(v.t) == "exctype":
        # (an exception class's class object: its type is type, builtins', or NoneType for None)
        tn = Val(self.sconst("builtins" if what == "__module__" else "type"), "str")
        if is_opt(v.t) and what != "__module__":
            return Val(self.select(self.ptr_cmp('==', v, Val('null', 'None')).v, Val(self.sconst("NoneType"), "str"), tn), "str")
        return tn
    if v.t == "opt[exc]":
        # (an exception or None, as __exit__ and __cause__ give it: NoneType for None)
        e0 = self.cur
        l1 = self.label()
        l2 = self.label()
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, l2, l1)
        self.place(l1)
        nv = self.rt("pys_exc_module" if what == "__module__" else "pys_exc_qualname" if what == "__qualname__" else "pys_exc_name", "ptr", [f"ptr {v.v}"])
        e1 = self.cur
        self.br(l2)
        self.place(l2)
        ph = Ins("phi", "str", "")
        self.incoming(ph, self.sconst("builtins" if what == "__module__" else "NoneType"), e0)
        self.incoming(ph, nv, e1)
        return Val(self.phi(ph), "str")
    cs = self.refl_type_of(v, what, known)
    names = [self.refl_type_name(c.c, what) for c in cs]
    standin = len(self.gen_standins()) > 0 and len([c for c in cs if is_gen(c.c)]) > 0
    if len([s for s in names if s != names[0]]) == 0 and not standin:
        return Val(self.sconst(names[0]), "str")
    rec = self.refl_class_of(v, known)
    word = 0 if what == "__name__" else 1 if what == "__qualname__" else 2
    a = self.maddr('%ptr', rec.v, str(word)) if word > 0 else rec.v
    return Val(self.mload('str', a), "str")


def gen_refl_dyn_type_cmp(self, n: Node, pre: list[Val]) -> Val:
    # refl_type_cmp where a type(x) operand's x is an Any value: the DynTypes of the two exact
    # types, as CPython compares type(x) (a bool's is no int's, a subclass's object's no base's):
    # a box's, the one of a typed value's type by the value it holds (dyn_value_type: None's for
    # an optional list that is None), of a class or builtin type named, or null where no box
    # holds a value of that type (an exception, bytes), which no DynType is. pre holds the values
    # of the first operands that refl_type_cmp already evaluated (each x of type(x), or the
    # operand itself), which are not evaluated again
    neg = n.s == "is not" or n.s == "!="
    # A template denotes one Python class, but has no single object descriptor.
    # Its exact type test is the existing family predicate: templates cannot be
    # bases or subclasses. It proves no field layout and does not unbox a value.
    for j in range(2):
        k = n.kids[j]
        if k.kind == "name" and k.s in self.tmpl and k.s not in self.ltype and k.s not in self.gtypes:
            x = self.refl_typeof(n.kids[1 - j])
            if x is not None:
                if j == 0:
                    self.class_ready(k)
                v = pre[1 - j] if len(pre) > 1 - j else self.expr(x, "")
                if j == 1:
                    self.class_ready(k)
                r = Val(self.dyn_test(self.dyn_box(v), [k.s]), "bool")
                return Val(self.scalar("xor", [r, Val("true", "bool")]), "bool") if neg else r
    ts: list[str] = []
    ks: list[Val] = []  # (each operand's STANDIN_TYPES index: refl_standin_of)
    for i in range(2):
        k = n.kids[i]
        x = self.refl_typeof(k)
        if x is not None:
            v = pre[i] if len(pre) > i else self.expr(x, "")
            ks.append(self.refl_standin_of(v))
            ts.append(self.refl_callable_type(v))
            continue
        ks.append(Val("0", "int"))
        if k.kind == "name" and ((k.s in self.classes and k.s not in self.ltype and self.classes[k.s].exc != "") or (is_excname(k.s) and not self.bound(k.s))):
            ts.append("null")  # (an exception class: no Any value is an exception yet)
        elif (k.kind == "name" and k.s not in self.ltype and k.s not in self.gtypes) or (k.kind == "call" and len(k.kids) == 2 and k.kids[1].kind == "None"):
            c = self.refl_type_operand(k)
            b = "list[dyn]" if is_list(c) else "dict[dyn,dyn]" if is_dict(c) else "vtuple[dyn]" if is_tuple(c) else "frozenset[dyn]" if is_fset(c) else "set[dyn]" if is_set(c) else c
            if b in self.classes and self.classes[b].exc == "":
                ts.append(self.dyn_class_type(b))
            elif b in ["None", "bool", "int", "float", "str", "list[dyn]", "dict[dyn,dyn]", "vtuple[dyn]", "set[dyn]", "frozenset[dyn]"]:
                ts.append(self.dyn_type(b))
            else:
                ts.append("null")
        else:
            v = pre[i] if len(pre) > i else self.expr(k, "")
            if unopt(v.t) != "exctype":
                self.err("a comparison of type(x) is supported with type(y), y.__class__, a class or a builtin type's name (#486); class objects as values are not (#7)")
            ts.append("null")
    variants = "@pys_dyntype_list" in ts or (int_program() and "@pys_dyntype_int" in ts)
    standin = ks[0].v != "0" or ks[1].v != "0"
    if not variants and (not ts[0].startswith("%") or not ts[1].startswith("%")) and not standin:
        # Most named Python types have one DynType. Lists and promoting integers have
        # several physical layouts, so their Python type identity uses same_type below.
        return self.ptr_cmp("!=" if neg else "==", Val(ts[0], "dyntype"), Val(ts[1], "dyntype"))
    if not variants and (not ts[0].startswith("%") or not ts[1].startswith("%")):
        r = self.ptr_cmp("==", Val(ts[0], "dyntype"), Val(ts[1], "dyntype"))
    else:
        r = self.dyn_call(self.dyn_dispatcher("sametype", ["dyntype", "dyntype"], "bool", ""),
                          [Val(ts[0], "dyntype"), Val(ts[1], "dyntype")])
    if standin:
        # (a stand-in's generator's type is the one STANDIN_TYPES names, no generator's: the
        # same only as another's of that type, refl_standin_pick)
        either = self.scalar("or", [self.num_cmp("!=", ks[0], Val("0", "int")), self.num_cmp("!=", ks[1], Val("0", "int"))])
        r = Val(self.select(either, self.num_cmp("==", ks[0], ks[1]), r), "bool")
    return Val(self.scalar("xor", [r, Val("true", "bool")]), "bool") if neg else r


def gen_refl_type_operand(self, n: Node) -> str:
    if n.kind == "name" and n.s in self.deferred_hierarchies:
        self.request_hierarchy(n.s)
    # what an operand of a type comparison names statically, as refl_record takes it: a class
    # or a builtin type named by its name (C, int, list, ...); "" for type(x) and x.__class__
    if self.refl_typeof(n) is not None:
        return ""
    if n.kind == "name" and n.s in self.classes and n.s not in self.ltype and self.classes[n.s].exc == "":
        self.class_ready(n)
        return n.s
    if n.kind == "name" and n.s == "range" and RANGEC in self.classes and not self.bound(n.s):
        return RANGEC  # (lib/_pystachy_range.py's class)
    if n.kind == "name" and n.s == "object" and OBJECTC in self.classes and not self.bound(n.s):
        return OBJECTC  # (lib/_pystachy_object.py's class, object()'s)
    if n.kind == "name" and n.s == "complex" and COMPLEXC in self.classes and not self.bound(n.s):
        return COMPLEXC  # (lib/_pystachy_complex.py's class)
    if n.kind == "name" and n.s in ["int", "float", "bool", "str", "bytes", "list", "dict", "tuple", "set", "frozenset"] and not self.bound(n.s):
        # (a container type's record is its name's: any element types)
        return "list[int]" if n.s == "list" else "dict[int,int]" if n.s == "dict" else "tuple[int]" if n.s == "tuple" else "set[int]" if n.s == "set" else "frozenset[int]" if n.s == "frozenset" else n.s
    if n.kind == "call" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s == "type" and n.kids[1].kind == "None" and not self.bound("type"):
        return "None"
    self.err("a comparison of type(x) is supported with type(y), y.__class__, a class or a builtin type's name (#486); class objects as values are not (#7)")
    return ""


def gen_refl_type_cmp(self, n: Node) -> Val | None:
    # type(a) is C, type(a) == type(b) and their negations (is not, !=), with type(x) or
    # x.__class__ on either side: a comparison of the records of the two exact types, which LLVM
    # folds where the static types decide it; None where n is no such comparison
    if n.kind != "cmp" or len(n.kids) != 2 or n.s not in ["is", "is not", "==", "!="]:
        return None
    if self.refl_typeof(n.kids[0]) is None and self.refl_typeof(n.kids[1]) is None:
        return None
    if self.dyn_policy(self.line):
        # Ordinary class values and type() results share the same canonical
        # representation, so the normal value comparison preserves aliases.
        # Keep legacy exception-class comparisons on their established path:
        # exception class objects do not cross into Any in this prototype.
        legacy = False
        for k in n.kids:
            x = self.refl_typeof(k)
            t = self.dry(x if x is not None else k, "")
            if (x is not None and (t == "exc" or t == "opt[exc]" or (t in self.classes and self.classes[t].exc != ""))) or (x is None and unopt(t) == "exctype"):
                legacy = True
        if not legacy:
            return None
    for k in n.kids:
        x = self.refl_typeof(k)
        if x is not None and dynamic_program() and self.dry(x, "") == "dyn":
            return self.refl_dyn_type_cmp(n, [])  # (an Any value's type, where a module opts in: its box's)
    sides: list[Val] = []
    vals: list[Val] = []  # (each operand's value as evaluated: refl_dyn_type_cmp's pre)
    for k in n.kids:
        x = self.refl_typeof(k)
        if x is not None:
            v = self.expr(x, "")
            vals.append(v)
            if v.t == "dyn":
                # (a value of object storage, where no module opts in, which the test above does
                # not look for, as its speculative typing would change other programs' code: its
                # box's type, with the operands evaluated so far)
                return self.refl_dyn_type_cmp(n, vals)
            if v.t == "exc" or v.t == "opt[exc]" or (v.t in self.classes and self.classes[v.t].exc != ""):
                sides.append(self.exc_type_of(v))  # (an exception's class, or NoneType's: its class object)
            else:
                sides.append(self.refl_class_of(v, self.knownobj(x)))
        elif k.kind == "name" and ((k.s in self.classes and k.s not in self.ltype and self.classes[k.s].exc != "") or (is_excname(k.s) and not self.bound(k.s))):
            sides.append(self.expr(k, ""))  # (an exception class: its class object)
            vals.append(sides[-1])
        elif (k.kind == "name" and k.s not in self.ltype and k.s not in self.gtypes) or (k.kind == "call" and len(k.kids) == 2 and k.kids[1].kind == "None"):
            c = self.refl_type_operand(k)
            sides.append(Val(self.refl_record(c), "%ptr"))
            vals.append(sides[-1])
        else:
            # (a value: an exception class's class object, or else not supported)
            v = self.expr(k, "")
            vals.append(v)
            if is_clsval(unopt(v.t)):
                # (an ordinary class's class object held as a value: its record, or null for None)
                v = Val(v.v, "%ptr")
            elif unopt(v.t) != "exctype":
                self.err("a comparison of type(x) is supported with type(y), y.__class__, a class or a builtin type's name (#486), or a class object of the program's classes (#7)")
            sides.append(v)
    neg = n.s == "is not" or n.s == "!="
    if (unopt(sides[0].t) == "exctype") != (unopt(sides[1].t) == "exctype"):
        # (an exception class is no other type, but type() gives an exception that is None
        # NoneType's class object, which is type(None))
        cobj = sides[0] if unopt(sides[0].t) == "exctype" else sides[1]
        rec = sides[1] if unopt(sides[0].t) == "exctype" else sides[0]
        nrec = self.refl_record("None")
        if rec.v.startswith("@") and rec.v != nrec:
            return Val("true" if neg else "false", "bool")
        nt = self.exc_none_class()
        both = Val(self.scalar('and', [self.ptr_cmp('==', cobj, nt), Val(self.scalar_cmp('eq', rec, Val(nrec, '%ptr')), 'bool')]), "bool")
        return Val(self.scalar('xor', [both, Val('true', 'bool')]), "bool") if neg else both
    if unopt(sides[0].t) == "exctype":
        return self.ptr_cmp('!=' if neg else '==', sides[0], sides[1])
    if sides[0].v.startswith("@") and sides[1].v.startswith("@"):
        same = sides[0].v == sides[1].v
        return Val("true" if same != neg else "false", "bool")
    return Val(self.scalar_cmp('ne' if neg else 'eq', sides[0], sides[1]), "bool")


# ---- getattr, setattr and hasattr with a name the compiler knows (#486)
def gen_refl_name(self, n: Node) -> str:
    # the attribute name argument n gives at compile time: a str literal (or, in a class that
    # specializes on literals, a constant); "" where only the run time knows it
    if n.kind == "kw" or n.kind == "starred" or n.kind == "dstar":
        return ""
    if n.kind == "attr" and n.s == "name" and n.kids[0].kind == "dcfield":
        return n.kids[0].s  # (f.name of a dataclasses.Field: refl_unroll_fields)
    c = self.const_of(n, {}, True) if self.lit_context() else n if n.kind == "str" else None
    return c.s if c is not None and c.kind == "str" else ""


def gen_refl_args(self, name: str, args: list[Node], lo: int, hi: int) -> None:
    # getattr(), setattr(), hasattr() take positional arguments only, lo to hi of them
    for a in args:
        if a.kind == "kw":
            self.err(f"{name}() takes no keyword arguments")
        if a.kind == "starred" or a.kind == "dstar":
            self.err(f"star arguments of {name}() are not supported")
    if len(args) < lo or len(args) > hi:
        n = str(lo) if lo == hi else str(lo) + " or " + str(hi)
        self.err(f"{name} expected {n} arguments, got {len(args)}")


def gen_refl_has(self, c: str, a: str) -> str:
    # what hasattr(x, a) is for a value of exact type c: "y" true, "n" false, "f" its "is
    # assigned" flag says (a field __init__ may leave unassigned), "p" a property's getter says
    # (by raising AttributeError or not)
    if c in self.classes and self.classes[c].mod in GLUE:
        self.refl_supported(c, "hasattr() or getattr() with a default")  # (pyobj.Object's names are not its twin's)
    if c in self.classes and self.classes[c].exc == "" and c not in self.nts:
        ci = self.classes[c]
        if a in ci.methods and ci.methods[a].prop:
            return "p"
        if self.late_absent(ci, a):
            return "n"  # (a field no compiled store assigns yet: Gen.late_fields)
        if a in ci.fflag and c + "." + a not in self.cvars:
            return "f"
    h = self.has(c, a)
    return "y" if h != 0 else "n"


def gen_refl_join(self, vals: list[Val], what: str) -> str:
    # the type of a value that is one of vals (an arm each): their join, or a union of them
    t = ""
    for v in vals:
        if t == "":
            t = v.t
        elif v.t != t:
            j = self.join(t, v.t)
            if j == "":
                j = self.union_type([t, v.t])
                if j.startswith("!"):
                    self.err(f"{what}: {typestr(t)} and {typestr(v.t)} have no common type ({j[1:]})")
            t = j
    return t


def gen_refl_phi(self, vals: list[Val], blocks: list[str], end: str, what: str) -> Val:
    # the value of the arms that reached end (each from its block), as one type (refl_join)
    self.place(end)
    if len(vals) == 0:
        self.unreachable()
        return Val("null", "None")
    t = self.refl_join(vals, what)
    if t == "None":
        return Val("null", "None")
    ph = Ins("phi", t, "")
    for j in range(len(vals)):
        r = self.convert_at(vals[j], t, blocks[j])
        self.incoming(ph, r.v, self.convedge)
    r = Val(self.phi(ph), t)
    if numeric_identity(t) and all(v.idfrom != "" or v.t == "None" for v in vals):
        # Field reads snapshot before later operands can change them. Select that
        # same object with the payload, including an absent field's None default.
        identity = Ins("phi", "dyn", "")
        for j in range(len(vals)):
            self.incoming(identity, vals[j].idfrom if vals[j].idfrom != "" else self.rtdata("pys_dyn_none_box"), blocks[j])
        r.idfrom = self.phi(identity)
    else:
        # A property's typed return keeps a lazy companion. Select it alongside
        # the captured default, including when AttributeError takes the default.
        r = self.numeric_phi(r, vals, blocks)
    return r


def refl_runtime_getattr(self, o: Val, nv: Val, d: Val) -> Val:
    # getattr(o, name[, default]) of an Any o and a run-time name nv: the attribute of that name,
    # else, for a default, its AttributeError gives the default (evaluated first), as CPython's does
    if d.t == "":
        return self.dyn_attr_runtime("get", o, nv, Val("", ""))
    vals: list[Val] = []
    blocks: list[str] = []
    end = self.label()
    self.refl_catch_attr(o, "", self.dyn_box(d), vals, blocks, end, False, None, nv)
    return self.refl_phi(vals, blocks, end, "getattr(o, name, default)")


def gen_refl_catch_attr(self, x: Val, a: str, d: Val, vals: list[Val], blocks: list[str], end: str, truth: bool = False, body: Node | None = None, runtime: Val | None = None) -> None:
    # x.a, a property read, where an AttributeError its getter raises gives d instead (getattr's
    # default, or hasattr's False): the getter in a try block of its own, as CPython catches it;
    # with truth, True where the getter returns (hasattr). body: the lookup, where it is not the
    # read x.a (the __getattr__ of x's class, called for a name it lacks: hook_node)
    if not self.eh:
        self.err("internal error: exception handling is off, which Gen.program decides from the program before it compiles any code")
    c = self.stop_catch()
    outer = self.handler
    self.handler = c.landing
    l = self.label()
    c.tr.body = l
    self.place(l)
    if runtime is not None:
        v = self.dyn_attr_runtime("get", x, runtime, Val("", ""))  # (x's attribute named at run time: an Any x's)
    else:
        v = self.expr(body if body is not None else mk("attr", a, self.line, [self.vnode(x)]), "")
    self.handler = outer
    if truth:
        v = Val("true", "bool")  # (hasattr: the getter returned)
    if not self.term:
        vals.append(v)
        blocks.append(self.cur)
    self.br(end)
    e = self.landing(c.landing, c.slot, c.mark)
    yes = self.label()
    no = self.label()
    self.cbr(self.exc_match(e, self.catch_set(mk("name", "AttributeError", self.line, []))), yes, no)
    self.place(no)
    self.throw(e)
    self.place(yes)
    self.rt("pys_exc_restore", "void", [f"ptr {c.old}"])
    c.tr.exit = end
    vals.append(d)
    blocks.append(self.cur)
    self.br(end)


def gen_refl_getattr(self, args: list[Node], want: str, split: bool = False) -> Val:
    # getattr(o, name, default) with a name the compiler knows: per exact class of o, the
    # attribute where it has it, else the default (a property's getter that raises
    # AttributeError: the default too, as CPython catches it). o and default are evaluated first
    self.refl_args("getattr", args, 2, 3)
    a = self.refl_name(args[1])
    if a == "":
        # (of an Any object, whose attribute is an Any value: that of the name, as dynamic.py finds it)
        o = self.expr(args[0], "")
        if o.t != "dyn":
            self.err("getattr() of a name only the run time knows is supported where its text is used (print(), str(), repr(), an f-string field without a format spec): elsewhere its value would need a type of its own (#487, #489); use a str literal or a constant set of names (#486)")
        nv = self.refl_runtime_name(args[1], "getattr")
        d = self.expr(args[2], "") if len(args) == 3 else Val("", "")
        return refl_runtime_getattr(self, o, refl_name_str(self, nv), d)
    if len(args) == 2 and not split and not self.refl_derived_only(args[0], a):
        return self.expr(mk("attr", a, args[0].line, [args[0]]), want)
    o = self.expr(args[0], "")
    known = self.knownobj(args[0])  # (a template's parameter whose argument is no None)
    d = self.expr(args[2], "") if len(args) == 3 else Val("", "")  # (none: CPython's AttributeError)
    if numeric_identity(d.t) and self.idhere():
        # The default is evaluated before attribute lookup or a property's code.
        # Keep its object now; refl_phi cannot recover a retired lazy binding.
        captured = Val(d.v, d.t).identity(d)
        captured.idfrom = self.dyn_id_box(d).v
        d = captured
    if o.t == "exc" or (o.t in self.classes and self.classes[o.t].exc != ""):
        self.err("getattr() of an exception object is not supported (its fields are read as e.name, after except C as e)")
    vals: list[Val] = []
    blocks: list[str] = []
    end = self.label()
    if o.t == "dyn" and d.t != "":
        # The default is evaluated before lookup. Dynamic attribute reads already
        # preserve the original value and raise AttributeError for a missing name;
        # catch only that exception, just as for a typed property's getter.
        self.refl_catch_attr(o, a, self.dyn_box(d), vals, blocks, end)
        return self.refl_phi(vals, blocks, end, f"getattr(o, '{a}', default)")
    narrow = dict(self.narrowed)
    for lf in self.refl_split(o, known, split):
        self.place(lf.label)
        self.narrowed = dict(narrow)
        h = self.refl_has(lf.c, a)
        if lf.c not in self.classes and h != "n":
            self.err(f"getattr() of '{a}' of {typestr(lf.c)}, a method or attribute of a builtin type, is not supported (#247)")
        if h != "y" and (h == "n" or d.t != "") and has_hook(self, lf.c):
            # an object whose class has a __getattr__: called for a name the class lacks, and by
            # the read where a field is unassigned or a getter raises AttributeError (getfield,
            # hook_prop); its own AttributeError gives the default
            lookup = hook_node(self, lf.v, mk("str", a, self.line, [])) if h == "n" else mk("attr", a, self.line, [self.vnode(lf.v)])
            if d.t != "":
                self.refl_catch_attr(lf.v, a, d, vals, blocks, end, False, lookup)
                continue
            found = self.expr(lookup, "")
            if not self.term:
                vals.append(found)
                blocks.append(self.cur)
                self.br(end)
            continue
        if d.t == "" and (h == "n" or lf.c == "None"):
            cn = "NoneType" if lf.c == "None" else own_name(lf.c)
            self.raise_("AttributeError", self.sconst(f"'{cn}' object has no attribute '{a}'"))
            continue
        if d.t == "" and (h == "p" or h == "f"):
            h = "y"  # (the read raises CPython's AttributeError itself)
        if h == "p":
            self.refl_catch_attr(lf.v, a, d, vals, blocks, end)
            continue
        if h == "f":
            yes = self.label()
            no = self.label()
            self.cbr(self.mem_load(Val(self.fgep(lf.v, self.classes[lf.c].fflag[a]), "&bool")).v, yes, no)
            self.place(no)
            vals.append(d)
            blocks.append(self.cur)
            self.br(end)
            self.place(yes)
        self.rolex = lf.v.v if self.role_field(lf.c, a) else ""  # (exactly lf.c here)
        try:
            v = d if h == "n" else self.expr(mk("attr", a, self.line, [self.vnode(lf.v)]), "")
        finally:
            self.rolex = ""  # (also where the read does not compile: the name may be another value's later)
        if not self.term:
            vals.append(v)
            blocks.append(self.cur)
            self.br(end)
    self.narrowed = narrow
    return self.refl_phi(vals, blocks, end, f"getattr(o, '{a}', default)")


def gen_refl_setattr(self, args: list[Node]) -> Val:
    # setattr(o, name, value): o.name = value, with o and value evaluated first (CPython's order)
    self.refl_args("setattr", args, 3, 3)
    a = self.refl_name(args[1])
    if a == "":
        return self.refl_setattr_runtime(args)
    o = self.expr(args[0], "")
    want = ""
    if o.t in self.classes and a in self.classes[o.t].ftypes and self.classes[o.t].ftypes[a] != NONEVAR:
        want = self.classes[o.t].ftypes[a]
    v = self.expr(args[2], want)
    if o.t in self.classes and (a not in self.classes[o.t].ftypes or (a == " enum int" and self.enum_intlike(o.t)) or (a == " enum str" and self.derives(o.t, "enum$StrEnum"))) and not self.is_prop(o.t, a) and self.classes[o.t].tag > 0:
        self.err(f"setattr() of '{a}' on a {short(o.t)}, which does not have it, would add an attribute to the object, which is not supported (#489)")
    source = self.joinsrc
    self.joinsrc = args[2]
    try:
        self.assign(mk("attr", a, self.line, [self.vnode(o)]), v)
    finally:
        self.joinsrc = source
    return Val("null", "None")


# ---- which programs need exceptions on (Gen.program): a property's getter that a reflective
# lookup calls may raise AttributeError, which getattr() with a default and hasattr() catch
def refl_props(n: Node, out: dict[str, bool]) -> None:
    # the names of the properties the classes in n define (a def decorated @property)
    if n.kind == "def":
        for k in n.kids:
            if k.kind == "deco" and (k.s == "property" or k.s.endswith("$property") or k.s.endswith(".property")):
                out[n.s] = True
    for k in n.kids:
        refl_props(k, out)


def refl_needs_eh(n: Node, props: dict[str, bool]) -> bool:
    # does n hold getattr(o, name, default) or hasattr(o, name) whose name may be a property's:
    # one of props, or a name the run time decides (only where the program has properties)
    if len(props) > 0 and n.kind == "call" and n.kids[0].kind == "name" and ((n.kids[0].s == "getattr" and len(n.kids) == 4) or (n.kids[0].s == "hasattr" and len(n.kids) == 3)):
        a = n.kids[2]
        if a.kind != "str" or a.s in props:
            return True
    for k in n.kids:
        if refl_needs_eh(k, props):
            return True
    return False


# ---- loops over constant sets of attribute names, unrolled (#486)
REFL_BUDGET = 256  # the most copies of a loop body that unrolling compiles (nested loops: their product)


def refl_lits(n: Node) -> list[str] | None:
    # the names a tuple or list display of str literals holds, else None
    if (n.kind != "tuple" and n.kind != "list") or len(n.kids) == 0:
        return None
    out: list[str] = []
    for k in n.kids:
        if k.kind != "str":
            return None
        out.append(k.s)
    return out


def refl_reflective(n: Node, name: str) -> bool:
    # does code n use name as an attribute name: getattr(o, name...), setattr(o, name, v),
    # hasattr(o, name), operator's attrgetter(name) or methodcaller(name, ...) (not in the defs,
    # lambdas and classes in it)
    if n.kind == "def" or n.kind == "lambda" or n.kind == "class" or n.kind == "subclass":
        return False
    if n.kind == "call" and len(n.kids) >= 3 and n.kids[0].kind == "name" and n.kids[0].s in ["getattr", "setattr", "hasattr", "delattr"] and n.kids[2].kind == "name" and n.kids[2].s == name:
        return True
    if n.kind == "call" and len(n.kids) >= 2 and n.kids[1].kind == "name" and n.kids[1].s == name and refl_formatter(n.kids[0]) and len([a for a in n.kids[2:] if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) == 0:
        return True  # (string.Formatter().format(name, ...): a constant template, see refl_formatter)
    if n.kind == "call" and len(n.kids) >= 2 and n.kids[1].kind == "name" and n.kids[1].s == name and (n.kids[0].kind == "name" or n.kids[0].kind == "attr"):
        f = n.kids[0].s[n.kids[0].s.rfind("$") + 1 :]  # (operator$attrgetter: the loader's name for an import)
        if f == "attrgetter" or f == "methodcaller":
            return True
    for k in n.kids:
        if refl_reflective(k, name):
            return True
    return False


def refl_scoped(n: Node) -> bool:
    # does code n define a function, lambda or class (whose code a copy of it would compile again)
    if n.kind == "def" or n.kind == "lambda" or n.kind == "class" or n.kind == "subclass":
        return True
    for k in n.kids:
        if refl_scoped(k):
            return True
    return False


def refl_binds_in(n: Node, name: str) -> bool:
    # does comprehension n bind name as a variable of its own
    if n.kind == "name":
        return n.s == name
    if n.kind == "listcomp" or n.kind == "setcomp" or n.kind == "dictcomp" or n.kind == "nestedcomp":
        for k in n.kids[1:]:
            if k.kind != "listcomp" and k.kind != "nestedcomp" and refl_binds_in(k, name):
                return True
    for k in n.kids:
        if (k.kind == "listcomp" or k.kind == "nestedcomp") and refl_binds_in(k, name):
            return True
    return False


def refl_subst(n: Node, name: str, lit: Node) -> Node:
    # a copy of code n whose reads of name are lit (but in a comprehension that binds name)
    if n.kind == "name" and n.s == name:
        return Node(lit.kind, lit.s, n.line, lit.kids)
    c = Node(n.kind, n.s, n.line)
    c.chk = n.chk
    c.mchk = n.mchk
    c.depth = n.depth
    keep = (n.kind == "listcomp" or n.kind == "setcomp" or n.kind == "dictcomp") and refl_binds_in(n, name)
    for k in n.kids:
        c.kids.append(clone_node(k) if keep else refl_subst(k, name, lit))
    return c


def clone_node(n: Node) -> Node:
    c = Node(n.kind, n.s, n.line, [clone_node(k) for k in n.kids])
    c.chk = n.chk
    c.mchk = n.mchk
    c.depth = n.depth
    c.src = n.src
    return c


def refl_uses(n: Node, name: str, out: list[int]) -> None:
    # count in out the name nodes of name in n: [all of them, those that are a for statement's
    # or a comprehension's iterable, the assignments that bind it to a display of str literals]
    if n.kind == "name" and n.s == name:
        out[0] += 1
    if n.kind == "for" and len(n.kids) > 1 and n.kids[1].kind == "name" and n.kids[1].s == name:
        out[1] += 1
    if (n.kind == "listcomp" or n.kind == "setcomp" or n.kind == "dictcomp") and len(n.kids) == 3 and n.kids[2].kind == "name" and n.kids[2].s == name:
        out[1] += 1
    if (n.kind == "assign" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s == name and refl_lits(n.kids[1]) is not None) or (n.kind == "annassign" and len(n.kids) == 3 and n.kids[0].kind == "name" and n.kids[0].s == name and refl_lits(n.kids[2]) is not None):
        out[2] += 1
    for k in n.kids:
        refl_uses(k, name, out)


def gen_refl_bound_once(self, name: str) -> list[str] | None:
    # the names held by variable name where one statement of its scope's own code binds it to a
    # tuple or list display of str literals and its every other use is as a for loop's (or a
    # comprehension's) iterable: a local of the function, or a variable of the main program's
    # module; else None
    local = not self.modlevel and (name in self.ltype or name in self.assigned) and name not in self.gdecl
    if "$" in name or (not local and (self.curfn.mod != "" or "" not in self.inits)):
        return None
    if local and (self.curfn.node.kind != "def" or name in self.curfn.params or len([p for p in self.curfn.node.kids[0].kids if p.s == name]) > 0):
        return None  # (a parameter, which a loop may iterate before the statement binds it again)
    scope = self.curfn.node.kids[2] if local else self.inits[""].node
    body = scope.kids
    lits: list[str] | None = None
    for st in body:
        if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[0].s == name:
            lits = refl_lits(st.kids[1])
        if st.kind == "annassign" and len(st.kids) == 3 and st.kids[0].kind == "name" and st.kids[0].s == name:
            lits = refl_lits(st.kids[2])
    if lits is None:
        return None
    out = [0, 0, 0]
    refl_uses(scope, name, out)
    return lits if out[2] == 1 and out[0] == out[1] + 1 else None


def gen_refl_const_names(self, it: Node) -> list[str] | None:
    # the attribute names a loop's iterable it gives, where they are constants: a tuple or list
    # display of str literals, or a variable bound once to one and only iterated (see bound_once)
    lits = refl_lits(it)
    if lits is not None:
        return lits
    if it.kind == "name" and not it.chk:
        return self.refl_bound_once(it.s)
    dx = self.refl_dir_of(it)
    if dx is not None:
        # (dir(x)'s, once x is evaluated: refl_unroll_for; but those of an Any x are the run-time
        # names its getattr() takes, in a loop over the list dir() makes of them)
        anyx = self.static_type(dx) == "dyn" if dx.kind == "name" else self.dyn_policy(self.line) and self.dry(dx) == "dyn"
        return None if anyx else []
    return None


def gen_refl_unroll_for(self, n: Node) -> bool:
    # for name in <constant names>: body, where body uses name as an attribute name: the body
    # once per name, each with name read as that literal (name is still assigned it, for the code
    # after the loop): continue goes on to the next copy, break past the loop (and its else
    # block). Over dir(x), one such run per exact class x may have (refl_split)
    tgt = n.kids[0]
    it = n.kids[1]
    body = n.kids[2].kids
    if n.kind != "for":
        return False
    m = ""
    x = self.refl_dict_of(it)
    if x is None and it.kind == "call" and len(it.kids) == 1 and it.kids[0].kind == "attr" and it.kids[0].s in ["items", "keys", "values"]:
        x = self.refl_dict_of(it.kids[0].kids[0])
        m = it.kids[0].s if x is not None else ""
        if x is not None:
            it = it.kids[0].kids[0]
    if x is not None:
        self.refl_unroll_dict(n, it, x, "keys" if m == "" else m)
        return True
    fns = self.refl_dc_names(it)
    if fns is not None:
        self.refl_unroll_fields(n, fns)
        return True
    if tgt.kind != "name":
        return False
    names = self.refl_const_names(it)
    if names is None or not refl_reflective(n.kids[2], tgt.s):
        return False
    asg: dict[str, bool] = {}
    local_names(body, asg)
    if tgt.s in asg or refl_scoped(n.kids[2]):
        return False  # (the run-time name it then is: see refl_getattr)
    groups: list[list[str]] = [names]
    labels: list[str] = [""]
    narrow: list[str] = [""]  # (each group's class, which a variable x of dir(x) is narrowed to)
    objs: list[Val] = [Val("", "")]  # (and its object, whose fields' flags decide the names listed)
    if it.kind == "name":
        self.expr(it, "")  # (its read checks that it is assigned, as the loop's would)
    dx = self.refl_dir_of(it)
    if dx is not None:
        o = self.expr(dx, "")
        groups = []
        labels = []
        narrow = []
        objs = []
        xt = self.ltype.get(dx.s, "") if dx.kind == "name" and dx.s not in asg and self.narrowable(dx.s) else ""
        for lf in self.refl_split(o, self.knownobj(dx)):
            labels.append(lf.label)
            narrow.append(lf.c if xt in self.classes and self.classes[xt].tag > 0 and lf.c in self.classes and lf.c != xt and self.derives(lf.c, xt) else "")
            objs.append(lf.v)
            g: list[str] = []
            for nk in self.refl_dir_names(lf.c):
                g.append(nk[0] if lf.c not in self.classes or self.refl_listed(lf.c, nk) else " " + nk[0])  # (" ": where its flag is set)
            groups.append(g)
    total = 0
    for g in groups:
        total += len(g)
    if total * self.reflcopies > REFL_BUDGET:
        self.err(f"unrolling this loop over {total} attribute names would compile its body {total * self.reflcopies} times, more than the budget of {REFL_BUDGET} copies (#486): use fewer names, or a literal name in each call")
    brk = self.elsebrk if n.kids[2].kids is self.elsekids else self.label()
    after = self.forget(body, tgt)
    outer = self.reflcopies
    self.reflcopies = outer * max(total, 2)
    brks: list[dict[str, str]] = []
    join = self.label()
    for gi in range(len(groups)):
        if labels[gi] != "":
            self.place(labels[gi])
        # (dir() lists a field __init__ may leave unassigned where its flag is set as the loop
        # starts: the list it makes then is what the loop goes through)
        snap: dict[str, str] = {}
        for nm in groups[gi]:
            if nm.startswith(" "):
                snap[nm] = self.mem_load(Val(self.fgep(objs[gi], self.classes[objs[gi].t].fflag[nm[1:]]), "&bool")).v
        for entry in groups[gi]:
            nxt = self.label()
            nm = entry[1:] if entry.startswith(" ") else entry
            if entry.startswith(" "):
                go = self.label()
                self.cbr(snap[entry], go, nxt)
                self.place(go)
            self.narrowed = dict(after)
            if narrow[gi] != "":
                self.narrowed[dx.s if dx is not None else ""] = narrow[gi]  # (its object's exact class here)
            self.assign(tgt, Val(self.sconst(nm), "str"))
            lp = Loop("while", self.cur, self.cur, nxt, brk)
            self.loops.append(lp)
            self.wdepth.append(len(self.exits))
            self.brks.append([])
            self.branch += 1
            self.stmts([refl_subst(st, tgt.s, mk("str", nm, st.line, [])) for st in body])
            self.branch -= 1
            self.wdepth.pop()
            self.loops.pop()
            brks.extend(self.brks.pop())
            self.br(nxt)
            self.place(nxt)
        self.br(join)
    self.place(join)
    self.reflcopies = outer
    self.narrowed = after
    if n.kids[2].kids is self.elsekids:
        self.elsebrks = brks
    else:
        self.br(brk)
        self.place(brk)
    return True


# ---- the names an object answers to (dir(), run-time names) and its __dict__ (vars())
def refl_body(cn: Node) -> list[Node]:
    # the statements of class statement cn's body
    for k in cn.kids:
        if k.kind == "block":
            return k.kids
    return []


def refl_annotated(body: list[Node]) -> bool:
    # does a class body annotate a name (x: int): its class has __annotations__
    for st in body:
        if st.kind == "annassign" and st.kids[0].kind == "name" and (st.kids[1].kind != "noann" or st.s == "Final"):
            return True  # (not a class attribute's x = v, which the class statement makes an annassign)
        if st.kind == "assign" and st.s == "Final":
            return True  # (x: Final = v, a class attribute typed by its value: see typing_forms)
    return False


def gen_refl_supported(self, c: str, what: str) -> None:
    # the classes whose names reflection knows: the program's ordinary classes and dataclasses
    if c not in self.classes:
        return
    self.iface_reflect(c, what)
    ci = self.classes[c]
    why = ""
    if ci.exc != "":
        why = "an exception class"
    elif c in self.nts:
        why = "a NamedTuple"
    elif c.startswith(ITERS + "$"):
        why = "an iterator of a builtin container"
    elif c == RANGEC:
        why = "a range"
    elif c == COMPLEXC:
        why = "a complex number"
    elif self.iterabc_derived(c):
        why = "a class deriving from a class of collections.abc, which ABCMeta gives attributes of its own"
    elif ci.mod in GLUE and self.curfn.mod != ci.mod:
        self.err(f"{what} of a {ci.mod}.{short(c)} object is not supported: its fields are Pystachy's {ci.mod} module's own (its twin's are others), and a program may use only its methods")
    elif opaque_class(ci, self.libdir) and self.curfn.mod != ci.mod:
        tshown = TYPEMODS[ci.mod] + "." + short(c) if TYPEMODS.get(ci.mod, "builtins") != "builtins" else short(c)
        self.err(f"{what} of a {tshown} object is not supported: its fields are Pystachy's {ci.mod} module's own, and CPython's object has no attributes of its own")
    elif ci.bad != "":
        why = ci.bad
    if why != "":
        self.err(f"{what} of a {short(c)} object is not supported: {why} (#486)")


def gen_refl_defines(self, c: str, m: str) -> bool:
    # does a class statement (c's, or a base's whose method c inherits) define method m, or
    # @dataclass write it: a function of the class, which CPython binds (not object's slot wrapper)
    ci = self.classes[c]
    if m not in ci.methods:
        return False
    f = ci.methods[m]
    if f.synthetic or (m == "__init__" and self.is_dc(f.cls) and "no-init" not in self.classes[f.cls].dcopts if f.cls in self.classes else False):
        return True
    owner = f.cls if f.cls in self.classes else c
    for st in refl_body(self.classes[owner].node):
        if st.kind == "def" and st.s == m:
            return True
    return False


def gen_refl_names(self, c: str) -> list[list[str]]:
    # every name an object of class c answers to, as dir(o) lists them (sorted by their bytes),
    # with its kind: "f" a field (an instance attribute), "g" one __init__ may leave unassigned
    # (its flag says), "c" a class attribute, "p" a property, "m" a method, "s" a static and "k" a
    # class method, "o" one object, its type or @dataclass gives (see refl_otext), "u" a slot that
    # no code assigns (an attribute an object never has)
    self.refl_supported(c, "reflection")
    ci = self.classes[c]
    out: dict[str, str] = {}
    for n in HASATTR["any"].split():
        out[n] = "o"
    for n in ["__module__", "__firstlineno__", "__static_attributes__"]:
        out[n] = "o"
    if not ci.slotlimit:
        out["__dict__"] = "o"
        out["__weakref__"] = "o"
    k = c
    while k in self.classes:
        if refl_annotated(refl_body(self.classes[k].node)):
            out["__annotations__"] = "o"  # (a dataclass without fields has none)
        o = self.classes[k].origin if self.classes[k].origin != "" else k
        if o in self.tparams:
            # a generic class's (Generic[T], class C[T]), which its subclasses inherit or get
            for n in ["__class_getitem__", "__orig_bases__", "__parameters__"] + (["__type_params__"] if o in self.pep695 else []):
                out[n] = "o"
        k = self.classes[k].base
    if self.abc_class(c):
        for n in ["__abstractmethods__", "_abc_impl"]:
            out[n] = "o"  # (ABCMeta's, which it sets on each class it makes)
    if self.is_dc(c):
        for n in ["__dataclass_fields__", "__dataclass_params__", "__replace__"]:
            out[n] = "o"
        if self.has(c, "__match_args__") != 0:
            out["__match_args__"] = "o"
    for m in ci.methods:
        f = ci.methods[m]
        if "." in m:
            continue  # (a property's setter or deleter: x.setter)
        if f.prop:
            out[m] = "p"
        elif f.deco == "staticmethod":
            out[m] = "s"
        elif f.deco == "classmethod":
            out[m] = "k"
        elif self.refl_defines(c, m):
            out[m] = "m"
    for fl in ci.ftypes:
        if fl.startswith(" "):
            continue  # (the class tag)
        if self.late_absent(ci, fl):
            continue  # (a field no compiled store assigns yet: Gen.late_fields)
        if fl in ci.fdefault and (fl not in ci.fopts or c in self.nts):
            out[fl] = "c"
        elif fl in ci.fflag and c + "." + fl not in self.cvars:
            out[fl] = "g"
        else:
            out[fl] = "f"
    for fl in ci.slots:
        if fl not in out:
            out[fl] = "u"  # (a slot no code assigns: listed, but never set)
    return [[n, out[n]] for n in sorted(out.keys())]


def gen_refl_listed(self, c: str, nk: list[str]) -> bool:
    # does dir() of an object of class c list name nk (refl_names) whatever the object: all but a
    # field __init__ may leave unassigned, which is listed where its flag is set (a slot always is:
    # its descriptor is the class's)
    return nk[1] != "g" or nk[0] in self.classes[c].slots


def refl_self_stores(n: Node, me: str, out: list[str]) -> None:
    # the attributes code n assigns through me (me.x = ..., me.x: T = ..., (me.a, me.b) = ...,
    # me.x += ...), in order (not in the defs, lambdas and classes in it)
    if n.kind == "def" or n.kind == "lambda" or n.kind == "class" or n.kind == "subclass":
        return
    if n.kind == "attr" and n.kids[0].kind == "name" and n.kids[0].s == me:
        return
    if n.kind == "assign" or (n.kind == "annassign" and len(n.kids) == 3) or n.kind == "augassign":
        # (an annotation without a value, me.x: int, assigns nothing)
        ts = n.kids[:-1] if n.kind == "assign" else n.kids[:1]
        for t in ts:
            refl_target_stores(t, me, out)
    for k in n.kids:
        refl_self_stores(k, me, out)


def refl_target_stores(t: Node, me: str, out: list[str]) -> None:
    if t.kind == "attr" and t.kids[0].kind == "name" and t.kids[0].s == me:
        if t.s not in out:
            out.append(t.s)
    elif t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
        for k in t.kids:
            refl_target_stores(k, me, out)


def gen_refl_init_order(self, c: str, f: FnInfo, out: list[str], maybe: dict[str, bool]) -> bool:
    # append to out the attributes __init__ f assigns to its object (of class c), in the order a
    # run assigns them first: its body's own statements one by one, a super().__init__(...) or
    # Base.__init__(self, ...) statement in the base's. A branch or loop may assign one new
    # attribute (where it runs: the field's flag says), which no later statement assigns after
    # another new one. False where that order is not known (more new attributes in one branch or
    # loop, an assignment through a property's setter). maybe gets the attributes a branch or
    # loop assigns first, which an object may lack after its __init__
    if len(f.params) == 0 or f.node.kind != "def":
        return False
    me = f.params[0]
    cond: dict[str, int] = {}  # (an attribute a branch or loop assigns first: len(out) then)
    for st in f.node.kids[2].kids:
        if st.kind == "expr" and st.kids[0].kind == "call" and st.kids[0].kids[0].kind == "attr" and st.kids[0].kids[0].s == "__init__":
            r = st.kids[0].kids[0].kids[0]
            base = self.classes[f.cls].base if f.cls in self.classes else ""
            if base not in self.classes or self.classes[base].exc != "":
                return False
            if (r.kind == "call" and r.kids[0].kind == "name" and r.kids[0].s == "super") or (r.kind == "name" and r.s == base):
                if "__init__" in self.classes[base].methods and not self.refl_init_order(c, self.classes[base].methods["__init__"], out, maybe):
                    return False
                continue
        stores: list[str] = []
        refl_self_stores(st, me, stores)
        for x in stores:
            if self.is_prop(c, x):
                return False
            if x in cond and len(out) > cond[x]:
                return False
        if st.kind == "assign" or st.kind == "annassign" or st.kind == "augassign":
            for x in stores:
                if x not in out:
                    out.append(x)
                if x in maybe:
                    del maybe[x]  # (assigned whatever the branch did)
            continue
        new = [x for x in stores if x not in out]
        if len(new) > 1:
            return False
        if len(new) == 1:
            out.append(new[0])
            cond[new[0]] = len(out)
            maybe[new[0]] = True
    return True


def refl_field_name(ci: ClassInfo, field: str, libdir: str) -> str:
    # The contextlib port keeps its public func/args/kwds metadata while its setter
    # and generator factory use hidden storage. Other classes retain their own names.
    if ci.mod == "contextlib" and short(ci.origin if ci.origin != "" else ci.name) == "_GeneratorContextManager" and lib_source(ci.node.line, libdir, "contextlib.py"):
        if field == " _func":
            return "func"
        if field in [" _pys_factory", " _pys_func_changed"]:
            return ""
    return field


def gen_refl_dict_order(self, c: str) -> list[str]:
    # the names in the __dict__ of an object of class c, in the order CPython inserts them: the
    # fields __init__ assigns (a dataclass's: its fields), each where it is first assigned;
    # an error where Pystachy does not know that order
    self.refl_supported(c, "vars() or __dict__")
    ci = self.classes[c]
    if ci.slotlimit:
        self.err(f"'{short(c)}' object has no attribute '__dict__' (its class defines __slots__): vars() argument must have __dict__ attribute")
    out, why = self.refl_order(c)
    if why != "":
        self.err(f"vars() of {short(c)}{why}")
    return [fl for fl in out if refl_field_name(ci, fl, self.libdir) != ""]


def gen_refl_order(self, c: str) -> tuple[list[str], str]:
    # refl_dict_order's order, and "" where it is known, else the reason it is not (after the
    # class's name in a message)
    ci = self.classes[c]
    out: list[str] = []
    maybe: dict[str, bool] = {}  # (those an object may lack after its __init__)
    if self.is_dc(c) and c not in self.nts and "no-init" not in ci.dcopts:
        for fl in self.dc_fields(ci):
            if "no-init" in ci.fopts[fl] and fl not in ci.fdefault and fl not in ci.factory:
                return out, f", whose field {fl} its __init__ leaves unassigned, is not supported (#486)"
            out.append(fl)
        if "__post_init__" in ci.methods:
            pi = ci.methods["__post_init__"]
            if not self.refl_init_order(c, pi, out, maybe):
                return out, " is not supported: the order its __post_init__ assigns attributes in is not known at compile time (#486)"
    elif "__init__" in ci.methods and not self.refl_init_order(c, ci.methods["__init__"], out, maybe):
        return out, " is not supported: the order its __init__ assigns attributes in is not known at compile time (an assignment in a branch, a loop or a property's setter) (#486)"
    for fl in out:
        if fl not in ci.ftypes:
            return out, f" is not supported: it assigns attribute {fl}, which is no field of its class (#486)"
    # (a field __init__ may leave unassigned that other code may assign: inserted last then)
    late = [fl for fl in out if fl in maybe and self.refl_late(fl)]
    if len(late) > 1 or (len(late) == 1 and late[0] != out[-1]):
        return out, f" is not supported: its attribute {late[0]}, which its __init__ may leave unassigned, may be assigned later, which inserts it last in the __dict__ (#486)"
    for fl in ci.ftypes:
        if fl.startswith(" ") or fl in out or fl in ci.fextra:
            continue
        if self.late_absent(ci, fl):
            continue  # (a field no compiled store assigns yet: Gen.late_fields)
        if fl in ci.fdefault and (fl not in ci.fopts or c in self.nts):
            if self.refl_stored(fl):
                return out, f" is not supported: its class attribute {fl} may be assigned through an object, which then holds it in its __dict__ (#486)"
            continue  # (a class attribute: not in the object's __dict__)
        return out, f" is not supported: its attribute {fl} is assigned outside __init__, where the order of the __dict__ is not known at compile time (#486)"
    return out, ""


def refl_attr_stores(n: Node, out: dict[str, bool]) -> None:
    # the attribute names that assignments in n assign (o.x = ..., o.x += ..., for o.x in ...)
    if n.kind == "assign" or n.kind == "annassign" or n.kind == "augassign" or n.kind == "for":
        ts = n.kids[:-1] if n.kind == "assign" else n.kids[:1]
        for t in ts:
            refl_attr_targets(t, out)
    for k in n.kids:
        refl_attr_stores(k, out)


def refl_attr_targets(t: Node, out: dict[str, bool]) -> None:
    if t.kind == "attr":
        out[t.s] = True
    elif t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
        for k in t.kids:
            refl_attr_targets(k, out)


def gen_refl_stored(self, name: str) -> bool:
    # does any assignment of the program assign an attribute called name (or setattr() any
    # attribute): a class attribute of that name may be in an object's __dict__
    if len(self.reflstores) == 0:
        self.reflstores[" "] = True
        for m in self.inits:
            refl_attr_stores(self.inits[m].node, self.reflstores)
            if refl_calls(self.inits[m].node, "setattr"):
                self.reflstores["  setattr"] = True
    return name in self.reflstores or "  setattr" in self.reflstores


def gen_refl_late(self, name: str) -> bool:
    # may code other than an __init__'s (or __post_init__'s) own statements assign an attribute
    # called name: a field __init__ leaves unassigned is then inserted last in the object's
    # __dict__ (setattr() with a name that is no literal may assign any)
    if len(self.refllate) == 0:
        self.refllate[" "] = True
        for m in self.inits:
            refl_late_stores(self.inits[m].node, self.refllate, "")
    return name in self.refllate or "  any" in self.refllate


def refl_late_stores(n: Node, out: dict[str, bool], me: str) -> None:
    # the attribute names that code n assigns (see refl_late), but those assigned through me, the
    # first parameter of the __init__ or __post_init__ whose own statements n is in
    if n.kind == "def":
        me = n.kids[0].kids[0].s if (n.s == "__init__" or n.s == "__post_init__") and len(n.kids[0].kids) > 0 else ""
    elif n.kind == "lambda" or n.kind == "class" or n.kind == "subclass":
        me = ""
    ts: list[Node] = []
    if n.kind == "assign":
        ts = n.kids[:-1]
    elif n.kind == "annassign" and len(n.kids) == 3:
        ts = n.kids[:1]
    elif n.kind == "augassign" or n.kind == "for" or n.kind == "compfor":
        ts = n.kids[:1]
    elif (n.kind == "listcomp" or n.kind == "asynccomp") and len(n.kids) > 1:
        ts = n.kids[1:2]
    elif n.kind == "withitem" and len(n.kids) == 2:
        ts = n.kids[1:]
    for t in ts:
        refl_late_targets(t, out, me)
    if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == "setattr":
        if len(n.kids) >= 3 and n.kids[2].kind == "str":
            out[n.kids[2].s] = True
        else:
            out["  any"] = True
    for k in n.kids:
        refl_late_stores(k, out, me)


def refl_late_targets(t: Node, out: dict[str, bool], me: str) -> None:
    if t.kind == "attr" and not (me != "" and t.kids[0].kind == "name" and t.kids[0].s == me):
        out[t.s] = True
    elif t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
        for k in t.kids:
            refl_late_targets(k, out, me)


def refl_calls(n: Node, f: str) -> bool:
    if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == f:
        return True
    for k in n.kids:
        if refl_calls(k, f):
            return True
    return False


def gen_refl_fields_table(self, c: str) -> str:
    # the record of class c (its exact class: a template's specialization has its own layout)
    # with its field table, which pys_refl_vars walks: c's __dict__ order, descriptors, offsets
    order = self.refl_dict_order(c)
    ci = self.classes[c]
    rec = self.refl_layout_record(c)
    d = self.reflrecs[rec]
    if d.refs[4] == "null":
        t = Data("classfields", rec + ".fields")
        t.text = "%C." + c
        for fl in order:
            ft = self.field_type(c, fl)
            if is_union(unopt(ft)) and not self.value_union(ft):
                self.err(f"vars() of {short(c)}, whose field {fl} is a {typestr(ft)}, is not supported (a union of classes: #487)")
            t.refs.append(self.sconst(refl_field_name(ci, fl, self.libdir)))
            t.refs.append(self.sconst("J" if ft == BIG else self.desc(ft, "repr")))  # (a promoting int's {lo, hi}: runtime.c's jbig)
            t.items.append(Val(str(ci.fpos[fl]), "int"))
            flag = ci.fflag[fl] if fl in ci.fflag and c + "." + fl not in self.cvars else -1
            t.items.append(Val(str(flag), "int"))
        self.consts.append(t)
        self.set_refl(d, 4, t.name, 2, Val(str(len(order)), "int"))
    return rec


def gen_refl_layout_record(self, c: str) -> str:
    # the record of exact class c itself (refl_record names a specialization by its template's,
    # the class CPython has, and _FlagType by EnumType; a field table belongs to c's own layout)
    if c in self.classes and (self.classes[c].origin != "" or enum_type_of(self, c) != c):
        name = "@pys.refl.c." + c
        if name not in self.reflrecs:
            base = self.reflrecs[self.refl_record(c)]
            d = Data("classrec", name)
            d.refs = [base.refs[0], base.refs[1], base.refs[2], "null", "null"]
            d.items = [base.items[0], Val("0", "int"), Val("0", "int")]
            self.consts.append(d)
            self.reflrecs[name] = d
        return name
    return self.refl_record(c)


def gen_refl_dict_of(self, n: Node) -> Node | None:
    # the operand x of vars(x) or x.__dict__ (an object's: not a module's or class's), or None
    if n.kind == "call" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s == "vars" and not self.bound("vars") and n.kids[1].kind != "kw" and n.kids[1].kind != "starred":
        return n.kids[1]
    if n.kind == "attr" and n.s == "__dict__" and self.dotted(n) == "":
        x = n.kids[0]
        if x.kind == "name" and x.s in self.classes and x.s not in self.ltype:
            return None
        return x
    return None


def comparison_dict_guard(self, o: Val, known: bool) -> None:
    # Reserved comparison fields must not change the static dictionary value
    # type or order of a previously supported vars() consumer while absent.
    # Once assigned, reject this unsupported late-field reflection explicitly.
    leaves = self.refl_type_of(o, "__name__", known)
    if not any(lf.c in self.classes and len(self.classes[lf.c].fextra) > 0 for lf in leaves):
        return
    end = self.label()
    for lf in self.refl_split(o, known):
        self.place(lf.label)
        if lf.c in self.classes:
            ci = self.classes[lf.c]
            for field in ci.fextra:
                flag = self.mem_load(Val(self.fgep(lf.v, ci.fflag[field]), "&bool"))
                self.guard(flag.v, "TypeError: vars() and __dict__ after comparison-created attributes are not supported (#486)")
        self.br(end)
    self.place(end)


def gen_refl_vars_text(self, o: Val, known: bool) -> Val:
    # repr(vars(o)): the runtime's walk of the field table of o's exact class
    comparison_dict_guard(self, o, known)  # another print argument may have mutated its live view
    leaves = self.refl_type_of(o, "__name__", known)
    for lf in leaves:
        if lf.c == "None" or lf.c not in self.classes:
            self.err(f"vars() argument must have __dict__ attribute: of a {typestr(lf.c)}, it is not supported (#486)")
        self.refl_fields_table(lf.c)
    if len(leaves) == 1:
        rec = Val(self.refl_layout_record(leaves[0].c), "%ptr")
    else:
        sp = self.refl_split(o, known)
        end = self.label()
        ph = Ins("phi", "%ptr", "")
        po = Ins("phi", "%ptr", "")  # (the object itself: a union's member, not its box)
        for lf in sp:
            self.place(lf.label)
            self.incoming(ph, self.refl_layout_record(lf.c), self.cur)
            self.incoming(po, lf.v.v, self.cur)
            self.br(end)
        self.place(end)
        rec = Val(self.phi(ph), "%ptr")
        o = Val(self.phi(po), "%ptr")
    return Val(self.rt("pys_refl_vars", "ptr", [f"ptr {rec.v}", f"ptr {o.v}"]), "str")


# ---- text of what a reflective lookup finds, for consumers that need no value of it
class RText:
    # a deferred text (refl_defer): what vars(o) or getattr(o, name[, default]) looked up as its
    # argument was evaluated, made a str when its consumer converts it (print() converts its
    # arguments once all are evaluated; str(), repr() and f-strings at once)
    def __init__(self, kind: str, o: Val, known: bool):
        self.kind = kind  # "vars" or "getattr"
        self.o = o
        self.known = known  # (o is a template's parameter whose argument is no None)
        self.sel = ""  # getattr: the slot of the arm taken (refl_lookup)
        self.attr = False  # vars: written x.__dict__ (an Any x's error is AttributeError: dyn_vars)
        self.arms: list[RArm] = []


class RArm:
    # one name a run-time getattr may find (refl_lookup): its index, the exact class of its object,
    # the kind of the name (refl_names; "d" the default, "x" the miss), the name, and the slot of
    # the value it found (a value's) or of its object (a method's, an object's own attribute)
    def __init__(self, k: int, c: str, kind: str, name: str):
        self.k = k
        self.c = c
        self.kind = kind
        self.name = name
        self.slot = ""
        self.t = ""


def gen_refl_textual(self, n: Node) -> bool:
    # is n vars(x), x.__dict__ or getattr(x, name[, default]) with a run-time name: what only a
    # consumer of its text supports
    if self.refl_dict_of(n) is not None:
        return True
    return n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == "getattr" and not self.bound("getattr") and (len(n.kids) == 3 or len(n.kids) == 4) and self.refl_name(n.kids[2]) == "" and n.kids[2].kind not in ["kw", "starred", "dstar"]


def gen_refl_defer(self, n: Node) -> Val:
    # evaluate n (see refl_textual) as its consumer's argument: a "%refl" value, the index of its
    # RText, which refl_finish makes the text of
    x = self.refl_dict_of(n)
    if x is not None:
        o = self.refl_dict_operand(n, x)
        r = RText("vars", o, True)
        r.attr = n.kind == "attr"
        if o.t == "dyn":
            # (an Any value without a __dict__ raises as it is evaluated, before the arguments after
            # it are; its text is made from its attributes as its consumer converts it)
            self.dyn_vars(o, r.attr)
    else:
        r = self.refl_lookup(n)
    self.refltexts.append(r)
    return Val(str(len(self.refltexts) - 1), "%refl")


def gen_refl_finish(self, v: Val, conv: str) -> Val:
    # the text of deferred value v (refl_defer): str() of it (conv "str"), or repr() ("repr")
    r = self.refltexts[int(v.v)]
    if r.kind == "vars":
        if r.o.t == "dyn":
            return self.repr(self.dyn_vars(r.o, r.attr))  # (an Any value's: a copy of its attributes now)
        return self.refl_vars_text(r.o, r.known)
    return self.refl_lookup_text(r, conv)


def gen_refl_dict_operand(self, n: Node, x: Node) -> Val:
    # the object of vars(x) or x.__dict__ (n), evaluated: None raises CPython's error there, and
    # each class it may have must have a __dict__ whose order is known (refl_dict_order)
    o = self.expr(x, "")
    if o.t == "dyn" and refl_named_class(self, x):
        self.err(f"vars() argument must have __dict__ attribute: of a {typestr('type[' + x.s + ']')}, it is not supported (#486)")
    if o.t == "dyn":
        return o  # (an Any value's object: its dispatcher checks it, dyn_vars)
    known = self.knownobj(x)
    if o.t == "exc" or (o.t in self.classes and self.classes[o.t].exc != ""):
        self.err("vars() and __dict__ of an exception object are not supported (#486)")
    for lf in self.refl_type_of(o, "__name__", known):
        if lf.c == "None":
            msg = "TypeError: vars() argument must have __dict__ attribute" if n.kind == "call" else "AttributeError: 'NoneType' object has no attribute '__dict__'"
            self.guard(self.ptr_cmp('==', o, Val('null', 'None')).v, msg)
        elif lf.c not in self.classes:
            self.err(f"vars() argument must have __dict__ attribute: of a {typestr(lf.c)}, it is not supported (#486)" if n.kind == "call" else f"type {typestr(lf.c)} has no attribute '__dict__'")
        else:
            self.refl_dict_order(lf.c)
    comparison_dict_guard(self, o, True)
    return o


def gen_refl_unroll_dict(self, n: Node, d: Node, x: Node, m: str) -> None:
    # for k, v in vars(x).items() (x.__dict__, .keys(), .values(), or the dict itself): the body
    # once per name in its __dict__ (refl_dict_order), each reading the attribute as that copy
    # starts, as CPython's iterator over the live __dict__ does (a field __init__ may leave
    # unassigned: only where its flag is set); k is that name, v the value as the join of the
    # fields' types. One run of copies per exact class x may have (refl_split)
    tgt = n.kids[0]
    body = n.kids[2].kids
    o = self.refl_dict_operand(d, x)
    if o.t == "dyn":
        self.err("a loop over vars() or __dict__ of an Any value is not supported: loop over a copy, dict(vars(x)) (#489)")
    if refl_scoped(n.kids[2]):
        self.err("a loop over vars() or __dict__ whose body defines a function, lambda or class is not supported (#486)")
    leaves = self.refl_split(o, True)
    orders: list[list[str]] = []
    types: list[Val] = []
    total = 0
    for lf in leaves:
        order = self.refl_dict_order(lf.c)
        orders.append(order)
        total += len(order)
        for fl in order:
            types.append(Val("", self.field_type(lf.c, fl)))
    if total * self.reflcopies > REFL_BUDGET:
        self.err(f"unrolling this loop over the attributes of {typestr(o.t)} would compile its body {total * self.reflcopies} times, more than the budget of {REFL_BUDGET} copies (#486)")
    # (the values' join only where the loop binds them: a loop over the names alone takes fields
    # of types that join in none)
    vt = self.refl_join(types, f"the values of vars() of {typestr(o.t)}") if len(types) > 0 and m in ["items", "values"] else "int"
    kt = ""  # (the key's name, read as the literal in each copy where the body does not assign it)
    vn: Node | None = None
    if m == "items" and tgt.kind == "tuple" and len(tgt.kids) == 2 and tgt.kids[0].kind == "name":
        kt = tgt.kids[0].s
        vn = tgt.kids[1]
    elif m == "items":
        vn = tgt  # (k, v as one tuple)
    elif m == "keys" and tgt.kind == "name":
        kt = tgt.s
    elif m == "values":
        vn = tgt
    asg: dict[str, bool] = {}
    local_names(body, asg)
    # (a variable x of vars(x) is narrowed to the exact class of each run of copies)
    xt = self.ltype.get(x.s, "") if x.kind == "name" and x.s not in asg and self.narrowable(x.s) else ""
    brk = self.elsebrk if n.kids[2].kids is self.elsekids else self.label()
    after = self.forget(body, tgt)
    outer = self.reflcopies
    self.reflcopies = outer * max(total, 2)
    brks: list[dict[str, str]] = []
    join = self.label()
    for li in range(len(leaves)):
        lf = leaves[li]
        self.place(lf.label)
        ci = self.classes[lf.c]
        ov = Val(lf.v.v, lf.c)
        # (the fields __init__ may leave unassigned, as the loop starts: where its body assigns
        # one, CPython's next step raises, see refl_size_check)
        flagged = [fl for fl in orders[li] if fl in ci.fflag and lf.c + "." + fl not in self.cvars]
        flagged.extend([fl for fl in ci.fextra if fl not in flagged])
        snap = [self.mem_load(Val(self.fgep(ov, ci.fflag[fl]), "&bool")).v for fl in flagged]
        for j in range(len(orders[li])):
            fl = orders[li][j]
            if j > 0:
                self.refl_size_check(ov, flagged, snap)
            nxt = self.label()
            self.narrowed = dict(after)
            if xt in self.classes and self.classes[xt].tag > 0 and lf.c != xt and self.derives(lf.c, xt):
                self.narrowed[x.s] = lf.c
            if fl in ci.fflag and lf.c + "." + fl not in self.cvars:
                go = self.label()
                self.cbr(self.mem_load(Val(self.fgep(ov, ci.fflag[fl]), "&bool")).v, go, nxt)
                self.place(go)
            visible = refl_field_name(ci, fl, self.libdir)
            key = Val(self.sconst(visible), "str")
            if m == "items" and vn is tgt:
                # (plain reads: the instance __dict__'s items, which no __getattr__ answers)
                val = self.coerce(self.getfield(ov, self.field(ov, fl), fl, True), vt)
                self.assign(tgt, self.tuple_([key, val]))
            else:
                if vn is not None:
                    self.assign(vn, self.coerce(self.getfield(ov, self.field(ov, fl), fl, True), vt))
                if kt != "":
                    self.assign(mk("name", kt, n.line, []), key)
                elif m == "keys":
                    self.assign(tgt, key)
            lp = Loop("while", self.cur, self.cur, nxt, brk)
            self.loops.append(lp)
            self.wdepth.append(len(self.exits))
            self.brks.append([])
            self.branch += 1
            sub = kt != "" and kt not in asg
            self.stmts([refl_subst(st, kt, mk("str", visible, st.line, [])) if sub else st for st in body])
            self.branch -= 1
            self.wdepth.pop()
            self.loops.pop()
            brks.extend(self.brks.pop())
            self.br(nxt)
            self.place(nxt)
        if len(orders[li]) > 0:
            self.refl_size_check(ov, flagged, snap)  # (the step that ends the loop)
        self.br(join)
    self.place(join)
    self.reflcopies = outer
    self.narrowed = after
    if n.kids[2].kids is self.elsekids:
        self.elsebrks = brks
    else:
        self.br(brk)
        self.place(brk)


def gen_refl_size_check(self, ov: Val, flagged: list[str], snap: list[str]) -> None:
    # a step of an iterator over the __dict__ of ov: CPython raises where its size changed since
    # the loop began, which here means a field __init__ left unassigned then (one of flagged,
    # whose flags were snap) has been assigned since (no attribute is deleted)
    if len(flagged) == 0:
        return
    ci = self.classes[ov.t]
    bad = ""
    for i in range(len(flagged)):
        now = self.mem_load(Val(self.fgep(ov, ci.fflag[flagged[i]]), "&bool")).v
        d = self.scalar('xor', [Val(now, 'bool'), Val(snap[i], 'bool')])
        bad = d if bad == "" else self.scalar('or', [Val(bad, 'bool'), Val(d, 'bool')])
    self.guard(bad, "RuntimeError: dictionary changed size during iteration")


# ---- dir(), copies of __dict__, and formatting with it
VARS_USES = ("vars(x) and x.__dict__ are supported where they are printed (print(), str(), repr(), an f-string field), "
             "iterated (for k, v in vars(x).items(), .keys(), .values()), formatted (a % format or str.format_map() of a constant "
             "format) or copied (dict(vars(x)), vars(x).copy()): a live __dict__ that code may change is not (#489)")
def gen_refl_dir_names(self, c: str) -> list[list[str]]:
    # dir() of a value of exact type c: [name, kind] sorted (kind "g": present where its flag says)
    if c == "None":
        return [[n, "o"] for n in sorted(HASATTR["any"].split() + ["__bool__"])]
    if c not in self.classes:
        b = "list" if is_list(c) else "dict" if is_dict(c) or is_kw(c) else "tuple" if is_tuple(c) or is_vtuple(c) else "int" if c == "bool" else c[: c.find("[")] if is_set(c) else c
        if b not in HASATTR:
            self.err(f"dir() of a {typestr(c)} is not supported (#486)")
        return [[n, "o"] for n in sorted(HASATTR["any"].split() + HASATTR[b].split())]
    return self.refl_names(c)


def gen_refl_dir(self, x: Node) -> Val:
    # dir(x): a new sorted list of the names x's exact class answers to (refl_names), for each
    # class it may have; a field __init__ may leave unassigned is listed where its flag is set
    o = self.expr(x, "")
    known = self.knownobj(x)
    if o.t == "dyn" and refl_named_class(self, x):
        self.err(f"dir() of a {typestr('type[' + x.s + ']')} is not supported (#486)")
    if o.t == "dyn":
        return self.dyn_dir(o)  # (by its box's exact class: dynamic.py)
    if o.t == "exc" or (o.t in self.classes and self.classes[o.t].exc != "") or o.t == "file" or o.t.startswith("fn[") or o.t.startswith("callable["):
        self.err(f"dir() of a {typestr(o.t)} is not supported (#486)")
    vals: list[Val] = []
    blocks: list[str] = []
    end = self.label()
    for lf in self.refl_split(o, known):
        self.place(lf.label)
        vals.append(refl_dir_list(self, lf.c, lf.v))
        blocks.append(self.cur)
        self.br(end)
    return self.refl_phi(vals, blocks, end, "dir()")


def refl_dir_list(self, c: str, v: Val) -> Val:
    # dir() of value v of exact type c: a new list of its names (refl_dir_names), a field __init__
    # may leave unassigned where its flag is set
    names = self.refl_dir_names(c)
    r = self.rt("pys_list_new", "ptr", [f"i64 {len(names)}"], t="list[str]")
    for nk in names:
        if c in self.classes and not self.refl_listed(c, nk):
            yes = self.label()
            no = self.label()
            self.cbr(self.mem_load(Val(self.fgep(v, self.classes[c].fflag[nk[0]]), "&bool")).v, yes, no)
            self.place(yes)
            self.list_write("list.append", [Val(r, "list[str]"), Val(self.to_slot(Val(self.sconst(nk[0]), "str")), "*str")])
            self.br(no)
            self.place(no)
        else:
            self.list_write("list.append", [Val(r, "list[str]"), Val(self.to_slot(Val(self.sconst(nk[0]), "str")), "*str")])
    return Val(r, "list[str]")


def refl_dir_ok(self, c: str) -> bool:
    # can dir() list the names of an object of exact type c without an error: those of the classes
    # refl_supported takes (an Any value's dir(), which has no compile-time error to give, raises
    # NotImplementedError for another)
    if c not in self.classes:
        return True
    ci = self.classes[c]
    return not (ci.exc != "" or c in self.nts or c.startswith(ITERS + "$") or c == RANGEC or c == COMPLEXC or self.iterabc_derived(c) or ci.mod in GLUE or opaque_class(ci, self.libdir) or ci.bad != "")


def gen_refl_dir_of(self, it: Node) -> Node | None:
    # the operand x of dir(x) or sorted(dir(x)) (a loop's iterable), or None
    if it.kind == "call" and len(it.kids) == 2 and it.kids[0].kind == "name" and it.kids[0].s == "sorted" and not self.bound("sorted"):
        it = it.kids[1]
    if it.kind == "call" and len(it.kids) == 2 and it.kids[0].kind == "name" and it.kids[0].s == "dir" and not self.bound("dir") and it.kids[1].kind != "kw" and it.kids[1].kind != "starred":
        return it.kids[1]
    return None


def gen_refl_dict_copy(self, d: Node) -> Val:
    # dict(vars(x)), vars(x).copy() (x.__dict__ too): a new dict of x's attributes now, from
    # their names to their values as the join of their types, for each class x may have
    x = self.refl_dict_of(d)
    if x is None:
        self.err("internal error: refl_dict_copy of no __dict__")
        return Val("", "")
    o = self.refl_dict_operand(d, x)
    if o.t == "dyn":
        return self.dyn_vars(o, d.kind == "attr")  # (an Any value's: a dict of Any values)
    leaves = self.refl_split(o, True)
    types: list[Val] = []
    for lf in leaves:
        for fl in self.refl_dict_order(lf.c):
            types.append(Val("", self.field_type(lf.c, fl)))
    vt = self.refl_join(types, f"the values of vars() of {typestr(o.t)}") if len(types) > 0 else "int"
    dt = self.ctype("dict", ["str", vt])
    vals: list[Val] = []
    blocks: list[str] = []
    end = self.label()
    for lf in leaves:
        self.place(lf.label)
        r = refl_vars_into(self, Val(lf.v.v, lf.c), dt)
        vals.append(r)
        blocks.append(self.cur)
        self.br(end)
    return self.refl_phi(vals, blocks, end, "vars()")


def refl_vars_into(self, ov: Val, dt: str) -> Val:
    # a new dict of type dt of the attributes object ov (of its exact class) has now, in the order
    # of its __dict__ (refl_dict_order): for a copy of vars(), and an Any value's (dyn_vars)
    ci = self.classes[ov.t]
    r = self.expr(mk("dict", "", self.line, []), dt)
    for fl in self.refl_dict_order(ov.t):
        nxt = ""
        if fl in ci.fflag and ov.t + "." + fl not in self.cvars:
            # (a field __init__ may leave unassigned: where its flag is set)
            go = self.label()
            nxt = self.label()
            self.cbr(self.mem_load(Val(self.fgep(ov, ci.fflag[fl]), "&bool")).v, go, nxt)
            self.place(go)
        kv = targs(dt)  # (["dyn", "dyn"] where the values are Any values or containers: ctype)
        v = self.list_hold(self.getfield(ov, self.field(ov, fl), fl, True), kv[1])  # (a tuple of ints as the dict holds it, a promoting int as a dict of ints does: bigints.py)
        self.dict_store(r.v, self.to_slot(self.store_key(Val(self.sconst(refl_field_name(ci, fl, self.libdir)), "str"), kv[0])), v, kv)
        if nxt != "":
            self.br(nxt)
            self.place(nxt)
    return r


def gen_refl_dict_format(self, d: Node, keys: list[str], fmt: str, what: str) -> Val:
    # fmt formatted with the attributes keys of x (vars(x) or x.__dict__: d) by position, as a %
    # format (what "%") or str.format() of them: x is evaluated, then for each class it may have,
    # each attribute read in order (each key must be one it always has)
    x = self.refl_dict_of(d)
    if x is None:
        return Val("", "")
    o = self.refl_dict_operand(d, x)
    if o.t == "dyn":
        self.err(f"{what} formatting of vars() or __dict__ of an Any value is not supported: format a copy, dict(vars(x)) (#489)")
        return Val("", "")
    vals: list[Val] = []
    blocks: list[str] = []
    end = self.label()
    for lf in self.refl_split(o, True):
        self.place(lf.label)
        ci = self.classes[lf.c]
        order = self.refl_dict_order(lf.c)
        names = [refl_field_name(ci, fl, self.libdir) for fl in order]
        ov = Val(lf.v.v, lf.c)
        args: list[Node] = []
        for k in keys:
            if k not in names:
                self.err(f"KeyError: '{k}': a {what} format reads a key that vars() of {short(lf.c)} does not have (#486)")
            fl = order[names.index(k)]
            if fl in ci.fflag and lf.c + "." + fl not in self.cvars:
                # (a field __init__ may leave unassigned: KeyError where it is, as CPython's dict raises)
                unset = self.scalar('xor', [Val(self.mem_load(Val(self.fgep(ov, ci.fflag[fl]), "&bool")).v, 'bool'), Val('true', 'bool')])
                self.guard(unset, f"KeyError: '{k}'")
            args.append(self.vnode(self.getfield(ov, self.field(ov, fl), fl, True)))
        r = self.percent(fmt, mk("tuple", "", self.line, args), False) if what == "%" else self.str_format(fmt, "format", args)
        vals.append(r)
        blocks.append(self.cur)
        self.br(end)
    return self.refl_phi(vals, blocks, end, what)


def gen_refl_percent(self, fmt: str, d: Node) -> Val:
    # fmt % vars(x) (or x.__dict__), fmt a constant: each %(key)... reads attribute key, in the
    # order the format names them, and fmt % (those values) formats them as CPython does
    out = ""
    keys: list[str] = []
    i = 0
    while i < len(fmt):
        ch = fmt[i]
        if ch != "%":
            out += ch
            i += 1
            continue
        if i + 1 < len(fmt) and fmt[i + 1] == "%":
            out += "%%"
            i += 2
            continue
        if i + 1 >= len(fmt) or fmt[i + 1] != "(":
            self.err("a % format of vars() is supported where each of its fields names a key, %(key)s (#486)")
        j = i + 2
        depth = 1
        while j < len(fmt) and depth > 0:
            if fmt[j] == "(":
                depth += 1
            elif fmt[j] == ")":
                depth -= 1
            j += 1
        if depth > 0:
            self.err("ValueError: incomplete format key")
        keys.append(fmt[i + 2 : j - 1])
        out += "%"
        i = j
    return self.refl_dict_format(d, keys, out, "%")


def gen_refl_format_map(self, fmt: str, d: Node) -> Val:
    # fmt.format_map(vars(x)), fmt a constant: fmt's fields name x's attributes, each read once in
    # the order of their first use, and formatted as fmt.format() of them by position does
    out = ""
    keys: list[str] = []
    i = 0
    while i < len(fmt):
        ch = fmt[i]
        if (ch == "{" or ch == "}") and i + 1 < len(fmt) and fmt[i + 1] == ch:
            out += ch + ch
            i += 2
            continue
        if ch != "{":
            out += ch
            i += 1
            continue
        j = i + 1
        while j < len(fmt) and fmt[j] not in ".[!:}{":
            j += 1
        k = fmt[i + 1 : j]
        if k == "" or k.isdigit():
            self.err("ValueError: Format string contains positional fields: format_map() with vars() needs a name in each field (#486)")
        if k not in keys:
            keys.append(k)
        out += "{" + str(keys.index(k))
        i = j
    return self.refl_dict_format(d, keys, out, "str.format_map()")


def refl_lit_strs(n: Node) -> list[str] | None:
    # the strs of a str literal or a tuple of them, else None
    if n.kind == "str":
        return [n.s]
    if n.kind != "tuple":
        return None
    out: list[str] = []
    for k in n.kids:
        if k.kind != "str":
            return None
        out.append(k.s)
    return out


def refl_fold(n: Node) -> int:
    # in an unrolled copy, a test of str literals only: "x".startswith("t"), "x" == "y", "x" in
    # ("a", "b"), not of one: 1 or 0, else -1
    if n.kind == "unary" and n.s == "not":
        r = refl_fold(n.kids[0])
        return 1 - r if r >= 0 else -1
    if n.kind == "call" and len(n.kids) == 2 and n.kids[0].kind == "attr" and (n.kids[0].s == "startswith" or n.kids[0].s == "endswith") and n.kids[0].kids[0].kind == "str":
        s = n.kids[0].kids[0].s
        ps = refl_lit_strs(n.kids[1])
        if ps is None:
            return -1
        for p in ps:
            if (n.kids[0].s == "startswith" and s.startswith(p)) or (n.kids[0].s == "endswith" and s.endswith(p)):
                return 1
        return 0
    if n.kind == "cmp" and len(n.kids) == 2 and n.kids[0].kind == "str":
        if n.s == "==" or n.s == "!=":
            if n.kids[1].kind != "str":
                return -1
            return 1 if (n.kids[0].s == n.kids[1].s) == (n.s == "==") else 0
        if n.s == "in" or n.s == "not in":
            if n.kids[1].kind == "str":
                return 1 if (n.kids[0].s in n.kids[1].s) == (n.s == "in") else 0
            ps = refl_lit_strs(n.kids[1])
            if ps is None or n.kids[1].kind != "tuple":
                return -1
            return 1 if (n.kids[0].s in ps) == (n.s == "in") else 0
    return -1


# ---- dataclasses.fields(), asdict() and astuple(), made per class (#486)
def gen_refl_dc_class(self, x: Node, what: str) -> str:
    # the dataclass that fields()/asdict()/astuple()'s argument x is (a class's name), or of
    # whose object it is: one class (a hierarchy's base must be narrowed first); "" for an object
    # x, whose evaluation is the caller's
    if x.kind == "name" and x.s in self.classes and x.s not in self.ltype:
        self.class_ready(x)
        c = x.s
        if not self.is_dc(c) or c in self.nts:
            self.err(f"TypeError: must be called with a dataclass type or instance: {what}() of class {short(c)}")
        return c
    return ""


def gen_refl_dc_check(self, t: str, what: str) -> str:
    # the dataclass of an object of static type t, for what(): one class
    if t == "dyn":
        self.err(f"{what}() of an Any value is not supported: narrow it to its dataclass with isinstance() first (#486)")
    cs = self.refl_concrete(t)
    if len(cs) > 1 and what != "fields" and unopt(t) in self.classes and len([c for c in cs if not self.is_dc(c)]) == 0:
        return unopt(t)  # (a dataclass hierarchy's base: its copies dispatch, see refl_dc_copy)
    if len(cs) != 1 or cs[0] not in self.classes or not self.is_dc(cs[0]) or cs[0] in self.nts:
        if len(cs) > 1:
            self.err(f"{what}() of a {typestr(t)}, whose objects may be of several classes, is not supported (#486): narrow it with isinstance() first")
        self.err(f"TypeError: {what}() should be called on dataclass instances" if what != "fields" else f"TypeError: must be called with a dataclass type or instance, not {typestr(t)}")
    return cs[0]


def gen_refl_dc_names(self, it: Node) -> list[str] | None:
    # the field names of dataclasses.fields(X) (a class, or a variable whose object's class is
    # one dataclass), a loop's iterable; else None
    if it.kind != "call" or len(it.kids) != 2 or it.kids[1].kind == "kw" or it.kids[1].kind == "starred":
        return None
    f = it.kids[0]
    nm = self.aliases[f.s] if f.kind == "name" and f.s in self.aliases and f.s not in self.ltype and f.s not in self.gtypes else self.dotted(f) if f.kind == "attr" else ""
    if nm != "dataclasses.fields":
        return None
    c = self.refl_dc_class(it.kids[1], "fields")
    if c == "":
        c = self.refl_dc_check(self.expr(it.kids[1], "").t, "fields")
    ci = self.classes[c]
    return [fl for fl in self.dc_fields(ci) if not fl.startswith(" ")]


def refl_subst_field(n: Node, name: str, fl: str) -> Node:
    # a copy of code n where name is a dataclasses.Field of field fl: name.name is the literal
    # fl, any other read of name a "dcfield" node (an error where it is compiled)
    if n.kind == "attr" and n.s == "name" and n.kids[0].kind == "name" and n.kids[0].s == name:
        return mk("str", fl, n.line, [])
    if n.kind == "name" and n.s == name:
        return mk("dcfield", fl, n.line, [])
    c = Node(n.kind, n.s, n.line)
    c.chk = n.chk
    c.mchk = n.mchk
    c.depth = n.depth
    keep = (n.kind == "listcomp" or n.kind == "setcomp" or n.kind == "dictcomp") and refl_binds_in(n, name)
    for k in n.kids:
        c.kids.append(clone_node(k) if keep else refl_subst_field(k, name, fl))
    return c


def gen_refl_unroll_fields(self, n: Node, names: list[str]) -> None:
    # for f in dataclasses.fields(X): body: the body once per field, f.name read as its literal
    tgt = n.kids[0]
    body = n.kids[2].kids
    if tgt.kind != "name":
        self.err("a loop over dataclasses.fields() needs a name as its target (#486)")
    asg: dict[str, bool] = {}
    local_names(body, asg)
    if tgt.s in asg or refl_scoped(n.kids[2]):
        self.err("a loop over dataclasses.fields() whose body assigns its variable, or defines a function, lambda or class, is not supported (#486)")
    if len(names) * self.reflcopies > REFL_BUDGET:
        self.err(f"unrolling this loop over {len(names)} fields would compile its body {len(names) * self.reflcopies} times, more than the budget of {REFL_BUDGET} copies (#486)")
    brk = self.elsebrk if n.kids[2].kids is self.elsekids else self.label()
    after = self.forget(body, tgt)
    outer = self.reflcopies
    self.reflcopies = outer * max(len(names), 2)
    brks: list[dict[str, str]] = []
    for fl in names:
        nxt = self.label()
        self.narrowed = dict(after)
        lp = Loop("while", self.cur, self.cur, nxt, brk)
        self.loops.append(lp)
        self.wdepth.append(len(self.exits))
        self.brks.append([])
        self.branch += 1
        self.stmts([refl_subst_field(st, tgt.s, fl) for st in body])
        self.branch -= 1
        self.wdepth.pop()
        self.loops.pop()
        brks.extend(self.brks.pop())
        self.br(nxt)
        self.place(nxt)
    self.reflcopies = outer
    self.narrowed = after
    if n.kids[2].kids is self.elsekids:
        self.elsebrks = brks
    else:
        self.br(brk)
        self.place(brk)


def gen_refl_dc_type(self, t: str, what: str, seen: list[str]) -> str:
    # the type of asdict()'s (what "asdict") or astuple()'s copy of a value of type t: a
    # dataclass's object a dict (a tuple), recursively into lists, tuples and dicts; scalars and
    # bytes as they are (CPython's _asdict_inner deep-copies them, and deepcopy returns an
    # immutable object itself; other objects it deep-copies, which is not supported)
    if t in ["int", BIG, BIGOPT, "float", "bool", "str", "bytes", "None"] or self.scalar_union(t):
        return t
    if is_opt(t):
        x = self.refl_dc_type(unopt(t), what, seen)
        return self.optional(x) if self.optional(x) != "" else self.union_type([x, "None"])
    if is_list(t):
        return self.ctype("list", [self.refl_dc_type(targs(t)[0], what, seen)])
    if is_dict(t):
        return self.ctype("dict", [self.refl_dc_type(targs(t)[0], what, seen), self.refl_dc_type(targs(t)[1], what, seen)])
    if is_tuple(t):
        return self.ctype("tuple", [self.refl_dc_type(x, what, seen) for x in targs(t)])
    if is_vtuple(t):
        return self.ctype("vtuple", [self.refl_dc_type(targs(t)[0], what, seen)])
    if t in self.classes and self.is_dc(t) and t not in self.nts:
        if t in seen:
            self.err(f"{what}() of dataclass {short(t)}, which holds objects of its own class, is not supported (#486)")
        rs: list[Val] = []
        for c in self.refl_concrete(t):
            # (each class a hierarchy's object may have: their copies' join)
            ci = self.classes[c]
            if not self.is_dc(c):
                self.err(f"{what}() of a {short(t)}, whose subclass {short(c)} is no dataclass, is not supported (#486)")
            fs = [fl for fl in self.dc_fields(ci) if not fl.startswith(" ")]
            ts = [self.refl_dc_type(ci.ftypes[fl], what, seen + [t]) for fl in fs]
            if what == "astuple":
                rs.append(Val("", self.ctype("tuple", ts)))
            else:
                vt = self.refl_join([Val("", x) for x in ts], f"asdict() of {short(c)}") if len(ts) > 0 else "int"
                rs.append(Val("", self.ctype("dict", ["str", vt])))
        r = self.refl_join(rs, f"{what}() of a {short(t)}, whose classes' copies")
        return self.optional(r)  # (an object of the class may be None, which _asdict_inner keeps)
    self.err(f"{what}() of a dataclass holding a {typestr(t)} is not supported (CPython deep-copies it: #486)")
    return ""


def gen_refl_dc_copy(self, v: Val, what: str, seen: list[str], nonnull: bool = False) -> Val:
    # asdict()'s (astuple()'s) copy of value v (refl_dc_type): new containers throughout, as
    # CPython's _asdict_inner (_astuple_inner) makes them
    t = v.t
    if t in ["int", BIG, BIGOPT, "float", "bool", "str", "bytes", "None"] or self.scalar_union(t):
        return v
    rt = self.refl_dc_type(t, what, seen)
    if is_opt(t) or (t in self.classes and v.v not in self.nn and not nonnull):
        # None stays None; else the copy of the value it holds
        yes = self.label()
        no = self.label()
        end = self.label()
        start = self.cur
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, end, yes)
        self.place(yes)
        inner = self.refl_dc_copy(self.deref(v) if is_opt(t) else Val(v.v, t), what, seen, True)
        inner = self.coerce(inner, rt)
        e1 = self.cur
        self.br(end)
        self.place(no)
        self.unreachable()
        self.place(end)
        ph = Ins("phi", rt, "")
        self.incoming(ph, "null", start)
        self.incoming(ph, inner.v, e1)
        return Val(self.phi(ph), rt)
    if t in self.classes:
        rvals: list[Val] = []
        rblocks: list[str] = []
        rend = self.label()
        for lf in self.refl_split(v, True):
            self.place(lf.label)
            c = lf.c
            ci = self.classes[c]
            ov = Val(v.v, c)
            fs = [fl for fl in self.dc_fields(ci) if not fl.startswith(" ")]
            vals: list[Val] = []
            for fl in fs:
                vals.append(self.refl_dc_copy(self.getfield(ov, self.field(ov, fl), fl), what, seen + [t]))
            if what == "astuple":
                r = self.coerce(self.tuple_(vals), unopt(rt))
            else:
                vt = unopt(rt)
                kids: list[Node] = []
                for j in range(len(fs)):
                    kids.append(mk("str", fs[j], self.line, []))
                    # A promoting int or tuple needs the dict display's storage conversion,
                    # which retains it instead of narrowing it before the store.
                    item = vals[j]
                    if item.t != BIG and not (is_tuple(item.t) and BIG in item.t):
                        item = self.coerce(item, targs(vt)[1])
                    kids.append(self.vnode(item))
                r = self.expr(mk("dict", "", self.line, kids), vt)
            rvals.append(r)
            rblocks.append(self.cur)
            self.br(rend)
        return self.refl_phi(rvals, rblocks, rend, what + "()")
    if is_tuple(t):
        return self.tuple_([self.refl_dc_copy(self.tget(v, j), what, seen) for j in range(len(targs(t)))])
    # a list, dict or runtime-length tuple: a new one of the copies of its items
    x = mk("name", "__pys_dc", self.line, [])
    if is_dict(t):
        k = mk("name", "__pys_dck", self.line, [])
        e = mk("tuple", "", self.line, [mk("call", "", self.line, [mk("name", "__pys_" + what, self.line, []), k]), mk("call", "", self.line, [mk("name", "__pys_" + what, self.line, []), x])])
        comp = mk("dictcomp", "", self.line, [mk("listcomp", "", self.line, [e, mk("tuple", "", self.line, [k, x]), mk("call", "", self.line, [mk("attr", "items", self.line, [self.vnode(v)])])])])
        return self.coerce(self.expr(comp, rt), rt)
    comp = mk("listcomp", "", self.line, [mk("call", "", self.line, [mk("name", "__pys_" + what, self.line, []), x]), x, self.vnode(v)])
    r = self.coerce(self.expr(comp, self.ctype("list", [targs(rt)[0]])), self.ctype("list", [targs(rt)[0]]))
    if is_vtuple(t):
        return self.coerce(r, rt)
    return r


def gen_refl_dataclasses(self, name: str, args: list[Node]) -> Val:
    # dataclasses.asdict(obj), astuple(obj), is_dataclass(x), and the compiler's recursive
    # __pys_asdict / __pys_astuple of a copy's items
    what = name[name.rfind(".") + 1 :].replace("__pys_", "")
    if len(args) != 1 or args[0].kind == "kw" or args[0].kind == "starred":
        self.err(f"{what}() takes one positional argument here (dict_factory/tuple_factory are not supported: #486)")
    if what == "is_dataclass":
        if args[0].kind == "name" and args[0].s in self.classes and args[0].s not in self.ltype:
            self.class_ready(args[0])
            return Val("true" if self.is_dc(args[0].s) and args[0].s not in self.nts else "false", "bool")
        v = self.expr(args[0], "")
        if v.t == "dyn":
            return self.dyn_is_dataclass(v)  # (an Any value's class is known at run time: dynamic.py)
        cs = self.refl_concrete(v.t)
        yes = [c for c in cs if c in self.classes and self.is_dc(c) and c not in self.nts]
        if len(yes) == 0:
            return Val("false", "bool")
        if len(yes) != len(cs):
            self.err(f"is_dataclass() of a {typestr(v.t)}, whose objects may be of several classes, is not supported (#486)")
        return Val("true", "bool") if v.v in self.nn or self.knownobj(args[0]) else self.ptr_cmp('!=', v, Val('null', 'None'))
    v = self.expr(args[0], "")
    if name.startswith("__pys_"):
        return self.refl_dc_copy(v, what, [])
    if args[0].kind == "name" and args[0].s in self.classes and args[0].s not in self.ltype:
        self.err(f"TypeError: {what}() should be called on dataclass instances")
    c = self.refl_dc_check(v.t, what)
    self.notnone(Val(v.v, c), f"TypeError: {what}() should be called on dataclass instances")
    return self.refl_dc_copy(Val(v.v, c), what, [], True)


def gen_refl_union_str(self, v: Val, m: str) -> Val:
    # str() (m "__str__") or repr() ("__repr__") of a reference union of classes: that of the
    # object's exact class, each the way an object of its class is printed (obj_str)
    for c in umembers(unopt(v.t)):
        if c not in self.classes:
            self.err(f"str() or repr() of a {typestr(v.t)} is not supported: narrow it with isinstance() first")
    vals: list[Val] = []
    blocks: list[str] = []
    end = self.label()
    narrow = dict(self.narrowed)
    for lf in self.refl_split(v):
        self.place(lf.label)
        self.narrowed = dict(narrow)
        r = Val(self.sconst("None"), "str") if lf.c == "None" else self.repr(lf.v) if self.bkind(lf.c) != "" and m == "__repr__" else self.to_str(lf.v) if self.bkind(lf.c) != "" else self.obj_str(lf.v, m)
        if not self.term:
            vals.append(r)
            blocks.append(self.cur)
            self.br(end)
    self.narrowed = narrow
    return self.refl_phi(vals, blocks, end, "str()")


# ---- names only the run time knows (#489's first version): hasattr(), the text of getattr()
# and setattr() of a class whose names __slots__ closes. Each exact class the receiver may have
# finds the name in its record's sorted name table (pys_refl_find); the site then switches on
# that index, which LLVM makes a jump table or a lookup table of
KINDS = "fgcpmskou"  # a name table's kinds (refl_names), stored as their positions + 1
SLOT_WRAPPERS = "__delattr__ __eq__ __ge__ __getattribute__ __gt__ __hash__ __init__ __le__ __lt__ __ne__ __repr__ __setattr__ __str__ __bool__".split()
OBJ_BUILTINS = "__dir__ __format__ __getstate__ __reduce__ __reduce_ex__ __sizeof__".split()
TYPE_BUILTINS = "__init_subclass__ __new__ __subclasshook__".split()


def gen_refl_name_list(self, c: str) -> list[list[str]]:
    # the names a value of exact type c answers to, with their kinds: a class's (refl_names),
    # None's (which have kind "o")
    if c == "None" or c not in self.classes:
        return self.refl_dir_names(c)
    return self.refl_names(c)


def gen_refl_names_table(self, c: str) -> str:
    # the record of exact type c with its name table (refl_name_list), made once
    rec = self.refl_layout_record(c) if c in self.classes else self.refl_record(c)
    d = self.reflrecs[rec]
    if d.refs[3] == "null":
        names = self.refl_name_list(c)
        t = Data("classnames", rec + ".names")
        for nk in names:
            t.refs.append(self.sconst(nk[0]))
            t.items.append(Val(str(KINDS.find(nk[1]) + 1), "int"))
        self.consts.append(t)
        self.set_refl(d, 3, t.name, 1, Val(str(len(names)), "int"))
    return rec


def gen_refl_runtime_name(self, a: Node, what: str) -> Val:
    # a run-time attribute name, which must be a str (CPython raises TypeError for another type);
    # one held in Any is checked once the call's other arguments are evaluated (refl_name_str)
    v = self.expr(a, "str")
    if v.t != "str" and v.t != "dyn":
        self.err(f"{what}(): attribute name must be string, not '{typestr(v.t)}'")
    return v


def refl_name_str(self, v: Val) -> Val:
    # a run-time attribute name held in Any, once every argument of the call is evaluated, as
    # CPython's hasattr(), getattr() and setattr() check it: its str, else their TypeError
    if v.t != "dyn":
        return v
    ok = self.label()
    bad = self.label()
    self.cbr(self.dyn_test(v, ["str"]), ok, bad)
    self.place(bad)
    msg = self.concat([Val(self.sconst("attribute name must be string, not '"), "str"), self.dyn_type_name(v), Val(self.sconst("'"), "str")])
    self.raise_("TypeError", msg.v)
    self.place(ok)
    return self.dyn_payload(v, "str")


def gen_refl_find(self, c: str, name: Val) -> str:
    # the index of name in the name table of exact type c's record, or -1
    rec = self.refl_names_table(c)
    return self.rt("pys_refl_find", "i64", [f"ptr {rec}", f"ptr {name.v}"])


def refl_named_class(self, x: Node) -> bool:
    # is x the name of a class of the program: its class object, which a dynamic module holds as
    # an Any value, where typed code's dir(), vars() and run-time hasattr()/setattr() reject it;
    # their Any paths, made for objects, keep that rejection
    return x.kind == "name" and x.s in self.classes and x.s not in self.ltype


def gen_refl_hasattr(self, args: list[Node]) -> Val:
    # hasattr(o, name) with a run-time name: per exact class of o, whether its name table holds
    # name, but where name is a field __init__ may leave unassigned (its flag) or a property (its
    # getter, whose AttributeError means False)
    self.refl_args("hasattr", args, 2, 2)
    o = self.expr(args[0], "")
    known = self.knownobj(args[0])
    nv = refl_name_str(self, self.refl_runtime_name(args[1], "hasattr"))
    if o.t == "dyn" and refl_named_class(self, args[0]):
        self.err(f"hasattr() of a {typestr('type[' + args[0].s + ']')} with a name only the run time knows is not supported (#489)")
    if o.t == "dyn":
        return self.dyn_attr_runtime("has", o, nv, Val("", ""))  # (the name's dispatcher: dynamic.py)
    if o.t == "exc" or (o.t in self.classes and self.classes[o.t].exc != ""):
        self.err("hasattr() of an exception object is not supported (#489)")
    vals: list[Val] = []
    blocks: list[str] = []
    end = self.label()
    narrow = dict(self.narrowed)
    for lf in self.refl_split(o, known):
        self.place(lf.label)
        self.narrowed = dict(narrow)
        names = self.refl_name_list(lf.c)
        idx = self.refl_find(lf.c, nv)
        hooked = has_hook(self, lf.c)  # (its class's __getattr__ decides where the lookup fails)
        for j in range(len(names)):
            kind = names[j][1]
            if kind != "g" and kind != "p" and kind != "u":
                continue
            yes = self.label()
            no = self.label()
            self.cbr(self.num_cmp('==', Val(idx, "int"), Val(str(j), "int")).v, yes, no)
            self.place(yes)
            if hooked:
                self.refl_catch_attr(lf.v, names[j][0], Val("false", "bool"), vals, blocks, end, True, hook_node(self, lf.v, mk("str", names[j][0], self.line, [])) if kind == "u" else None)
            elif kind == "u":
                vals.append(Val("false", "bool"))
                blocks.append(self.cur)
                self.br(end)
            elif kind == "g":
                vals.append(Val(self.mem_load(Val(self.fgep(lf.v, self.classes[lf.c].fflag[names[j][0]]), "&bool")).v, "bool"))
                blocks.append(self.cur)
                self.br(end)
            else:
                self.refl_catch_attr(lf.v, names[j][0], Val("false", "bool"), vals, blocks, end, True)
            self.place(no)
        if hooked:
            # (a name its class lacks: __getattr__ is asked for it, and raises AttributeError or not)
            miss = self.label()
            self.cbr(self.num_cmp('>=', Val(idx, "int"), Val("0", "int")).v, end, miss)
            vals.append(Val("true", "bool"))
            blocks.append(self.cur)
            self.place(miss)
            self.refl_catch_attr(lf.v, "", Val("false", "bool"), vals, blocks, end, True, hook_node(self, lf.v, self.vnode(nv)))
            continue
        vals.append(self.num_cmp('>=', Val(idx, "int"), Val("0", "int")))
        blocks.append(self.cur)
        self.br(end)
    self.narrowed = narrow
    return self.refl_phi(vals, blocks, end, "hasattr()")


def gen_refl_otext(self, c: str, name: str) -> str:
    # how str() of attribute name (kind "o") of an object of exact type c is made: "=<text>" a
    # constant, "w" a method-wrapper and "b" a builtin method of the object, "t" a builtin
    # method of its type, "v" its __dict__, "" where Pystachy does not know it
    if c == "None":
        cn = "NoneType"
        if name == "__class__":
            return "=<class 'NoneType'>"
        if name == "__doc__":
            return "=The type of the None singleton."
    else:
        ci = self.classes[c]
        cn = short(c)
        mod = self.refl_type_name(c, "__module__")
        if name == "__class__":
            return f"=<class '{mod}.{cn}'>"
        if name == "__module__":
            return "=" + mod
        if name == "__weakref__":
            return "=None"
        if name == "__dict__":
            return "v"
        if name == "__doc__":
            # (as CPython 3.13's compiler keeps a docstring: clean_doc)
            body = refl_body(ci.node)
            return "=" + clean_doc(body[0].kids[0].s) if len(body) > 0 and body[0].kind == "expr" and body[0].kids[0].kind == "str" and not self.is_dc(c) else "=None" if not self.is_dc(c) else ""
        if name == "__firstlineno__":
            line = ci.node.line
            for k in ci.node.kids:
                if k.kind == "deco" and k.line < line:
                    line = k.line
            return "=" + str(line)
        if name == "__static_attributes__":
            out: list[str] = []
            for st in refl_body(ci.node):
                if st.kind == "def":
                    refl_static_attrs(st, out)
            names = sorted(out)
            return "=(" + ", ".join(["'" + x + "'" for x in names]) + ("," if len(names) == 1 else "") + ")"
        if name == "__hash__" and "__eq__" in ci.methods and self.refl_defines(c, "__eq__") and "__hash__" not in ci.methods:
            return "=None"
    if name in SLOT_WRAPPERS:
        return "w"
    if name in OBJ_BUILTINS:
        return "b"
    if name in TYPE_BUILTINS:
        return "t"
    return ""


def refl_static_attrs(n: Node, out: list[str]) -> None:
    # the attributes CPython 3.13 lists in a class's __static_attributes__ that code n (in the class
    # body, not a class nested in it) stores as self.x, the name self as its compiler checks it: by
    # an assignment, an annotated one with a value, a for loop's, a comprehension's or a with
    # statement's target, also in nested functions and lambdas; not by += or del
    if n.kind == "class" or n.kind == "subclass":
        return
    ts: list[Node] = []
    if n.kind == "assign":
        ts = n.kids[:-1]
    elif n.kind == "annassign" and len(n.kids) == 3:
        ts = n.kids[:1]
    elif n.kind == "for" or n.kind == "compfor":
        ts = n.kids[:1]
    elif (n.kind == "listcomp" or n.kind == "asynccomp") and len(n.kids) > 1:
        ts = n.kids[1:2]
    elif n.kind == "withitem" and len(n.kids) == 2:
        ts = n.kids[1:]
    for t in ts:
        refl_target_stores(t, "self", out)
    for k in n.kids:
        refl_static_attrs(k, out)


def refl_arm_read(self, r: RText, arm: RArm, lookup: Node, catch: bool, end: str) -> None:
    # an arm of refl_lookup whose value the lookup gives now (a field's or property's read, or the
    # __getattr__ of the object's class, called for a name it lacks): kept in a slot of its own,
    # and the arm selected; where catch, in a try block of its own, whose AttributeError selects
    # the default (arm 0)
    if catch and not self.eh:
        self.err("internal error: exception handling is off, which Gen.program decides from the program before it compiles any code")
    cc = self.stop_catch() if catch else None
    outer = self.handler
    if cc is not None:
        self.handler = cc.landing
        body = self.label()
        cc.tr.body = body
        self.place(body)
    v = self.expr(lookup, "")
    self.handler = outer
    arm.slot = self.alloca(v.t, "")
    self.mstore(v.t, v.v, arm.slot)
    arm.c = arm.c + "\x01" + v.t
    self.mstore('int', str(arm.k), r.sel)
    self.br(end)
    if cc is not None:
        e = self.landing(cc.landing, cc.slot, cc.mark)
        caught = self.label()
        other = self.label()
        self.cbr(self.exc_match(e, self.catch_set(mk("name", "AttributeError", self.line, []))), caught, other)
        self.place(other)
        self.throw(e)
        self.place(caught)
        self.rt("pys_exc_restore", "void", [f"ptr {cc.old}"])
        cc.tr.exit = end
        self.mstore('int', '0', r.sel)
        self.br(end)


def gen_refl_lookup(self, n: Node) -> RText:
    # getattr(o, name[, default]) with a run-time name, as a consumer of its text evaluates it:
    # per exact class of o, the name's index in its name table selects what CPython's lookup
    # does now: a field's or property's value (kept in a slot of its own), else what its text
    # needs later (refl_lookup_text); a name it does not have is the default, else CPython's
    # AttributeError. The arm taken is kept in the RText's slot sel
    args = n.kids[1:]
    self.refl_args("getattr", args, 2, 3)
    o = self.expr(args[0], "")
    known = self.knownobj(args[0])
    nv = self.refl_runtime_name(args[1], "getattr")
    d = self.expr(args[2], "") if len(args) == 3 else Val("", "")
    nv = refl_name_str(self, nv)
    if o.t == "exc" or (o.t in self.classes and self.classes[o.t].exc != ""):
        self.err("getattr() of an exception object is not supported (#489)")
    r = RText("getattr", o, known)
    r.sel = self.alloca("int", "")
    if o.t == "dyn":
        # (an Any object's attribute, an Any value found now, whose text is made as a default's is)
        arm = RArm(0, "", "d", "")
        arm.t = "dyn"
        arm.slot = refl_runtime_getattr(self, o, nv, d).v
        r.arms.append(arm)
        self.mstore("int", "0", r.sel)
        return r
    if d.t != "":
        r.arms.append(RArm(0, "", "d", ""))
        r.arms[0].t = d.t
        r.arms[0].slot = d.v  # (the default's value: evaluated before the lookup, as CPython does)
    end = self.label()
    narrow = dict(self.narrowed)
    for lf in self.refl_split(o, known):
        self.place(lf.label)
        self.narrowed = dict(narrow)
        if lf.c != "None" and lf.c not in self.classes:
            self.err(f"the text of getattr(o, name) for a run-time name is not supported where o may be a {typestr(lf.c)}, whose methods are no values (#247, #489)")
        # Keep the receiver extracted under this leaf's union tag guard, or read at its exact
        # class under its class test. The later text consumer dispatches on the attribute
        # selector, after the branches merge; it must not reinterpret the original box's
        # payload, or read the object at a narrower class, there without that test's proof.
        receiver = ""
        if lf.c != "None" and (is_union(unopt(o.t)) or lf.c != unopt(o.t)):
            receiver = self.alloca(lf.c, "")
            self.mstore(lf.c, lf.v.v, receiver)
        names = self.refl_name_list(lf.c)
        for nk in names:
            if nk[1] == "o" and self.refl_otext(lf.c, nk[0]) == "":
                self.err(f"the text of getattr(o, name) for a run-time name is not supported where o may be a {short(lf.c) if lf.c != 'None' else 'None'}, whose attribute {nk[0]} Pystachy cannot print (#489)")
            if nk[1] == "o" and self.refl_otext(lf.c, nk[0]) == "v":
                self.refl_fields_table(lf.c)
        idx = self.refl_find(lf.c, nv)
        hooked = has_hook(self, lf.c)
        for j in range(len(names)):
            nm = names[j][0]
            kind = names[j][1]
            if kind == "u":
                continue  # (a slot never set: the miss below)
            arm = RArm(len(r.arms), lf.c, kind, nm)
            arm.slot = receiver  # (shared by this leaf's methods and object attributes)
            r.arms.append(arm)
            yes = self.label()
            no = self.label()
            self.cbr(self.num_cmp('==', Val(idx, "int"), Val(str(j), "int")).v, yes, no)
            self.place(yes)
            if kind in ["f", "g", "c", "p"]:
                if d.t != "" and kind == "g" and not hooked:
                    there = self.label()
                    miss = self.label()
                    self.cbr(self.mem_load(Val(self.fgep(lf.v, self.classes[lf.c].fflag[nm]), "&bool")).v, there, miss)
                    self.place(miss)
                    self.mstore('int', '0', r.sel)
                    self.br(end)
                    self.place(there)
                # (a getter's AttributeError gives the default, as CPython catches it; so does that
                # of the __getattr__ which the read of an unassigned field calls)
                refl_arm_read(self, r, arm, mk("attr", nm, self.line, [self.vnode(lf.v)]), d.t != "" and (kind == "p" or (hooked and kind == "g")), end)
                self.place(no)
                continue
            self.mstore('int', str(arm.k), r.sel)
            self.br(end)
            self.place(no)
        if hooked:
            # (a name its class lacks: what its __getattr__ returns for it, kept as a field's value)
            arm = RArm(len(r.arms), lf.c, "f", "__getattr__")
            r.arms.append(arm)
            refl_arm_read(self, r, arm, hook_node(self, lf.v, self.vnode(nv)), d.t != "", end)
            continue
        if d.t != "":
            self.mstore('int', '0', r.sel)
        else:
            cn = "NoneType" if lf.c == "None" else own_name(lf.c)
            m = self.rt("pys_str_add", "ptr", [f"ptr {self.sconst(chr(39) + cn + chr(39) + ' object has no attribute ' + chr(39))}", f"ptr {nv.v}"])
            m = self.rt("pys_str_add", "ptr", [f"ptr {m}", f"ptr {self.sconst(chr(39))}"])
            self.raise_("AttributeError", m)
        self.br(end)
    self.narrowed = narrow
    self.place(end)
    return r


def gen_refl_lookup_text(self, r: RText, conv: str) -> Val:
    # the text of what refl_lookup found (str(), or repr() for conv "repr"): the arm in r.sel
    sel = self.mload('int', r.sel)
    vals: list[Val] = []
    blocks: list[str] = []
    end = self.label()
    for i in range(len(r.arms)):
        arm = r.arms[i]
        nxt = self.label() if i + 1 < len(r.arms) else ""
        if nxt != "":
            yes = self.label()
            self.cbr(self.num_cmp('==', Val(sel, "int"), Val(str(arm.k), "int")).v, yes, nxt)
            self.place(yes)
        vals.append(self.refl_arm_text(r, arm, conv))
        blocks.append(self.cur)
        self.br(end)
        if nxt != "":
            self.place(nxt)
    return self.refl_phi(vals, blocks, end, "getattr()")


def gen_refl_arm_text(self, r: RText, arm: RArm, conv: str) -> Val:
    # the text of one arm of a run-time getattr (see refl_lookup)
    if arm.kind == "d":
        v = Val(arm.slot, arm.t)
        return self.repr(v) if conv == "repr" else self.to_str(v)
    c = arm.c[: arm.c.find("\x01")] if "\x01" in arm.c else arm.c
    if arm.kind in ["f", "g", "c", "p"]:
        t = arm.c[arm.c.find("\x01") + 1 :]
        v = Val(self.mload(t, arm.slot), t)
        return self.repr(v) if conv == "repr" else self.to_str(v)
    # The object captured by lookup, already extracted from a union under its tag guard, or
    # read at its exact class under its class test.
    if c == "None":
        obj = Val(self.refl_record("None"), "%ptr")
    elif arm.slot != "":
        obj = Val(self.mload(c, arm.slot), c)
    else:
        obj = Val(r.o.v, c)
    if arm.kind == "m":
        f = self.classes[c].methods[arm.name]
        q = short(f.cls if f.cls in self.classes else c) + "." + arm.name
        rp = self.obj_str(Val(obj.v, c), "__repr__")
        s = self.rt("pys_str_add", "ptr", [f"ptr {self.sconst('<bound method ' + q + ' of ')}", f"ptr {rp.v}"])
        return Val(self.rt("pys_str_add", "ptr", [f"ptr {s}", f"ptr {self.sconst('>')}"]), "str")
    if arm.kind == "s":
        f = self.classes[c].methods[arm.name]
        q = short(f.cls if f.cls in self.classes else c) + "." + arm.name
        addr = Val(self.scalar_cast('ptrtoint', Val(self.refl_record(c), '%ptr'), 'int'), "int")
        hx = self.builtin("hex", [self.vnode(addr)], "")
        s = self.rt("pys_str_add", "ptr", [f"ptr {self.sconst('<function ' + q + ' at ')}", f"ptr {hx.v}"])
        return Val(self.rt("pys_str_add", "ptr", [f"ptr {s}", f"ptr {self.sconst('>')}"]), "str")
    if arm.kind == "k":
        f = self.classes[c].methods[arm.name]
        q = short(f.cls if f.cls in self.classes else c)
        return Val(self.sconst(f"<bound method {q}.{arm.name} of <class '{self.refl_type_name(c, '__module__')}.{short(c)}'>>"), "str")
    how = self.refl_otext(c, arm.name)
    cn = "NoneType" if c == "None" else own_name(c)
    if how.startswith("="):
        text = how[1:]
        if conv == "repr" and (arm.name == "__module__" or arm.name == "__doc__") and text != "None":
            return self.repr(Val(self.sconst(text), "str"))
        return Val(self.sconst(text), "str")
    if how == "v":
        return Val(self.rt("pys_refl_vars", "ptr", [f"ptr {self.refl_layout_record(c)}", f"ptr {obj.v}"]), "str")
    if how == "w":
        return Val(self.rt("pys_default_repr", "ptr", [f"ptr {self.sconst('method-wrapper ' + chr(39) + arm.name + chr(39) + ' of ' + cn)}", f"ptr {obj.v}"]), "str")
    if how == "b":
        return Val(self.rt("pys_default_repr", "ptr", [f"ptr {self.sconst('built-in method ' + arm.name + ' of ' + cn)}", f"ptr {obj.v}"]), "str")
    return Val(self.rt("pys_default_repr", "ptr", [f"ptr {self.sconst('built-in method ' + arm.name + ' of type')}", f"ptr {self.refl_record(c)}"]), "str")


def gen_refl_setattr_runtime(self, args: list[Node]) -> Val:
    # setattr(o, name, value) with a run-time name, where o's classes close their names with
    # __slots__: per exact class, a slot field stores the value (which must fit every slot field,
    # as any may be the one named), a property calls its setter, and every other name raises
    # CPython's error: AttributeError (read-only, or no __dict__ for a new name), TypeError for
    # __class__
    o = self.expr(args[0], "")
    known = self.knownobj(args[0])
    nv = self.refl_runtime_name(args[1], "setattr")
    v = self.expr(args[2], "")
    nv = refl_name_str(self, nv)
    if o.t == "dyn" and refl_named_class(self, args[0]):
        self.err(f"setattr() of a {typestr('type[' + args[0].s + ']')} with a name only the run time knows is not supported (#489)")
    if o.t == "dyn":
        return self.dyn_attr_runtime("set", o, nv, v)  # (the name's dispatcher: dynamic.py)
    if o.t == "exc" or (o.t in self.classes and self.classes[o.t].exc != ""):
        self.err("setattr() of an exception object is not supported (#489)")
    end = self.label()
    narrow = dict(self.narrowed)
    for lf in self.refl_split(o, known):
        self.place(lf.label)
        self.narrowed = dict(narrow)
        if lf.c == "None":
            m = self.rt("pys_str_add", "ptr", [f"ptr {self.sconst(chr(39) + 'NoneType' + chr(39) + ' object has no attribute ' + chr(39))}", f"ptr {nv.v}"])
            m = self.rt("pys_str_add", "ptr", [f"ptr {m}", f"ptr {self.sconst(chr(39) + ' and no __dict__ for setting new attributes')}"])
            self.raise_("AttributeError", m)
            continue
        ci = self.classes[lf.c] if lf.c in self.classes else None
        if ci is None or not ci.slotlimit:
            self.err(f"setattr() of a name only the run time knows is supported for objects whose class closes its names with __slots__; an object of {typestr(lf.c)} may get a new attribute, which needs per-object storage (#489)")
            continue
        if "frozen" in ci.dcopts:
            self.err("setattr() of a run-time name on a frozen dataclass is not supported (#489)")
        names = self.refl_names(lf.c)
        idx = self.refl_find(lf.c, nv)
        cn = own_name(lf.c)
        for j in range(len(names)):
            nm = names[j][0]
            kind = names[j][1]
            yes = self.label()
            no = self.label()
            self.cbr(self.num_cmp('==', Val(idx, "int"), Val(str(j), "int")).v, yes, no)
            self.place(yes)
            if kind == "u":
                self.err(f"setattr() of a run-time name is not supported where it may name slot {nm} of {cn}, which no code assigns (#489)")
            if kind == "f" or kind == "g":
                ft = ci.ftypes[nm]
                if not (v.t == ft or self.widens(v.t, ft) or self.converts(v.t, ft)):
                    self.err(f"setattr() of a run-time name with a {typestr(v.t)} is not supported: the name may be {cn}'s field {nm}, a {typestr(ft)} (#489)")
                self.assign(mk("attr", nm, self.line, [self.vnode(lf.v)]), v)
            elif kind == "p":
                self.assign(mk("attr", nm, self.line, [self.vnode(lf.v)]), v)
            elif nm == "__class__":
                self.raise_("TypeError", self.sconst(f"__class__ must be set to a class, not '{self.refl_type_name(v.t, '__name__') if self.refl_type_name(v.t, '__name__') != '' else typestr(v.t)}' object"))
            else:
                self.raise_("AttributeError", self.sconst(f"'{cn}' object attribute '{nm}' is read-only"))
            self.br(end)
            self.place(no)
        m = self.rt("pys_str_add", "ptr", [f"ptr {self.sconst(chr(39) + cn + chr(39) + ' object has no attribute ' + chr(39))}", f"ptr {nv.v}"])
        m = self.rt("pys_str_add", "ptr", [f"ptr {m}", f"ptr {self.sconst(chr(39) + ' and no __dict__ for setting new attributes')}"])
        self.raise_("AttributeError", m)
    self.narrowed = narrow
    self.place(end)
    return Val("null", "None")


def gen_refl_replace_changes(self, obj: Node, d: Val) -> None:
    # dataclasses.replace(obj, **changes) with changes a dict[str, T]: a key may name any init
    # field, so T must fit each; even then, which field a key names is known only at run time
    # (#489's named rejection)
    o = self.expr(obj, "")
    vt = targs(d.t)[1]
    if o.t in self.classes and self.is_dc(o.t):
        ci = self.classes[o.t]
        for fl in self.dc_fields(ci):
            ft = ci.ftypes[fl]
            if "no-init" not in ci.fopts[fl] and not (vt == ft or self.widens(vt, ft) or self.converts(vt, ft)):
                self.err(f"replace(obj, **changes) with a {typestr(d.t)} is not supported: a key may name field {fl} of {short(o.t)} ({typestr(ft)}), which a value of type {typestr(vt)} does not fit (#489)")
    self.err(f"replace(obj, **changes) with a {typestr(d.t)} is not supported: which field each key names is known only at run time (#489)")


def gen_refl_hasattr_lit(self, o: Val, a: str, known: bool) -> Val:
    # hasattr(o, "a") where a class o may have makes a a property: its getter decides, by
    # raising AttributeError or not, per exact class (refl_has)
    vals: list[Val] = []
    blocks: list[str] = []
    end = self.label()
    narrow = dict(self.narrowed)
    for lf in self.refl_split(o, known):
        self.place(lf.label)
        self.narrowed = dict(narrow)
        h = self.refl_has(lf.c, a)
        if h != "y" and has_hook(self, lf.c):
            # (its class's __getattr__ decides where the class lacks a or the read of it fails)
            self.refl_catch_attr(lf.v, a, Val("false", "bool"), vals, blocks, end, True, hook_node(self, lf.v, mk("str", a, self.line, [])) if h == "n" else None)
            continue
        if h == "p":
            self.refl_catch_attr(lf.v, a, Val("false", "bool"), vals, blocks, end, True)
            continue
        if h == "f":
            vals.append(Val(self.mem_load(Val(self.fgep(lf.v, self.classes[lf.c].fflag[a]), "&bool")).v, "bool"))
        else:
            vals.append(Val("true" if h == "y" else "false", "bool"))
        blocks.append(self.cur)
        self.br(end)
    self.narrowed = narrow
    return self.refl_phi(vals, blocks, end, "hasattr()")


def gen_refl_prop_in(self, t: str, a: str) -> bool:
    # may a value of static type t be an object whose class makes a a property
    for c in self.refl_concrete(t):
        if c in self.classes and a in self.classes[c].methods and self.classes[c].methods[a].prop:
            return True
    return False


def gen_refl_derived_only(self, x: Node, a: str) -> bool:
    # is x a variable of a hierarchy's class that lacks attribute a, which a class derived from it
    # has: getattr(x, "a") then reads it where x's object has it (refl_getattr)
    if x.kind != "name" or self.whole != 0:
        return False  # (static_type: a variable's, outside the search for a fill)
    t = self.static_type(x)
    if t not in self.classes or self.classes[t].tag == 0 or a in self.classes[t].ftypes or a in self.classes[t].methods:
        return False
    for c in self.refl_concrete(t):
        if a in self.classes[c].ftypes or a in self.classes[c].methods:
            return True
    return False


def refl_formatter(f: Node) -> bool:
    # is callee f string.Formatter().format, of the base Formatter itself (lib/string.py's, whose
    # get_field, get_value, format_field and convert_field are str.format()'s)
    return f.kind == "attr" and f.s == "format" and f.kids[0].kind == "call" and len(f.kids[0].kids) == 1 and f.kids[0].kids[0].kind == "name" and f.kids[0].kids[0].s == "string$Formatter"


def refl_attr_fields(fmt: str) -> bool:
    # does format string fmt have a replacement field that reads an attribute ({0.x})
    i = 0
    while i < len(fmt):
        if fmt[i] == "{" and i + 1 < len(fmt) and fmt[i + 1] == "{":
            i += 2
            continue
        if fmt[i] == "{":
            j = i + 1
            while j < len(fmt) and fmt[j] not in "!:}{":
                if fmt[j] == ".":
                    return True
                j += 1
            i = j
            continue
        i += 1
    return False


# the special methods by which a class customizes pickling, which CPython's copy also follows
# (__reduce_ex__ and __reduce__ through copyreg, __getstate__ and __setstate__ of the state):
# copy_prim copies an object of a class that defines one of them only through its __copy__ or
# __deepcopy__
PICKLING = ["__reduce__", "__reduce_ex__", "__getstate__", "__setstate__", "__getnewargs__", "__getnewargs_ex__"]


def gen_copy_check(self, ci: ClassInfo, what: str) -> None:
    # an object of class ci can be copied slot by slot, as CPython copies an object of a Python
    # class (a new object of its class, then its __dict__'s items): not an exception (whose
    # attributes CPython copies through BaseException.__reduce__), an object of a class of the
    # library (where it stands in for a C type, whose copy is its own: one without __copy__ and
    # __deepcopy__ is not supported) or of a class that customizes pickling
    if ci.exc != "":
        self.err(f"{what} of an exception object is not supported")
    if opaque_class(ci, self.libdir) or lib_file(ci.node.line, self.libdir):
        self.err(f"{what} of a {short(ci.name)} object is not supported: its class is a library's, which defines no __copy__ or __deepcopy__ for it")
    b = ci.base
    while b in self.classes:
        # (nor of a class that derives from such a class with fields, which may stand in for a C
        # type's state, as a StringIO's buffer does, that CPython's copy copies another way)
        bi = self.classes[b]
        if (opaque_class(bi, self.libdir) or lib_file(bi.node.line, self.libdir)) and len([fl for fl in bi.fields if not fl.startswith(" ")]) > 0:
            self.err(f"{what} of a {short(ci.name)} object is not supported: its class derives from {short(b)}, a library's class, which defines no __copy__ or __deepcopy__ for it")
        b = bi.base
    for m in PICKLING + ["__getattr__"]:
        if m in ci.methods:
            # (__getattr__: CPython's copy asks the new object, which no __init__ has run for, for __setstate__, and deepcopy asks the object for __deepcopy__)
            self.err(f"{what} of a {short(ci.name)} object is not supported: its class defines {m}, by which CPython's copy would copy it")


def gen_copy_clone(self, o: Val) -> Val:
    # a new object of o's exact class (o.t) whose slots hold o's: its fields and their "is
    # assigned" flags, as copy.copy() of an object of a Python class gives a new object with o's
    # attributes, the same objects. A number's identity box is o's, which o gets now where it has
    # none yet, as an assignment gives a binding's object to another (dyn_id_store: copying a
    # null box would let the two objects' crossings into Any make two objects of one value)
    ci = self.classes[o.t]
    copy_typed(self, ci)
    self.fl_fields(ci)
    y = self.alloc_fixed(o.t)
    self.nn[y.v] = True
    numbox: dict[int, str] = {}
    for fl in ci.fbox:
        if numeric_identity(ci.ftypes[fl]):
            numbox[ci.fbox[fl]] = fl
    slots = [i for i in range(len(ci.fields))] + sorted(ci.fflag.values()) + sorted(ci.fbox.values())
    for i in slots:
        if i in numbox or (i < len(ci.fields) and self.late_absent(ci, ci.fields[i])):
            continue  # (a field no compiled store assigns yet stays unassigned, as its flag says)
        t = ci.ftypes[ci.fields[i]] if i < len(ci.fields) else "dyn" if i in ci.fbox.values() else "bool"
        v = self.mem_load(Val(self.fgep(o, i), "&" + t))
        self.mem_store(Val(self.fgep(y, i), "&" + t), v)
    for i in sorted(numbox):
        self.copy_share(o, y, numbox[i])
    return y


def copy_typed(self, ci: ClassInfo) -> None:
    # the fields of class ci that no store has typed yet (FIELDVAR) typed before an object's
    # copy reads them by their types, as a read of one is (deferred_field), but those that a
    # method other than __init__ assigns first, which no object has until one is (late_absent)
    for fl in ci.fields:
        if ci.ftypes[fl] == FIELDVAR and not self.late_absent(ci, fl):
            self.deferred_field(ci.name, fl)


def gen_copy_share(self, o: Val, y: Val, fl: str) -> None:
    # y.fl = o.fl, o's value as y's, sharing its identity box (copy_clone): the box o holds for
    # the value, or one made now, which o then holds too; none where o holds no value
    ci = self.classes[o.t]
    t = ci.ftypes[fl]
    end = ""
    if fl in ci.fflag:
        held = self.label()
        end = self.label()
        self.cbr(self.mem_load(Val(self.fgep(o, ci.fflag[fl]), "&bool")).v, held, end)
        self.place(held)
    v = self.mem_load(Val(self.fgep(o, ci.fpos[fl]), "&" + t))
    self.mem_store(Val(self.fgep(y, ci.fpos[fl]), "&" + t), v)
    if fl in ci.fbox and numeric_identity(t):
        self.dyn_id_read(v, self.fgep(o, ci.fbox[fl]))
        self.dyn_id_store(self.fgep(y, ci.fbox[fl]), v, t)
    if end != "":
        self.br(end)
        self.place(end)


def gen_copy_fields(self, y: Val, x: Val, memo: Val) -> None:
    # y's fields, the deep copies of x's attributes, once the memo holds y (y is x's clone,
    # copy_clone), as CPython's _reconstruct copies an object's state. Where no copy of a field
    # may run code that could see or change x (copy_hooks), each field's value is its deep copy,
    # in any order: an unassigned field stays unassigned, and a field of a type whose values are
    # their own deep copies keeps its value. Otherwise CPython's order and reads: an object with
    # a __dict__ gives its state as that dict itself (object.__getstate__), whose items
    # _deepcopy_dict copies in their order (refl_order's, which must be known), each read from x
    # as the copy gets to it, raising RuntimeError where one of those copies gave x another
    # attribute; an object of __slots__ only gives a dict made first, of its assigned slots in
    # copyreg._slotnames's order (the derived class's first), which y holds
    ci = self.classes[y.t]
    copy_typed(self, ci)
    # (not a field no compiled store assigns yet, which no object has: Gen.late_fields)
    fields = [fl for fl in ci.fields if not fl.startswith(" ") and not self.late_absent(ci, fl)]
    hooks = False
    for fl in fields:
        if self.copy_own(ci.ftypes[fl], True) != 1 and self.copy_hooks(ci.ftypes[fl], {}):
            hooks = True
    order = fields
    live = False
    if hooks and ci.slotlimit:
        order = []
        k = y.t
        while k in self.classes:
            kb = self.classes[k].base
            inherited = len(self.classes[kb].slots) if kb in self.classes else 0
            order = order + [fl for fl in self.classes[k].slots[inherited:] if fl in fields and fl not in order]
            k = kb
        order = order + [fl for fl in fields if fl not in order]
    elif hooks:
        order, why = self.refl_order(y.t)
        if why != "":
            self.err(f"copy.deepcopy() of a {short(y.t)} object is not supported: copying its attributes may run a __deepcopy__(), __hash__() or __eq__() method, which CPython runs in its __dict__'s order, and that order is not known as the program compiles, as for vars() (vars() of {short(y.t)}{why})")
        order = order + [fl for fl in fields if fl not in order]
        live = True
    flagged = [fl for fl in order if fl in ci.fflag]
    for fl in order:
        t = ci.ftypes[fl]
        own = self.copy_own(t, True) == 1
        if own and not live:
            continue
        end = ""
        if fl in ci.fflag:
            set_ = self.label()
            end = self.label()
            self.cbr(self.mem_load(Val(self.fgep(y, ci.fflag[fl]), "&bool")).v, set_, end)
            self.place(set_)
        if own:
            self.copy_share(x, y, fl)  # (x's value now, which an earlier copy may have changed)
        else:
            v = self.mem_load(Val(self.fgep(x if live else y, ci.fpos[fl]), "&" + t))
            c = self.call_fn(self.funcs["copy$_deepcopy"], [], [self.vnode(v), self.vnode(memo)])
            self.mem_store(Val(self.fgep(y, ci.fpos[fl]), "&" + t), self.coerce(c, t))
        if end != "":
            self.br(end)
            self.place(end)
        if live and len(flagged) > 0:
            # (_deepcopy_dict's next step over x's __dict__: an attribute added since its start)
            grown = "false"
            for g in flagged:
                a = self.mem_load(Val(self.fgep(x, ci.fflag[g]), "&bool"))
                b = self.mem_load(Val(self.fgep(y, ci.fflag[g]), "&bool"))
                d = self.scalar("xor", [a, b])
                grown = d if grown == "false" else self.scalar("or", [Val(grown, "bool"), Val(d, "bool")])
            self.guard(grown, "RuntimeError: dictionary changed size during iteration")


def gen_copy_hooks(self, t: str, seen: dict[str, bool]) -> bool:
    # may the deep copy of a value of static type t run a method that could see or change the
    # object being copied: a class's __deepcopy__(), or a class's __hash__() or __eq__() by which
    # the copy of a dict's keys or a set's items inserts them (an Any value's object is no copy:
    # copy_prim raises for it)
    u = unopt(t)
    if self.copy_own(u, True) == 1 or u in seen or u == "dyn":
        return False
    seen[u] = True
    hashed: list[str] = []
    if is_dict(u) or is_set(u) or u.startswith("frozenset["):
        # the classes whose __hash__() or __eq__() inserting a key or an item may run: its type's,
        # a union's members', and a tuple's items' (a tuple's hash and == reach theirs)
        todo = [targs(u)[0]]
        while len(todo) > 0:
            h = unopt(todo.pop())
            if is_union(h):
                todo.extend(umembers(h))
            elif is_tuple(h) or is_vtuple(h):
                todo.extend(targs(h))
            else:
                hashed.append(h)
    for h in hashed:
        for c in self.refl_concrete(h) if h in self.classes else []:
            if "__hash__" in self.classes[c].methods or "__eq__" in self.classes[c].methods:
                return True
    if is_dict(u) or is_set(u) or u.startswith("frozenset[") or is_list(u) or is_tuple(u) or is_vtuple(u):
        return any([self.copy_hooks(a, seen) for a in targs(u)])
    if u in self.classes:
        for c in self.refl_concrete(u):
            k = self.classes[c]
            if "__deepcopy__" in k.methods:
                return True
            for fl in k.fields:
                # (not a field that no object has: late_absent, as gen_copy_fields skips it)
                if not fl.startswith(" ") and not self.late_absent(k, fl) and self.copy_hooks(k.ftypes[fl], seen):
                    return True
    return False

def gen_copy_prim(self, name: str, args: list[Node]) -> Val:
    # lib/copy.py's and lib/_pystachy_copy.py's private primitives, by which copy.copy() and
    # copy.deepcopy() copy a value by its static type (each only in the module that calls it):
    #   __pys_copy_is_own(x), __pys_deepcopy_is_own(x): whether x is its own (shallow or deep)
    #     copy, which static() decides as the program compiles but for an Any value (its kind) or
    #     an optional value (whether it is None); a type that the copy does not support is an error
    #   __pys_copy_is_object(x): whether x is an object of a class, or an Any value that the tests
    #     before it left (static() decides it, so that the copy of an object is compiled only for
    #     those)
    #   __pys_copy_object(x): x's __copy__(), or a new object of its class with its slots
    #   __pys_deepcopy_object(x, memo): x's __deepcopy__(memo), or a new object of its class,
    #     which the memo holds before its fields become their deep copies
    #   __pys_deepcopy_tuple(x, memo): a tuple of the deep copies of x's items, or x itself where
    #     none changed, as CPython's _deepcopy_tuple gives it
    #   __pys_copy_addr(x), __pys_copy_ref(x), __pys_copy_unref(ref, like): the memo's key (an
    #     original's address), its reference as the memo keeps it (in a list the collector scans),
    #     and that reference read back as like's type (lib/_pystachy_copy.py); __pys_copy_ref(y, x)
    #     is y's, which must fit x's static type, as a copy that the memo holds for x does: x's
    #     type, or for an object a class derived from x's (the memo's insertion check)
    memo_prims = ["__pys_copy_addr", "__pys_copy_ref", "__pys_copy_unref"]
    mod = "_pystachy_copy" if name in memo_prims else "copy"
    n = 2 if name in ["__pys_deepcopy_object", "__pys_deepcopy_tuple", "__pys_copy_unref"] else 1
    if name == "__pys_copy_ref" and len(args) == 2:
        n = 2
    if self.curfn.mod != mod or not lib_source(self.curfn.node.line, self.libdir, mod + ".py") or len(args) != n or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
        self.err(f"name '{name}' is not defined")
    x = self.expr(args[0], "")
    t = unopt(x.t)
    if name == "__pys_copy_addr" or name == "__pys_copy_ref" or name == "__pys_copy_unref":
        if t == "dyn" and name != "__pys_copy_unref":
            like = self.expr(args[1], "") if n == 2 else x
            if like.t != "dyn":
                self.err(f"internal error: the memo's copy of a {typestr(like.t)} would be Any")
            raw = self.rt("pys_dyn_copy_ref", "ptr", [f"ptr {x.v}", f"ptr {like.v}"])
            return Val(self.scalar_cast('ptrtoint', Val(raw, '%ptr'), 'int'), "int") if name == "__pys_copy_addr" else Val(raw, "str")
        if not (t in self.classes or is_list(t) or is_dict(t) or is_set(t) or is_tuple(t) or is_vtuple(t) or t == "frozenset" or t.startswith("frozenset[") or t == "str"):
            self.err(f"internal error: {name} of a {typestr(x.t)}")
        if name == "__pys_copy_addr":
            return Val(self.scalar_cast('ptrtoint', Val(x.v, '%ptr'), 'int'), "int")
        if name == "__pys_copy_ref":
            if n == 2:
                o = unopt(self.expr(args[1], "").t)
                if t != o and not (t in self.classes and o in self.classes and self.derives(t, o)):
                    self.err(f"internal error: the memo's copy of a {typestr(o)} would be a {typestr(t)}")
            # (the reference, read as the str that the memo's list keeps: an opaque cast)
            return x if x.t == "str" else self.cast(x, "str", "opaque")
        like = self.expr(args[1], "")
        if like.t == "dyn":
            return Val(self.rt("pys_dyn_copy_restore", "ptr", [f"ptr {x.v}", f"ptr {like.v}"]), "dyn")
        # (the str that the memo's list kept, read back as the type of the original: an opaque cast)
        return x if unopt(like.t) == x.t else self.cast(x, unopt(like.t), "opaque")
    if name == "__pys_deepcopy_list":
        if t == "dyn":
            return Val(self.rt("pys_dyn_copy_list", "ptr", [f"ptr {x.v}"]), "dyn")
        return self.bmethod(x, "copy", [])
    if name == "__pys_copy_is_own" or name == "__pys_deepcopy_is_own":
        deep = name == "__pys_deepcopy_is_own"
        if self.bkind(t) != "":
            # (its slots begin with the container's header, whose copy would share the items: builtin_bases.py)
            self.err(f"{'copy.deepcopy()' if deep else 'copy.copy()'} of an object of {short(t)}, a class that derives from {self.bkind(t)}, is not supported yet")
        own = self.copy_own(x.t, deep)
        if own == 2:
            what = "copy.deepcopy()" if deep else "copy.copy()"
            if t.startswith("fn[m:"):
                self.err(f"{what} of a bound method is not supported: CPython binds its copy to a copy of its object")
            if is_callable(t):
                self.err(f"{what} of a value of type {typestr(x.t)} is not supported: it may hold a bound method, which CPython's deep copy binds to a copy of its object")
            self.err(f"{what} of a value of type {typestr(x.t)} is not supported")
        if own == 1:
            return Val("true", "bool")
        if x.t == "dyn":
            k = self.rt("pys_dyn_copy_is_own", "i64", [f"ptr {x.v}", f"i64 {1 if deep else 0}"])
            return self.num_cmp("!=", Val(k, "int"), Val("0", "int"))
        return self.ptr_cmp("==", x, Val("null", "None"))  # (None, where x is optional)
    if name == "__pys_copy_is_object":
        return Val("true" if x.t == "dyn" or t in self.classes else "false", "bool")
    what = "copy.copy()" if name == "__pys_copy_object" else "copy.deepcopy()"
    if name == "__pys_deepcopy_tuple" and t in self.classes:
        name = "__pys_deepcopy_object"  # (a NamedTuple's object, which CPython copies as an object)
    if name == "__pys_deepcopy_tuple":
        memo = self.expr(args[1], "")
        if is_vtuple(t):
            if self.copy_own(targs(t)[0], True) == 1:
                return x  # (each item is its own copy: the tuple is too)
            return self.call_fn(self.funcs["copy$_deepcopy_items"], [], [self.vnode(x), self.vnode(memo)])
        if not is_tuple(t):
            self.err(f"internal error: {name} of a {typestr(x.t)}")
        items = [self.tget(x, j) for j in range(len(targs(t)))]
        if all([self.copy_own(it.t, True) == 1 for it in items]):
            return x
        copies: list[Val] = []
        for it in items:
            copies.append(self.coerce(self.call_fn(self.funcs["copy$_deepcopy"], [], [self.vnode(it), self.vnode(memo)]), it.t))
        # the memo's copy, where an item's copy made one (CPython checks it after the items, as
        # the tuple may hold mutable objects that hold it); else x where every copy is its item
        hit = self.call_fn(self.funcs["_pystachy_copy$_memo_get"], [], [self.vnode(memo), self.vnode(x)])
        found = self.label()
        rest = self.label()
        end = self.label()
        start_vals: list[Val] = []
        blocks: list[str] = []
        self.cbr(self.ptr_cmp("!=", hit, Val("null", "None")).v, found, rest)
        self.place(found)
        start_vals.append(Val(hit.v, t))
        blocks.append(self.cur)
        self.br(end)
        self.place(rest)
        same = "true"
        for j in range(len(items)):
            if self.copy_own(items[j].t, True) != 1:
                eq = self.ptr_cmp("==", copies[j], items[j]).v
                same = self.scalar("and", [Val(same, "bool"), Val(eq, "bool")]) if same != "true" else eq
        keep = self.label()
        made = self.label()
        self.cbr(same, keep, made)
        self.place(keep)
        start_vals.append(x)
        blocks.append(self.cur)
        self.br(end)
        self.place(made)
        y = self.tuple_(copies)
        self.call_fn(self.funcs["_pystachy_copy$_memo_put"], [], [self.vnode(memo), self.vnode(x), self.vnode(y)])
        start_vals.append(Val(y.v, t))
        blocks.append(self.cur)
        self.br(end)
        return self.refl_phi(start_vals, blocks, end, what)
    if x.t == "dyn":
        # (an Any value that holds an object, an iterator or, for a deep copy, a function: copying
        # it is not supported, as no static type selects its class's copy or shows a bound
        # method, whose deep copy CPython binds to a copy of its object)
        self.guard("true", f"TypeError: {what} of an object, iterator or function in an Any value is not supported" if name == "__pys_deepcopy_object" else f"TypeError: {what} of an object or iterator in an Any value is not supported")
        return x
    if t not in self.classes:
        self.err(f"internal error: {name} of a {typestr(x.t)}")
    memo = self.expr(args[1], "") if n == 2 else Val("", "")
    vals: list[Val] = []
    blocks2: list[str] = []
    end2 = self.label()
    if name == "__pys_deepcopy_object":
        # (the memo's copy, where this deep copy has copied x already)
        hit = self.call_fn(self.funcs["_pystachy_copy$_memo_get"], [], [self.vnode(memo), self.vnode(Val(x.v, t))])
        found = self.label()
        rest = self.label()
        self.cbr(self.ptr_cmp("!=", hit, Val("null", "None")).v, found, rest)
        self.place(found)
        vals.append(Val(hit.v, t))
        blocks2.append(self.cur)
        self.br(end2)
        self.place(rest)
    for lf in self.refl_split(Val(x.v, t), True):
        self.place(lf.label)
        ci = self.classes[lf.c]
        ov = Val(x.v, lf.c)
        if name == "__pys_copy_object" and "__copy__" in ci.methods:
            r = self.protocol(ov, "__copy__", [])
        elif name == "__pys_deepcopy_object" and "__deepcopy__" in ci.methods:
            r = self.coerce(self.protocol(ov, "__deepcopy__", [memo]), t)
            # (the memo holds the copy where it is not x itself, as CPython's deepcopy() holds it,
            # as one of x's static type here: __deepcopy__() may return an object of x's class's
            # base, which another view of x, of a class derived from that base, compiles as an
            # error)
            put = self.label()
            done = self.label()
            self.cbr(self.ptr_cmp("!=", r, ov).v, put, done)
            self.place(put)
            self.call_fn(self.funcs["_pystachy_copy$_memo_put"], [], [self.vnode(memo), self.vnode(Val(x.v, t)), self.vnode(r)])
            self.br(done)
            self.place(done)
        else:
            self.copy_check(ci, what)
            r = self.copy_clone(ov)
            if name == "__pys_deepcopy_object":
                self.call_fn(self.funcs["_pystachy_copy$_memo_put"], [], [self.vnode(memo), self.vnode(ov), self.vnode(r)])
                self.copy_fields(r, ov, memo)
        vals.append(self.coerce(r, t))
        blocks2.append(self.cur)
        self.br(end2)
    return self.refl_phi(vals, blocks2, end2, what)


def gen_copy_private(self, name: str) -> None:
    # lib/_pystachy_copy.py's _memo_get() and _memo_put() read a memo's references back as the
    # type of the original at hand, which is sound only as lib/copy.py uses them (see that
    # module): another module's code may not call them or take them as values, by any name
    # (from _pystachy_copy import _memo_put, copy._memo_put); the compiler's own copies call them
    # directly (copy_prim)
    if name != "_pystachy_copy$_memo_get" and name != "_pystachy_copy$_memo_put":
        return
    if self.libdir == "" or not lib_source(self.funcs[name].node.line, self.libdir, "_pystachy_copy.py"):
        return  # (a program's own module of that name)
    if (self.curfn.mod == "copy" or self.curfn.mod == "_pystachy_copy") and lib_source(self.curfn.node.line, self.libdir, self.curfn.mod + ".py"):
        return
    self.err(f"{short(name)}() is lib/copy.py's own: it reads a deep copy's memo back as the original's type, which only copy.deepcopy() keeps sound (CPython has no such function)")


def gen_copy_own(self, t: str, deep: bool) -> int:
    # 1 where a value of static type t is its own copy (deep: its deep copy), as CPython's
    # _copy_immutable and _deepcopy_atomic give a number, a str, bytes, None, a range and a
    # function, and _deepcopy_tuple a tuple of such values (copy.copy() any tuple, a frozenset or
    # a function); 0 where lib/copy.py copies it (a list, a dict, a set, a frozenset, a tuple, an
    # object of a class), or tests its kind at run time (an Any value), None aside; 2 where the
    # copy does not support it: another type of the library's, a union of classes, and for a deep
    # copy a bound method or a Callable, which may hold one
    u = unopt(t)
    if u in ["int", "float", "bool", "str", "bytes", "None", RANGEC, COMPLEXC, BIG] or t == BIGOPT or self.scalar_union(u):
        return 1
    if is_fn(u) or is_callable(u):
        return 2 if deep and (is_callable(u) or u.startswith("fn[m:")) else 1
    if is_tuple(u) or is_vtuple(u):
        return 1 if not deep or all([self.copy_own(a, True) == 1 for a in targs(u)]) else 0
    if u == "frozenset" or u.startswith("frozenset["):
        return 0 if deep else 1
    return 0 if is_list(u) or is_dict(u) or is_set(u) or u in self.classes or u == "dyn" else 2


def gen_enum_view(self, c: str, line: int) -> Node:
    # enum class c as a value: the EnumType object its module binds after the class statement
    # (Loader's enum_classes), _pys_enum_C, a name node of it
    if c not in self.classes or self.classes[c].node.line not in ENUMCLASSES:
        self.err(f"internal error: {short(c)} is no enum class")
    g = c[: c.rfind("$") + 1] + "_pys_enum_" + c[c.rfind("$") + 1 :]  # (the class's own name, not its display name: RENAMED)
    if g not in self.gtypes and g not in self.mvars:
        self.err(f"enum class {short(c)} without members cannot be used as a value (classes are not values: an enum class with members is its EnumType object)")
    return mk("name", g, line, [])


def gen_enum_viewed(self, t: str) -> bool:
    # is t an enum class whose objects are its members, the class as a value its EnumType object
    # (enum_view): one with members, which no class derives from, and its module binds that object
    if t not in self.classes or self.classes[t].node.line not in ENUMCLASSES or t in self.tmpl:
        return False
    g = t[: t.rfind("$") + 1] + "_pys_enum_" + t[t.rfind("$") + 1 :]
    return (g in self.gtypes or g in self.mvars) and all(c.name == t or not self.derives(c.name, t) for c in self.classes.values())


def gen_enum_typed(self, t: str) -> bool:
    # is every class that an object of static type t may be an enum class (None aside)
    cs = self.refl_concrete(t)
    return len(cs) > 0 and all(c in self.classes and self.classes[c].node.line in ENUMCLASSES and c not in self.tmpl for c in cs)


def gen_enum_view_class(self, t: str) -> str:
    # the enum class whose EnumType object (a _FlagType's, for a flag class) a value of type t is,
    # as a variable, a field or a class attribute holds it, or "": the class its members' list has
    if t not in self.classes:
        return ""
    ci = self.classes[t]
    o = ci.origin if ci.origin != "" else t
    if o != "enum$EnumType" and o != "enum$_FlagType":
        return ""
    lt = ci.ftypes.get("_member_list_", "")
    c = elem(lt) if is_list(lt) else ""
    return c if c in self.classes and self.classes[c].node.line in ENUMCLASSES else ""


def gen_enum_member(self, n: Node, want: str) -> Val:
    # an enum member (Loader's enum_classes), as its class attribute's default: a new object of its
    # class, whose _name_ is the member's name and _value_ its value
    c = unopt(want)
    if c not in self.classes or self.classes[c].node.line not in ENUMCLASSES:
        self.err("internal error: an enum member outside its class")
    ci = self.classes[c]
    v = self.coerce(self.expr(n.kids[0], ci.ftypes["_value_"]), ci.ftypes["_value_"])
    o = self.new_obj(c)
    self.setfield(o, self.field(o, "_name_"), "_name_", Val(self.sconst(n.s), "str"))
    self.setfield(o, self.field(o, "_value_"), "_value_", v)
    if self.enum_intlike(c):
        self.mem_store(Val(self.fgep(o, ci.fpos[" enum int"]), "&int"), self.coerce(v, "int"))
    elif self.derives(c, "enum$StrEnum"):
        self.mem_store(Val(self.fgep(o, ci.fpos[" enum str"]), "&str"), self.coerce(v, "str"))
    if len(n.kids) > 1:
        gen_enum_init(self, o, n.kids[2] if len(n.kids) > 2 else n.kids[0], n.kids[3:])
    return o


def gen_enum_init(self, o: Val, v: Node, count: list[Node]) -> None:
    # the __init__ of member o's enum class, called as EnumType calls it once the member has its
    # _name_ and _value_: with the items of its value v where that is a tuple, else with v. One
    # that the Loader made of the class's __new__ (enum_new_init) takes the value as written,
    # which the _value_ may differ from, after the number of names before it (count) where its
    # body asks for that. It is a call of the method, whose result is dropped: no constructor
    # checks that it is None
    f = self.classes[o.t].methods["__init__"]
    items = count + (v.kids if v.kind == "tuple" else [v])
    args = [x for x in items]
    if f.node.line // LINES == v.line // LINES and f.node.line > v.line:
        # EnumType calls __init__ once the class body has run. Here the member is initialized
        # where the body binds it, before the def statement below it has evaluated its
        # defaults: a parameter that the value's items leave out is given its default value,
        # a literal, with the call (not one of a base class in another module, whose def ran)
        for j in range(len(items) + 1, len(f.params)):
            d = f.defaults[j]
            if j == f.vararg or j == f.kwarg or d.kind == "noann":
                continue
            if not is_const(d):
                self.err(f"enum class {short(o.t)}'s __init__(): the default value of parameter '{f.params[j]}' is not supported where the members precede the def statement, which evaluates it after they are initialized here: use a literal, or define __init__ first")
            args.append(clone_node(d) if j < f.npos else mk("kw", f.params[j], v.line, [clone_node(d)]))
    self.call_fn(f, [o], args, direct=True)


def gen_enum_alias(self, n: Node, want: str) -> Val:
    # an enum member's alias (Loader's enum_classes), as its class attribute's default: the member
    # n.s, whose class attribute the class statement has bound before (body order), read from its
    # global, as the class's own name is not bound until the statement ends. Where the class has
    # an __init__ (n's kids: the alias's value and name), CPython first makes and initializes a
    # member of the alias's own name, which it drops for the member of that value
    ci = self.classes[unopt(want)]
    if len(n.kids) > 1:
        v = self.coerce(self.expr(n.kids[0], ci.ftypes["_value_"]), ci.ftypes["_value_"])
        o = self.new_obj(ci.name)
        self.setfield(o, self.field(o, "_name_"), "_name_", Val(self.sconst(n.kids[1].s), "str"))
        self.setfield(o, self.field(o, "_value_"), "_value_", v)
        gen_enum_init(self, o, n.kids[2] if len(n.kids) > 2 else n.kids[0], n.kids[3:])
    self.class_default(ci, n.s)
    t = ci.ftypes[n.s]
    return Val(self.mload(t, ci.fglob[n.s]), t)


def gen_enum_is_static(self, t: str, ms: str) -> int:
    # lib/enum.py's __pys_enum_is(value, members) for value of static type t and members, a list of
    # an enum class's members, of type ms: 1 where value is an object of the class (a member), 0
    # where it cannot be one, -1 where its value decides: an optional or Any value, an object of a
    # class the enum class derives from (Enum, or a base enum class), which may be a member, and a
    # union with such a member type (enum_own)
    c = targs(ms)[0] if is_list(ms) else ""
    if c not in self.classes:
        return 0
    if t == "dyn":
        return -1
    u = unopt(t)
    if u in self.classes and self.derives(u, c):
        return 1 if u == t else -1
    for m in umembers(u) if is_union(u) else [u]:
        if m in self.classes and (self.derives(m, c) or (self.derives(c, m) and self.classes[m].tag > 0)):
            return -1
    return 0


def gen_enum_class_test(self, v: Val, c: str) -> str:
    # i1: v, an object of a tagged class type or None, is an object of class c or of one deriving
    # from it, by its tag (as obj_isinst tests a class)
    end = self.label()
    nonnull = self.label()
    start = self.cur
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, end, nonnull)
    self.place(nonnull)
    tag = self.mload('int', v.v)
    r = "false"
    for k in self.classes.values():
        if k.tag > 0 and self.derives(k.name, unopt(v.t)) and self.derives(k.name, c):
            hit = self.num_cmp('==', Val(tag, "int"), Val(str(k.tag), "int")).v
            r = hit if r == "false" else self.scalar('or', [Val(r, 'bool'), Val(hit, 'bool')])
    done = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", "bool", "")
    self.incoming(ph, "false", start)
    self.incoming(ph, r, done)
    return self.phi(ph)


def gen_enum_own(self, v: Val, c: str) -> Val:
    # value v as a member of enum class c, or None where it is not one, for a v that enum_is_static
    # says may be one (-1): an Any value by its box's class; an optional member; an object of a
    # class c derives from by its tag; a union's value by its member type, then that tag
    oc = self.optional(c)
    if v.t == "dyn":
        hit = self.label()
        end = self.label()
        start = self.cur
        self.cbr(self.dyn_test(v, [c]), hit, end)
        self.place(hit)
        x = self.dyn_unbox(v, c)
        after = self.cur
        self.br(end)
        self.place(end)
        ph = Ins("phi", oc, "")
        self.incoming(ph, "null", start)
        self.incoming(ph, x.v, after)
        return Val(self.phi(ph), oc)
    u = unopt(v.t)
    if not is_union(u):
        if self.derives(u, c):
            return Val(v.v, oc)  # (an optional member: None stays None)
        return Val(self.select(self.enum_class_test(v, c), Val(v.v, oc), Val("null", oc)), oc)
    may_none = (is_opt(v.t) or self.optional(u) == u) and v.v not in self.nn
    end = self.label()
    ph = Ins("phi", oc, "")
    for m in umembers(u):
        if m not in self.classes or not (self.derives(m, c) or (self.derives(c, m) and self.classes[m].tag > 0)):
            continue
        hit = self.label()
        nxt = self.label()
        self.cbr(self.utest(v, [m], may_none), hit, nxt)
        self.place(hit)
        x = self.uget(Val(v.v, u), m)
        own = x.v if self.derives(m, c) else self.select(self.enum_class_test(x, c), Val(x.v, oc), Val("null", oc))
        self.incoming(ph, own, self.cur)
        self.br(end)
        self.place(nxt)
    self.incoming(ph, "null", self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), oc)


def gen_enum_is(self, args: list[Node]) -> Val:
    # lib/enum.py's __pys_enum_is(value, members): is value a member of the enum class whose
    # members list members holds (static() decides it by their types, but for an optional value,
    # which is one where it is not None, and an Any value, by its box's class)
    if self.curfn.mod != "enum" or not lib_source(self.curfn.node.line, self.libdir, "enum.py") or len(args) != 2 or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
        self.err("name '__pys_enum_is' is not defined")
    v = self.expr(args[0], "")
    ms = self.expr(args[1], "")
    r = self.enum_is_static(v.t, ms.t)
    if r >= 0:
        return Val("true" if r == 1 else "false", "bool")
    if v.t == "dyn":
        return Val(self.dyn_test(v, [targs(ms.t)[0]]), "bool")
    if self.derives(unopt(v.t), targs(ms.t)[0]):
        return self.ptr_cmp("!=", v, Val("null", "None"))
    return self.ptr_cmp("!=", self.enum_own(v, targs(ms.t)[0]), Val("null", "None"))


def gen_enum_own_call(self, args: list[Node]) -> Val:
    # lib/enum.py's __pys_enum_own(value, members): value itself as a member of the enum class whose
    # members list members holds, where it is one, else None (what CPython's lookup by value returns
    # first, with the class's type: value may be of a base class's type, as Enum, or Any)
    if self.curfn.mod != "enum" or not lib_source(self.curfn.node.line, self.libdir, "enum.py") or len(args) != 2 or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
        self.err("name '__pys_enum_own' is not defined")
    v = self.expr(args[0], "")
    ms = self.expr(args[1], "")
    c = targs(ms.t)[0] if is_list(ms.t) else ""
    r = self.enum_is_static(v.t, ms.t)
    if r == 0:
        return Val("null", "None")
    if r == 1:
        return Val(v.v, c)
    return self.enum_own(v, c)


def gen_enum_missing(self, args: list[Node]) -> Val:
    # lib/enum.py's __pys_enum_missing(members, value): where the enum class whose members list
    # members holds defines _missing_() (a class method), its _missing_(value), else None. CPython
    # raises TypeError for a result other than a member and None: a _missing_() of another result
    # type is a compile-time error here
    if self.curfn.mod != "enum" or not lib_source(self.curfn.node.line, self.libdir, "enum.py") or len(args) != 2 or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
        self.err("name '__pys_enum_missing' is not defined")
    ms = self.expr(args[0], "")
    c = targs(ms.t)[0] if is_list(ms.t) else ""
    if c not in self.classes or "_missing_" not in self.classes[c].methods:
        return Val("null", "None")
    f = self.classes[c].methods["_missing_"]
    r = self.call_fn(f, [], [args[1]])
    u = unopt(r.t)
    if u != "None" and not (u in self.classes and (u == c or self.derives(u, c))):
        self.err(f"enum class {short(c)}'s _missing_() returns a {typestr(r.t)}: CPython's lookup raises TypeError for a result other than a member of the class or None, which Pystachy does not support")
    return self.coerce(r, self.optional(c))


def gen_enum_new(self, args: list[Node]) -> Val:
    # lib/enum.py's __pys_enum_new(members, name, value): a new pseudo-member of the flag class whose
    # members list members holds, with that _name_ ("" for none) and _value_, as Flag._missing_
    # makes one (enum_member makes the members the class body defines)
    if self.curfn.mod != "enum" or not lib_source(self.curfn.node.line, self.libdir, "enum.py") or len(args) != 3 or any([a.kind in ["kw", "starred", "dstar"] for a in args]):
        self.err("name '__pys_enum_new' is not defined")
    ms = self.expr(args[0], "")
    c = targs(ms.t)[0] if is_list(ms.t) else ""
    if c not in self.classes or self.classes[c].node.line not in ENUMCLASSES:
        self.err("internal error: __pys_enum_new of no enum class's members")
    nm = self.coerce(self.expr(args[1], "str"), "str")
    vt = "str" if self.derives(c, "enum$StrEnum") else "int"
    v = self.coerce(self.expr(args[2], vt), vt)
    o = self.new_obj(c)
    self.setfield(o, self.field(o, "_name_"), "_name_", nm)
    self.setfield(o, self.field(o, "_value_"), "_value_", v)
    if self.enum_intlike(c):
        self.mem_store(Val(self.fgep(o, self.classes[c].fpos[" enum int"]), "&int"), v)
    elif self.derives(c, "enum$StrEnum"):
        self.mem_store(Val(self.fgep(o, self.classes[c].fpos[" enum str"]), "&str"), v)
    return o
