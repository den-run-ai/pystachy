"""Dynamic values: typing.Any as a runtime-typed box, in the modules that opt in.

A module whose first lines, before any code, hold the comment "# pystachy: dynamic-any" compiles
its Any annotations as the type dyn (docs/dynamic-any.md), elsewhere concrete inference's. A dyn
value is a pointer to an immutable box {DynType *, payload} (runtime.c's dynamic values): the
DynType tells its Python type and the payload's layout, and the payload is a number's bits or a
reference's own pointer. Values are boxed where they flow into dyn storage (a variable, field,
parameter, return value or item of that type) and keep their concrete types and layouts
everywhere else. Containers of boxes and native list[int] have distinct layout descriptors:
the latter retains its numeric backing and identity companion, with checked dynamic stores.
A display that flows into dyn storage is made of boxes from the start. A Python list type
test alone never proves which layout an alias uses.
Narrowing (isinstance) reads the payload back; a concrete annotation that takes a dyn value checks
its type where it unboxes it. Operations on dyn values call runtime.c's generic helpers, or, for
the program's classes, functions the compiler writes once every class that is boxed is known
(dyn_dispatchers): each tests the box's DynType for those classes and calls the class's own code.
"""
from __future__ import annotations
from src.pystachy_compiler.analysis import ID_SEQ, bind_count, bound_in, comp_vars, deleted, globals_in, id_block, id_num, lazy_block, lazy_sites, local_names, name_bits, nonlocal_decls, targets, walrus_names
from src.pystachy_compiler.bigints import held
from src.pystachy_compiler.builtin_bases import bfamily_unboxed, bstorage_join
from src.pystachy_compiler.class_values import boxed_class_record
from src.pystachy_compiler.diagnostics import LINES, ClassBoxes, NeedHierarchy, Rejoin, dynamic_file, dynamic_program, int_lists, int_program, json_forced, json_typed, static_file
from src.pystachy_compiler.frames import DMemo, Reduce, Tried
from src.pystachy_compiler.generators import stop_kept
from src.pystachy_compiler.ir import Data, Ins, Val, tmpname
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.names import ENUMCLASSES, MULTIRUN, own_name, retoken, short
from src.pystachy_compiler.patterns import nt_unpack_misfits
from src.pystachy_compiler.reflection import RF_DATACLASS, comparison_dict_guard, enum_type_of, refl_record_key, hook_of, refl_dir_list, refl_dir_ok, refl_field_name, refl_vars_into
from src.pystachy_compiler.specs import BIG, BIGLL, BYTEARRAYC, CABCS, COMPLEXC, EMPTYFS, FIELDVAR, FSETMETHODS, GENCLEAN, GENCLOSEC, GENCMD, GENNAME, GENNEW, GENSTATE, GLUE, HASATTR, ITERS, JSONANY, LATE, LIBS, LINKDL, METHODS, NONEVAR, PERCENT, RANGEC, RANGES, RTDATA, SETMETHODS
from src.pystachy_compiler.syntax import WRITES, Node, has_kind, made_var, mentions, mk, put_memo, undo_writes_to
from src.pystachy_compiler.unions import LOGKEY
from src.pystachy_compiler.utils import ListLayout, builtin_key, hpush, closure_default_slots, disjoint_sets, elem, fbits, float_slot, gelem, gsend, holds_dyn, identity_abi, identity_default, int_fits, int_lit, is_aset, is_callable, is_clsval, is_const, is_dict, is_fn, is_fset, is_gen, is_kw, is_list, is_opt, is_set, is_tuple, is_union, is_vtuple, kw_names, lib_file, lib_source, numeric_identity, opaque_class, selem, takes_self, targs, tname, typestr, umembers, unopt

DYN = "dyn"
# what isinstance(x, int) narrows a dyn local to: still the box (a bool passes the test too),
# which arithmetic reads as an int (dyn_proven_int); everything else reads it as dyn
DYNINT = "dyn[int]"
DYNTESTED = "dyn[tested]"  # (an object local that an isinstance() test narrowed, in a program that opts in nowhere)
# Two entries of dyn_isinst_types' lists that name no static type. NTBOX: the objects of the
# program's NamedTuple classes, which isinstance(x, tuple) accepts beside a tuple's box. NOTYPE,
# always last: a tuple's item that is None, which is no type; CPython raises its TypeError when it
# reaches that item, so the test passes for the types before it and raises otherwise (#1581)
NTBOX = "%namedtuple"
NOTYPE = "%notatype"
# runtime.c's DynType kinds (DK_*) and the flags of a class's (DF_*)
DK_STR = 4
DK_LIST = 5
DK_TUPLE = 7
DK_OBJ = 8
DK_FUNC = 9
DK_GEN = 11
DK_TYPE = 12
DF_EQ = 1
DF_CMP = 2
DF_HASH = 4
DF_BOXID = 8
DF_NE = 16
DF_X = 32
DF_ITER = 64
DF_ROLE = 256
# facts of a class that compiled code reads from its objects' DynType, as data written once when the
# DynType is made (gen_dyn_class_type), where a dispatcher would test every class boxed and be
# compiled again whenever another one is (docs/dynamic-any.md#runtime-dispatch)
DF_DATACLASS = 512
DF_NAMEDTUPLE = 1024
# the comparisons the program's @o.x.<class> runs with any value, by their op codes (+ 1: dyn_xhelper)
XCMP: list[str] = ["__eq__", "__ne__", "__lt__", "__le__", "__gt__", "__ge__"]
# each comparison method's reflected one, which CPython asks of the other operand
XREFLECT: dict[str, str] = {"__eq__": "__eq__", "__ne__": "__ne__", "__lt__": "__gt__", "__le__": "__ge__", "__gt__": "__lt__", "__ge__": "__le__"}
XOPS: list[str] = ["==", "!=", "<", "<=", ">", ">="]
# the operator codes of pys_dyn_binop and pys_dyn_unary (divmod() runs as a binary operator does:
# a's __divmod__, else b's __rdivmod__, else the numbers' own)
BINOPS: dict[str, int] = {"+": 0, "-": 1, "*": 2, "/": 3, "//": 4, "%": 5, "**": 6, "<<": 7, ">>": 8, "&": 9, "|": 10, "^": 11, "divmod": 12}
UNOPS: dict[str, int] = {"-": 0, "+": 1, "~": 2}
CMPOPS: dict[str, int] = {"<": 0, "<=": 1, ">": 2, ">=": 3}
BINDUNDERS: dict[str, str] = {"+": "__add__", "-": "__sub__", "*": "__mul__", "/": "__truediv__", "//": "__floordiv__", "%": "__mod__",
                              "**": "__pow__", "<<": "__lshift__", ">>": "__rshift__", "&": "__and__", "|": "__or__", "^": "__xor__",
                              "divmod": "__divmod__"}
# the builtin types' DynTypes (RTDATA), by the static type of the payload
BUILTIN: dict[str, str] = {"None": "pys_dyntype_none", "bool": "pys_dyntype_bool", "int": "pys_dyntype_int", "float": "pys_dyntype_float",
                           "str": "pys_dyntype_str", "dict[dyn,dyn]": "pys_dyntype_dict",
                           "vtuple[dyn]": "pys_dyntype_tuple", "set[dyn]": "pys_dyntype_set", "frozenset[dyn]": "pys_dyntype_frozenset"}


def dyn_builtin_type(t: str) -> str:
    return ListLayout(t, int_lists()).dynamic_type if is_list(t) else BUILTIN.get(t, "")


def gen_dyn_policy(self, line: int) -> bool:
    # does the module of source line line compile Any as dyn
    return dynamic_file(line // LINES)


def gen_dyn_pairs(self) -> bool:
    # do == and != of two containers with no common layout compare their items in their own
    # layouts (container_pair_eq), as the code of a module that opts in to dynamic Any compares
    # them: a dispatcher's code too, which is no module's, at every depth of the containers
    # (dyn_xsame compares the outer ones), whichever line first asked for the dispatcher
    return self.dyn_policy(self.line) or self.curfn.ll.startswith("@dyn.")


OBJECTOPS = "str(), repr(), format(), ==, !=, hash(), truth, isinstance(), type(), callable(), hasattr() and 'is'"


def gen_dyn_object_only(self, what: str, vals: list[Val]) -> None:
    # In a program where no module opts in to dynamic Any, the only Any values are those of object
    # storage (declarations.py's ann: a variable, field, result or item annotated object). Their
    # operations are object's, those a type checker allows on object (OBJECTOPS), so that object
    # stays a static type there and dispatch on what a value holds stays behind the opt-in
    # (docs/dynamic-any.md#admission-and-containment): what, any other, is an error that asks to
    # narrow the value first: an operand of vals that an isinstance() test narrowed (dyn_narrowed)
    # may do what its types do. The compiler's own dispatchers (@dyn.), comparison and hash
    # helpers (@o.: dyn_xhelper) and generated methods are no module's code
    if dynamic_program() or self.curfn.synthetic or self.curfn.ll.startswith("@dyn.") or self.curfn.ll.startswith("@o."):
        return
    if len([v for v in vals if v.t == DYN and v.v not in self.dyntested and v.v not in self.dynints]) == 0:
        return
    self.err(f"{what} of a value annotated object is not supported where no module opts in to dynamic Any: narrow a local that holds it with isinstance() first (an object value supports {OBJECTOPS})")


def gen_dyn_object_identity(self, a: Val, b: Val, what: str = "'is'") -> None:
    # a is b where a or b is dyn, in a program that tracks no identity of boxes (fn_identity): the
    # box of an int, a float, a tuple (made one of boxes) or a bound method is made where the value
    # becomes dyn, and is its identity (dyn_identity), so there two boxes of one value are not one
    # box. So 'is' is supported where one operand cannot be such a value (True, False, None, an
    # object of a class, a str, a list...); id() not at all
    if dynamic_program() or self.curfn.synthetic or self.curfn.ll.startswith("@dyn.") or self.curfn.ll.startswith("@o."):
        return
    if not dyn_untracked(a, b, what):
        return
    other = b if a.t == DYN else a
    self.err(f"{what} of a value annotated object{'' if what == 'id()' else ' and ' + (typestr(other.t) if other.t != DYN else 'another such value')} is not supported where no module opts in to dynamic Any: the identity of a number, a tuple or a bound method is not tracked there (docs/dynamic-any.md#identity-scope); compare with == or narrow a local that holds it with isinstance() first")


def dyn_untracked(a: Val, b: Val, what: str) -> bool:
    # may a is b (what "'is'"), or id(a) (what "id()"), show an identity that boxes do not track
    # where no module opts in (dyn_object_identity): both operands, or a, may be a fresh box
    fresh = [v for v in ([a] if what == "id()" else [a, b]) if (v.t == DYN and v.v not in ["@pys_dyn_true_box", "@pys_dyn_false_box", "@pys_dyn_none_box"]) or len([m for m in (umembers(unopt(v.t)) if is_union(unopt(v.t)) else [unopt(v.t)]) if m == "int" or m == "float" or m == BIG or is_tuple(m) or is_vtuple(m) or m.startswith("fn[m:") or m.startswith("fn[d:") or m.startswith("fn[k:")]) > 0]
    return len(fresh) >= (1 if what == "id()" else 2)


def gen_dyn_search_same(self, item: Val, x: Val) -> Val:
    # item is x as a search tests it before == (titem_eq: x in t, t.index(x), t.count(x), and the
    # items that == compares pair by pair), where item or x is dyn: 'is' as dyn_cmp2 tests it, but
    # without dyn_object_identity's rejection, which is about what 'is' would show the program. Where
    # no module opts in, two boxes of one number, tuple or bound method are then two objects, so the
    # search goes on to ==, which finds an equal one all the same: only a NaN, which equals nothing,
    # is not found (compatibility.md's NaN identity). Every other test is 'is' as it was
    if dynamic_program() or not dyn_untracked(item, x, "'is'"):
        return self.cmp2("is", item, x)
    return dyn_same(self, "is", item, x)


STATICMOD = "this module is marked '# pystachy: static', which holds no Any value"


def gen_static_value(self, v: Val) -> Val:
    # v, an expression's value, where the module being compiled is static (STATICFILES): an Any
    # value, or a container or Callable of them, is an error there, at the line that makes it.
    # Speculative typing (dry) reports nothing, and the compiler's own dispatchers, which other
    # modules' operations ask for, are no module's code
    if self.drying == 0 and not self.curfn.synthetic and static_file(self.line // LINES) and holds_dyn(v.t):
        self.err(f"{STATICMOD}: this expression is one ({typestr(v.t)}). Give it a concrete type, or narrow it with isinstance() in a module without the marker")
    return v


def gen_fn_identity(self, f: FnInfo) -> bool:
    # does f's code track numeric identity: box slots of its numeric bindings, the boxes of its
    # arguments and result, its defaults' (the ABI, identity_abi, is the whole program's). Every
    # module of a program that uses dynamic Any does, so that one number is one object wherever
    # it goes (docs/dynamic-any.md#identity-scope, #1942)
    return dynamic_program()


def gen_idhere(self) -> bool:
    # does the code being compiled track numeric identity (fn_identity)
    return self.fn_identity(self.curfn)


def gen_class_identity(self, ci: ClassInfo) -> bool:
    # do class ci's numeric fields and class attributes have companion boxes
    return dynamic_program()


def gen_global_identity(self, name: str) -> bool:
    # does module variable name have a companion box
    return dynamic_program()


def gen_rtdata(self, sym: str) -> str:
    # the operand of runtime data sym (RTDATA), which the module then declares
    if sym not in RTDATA:
        self.err(f"internal error: no runtime data {sym}")
    self.rtdatas[sym] = True
    return "@" + sym


def gen_dyn_boxable(self, t: str) -> str:
    # why a value of static type t cannot become a dyn value, or "": a scalar, None, a str, an
    # object of the program's classes, a container of boxes, a tuple (made one of boxes), a union
    # of these, and dyn (and frozenset() that nothing typed, an empty frozenset of boxes: dyn_box)
    if t == DYN or dyn_builtin_type(t) != "" or t == BIG or t == NONEVAR or t == EMPTYFS or self.refl_builtin_class(t) != "":
        return ""
    if is_clsval(t):
        return ""  # (an ordinary class's class object: its class box, class_values.py)
    if self.bkind(t) != "":
        # (an Any value's operations are its box's class's: the builtin container's own, which
        # the class leaves to it, would not be found there: builtin_bases.py)
        return f"an object of {short(t)}, a class that derives from {self.bkind(t)}, as an Any value is not supported yet: its class would be lost"
    if self.is_iface(t):
        return f"a value of {typestr(t)}, an interface, cannot become an Any value yet (its box is not its object)"
    if t in self.classes and t not in self.tmpl:
        if self.classes[t].exc != "":
            return f"an exception object ({typestr(t)}) as Any is not supported yet"
        for kind in ["enum$IntEnum", "enum$StrEnum", "enum$IntFlag"]:
            # (CPython's IntEnum member is an int, a StrEnum member a str, as an Any value's
            # isinstance() would find: here an object of its class)
            ms = [k for k in self.refl_concrete(t) if k in self.classes and self.classes[k].node.line in ENUMCLASSES and self.derives(k, kind)] if kind in self.classes else []
            if len(ms) > 0:
                what = f"a {short(t)} member" if self.derives(t, kind) else f"a {short(t)} value, which may be a {short(ms[0])} member,"
                return f"{what} cannot become an Any value: {'a StrEnum' if kind == 'enum$StrEnum' else 'an IntEnum' if kind == 'enum$IntEnum' else 'an IntFlag'} member is an object of its class, where CPython's is also {'a str' if kind == 'enum$StrEnum' else 'an int'}, which isinstance() of the Any value would find (give its .value)"
        if hook_of(self, t) != 0:
            # (an Any value's attribute is found among its class's by name: no case calls the method)
            return f"a {short(t)} object as an Any value is not supported: its class{'' if hook_of(self, t) == 1 else ', or one derived from it,'} defines __getattr__, which the attribute lookups of an Any value do not call (#1536)"
        return ""
    if is_opt(t):
        return self.dyn_boxable(unopt(t))
    if is_union(t):
        for m in umembers(t):
            if self.dyn_boxable(m) != "":
                return self.dyn_boxable(m)
        return ""
    if is_tuple(t):
        for x in targs(t):
            if self.dyn_boxable(x) != "":
                return self.dyn_boxable(x)
        return ""
    if is_vtuple(t):
        # Only vtuple[dyn] (in BUILTIN) has a supported boxed representation.
        # Match dyn_box here so a tentative comparison can choose its concrete
        # adapter before a later attribute dispatcher encounters this layout.
        return f"a {typestr(t)} as an Any value is not supported yet"
    if is_aset(t):
        # (set[Any] and frozenset[Any] have boxes of their own, BUILTIN; whether an AbstractSet's
        # value is a set or a frozenset, its type does not tell)
        return f"an {typestr(t)} cannot become an Any value: it is a set or a frozenset, which its type does not tell (make it a set[Any] or a frozenset[Any])"
    if is_set(t):
        # (as a typed list's: a box's set holds boxes, whose table hashes and compares them as
        # Python's; an alias of a typed set would read its elements with another layout)
        which = "frozenset[Any]" if is_fset(t) else "set[Any]"
        return f"a {typestr(t)} cannot become an Any value: its elements are typed, and Any's sets hold Any elements (make it a {which} from the start, or copy it)"
    if is_list(t) or is_dict(t):
        # (an alias of a typed container would read its slots with another layout, or store a
        # box where its typed code reads a number: copying it would break its identity)
        which = "list[Any]" if is_list(t) else "dict[Any, Any]"
        return f"a {typestr(t)} cannot become an Any value: its items are typed, and Any's containers hold Any items (make it a {which} from the start, or copy it)"
    if t.startswith("fn[d:") and t[t.find(":", 5) + 1 : -1] in ["str", "list[dyn]", "dict[dyn,dyn]"]:
        return ""  # (a method bound to a value an Any value holds, as dyn_builtin_method_values boxes it)
    if t.startswith("fn[b:"):
        return ""  # (a builtin function, a constant box: dyn_fn_box; a builtin class is a class box)
    if t.startswith("fn[d:") or t.startswith("fn[u:"):
        return f"a builtin function or method as an Any value is not supported yet ({typestr(t)})"
    if is_gen(t):
        why = self.dyn_boxable(gelem(t))
        return "" if why == "" else f"a {typestr(t)} cannot become an Any value: its yield channel is not boxable ({why})"
    if is_fn(t) or is_callable(t):
        return ""
    return f"a {typestr(t)} value cannot become an Any value"


def gen_dyn_type(self, t: str) -> str:
    # the DynType operand of payloads of static type t (a class's: its own, dyn_class_type)
    if t == BIG:
        return self.rtdata("pys_dyntype_int")
    builtin = dyn_builtin_type(t)
    if builtin != "":
        return self.rtdata(builtin)
    if is_gen(t):
        # A generator keeps its original coroutine handle and yield channel. Its
        # DynType selects the reader that boxes each yielded value on demand;
        # boxing the generator neither resumes it nor copies its frame.
        if t not in self.dyntypes:
            name = f"@dt.generator.{len(self.dyntypes)}"
            self.dyntypes[t] = name
            dt = Data("dyntype", name)
            it = self.dyn_dispatcher("iter", [DYN], DYN, "__iter__")
            nxt = self.dyn_dispatcher("next", [DYN], DYN, "__next__")
            self.called[it.ll] = True
            self.called[nxt.ll] = True
            dt.refs = [self.sconst("G"), self.sconst("generator"), "null", "null", "null", "null"]
            dt.items = [Val(str(DK_GEN), "int"), Val("-1", "int"), Val("0", "int")]
            self.consts.append(dt)
            ops = dyn_ops(self, dt)
            ops.refs = [it.ll, nxt.ll, "null"]
        return self.dyntypes[t]
    return self.dyn_class_type(t)


def gen_dyn_class_type(self, c: str) -> str:
    # @dt.<class>: the DynType of class c's objects, made once (and its bases'): DK_OBJ, its
    # descriptor O<id> (which pys_obj_repr dispatches on), its name, its O<id>, its base's DynType,
    # and its flags: DF_EQ and DF_CMP where the class defines == or an ordering, which the program's
    # pys_obj_eq and pys_obj_cmp run then (ocmp), DF_HASH where it hashes through its __hash__ (or
    # is unhashable: hcls). Each class that gets one is a case of the dispatchers (dyn_dispatchers)
    if c in self.dyntypes:
        return self.dyntypes[c]
    ci = self.classes[c]
    name = f"@dt.{c}"
    self.dyntypes[c] = name
    base = self.dyn_class_type(ci.base) if ci.base in self.classes and self.classes[ci.base].exc == "" else "null"
    d = self.desc(c, "repr")  # (O<id>: its repr helper)
    flags = 0
    ms = ci.methods
    if "__eq__" in ms or len([x for x in self.classes.values() if x.tag > 0 and self.derives(x.name, c) and "__eq__" in x.methods]) > 0:
        flags |= DF_EQ  # (also where a subclass defines it, whose == the class's helper dispatches to)
    if "__ne__" in ms or len([x for x in self.classes.values() if x.tag > 0 and self.derives(x.name, c) and "__ne__" in x.methods]) > 0:
        flags |= DF_NE  # (its != runs the program's @o.ne helper, as == does @o.eq: pys_dyn_ne)
        self.one[c] = True
    cmps = ["__lt__", "__le__", "__gt__", "__ge__"]
    if len([k for k in cmps if k in ms]) > 0 or len([x for x in self.classes.values() if x.tag > 0 and self.derives(x.name, c) and len([k for k in cmps if k in x.methods]) > 0]) > 0:
        flags |= DF_CMP  # (also where a subclass defines one, whose reflected method the class's helper runs first)
    if flags != 0:
        self.ocmp[c] = True  # (@o.eq and @o.cmp, compiled leniently: what the class cannot compare raises when it runs)
    if c in self.nts:
        flags |= DF_EQ | DF_CMP | DF_NE  # (a NamedTuple's objects compare as tuples of their fields: ntop)
        flags |= DF_NAMEDTUPLE  # (dyn_test's NTBOX)
        self.ocmp[c] = True
        self.one[c] = True  # (its != is tuple's, also where its class defines __eq__ but no __ne__)
    if self.is_dc(c) and c not in self.nts:
        flags |= DF_DATACLASS  # (is_dataclass() of its objects, as its record's RF_DATACLASS: gen_dyn_is_dataclass)
    if len([m for m in XCMP if self.dyn_xmethod(c, m)]) > 0 or c in self.nts:
        flags |= DF_X  # (its comparisons with values of other types run its methods: @o.x.<class>, pys_dyn_eq)
        self.xobj[c] = True
    if self.hash_kind(c) != "id" or len([x for x in self.classes.values() if x.tag > 0 and self.derives(x.name, c) and self.hash_kind(x.name) != "id"]) > 0 or c in self.nts:
        # (a NamedTuple's: tuple's hash of its fields or its own __hash__, as hash_value gives it)
        if c not in self.hcls:
            self.hcls[c] = True
        flags |= DF_HASH
    if c.startswith(ITERS + "$"):
        # Builtin iterator specializations have distinct payload layouts, but
        # the same Python type as the runtime iterator of that builtin family.
        flags |= DF_ITER
    dt = Data("dyntype", name)
    # Hooks are attached once an operation needs them (dyn_dispatchers), so
    # merely boxing an object does not compile its unused protocol bodies.
    dt.refs = [self.sconst(d), self.sconst(own_name(enum_type_of(self, c))), base, "null", "null", "null"]  # (its class's __name__, which CPython's messages give (Outer.Inner's Inner): EnumType for _FlagType)
    if len(ci.roles) > 1:
        # (pys_dyn_role_isa tests one secondary base: an Any box's isinstance() would miss the others)
        self.err(f"an object of class {short(c)}, with several secondary bases, as an Any value is not supported")
    if len(ci.roles) == 1 and self.classes[ci.roles[0]].isiface and self.classes[ci.roles[0]].base != "":
        # (pys_dyn_role_isa tests the secondary base itself, not the classes it derives from)
        self.err(f"an object of class {short(c)}, whose secondary base {short(ci.roles[0])} derives from another class, as an Any value is not supported")
    if len(ci.roles) == 1:
        flags |= DF_ROLE
        dt.refs.append(self.dyn_class_type(ci.roles[0]))
    dt.items = [Val(str(DK_OBJ), "int"), Val(str(self.ocls[c]), "int"), Val(str(flags), "int")]
    self.consts.append(dt)
    self.dynclasses.append(c)
    comparison_storage(self, c)
    return name


def gen_dyn_xmethod(self, c: str, m: str) -> bool:
    # does class c have comparison method m (its own or a base's) for a value of another type: not
    # one that @dataclass wrote, which declines an object of another class. A method whose
    # declaration failed is still present: its active arm reports that it cannot compile.
    ms = self.classes[c].methods
    return m in ms and not (ms[m].synthetic and self.is_dc(ms[m].cls))


def gen_dyn_xhelper(self, c: str) -> None:
    # @o.x.<class>(op, a, b): comparison op (1 ==, 2 !=, 3 <, 4 <=, 5 >, 6 >=, XCMP) of the object a
    # of class c with b, an Any value that is no object of c's hierarchy (pys_dyn_eq, through
    # pys_obj_cmp(-1 - id, op, a, b): gen_dispatch): 0 or 1, its result, 2 where c has no method
    # for op, as object's own methods decline, or 3 where its body cannot compile for b
    # (dyn_xbody): the runtime reports an unsupported comparison rather than reflecting it.
    f = FnInfo("x", f"@o.x.{c}", self.classes[c].node, "")
    f.params = ["op", "a", "b"]
    f.ptypes = ["int", c, DYN]
    f.ret = "int"
    self.lenient = True
    self.function(f, [mk("dynx", c, self.classes[c].node.line, [])])
    self.lenient = False


def comparison_mentions(n: Node, names: list[str]) -> bool:
    return (n.kind == "name" and n.s in names) or any(comparison_mentions(kid, names) for kid in n.kids)


def comparison_discards_operand(body: Node, receiver: str, parameter: str) -> bool:
    # A straight-line local overwrite can discard the incoming operand before
    # any observation. Calling with the receiver in both slots then runs the
    # unchanged method, including every earlier effect, with the same meaning.
    # Track trivial aliases so a later read cannot hide the original operand.
    if body.kind != "block" or bind_count(body.kids, receiver) > 0:
        return False
    if any(has_kind(body, kind) for kind in ["def", "lambda", "class", "subclass", "global", "nonlocal", "yield", "await", "walrus"]):
        return False
    if comparison_mentions(body, ["locals", "vars", "eval", "exec"]):
        return False
    pending = [parameter]
    discarded = False
    for st in body.kids:
        if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name":
            name = st.kids[0].s
            value = st.kids[1]
            if value.kind == "name" and value.s in pending:
                if name not in pending:
                    pending.append(name)
                continue
            if comparison_mentions(value, pending):
                return False
            if name in pending:
                pending.remove(name)
                discarded = True
        elif comparison_mentions(st, pending):
            return False
    return discarded


def comparison_aliases(n: Node, parameter: str) -> list[str]:
    # Only unconditional, singly assigned local aliases. The field walker also
    # checks all nested scopes for shadowing/rebinding or escape of these names.
    aliases = [parameter]
    for st in n.kids if n.kind == "block" else []:
        if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[1].kind == "name" and st.kids[1].s in aliases:
            name = st.kids[0].s
            if name not in aliases and bind_count(n.kids, name) == 1:
                aliases.append(name)
    return aliases


def comparison_rebind_check(n: Node, receiver: str, parameter: str) -> bool:
    if n.kind in ["def", "lambda", "class", "subclass", "global", "nonlocal", "walrus", "yield", "await", "del"]:
        return False
    if n.kind == "assign" and any(comparison_mentions(k, [receiver, parameter]) and k.kind != "attr" and k.kind != "index" for k in n.kids[:-1]):
        return len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s == parameter and n.kids[1].kind == "name" and n.kids[1].s in [receiver, parameter]
    if n.kind in ["annassign", "augassign", "for", "withitem"] and len(n.kids) > 0 and n.kids[0].kind == "name" and n.kids[0].s in [receiver, parameter]:
        return False
    if n.kind == "except" and n.s in [receiver, parameter]:
        return False
    return all(comparison_rebind_check(k, receiver, parameter) for k in n.kids)


def comparison_rebinds(n: Node, receiver: str, parameter: str) -> bool:
    # A closed native reference union holds either the incoming operand or
    # the receiver through branches/loops. Keep escapes and source effects;
    # cells, hidden binding and other replacement types need a wider proof.
    return bind_count(n.kids, parameter) > 0 and any(has_kind(n, kind) for kind in ["if", "while", "for", "try", "with"]) and not comparison_mentions(n, ["locals", "vars", "eval", "exec"]) and comparison_rebind_check(n, receiver, parameter)


def comparison_rebind_view(n: Node, receiver: str, parameter: str) -> Node:
    # Eligibility checks both native layouts (the canonical body and the peer
    # proof). The store itself cannot fail: both references are union members.
    if n.kind == "assign" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s == parameter:
        return mk("pass", "", n.line, [])
    if n.kind == "assign" and len(n.kids) == 2 and n.kids[0].kind == "attr" and n.kids[0].kids[0].kind == "name" and n.kids[0].kids[0].s == parameter:
        return mk("cmpstore", "", n.line, n.kids)
    return mk(n.kind, n.s, n.line, [comparison_rebind_view(k, receiver, parameter) for k in n.kids])


# the helper bodies a comparison's proof view may hold, a shared body counted at each call
PROOF_BODIES = 4096


class ComparisonProofs:
    # One proof view's projected helper bodies, by their whole binding state:
    # the helper, its bindings, hidden names, local helpers and recursion path.
    # A helper reached again in that state (from both branches of an if, say)
    # shares the body projected first, which is all a new projection would
    # build: the view's checks see the same tree, and a body is projected once.
    def __init__(self) -> None:
        self.bodies: dict[str, Node] = {}
        self.serials: dict[str, str] = {}
        self.sizes: dict[str, int] = {}  # bodies within, each shared one per call, itself included
        self.hidden: dict[str, list[str]] = {}  # functions and globals a helper hides, by helper
        self.calls = 0  # the bodies the view holds so far, as sizes counts them


def comparison_key(n: Node) -> str:
    # An unambiguous spelling of a projected binding. A shared helper body is
    # spelled by its serial, since its whole binding state is already a key.
    if n.kind == "cmpresult":
        return n.s
    return str(len(n.kind)) + ":" + n.kind + str(len(n.s)) + ":" + n.s + str(len(n.kids)) + "(" + "".join([comparison_key(k) for k in n.kids]) + ")"


def comparison_project(n: Node, receiver: str, parameter: str, functions: dict[str, FnInfo], globals: dict[str, str]) -> Node:
    # A proof-only view of sequential aliases and known helpers. The emitted
    # source keeps its calls, closures, side effects and ordinary binding rules.
    # Recursion closes only when all operand/capture origins are unchanged.
    # Shared helper bodies keep the view's size linear in its distinct helper
    # states, but its checks still walk a body at every call: a view that would
    # hold more than PROOF_BODIES bodies is unsupported, as a deeper one is.
    if comparison_rebinds(n, receiver, parameter):
        n = comparison_rebind_view(n, receiver, parameter)
    env: dict[str, Node] = {}
    blocked = [name for name in list(functions) + list(globals) if bind_count(n.kids, name) > 0]
    helpers: dict[str, Node] = {}
    active: dict[str, str] = {}
    projected = comparison_projection(n, receiver, parameter, functions, globals, env, blocked, helpers, active, ComparisonProofs())
    return n if has_kind(projected, "cmpunknown") else projected


def comparison_moving_alias(n: Node, names: list[str]) -> bool:
    if n.kind in ["def", "lambda", "class", "subclass"]:
        return n.s in names
    if n.kind in ["for", "withitem", "walrus", "nonlocal"]:
        return True
    if n.kind == "except" and n.s in names:
        return True
    if n.kind in ["assign", "annassign", "augassign"] and len(n.kids) > 0 and n.kids[0].kind == "name":
        if n.kids[0].s in names or any(comparison_mentions(k, names) for k in n.kids[1:]):
            return True
    return any(comparison_moving_alias(k, names) for k in n.kids)


def comparison_global_names(n: Node, out: list[str]) -> None:
    if n.kind in ["def", "lambda", "class", "subclass"]:
        return
    if n.kind == "global":
        for kid in n.kids:
            if kid.s not in out:
                out.append(kid.s)
    for kid in n.kids:
        comparison_global_names(kid, out)


def comparison_returns(n: Node) -> int:
    if n.kind in ["def", "lambda", "class", "subclass", "cmpresult"]:
        return 0
    return 1 if n.kind == "return" else sum(comparison_returns(k) for k in n.kids)


def comparison_result(n: Node) -> Node:
    # Only a unique final return provides an expression origin. Earlier helper
    # statements stay in the proof, so returning a field cannot hide an error.
    if n.kind == "cmpresult" and len(n.kids[0].kids) > 0:
        body = n.kids[0]
        last = body.kids[-1]
        if last.kind == "return" and len(last.kids) == 1 and comparison_returns(body) == 1:
            return comparison_result(last.kids[0])
    return n


def comparison_local_try(n: Node, tail: list[Node], known: list[str]) -> bool:
    # New aliases entirely inside a protected body do not need a control-flow
    # merge. Existing bindings and reads from cleanup/handlers/the tail do.
    if n.kind != "try" or len(n.kids) == 0 or n.kids[0].kind != "block":
        return False
    assigned: dict[str, bool] = {}
    local_names(n.kids[0].kids, assigned)
    return not any(name in assigned for name in known) and not any(comparison_mentions(k, list(assigned)) for k in n.kids[1:] + tail)


def comparison_projection(n: Node, receiver: str, parameter: str, functions: dict[str, FnInfo], globals: dict[str, str], env: dict[str, Node], blocked: list[str], helpers: dict[str, Node], active: dict[str, str], proofs: ComparisonProofs) -> Node:
    if n.kind == "name":
        return env.get(n.s, n)
    if n.kind == "block":
        result: list[Node] = []
        declared: list[str] = []
        comparison_global_names(n, declared)
        local = helpers.copy()
        for stepindex in range(len(n.kids)):
            st = n.kids[stepindex]
            # Use the current aliases, including ones established by earlier
            # statements. A branch-created alias must not hide a differing field.
            if st.kind not in ["assign", "annassign", "expr", "return", "raise", "pass", "assert", "def", "global"] and comparison_moving_alias(st, [receiver, parameter] + list(env)) and not comparison_local_try(st, n.kids[stepindex + 1:], [receiver, parameter] + list(env)):
                return mk("cmpunknown", "", st.line, []) if len(active) > 0 else n
            if st.kind == "def" and len(st.kids) == 3 and bind_count(n.kids, st.s) == 2 and st.s not in [receiver, parameter] and st.s not in env:
                declarations = st.kids[0].kids
                if all(p.kind == "param" and len(p.kids) == 2 and p.kids[1].kind == "noann" for p in declarations):
                    local[st.s] = st
                    # Keep the binder (notably a shadowed len), but its body
                    # executes only at a proven call, with that call's bindings.
                    result.append(mk("def", st.s, st.line, [mk("params", "", st.line, []), mk("noann", "", st.line, []), mk("block", "", st.line, [])]))
                    continue
            if st.kind == "global" and all(globals.get(k.s, "") == DYN for k in st.kids):
                result.append(mk("pass", "", st.line, []))
                continue
            if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name":
                name = st.kids[0].s
                value = comparison_projection(st.kids[1], receiver, parameter, functions, globals, env, blocked, local, active, proofs)
                origin = comparison_result(value)
                if name in declared and globals.get(name, "") == DYN and value.kind == "name" and value.s in [receiver, parameter]:
                    result.append(mk("pass", "", st.line, []))
                    continue  # publication is not a stable local alias
                # Following object aliases does not erase a field read or call.
                if origin.kind == "name" and origin.s in [receiver, parameter] and name != receiver and name not in declared:
                    env[name] = origin
                    result.append(value if value.kind == "cmpresult" else mk("pass", "", st.line, []))
                    continue
                if name not in [receiver, parameter] and name not in declared and origin.kind in ["attr", "index"] and comparison_mentions(origin, [receiver, parameter]):
                    env[name] = origin
                    result.append(mk("cmpvalue", "", st.line, [value]))
                    continue
                rebound = name in env or name in local
                if name in env:
                    if comparison_mentions(env[name], [receiver, parameter]):
                        return mk("cmpunknown", "", st.line, []) if len(active) > 0 else n
                    del env[name]
                if name in local:
                    del local[name]
                if name == parameter or name == receiver:
                    return mk("cmpunknown", "", st.line, []) if len(active) > 0 else n
                if not rebound:
                    result.append(mk(st.kind, st.s, st.line, [st.kids[0], value]))  # the value under unchanged bindings
                    continue
            result.append(comparison_projection(st, receiver, parameter, functions, globals, env, blocked, local, active, proofs))
        return mk(n.kind, n.s, n.line, result)
    if n.kind in ["def", "lambda", "class", "subclass", "global", "nonlocal"]:
        return n
    if n.kind == "call" and len(n.kids) == 2 and n.kids[0].kind == "attr" and n.kids[0].s == "append" and n.kids[0].kids[0].kind == "name":
        target = n.kids[0].kids[0].s
        value = comparison_projection(n.kids[1], receiver, parameter, functions, globals, env, blocked, helpers, active, proofs)
        if target not in blocked and globals.get(target, "") == "list[dyn]" and value.kind == "name" and value.s in [receiver, parameter]:
            return mk("pass", "", n.line, [])
        return mk(n.kind, n.s, n.line, [comparison_projection(n.kids[0], receiver, parameter, functions, globals, env.copy(), blocked, helpers.copy(), active, proofs), value])
    if n.kind == "call" and len(n.kids) > 0 and n.kids[0].kind == "name":
        name = n.kids[0].s
        args = [comparison_projection(k, receiver, parameter, functions, globals, env, blocked, helpers, active, proofs) for k in n.kids[1:]]
        touches = any(comparison_mentions(a, [receiver, parameter]) for a in args)
        node = n
        params: list[str] = []
        types: list[str] = []
        mapping: dict[str, Node] = {}
        nested: dict[str, Node] = {}
        if name in helpers:
            node = helpers[name]
            params = [p.s for p in node.kids[0].kids]
            types = ["" if p.kids[0].kind == "noann" else "annotated" for p in node.kids[0].kids]
            mapping = env.copy()  # closure cells are observed at the call
            nested = helpers.copy()
            touches = touches or comparison_mentions(node.kids[2], [receiver, parameter] + list(env))
        elif name in functions and name not in blocked:
            helper = functions[name]
            if helper.bad == "" and helper.deco == "" and not helper.gen and helper.clo < 0 and helper.vararg < 0 and helper.kwarg < 0:
                node = helper.node
                params = helper.params
                types = helper.ptypes
        if touches and node is not n and len(args) == len(params) and all(k.kind != "kw" for k in args):
            # Plain object origins make the recursive signature finite. Passing
            # an operand-dependent expression could hide an invalid argument
            # evaluation even when the helper does not read that parameter.
            safe = all(not comparison_mentions(args[i], [receiver, parameter]) or (args[i].kind == "name" and types[i] == "") for i in range(len(args)))
            body = node.kids[2]
            safe = safe and not any(has_kind(body, kind) for kind in ["nonlocal", "lambda", "class", "subclass", "yield"])
            if safe:
                for key in list(mapping):
                    if bind_count(body.kids, key) > 0 or key in params:
                        del mapping[key]
                for key in list(nested):
                    if bind_count(body.kids, key) > 0 or key in params:
                        del nested[key]
                for i in range(len(args)):
                    mapping[params[i]] = args[i]
                identity = str(node.line) + ":" + name
                signature = ",".join([key + "=" + mapping[key].s for key in mapping if mapping[key].kind == "name" and mapping[key].s in [receiver, parameter]])
                ident = identity + "(" + signature + ")"
                if ident in active:
                    return mk("pass", "", n.line, [])  # this binding state is already checked
                elif len(active) < 16:
                    following = active.copy()
                    following[ident] = signature
                    owner = ("local " if name in helpers else "") + identity
                    if owner not in proofs.hidden:
                        proofs.hidden[owner] = [x for x in list(functions) + list(globals) if x in params or bind_count(body.kids, x) > 0]
                    hidden = (blocked if name in helpers else []) + proofs.hidden[owner]
                    state = owner + "(" + signature + ")|" + "".join([key + "=" + comparison_key(mapping[key]) + ";" for key in mapping]) + "|" + ",".join(hidden) + "|" + ",".join([key + "@" + str(nested[key].line) for key in nested]) + "|" + ";".join(list(following))
                    if state in proofs.bodies:
                        if proofs.calls + proofs.sizes[state] > PROOF_BODIES:
                            return mk("cmpunknown", "", n.line, [])
                        proofs.calls += proofs.sizes[state]
                    else:
                        if proofs.calls >= PROOF_BODIES:
                            return mk("cmpunknown", "", n.line, [])
                        start = proofs.calls
                        proofs.calls += 1
                        proofs.bodies[state] = comparison_projection(body, receiver, parameter, functions, globals, mapping, hidden, nested, following, proofs)
                        proofs.sizes[state] = proofs.calls - start
                        proofs.serials[state] = "#" + str(len(proofs.serials)) + "#"
                    return mk("cmpresult", proofs.serials[state], n.line, [proofs.bodies[state]])
            # An argument that necessarily raises makes the helper body
            # unreachable. Keep the argument evaluation proof even when a
            # dependent expression cannot be substituted into a recursive body.
            if any(args[i].kind == "name" and args[i].s in [receiver, parameter] and types[i] != "" for i in range(len(args))):
                return mk("cmpunknown", "", n.line, [])
            checked = [mk("None", "", a.line, []) if a.kind == "name" and a.s in [receiver, parameter] else a for a in args]
            return mk("cmpinvalidargs", ",".join("typed" if t != "" else "" for t in types), n.line, checked)
        # (the arguments projected above: projecting them again would only repeat it)
        return mk(n.kind, n.s, n.line, [comparison_projection(n.kids[0], receiver, parameter, functions, globals, env.copy(), blocked, helpers.copy(), active, proofs)] + args)
    return mk(n.kind, n.s, n.line, [comparison_projection(k, receiver, parameter, functions, globals, env.copy(), blocked, helpers.copy(), active, proofs) for k in n.kids])


def comparison_fields(n: Node, parameter: str, out: list[str]) -> bool:
    return comparison_field_walk(n, comparison_aliases(n, parameter), out)


def comparison_field_walk(n: Node, aliases: list[str], out: list[str]) -> bool:
    # The operand stays an object of its own concrete class. Its direct fields
    # may be read in cleanup/loops or captured by a nested function, but neither
    # rebinding nor passing the whole operand to unknown code is proven here.
    if n.kind == "assign" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[1].kind == "name" and n.kids[0].s in aliases[1:] and n.kids[1].s in aliases:
        return True
    if n.kind == "return" and len(n.kids) == 1 and n.kids[0].kind == "name" and n.kids[0].s in aliases:
        return True  # a proven helper may return the original operand reference
    if n.kind not in ["block", "cmpresult", "cmpvalue", "return", "raise", "if", "pass", "expr", "assign", "cmpstore", "annassign", "augassign",
                      "name", "attr", "call", "kw", "int", "float", "str", "bytes", "True", "False", "None",
                      "binop", "unary", "boolop", "cmp", "ifexp", "index", "slice", "sliceitem", "omit",
                      "list", "tuple", "dict", "set", "noann", "try", "except", "while", "for", "break", "continue",
                      "with", "withitem", "assert", "def", "params", "param", "starparam", "dstarparam", "cmpinvalidargs"]:
        return False
    if n.kind in ["except", "def", "param", "starparam", "dstarparam"] and n.s in aliases:
        return False
    if n.kind == "name" and (n.s in aliases or n.s in ["locals", "vars", "eval", "exec"]):
        return False
    if n.kind == "attr" and comparison_result(n.kids[0]).kind == "name" and comparison_result(n.kids[0]).s in aliases:
        if n.s not in out:
            out.append(n.s)
        return n.kids[0].kind == "name" or comparison_field_walk(n.kids[0], aliases, out)
    for kid in n.kids:
        if not comparison_field_walk(kid, aliases, out):
            return False
    return True


def comparison_write_targets(n: Node, aliases: list[str], out: list[str]) -> None:
    # Only the attribute itself is stored: writing other.items[i] first reads
    # items and does not create that missing attribute.
    if n.kind == "attr" and n.kids[0].kind == "name" and n.kids[0].s in aliases:
        if n.s not in out:
            out.append(n.s)
    elif n.kind in ["tuple", "list"]:
        for kid in n.kids:
            comparison_write_targets(kid, aliases, out)


def comparison_writes(n: Node, aliases: list[str], out: list[str]) -> None:
    if n.kind in ["assign", "cmpstore", "annassign", "augassign", "for", "withitem"]:
        targets = n.kids[:-1] if n.kind in ["assign", "cmpstore"] else n.kids[1:] if n.kind == "withitem" else n.kids[:1]
        for target in targets:
            comparison_write_targets(target, aliases, out)
    for kid in n.kids:
        comparison_writes(kid, aliases, out)


def comparison_storage_key(self, ci: ClassInfo) -> str:
    if ci.origin == "":
        return self.stable(ci.name)
    # Constructor signatures that share one original layout must discover its
    # extra slots together, even when specialization deduplicates those calls.
    fields = [a + ":" + self.stable(retoken(ci.ftypes[a], ci.name, "@")) for a in ci.fields if a not in ci.fextra]
    return "layout:" + ci.origin + "[" + ",".join(fields) + "]"


def comparison_reserve_fields(self, ci: ClassInfo) -> None:
    prefix = "cmpfield:" + comparison_storage_key(self, ci) + "."
    for key in self.hint_scan(prefix):
        if key.startswith(prefix):
            name = key[len(prefix):]
            if name not in ci.ftypes and name not in ci.methods and not self.hint(key).startswith("!"):
                # None alone has no native value slot. Keep its precise hint
                # for later optional discovery, while an unwidened slot boxes it.
                self.add_field(ci, name, DYN if self.hint(key) == "None" else self.hint(key))
                ci.fextra[name] = True


def comparison_record_write(self, name: str, t: str) -> None:
    key = "cmpwrite:" + name
    old = self.newhints.get(key, self.hint(key))
    joined = t if old == "" else self.union_type([old, t]) if not old.startswith("!") else old
    if joined != self.hint(key):
        self.newhints[key] = joined


def comparison_storage(self, candidate: str = "") -> None:
    # A finite set of literal comparison writes can reserve ordinary native
    # fields before flow analysis and object layouts are frozen. No object is
    # copied and no existing field changes type. Each reserved field starts
    # unassigned, so reads/reflection before the first store still see absence.
    # Gather before adding fields: one candidate's additions must not become
    # another method's evidence. Differing values use a closed union of their
    # original layouts; never widen/copy an aliased container's item storage.
    if candidate == "":
        for ci in self.classes.values():
            comparison_reserve_fields(self, ci)
        return
    fields: dict[str, str] = {}
    for key in self.hint_scan("cmpwrite:"):
        if key.startswith("cmpwrite:"):
            fields[key[len("cmpwrite:"):]] = "" if self.hint(key).startswith("!") else self.hint(key)
    for own in self.classes.values():
        if not self.dyn_policy(own.node.line) or own.name in self.tmpl:
            continue
        for name in XCMP:
            if name not in own.methods:
                continue
            method = own.methods[name]
            if len(method.params) != 2 or method.deco != "" or method.bad != "":
                continue
            canonical = method.ptypes[1] if method.ptypes[1] in self.classes else own.name
            layout = comparison_layout(self.classes[canonical])
            observed: list[str] = []
            body = comparison_project(method.node.kids[2], method.params[0], method.params[1], self.funcs, self.gtypes)
            if not comparison_fields(body, method.params[1], observed) or not all(a in layout for a in observed):
                continue
            written: list[str] = []
            comparison_writes(body, comparison_aliases(body, method.params[1]), written)
            for a in written:
                canon = self.classes[canonical]
                if a not in canon.ftypes or a in canon.methods or a in canon.fextra:
                    continue
                t = layout[a]
                if a not in fields:
                    fields[a] = t
                elif fields[a] != "" and fields[a] != t:
                    joined = self.union_type([fields[a], t])
                    fields[a] = "" if joined.startswith("!") else joined
    for c in [candidate]:
        ci = self.classes[c]
        if ci.name in self.tmpl or ci.exc != "" or ci.slotlimit or ci.name in self.nts or "frozen" in ci.dcopts or ci.bad != "":
            continue
        for a in fields:
            t = fields[a]
            if t == "" or (a in ci.ftypes and a not in ci.fextra) or a in ci.methods:
                continue
            key = "cmpfield:" + comparison_storage_key(self, ci) + "." + a
            previous = self.hint(key)
            if previous.startswith("!"):
                continue  # an incompatible layout is terminal, never narrowed on a retry
            if previous != "" and previous != t:
                t = self.union_type([previous, t])  # reserved layouts only grow across retries
            if self.hint(key) != t:
                self.newhints[key] = t


def comparison_reads(n: Node, parameter: str, missing: list[str]) -> bool:
    return comparison_read_walk(n, comparison_aliases(n, parameter), missing)


def comparison_read_walk(n: Node, aliases: list[str], missing: list[str]) -> bool:
    # A missing field can be read (and raise), but never invent storage for an
    # assignment. Keep writes to other fields and through existing containers.
    if n.kind in ["assign", "cmpstore", "annassign", "augassign", "for", "withitem"]:
        targets = n.kids[:-1] if n.kind in ["assign", "cmpstore"] else n.kids[1:] if n.kind == "withitem" else n.kids[:1]
        for target in targets:
            if target.kind == "name" and target.s in aliases[1:]:
                continue  # the field walker has proved this alias's single binding
            fields: list[str] = []
            if not comparison_field_walk(target, aliases, fields) or any(a in missing for a in fields):
                return False
    return all(comparison_read_walk(kid, aliases, missing) for kid in n.kids)


def comparison_builtin(t: str) -> str:
    # These are exact native builtin layouts, never user-defined subclasses.
    if t == BIG:
        return "int"
    if t in ["None", "bool", "int", "float", "str", "bytes"] or is_list(t) or is_dict(t) or is_tuple(t) or is_vtuple(t) or is_set(t):
        return tname(t)
    return ""


def comparison_invalid(op: str, a: str, b: str = "", shown: str = "") -> str:
    # Only operations that these exact builtin types cannot perform for *any*
    # values. A compiler limitation on a valid operation is not a Python error.
    # The same proof drives eligibility and lowering, after operand evaluation.
    x = comparison_builtin(a)
    y = comparison_builtin(b)
    numbers = ["bool", "int", "float"]
    sequences = ["str", "bytes", "list", "tuple"]
    sets = ["set", "frozenset"]
    if op == "[]":
        if x in ["NoneType", "bool", "int", "float", "set", "frozenset"]:
            return f"'{x}' object is not subscriptable"
        if x == "dict" and y in ["list", "dict", "set"]:
            return f"unhashable type: '{y}'"
        if x in sequences and y != "" and y not in ["int", "bool"]:
            return f"string indices must be integers, not '{y}'" if x == "str" else f"{'byte' if x == 'bytes' else x} indices must be integers or slices, not {y}"
        return ""
    if op in ["unary+", "unary-", "unary~"]:
        if x != "" and (x not in numbers or (op == "unary~" and x == "float")):
            return f"bad operand type for unary {op[5:]}: '{x}'"
        return ""
    if x == "" or y == "":
        return ""
    if op in ["<", "<=", ">", ">="]:
        if (x in numbers and y in numbers) or (x == y and x in sequences) or (x in sets and y in sets):
            return ""
        return f"'{op}' not supported between instances of '{x}' and '{y}'"
    if op not in ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"]:
        return ""
    if (shown == "+=" and x == "list") or (shown == "|=" and x == "dict"):
        return ""  # in-place extension accepts broader iterable protocols
    if x in numbers and y in numbers and (op not in ["<<", ">>", "&", "|", "^"] or "float" not in [x, y]):
        return ""
    if op in ["-", "&", "|", "^"] and x in sets and y in sets:
        return ""
    if op == "|" and x == "dict" and y == "dict":
        return ""
    if op == "%" and x in ["str", "bytes"]:
        return ""  # percent formatting depends on the format value
    if op == "+" and x == y and x in sequences:
        return ""
    if op == "*" and ((x in sequences and y in ["int", "bool"]) or (y in sequences and x in ["int", "bool"])):
        return ""
    if op == "+" and x in ["str", "list", "tuple"]:
        return f'can only concatenate {x} (not "{y}") to {x}'
    if op == "+" and x == "bytes":
        return f"can't concat {y} to bytes"
    if op == "*" and (x in sequences or y in sequences) and not (shown == "*=" and x in ["dict", "set", "frozenset"]):
        return f"can't multiply sequence by non-int of type '{y if x in sequences else x}'"
    symbol = shown if shown != "" else "** or pow()" if op == "**" else op
    return f"unsupported operand type(s) for {symbol}: '{x}' and '{y}'"


def comparison_value(n: Node, receiver: str, aliases: list[str], own: dict[str, str], peer: dict[str, str], classes: dict[str, ClassInfo], length: bool) -> str:
    # A closed expression proof, not speculative compilation. Indexing retains
    # the source container's item layout. Fresh mixed concatenation may box its
    # items, but never changes either source container's storage.
    if n.kind == "cmpinvalidargs":
        argument_types = n.s.split(",")
        for argument_index in range(len(n.kids)):
            argument_type = comparison_value(n.kids[argument_index], receiver, aliases, own, peer, classes, length)
            if argument_type == "!raises":
                return "!raises"
            if argument_type == "" or argument_types[argument_index] != "":
                return ""  # an earlier annotated coercion still needs its own proof
        return ""
    result = comparison_result(n)
    if result is not n:
        return comparison_value(result, receiver, aliases, own, peer, classes, length)
    if n.kind == "attr" and comparison_result(n.kids[0]).kind == "name":
        obj = comparison_result(n.kids[0]).s
        return own.get(n.s, "") if obj == receiver else peer.get(n.s, "") if obj in aliases else ""
    if n.kind == "attr":
        t = comparison_value(n.kids[0], receiver, aliases, own, peer, classes, length)
        if t in classes and "__getattribute__" not in classes[t].methods:
            return comparison_layout(classes[t]).get(n.s, "")
    if n.kind in ["int", "float", "str", "None"]:
        return n.kind
    if n.kind in ["True", "False"]:
        return "bool"
    if n.kind == "tuple":
        ts = [comparison_value(kid, receiver, aliases, own, peer, classes, length) for kid in n.kids]
        if all(t != "" for t in ts):
            return "tuple[" + ",".join(ts) + "]"
    if length and n.kind == "call" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s == "len":
        t = comparison_value(n.kids[1], receiver, aliases, own, peer, classes, length)
        if is_list(t) or is_dict(t) or is_tuple(t) or is_vtuple(t) or is_set(t) or t in ["str", "bytes"]:
            return "int"
    if n.kind == "index" and len(n.kids) == 2:
        t = comparison_value(n.kids[0], receiver, aliases, own, peer, classes, length)
        index = comparison_value(n.kids[1], receiver, aliases, own, peer, classes, length)
        if t == "!raises" or (t != "" and index == "!raises") or (t != "" and index != "" and comparison_invalid("[]", t, index) != ""):
            return "!raises"
        if index in ["int", "bool", BIG]:
            if is_list(t):
                return elem(t)
            if is_vtuple(t):
                return targs(t)[0]
            if t in ["str", "bytes"]:
                return "str" if t == "str" else "int"
            if is_tuple(t) and n.kids[1].kind == "int":
                i = int(n.kids[1].s)
                ts = targs(t)
                if 0 <= i < len(ts):
                    return ts[i]
        if is_dict(t) and (index == targs(t)[0] or (index in ["int", BIG] and targs(t)[0] in ["int", BIG])):
            return targs(t)[1]
    if n.kind == "unary" and n.s in ["+", "-", "~"]:
        t = comparison_value(n.kids[0], receiver, aliases, own, peer, classes, length)
        if t == "!raises" or comparison_invalid("unary" + n.s, t) != "":
            return "!raises"
        return "int" if t == "bool" else t if t in ["int", "float", BIG] else ""
    if n.kind == "binop" and n.s in ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"]:
        ts = [comparison_value(kid, receiver, aliases, own, peer, classes, length) for kid in n.kids]
        if ts[0] == "!raises" or (ts[0] != "" and ts[1] == "!raises") or comparison_invalid(n.s, ts[0], ts[1]) != "":
            return "!raises"
        if all(t in ["int", "float", "bool", BIG] for t in ts) and (n.s not in ["<<", ">>", "&", "|", "^"] or "float" not in ts):
            return "float" if n.s == "/" or "float" in ts else BIG if BIG in ts else "int"
        if n.s == "+" and all(is_list(t) for t in ts):
            if ts[0] == ts[1]:
                return ts[0]
            if all(comparison_boxable(elem(t), classes) for t in ts):
                return "list[dyn]"
        if n.s == "+" and all(is_tuple(t) for t in ts):
            return "tuple[" + ",".join(targs(ts[0]) + targs(ts[1])) + "]"
        if n.s == "*":
            if is_list(ts[0]) and ts[1] in ["int", "bool", BIG]:
                return ts[0]
            if is_list(ts[1]) and ts[0] in ["int", "bool", BIG]:
                return ts[1]
    return ""


def comparison_boxable(t: str, classes: dict[str, ClassInfo]) -> bool:
    # The subset whose fresh concatenated items can become Any without copying
    # mutable storage or converting typed variable-length tuples.
    if dyn_builtin_type(t) != "" or t == DYN or t == BIG:
        return True
    if t in classes:
        return classes[t].exc == ""
    if is_opt(t):
        return comparison_boxable(unopt(t), classes)
    if is_union(t):
        return all(comparison_boxable(m, classes) for m in umembers(t))
    if is_tuple(t):
        return all(comparison_boxable(m, classes) for m in targs(t))
    return False


def comparison_equalities(n: Node, receiver: str, parameter: str, different: list[str], own: dict[str, str], peer: dict[str, str], classes: dict[str, ClassInfo] | None = None, length: bool = True, named: dict[str, bool] | None = None) -> bool:
    length = length and bind_count(n.kids, "len") == 0
    return comparison_operations(n, receiver, comparison_aliases(n, parameter), different, own, peer, {} if classes is None else classes, length, {} if named is None else named)


def comparison_walkable(t: str, classes: dict[str, ClassInfo]) -> bool:
    # Objects stay in their native storage. Only proven nested fields/indexes
    # reach builtin operations; the runtime's paired descriptors cannot execute
    # user callbacks or tolerate callback mutation while walking containers.
    t = unopt(t)
    if t in classes:
        return classes[t].exc == "" and "__getattribute__" not in classes[t].methods
    if t in ["None", "int", "float", "bool", "str", BIG]:
        return True
    if is_union(t):
        return all(comparison_walkable(m, classes) for m in umembers(t))
    if is_list(t) or is_dict(t) or is_tuple(t) or is_vtuple(t):
        return all(comparison_walkable(m, classes) for m in targs(t))
    return False


def comparison_has_object(t: str, classes: dict[str, ClassInfo]) -> bool:
    t = unopt(t)
    if t in classes:
        return True
    if is_union(t):
        return any(comparison_has_object(m, classes) for m in umembers(t))
    if is_list(t) or is_dict(t) or is_tuple(t) or is_vtuple(t):
        return any(comparison_has_object(m, classes) for m in targs(t))
    return False


def comparison_sets(a: str, b: str) -> bool:
    return is_set(a) and is_set(b) and (selem(a) == selem(b) or disjoint_sets(a, b))


def comparison_pair(a: str, b: str, op: str, classes: dict[str, ClassInfo], named: dict[str, bool]) -> bool:
    if a == "!raises" or (a != "" and b == "!raises") or comparison_invalid(op, a, b) != "":
        return True
    if op in ["==", "!="] and comparison_container_pair(a, b, classes, named):
        return True
    if op in ["is", "is not"]:
        ts = (umembers(unopt(a)) if is_union(unopt(a)) else [unopt(a)]) + (umembers(unopt(b)) if is_union(unopt(b)) else [unopt(b)])
        return all(is_list(t) or is_dict(t) or t in classes for t in ts)
    if op in ["==", "!="] and is_list(a) and is_list(b) and comparison_list_pair(elem(a), elem(b), classes, named):
        return True
    if a == "" or b == "" or comparison_has_object(a, classes) or comparison_has_object(b, classes):
        return False
    if op in ["==", "!="]:
        if a == DYN or b == DYN:
            return comparison_boxable(b if a == DYN else a, classes)
        if holds_dyn(a) or holds_dyn(b):
            return a == b  # mixed boxed/typed container equality needs its own path
        return (not is_set(a) and not is_set(b)) or comparison_sets(a, b)
    return op in ["<", "<=", ">", ">="] and a in ["int", "float", "bool", BIG] and b in ["int", "float", "bool", BIG]


def comparison_container_pair(a: str, b: str, classes: dict[str, ClassInfo], named: dict[str, bool]) -> bool:
    # Callback-bearing native trees use compiler-emitted pair comparisons,
    # never the closed-builtin descriptor walker. Keys use the same pair proof.
    a = unopt(a)
    b = unopt(b)
    if is_list(a) and is_list(b):
        return comparison_item_pair(elem(a), elem(b), classes, named)
    if (is_tuple(a) or is_vtuple(a)) and (is_tuple(b) or is_vtuple(b)):
        ax = targs(a)
        bx = targs(b)
        if is_tuple(a) and is_tuple(b):
            return all(comparison_item_pair(ax[i], bx[i], classes, named) for i in range(min(len(ax), len(bx))))
        return all(comparison_item_pair(x, y, classes, named) for x in ax for y in bx)
    if is_dict(a) and is_dict(b):
        ax = targs(a)
        bx = targs(b)
        keys = ax[0] == bx[0] or comparison_item_pair(ax[0], bx[0], classes, named)
        return keys and comparison_item_pair(ax[1], bx[1], classes, named)
    return False


def comparison_item_pair(a: str, b: str, classes: dict[str, ClassInfo], named: dict[str, bool]) -> bool:
    return comparison_container_pair(a, b, classes, named) or comparison_list_pair(a, b, classes, named)


def comparison_list_pair(a: str, b: str, classes: dict[str, ClassInfo], named: dict[str, bool]) -> bool:
    # Match the direct-item loop's domain. Declared Any/exact-class methods
    # have one checked body; generic methods could fail separately per peer.
    raw = b if a == DYN else a
    other = unopt(raw)
    if DYN in [a, b] and (is_union(other) or is_opt(raw)) and all(m in ["int", "float", "bool", "str"] for m in (umembers(other) if is_union(other) else [other])):
        return True  # (Any items and a closed union of builtin values or one that may be None, compared as Any values: titem_eq)
    if any(t not in classes and t not in [DYN, BIG, "int", "float", "bool", "str", "bytes", "None"] for t in [a, b]):
        return False
    if a in named or b in named:
        return False  # NamedTuple equality is tuple value equality, not object identity
    if DYN in [a, b] and "bytes" in [a, b]:
        return False  # bytes cannot be boxed for a dynamic element's callback
    if any(t in classes and (classes[t].exc != "" or classes[t].tag != 0) for t in [a, b]):
        return False
    for left, right in [(a, b), (b, a)]:
        if left in classes and "__eq__" in classes[left].methods:
            f = classes[left].methods["__eq__"]
            return f.bad == "" and f.deco == "" and len(f.params) == 2 and (f.ptypes[1] == right or (f.ptypes[1] == DYN and comparison_boxable(right, classes)))
    return True


def comparison_effects(n: Node, receiver: str, aliases: list[str], different: list[str], own: dict[str, str], peer: dict[str, str], classes: dict[str, ClassInfo], length: bool, named: dict[str, bool]) -> bool:
    if n.kind == "cmpresult":
        return comparison_operations(n, receiver, aliases, different, own, peer, classes, length, named)
    return all(comparison_effects(k, receiver, aliases, different, own, peer, classes, length, named) for k in n.kids)


def comparison_operations(n: Node, receiver: str, aliases: list[str], different: list[str], own: dict[str, str], peer: dict[str, str], classes: dict[str, ClassInfo], length: bool, named: dict[str, bool]) -> bool:
    # Prove every actual operand pair, including chained comparisons. Unsupported
    # operations must not add a failed whole-program restart per boxed class.
    if receiver in aliases:
        return False  # an operand alias must not replace the receiver's layout
    if n.kind == "cmpresult":
        result = comparison_result(n)
        body = n.kids[0]
        if result is not n and (comparison_value(result, receiver, aliases, own, peer, classes, length) != "" or (result.kind == "name" and result.s in [receiver] + aliases)):
            body = mk("block", "", body.line, body.kids[:-1] + [mk("cmpvalue", "", result.line, [body.kids[-1].kids[0]])])
        return comparison_operations(body, receiver, aliases, different, own, peer, classes, length, named)
    if n.kind == "cmpvalue":
        value_node = comparison_result(n.kids[0])
        return (comparison_value(value_node, receiver, aliases, own, peer, classes, length) != "" or (value_node.kind == "name" and value_node.s in [receiver] + aliases)) and comparison_effects(n.kids[0], receiver, aliases, different, own, peer, classes, length, named)
    if n.kind == "def" and (n.s == receiver or any(p.s == receiver for p in n.kids[0].kids) or bind_count(n.kids[2].kids, receiver) > 0):
        return False  # a nested receiver binding has no proven field layout
    if n.kind == "def" and (n.s == "len" or any(p.s == "len" for p in n.kids[0].kids) or bind_count(n.kids[2].kids, "len") > 0):
        length = False
    if n.kind in ["assign", "cmpstore"] and len(n.kids) == 2:
        target = n.kids[0]
        if target.kind == "attr" and target.kids[0].kind == "name" and target.kids[0].s in aliases and target.s in different:
            actual = peer.get(target.s, "")
            value = comparison_value(n.kids[1], receiver, aliases, own, peer, classes, length)
            if is_union(actual) and value in umembers(actual):
                return comparison_effects(n.kids[1], receiver, aliases, different, own, peer, classes, length, named)
            if n.kind == "cmpstore" and ((is_list(actual) and is_list(value)) or (is_dict(actual) and is_dict(value)) or (is_set(actual) and is_set(value))):
                return comparison_effects(n.kids[1], receiver, aliases, different, own, peer, classes, length, named)
    if n.kind == "cmpinvalidargs":
        return comparison_value(n, receiver, aliases, own, peer, classes, length) == "!raises" and comparison_effects(n, receiver, aliases, different, own, peer, classes, length, named)
    if n.kind in ["binop", "unary", "index"] and comparison_value(n, receiver, aliases, own, peer, classes, length) == "!raises":
        return comparison_effects(n, receiver, aliases, different, own, peer, classes, length, named)
    if n.kind == "cmp":
        ts = [comparison_value(kid, receiver, aliases, own, peer, classes, length) for kid in n.kids]
        ops = n.s.split(",")
        if all(comparison_pair(ts[i], ts[i + 1], ops[i], classes, named) for i in range(len(ops))):
            return all(comparison_effects(k, receiver, aliases, different, own, peer, classes, length, named) for k in n.kids)
        if comparison_touches(n, aliases, different):
            return False  # a supported subexpression does not prove its consumer
    if length and n.kind == "call" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s == "len" and comparison_value(n, receiver, aliases, own, peer, classes, length) == "int":
        return comparison_effects(n.kids[1], receiver, aliases, different, own, peer, classes, length, named)
    if n.kind == "call" and len(n.kids) == 1 and n.kids[0].kind == "attr" and n.kids[0].s == "clear":
        t = comparison_value(n.kids[0].kids[0], receiver, aliases, own, peer, classes, length)
        if is_list(t) or is_dict(t) or is_set(t):
            return comparison_effects(n.kids[0].kids[0], receiver, aliases, different, own, peer, classes, length, named)
    if n.kind == "attr" and n.kids[0].kind == "name" and n.kids[0].s in aliases and n.s in different:
        return False
    return all(comparison_operations(kid, receiver, aliases, different, own, peer, classes, length, named) for kid in n.kids)


def comparison_touches(n: Node, aliases: list[str], fields: list[str]) -> bool:
    if n.kind == "attr" and n.kids[0].kind == "name" and n.kids[0].s in aliases and n.s in fields:
        return True
    return any(comparison_touches(kid, aliases, fields) for kid in n.kids)


def comparison_getter_read(n: Node, receiver: str, fields: dict[str, str]) -> str:
    return fields.get(n.s, "") if n.kind == "attr" and n.kids[0].kind == "name" and n.kids[0].s == receiver else ""


def comparison_getter_returns(n: Node, receiver: str, fields: dict[str, str], expected: str) -> bool:
    if n.kind in ["def", "class", "subclass", "lambda"]:
        return True  # their returns belong to a different function
    if n.kind == "yield":
        return False
    if n.kind == "return":
        return len(n.kids) == 1 and comparison_getter_read(n.kids[0], receiver, fields) == expected
    return all(comparison_getter_returns(kid, receiver, fields, expected) for kid in n.kids)


def comparison_properties(ci: ClassInfo) -> None:
    # Resolve only the missing-annotation diagnostic, after class field layouts
    # are known. Every return must read an existing field of the same type;
    # the final return excludes implicit None, and the receiver cannot rebind.
    fields = {a: ci.ftypes[a] for a in ci.ftypes if a not in ci.methods}
    for f in ci.methods.values():
        if f.prop and f.cls == ci.name and not f.gen and len(f.params) == 1 and (f.bad == f"property {f.name} needs a return annotation" or (f.generic and f.ret == "" and f.bad == "")):
            body = f.node.kids[2]
            if len(body.kids) > 0 and body.kids[-1].kind == "return" and len(body.kids[-1].kids) == 1 and bind_count(body.kids, f.params[0]) == 0:
                t = comparison_getter_read(body.kids[-1].kids[0], f.params[0], fields)
                if t != "" and t != NONEVAR and "?" not in t and comparison_getter_returns(body, f.params[0], fields, t):
                    f.ret = t
                    f.bad = ""


def comparison_property_type(self, ci: ClassInfo, name: str) -> str:
    # An opt-in getter uses the ordinary function inference path. Resolve only
    # a requested property's concrete receiver, without executing its body or
    # guessing from its syntax. The instance is shared with the eventual call;
    # its return need not be copied to the declaration (subclasses may differ).
    if name not in ci.methods:
        return ""
    f = ci.methods[name]
    if not f.prop or f.bad != "" or f.gen or len(f.params) != 1:
        return ""
    if f.ret != "":
        return f.ret
    if f.generic:
        return self.instance(f, [ci.name], []).ret
    return ""


def comparison_layout(ci: ClassInfo) -> dict[str, str]:
    # An annotated or proven property uses normal accessor lowering, never a field load.
    fields = {a: ci.ftypes[a] for a in ci.ftypes if a not in ci.methods}
    for a in ci.methods:
        f = ci.methods[a]
        if f.prop and f.ret != "" and f.bad == "" and len(f.params) == 1:
            fields[a] = f.ret
    return fields


def gen_xdecline(self, method: FnInfo, after: bool) -> None:
    # (dyn_xbody) around the helper's call of c's method, which may return NotImplemented
    # (may_decline): before it the variable that the return sets is cleared (decl_flag), and
    # after it the helper returns status 2 where it is set, as where c has no method, so that
    # the runtime asks the other operand's reflected method, then compares identity or raises
    # TypeError, as for objects that are no Any values (inherit_cmp)
    if not self.may_decline(method) or self.term:
        return
    if not after:
        self.mstore("bool", "false", self.decl_flag())
        return
    declined = self.label()
    answered = self.label()
    self.cbr(self.mload("bool", self.decl_flag()), declined, answered)
    self.place(declined)
    self.mstore("bool", "false", self.decl_flag())
    self.ret_(Val("2", "int"))
    self.place(answered)


def dyn_xown(self, c: str) -> list[str]:
    # the static types whose boxes the comparison methods of library class c take, or [] for
    # a class whose methods take any value. CPython's deque compares with deques, its bytearray
    # with bytearrays and bytes (which no box holds yet), its weak reference with weak references,
    # and its dict subclasses, which are lib/collections' mappings here (dict_class), with dicts
    # and one another, as their _dict_eq tests: each returns NotImplemented for any other value.
    # Its mappingproxy compares its dict with the other value, so it takes what a dict takes, and
    # those mappings take it; an object of another class then answers with its own method, which
    # is given the proxy here and the dict in CPython (lib/compatibility.md#types). lib's bodies
    # are written for those operands: for another one they read a field it lacks or call it, or
    # do not compile for an Any value
    if c == BYTEARRAYC:
        return [BYTEARRAYC, "bytes"]
    if dyn_xdeque_kin(self, c):
        return ["collections$deque"]
    if dyn_xlib(self, c, "_weakref$ReferenceType", "_pystachy_weakref.py"):
        return [self.tmpl_of(c)]
    if dyn_xmap(self, c):
        return ["dict[dyn,dyn]", "collections$defaultdict", "collections$OrderedDict", "collections$Counter", "_pystachy_mappingproxy$mappingproxy"]
    return []


def dyn_xlib(self, c: str, name: str, source: str) -> bool:
    # is c the class name of lib's file source, or a specialization of it
    if c not in self.classes:
        return False
    o = self.classes[c].origin if self.classes[c].origin != "" else c
    return o == name and lib_source(self.classes[o].node.line, self.libdir, source)


def dyn_xdeque(self, c: str) -> bool:
    # is c lib/collections' deque, or a specialization of it
    return dyn_xlib(self, c, "collections$deque", "collections/__init__.py")


def dyn_xdeque_base(self, c: str) -> bool:
    # does class c hold a deque's items: lib's deque (dyn_xdeque), or a program's subclass of it
    if c not in self.classes:
        return False
    x = c
    while x in self.classes and not dyn_xdeque(self, x):
        x = self.classes[x].base
    return x in self.classes


def dyn_xdeque_lib(self, c: str, m: str) -> bool:
    # does comparison method m of class c compare as lib's deque does: c holds a deque's items
    # (dyn_xdeque_base) and takes m from lib, as CPython's deque_richcompare serves a subclass
    # that does not define m. A method the program defines keeps its own cases
    if not dyn_xdeque_base(self, c):
        return False
    if dyn_xdeque(self, c):
        return True
    ms = self.classes[c].methods
    return m in ms and lib_source(ms[m].node.line, self.libdir, "collections/__init__.py")


def dyn_xdeque_kin(self, c: str) -> bool:
    # does class c take all six comparison methods from lib's deque (dyn_xdeque_lib), so that
    # each of them declines a value that is no deque (dyn_xown)
    return all(dyn_xdeque_lib(self, c, m) for m in XCMP)


def dyn_xmap(self, c: str) -> bool:
    # is c one of lib's mappings, whose == compares a dict's items: lib/collections' (dict_class)
    # or mappingproxy (types.MappingProxyType), or a specialization of one
    return self.dict_class(c) or dyn_xlib(self, c, "_pystachy_mappingproxy$mappingproxy", "_pystachy_mappingproxy.py")


def dyn_xkind(self, c: str, m: str) -> bool:
    # does dispatcher @dyn.cmp.<c>.<m> compare items: the == of lib's mappings, which dyn_xbody
    # asks for == and for != alone (dyn_xequal), or a comparison of lib's deque, != and orderings
    # included, which compares the first pair of items that differ by m itself (dyn_xwalk). A
    # mapping's ordering keeps the cases of its own body
    if m == "__eq__" and dyn_xmap(self, c):
        return True
    return m in XCMP and dyn_xdeque_lib(self, c, m)


def dyn_xreflect(self, x: Val, a: Val, m: str) -> None:
    # comparison m of object x of a program's deque subclass, which defines m, with lib's deque a:
    # x's method, as the runtime asks a reflected one (dobj: @o.x.<class>, its op + 10 that does not
    # decline at once, dyn_xdefer), and its status where it answers (0 or 1) or cannot compile
    # (3). Where it declines (2), the code that follows compares a's items with x's, as CPython's
    # deque_richcompare does then
    c = Ins("call", "int", f"@o.x.{x.t}")
    c.a = [Val(str(XCMP.index(m) + 11), "int"), x, self.dyn_box(a)]
    self.put(c, 1)
    status = Val(tmpname(c.r[0]), "int")
    answered = self.label()
    declined = self.label()
    self.cbr(self.num_cmp("==", status, Val("2", "int")).v, declined, answered)
    self.place(answered)
    self.ret_(status)
    self.place(declined)


def dyn_xdefers(self, c: str, m: str) -> bool:
    # does program class c, a subclass of a deque, define comparison method m itself, which lib's
    # deque asks first where c's object is on its right (dyn_xreflect)
    return dyn_xdeque_base(self, c) and not dyn_xdeque(self, c) and self.dyn_xmethod(c, m) and not dyn_xdeque_lib(self, c, m)


def dyn_xdefer(self, c: str, m: str, b: Val) -> None:
    # @o.x.<c>'s method m (dyn_xdefers) where the runtime asks it first, its object on the left: for
    # box b holding a deque of lib's own class, return 2 at once, so that the runtime asks that
    # deque's reflected method, which asks this one and then compares items (dyn_xreflect), and
    # this one runs once. A deque class boxed only after this helper is compiled has no test here:
    # this method then runs again before the items, only where it declined
    r = XREFLECT[m]
    ls = [k for k in self.classes if dyn_xdeque(self, k) and k in self.dyntypes and not self.derives(c, k) and dyn_xkind(self, k, r) and dyn_xpeer(self, k, c, r)]
    if len(ls) == 0:
        return
    t = Val(self.dyn_typeof(b), "dyntype")
    for k in ls:
        hit = self.label()
        go = self.label()
        self.cbr(self.ptr_cmp("==", t, Val(self.dyntypes[k], "dyntype")).v, hit, go)
        self.place(hit)
        self.ret_(Val("2", "int"))
        self.place(go)


def dyn_xitems(self, c: str, x: str) -> str:
    # the method or field of lib container c that gives the items which == of it and an object of
    # class x (or a dict, "") compares: a deque's list (_items(), whose type dyn_xpeer reads; its
    # items dyn_xwalk reads through the deque's iterator), a mapping's dict (_dict(), or
    # the field _mapping of a mappingproxy, which has no method that gives its dict: a program
    # holding the proxy must not reach it), or the counts of a Counter and another one that are
    # not zero (_counts()), else ""
    if dyn_xdeque_base(self, c):
        return "_items"
    if not dyn_xmap(self, c):
        return ""
    if not self.dict_class(c):
        return "_mapping"
    return "_counts" if self.tmpl_of(c) == "collections$Counter" and x != "" and self.tmpl_of(x) == self.tmpl_of(c) else "_dict"


def dyn_xtype(self, c: str, x: str) -> str:
    # the static type of those items, or "" where c has none
    name = dyn_xitems(self, c, x)
    if name in self.classes[c].methods:
        return self.classes[c].methods[name].ret
    return self.classes[c].ftypes.get(name, "")


def dyn_xread(self, v: Val, x: str) -> Val:
    # those items of lib container v (dyn_xitems). A dispatcher's code has no module, so the
    # field is read here as lib's own module reads it, not as a program's attribute (glue_field)
    name = dyn_xitems(self, v.t, x)
    if name in self.classes[v.t].methods:
        return self.expr(mk("call", "", self.line, [mk("attr", name, self.line, [self.vnode(v)])]), "")
    return self.getfield(v, self.field(v, name), name)


def dyn_xpair(self, a: str, b: str) -> bool:
    # does dyn_xsame compare values of static types a and b
    return a == b or self.wider(a, b) != "" or (self.ueq_type(a) and self.ueq_type(b)) or self.container_pair_type(a, b) or dyn_dict_pair(self, a, b)


def dyn_dict_pair(self, a: str, b: str) -> bool:
    # are a and b a dict of Any items and a typed dict whose items an Any value's dict can hold
    # (dyn_items_dict), a dict[str, C] of a class's objects: compared in place, item by item, each
    # in its own layout (dict_pair_eq)
    if (a == "dict[dyn,dyn]") == (b == "dict[dyn,dyn]"):
        return False
    return dyn_items_dict(self, self.rec_type(b if a == "dict[dyn,dyn]" else a))


def dyn_xsame(self, a: Val, b: Val) -> Val:
    # a == b of two lists or two dicts that dyn_xpair takes, each item read in its own layout, as
    # the code of a module that opts in to dynamic Any compares them (cmp2). A dispatcher's code
    # has no module, so the comparison of two layouts with no common one is chosen here
    if a.t != b.t and self.wider(a.t, b.t) == "" and not (self.ueq_type(a.t) and self.ueq_type(b.t)):
        return self.container_pair_eq("==", a, b)
    return self.cmp2("==", a, b)


def dyn_xpeer(self, c: str, x: str, m: str) -> bool:
    # does comparison m (dyn_xkind) of lib's deque or mapping c have a case for an object of boxed
    # class x: another of its kind (dyn_xown) with another layout, a deque of other items, whose
    # items dyn_xwalk compares with c's, or a mapping of another class or of other items, whose
    # items dyn_xequal compares with c's
    if dyn_xdeque_base(self, c) != dyn_xdeque_base(self, x) or dyn_xmap(self, c) != dyn_xmap(self, x):
        return False
    a = dyn_xtype(self, c, x)
    b = dyn_xtype(self, x, c)
    return a != "" and b != "" and (m not in ["__eq__", "__ne__"] or dyn_xpair(self, a, b))


def dyn_xcall(self, v: Val, name: str) -> Val:
    # v.name() of lib's deque or its iterator, called as lib's module calls it
    line = self.line
    return self.expr(mk("call", "", line, [mk("attr", name, line, [self.vnode(v)])]), "")


def dyn_xwalk(self, a: Val, b: Val, m: str) -> Val:
    # comparison m of deque a and another deque b (dyn_xpeer), as CPython's deque_richcompare and
    # lib's deque (deque._differ) make it: each deque is read through its iterator (deque._reader(),
    # whose _more() raises RuntimeError where an item's method mutated it), up to the first pair of
    # items that differ by == (identity first, as a list's search compares one item), which m then
    # compares itself, each item's box as Any values compare (!= by the items' __ne__); else the
    # lengths decide. == and != of deques of other lengths compare no items. Items that no box
    # holds (a typed list of ints and one of floats, say) are compared in their own layouts
    # instead: each pair as two lists of one item each (identity first), as dyn_xsame compares
    # the lists dyn_xpair takes, and the pair that differs as a dispatcher's code compares two
    # layouts (dyn_pairs). (Their orderings have no such case: a failed one stays unsupported)
    ph = Ins("phi", "bool", "")
    end = self.label()
    its = [dyn_xcall(self, v, "_reader") for v in [a, b]]
    if m in ["__eq__", "__ne__"]:
        sizes = [dyn_xcall(self, v, "_sized") for v in [a, b]]
        walk = self.label()
        self.incoming(ph, "false" if m == "__eq__" else "true", self.cur)
        self.cbr(self.num_cmp("==", sizes[0], sizes[1]).v, walk, end)
        self.place(walk)
    head = self.label()
    body = self.label()
    differ = self.label()
    ended = self.label()
    self.br(head)
    self.place(head)
    more = [dyn_xcall(self, it, "_more") for it in its]  # (a first, as CPython reads them)
    self.cbr(self.scalar("and", [more[0], more[1]]), body, ended)
    self.place(body)
    items = [dyn_xcall(self, it, "__next__") for it in its]
    boxed = self.dyn_boxable(items[0].t) == "" and self.dyn_boxable(items[1].t) == ""
    if boxed:
        items = [self.dyn_box(v) for v in items]
        one = Val(self.rt("pys_list_new", "ptr", ["i64 0"], t="list[dyn]"), "list[dyn]")
        self.list_store(one, items[0], "append")
        self.cbr(self.cmp2("in", items[1], one).v, head, differ)
    else:
        ones: list[Val] = []
        for v in items:
            lt = f"list[{v.t}]"
            ones.append(Val(self.rt("pys_list_new", "ptr", ["i64 0"], t=lt), lt))
            self.list_store(ones[-1], v, "append")
        self.cbr(dyn_xsame(self, ones[0], ones[1]).v, head, differ)
    self.place(differ)
    differs = self.cmp2(XOPS[XCMP.index(m)], items[0], items[1])
    if not self.term:
        # (an ordering of two items of classes that do not define it raises TypeError here)
        self.incoming(ph, differs.v, self.cur)
        self.br(end)
    self.place(ended)
    # (where a deque ended: <, a's ended and b's has more; <=, a's ended; >, a's has more; >=,
    # b's ended; ==, both ended; !=, one has more)
    less = [Val(self.scalar("xor", [v, Val("true", "bool")]), "bool") for v in more]
    rest = {"__eq__": Val(self.scalar("and", [less[0], less[1]]), "bool"), "__ne__": Val(self.scalar("or", [more[0], more[1]]), "bool"),
            "__lt__": more[1], "__le__": less[0], "__gt__": more[0], "__ge__": less[1]}[m]
    self.incoming(ph, rest.v, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), "bool")


def dyn_xequal(self, a: Val, b: Val) -> Val:
    # a == b of lib's mapping a and b, another of its kind (dyn_xpeer) or a dict's payload
    # (dyn_xdict): CPython's dict subclasses, the mappings here, are equal where their items are,
    # in any order, as dict's own method answers after theirs return NotImplemented. Two
    # OrderedDicts also have their keys in one order, and two Counters the same counts, a missing
    # one being zero. lib's methods say the same in typed code (_dict_eq, OrderedDict.__eq__ and
    # Counter.__eq__), but are not compiled for an Any operand: they would call its _dict(), whose
    # typed result no box holds, and a class that the program boxes later would add its case to
    # that call's dispatcher. Here each object's items are read as they are, by the method or
    # field its class has (dyn_xread). (Deques: dyn_xwalk)
    line = self.line
    x = dyn_xread(self, a, "" if is_dict(b.t) else b.t)
    y = b if is_dict(b.t) else dyn_xread(self, b, a.t)
    same = dyn_xsame(self, x, y)
    if is_dict(b.t) or self.tmpl_of(a.t) != "collections$OrderedDict" or self.tmpl_of(b.t) != "collections$OrderedDict":
        return same
    ordered = self.label()
    end = self.label()
    ph = Ins("phi", "bool", "")
    self.incoming(ph, "false", self.cur)
    self.cbr(same.v, ordered, end)
    self.place(ordered)
    keys = [self.expr(mk("call", "", line, [mk("attr", "keys", line, [self.vnode(v)])]), "") for v in [a, b]]
    self.incoming(ph, dyn_xsame(self, keys[0], keys[1]).v, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), "bool")


def dyn_xpeers(self, c: str, m: str, a: Val, b: Val, inv: bool) -> None:
    # return what dispatcher @dyn.cmp.<c>.<m> answers for object a of class c and box b: the
    # status of c's method m for b's concrete class, behind exact DynType guards, or of != where
    # inv inverts an answer of ==
    f = self.dyn_dispatcher(f"cmp.{c}.{m}", [DYN, c], "int", m)
    result = self.dyn_call(f, [b, a])
    if inv:
        flip = Val(self.scalar("xor", [result, Val("1", "int")]), "int")
        result = Val(self.select(self.num_cmp("<", result, Val("2", "int")).v, flip, result), "int")
    self.ret_(result)


def dyn_xdeque_guard(self, c: str, own: list[str], m: str, b: Val) -> None:
    # where deque subclass c defines some comparison methods (no dyn_xown guard for its class),
    # method m that it takes from lib still declines box b that holds no deque, None included,
    # before anything calls it: CPython's deque_richcompare returns NotImplemented for it
    if len(own) > 0 or not dyn_xdeque_lib(self, c, m) or dyn_xdeque(self, c):
        return
    go = self.label()
    decline = self.label()
    self.cbr(self.dyn_test(b, ["collections$deque"]), go, decline)
    self.place(decline)
    self.ret_(Val("2", "int"))
    self.place(go)


def dyn_xdict(self, a: Val, b: Val) -> None:
    # dispatcher @dyn.cmp's case (dyn_xkind) for lib mapping a and a box b that holds a dict: the
    # items of a's dict and b's (dyn_xequal). A dict whose items have no comparison with a's
    # (dyn_xpair) stays unsupported, as one whose comparison does not compile. A deque takes no
    # dict: no case
    if not dyn_xmap(self, a.t):
        return
    hit = self.label()
    miss = self.label()
    self.cbr(self.dyn_test(b, ["dict[dyn,dyn]"]), hit, miss)
    self.place(hit)
    attempt = f"{a.t}.__eq__:concrete:dict[dyn,dyn]"
    items = dyn_xtype(self, a.t, "")
    if self.is_declined(attempt) or items == "" or not dyn_xpair(self, items, "dict[dyn,dyn]"):
        self.ret_(Val("3", "int"))
    else:
        xouter = self.xtry
        self.xtry = attempt
        same = dyn_xequal(self, a, self.dyn_payload(b, "dict[dyn,dyn]"))
        dyn_xtry_end(self, xouter)
        self.ret_(Val(self.select(same.v, Val("1", "int"), Val("0", "int")), "int"))
    self.place(miss)


def gen_dyn_xbody(self, c: str) -> None:
    # the body of @o.x.<class> (dyn_xhelper): c's own method, which takes b as its parameter's type
    # takes an Any value; != is not == where c has no __ne__, as object.__ne__ inverts __eq__. A
    # concrete annotation keeps its ordinary method for a matching operand. For another value,
    # specialize the same body with an Any parameter: Python annotations do not decline rich
    # comparisons. If that body cannot compile, try guarded concrete class adapters before
    # returning the unsupported status (3) for bodies that still cannot compile.
    # The two attempts have separate restart keys, so failure of the dynamic body cannot remove
    # a supported typed call. A NamedTuple without the method (!= also where it defines __eq__:
    # tuple's __ne__) compares its fields with a tuple, as tuple's methods do, which decline any
    # other value
    line = self.line
    op = self.read(mk("name", "op", line, []))
    a = self.read(mk("name", "a", line, []))
    b = self.read(mk("name", "b", line, []))
    nt = c in self.nts
    if c == COMPLEXC or c == RANGEC:
        # (lib's complex compares with numbers only, and its range with ranges: CPython's return
        # NotImplemented for any other value, whose own method then answers, as 2 lets
        # pys_dyn_eq's dobj(b, a) do)
        mine = self.dyn_test(b, ["int", "float", "bool", COMPLEXC] if c == COMPLEXC else [RANGEC])
        cgo = self.label()
        cdecline = self.label()
        self.cbr(mine, cgo, cdecline)
        self.place(cdecline)
        self.ret_(Val("2", "int"))
        self.place(cgo)
    own = dyn_xown(self, c)
    if len(own) > 0:
        # (lib's containers compare with their own kinds, dyn_xown: CPython's return
        # NotImplemented for any other value, as complex's does above)
        ogo = self.label()
        odecline = self.label()
        self.cbr(self.dyn_test(b, own), ogo, odecline)
        self.place(odecline)
        self.ret_(Val("2", "int"))
        self.place(ogo)
    for k in range(len(XCMP)):
        m = XCMP[k]
        inv = False
        if not self.dyn_xmethod(c, m) and k == 1 and self.dyn_xmethod(c, "__eq__") and not nt:
            m = "__eq__"
            inv = True
        if not self.dyn_xmethod(c, m) and not nt:
            continue
        hit = self.label()
        nxt = self.label()
        if m == XCMP[k] and dyn_xdefers(self, c, m):
            # (a deque subclass's own method, which lib's deque asks with op + 10 (dyn_xreflect),
            # and which the runtime's op declines at once for such a deque, dyn_xdefer)
            asked = self.label()
            mine = self.label()
            self.cbr(self.num_cmp("==", op, Val(str(k + 11), "int")).v, hit, asked)
            self.place(asked)
            self.cbr(self.num_cmp("==", op, Val(str(k + 1), "int")).v, mine, nxt)
            self.place(mine)
            dyn_xdefer(self, c, m, b)
            self.br(hit)
        else:
            self.cbr(self.num_cmp("==", op, Val(str(k + 1), "int")).v, hit, nxt)
        self.place(hit)
        if self.dyn_xmethod(c, m):
            method = self.classes[c].methods[m]
            if method.bad != "":
                self.ret_(Val("3", "int"))
                self.place(nxt)
                continue
            dyn_xdeque_guard(self, c, own, m, b)
            ps = method.ptypes
            adapt = len(ps) == 2 and ps[1] != "" and ps[1] != DYN and method.deco == ""
            takes = self.dyn_isa(b, ps[1]) if adapt else ""
            if takes != "" and takes != "false":
                run = self.label()
                dynamic = self.label()
                self.cbr(takes, run, dynamic)
                self.place(run)
                if self.is_declined(f"{c}.{m}"):
                    self.ret_(Val("3", "int"))
                else:
                    xouter = self.xtry
                    self.xtry = f"{c}.{m}"
                    self.xdecline(method, False)
                    r = self.truth(self.expr(mk("call", "", line, [mk("attr", m, line, [self.vnode(a)]), self.vnode(b)]), ""))
                    dyn_xtry_end(self, xouter)
                    self.xdecline(method, True)
                    if inv:
                        r = self.scalar("xor", [Val(r, "bool"), Val("true", "bool")])
                    if not self.term:
                        self.ret_(Val(self.select(r, Val("1", "int"), Val("0", "int")), "int"))
                self.place(dynamic)
            key = f"{c}.{m}" + (":dynamic" if adapt else "")
            if k < 2 and dyn_xmap(self, c):
                # (lib's mapping and another of its kind, which the guard above let through:
                # their items, by the cases of dyn_xpeer and dyn_xdict, and not the method's body
                # for an Any operand, see dyn_xequal. Their != inverts ==, as their __ne__
                # methods do)
                dyn_xpeers(self, c, "__eq__", a, b, k == 1)
                self.place(nxt)
                continue
            if dyn_xkind(self, c, m):
                # (a deque's comparison with another deque, which the guard above let through:
                # their items, by the cases of dyn_xpeer, see dyn_xwalk. != compares them by !=,
                # and a deque subclass's own method keeps its body)
                dyn_xpeers(self, c, m, a, b, False)
                self.place(nxt)
                continue
            if self.is_declined(key):
                rebound = f"{c}.{m}:discarded-operand"
                if len(ps) == 2 and method.deco == "" and not self.is_declined(rebound) and comparison_discards_operand(method.node.kids[2], method.params[0], method.params[1]):
                    xouter = self.xtry
                    self.xtry = rebound
                    concrete = self.instance(method, [c, c], [])
                    condition = self.truth(self.call_fn(concrete, [a, a], [], direct=True))
                    dyn_xtry_end(self, xouter)
                    if inv:
                        condition = self.scalar("xor", [Val(condition, "bool"), Val("true", "bool")])
                    self.ret_(Val(self.select(condition, Val("1", "int"), Val("0", "int")), "int"))
                    self.place(nxt)
                    continue
                fields: list[str] = []
                canonical = ps[1] if len(ps) == 2 and ps[1] in self.classes else c
                shape = f"{c}.{m}:concrete-shape"
                supported = len(ps) == 2 and method.deco == "" and not self.is_declined(shape)
                if supported:
                    proof = comparison_project(method.node.kids[2], method.params[0], method.params[1], self.funcs, self.gtypes)
                    supported = comparison_fields(proof, method.params[1], fields) and len(fields) > 0
                if supported:
                    layout = comparison_layout(self.classes[canonical])
                    for field in fields:
                        if field not in layout:
                            inferred = comparison_property_type(self, self.classes[canonical], field)
                            if inferred != "":
                                layout[field] = inferred
                    supported = all(a in layout for a in fields)
                if supported:
                    # A typed field (notably a list's storage) cannot become Any. Retry
                    # the original body against the guarded concrete class instead of
                    # losing its effects. Establish the canonical field-typed body once;
                    # unsupported field types never trigger whole-program retries.
                    xouter = self.xtry
                    self.xtry = shape
                    self.instance(method, [c, canonical], [])
                    dyn_xtry_end(self, xouter)
                    dyn_xpeers(self, c, m, a, b, inv)
                else:
                    self.ret_(Val("3", "int"))
                self.place(nxt)
                continue
            xouter = self.xtry
            self.xtry = key
            declining = method
            self.xdecline(declining, False)
            if adapt:
                method = self.instance(method, [c, DYN], [])
                r = self.truth(self.call_fn(method, [a, b], [], direct=True))
            else:
                r = self.truth(self.expr(mk("call", "", line, [mk("attr", m, line, [self.vnode(a)]), self.vnode(b)]), ""))
            dyn_xtry_end(self, xouter)
            self.xdecline(declining, True)
            if inv:
                r = self.scalar("xor", [Val(r, "bool"), Val("true", "bool")])
            if not self.term:
                self.ret_(Val(self.select(r, Val("1", "int"), Val("0", "int")), "int"))
        else:
            # (a tuple, or another NamedTuple class's object, which tuple's method takes as the tuple
            # of its fields, whatever methods its class defines: dyn_nt_tuple)
            peer = dyn_nt_tuple(self, b, "")
            tup = self.label()
            other = self.label()
            self.cbr(self.dyn_test(peer, ["vtuple[dyn]"]), tup, other)
            self.place(tup)
            same = self.cmp2(XOPS[k], self.ntup(a, True), peer)
            self.ret_(Val(self.select(same.v, Val("1", "int"), Val("0", "int")), "int"))
            self.place(other)
            self.ret_(Val("2", "int"))
        self.place(nxt)
    self.ret_(Val("2", "int"))


def gen_dyn_box(self, v: Val) -> Val:
    # A source-level conversion to Any. Check it even when the value already has
    # a companion box, before reusing it or boxing the members of a compound value.
    if self.drying == 0 and not self.curfn.synthetic and static_file(self.line // LINES) and self.rec_type(v.t) != DYN:
        self.err(f"{STATICMOD}: a value of type {typestr(v.t)} would be boxed as one here (what takes it is annotated Any, in a module that opts in to dynamic Any)")
    return self.dyn_id_box(v)


def gen_dyn_id_box(self, v: Val) -> Val:
    # Numeric identity bookkeeping needs the same object as a conversion to Any,
    # even in a static module. Its companion is invisible to the source program.
    if len(MULTIRUN) > 0:
        self.multirun_keep(v.t, DYN)  # (an object of a class of a function that may run more than once, as Any: Gen.multirun_of)
    t = self.rec_type(v.t)
    if t == BIG:
        return box_big(self, v)
    if t == DYN:
        return v
    builtin_class = self.refl_builtin_class(t)
    if builtin_class != "":
        return self.refl_class_value(builtin_class)
    if is_clsval(unopt(t)):
        return self.class_value_box(v)
    if t == "None" or t == NONEVAR or (is_opt(t) and v.v == "null"):
        # A known None can have its parameter's optional type after coercion. Do not
        # emit a union tag or payload read of literal null, even in a dead branch.
        return Val(self.rtdata("pys_dyn_none_box"), DYN)
    if t == "bool":
        return Val(self.select(v.v, Val(self.rtdata("pys_dyn_true_box"), DYN), Val(self.rtdata("pys_dyn_false_box"), DYN)), DYN)
    if numeric_identity(t) and v.idfrom != "":
        return Val(v.idfrom, DYN)  # (the Any value's object it was read from: dyn_unbox, dyn_narrowed)
    exact = v.idexact and v.idslot != ""
    if (t == "int" or t == "float") and v.idslot.startswith("%") and ".box." in v.idslot:
        name = v.idslot[1:v.idslot.rfind(".box.")]
        exact = exact or (self.idbox.get(name, "") == v.idslot and self.ltype.get(name, "") == t and self.idstores.get(v.idslot, 0) == v.idgen)
    if (t == "int" or t == "float") and exact:
        # A current private local or a caller-owned result slot contains null or
        # exactly this object's box. The result slot is reset before each call;
        # after the call only lazy boxing writes it. Reload for earlier aliases.
        # Selected/narrowed storage and reads across rebinding keep the checks below.
        b = self.mem_load(Val(v.idslot, "&" + DYN))
        box = self.rt("pys_dyn_int_box", "ptr", [f"i64 {v.v}", f"ptr {b.v}"]) if t == "int" else self.rt("pys_dyn_float_box", "ptr", [f"double {v.v}", f"ptr {b.v}"])
        self.mem_store(Val(v.idslot, "&" + DYN), Val(box, DYN))
        return Val(box, DYN)
    if (t == "int" or t == "float") and v.idslot != "":
        # a variable's value: the box of its object (dyn_id_held), where that holds this value of
        # this type, else a new box, which the binding keeps (idbox) where it has none and has not
        # changed since the read, so that each crossing of one binding into Any gives one object,
        # as CPython's name holds one (#797)
        kept = self.idstores.get(v.idslot, 0) == v.idgen
        live = "true" if kept else "false"
        if not kept and v.idcounter != "":
            live = self.num_cmp("==", self.mem_load(Val(v.idcounter, "&int")), Val(v.idversion, "int")).v
        b = self.dyn_id_held(v)
        chk = self.label()
        hit = self.label()
        miss = self.label()
        end = self.label()
        self.cbr(self.ptr_cmp("!=", b, Val("null", DYN)).v, chk, miss)
        self.place(chk)
        typ = Val(self.rtdata("pys_dyntype_int" if t == "int" else "pys_dyntype_float"), "dyntype")
        st = self.ptr_cmp("==", Val(self.dyn_typeof(b), "dyntype"), typ).v
        sp = self.num_cmp("==", self.dyn_raw(b), self.slot_word(v)).v
        self.cbr(self.scalar("and", [Val(st, "bool"), Val(sp, "bool")]), hit, miss)
        self.place(hit)
        self.br(end)
        self.place(miss)
        nb = self.rt("pys_dyn_int", "ptr", [f"i64 {v.v}"]) if t == "int" else self.rt("pys_dyn_float", "ptr", [f"double {v.v}"])
        ph = Ins("phi", DYN, "")
        self.incoming(ph, b.v, hit)
        self.incoming(ph, nb, self.cur)
        if kept or v.idcounter != "":
            # (not over a box: that is another object's, as where a call has given a module
            # variable a new binding since the read)
            keep = self.label()
            empty = self.ptr_cmp("==", b, Val("null", DYN)).v
            self.cbr(self.scalar("and", [Val(empty, "bool"), Val(live, "bool")]), keep, end)
            self.place(keep)
            self.mem_store(Val(v.idslot, "&" + DYN), Val(nb, DYN))
            self.incoming(ph, nb, keep)
        self.br(end)
        self.place(end)
        return Val(self.phi(ph), DYN)
    if t == "int" and v.lit and (int(v.v) < -5 or int(v.v) > 256):
        # an int literal's box is a constant, one per value in each module (its functions' code
        # included), as a module's equal constants are one object in CPython, and another module's
        # another: a is b where both hold 1000, which identity tells apart (dyn_identity). Not a
        # value only the compiler knows (struct.calcsize("300x")), which CPython computes
        g = "@dbi." + self.curfn.mod + "$" + v.v.replace("-", "m")
        if g not in self.dynboxes:
            self.dynboxes[g] = True
            d = Data("dynint", g)
            d.refs = [self.rtdata("pys_dyntype_int")]
            d.items = [Val(v.v, "int")]
            self.consts.append(d)
        return Val(g, DYN)
    if t == "int":
        return Val(self.rt("pys_dyn_int", "ptr", [f"i64 {v.v}"]), DYN)
    if t == "float" and v.lit:
        # As with int literals, equal constants in one compiled module share an object.
        # Key by exact IEEE bits: 0.0 and -0.0 are distinct constants, while 1.5 and 15e-1
        # share one. A computed float (including NaN) is not a literal and stays a new box.
        g = "@dbf." + self.curfn.mod + "$" + float_slot(v.v).replace("-", "m")
        if g not in self.dynboxes:
            self.dynboxes[g] = True
            d = Data("dynfloat", g)
            d.refs = [self.rtdata("pys_dyntype_float")]
            d.items = [Val(v.v, "float")]
            self.consts.append(d)
        return Val(g, DYN)
    if t == "float":
        return Val(self.rt("pys_dyn_float", "ptr", [f"double {v.v}"]), DYN)
    if t == "str" and v.v.startswith("@s."):
        # a str constant's box is a constant too, one per constant, as a str is its payload's
        # object: so a literal key of a dict[str, Any], whose keys are boxes (#777), allocates
        # nothing, and is the very box that a display or a store of that literal put there
        g = "@dbs." + v.v[3:]
        if g not in self.dynboxes:
            self.dynboxes[g] = True
            d = Data("dynbox", g)
            d.refs = [self.dyn_type("str"), v.v]
            self.consts.append(d)
        return Val(g, DYN)
    if t == EMPTYFS:
        # frozenset() that nothing typed: an empty frozenset of Any values (coerce), whose table
        # hashes its elements as Python's
        return self.dyn_box(self.coerce(v, "frozenset[dyn]"))
    why = self.dyn_boxable(t)
    if why != "":
        self.err(why)
    if is_union(unopt(t)):
        return self.dyn_union_box(Val(v.v, t).identity(v))
    if is_opt(t):
        # None or the value's box
        end = self.label()
        some = self.label()
        start = self.cur
        self.cbr(self.ptr_cmp("==", v, Val("null", "None")).v, end, some)
        self.place(some)
        b = self.dyn_id_box(self.deref(v))
        got = self.cur
        self.br(end)
        self.place(end)
        ph = Ins("phi", DYN, "")
        self.incoming(ph, self.rtdata("pys_dyn_none_box"), start)
        self.incoming(ph, b.v, got)
        return Val(self.phi(ph), DYN)
    if is_tuple(t):
        # a tuple of boxes, made of its items (a tuple cannot change: only its identity differs)
        items = [self.dyn_box(self.tget(v, i)) for i in range(len(targs(t)))]
        raw = self.tuple_(items) if len(items) > 0 else Val("null", "None")
        tv = self.rt("pys_vtuple_from", "ptr", [f"ptr {raw.v}", f"i64 {len(items)}"])
        return self.dyn_box(Val(tv, "vtuple[dyn]"))
    if is_vtuple(t) and t != "vtuple[dyn]":
        self.err(f"a {typestr(t)} as an Any value is not supported yet")
    if t in self.classes and self.classes[t].tag > 0:
        return Val(self.rt("pys_dyn_ref", "ptr", [f"ptr {self.dyn_tagged_type(v)}", f"ptr {v.v}"]), DYN)
    if is_fn(t) or is_callable(t):
        return self.dyn_fn_box(v)
    return Val(self.rt("pys_dyn_ref", "ptr", [f"ptr {self.dyn_type(t)}", f"ptr {v.v}"]), DYN)


def box_big(self, v: Val) -> Val:
    # Both representations use the binding's original Any box. Small integers
    # retain their cache/literal path; wide integers keep a scanned Mpz payload.
    if v.idfrom != "":
        return Val(v.idfrom, DYN)
    small = self.label()
    wide = self.label()
    end = self.label()
    ph = Ins("phi", DYN, "")
    self.cbr(self.big_fits([v]), small, wide)
    self.place(small)
    b = self.dyn_id_box(self.big_lo(v).identity(v))
    self.incoming(ph, b.v, self.cur)
    self.br(end)
    self.place(wide)
    if v.idslot == "":
        box = self.rt("pys_dyn_big", "ptr", ["i64 0", f"ptr {self.big_hi(v).v}"])
    else:
        held = self.dyn_id_held(v)
        check = self.label()
        hit = self.label()
        miss = self.label()
        done = self.label()
        wp = Ins("phi", DYN, "")
        # The companion is an object's provenance, not a value cache. A delayed
        # read can reuse only its snapshot or a still-live binding's new box.
        self.cbr(self.ptr_cmp("!=", held, Val("null", DYN)).v, check, miss)
        self.place(check)
        kind = self.ptr_cmp("==", Val(self.dyn_typeof(held), "dyntype"), Val(self.rtdata("pys_dyntype_bigint"), "dyntype"))
        payload = self.num_cmp("==", self.dyn_raw(held), Val(self.scalar_cast("ptrtoint", self.big_hi(v), "int"), "int"))
        self.cbr(self.scalar("and", [kind, payload]), hit, miss)
        self.place(hit)
        self.incoming(wp, held.v, self.cur)
        self.br(done)
        self.place(miss)
        made = self.rt("pys_dyn_big", "ptr", ["i64 0", f"ptr {self.big_hi(v).v}"])
        self.incoming(wp, made, self.cur)
        live = "true" if self.idstores.get(v.idslot, 0) == v.idgen else "false"
        if live == "false" and v.idcounter != "":
            live = self.num_cmp("==", self.mem_load(Val(v.idcounter, "&int")), Val(v.idversion, "int")).v
        if live != "false":
            keep = self.label()
            self.cbr(live, keep, done)
            self.place(keep)
            self.mem_store(Val(v.idslot, "&" + DYN), Val(made, DYN))
            self.incoming(wp, made, self.cur)
        self.br(done)
        self.place(done)
        box = self.phi(wp)
    self.incoming(ph, box, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), DYN)


def gen_dyn_id_store(self, slot: str, v: Val, t: str) -> None:
    # the box that an int or float variable's binding has as an Any value, where store_name gives
    # it v (its box slot, idbox): the box of the Any value it unboxes, the box of the binding it
    # copies, a numeric literal's constant box, else none yet, a new object that its first crossing
    # boxes (dyn_box). A copy must give both bindings a box now: copying a null lazy slot would
    # let their later crossings create two objects for one Python value.
    if v.idslot == slot and self.idstores.get(slot, 0) == v.idgen:
        return  # (x = x, x := x: the binding's own object, read with no store since, is no new binding)
    b = "null"
    if v.t == DYN or v.t == DYNINT:
        b = v.v
    elif v.idfrom != "":
        b = v.idfrom
    elif v.idslot != "":
        # A closed numeric body cannot observe an internal alias and returns at most
        # one object. Its copies may carry nullable provenance until that return;
        # ordinary bodies must materialize the shared object before copying it. A
        # call's private result slot that a lone assignment stores (IFn.build.idmove) is
        # no alias: the store takes its object, boxed or not, as a return does.
        moved = (self.fn.build.idmove and v.idexact and ".box." not in v.idslot) or (self.fn.build.idpass and ".box." in v.idslot)
        b = self.dyn_id_held(v).v if self.fn.build.numeric_only or moved else self.dyn_id_box(v).v
    elif v.lit and (v.t == unopt(t) or (v.t == "int" and unopt(t) == BIG) or (is_union(unopt(t)) and v.t in umembers(unopt(t)))) and (v.t == "float" or (v.t == "int" and (int(v.v) < -5 or int(v.v) > 256))):
        # store_name can retain t until a pending type join restarts compilation to widen
        # it. A provisional int slot may receive a float literal: its LLVM hex bits
        # must not be parsed as an int or given the provisional destination's identity.
        b = self.dyn_id_box(v).v
    if b == "null" and slot.startswith("@g.") and slot[3:-4] in self.intglobals:
        # Proven single-binding integer globals have their cached/literal box at
        # initialization. Mutable globals retain lazy boxing and snapshot reads.
        b = self.dyn_id_box(v).v
    step = "1"
    if slot.startswith("%") and ".box." in slot and b != "null":
        # Boxing a conditional or alias copy may reveal the destination's own object.
        # Keep its generation so earlier unboxed reads can find that newly made box.
        # Compare objects, not payloads: equal replacements must still retire reads.
        old = self.mem_load(Val(slot, "&" + DYN))
        same = self.ptr_cmp("==", old, Val(b, DYN))
        bound = self.ptr_cmp("!=", old, Val("null", DYN))
        step = self.select(self.scalar("and", [same, bound]), Val("0", "int"), Val("1", "int"))
    self.mem_store(Val(slot, "&" + DYN), Val(b, DYN))
    self.idstores[slot] = self.idstores.get(slot, 0) + 1
    if slot.startswith("%") and ".box." in slot:
        counter = Val(slot.replace(".box.", ".boxgen."), "&int")
        # Machine add deliberately wraps, without signed-overflow flags. A local read
        # can survive only the finite stores in its expression, not 2**64 rebindings.
        serial = self.scalar("add", [self.mem_load(counter), Val(step, "int")])
        self.mem_store(counter, Val(serial, "int"))


def gen_dyn_id_fresh(self, v: Val) -> bool:
    # is v an int or float that no binding holds as its object: computed (arithmetic, a
    # conversion, a builtin's result, an item of typed storage without identity slots), not a
    # variable's, field's or list item's object, an Any value's or a literal's. Its first
    # crossing into Any makes its box, so a call passes it with a null companion (dyn_id_arg)
    t = self.rec_type(v.t)
    return (t == "int" or t == BIG or t == "float") and not v.lit and v.idfrom == "" and v.idslot == ""


def gen_dyn_id_arg(self, v: Val) -> Val:
    # the companion box a call passes with numeric argument v (identity_abi): null for a new
    # number (dyn_id_fresh), which the callee boxes where it crosses into Any, else its box
    if self.dyn_id_fresh(v):
        return Val("null", DYN)
    return self.dyn_id_box(v)


def gen_dyn_id_read(self, v: Val, slot: str) -> None:
    # v, read from an int or float variable whose box slot is slot (idbox): it keeps the slot, the
    # box the slot holds now, which is v's object as an Any value, and the stores into the slot so
    # far (dyn_id_held). What it stores is that snapshot, in the box slot of the variable or field
    # it read, which no attribute path or variable is: it voids no narrowed path's facts
    # (unions.py), as a field's load does not where the read is a path's (expressions.py)
    pcall = self.pcall
    mark = self.path_mark()
    id_snapshot(self, v, slot)
    self.path_undo(mark, [], [])
    self.pcall = pcall


def id_snapshot(self, v: Val, slot: str) -> None:
    # (dyn_id_read's work)
    local = slot.startswith("%") and ".box." in slot
    if self.fn.build.scalar_reads:
        # A proven scalar arithmetic consumer uses only the payload. Its subtree has
        # no stores or user calls, so it cannot publish an alias or observe this object.
        # Ordinary reads still snapshot, and every store still updates its box.
        return
    v.idslot = slot
    v.idheld = self.mem_load(Val(slot, "&" + DYN)).v
    v.idgen = self.idstores.get(slot, 0)
    if local:
        v.idcounter = slot.replace(".box.", ".boxgen.")
        v.idversion = self.mem_load(Val(v.idcounter, "&int")).v
    if slot.startswith("@g.") and slot[3:-4] in self.intglobals:
        # module_ints excludes rebinding/deletion across the whole import graph.
        # Initialization guards precede this read; dyn_id_store made its box ready.
        v.idfrom = v.idheld
        v.idslot = ""
    elif not local and self.fn.build.iddefer and (v.t == "int" or v.t == "float") and v.t == self.ret:
        # a read of return x or o.x's value (FnBuild.iddefer), of the function's return type,
        # whose object only the result holds. A caller that only computes with the result passes
        # a buffer holding None's box, which no number has (gen_call_fn's quietret): this read
        # then makes no snapshot (as the next branch does), since nothing can observe its object,
        # and leaves it to the next read that needs one. Each read decides so for itself, as those
        # of a dispatch on the receiver's class, whose results join, do
        start = self.cur
        give = self.label()
        end = self.label()
        quiet = self.ptr_cmp("==", self.mem_load(Val("%idret", "&" + DYN)), Val(self.rtdata("pys_dyn_none_box"), DYN)).v
        self.cbr(quiet, end, give)
        self.place(give)
        box = self.rt("pys_dyn_int_box", "ptr", [f"i64 {v.v}", f"ptr {v.idheld}"]) if v.t == "int" else self.rt("pys_dyn_float_box", "ptr", [f"double {v.v}", f"ptr {v.idheld}"])
        self.mem_store(Val(slot, "&" + DYN), Val(box, DYN))
        gave = self.cur
        self.br(end)
        self.place(end)
        ph = Ins("phi", DYN, "")
        self.incoming(ph, v.idheld, start)
        self.incoming(ph, box, gave)
        v.idfrom = self.phi(ph)
        v.idslot = ""
    elif not local:
        # Another operand can call code that rebinds a global or a shared closure cell,
        # beyond idstores' local view.
        # Snapshot its object now, while the read still names this binding. A null lazy box
        # cannot be recovered later: even an equal new value is a different object. Keeping
        # only idfrom also prevents a later self-assignment from taking the idslot fast path.
        # The payload and this box were just loaded, with no user code between them.
        # store_name pairs every numeric global store with dyn_id_store: its box is
        # either null or exactly this binding's type and payload. Unlike a delayed
        # local read, it needs neither dyn_box's stale-value checks nor a slot reload.
        if v.t == "int" or v.t == BIG or v.t == "float":
            if v.t == BIG:
                box = self.rt("pys_dyn_big_box", "ptr", [f"i64 {self.big_lo(v).v}", f"ptr {self.big_hi(v).v}", f"ptr {v.idheld}"])
            else:
                box = self.rt("pys_dyn_int_box", "ptr", [f"i64 {v.v}", f"ptr {v.idheld}"]) if v.t == "int" else self.rt("pys_dyn_float_box", "ptr", [f"double {v.v}", f"ptr {v.idheld}"])
            self.mem_store(Val(slot, "&" + DYN), Val(box, DYN))
            v.idfrom = box
            v.idslot = ""
            return
        start = self.cur
        make = self.label()
        end = self.label()
        self.cbr(self.ptr_cmp("==", Val(v.idheld, DYN), Val("null", DYN)).v, make, end)
        self.place(make)
        # A cell may hold a joined/optional number too. Box its current member,
        # without consulting the slot again, while the snapshot is still live.
        b = self.dyn_id_box(Val(v.v, v.t)).v
        self.mem_store(Val(slot, "&" + DYN), Val(b, DYN))
        made = self.cur
        self.br(end)
        self.place(end)
        ph = Ins("phi", DYN, "")
        self.incoming(ph, v.idheld, start)
        self.incoming(ph, b, made)
        v.idfrom = self.phi(ph)
        v.idslot = ""


def gen_dyn_id_held(self, v: Val) -> Val:
    # the box of the object that v, an int or float variable's value (dyn_id_read), is, null where
    # it has none yet: the box its slot held at the read, else, where no store has given the
    # variable a new binding since, the box a crossing of the object has given it since ([x, x]).
    # Not after one (x, y = y, x), whose box is another object's
    b = Val(v.idheld, DYN)
    if self.idstores.get(v.idslot, 0) != v.idgen:
        if v.idcounter == "":
            return b
        live = self.num_cmp("==", self.mem_load(Val(v.idcounter, "&int")), Val(v.idversion, "int")).v
        now = self.mem_load(Val(v.idslot, "&" + DYN))
        now = Val(self.select(live, now, Val("null", DYN)), DYN)
    else:
        now = self.mem_load(Val(v.idslot, "&" + DYN))
    return Val(self.select(self.ptr_cmp("!=", b, Val("null", DYN)).v, b, now), DYN)


# Lazy numeric field locals. x = o.f, of a plain int or float field f of a parameter o that the
# function never rebinds, would snapshot the field's object: materialize its box (dyn_id_read),
# which allocates when the field holds a new number, so that x and o.f stay one object. Instead
# x shares the field's object, a runtime flag says so, and the field's box slot stays the one
# that tells the object's box. The flag holds only while no code of the program has run since
# the sharing began (no call, property, protocol method, yield, or store that is not a plain
# field's), so the field still holds x's object and nothing else has observed it:
# - a read of x that is not a proven scalar operand (scalar_reads) first gives the object a box,
#   in the field's slot and x's (lazy_resolve), as the snapshot would have at the read;
# - a statement that may run code (lazy_inert) first does that for each sharing local still
#   read later (analysis.lazy_block's liveness), and ends the sharing of the others;
# - a store of a number to x ends its sharing (store_name), and a store to the shared field
#   itself first gives x the field's slot (lazy_store): x then holds the object alone;
# - a write-back o.f = x keeps a shared field's slot, else the field takes x's slot, null or
#   not, and shares x's object from then on.
# One such local per field name: two locals sharing one field could not both take its slot.


def gen_lazy_field(self, o: str, f: str, line: int) -> str:
    # the type of o.f where a local may share its object (see above): an int or float field,
    # read without code (plain_field), that has an identity box slot and no class default
    t = self.plain_field(mk("attr", f, line, [mk("name", o, line, [])]))
    if t != "int" and t != "float":
        return ""
    c = self.ltype[o]
    if f not in self.classes[c].fbox:
        return ""
    for sub in self.classes.values():
        if self.derives(sub.name, c) and f in sub.fdefault:
            return ""
    return t


def gen_lazy_fields(self, f: FnInfo, body: list[Node]) -> None:
    # the lazy numeric field locals of the function being compiled, f's body, the locals that a
    # call argument or a copy may move (id_move), and the liveness of each where each statement
    # starts and ends (on self.fn)
    fn = self.fn
    if not identity_abi(f) or not self.fn_identity(f) or f.gen or self.modlevel or self.rtmode or len([st for st in body if has_kind(st, "await")]) > 0:
        return
    reads: list[Node] = []
    wbs: list[Node] = []
    lazy_sites(body, reads, wbs)
    passed: dict[str, bool] = {}
    pending = [x for x in body]
    while len(pending) > 0:
        st = pending.pop()
        if st.kind == "call":
            for a in st.kids[1:]:
                e = a.kids[0] if a.kind == "kw" and len(a.kids) == 1 else a
                if e.kind == "name":
                    passed[e.s] = True
        elif (st.kind == "assign" and len(st.kids) == 2) or (st.kind == "annassign" and len(st.kids) == 3):
            if st.kids[-1].kind == "name":
                passed[st.kids[-1].s] = True
        if st.kind != "def" and st.kind != "lambda" and st.kind != "class" and st.kind != "subclass":
            pending.extend(st.kids)
    if len(reads) == 0 and len(passed) == 0:
        return
    assigned: dict[str, bool] = {}
    local_names(body, assigned)
    odd: dict[str, bool] = {}  # (names that a binding other than an assignment statement binds)
    deleted(body, odd, True)
    globals_in(body, odd)
    for st in body:
        walrus_names(st, odd)
        comp_vars(st, odd)
        nonlocal_decls(st, odd)
    pending = [x for x in body]
    while len(pending) > 0:
        st = pending.pop()
        if st.kind == "for" or st.kind == "with":
            targets(st, odd, False)
        pending.extend(st.kids)
    keys: dict[str, str] = {}
    bad: dict[str, bool] = {}
    for st in reads:
        x = st.kids[0].s
        o = st.kids[1].kids[0].s
        key = o + "." + st.kids[1].s
        if x in keys and keys[x] != key:
            bad[x] = True
        keys[x] = key
        if o not in f.params or o in assigned or o in odd or o in self.cells or o not in self.ltype or x == o or x in odd or x in self.cells or x in self.compvars:
            bad[x] = True
        elif self.lazy_field(o, st.kids[1].s, st.line) == "":
            bad[x] = True
    fields: dict[str, str] = {}
    for x in keys:
        fld = keys[x][keys[x].find(".") + 1:]
        if x in bad:
            continue
        if fld in fields:
            bad[x] = True
            bad[fields[fld]] = True
        else:
            fields[fld] = x
    names = [x for x in keys if x not in bad]
    if len(names) > 16:
        names = names[:16]
    movers = [x for x in passed if (x in assigned or x in f.params) and x not in odd and x not in self.cells and x not in names]
    if len(movers) > 46:
        movers = movers[:46]
    if len(names) == 0 and len(movers) == 0:
        return
    bits: dict[str, int] = {}
    for j in range(len(names)):
        bits[names[j]] = 1 << j
    for j in range(len(movers)):
        bits[movers[j]] = 1 << (len(names) + j)
    lazy_block(body, bits, 0, 0, 0, fn.build.lazylines, fn.build.lazymasks, True)
    for x in names + movers:
        fn.build.movebit[x] = bits[x]
    self.id_live(f, body, odd)
    for x in names:
        fn.build.lazyobj[x] = keys[x][: keys[x].find(".")]
        fn.build.lazyfield[x] = keys[x][keys[x].find(".") + 1:]
        fn.build.lazybit[x] = bits[x]
        fn.build.lazyflag[x] = self.alloca("bool", "")  # (false where the function begins)
        fn.build.lazyrev[x] = self.alloca("int", "")
        fn.build.lazygen[x] = self.alloca("int", "")
    fn.build.lazyreads = [st for st in reads if st.kids[0].s in fn.build.lazyobj]
    fn.build.lazywbs = [st for st in wbs if st.kids[1].s in fn.build.lazyobj and st.kids[0].kids[0].s == fn.build.lazyobj[st.kids[1].s] and st.kids[0].s == fn.build.lazyfield[st.kids[1].s]]


def gen_id_move(self, e: Node) -> bool:
    # is e, a read of a local x in the simple statement being compiled, its last before x is
    # assigned again: x is not live after the statement (analysis.lazy_block), and nothing the
    # statement evaluates after e names x (along e's path: call arguments, operands, items and
    # subscripts evaluate left to right, an assignment's targets after its value). The read may
    # then hand x's object on as it is, boxed or not, as a return does: no other binding holds
    # it afterwards, so a copy (dyn_id_store) or an argument (pcoerce) needs no box
    fn = self.fn
    n = fn.build.idstmt
    if e.kind != "name":
        return False
    x = e.s
    if n is None or x not in fn.build.movebit or x not in self.idbox or ".box." not in self.idbox[x] or x in self.cells or x in self.compvars:
        return False
    if n.kind != "assign" and n.kind != "annassign" and n.kind != "expr" and n.kind != "return":
        return False
    if n.line not in fn.build.lazylines:
        return False
    out = -1
    ns = fn.build.lazylines[n.line]
    for j in range(len(ns)):
        if ns[j] is n:
            out = fn.build.lazymasks[n.line][2 * j + 1]
    if (out & fn.build.movebit[x]) != 0 and not self.id_dead(n, x, False):
        return False  # (still read, and its object may still be observed: Gen.id_live)
    path: list[Node] = []
    if not id_path(n, e, path):
        return False
    bits = {x: 1}
    for j in range(len(path) - 1):
        a = path[j]
        c = path[j + 1]
        k = a.kind
        if k == "assign" or k == "annassign":
            if c is not a.kids[-1]:
                return False
            later = a.kids[:-1]
        elif k in ["call", "kw", "binop", "unary", "tuple", "list", "index", "slice", "attr", "return", "expr"]:
            at = [i for i in range(len(a.kids)) if a.kids[i] is c]
            later = a.kids[at[0] + 1:]
        else:
            return False
        for kid in later:
            if name_bits(kid, bits) != 0:
                return False
    return True


def gen_id_live(self, f: FnInfo, body: list[Node], odd: dict[str, bool]) -> None:
    # Identity liveness (analysis.id_block) for the function being compiled, f's body, where
    # lazy_fields found locals to share or move (odd: the names it binds otherwise than by
    # assignment statements). Its types come from bindings alone, as none is inferred yet: an
    # int or float local is one that each assignment gives an int or float (analysis.id_num),
    # with no other binding; a sequence local only ever reads one plain field. Then a copy into
    # a local whose object is not observed needs no box (id_quiet_copy), nor a last observable
    # read (id_move), nor a lazy local only read as a number (lazy_barrier)
    fn = self.fn
    ty: dict[str, str] = {}
    if "len" not in self.assigned and "len" not in self.aliases and "len" not in self.fglobals and "len" not in self.gtypes and not self.bound("len"):
        ty["len()"] = "builtin"
    other: dict[str, bool] = {}
    for x in odd:
        other[x] = True
    for x in self.cells:
        other[x] = True
    binds: dict[str, list[Node]] = {}  # (each local's x = e and x op= e statements)
    for st in body:
        bound_in(st, other)
    pending = [x for x in body]
    while len(pending) > 0:
        st = pending.pop()
        k = st.kind
        if k == "def" or k == "class" or k == "subclass" or k == "lambda":
            if k != "lambda":
                other[st.s] = True
            continue
        if k == "name" and st.s in ["locals", "vars", "eval", "exec", "breakpoint"]:
            return  # (code that may read the frame's locals)
        if (k == "assign" or k == "augassign") and len(st.kids) == 2 and st.kids[0].kind == "name":
            if st.kids[0].s not in binds:
                binds[st.kids[0].s] = []
            binds[st.kids[0].s].append(st)
        else:
            targets(st, other, False)  # (and := everywhere: bound_in)
            if k == "except" and st.s != "":
                other[st.s] = True
        if k == "attr" and len(st.kids) == 1 and st.kids[0].kind == "name":
            o = st.kids[0].s
            if o in f.params and o not in self.assigned and o not in other and o in self.ltype:
                t = self.plain_field(st)
                if t == "int" or t == "float" or t in ID_SEQ:
                    ty[o + "." + st.s] = t
        pending.extend(st.kids)
    for j in range(len(f.params)):
        p = f.params[j]
        if p not in other and p not in binds and j < len(f.ptypes) and f.ptypes[j] in ID_SEQ:
            ty[p] = f.ptypes[j]
    for x in binds:
        sts = binds[x]
        t = ""
        if x not in other and x not in f.params and sts[0].kind == "assign" and sts[0].kids[1].kind == "attr":
            v = sts[0].kids[1]
            t = ty.get(v.kids[0].s + "." + v.s, "") if len(v.kids) == 1 and v.kids[0].kind == "name" else ""
        if t in ID_SEQ and all(st.kind == "assign" and st.kids[1].kind == "attr" and len(st.kids[1].kids) == 1 and st.kids[1].kids[0].kind == "name" and ty.get(st.kids[1].kids[0].s + "." + st.kids[1].s, "") == t for st in sts):
            ty[x] = t
    nums: list[str] = []
    for j in range(len(f.params)):
        p = f.params[j]
        if p not in other and j < len(f.ptypes) and (f.ptypes[j] == "int" or f.ptypes[j] == "float"):
            nums.append(p)
    for x in binds:
        if x not in other and x not in f.params and x not in ty:
            nums.append(x)
    for x in nums:
        ty[x] = "int"  # (an int or float, until a binding shows otherwise)
    while True:
        dropped = False
        for x in nums:
            if x in ty and not all((st.kind == "assign" or st.s in ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"]) and id_num(st.kids[1], ty) for st in binds.get(x, [])):
                del ty[x]
                dropped = True
        if not dropped:
            break
    bits: dict[str, int] = {}
    for x in nums:
        if x in ty and len(bits) < 62:
            bits[x] = 1 << len(bits)
    if len(bits) == 0:
        return
    id_block(body, bits, ty, 0, 0, 0, fn.build.idlines, fn.build.idmasks, True)
    fn.build.idbit = bits


def gen_id_dead(self, n: Node, x: str, start: bool) -> bool:
    # is local x's object observed nowhere after statement n of the function being compiled
    # starts (start), or after it ends, before x is assigned again (id_live)
    fn = self.fn
    if x not in fn.build.idbit or n.line not in fn.build.idlines:
        return False
    ns = fn.build.idlines[n.line]
    for j in range(len(ns)):
        if ns[j] is n:
            return (fn.build.idmasks[n.line][2 * j + (0 if start else 1)] & fn.build.idbit[x]) == 0
    return False


def gen_id_quiet_copy(self, n: Node) -> bool:
    # is statement n a copy x = y of numbers whose object no read of x observes (id_dead): y's
    # read then makes no box (scalar_reads), and x has none yet, a new object
    fn = self.fn
    if n.kind != "assign" or len(n.kids) != 2 or n.kids[0].kind != "name" or n.kids[1].kind != "name" or fn.build.idstmt is not n:
        return False
    x = n.kids[0].s
    y = n.kids[1].s
    t = self.ltype.get(y, "")
    return (t == "int" or t == "float") and self.ltype.get(x, t) == t and y in self.idbox and x not in self.cells and y not in self.cells and self.id_dead(n, x, False)


def id_path(n: Node, e: Node, path: list[Node]) -> bool:
    # the nodes from n down to e, a node of n (path), if e is one
    path.append(n)
    if n is e:
        return True
    for k in n.kids:
        if id_path(k, e, path):
            return True
    path.pop()
    return False


def gen_lazy_test(self, e: Node) -> bool:
    # is e a number or bool whose evaluation and truth run no code of the program and store
    # nothing: a proven scalar operand tree (scalar_read_value), and and/or/not of those
    if self.scalar_read_value(e):
        return True
    if e.kind == "boolop" or (e.kind == "unary" and e.s == "not"):
        return all(self.lazy_test(x) for x in e.kids)
    return False


def gen_lazy_value(self, e: Node) -> bool:
    # does evaluating e run no code of the program and store nothing (lazy_inert)
    k = e.kind
    if k in ["int", "float", "str", "True", "False", "None", "name"]:
        return True
    if k == "attr":
        return self.plain_field(e) != ""
    if k == "index" and len(e.kids) == 2:
        t = self.scalar_receiver(e.kids[0])
        return (t == "bytes" or t == "str" or is_list(t)) and self.scalar_read_index(e.kids[1])
    if k == "call" and self.proven_call(e):
        return True
    return self.lazy_test(e)  # (also len() of a builtin's plain name or field: scalar_read_value)


def gen_proven_call(self, e: Node) -> bool:
    # is e a call, with inert positional arguments (lazy_value), of one known method of a local's
    # class (no subclass dispatch) or module function whose body the numeric proof closes
    # (FnInfo.scalar_args): it runs no other code, stores no field and observes no unreturned
    # argument's object (numeric_proof)
    c = e.kids[0]
    args = e.kids[1:]
    if len([a for a in args if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) > 0:
        return False
    f: FnInfo | None = None
    if c.kind == "attr" and len(c.kids) == 1 and c.kids[0].kind == "name" and c.kids[0].s in self.ltype and self.ltype[c.kids[0].s] in self.classes:
        ci = self.classes[self.ltype[c.kids[0].s]]
        if c.s not in ci.methods or ci.tag != 0 or ci.name in self.tmpl or c.s in ci.ftypes:
            return False
        f = ci.methods[c.s]
        if not takes_self(f) or len(args) + 1 != len(f.params):
            return False
    elif c.kind == "name" and c.s in self.funcs and c.s not in self.ltype and c.s not in self.assigned and c.s not in self.gtypes and c.s not in self.aliases and not self.bound(c.s):
        f = self.funcs[c.s]
        if f.cls != "" or len(args) != len(f.params):
            return False
    if f is None or f.generic or f.infer or not identity_abi(f) or f.node.kind != "def" or len(f.node.kids) != 3:
        return False
    self.numeric_proof(f, f.node.kids[2].kids)
    return f.scalar_args and all(self.lazy_value(a) for a in args)


def gen_lazy_inert(self, n: Node) -> bool:
    # does statement n (its test, for an if or while statement) run no code of the program and
    # store nothing but variables and plain fields (whose stores lazy_store sees)
    k = n.kind
    if k == "pass" or k == "break" or k == "continue":
        return True
    if k == "if" or k == "while":
        return self.lazy_test(n.kids[0])
    if k == "return":
        return len(n.kids) == 0 or self.lazy_value(n.kids[0])
    if k == "expr":
        return n.kids[0].kind == "str" or n.kids[0].kind == "ellipsis" or (n.kids[0].kind == "call" and self.lazy_value(n.kids[0]))
    if (k == "assign" and len(n.kids) == 2 and (n.s == "" or n.s == "local-retype")) or (k == "annassign" and len(n.kids) == 3):
        t = n.kids[0]
        return (t.kind == "name" or self.plain_field(t) != "") and self.lazy_value(n.kids[-1])
    if k == "augassign" and n.s in ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"]:
        t = n.kids[0]
        num = self.qtype(t.s) if t.kind == "name" else self.plain_field(t)
        return (num == "int" or num == "float") and self.scalar_read_value(n.kids[1])
    return False


def gen_id_stmt(self, n: Node) -> None:
    # statement n, where a function has lazy field locals or moves: its barrier first
    # (lazy_barrier), and the statement for id_move while it compiles
    fn = self.fn
    if len(fn.build.lazyobj) > 0:
        self.line = n.line
        self.lazy_barrier(n)
    held = fn.build.idstmt
    fn.build.idstmt = n
    try:
        self.stmt_main(n)
    finally:
        fn.build.idstmt = held


def gen_lazy_barrier(self, n: Node) -> None:
    # before statement n: where it may run code (lazy_inert), each local that may share a field
    # gets its box (lazy_resolve) if a read of it may follow, else stops sharing
    fn = self.fn
    if self.term or self.lazy_inert(n):
        return
    mask = -1
    if n.line in fn.build.lazylines:
        ns = fn.build.lazylines[n.line]
        for j in range(len(ns)):
            if ns[j] is n:
                mask = fn.build.lazymasks[n.line][2 * j]
    for x in [y for y in fn.build.lazyobj]:
        if (mask & fn.build.lazybit[x]) == 0 or self.id_dead(n, x, True):
            # (not read later, or read only as a number: id_live)
            self.mem_store(Val(fn.build.lazyflag[x], "&bool"), Val("false", "bool"))
        elif x not in self.idbox or self.ltype.get(x, "") not in ["int", "float"]:
            # (read later, but no store has given it a slot yet: no sharing starts from here)
            del fn.build.lazyobj[x]
        else:
            self.lazy_resolve(x)


def gen_lazy_resolve(self, x: str) -> None:
    # where local x shares its field's object (its flag): the object's box, made now if the
    # field's slot has none, in the field's slot and x's, after which x no longer shares
    fn = self.fn
    t = self.ltype.get(x, "")
    if self.term or x not in self.idbox or (t != "int" and t != "float"):
        return
    o = fn.build.lazyobj[x] if x in fn.build.lazyobj else ""
    if o == "" or o not in self.ltype or self.ltype[o] not in self.classes:
        return
    flag = Val(fn.build.lazyflag[x], "&bool")
    ci = self.classes[self.ltype[o]]
    res = self.label()
    end = self.label()
    self.cbr(self.lazy_on(x).v, res, end)
    self.place(res)
    slot = Val(self.fgep(self.mem_load(Val(self.lreg[o], "&" + self.ltype[o])), ci.fbox[fn.build.lazyfield[x]]), "&" + DYN)
    held = self.mem_load(slot)
    v = self.mem_load(Val(self.lreg[x], "&" + t))
    box = self.rt("pys_dyn_int_box", "ptr", [f"i64 {v.v}", f"ptr {held.v}"]) if t == "int" else self.rt("pys_dyn_float_box", "ptr", [f"double {v.v}", f"ptr {held.v}"])
    self.mem_store(slot, Val(box, DYN))
    self.mem_store(Val(self.idbox[x], "&" + DYN), Val(box, DYN))
    self.mem_store(flag, Val("false", "bool"))
    self.br(end)
    self.place(end)


def gen_lazy_store(self, o: Val, box: str, name: str) -> bool:
    # before a store into the identity slot box of field name of object o: a local sharing that
    # field of the same object takes the slot's box and holds the object alone;
    # a write-back (lazy_assign) of a sharing local keeps the slot, else the slot takes the local's
    # and the local shares the field's object. True where the write-back wrote the slot
    fn = self.fn
    obj = o
    wb = fn.build.lazywb if fn.build.lazywb != "" and fn.build.lazyfield.get(fn.build.lazywb, "") == name and fn.build.lazywb in self.idbox else ""
    old = self.mem_load(Val(box, "&" + DYN))
    keep = Val("false", "bool")
    if wb != "":
        keep = self.lazy_on(wb)  # (x already is the field's object)
    for y in fn.build.lazyflag:
        oy = fn.build.lazyobj.get(y, "")
        if y == wb or fn.build.lazyfield.get(y, "") != name or y not in self.idbox or oy == "" or self.ltype.get(oy, "") not in self.classes:
            continue
        if name not in self.classes[self.ltype[oy]].fbox:
            continue
        flag = Val(fn.build.lazyflag[y], "&bool")
        on = self.lazy_on(y)
        same = self.ptr_cmp("==", self.mem_load(Val(self.lreg[oy], "&" + self.ltype[oy])), Val(obj.v, obj.t))
        cond = Val(self.scalar("and", [on, same]), "bool")
        cond = Val(self.scalar("and", [cond, Val(self.scalar("xor", [keep, Val("true", "bool")]), "bool")]), "bool")
        own = self.mem_load(Val(self.idbox[y], "&" + DYN))
        self.mem_store(Val(self.idbox[y], "&" + DYN), Val(self.select(cond.v, old, own), DYN))
        self.mem_store(flag, Val(self.select(cond.v, Val("false", "bool"), on), "bool"))
    if wb == "":
        return False
    mine = self.mem_load(Val(self.idbox[wb], "&" + DYN))
    self.mem_store(Val(box, "&" + DYN), Val(self.select(keep.v, old, mine), DYN))
    self.lazy_share(wb)
    return True


def gen_lazy_on(self, x: str) -> Val:
    # does lazy local x share its field's object: its flag, and no binding of x since sharing
    # began (FnBuild.lazyrev)
    fn = self.fn
    on = self.mem_load(Val(fn.build.lazyflag[x], "&bool"))
    same = self.num_cmp("==", self.mem_load(Val(fn.build.lazyrev[x], "&int")), self.mem_load(Val(fn.build.lazygen[x], "&int")))
    return Val(self.scalar("and", [on, same]), "bool")


def gen_lazy_share(self, x: str) -> None:
    # lazy local x shares its field's object from here (lazy_on)
    fn = self.fn
    self.mem_store(Val(fn.build.lazyflag[x], "&bool"), Val("true", "bool"))
    self.mem_store(Val(fn.build.lazygen[x], "&int"), self.mem_load(Val(fn.build.lazyrev[x], "&int")))


def gen_lazy_assign(self, n: Node) -> bool:
    # assignment statement n where it reads a field into a lazy local (x = o.f) or writes one
    # back (o.f = x), compiled so; False where it is not one (or no longer may be)
    fn = self.fn
    if fn.build.lazyoff > 0:
        return False
    if len([st for st in fn.build.lazyreads if st is n]) > 0:
        x = n.kids[0].s
        if x not in fn.build.lazyobj or self.dyn_widened(x):
            return False
        t = self.lazy_field(fn.build.lazyobj[x], fn.build.lazyfield[x], n.line)
        if t == "" or self.ltype.get(x, t) != t or x in self.nonevars:
            return False
        held = fn.build.scalar_reads
        fn.build.scalar_reads = True  # (the field's object, without the snapshot that boxes it)
        try:
            v = self.expr(n.kids[1], t)
        finally:
            fn.build.scalar_reads = held
        src = self.joinsrc
        self.joinsrc = n.kids[1]
        if n.s == "local-retype":
            self.store_name(x, v, True)
        else:
            self.assign(n.kids[0], v)
        self.joinsrc = src
        if x in self.idbox and self.ltype.get(x, "") == t and not self.term:
            self.lazy_share(x)
        return True
    if len([st for st in fn.build.lazywbs if st is n]) > 0:
        x = n.kids[1].s
        t = self.ltype.get(x, "")
        # A barrier can retire a candidate before its first binding. Its flag slot
        # remains, but later barriers no longer track it: never restart sharing.
        if x not in fn.build.lazyobj or x not in fn.build.lazyflag or x not in self.idbox or (t != "int" and t != "float") or self.plain_field(n.kids[0]) != t:
            return False
        held = fn.build.scalar_reads
        fn.build.scalar_reads = True  # (x's number: lazy_store gives the field x's object)
        try:
            v = self.expr(n.kids[1], t)
        finally:
            fn.build.scalar_reads = held
        fn.build.lazywb = x
        try:
            self.assign(n.kids[0], v)
        finally:
            fn.build.lazywb = ""
        return True
    return False


def gen_lazy_while(self, n: Node) -> None:
    # a while statement: no sharing starts in a loop whose test may run code, which no barrier
    # precedes on the way back to it
    fn = self.fn
    off = len(fn.build.lazyobj) > 0 and not self.lazy_test(n.kids[0])
    if off:
        fn.build.lazyoff += 1
    try:
        self.while_(n)
    finally:
        if off:
            fn.build.lazyoff -= 1


def gen_dyn_union_box(self, v: Val) -> Val:
    # union value v (a union's box, null where it is None: to_union) as a dyn value: the box of
    # the member's value its tag selects, as usplit selects a member's operation
    u = Val(v.v, unopt(v.t)).identity(v)
    ms = umembers(u.t)
    end = self.label()
    ph = Ins("phi", DYN, "")
    if is_opt(v.t) or len([m for m in ms if m in self.classes]) > 0:
        some = self.label()
        self.incoming(ph, self.rtdata("pys_dyn_none_box"), self.cur)
        self.cbr(self.ptr_cmp("==", v, Val("null", "None")).v, end, some)
        self.place(some)
    for j in range(len(ms)):
        hit = self.label()
        miss = self.label() if j + 1 < len(ms) else ""
        if miss == "":
            self.br(hit)
        else:
            self.cbr(self.utest(u, [ms[j]], False), hit, miss)
        self.place(hit)
        b = self.dyn_id_box(self.uget(u, ms[j]))
        self.incoming(ph, b.v, self.cur)
        self.br(end)
        if miss != "":
            self.place(miss)
    self.place(end)
    return Val(self.phi(ph), DYN)


def gen_dyn_value_type(self, v: Val) -> str:
    # the DynType of typed value v's exact type, as type(v) compares with an Any value's
    # (refl_dyn_type_cmp): its box's; else a list's, a dict's, a tuple's, a set's or a frozenset's
    # for one whose items no box holds, null where no box holds a value of its type (bytes), and for
    # an optional or a union whose value may be one of these, the one of the value it holds: None's
    # for None, a member's by its tag, as dyn_union_box selects the member's box
    t = self.rec_type(v.t)
    if self.dyn_boxable(t) == "":
        return self.dyn_typeof(self.dyn_box(v))
    if is_list(t) or is_dict(t) or is_tuple(t) or is_vtuple(t) or (is_set(t) and not is_aset(t)):
        return self.dyn_type("list[dyn]" if is_list(t) else "dict[dyn,dyn]" if is_dict(t) else "frozenset[dyn]" if is_fset(t) else "set[dyn]" if is_set(t) else "vtuple[dyn]")
    if not is_union(unopt(t)) and not (is_opt(t) and t != NONEVAR):
        return "null"
    u = Val(v.v, unopt(t))
    ms = umembers(u.t) if is_union(u.t) else [u.t]
    end = self.label()
    ph = Ins("phi", "dyntype", "")
    if is_opt(t) or len([m for m in ms if m in self.classes]) > 0:
        some = self.label()
        self.incoming(ph, self.dyn_type("None"), self.cur)
        self.cbr(self.ptr_cmp("==", v, Val("null", "None")).v, end, some)
        self.place(some)
    for j in range(len(ms)):
        hit = self.label()
        miss = self.label() if j + 1 < len(ms) else ""
        if miss == "":
            self.br(hit)
        else:
            self.cbr(self.utest(u, [ms[j]], False), hit, miss)
        self.place(hit)
        r = self.dyn_value_type(self.uget(u, ms[j]) if is_union(u.t) else u)
        self.incoming(ph, r, self.cur)
        self.br(end)
        if miss != "":
            self.place(miss)
    self.place(end)
    return self.phi(ph)


def gen_dyn_tagged_type(self, v: Val, method: str = "") -> str:
    # The concrete class's descriptor, or that of its bound method, selected by receiver tag.
    # (None, null, has no tag: pys_dyn_ref boxes it as None whatever DynType it is given)
    cs = [c for c in self.classes.values() if c.tag > 0 and self.derives(c.name, v.t) and not c.excluded and c.name not in self.tmpl]
    r = self.dyn_fn_type(f"fn[m:{cs[-1].name}.{method}]") if method != "" else self.dyn_class_type(cs[-1].name)
    if len(cs) == 1:
        return r
    end = self.label()
    start = self.cur
    ph = Ins("phi", "dyntype", "")
    some = self.label()
    self.incoming(ph, "null", start)
    self.cbr(self.ptr_cmp("==", v, Val("null", "None")).v, end, some)
    self.place(some)
    tag = self.mload("int", v.v)
    for c in cs[:-1]:
        hit = self.num_cmp("==", Val(tag, "int"), Val(str(c.tag), "int")).v
        desc = self.dyn_fn_type(f"fn[m:{c.name}.{method}]") if method != "" else self.dyn_class_type(c.name)
        r = self.select(hit, Val(desc, "dyntype"), Val(r, "dyntype"))
    self.incoming(ph, r, self.cur)
    self.br(end)
    self.place(end)
    return self.phi(ph)


def gen_dyn_typeof(self, v: Val) -> str:
    # the DynType pointer of box v (an immutable box: no memory effect)
    i = Ins("dyn.type", "dyntype", "")
    i.a = [Val(v.v, DYN)]
    self.put(i, 1)
    return tmpname(i.r[0])


def gen_dyn_raw(self, v: Val) -> Val:
    # Opaque identity bits, with no claim about the box's Python type, read as an int by a bits
    # cast. Only direct integer equality comparisons may consume this result.
    i = Ins("dyn.raw", "%slot", "")
    i.a = [Val(v.v, DYN)]
    self.put(i, 2)
    return self.cast(Val(tmpname(i.r[1]), "%slot"), "int", "bits")


def gen_dyn_payload(self, v: Val, t: str) -> Val:
    # the payload of box v, which a test proved to be of static type t
    if t == BIG:
        r = Val(self.rt("pys_dyn_big_unbox", BIGLL, [f"ptr {v.v}"]), BIG)
        r.idfrom = v.v
        return r
    if t == "None" or t == NONEVAR:
        return Val("null", "None")
    i = Ins("dyn.payload", "*" + t, t)
    i.a = [Val(v.v, DYN)]
    self.put(i, 2)
    return self.from_slot(tmpname(i.r[1]), t)


def gen_dyn_unbox(self, v: Val, t: str, what: str = "") -> Val:
    # dyn value v as a value of static type t, which a typed variable, parameter, field or
    # return takes: its payload where v's type is t (an object's class t's or a subclass's),
    # else TypeError (docs/dynamic-any.md: CPython does not check annotations); an optional t
    # takes None too, and a union one of its members' values
    if t == DYN:
        return v
    if t == BIG:
        return self.dyn_payload(v, BIG)
    if t == "None":
        self.dyn_check(v, ["None"], "None")
        return Val("null", "None")
    if is_opt(t) and t != NONEVAR:
        # None stays None, a value is unboxed as the optional's value type
        end = self.label()
        some = self.label()
        start = self.cur
        isnone = self.ptr_cmp("==", Val(self.dyn_typeof(v), "dyntype"), Val(self.rtdata("pys_dyntype_none"), "dyntype")).v
        self.cbr(isnone, end, some)
        self.place(some)
        x = self.coerce(self.dyn_unbox(v, unopt(t), what), t)
        got = self.cur
        self.br(end)
        self.place(end)
        ph = Ins("phi", t, "")
        self.incoming(ph, "null", start)
        self.incoming(ph, x.v, got)
        result = Val(self.phi(ph), t)
        if numeric_identity(t):
            result.idfrom = v.v
        return result
    if is_clsval(t):
        return self.class_value_unbox(v, t)
    if dyn_builtin_type(t) != "":
        r = self.rt("pys_dyn_unbox", "i64", [f"ptr {v.v}", f"ptr {self.dyn_type(t)}"])
        x = self.from_word(r, t) if t != "int" else Val(r, "int")
        if t == "int" or t == "float":
            x.idfrom = v.v  # (a box of exactly type t: pys_dyn_unbox)
        return x
    if t in self.classes and t not in self.tmpl and self.classes[t].exc == "":
        r = self.rt("pys_dyn_unbox", "i64", [f"ptr {v.v}", f"ptr {self.dyn_class_type(t)}"])
        return self.from_word(r, t)
    if is_union(unopt(t)):
        ms = umembers(unopt(t)) + (["None"] if is_opt(t) or self.optional(unopt(t)) == unopt(t) else [])
        self.dyn_check(v, ms, typestr(t))
        return self.dyn_select(v, ms, t)
    if is_tuple(t):
        # a tuple of the length and item types t gives, from a tuple of boxes
        tv = self.dyn_unbox(v, "vtuple[dyn]", what)
        n = len(targs(t))
        size = self.mload("int", tv.v)
        self.rt("pys_unpack_check", "void", [f"i64 {size}", f"i64 {n}"])
        items: list[Val] = []
        for j in range(n):
            slot = self.rt("pys_vtuple_get", "i64", [f"ptr {tv.v}", f"i64 {j}"])
            items.append(self.dyn_unbox(self.from_slot(slot, DYN), targs(t)[j], what))
        return self.tuple_(items)
    self.err(f"{what if what != '' else 'an Any value'} cannot be used as {typestr(t)} (narrow it with isinstance() first)")
    return v


def gen_dyn_check(self, v: Val, ts: list[str], shown: str) -> None:
    # TypeError unless box v holds a value of one of static types ts
    self.guard(self.scalar("xor", [Val(self.dyn_test(v, ts), "bool"), Val("true", "bool")]), f"TypeError: expected {shown}")


def gen_dyn_unboxable(self, t: str) -> bool:
    # Can dyn_unbox prove t's physical layout? A native integer list requires its exact
    # descriptor; checking the current items of an unrestricted boxed list proves nothing.
    if t == DYN or t == "None" or t == BIG or dyn_builtin_type(t) != "" or is_clsval(t):
        return True
    if is_opt(t) and t != NONEVAR:
        return self.dyn_unboxable(unopt(t))
    if t in self.classes:
        return t not in self.tmpl and self.classes[t].exc == ""
    if is_union(unopt(t)):
        return True
    return is_tuple(t) and len([x for x in targs(t) if not self.dyn_unboxable(x)]) == 0


def gen_dyn_isa(self, v: Val, t: str) -> str:
    # i1: does dyn_unbox take box v as a value of static type t without an error: "" where it
    # takes any value (t is dyn, or a template's ""), "false" where no Any value has t
    # (dyn_unboxable: dyn_xbody then needs its dynamic-operand specialization)
    if t == "" or t == DYN:
        return ""
    if not self.dyn_unboxable(t):
        return "false"
    if t == "None":
        return self.dyn_test(v, ["None"])
    if is_opt(t) and t != NONEVAR:
        r = self.dyn_isa(v, unopt(t))
        return "" if r == "" else self.scalar("or", [Val(self.dyn_test(v, ["None"]), "bool"), Val(r, "bool")])
    if t == BIG or dyn_builtin_type(t) != "":
        return self.dyn_test(v, [t])
    if is_clsval(t):
        return self.class_value_isa(v, t)
    if t in self.classes and t not in self.tmpl and self.classes[t].exc == "":
        # (an object of t or a subclass, or None, as pys_dyn_unbox walks the box's bases: also of
        # a subclass that the program boxes after this test is compiled)
        isa = "pys_dyn_role_isa" if self.classes[t].isrole else "pys_dyn_isa"
        r = self.rt(isa, "i64", [f"ptr {v.v}", f"ptr {self.dyn_class_type(t)}"])
        return self.num_cmp("!=", Val(r, "int"), Val("0", "int")).v
    if is_union(unopt(t)):
        return self.dyn_test(v, umembers(unopt(t)) + (["None"] if is_opt(t) or self.optional(unopt(t)) == unopt(t) else []))
    # a tuple of t's length whose items each have t's item type (dyn_unbox checks them in turn)
    end = self.label()
    ph = Ins("phi", "bool", "")
    tup = self.label()
    self.incoming(ph, "false", self.cur)
    self.cbr(self.dyn_test(v, ["vtuple[dyn]"]), tup, end)
    self.place(tup)
    tv = self.dyn_payload(v, "vtuple[dyn]")
    sized = self.label()
    self.incoming(ph, "false", self.cur)
    self.cbr(self.num_cmp("==", Val(self.mload("int", tv.v), "int"), Val(str(len(targs(t))), "int")).v, sized, end)
    self.place(sized)
    for j in range(len(targs(t))):
        r = self.dyn_isa(self.from_slot(self.rt("pys_vtuple_get", "i64", [f"ptr {tv.v}", f"i64 {j}"]), DYN), targs(t)[j])
        if r != "":
            nx = self.label()
            self.incoming(ph, "false", self.cur)
            self.cbr(r, nx, end)
            self.place(nx)
    self.incoming(ph, "true", self.cur)
    self.br(end)
    self.place(end)
    return self.phi(ph)


def gen_dyn_select(self, v: Val, ts: list[str], t: str) -> Val:
    # box v, which holds a value of one of types ts, as a value of type t (a union of them)
    end = self.label()
    ph = Ins("phi", t, "")
    for m in ts:
        hit = self.label()
        nxt = self.label()
        self.cbr(self.dyn_test(v, [m]), hit, nxt)
        self.place(hit)
        x = self.coerce(self.dyn_unbox(v, m) if m == "int" and int_program() else self.dyn_payload(v, m), t)
        self.incoming(ph, x.v, self.cur)
        self.br(end)
        self.place(nxt)
    self.unreachable()
    self.place(end)
    result = Val(self.phi(ph), t)
    if numeric_identity(t):
        result.idfrom = v.v
    return result


def gen_dyn_test(self, v: Val, ts: list[str]) -> str:
    # i1: does box v hold a value of one of static types ts (a class's object: of it or a subclass)
    if len(ts) == 0:
        return "false"
    t = Val(self.dyn_typeof(v), "dyntype")
    r = ""
    for m in ts:
        if m == NTBOX:
            # an object of a NamedTuple class: its DynType's DF_NAMEDTUPLE, written when the class
            # is boxed, also where that is after this test
            x = dyn_type_flag(self, t, DF_NAMEDTUPLE)
            r = x if r == "" else self.scalar("or", [Val(r, "bool"), Val(x, "bool")])
            continue
        if m in self.tmpl:
            # Python class identity does not select a template's physical layout.
            # Share one predicate per origin and let the existing dispatcher fixed
            # point include specializations discovered after this call is compiled.
            predicate = self.dyn_dispatcher("isinstance." + m, [DYN], "bool", m)
            x = self.dyn_call(predicate, [v]).v
            r = x if r == "" else self.scalar("or", [Val(r, "bool"), Val(x, "bool")])
            continue
        if m in self.classes and m not in self.tmpl and self.classes[m].exc == "":
            # an object of class m or of a subclass: pys_dyn_isa walks the box's bases as the
            # program runs, so a subclass whose objects the program boxes only after this test is
            # compiled passes it too, where the DynTypes of the classes boxed so far would miss it;
            # None, which pys_dyn_isa takes as a class's optional object, does not
            func = "pys_dyn_role_isa" if self.classes[m].isrole else "pys_dyn_isa"
            isa = self.rt(func, "i64", [f"ptr {v.v}", f"ptr {self.dyn_class_type(m)}"])
            obj = self.num_cmp("!=", Val(isa, "int"), Val("0", "int")).v
            notnone = self.ptr_cmp("!=", t, Val(self.dyn_type("None"), "dyntype")).v
            x = self.scalar("and", [Val(obj, "bool"), Val(notnone, "bool")])
            r = x if r == "" else self.scalar("or", [Val(r, "bool"), Val(x, "bool")])
            continue
        for d in self.dyn_types_of(m):
            x = self.ptr_cmp("==", t, Val(d, "dyntype")).v
            r = x if r == "" else self.scalar("or", [Val(r, "bool"), Val(x, "bool")])
        if m == "%class:type" and any(ci.node.line in ENUMCLASSES for ci in self.classes.values()):
            # (an enum class as a value, its EnumType object or a flag class's _FlagType object, is
            # a class, as CPython's EnumType derives from type: the template's predicate, which
            # takes the specializations boxed after this test too (#1927))
            for k in [c for c in ["enum$EnumType", "enum$_FlagType"] if c in self.tmpl]:
                x = self.dyn_call(self.dyn_dispatcher("isinstance." + k, [DYN], "bool", k), [v]).v
                r = x if r == "" else self.scalar("or", [Val(r, "bool"), Val(x, "bool")])
    return r if r != "" else "false"


def gen_dyn_types_of(self, t: str) -> list[str]:
    # the DynTypes of the boxes that hold values of static type t: a class's and its subclasses'
    # of those boxed (a subclass boxed later is a case the program tests too: see dyn_dispatchers)
    if t == "%class:type":
        return [self.rtdata("pys_dyntype_type")]
    if (t == "int" or t == BIG) and int_program():
        return [self.rtdata("pys_dyntype_int"), self.rtdata("pys_dyntype_bigint")]
    if dyn_builtin_type(t) != "":
        return [self.dyn_type(t)]
    if t in self.classes:
        return [self.dyntypes[c] for c in self.dynclasses if self.derives(c, t)]
    return []


def gen_dyn_isinst_types(self, c: Node) -> list[str]:
    # the static types whose boxes isinstance(x, c) accepts, for a dyn x: the builtin types it
    # names, a class (whose subclasses' boxes dyn_test accepts too), a tuple of these; [""] where
    # c is no type this decides
    if c.kind == "tuple" or (c.kind == "binop" and c.s == "|"):
        out: list[str] = []
        for x in c.kids:
            if x.kind == "None" and c.kind == "tuple":
                # (int, None): None is no type, though int | None names NoneType. The items
                # after it are never reached, as CPython's test stops at its TypeError
                out.append(NOTYPE)
                return out
            ts = ["None"] if x.kind == "None" else self.dyn_isinst_types(x)
            if "" in ts:
                return [""]
            out.extend(ts)
            if NOTYPE in ts:
                return out
        return out
    if c.kind == "call" and len(c.kids) == 2 and c.kids[0].kind == "name" and c.kids[0].s == "type" and c.kids[1].kind == "None" and (not self.bound("type") or self.ltype.get("type", "") == "fn[b:type]"):
        # (a local named type names the builtin where its type says it holds it, as a parameter
        # that defaults to it does; any other is called, and its result is no type this decides)
        return ["None"]
    if c.kind != "name":
        return [""]
    if c.s in self.classes and c.s not in self.ltype and self.classes[c.s].exc == "":
        if c.s not in self.tmpl:
            self.dyn_class_type(c.s)  # (so that dyn_test has its DynType, even if no object of it is boxed yet)
        return [c.s]
    if self.bound(c.s):
        return [""]
    if c.s == "complex" and COMPLEXC in self.classes:
        self.dyn_class_type(COMPLEXC)  # (the class of complex numbers, lib/_pystachy_complex.py: boxed as its objects)
        return [COMPLEXC]
    if c.s == "range" and RANGEC in self.classes:
        self.dyn_class_type(RANGEC)  # (the class of range objects, lib/_pystachy_range.py: boxed as its objects)
        return [RANGEC]
    if c.s == "tuple" and len(self.nts) > 0:
        # A NamedTuple's object is a tuple: in a program with such a class (Gen.nts, found before
        # any code is compiled) the test also accepts those objects, boxed with a class's layout,
        # which leaves x an Any value (dyn_narrow_type); else it is of the tuple's box alone and
        # may narrow x to its payload
        return ["vtuple[dyn]", NTBOX]
    m = {"int": ["int", "bool"], "bool": ["bool"], "float": ["float"], "str": ["str"], "list": ["list[dyn]", "list[int]"], "dict": ["dict[dyn,dyn]"],
         "tuple": ["vtuple[dyn]"], "set": ["set[dyn]"], "frozenset": ["frozenset[dyn]"], "object": ["*"], "type": ["%class:type"]}
    if c.s in m:
        return m[c.s]
    if c.s in "bytes bytearray complex range type memoryview slice".split():
        return []  # (no box holds one yet)
    return [""]


def dyn_holds_none(self, c: Node) -> bool:
    # is c a type that no box holds a value of, or a tuple or | of such types: bytes, memoryview
    # and slice, and complex and range in a program without their classes, which
    # dyn_isinst_types gives no box for. isinstance(x, c) of an Any value x is then false: static
    # decides it at compile time, so that a branch that would use x as one is not compiled. No
    # Any value holds a bytes (dyn_boxable), nor an object of a class deriving from it, which
    # Pystachy does not compile. Unlike dyn_isinst_types it declares no class's DynType
    if c.kind == "tuple" or (c.kind == "binop" and c.s == "|"):
        for x in c.kids:
            if not dyn_holds_none(self, x):
                return False
        return len(c.kids) > 0
    if c.kind != "name" or c.s in self.classes or self.bound(c.s):
        return False
    if c.s == "complex":
        return COMPLEXC not in self.classes
    if c.s == "range":
        return RANGEC not in self.classes
    return c.s == "bytes" or c.s == "memoryview" or c.s == "slice"


def gen_dyn_seq_types(self) -> list[str]:
    # the boxes of an Any subject that a sequence pattern takes, as isinstance() of list, tuple
    # and range tests them (dyn_isinst_types): a list's, a tuple's, a NamedTuple's object (which
    # is a tuple), a range's and an object of lib's deque (whose CPython type is a sequence to a
    # pattern too, but for a subclass's that reads its items otherwise: dyn_seq_regular); a str, a
    # dict, a number or another object is no sequence to it.
    # An object of a class deriving from collections.abc.Sequence would be: such a program's
    # sequence patterns of Any subjects are rejected
    for c in self.classes:
        if self.derives(c, CABCS + "$Sequence") and not c.startswith(CABCS + "$"):
            self.err(f"a sequence pattern of an Any subject is not supported in a program whose class {short(c)} derives from collections.abc.Sequence: its objects would match it")
    ts = ["list[dyn]", "list[int]", "vtuple[dyn]"]
    if len(self.nts) > 0:
        ts.append(NTBOX)  # (as dyn_isinst_types tests a tuple)
    if RANGEC in self.classes:
        self.dyn_class_type(RANGEC)
        ts.append(RANGEC)
    if dyn_xdeque(self, "collections$deque"):
        ts.append("collections$deque")  # (its specializations' objects, and its subclasses', as isinstance() tests them)
    return ts


def dyn_seq_irregular(self, c: str) -> bool:
    # is c a class deriving from lib's deque that defines its own __len__, __iter__ or __getitem__:
    # CPython unpacks a sequence pattern's subject through its iterator after taking its len()
    # (UNPACK_SEQUENCE, UNPACK_EX), where a pattern of an Any subject reads items by index, which
    # lib's own methods alone keep the same. Such an object is no sequence to that pattern
    # (dyn_seq_regular), as on a program that holds no deque. A template of the program (class
    # D(deque)) is such a class too: its specializations, made as later code is compiled, are
    if c not in self.classes or dyn_xdeque(self, c):
        return False
    x = self.classes[c].base
    while x in self.classes and not dyn_xdeque(self, x):
        x = self.classes[x].base
    if x not in self.classes:
        return False
    ms = self.classes[c].methods
    for k in ["__len__", "__iter__", "__getitem__"]:
        if k in ms and not lib_source(ms[k].node.line, self.libdir, "collections/__init__.py"):
            return True
    return False


def gen_dyn_seq_regular(self, v: Val) -> str:
    # i1: is box v's object, where it derives from lib's deque, of a class whose items a sequence
    # pattern reads (dyn_seq_irregular), as dispatcher @dyn.seqread answers for each boxed class;
    # "" where the program has no class that is not (its classes and templates are declared before
    # any code is compiled; a template's specializations are what the dispatcher's cases test)
    for c in self.classes:
        if dyn_seq_irregular(self, c):
            return self.dyn_call(self.dyn_dispatcher("seqread", [DYN], "bool", ""), [v]).v
    return ""


def dyn_isinst_held(self, v: Val, c: Node) -> Val:
    # isinstance(v, c) of a dyn v and a c that may hold a class as a value (an Any value, an item
    # of a list[Any], type(y), a class object): whether v's class is c's or derives from it, as
    # issubclass(type(v), c) answers (#1957). c is evaluated after v; a value that holds no class
    # raises isinstance()'s TypeError, and a tuple held as an Any value its NotImplementedError
    # (class_value_held)
    o = self.expr(c, "")
    if o.t != "dyn":
        o = self.dyn_box(o)  # (a class value: as an Any value holds it)
    self.unwrap(self.class_value_held(o), "TypeError: isinstance() arg 2 must be a type, a tuple of types, or a union")
    klass = self.refl_type_value(v)
    if any(ci.node.line in ENUMCLASSES for ci in self.classes.values()):
        return self.dyn_class_issub(klass, self.vnode(o))  # (which may be an enum class: class_values.py)
    return self.class_value_issub(self.dyn_class_object(klass), self.vnode(o))


def gen_dyn_isinst(self, v: Val, c: Node) -> Val:
    # isinstance(v, c) for a dyn v
    ts = self.dyn_isinst_types(c)
    if "" in ts and c.kind != "tuple" and not (c.kind == "binop" and c.s == "|") and self.dyn_policy(self.line):
        ct = unopt(self.dry(c))
        if ct == "dyn" or is_clsval(ct):
            return dyn_isinst_held(self, v, c)
    if "" in ts:
        self.err("isinstance() of an Any value is only supported with builtin types, classes, None and tuples of them")
    if len(ts) > 0 and ts[-1] == NOTYPE:
        # (the types before the None item, in CPython's order: object among them is true first)
        ts = ts[:-1]
        if "*" not in ts:
            self.guard(self.scalar("xor", [Val(self.dyn_test(v, ts), "bool"), Val("true", "bool")]), "TypeError: isinstance() arg 2 must be a type, a tuple of types, or a union")
        return Val("true", "bool")
    if "*" in ts:
        return Val("true", "bool")
    return Val(self.dyn_test(v, ts), "bool")


def gen_dyn_narrow_type(self, c: Node, truth: bool) -> str:
    # the static type a dyn local has where isinstance(x, c) is truth: the one type c names (the
    # payload's), else "" (it stays dyn); DYNINT where c is int, which a bool passes too
    if not truth:
        return ""
    ts = self.dyn_isinst_types(c)
    if len(ts) > 0 and ts[-1] == NOTYPE:
        ts = ts[:-1]  # (where the test is true one of the types before the None item matched)
    if len(ts) == 2 and ts[0] == "int" and ts[1] == "bool":
        return DYNINT
    # Python class identity does not establish a list's or template's storage
    # layout. Keep its descriptor and use dynamic operations after the test.
    if len(ts) != 1 or ts[0] == "" or ts[0] == "*" or ts[0] == "%class:type" or ts[0] in self.tmpl:
        # (where no module opts in, the box of an object local a test decided: what the types it
        # names do, it may do, dynamically: dyn_object_only)
        return DYNTESTED if not dynamic_program() and len(ts) > 0 and "" not in ts and "*" not in ts else ""
    return ts[0]


def gen_dyn_narrowed(self, v: Val, nt: str) -> Val:
    # box v of a local that a test narrowed to nt: its payload as a value of type nt, or where nt is
    # DYNINT the box itself, which arithmetic and comparisons then read as an int (dyn_proven_int)
    if nt == DYNINT:
        self.dynints[v.v] = True
        return v
    if nt == DYNTESTED:
        self.dyntested[v.v] = True
        return v
    x = self.dyn_unbox(v, nt) if nt == "int" and int_program() else self.dyn_payload(v, nt)
    if nt == "float":
        x.idfrom = v.v  # (its object, as an Any value again: dyn_box)
    return x


def gen_dyn_proven_int(self, v: Val) -> Val:
    # v as an int, for an operation whose result is the same for a bool as for the int it equals:
    # a static int or bool, or a box that a test proved holds one (its payload: 0 or 1 for a bool);
    # Val("", "") for any other value
    if v.t == "int" or v.t == "bool":
        return self.as_int(v)
    if v.t == DYN and v.v in self.dynints and not int_program():
        return self.dyn_payload(v, "int")
    return Val("", "")


# ---- widening: storage that its first value typed, which an Any value reaches later

def ann_binds(ns: list[Node], name: str) -> bool:
    # does an annotated assignment among ns, outside the defs, lambdas and classes in them, declare
    # name
    for n in ns:
        if n.kind == "annassign" and n.kids[0].kind == "name" and n.kids[0].s == name:
            return True
        if n.kind != "def" and n.kind != "lambda" and n.kind != "class" and n.kind != "subclass" and ann_binds(n.kids, name):
            return True
    return False


def gen_dyn_widen(self, name: str, t: str) -> bool:
    # an Any value stored into local name (or returned, name ""), which its earlier stores (the
    # function's earlier returns) gave static type t, in a module that compiles Any as dyn: the
    # function is compiled again with that storage dynamic from the start (gen_function), as
    # CPython's variable holds whatever was assigned last. Not where something besides the code of
    # this compilation holds t: an annotation, a closure's cell, a generator's frame, a value of t
    # that cannot be boxed as it is. True where it will be (this compilation's store unboxes). A
    # return also where the module compiles Any statically but this compilation is for Any
    # arguments, which only an opted-in caller gives (lib's random.vonmisesvariate(mu, kappa)
    # returns a float for a small kappa, else its Any mu's sum). A parameter that is in a cell
    # only for the generator expressions that read it late (late_cell) is made dynamic as one in
    # no cell is: the next compilation keeps it in none, and they take its value, as before
    f = self.curfn
    if self.drying > 0 or self.modlevel or f.gen or not (self.dyn_policy(f.node.line) or (name == "" and DYN in f.ptypes)) or self.dyn_boxable(t) != "":
        return False
    if name == "":
        if not f.infer:
            return False
        if f.ll not in self.dynrets:
            self.dynrets[f.ll] = f"{short(f.name)}() returns both {typestr(t)} and Any (each function has one return type)"
            self.dynrline[f.ll] = self.line
        return True
    if (name in self.cells and not late_cell(self, f, name)) or name in self.compvars or name in self.nlw or (f.clo >= 0 and name in self.closures[f.clo].caps):
        return False
    if len(f.params) > 0 and name == f.params[0] and takes_self(f):
        return False
    for p in f.node.kids[0].kids if f.node.kind == "def" else []:
        if p.s == name and p.kids[0].kind != "noann":
            return False
    if f.node.kind != "def" or ann_binds(f.node.kids[2].kids, name):
        return False
    if f.ll not in self.dynwide:
        self.dynwide[f.ll] = {}
    if name not in self.dynwide[f.ll]:
        self.dynwlog.append(f.ll + "\x00" + name)  # (for tried_back)
    self.dynwide[f.ll][name] = True
    return True


def late_cell(self, f: FnInfo, name: str) -> bool:
    # is local name of f, the function being compiled, in a cell only because a generator
    # expression made a value reads it late (Gen.genexp_late): no def, lambda or := takes it
    if f.node.kind != "def":
        return False
    body = f.node.kids[2].kids
    return name in self.genexp_late(f, body) and name not in self.cellvars(f, body, False)


def gen_dyn_fields(self, ci: ClassInfo) -> None:
    # in a module that compiles Any as dyn: the fields of class ci that __init__ gave a type
    # (scan_fields), and a method of the class assigns an Any value later, made dynamic from the
    # start. A field's type is decided before any code that reads it is compiled, so it is what the
    # declarations show: the methods' Any parameters, fields and returns (dyn_guessed)
    if not self.dyn_policy(ci.node.line) or ci.name in self.tmpl or ci.exc != "" or ci.origin != "":
        return
    for m in ci.methods:
        f = ci.methods[m]
        if f.cls == ci.name and f.node.kind == "def" and takes_self(f) and not f.pending:
            self.dyn_field_stores(ci, f, f.node.kids[2].kids)


def gen_dyn_field_stores(self, ci: ClassInfo, f: FnInfo, ns: list[Node]) -> None:
    for st in ns:
        if st.kind == "def" or st.kind == "lambda" or st.kind == "class" or st.kind == "subclass":
            continue
        if st.kind == "assign" or st.kind == "augassign":
            for x in st.kids[:-1]:
                if x.kind == "attr" and x.kids[0].kind == "name" and x.kids[0].s == f.params[0] and x.s in ci.ftypes and ci.ftypes[x.s] != DYN:
                    if x.s not in ci.fdefault and (ci.ftypes[x.s] == FIELDVAR or self.dyn_boxable(ci.ftypes[x.s]) == "") and not field_ann(ci, x.s) and self.dyn_guessed(st.kids[-1], f):
                        ci.ftypes[x.s] = DYN
        self.dyn_field_stores(ci, f, st.kids)


def field_ann(ci: ClassInfo, name: str) -> bool:
    # is field name of class ci declared with an annotation: in the class body (name: T) or in a
    # method (self.name: T = v)
    for st in ci.node.kids[0].kids:
        if st.kind == "annassign" and st.kids[0].kind == "name" and st.kids[0].s == name:
            return True
    for m in ci.methods:
        f = ci.methods[m]
        if f.cls == ci.name and f.node.kind == "def" and len(f.params) > 0 and self_ann(f.node.kids[2].kids, f.params[0], name):
            return True
    return False


def self_ann(ns: list[Node], me: str, name: str) -> bool:
    for n in ns:
        if n.kind == "annassign" and n.kids[0].kind == "attr" and n.kids[0].s == name and n.kids[0].kids[0].kind == "name" and n.kids[0].kids[0].s == me:
            return True
        if n.kind != "def" and n.kind != "lambda" and n.kind != "class" and n.kind != "subclass" and self_ann(n.kids, me, name):
            return True
    return False


def gen_dyn_guessed(self, e: Node, f: FnInfo) -> bool:
    # is e, an expression of method f, an Any value as the declarations show (guess): a parameter,
    # field or return annotated Any, an item of a container of Any items, arithmetic on one, or a
    # conditional expression with one
    if e.kind == "binop" and e.s in BINOPS:
        return self.dyn_guessed(e.kids[0], f) or self.dyn_guessed(e.kids[1], f)
    if e.kind == "unary" and e.s != "not":
        return self.dyn_guessed(e.kids[0], f)
    if e.kind == "ifexp":
        return self.dyn_guessed(e.kids[1], f) or self.dyn_guessed(e.kids[2], f)
    if e.kind == "index" and len(e.kids) == 2:
        t = self.guess(e.kids[0], f)
        return t == DYN or t == "list[dyn]" or t == "vtuple[dyn]" or (is_dict(t) and targs(t)[1] == DYN)
    return self.guess(e, f) == DYN


def gen_dyn_global_ahead(self, name: str, t: str) -> bool:
    # module code's first store of module variable name, a value of static type t, in a module that
    # compiles Any as dyn: does module code assign it an Any value later, as far as can be told
    # before it runs (dyn_ahead)? Then it is dynamic from the start: a module variable's type is
    # decided where it is first stored, since the functions compiled meanwhile read it
    if not self.modlevel or self.drying > 0 or self.curfn.node.kind == "def" or not self.dyn_policy(self.line) or self.dyn_boxable(t) != "":
        return False
    return self.dyn_stores_ahead(self.curfn.node.kids, name, {})


def gen_dyn_stores_ahead(self, ns: list[Node], name: str, env: dict[str, bool]) -> bool:
    # does a statement among ns assign name a value dyn_ahead finds dynamic; env: the loop
    # targets around them, whether each takes Any items
    for st in ns:
        if st.kind == "def" or st.kind == "lambda" or st.kind == "class" or st.kind == "subclass":
            continue
        if st.kind == "assign" or st.kind == "augassign":
            for x in st.kids[:-1]:
                if x.kind == "name" and x.s == name and self.dyn_ahead(st.kids[-1], env):
                    return True
        if st.kind == "for" and len(st.kids) >= 3:
            inner = dict(env)
            et = self.dyn_items_ahead(st.kids[1], env)
            if st.kids[0].kind == "name":
                inner[st.kids[0].s] = et == DYN
            elif st.kids[0].kind == "tuple" or st.kids[0].kind == "list":
                ts = targs(et) if is_tuple(et) and len(targs(et)) == len(st.kids[0].kids) else []
                for j in range(len(st.kids[0].kids)):
                    if st.kids[0].kids[j].kind == "name":
                        inner[st.kids[0].kids[j].s] = et == DYN or (len(ts) > 0 and ts[j] == DYN)
            if self.dyn_stores_ahead(st.kids[2].kids, name, inner):
                return True
            if self.dyn_stores_ahead(st.kids[3:], name, env):
                return True  # (its else block)
            continue
        if self.dyn_stores_ahead(st.kids, name, env):
            return True
    return False


def gen_dyn_ahead(self, e: Node, env: dict[str, bool]) -> bool:
    # is e an Any value, as module code read before it runs tells (dyn_global_ahead), from the
    # types its variables have now, without compiling it: a variable of type Any or a loop target
    # that takes Any items (env), arithmetic on an Any value, an item, attribute or method result
    # of one, an item of a container of Any items, or a call of a function declared to return Any
    k = e.kind
    if k == "name":
        return env[e.s] if e.s in env else self.gtypes.get(e.s, "") == DYN
    if k == "binop" and e.s in BINOPS:
        return self.dyn_ahead(e.kids[0], env) or self.dyn_ahead(e.kids[1], env)
    if k == "unary" and e.s != "not":
        return self.dyn_ahead(e.kids[0], env)
    if k == "ifexp":
        return self.dyn_ahead(e.kids[1], env) or self.dyn_ahead(e.kids[2], env)
    if (k == "index" or k == "attr") and self.dyn_ahead(e.kids[0], env):
        return True
    if k == "index" and e.kids[0].kind == "name" and e.kids[0].s not in env:
        t = self.gtypes.get(e.kids[0].s, "")
        return t == "list[dyn]" or t == "vtuple[dyn]" or (is_dict(t) and targs(t)[1] == DYN)
    if k == "call" and e.kids[0].kind == "attr" and self.dyn_ahead(e.kids[0].kids[0], env):
        return True
    if k == "call" and e.kids[0].kind == "name" and e.kids[0].s in self.funcs and e.kids[0].s not in env and self.funcs[e.kids[0].s].ret == DYN:
        return True
    return False


def gen_dyn_items_ahead(self, it: Node, env: dict[str, bool]) -> str:
    # the type of the items of a loop over it in module code, as far as dyn_ahead can tell (DYN
    # for a loop over an Any value), or ""
    if self.dyn_ahead(it, env):
        return DYN
    if it.kind == "name" and it.s not in env:
        return self.iter_elem(self.gtypes.get(it.s, ""))
    if it.kind == "call" and len(it.kids) == 1 and it.kids[0].kind == "attr" and it.kids[0].kids[0].kind == "name" and it.kids[0].kids[0].s not in env:
        # d.items(), d.keys() and d.values() of a dict variable
        t = self.gtypes.get(it.kids[0].kids[0].s, "")
        if is_dict(t):
            m = it.kids[0].s
            return self.ctype("tuple", targs(t)) if m == "items" else targs(t)[0] if m == "keys" else targs(t)[1] if m == "values" else ""
    return ""


def gen_dyn_widened(self, name: str) -> bool:
    # is local name of the function being compiled dynamic from its first store (dyn_widen)
    return self.curfn.ll in self.dynwide and name in self.dynwide[self.curfn.ll]


def gen_dyn_none_first(self, name: str) -> None:
    # variable name, which holds None so far as T | None does (NONEVAR: a null pointer), is given
    # an Any value, or a read types it by one that its code assigns it later (none_type): the null
    # would be read as the box of None. A local is dynamic from its first store in the function's
    # next compilation (dyn_widen; also from speculative typing, as the type a read gives the
    # local stays); a module variable, or a local that cannot be, is an error
    if self.ltype.get(name, "") == NONEVAR:
        d = self.drying
        self.drying = 0
        ok = self.dyn_widen(name, NONEVAR)
        self.drying = d
        if not ok:
            self.err(f"'{short(name)}' is assigned None and then an Any value, which it cannot hold here; annotate it ({short(name)}: Any = None)")
    elif name not in self.ltype and self.gtypes.get(name, "") == NONEVAR:
        self.err(f"'{short(name)}' holds None until it is given an Any value here; annotate it{self.where_def(name)} ({short(name)}: Any = None)")


def gen_dyn_asked(self, f: FnInfo) -> int:
    # how many widenings of f's storage dyn_widen has been asked for
    return (len(self.dynwide[f.ll]) if f.ll in self.dynwide else 0) + (1 if f.ll in self.dynrets else 0)


def gen_dyn_again(self, f: FnInfo, asked: int) -> bool:
    # after a compilation of f, which started with asked widenings: compile it again, with the
    # ones asked for since? Not where another function's call took what f returns while f was
    # compiled (functions that call each other): that compilation stands, whose stores unbox their
    # Any values, and a return of one is the error it was
    if self.dyn_asked(f) == asked:
        return False
    if f.ll in self.dynseen:
        if f.ll in self.dynrets:
            self.line = self.dynrline[f.ll]
            self.err(self.dynrets[f.ll])
        return False
    # (what this compilation inferred of the values it returns, which the next one infers again)
    if f.ll in self.guessed:
        del self.guessed[f.ll]
    if f.ll in self.qused:
        del self.qused[f.ll]
    if f.ll in self.retseen:
        del self.retseen[f.ll]
    if f.ll in self.qret:
        del self.qret[f.ll]
    if f.ll in self.qholes:
        del self.qholes[f.ll]
    if f.ll in self.qforward:
        del self.qforward[f.ll]
    # (nor the joins it found for the storage that is dynamic now, which the next pass would give
    # that storage first, see join_hint: only f's own compilation joins its locals, and its result
    # where no other function took it; nor the cell it asked for a parameter that a generator
    # expression reads late, which a dynamic one is not kept in: Gen.genexp_late)
    k = self.fnkey(f) + "|"
    if f.ll in self.dynwide:
        for name in self.dynwide[f.ll]:
            self.newhints.pop(k + name, "")
            self.newhints.pop(self.fnkey(f) + LATE + name, "")
    if f.ll in self.dynrets:
        self.newhints.pop(k + "return", "")
    return True


# ---- operations

def gen_dyn_arith(self, op: str, a: Val, b: Val, inplace: bool = False) -> Val:
    # a op b where either is dyn: both boxed, through the class dunders of the boxed classes that
    # define them (dyn_dispatchers), then pys_dyn_binop's builtin arithmetic
    if op not in BINOPS:
        self.err(f"the operator {op} on Any values is not supported")
    pa = a if a.t == BIG else self.dyn_proven_int(a)
    pb = b if b.t == BIG else self.dyn_proven_int(b)
    if pa.t != "" and pb.t != "" and op != "**" and op != "divmod" and ((op != "&" and op != "|" and op != "^") or a.t == "int" or a.t == BIG or b.t == "int" or b.t == BIG):
        # (ints, or a bool and an int: the typed arithmetic, of an int result but for /'s float;
        # a promoting accumulator stays typed even past int64. ** may give a float,
        # and & | ^ of two bools a bool)
        return self.arith(op, pa, pb)
    gen_dyn_object_only(self, "divmod()" if op == "divmod" else f"the operator {op}", [a, b])
    if op == "|" and not inplace and (a.t == DYN) != (b.t == DYN):
        # (a dict that no Any value holds: see dyn_dict_or)
        d = b if a.t == DYN else a
        t = self.rec_type(d.t)
        if is_dict(t) and self.dyn_boxable(t) != "" and not dyn_items_dict(self, t) and self.curfn.mod == "_pystachy_mappingproxy" and lib_source(self.curfn.node.line, self.libdir, "_pystachy_mappingproxy.py"):
            # (the dict of lib's mapping proxy, of items that no Any value's dict can hold, a
            # dict[str, list[str]]: its | with an Any operand, which a boxed proxy makes a case of
            # every | of Any values, raises NotImplementedError where it runs, rather than rejecting
            # | on every Any value of the program (#1945))
            self.raise_("NotImplementedError", self.sconst(f"| of a mapping proxy and an Any value is not supported here: {self.dyn_boxable(t)}"))
            return Val("undef", DYN)
        if a.t == DYN and self.drying == 0 and dyn_dict_converts(self, b):
            return dyn_dict_or_right(self, a, b)
        if a.t == DYN:
            b = dyn_dict_or(self, a, b, True)
        else:
            a = dyn_dict_or(self, b, a, False)
    if op == "+" and a.t == DYN and b.t == "bytes":
        return dyn_bytes_concat(self, a, b, inplace)
    x = self.dyn_box(a)
    y = self.dyn_box(b)
    suffix = ".promote" if self.int_policy(self.line) else ""
    f = self.dyn_dispatcher(("i" if inplace else "") + "op" + str(BINOPS[op]) + suffix, [DYN, DYN], DYN, BINDUNDERS[op])
    return self.dyn_call(f, [x, y])


def dyn_bytes_concat(self, o: Val, d: Val, inplace: bool) -> Val:
    # o + d (o += d where inplace) of Any value o and a bytes d, which no Any value holds
    # (dyn_boxable): CPython calls o's __add__ (__iadd__) with d, and a bytes has no __radd__.
    # Where o holds a bytearray, lib's method takes d itself, and its result is boxed. A list's +=
    # extends it by d's ints, as by a list of them; a str's, a tuple's and a list's + raises
    # CPython's TypeError, and so does a value of every other builtin type, whose message names
    # its type and d's. An object of a class (one of lib's, such as a deque, a complex number or a
    # bytearray subclass's, among them), whose method would be given d, raises
    # NotImplementedError where it runs (#2235)
    if self.drying > 0:
        return Val("undef", DYN)  # (its type alone)
    line = self.line
    shown = "+=" if inplace else "+"
    t = Val(self.dyn_typeof(o), "dyntype")
    end = self.label()
    ph = Ins("phi", DYN, "")
    if BYTEARRAYC in self.classes:
        # (a program whose code makes no bytearray has no box of one)
        ba = self.label()
        rest = self.label()
        self.cbr(self.ptr_cmp("==", t, Val(self.dyn_class_type(BYTEARRAYC), "dyntype")).v, ba, rest)
        self.place(ba)
        m = mk("attr", "__iadd__" if inplace else "__add__", line, [self.vnode(self.dyn_payload(o, BYTEARRAYC))])
        r = self.dyn_box(self.expr(mk("call", "", line, [m, self.vnode(d)]), ""))
        self.incoming(ph, r.v, self.cur)
        self.br(end)
        self.place(rest)
    lists = ""
    for k in ["pys_dyntype_list", "pys_dyntype_intlist", "pys_dyntype_biglist"]:
        x = self.ptr_cmp("==", t, Val(self.rtdata(k), "dyntype")).v
        lists = x if lists == "" else self.scalar("or", [Val(lists, "bool"), Val(x, "bool")])
    if inplace:
        lst = self.label()
        rest = self.label()
        self.cbr(lists, lst, rest)
        self.place(lst)
        item = made_var("__pys_byte", line)
        ints = self.expr(mk("listcomp", "", line, [item, item, self.vnode(d)]), "list[dyn]")
        suffix = ".promote" if self.int_policy(line) else ""
        f = self.dyn_dispatcher("iop" + str(BINOPS["+"]) + suffix, [DYN, DYN], DYN, BINDUNDERS["+"])
        r = self.dyn_call(f, [o, self.dyn_box(ints)])
        self.incoming(ph, r.v, self.cur)
        self.br(end)
        self.place(rest)
    for name in ["str", "tuple", "list"]:
        if name == "list" and inplace:
            continue
        hit = self.label()
        rest = self.label()
        self.cbr(lists if name == "list" else self.ptr_cmp("==", t, Val(self.rtdata("pys_dyntype_" + name), "dyntype")).v, hit, rest)
        self.place(hit)
        self.raise_("TypeError", self.sconst(f'can only concatenate {name} (not "bytes") to {name}'))
        self.place(rest)
    obj = self.label()
    rest = self.label()
    kind = Val(self.mload("int", t.v), "int")
    self.cbr(self.num_cmp("==", kind, Val(str(DK_OBJ), "int")).v, obj, rest)
    self.place(obj)
    self.raise_("NotImplementedError", self.sconst(f"{shown} of an object held as an Any value and a bytes is not supported: its class's method would take the bytes, which cannot become an Any value"))
    self.place(rest)
    self.raise_("TypeError", self.concat([Val(self.sconst(f"unsupported operand type(s) for {shown}: '"), "str"), self.dyn_type_name(o), Val(self.sconst("' and 'bytes'"), "str")]).v)
    if len(ph.a) == 0:
        return Val("undef", DYN)  # (+ in a program without bytearrays: every value raises)
    self.place(end)
    return Val(self.phi(ph), DYN)


# the DynTypes of the builtin types whose | never keeps its other operand (dyn_dict_or)
KEEPS_NO_OPERAND: list[str] = ["pys_dyntype_none", "pys_dyntype_bool", "pys_dyntype_int", "pys_dyntype_bigint", "pys_dyntype_float",
                               "pys_dyntype_str", "pys_dyntype_list", "pys_dyntype_intlist", "pys_dyntype_biglist", "pys_dyntype_tuple",
                               "pys_dyntype_set", "pys_dyntype_frozenset", "pys_dyntype_dict"]


def dyn_dict_converts(self, d: Val) -> bool:
    # is d a dict that no Any value holds, whose items | gives Any values (dyn_dict_or)
    t = self.rec_type(d.t)
    return self.dyn_boxable(t) != "" and dyn_items_dict(self, t)


def dyn_dict_or(self, o: Val, d: Val, right: bool) -> Val:
    # dict d, the other operand of | to Any value o (d on the right of it, or on the left), as an
    # Any value can hold it, where its layout is no Any value's (a dict[str, int], which typed code
    # shares): CPython's dict | passes d itself only to o's own method (its __ror__, or its __or__
    # where d is on the right). Where o is of a builtin type whose | keeps no operand (a dict's
    # makes a new dict, the others raise TypeError) or of a builtin type that lib writes in Python
    # (OPAQUE), the operation runs on a new dict of d's items as Any values (dyn_items_dict),
    # which gives the same result: on the left, d is copied before the merge reads o, as CPython's
    # copies it, and a value that is no mapping reads no item. An object of another class, whose
    # method would get the copy and not d, raises NotImplementedError where it runs; so does a
    # mapping proxy with d on its right, whose merge reads d's items one by one (dyn_dict_or_right,
    # where a key's __eq__ may change d), which the copy would not see. So a boxed class's | that
    # takes such a dict, as MappingProxyType's does, no longer rejects | on every Any value (#1945)
    t = self.rec_type(d.t)
    why = self.dyn_boxable(t)
    if not dyn_dict_converts(self, d):
        return d  # (it boxes as it is, or is rejected where it does)
    if self.drying == 0:
        ot = Val(self.dyn_typeof(o), "dyntype")
        r = ""
        for k in KEEPS_NO_OPERAND:
            x = self.ptr_cmp("==", ot, Val(self.rtdata(k), "dyntype")).v
            r = x if r == "" else self.scalar("or", [Val(r, "bool"), Val(x, "bool")])
        # (a template's specializations by its predicate, which takes those boxed later too)
        own = [c for c, ci in self.classes.items() if opaque_class(ci, self.libdir) and ci.origin == "" and (c in self.tmpl or c in self.dynclasses) and not (right and ci.mod == "_pystachy_mappingproxy")]
        if len(own) > 0:
            r = self.scalar("or", [Val(r, "bool"), Val(self.dyn_test(o, own), "bool")])
        self.guard(self.scalar("xor", [Val(r, "bool"), Val("true", "bool")]),
                   f"NotImplementedError: | of a {typestr(t)} and an object held as an Any value is not supported here: {why}")
    return boxed_dict_items(self, Val(d.v, t))


def dyn_dict_or_right(self, o: Val, d: Val) -> Val:
    # o | d of Any value o and a dict d that no Any value holds (dyn_dict_converts) on its right.
    # Where o holds a dict, CPython's dict | copies it and sets d's items in the copy one by one,
    # each read where the merge reaches it (dict_merge), so that what a key's __eq__ changes in d
    # during the merge is seen: so does the merge here, of d itself, its items boxed as they are
    # set. Another o is dyn_dict_or's
    t = self.rec_type(d.t)
    line = self.line
    live = self.label()
    rest = self.label()
    end = self.label()
    ot = Val(self.dyn_typeof(o), "dyntype")
    self.cbr(self.ptr_cmp("==", ot, Val(self.rtdata("pys_dyntype_dict"), "dyntype")).v, live, rest)
    self.place(live)
    u = self.dyn_payload(o, "dict[dyn,dyn]")
    r = self.expr(mk("call", "", line, [mk("attr", "copy", line, [self.vnode(u)])]), "dict[dyn,dyn]")
    key = made_var("__pys_or_key", line)
    val = made_var("__pys_or_value", line)
    pair = mk("tuple", "", line, [key, val])
    items = mk("call", "", line, [mk("attr", "items", line, [self.vnode(Val(d.v, t))])])
    self.listcomp(mk("listcomp", "", line, [pair, pair, items]), "dict[dyn,dyn]", "", r.v, None, "dict")
    x = self.dyn_box(r)
    done = self.cur
    self.br(end)
    self.place(rest)
    suffix = ".promote" if self.int_policy(self.line) else ""
    f = self.dyn_dispatcher("op" + str(BINOPS["|"]) + suffix, [DYN, DYN], DYN, BINDUNDERS["|"])
    y = self.dyn_call(f, [o, self.dyn_box(dyn_dict_or(self, o, d, True))])
    other = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", DYN, "")
    self.incoming(ph, x.v, done)
    self.incoming(ph, y.v, other)
    return Val(self.phi(ph), DYN)


def gen_dyn_unary(self, op: str, v: Val) -> Val:
    p = self.dyn_proven_int(v)
    if p.t != "":
        # (an int or a bool: -x, +x and ~x are ints)
        return p if op == "+" else self.arith("-", Val("0", "int"), p) if op == "-" else self.arith("^", p, Val("-1", "int"))
    gen_dyn_object_only(self, f"the unary operator {op}", [v])
    suffix = ".promote" if self.int_policy(self.line) else ""
    f = self.dyn_dispatcher("un" + str(UNOPS[op]) + suffix, [DYN], DYN, {"-": "__neg__", "+": "__pos__", "~": "__invert__"}[op])
    return self.dyn_call(f, [v])


def gen_dyn_compare(self, op: str, a: Val, b: Val) -> Val:
    # a op b where either is dyn: ==, !=, <, <=, >, >= (is, in: dyn_identity, dyn_contains)
    pa = self.dyn_proven_int(a)
    pb = self.dyn_proven_int(b)
    if pa.t != "" and pb.t != "":
        return self.num_cmp(op, pa, pb)  # (ints, or a bool and an int: compared as ints)
    if (op == "==" or op == "!=") and (a.t == DYN) != (b.t == DYN) and dyn_dict_converts(self, b if a.t == DYN else a):
        return dyn_dict_compare(self, op, a, b)  # (a dict that no Any value holds)
    if op != "==" and op != "!=":
        gen_dyn_object_only(self, f"the comparison {op}", [a, b])
    x = self.dyn_box(a)
    y = self.dyn_box(b)
    if op == "==" or op == "!=":
        r = Val(self.rt("pys_dyn_eq" if op == "==" else "pys_dyn_ne", "i64", [f"ptr {x.v}", f"ptr {y.v}"]), "int")
        return self.num_cmp("!=", r, Val("0", "int"))
    r = Val(self.rt("pys_dyn_cmp", "i64", [f"ptr {x.v}", f"ptr {y.v}", f"i64 {CMPOPS[op]}"]), "int")
    return self.num_cmp("!=", r, Val("0", "int"))


def dyn_dict_compare(self, op: str, a: Val, b: Val) -> Val:
    # a == b (or !=) of an Any value and a dict d whose layout is no Any value's (a dict[str, int],
    # which typed code shares) but whose items an Any value's dict can hold (dyn_dict_converts).
    # Where the Any value is a dict, the two are compared in place, item by item, each in its own
    # layout (dict_pair_eq), as CPython's dict_equal compares them: what a value's __eq__ changes
    # in either during the comparison is seen. Else a new dict of d's items as Any values is
    # compared in d's place: a builtin value's comparison with a dict reads neither, and one of
    # lib's classes' comparison methods (an OrderedDict's, a Counter's) reads the new dict as it
    # reads d, but what a value's __eq__ changes in d during that comparison is not seen. An
    # object whose class has a comparison method of the program's own, which would get the new
    # dict and not d itself, raises NotImplementedError where it runs (dyn_lib_compared)
    if self.drying > 0:
        return Val("false", "bool")
    left = a.t != DYN
    o = b if left else a
    d = a if left else b
    t = self.rec_type(d.t)
    d = Val(d.v, t)
    ot = Val(self.dyn_typeof(o), "dyntype")
    here = self.label()
    other = self.label()
    end = self.label()
    ph = Ins("phi", "bool", "")
    self.cbr(self.ptr_cmp("==", ot, Val(self.dyn_type("dict[dyn,dyn]"), "dyntype")).v, here, other)
    self.place(here)
    od = self.dyn_payload(o, "dict[dyn,dyn]")
    r = self.dict_pair_eq(op, d, od) if left else self.dict_pair_eq(op, od, d)
    self.incoming(ph, r.v, self.cur)
    self.br(end)
    self.place(other)
    check = self.label()
    copy = self.label()
    self.cbr(dyn_type_flag(self, ot, DF_X), check, copy)  # (an object whose class has comparison methods: only a class's DynType has DF_X)
    self.place(check)
    roots, over = dyn_lib_compared(self)
    ok = self.dyn_test(o, roots)
    if len(over) > 0:
        ok = self.scalar("and", [Val(ok, "bool"), Val(self.scalar("xor", [Val(self.dyn_test(o, over), "bool"), Val("true", "bool")]), "bool")])
    self.guard(self.scalar("xor", [Val(ok, "bool"), Val("true", "bool")]),
               f"NotImplementedError: {op} of a {typestr(t)} and an object held as an Any value whose class has a comparison method of its own is not supported: {self.dyn_boxable(t)}")
    self.br(copy)
    self.place(copy)
    c = boxed_dict_items(self, d)
    r = self.dyn_compare(op, c, b) if left else self.dyn_compare(op, a, c)
    self.incoming(ph, r.v, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), "bool")


def dyn_lib_compared(self) -> tuple[list[str], list[str]]:
    # the classes whose every comparison method for a value of another type (dyn_xmethod) is one
    # of lib's own (or a NamedTuple's, which has none), the first of each line of bases, which
    # reads its other operand and keeps no reference to it; and those of their subclasses with a
    # comparison method of the program's own, the first of each line too (dyn_dict_compare): a
    # template's classes are its specializations' and their subclasses' (dyn_under)
    safe: list[str] = []
    mine: list[str] = []
    for c, ci in self.classes.items():
        if ci.origin != "" or ci.exc != "":
            continue
        ms = [m for m in XCMP if self.dyn_xmethod(c, m)]
        if len(ms) == 0:
            if c in self.nts:
                safe.append(c)  # (a NamedTuple's objects compare as tuples, which no dict equals)
            continue
        if all(lib_file(ci.methods[m].node.line, self.libdir) for m in ms):
            safe.append(c)
        else:
            mine.append(c)
    roots = [c for c in safe if not any(s != c and dyn_under(self, c, s) for s in safe)]
    over = [c for c in mine if any(dyn_under(self, c, s) for s in roots)]
    over = [c for c in over if not any(s != c and dyn_under(self, c, s) for s in over)]
    return roots, over


def dyn_under(self, c: str, base: str) -> bool:
    # is class c base or derived from it, where base may be a class template (isinstance)
    return self.derives(c, base) or self.tmpl_derives(c, base)


def gen_dyn_cmp2(self, op: str, a: Val, b: Val) -> Val:
    # a op b, where a or b is dyn; Val("", "") where the typed comparison does it (an item in a
    # typed container: the container's own search, which unboxes the item)
    if (op == "is" or op == "is not") and (a.t == "None" or b.t == "None"):
        x = b if a.t == "None" else a
        return self.ptr_cmp("==" if op == "is" else "!=", self.dyn_box(x), Val(self.rtdata("pys_dyn_none_box"), DYN))
    if op == "is" or op == "is not":
        ot = self.rec_type(b.t if a.t == DYN else a.t)
        if (is_list(ot) or is_dict(ot) or is_set(ot)) and self.dyn_boxable(ot) != "":
            # (a typed container whose layout no Any value takes: no Any value holds it, so it is
            # never the object the other operand is)
            return Val("false" if op == "is" else "true", "bool")
        return self.dyn_identity(op, a, b)
    if op == "in" or op == "not in":
        if b.t != DYN:
            return Val("", "")
        r = self.dyn_contains(b, a)
        return r if op == "in" else Val(self.scalar("xor", [r, Val("true", "bool")]), "bool")
    return self.dyn_compare(op, a, b)


def gen_dyn_identity(self, op: str, a: Val, b: Val) -> Val:
    # a is b (op "is") or a is not b, where either is dyn: the same box, or the same type and
    # payload but for ints, floats and bound methods, whose box is their identity, as an int's,
    # a float's and a method object's is CPython's (DF_BOXID), so that a is b exactly where
    # id(a) == id(b) (pys_dyn_id, #797). An int from -5 to 256 has one constant box, as CPython
    # caches those, and so does an int literal (dyn_box)
    gen_dyn_object_identity(self, a, b)
    return dyn_same(self, op, a, b)


def dyn_same(self, op: str, a: Val, b: Val) -> Val:
    # dyn_identity's test, which dyn_object_identity has allowed (or a search asks: dyn_search_same)
    x = self.dyn_box(a)
    y = self.dyn_box(b)
    ta = Val(self.dyn_typeof(x), "dyntype")
    same = self.ptr_cmp("==", x, y).v
    st = self.ptr_cmp("==", ta, Val(self.dyn_typeof(y), "dyntype")).v
    sp = self.num_cmp("==", self.dyn_raw(x), self.dyn_raw(y)).v
    nf = self.ptr_cmp("!=", ta, Val(self.rtdata("pys_dyntype_float"), "dyntype")).v
    ni = self.ptr_cmp("!=", ta, Val(self.rtdata("pys_dyntype_int"), "dyntype")).v
    fl = self.mload("int", self.maddr("dyntype", ta.v, "5"))  # (its DynType's flags)
    nb = self.num_cmp("==", Val(self.scalar("and", [Val(fl, "int"), Val(str(DF_BOXID), "int")]), "int"), Val("0", "int")).v
    nf = self.scalar("and", [Val(self.scalar("and", [Val(nf, "bool"), Val(ni, "bool")]), "bool"), Val(nb, "bool")])
    alike = self.scalar("and", [Val(st, "bool"), Val(self.scalar("and", [Val(sp, "bool"), Val(nf, "bool")]), "bool")])
    r = self.scalar("or", [Val(same, "bool"), Val(alike, "bool")])
    return Val(r if op == "is" else self.scalar("xor", [Val(r, "bool"), Val("true", "bool")]), "bool")


def gen_dyn_truth(self, v: Val) -> str:
    p = self.dyn_proven_int(v)
    if p.t != "":
        return self.num_cmp("!=", p, Val("0", "int")).v
    f = self.dyn_dispatcher("truth", [DYN], "bool", "__bool__")
    return self.dyn_call(f, [v]).v


def gen_dyn_str(self, v: Val) -> Val:
    f = self.dyn_dispatcher("str", [DYN], "str", "__str__")
    return self.dyn_call(f, [v])


def gen_dyn_repr(self, v: Val) -> Val:
    return Val(self.rt("pys_dyn_repr", "ptr", [f"ptr {v.v}"]), "str")


def gen_dyn_len(self, v: Val) -> Val:
    gen_dyn_object_only(self, "len()", [v])
    f = self.dyn_dispatcher("len", [DYN], "int", "__len__")
    return self.dyn_call(f, [v])


def gen_dyn_format(self, v: Val, spec: Val) -> Val:
    # format(v, spec) for a dyn v: its class's __format__, else what CPython's object.__format__ and
    # the builtin types' do (dyn_fallback)
    f = self.dyn_dispatcher("format", [DYN, "str"], "str", "__format__")
    return self.dyn_call(f, [v, spec])


def gen_dyn_hash(self, v: Val) -> Val:
    return Val(self.rt("pys_dyn_hash", "i64", [f"ptr {v.v}"]), "int")


def dyn_key_hash(self, k: Val, kt: str) -> None:
    # (dkey's, dict_view_has's) an Any key k of another type than the keys' kt hashed first, as CPython hashes a key
    # before it compares one: an unhashable value raises CPython's TypeError (unhashable type:
    # 'list'), where converting it to kt would raise the boundary's (expected str, got list)
    other = self.label()
    end = self.label()
    self.cbr(self.dyn_test(k, [kt]), end, other)
    self.place(other)
    self.dyn_hash(k)
    self.br(end)
    self.place(end)


def gen_dyn_getitem(self, o: Val, k: Val) -> Val:
    gen_dyn_object_only(self, "a subscript", [o])
    f = self.dyn_dispatcher("getitem", [DYN, DYN], DYN, "__getitem__")
    return self.dyn_call(f, [self.dyn_box(o), self.dyn_box(k)])


def gen_dyn_setitem(self, o: Val, k: Val, v: Val) -> None:
    gen_dyn_object_only(self, "an item assignment", [o])
    f = self.dyn_dispatcher("setitem", [DYN, DYN, DYN], "None", "__setitem__")
    self.dyn_call(f, [self.dyn_box(o), self.dyn_box(k), self.dyn_box(v)])


def gen_dyn_delitem(self, o: Val, k: Val) -> None:
    gen_dyn_object_only(self, "del of an item", [o])
    f = self.dyn_dispatcher("delitem", [DYN, DYN], "None", "__delitem__")
    self.dyn_call(f, [self.dyn_box(o), self.dyn_box(k)])


def gen_dyn_contains(self, o: Val, k: Val) -> Val:
    gen_dyn_object_only(self, "'in' of a container", [o])
    # k in o, for a dyn o
    f = self.dyn_dispatcher("contains", [DYN, DYN], "bool", "__contains__")
    return self.dyn_call(f, [self.dyn_box(o), self.dyn_box(k)])


def gen_dyn_int(self, v: Val) -> Val:
    gen_dyn_object_only(self, "int()", [v])
    if self.int_policy(self.line):
        boxed = self.dyn_call(self.dyn_dispatcher("int.promote", [DYN], DYN, "__int__"), [v])
        return self.dyn_unbox(boxed, BIG)
    return self.dyn_call(self.dyn_dispatcher("int", [DYN], "int", "__int__"), [v])


def gen_dyn_float(self, v: Val) -> Val:
    gen_dyn_object_only(self, "float()", [v])
    return self.dyn_call(self.dyn_dispatcher("float", [DYN], "float", "__float__"), [v])


# math.floor(), math.ceil() and math.trunc() of an Any value: pys_dyn_rounding's modes
ROUNDINGS: dict[str, int] = {"floor": 0, "ceil": 1, "trunc": 2}


def dyn_rounding(self, o: Val, key: str, promote: bool) -> Val:
    # math.floor(o) (key "floor", or another of ROUNDINGS) of a builtin box o: promote, a float's
    # exact integer past 64 bits
    mode = ROUNDINGS[key.split(".")[0]]
    return Val(self.rt("pys_dyn_rounding", "ptr", [f"ptr {o.v}", f"i64 {mode}", f"i64 {1 if promote else 0}"]), DYN)


def dyn_rounding_arm(self, f: FnInfo, key: str, dunder: str, x: Val, xn: Node, line: int) -> None:
    # dispatcher f's case for an object x of a class: its __floor__() (__ceil__(), __trunc__()),
    # which may return any value, else for floor() and ceil() the float its __float__() or else
    # __index__() gives, rounded so (PyFloat_AsDouble(), as CPython's math_floor converts it)
    ci = self.classes[x.t]
    if dunder in ci.methods:
        fm = ci.methods[dunder]
        own = 0 if fm.deco != "" else 1
        if fm.bad == "" and len(fm.defaults) >= len(fm.params) and not self.dyn_takes(fm, own, 0):
            self.raise_("TypeError", self.sconst(self.dyn_arity(fm, own, 0)))
            return
        r = self.expr(mk("call", "", line, [mk("attr", dunder, line, [xn])]), "")
        if not self.term:
            self.dyn_return(f, r)
        return
    conv = "__float__" if "__float__" in ci.methods else "__index__"
    r = numeric_result(self, self.expr(mk("call", "", line, [mk("attr", conv, line, [xn])]), ""), conv, x.t)
    if not self.term:
        self.dyn_return(f, dyn_rounding(self, self.dyn_box(self.as_float(r)), key, key.endswith(".promote")))


def gen_dyn_real(self, v: Val) -> Val:
    # an Any value as a float where a math function takes one, as CPython's PyFloat_AsDouble()
    # gives it: a number's value, an object's __float__() or else __index__(), else CPython's
    # TypeError (no str is parsed, as float() would)
    return self.dyn_call(self.dyn_dispatcher("real", [DYN], "float", "__float__"), [v])


def index_value(self, v: Val) -> Val:
    # Keep non-index values unchanged: the consumer supplies its own error, and a
    # dict or user-defined __getitem__ must receive the original key instead.
    return self.dyn_call(self.dyn_dispatcher("index", [DYN], DYN, "__index__"), [v])


def gen_dyn_index(self, v: Val, none: str, wide: bool = False, keep: bool = False) -> Val:
    # an Any value where a typed sequence's subscript or range() takes an index: an int's value,
    # a bool's 0 or 1 and an object's __index__(), as CPython's index protocol gives them (no
    # annotation is checked here); any other value raises CPython's TypeError, none's ("Kind:
    # text", the one for None) with the value's type where that names NoneType. wide: as a
    # promoting int where a module of the program promotes ints (an Any value can then hold one
    # past 64 bits, which chr() and hex() take as they are). keep: the int keeps its object (an
    # exact int's, or __index__()'s result), which range() holds as CPython's does
    big = wide and int_program()
    unbox = self.label()
    convert = self.label()
    isbool = self.label()
    other = self.label()
    bad = self.label()
    end = self.label()
    box = Ins("phi", DYN, "")
    self.incoming(box, v.v, self.cur)
    self.cbr(self.dyn_test(v, ["int"]), unbox, convert)
    self.place(convert)
    c = index_value(self, v)
    self.cbr(self.dyn_test(c, ["bool"]), isbool, other)
    self.place(isbool)
    flag = self.as_int(self.dyn_payload(c, "bool"))
    if big:
        flag = self.to_big(flag)
    flagged = self.cur
    self.br(end)
    self.place(other)
    self.incoming(box, c.v, self.cur)
    self.cbr(self.dyn_test(c, ["int"]), unbox, bad)
    self.place(bad)
    text = none[none.find(": ") + 2 :]
    cut = text.find("NoneType")
    if cut < 0:
        self.raise_(none[: none.find(":")], self.sconst(text))
    else:
        self.raise_(none[: none.find(":")], self.concat([Val(self.sconst(text[:cut]), "str"), self.dyn_type_name(v), Val(self.sconst(text[cut + 8 :]), "str")]).v)
    self.place(unbox)
    number = self.dyn_unbox(Val(self.phi(box), DYN), BIG if big else "int")
    numbered = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", BIG if big else "int", "")
    self.incoming(ph, number.v, numbered)
    self.incoming(ph, flag.v, flagged)
    r = Val(self.phi(ph), BIG if big else "int")
    return self.numeric_phi(r, [number, flag], [numbered, flagged]) if keep else r


def numeric_result(self, r: Val, method: str, owner: str) -> Val:
    # Protocol results are checked, not converted: __float__ returning an int is
    # an error, and __int__/__index__ must not recursively convert another object.
    want = "float" if method == "__float__" else "int"
    result_type = BIG if want == "int" and int_program() else want
    name = short(owner) + "." + method if method == "__float__" else method
    allowed = ["float"] if want == "float" else ["int", "bool"]
    r = self.unwrap(r, f"TypeError: {name} returned non-{want} (type NoneType)")
    if is_union(r.t):
        # Invalid typed-container members must raise only when selected. Boxing
        # the whole union would reject otherwise valid numeric return paths.
        ms = umembers(r.t)
        if len([m for m in ms if m in self.classes]) > 0:
            self.guard(self.ptr_cmp("==", r, Val("null", "None")).v, f"TypeError: {name} returned non-{want} (type NoneType)")
        end = self.label()
        ph = Ins("phi", result_type, "")
        for j in range(len(ms)):
            hit = self.label()
            miss = self.label() if j + 1 < len(ms) else ""
            if miss == "":
                self.br(hit)
            else:
                self.cbr(self.utest(r, [ms[j]], False), hit, miss)
            self.place(hit)
            value = numeric_result(self, self.uget(r, ms[j]), method, owner)
            if not self.term:
                self.incoming(ph, value.v, self.cur)
                self.br(end)
            if miss != "":
                self.place(miss)
        if len(ph.a) == 0:
            return Val("undef", result_type)
        self.place(end)
        return Val(self.phi(ph), result_type)
    if r.t == DYN:
        good = self.label()
        bad = self.label()
        self.cbr(self.dyn_test(r, allowed), good, bad)
        self.place(bad)
        msg = self.concat([Val(self.sconst(f"{name} returned non-{want} (type "), "str"), self.dyn_type_name(r), Val(self.sconst(")"), "str")])
        self.raise_("TypeError", msg.v)
        self.place(good)
        if result_type == BIG:
            box = Val(self.rt("pys_dyn_int_box_of", "ptr", [f"ptr {r.v}"]), DYN)
            return self.dyn_unbox(box, BIG)
        return self.dyn_payload(r, want)
    if want == "int" and r.t == BIG:
        return r
    if r.t not in allowed:
        self.notnone(r, f"TypeError: {name} returned non-{want} (type NoneType)")
        self.raise_("TypeError", self.sconst(f"{name} returned non-{want} (type {tname(r.t)})"))
        return Val("undef", result_type)
    return r if want == "float" else self.to_big(r) if result_type == BIG else self.as_int(r)


def sequence_index(self, o: Val, k: Val) -> Val:
    # Only builtin sequences convert their index; a dict keeps its key. CPython
    # converts tuple/str indices even before rejecting assignment or deletion.
    hit = self.label()
    end = self.label()
    ph = Ins("phi", DYN, "")
    self.incoming(ph, k.v, self.cur)
    self.cbr(self.dyn_test(o, ["list[dyn]", "list[int]", "vtuple[dyn]", "str"]), hit, end)
    self.place(hit)
    converted = index_value(self, k)
    self.incoming(ph, converted.v, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), DYN)


def dyn_type_text(self, o: Val, key: str) -> None:
    # the body of module (qualname): type(o).__module__ (__qualname__), its class's from the
    # DynRefl its DynType holds (dyn_type_words), else a builtin type's: builtins (the name its
    # DynType holds)
    typ = self.dyn_typeof(o)
    rec = Val(self.mload("%ptr", self.maddr("dyntype", typ, "7")), "%ptr")
    cls = self.label()
    other = self.label()
    self.cbr(self.num_cmp("!=", Val(self.scalar_cast("ptrtoint", rec, "int"), "int"), Val("0", "int")).v, cls, other)
    self.place(cls)
    self.ret_(Val(self.mload("str", self.maddr("%ptr", rec.v, "1" if key == "module" else "0")), "str"))
    self.place(other)
    if key == "module":
        self.ret_(Val(self.sconst("builtins"), "str"))
    elif any(is_callable(t) for t in self.dynfuncs):
        # (a Callable's, the type's of what it was made from: refl_callable_type)
        self.ret_(Val(self.mload("str", self.maddr("dyntype", self.refl_callable_type(o), "2", True)), "str"))
    else:
        self.ret_(self.dyn_type_name(o))


def dyn_refl_word(self, typ: str) -> Val:
    # the address of the DynRefl that DynType typ holds (dyn_type_words), as an int: 0 for
    # runtime.c's DynTypes and others that hold none
    rec = Val(self.mload("%ptr", self.maddr("dyntype", typ, "7")), "%ptr")
    return Val(self.scalar_cast("ptrtoint", rec, "int"), "int")


def gen_dyn_type_module(self, v: Val) -> Val:
    # type(v).__module__: its class's module (module), "builtins" for the builtin types'
    return self.dyn_call(self.dyn_dispatcher("module", [DYN], "str", "__module__"), [v])


def gen_dyn_bound(self, v: Val, bound: bool) -> str:
    # a typed sequence's slice's bound (or, not bound, its step) that is an Any value (slice_dyn):
    # an int's or a bool's value, None as an omitted one, else CPython's TypeError; a given bound of
    # -2**63 is -2**63 + 1, as slice_bound clamps it (runtime.py's dyn_bound for an Any value's slice)
    return index_bound(self, index_value(self, v), bound)


def index_bound(self, v: Val, bound: bool) -> str:
    # Validate an already-converted bound without calling its protocol again.
    none = self.dyn_test(v, ["None"])
    ok = self.scalar("or", [Val(none, "bool"), Val(self.dyn_test(v, ["int", "bool"]), "bool")])
    self.guard(self.scalar("xor", [Val(ok, "bool"), Val("true", "bool")]), "TypeError: slice indices must be integers or None or have an __index__ method")
    if int_program():
        return self.rt("pys_dyn_index_bound", "i64", [f"ptr {v.v}", f"i64 {1 if bound else 0}"])
    # Read the payload only where the test found an int or a bool: a None box holds no int
    # (its payload word is no part of its contract, though runtime.c's happens to be 0).
    some = self.label()
    end = self.label()
    ph = Ins("phi", "int", "")
    self.incoming(ph, "-9223372036854775808" if bound else "1", self.cur)
    self.cbr(none, end, some)
    self.place(some)
    x = Val(self.to_slot(self.dyn_payload(v, "int")), "int")
    if bound:
        x = Val(self.select(self.num_cmp("==", x, Val("-9223372036854775808", "int")).v, Val("-9223372036854775807", "int"), x), "int")
    self.incoming(ph, x.v, self.cur)
    self.br(end)
    self.place(end)
    return self.phi(ph)


def written_bound(self, v: Val, bound: bool) -> Val:
    # Any value v as a bound (or, not bound, the step) of a slice that a class of lib's takes as
    # written (a bytearray's _getslice): None stays None; an int, a bool or an object's
    # __index__() is an int; any other value raises CPython's TypeError, and a zero step its
    # ValueError
    c = index_value(self, v)
    n = Val(index_bound(self, c, bound), "int")
    if not bound:
        self.guard(self.num_cmp("==", n, Val("0", "int")).v, "ValueError: slice step cannot be zero")
    some = self.label()
    end = self.label()
    start = self.cur
    self.cbr(self.dyn_test(c, ["None"]), end, some)
    self.place(some)
    x = self.coerce(n, "opt[int]")
    got = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", "opt[int]", "")
    self.incoming(ph, "null", start)
    self.incoming(ph, x.v, got)
    return Val(self.phi(ph), "opt[int]")


def dyn_sequence(self, v: Val) -> str:
    # i1: does box v hold a str, a list or a tuple (runtime.py's dseq: the builtin sequences that
    # repeat)
    kind = Val(self.mload("int", self.dyn_typeof(v)), "int")
    text = self.scalar("or", [self.num_cmp("==", kind, Val(str(DK_STR), "int")), self.num_cmp("==", kind, Val(str(DK_LIST), "int"))])
    return self.scalar("or", [Val(text, "bool"), self.num_cmp("==", kind, Val(str(DK_TUPLE), "int"))])


def repeat_count(self, v: Val) -> Val:
    # object v's __index__() as a repeat count: past 64 bits (a promoting program's), CPython's
    # OverflowError names v's own type, as PyNumber_AsSsize_t does, not int's
    c = index_value(self, v)
    if int_program():
        wide = self.label()
        fits = self.label()
        self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(c), "dyntype"), Val(self.rtdata("pys_dyntype_bigint"), "dyntype")).v, wide, fits)
        self.place(wide)
        msg = self.concat([Val(self.sconst("cannot fit '"), "str"), self.dyn_type_name(v), Val(self.sconst("' into an index-sized integer"), "str")])
        self.raise_("OverflowError", msg.v)
        self.place(fits)
    return c


def repeat_counts(self, a: Val, b: Val, inplace: bool) -> list[Val]:
    # a * b where no class's method took it: CPython's sequence_repeat, whose count is the other
    # operand's __index__() where one operand is a str, a list or a tuple and the other an object
    # (one with no __index__ stays as it is, for the runtime's TypeError). In place only the right
    # operand counts: an object on the left has sequence methods but no repeat, and so raises
    # (PyNumber_InPlaceMultiply)
    left = self.label()
    other = self.label()
    end = self.label()
    pa = Ins("phi", DYN, "")
    pb = Ins("phi", DYN, "")
    obj = Val(str(DK_OBJ), "int")
    self.cbr(self.scalar("and", [Val(dyn_sequence(self, a), "bool"), self.num_cmp("==", Val(self.mload("int", self.dyn_typeof(b)), "int"), obj)]), left, other)
    self.place(left)
    nb = repeat_count(self, b)
    self.incoming(pa, a.v, self.cur)
    self.incoming(pb, nb.v, self.cur)
    self.br(end)
    self.place(other)
    if not inplace:
        right = self.label()
        rest = self.label()
        self.cbr(self.scalar("and", [Val(dyn_sequence(self, b), "bool"), self.num_cmp("==", Val(self.mload("int", self.dyn_typeof(a)), "int"), obj)]), right, rest)
        self.place(right)
        na = repeat_count(self, a)
        self.incoming(pa, na.v, self.cur)
        self.incoming(pb, b.v, self.cur)
        self.br(end)
        self.place(rest)
    self.incoming(pa, a.v, self.cur)
    self.incoming(pb, b.v, self.cur)
    self.br(end)
    self.place(end)
    return [Val(self.phi(pa), DYN), Val(self.phi(pb), DYN)]


def gen_dyn_slice(self, o: Val, bs: list[Node]) -> Val:
    gen_dyn_object_only(self, "a slice", [o])
    # o[lo:hi:st] for a dyn o, bs its bounds and step (omit nodes where omitted, no step where no
    # second colon): their values, evaluated in turn, as Any values (None where omitted), which
    # runtime.py's pys_dyn_slice converts once it has tested o, as CPython's sequences do (an
    # object's __getitem__ would take a slice object, which Pystachy does not have)
    vs = [o]
    for i in range(3):
        vs.append(self.expr(bs[i], "") if i < len(bs) and bs[i].kind != "omit" else Val("null", "None"))
    f = self.dyn_dispatcher("slice", [DYN, DYN, DYN, DYN], DYN, "__getitem__")
    return self.dyn_call(f, vs)


def gen_dyn_type_name(self, v: Val) -> Val:
    # type(v).__name__: its DynType's name
    t = self.dyn_typeof(v)
    return Val(self.mload("str", self.maddr("dyntype", t, "2", True)), "str")


# ---- the dispatchers: functions of the program that the compiler writes once every class that
# is boxed is known (program's last passes compile them again while more classes get boxed)

def gen_dyn_dispatcher(self, key: str, ptypes: list[str], ret: str, dunder: str) -> FnInfo:
    # @dyn.<key>: a function of parameters ptypes (the receiver first) and result ret, whose body
    # dyn_body writes: for each boxed class whose objects have dunder (or the attribute it names),
    # a test of the receiver's DynType and the class's own operation, then the builtin types'
    if key in self.dynfns:
        return self.dynfns[key]
    f = FnInfo("dyn." + key, "@dyn." + key, mk("block", "", self.line, []), "")
    f.params = ["o"] + [f"a{j}" for j in range(1, len(ptypes))]
    f.ptypes = ptypes
    f.ret = ret
    f.synthetic = True
    self.dynfns[key] = f
    self.dynkeys[key] = dunder
    self.dynlines[key] = self.line
    return f


def gen_dyn_call(self, f: FnInfo, args: list[Val]) -> Val:
    # a call of dispatcher f, which program compiles at the end: no argument coercion but boxing
    self.called[f.ll] = True
    c = Ins("call", f.ret, f.ll)
    c.a = [self.dyn_box(args[j]) if f.ptypes[j] == DYN else args[j] for j in range(len(args))]
    if f.ret == "None":
        self.add(c)
        return Val("null", "None")
    self.put(c, 1)
    return Val(tmpname(c.r[0]), f.ret)


def gen_dyn_body(self, key: str) -> None:
    # the body of dispatcher @dyn.<key> (see dyn_dispatcher), whose parameters are o, a1, ...:
    # the cases of the boxed classes that support the operation, those of the builtin types where
    # the program's code does the work (a method call), and then runtime.c's helper
    f = self.dynfns[key]
    line = self.line
    ps = [self.read(mk("name", p, line, [])) for p in f.params]
    o = ps[0]
    dunder = self.dynkeys[key]
    if key == "callpack" or key.startswith("callpackm."):
        dyn_packed_body(self, f, o, ps[1], ps[2], key[10:] if key.startswith("callpackm.") else "")
        return
    if key == "callname" or key.startswith("callnamem."):
        dyn_packed_name(self, o, key[10:] if key.startswith("callnamem.") else "")
        return
    if key == "typevalue":
        self.refl_dynamic_type(o)
        return
    if key.startswith("callback."):
        self.callback_body(o, ps[1], key.startswith("callback.eq."))
        return
    if key == "callabletype":
        self.refl_callable_dyntype(o)
        return
    if key == "standin":
        dyn_standin_index(self, o)
        return
    if key.startswith("rtattr."):
        dyn_runtime_attr(self, key, o, ps)
        return
    if key == "dir":
        dyn_dir_body(self, o)
        return
    if key == "vars" or key == "vars.attr":
        dyn_vars_body(self, o, key == "vars.attr")
        return
    if key == "sametype":
        # Physical descriptors of one generic Python class remain different:
        # only type identity, never payload access, uses their shared origin.
        # Keep runtime builtin families (numeric/list storage, functions and
        # iterators) on their established path, including erased callables.
        same_type = self.rt("pys_dyn_same_type", "i64", [f"ptr {o.v}", f"ptr {ps[1].v}"])
        hit = self.label()
        rest = self.label()
        self.cbr(self.num_cmp("!=", Val(same_type, "int"), Val("0", "int")).v, hit, rest)
        self.place(hit)
        self.ret_(Val("true", "bool"))
        self.place(rest)
        # A class's DynTypes (its template's specializations) share its DynRefl (dyn_type_words);
        # runtime.c's hold none, and an operand may be null (no DynType)
        known = self.label()
        miss = self.label()
        both = self.scalar("and", [self.ptr_cmp("!=", o, Val("null", "dyntype")), self.ptr_cmp("!=", ps[1], Val("null", "dyntype"))])
        self.cbr(both, known, miss)
        self.place(known)
        ra = dyn_refl_word(self, o.v)
        rb = dyn_refl_word(self, ps[1].v)
        self.ret_(Val(self.scalar("and", [self.num_cmp("!=", ra, Val("0", "int")), self.num_cmp("==", ra, rb)]), "bool"))
        self.place(miss)
        self.ret_(Val("false", "bool"))
        return
    if key == "enumclass" or key == "enumbox" or key == "enumsubv" or key.startswith("enumsub."):
        dyn_enum_class_issub(self, key, o, ps)
        return
    if key.startswith("isinstance."):
        # A template's specializations share its Python class but not its payload layout: the
        # DynRefl their DynTypes hold (dyn_type_words). An object of a class that derives from
        # one (Sub(Box), IntBox(GBox[int])) is an instance of the template too, as typed code's
        # tmpl_derives says: the box's DynType and its bases (DynType.base, which pys_dyn_isa's
        # derives follows) are searched for the template's DynRefl. Only immutable descriptor
        # metadata is read here; in particular not typevalue() of an unrelated value.
        if enum_type_of(self, dunder) != dunder:
            # (lib's _FlagType, whose specializations' DynRefl is EnumType's (#1974): its objects
            # are the boxes of its specializations' DynTypes, as no class derives from it)
            ftype = Val(self.dyn_typeof(o), "dyntype")
            for c in [x for x in self.dynclasses if x in self.classes and self.classes[x].origin == dunder]:
                fhit = self.label()
                fmiss = self.label()
                self.cbr(self.ptr_cmp("==", ftype, Val(self.dyntypes[c], "dyntype")).v, fhit, fmiss)
                self.place(fhit)
                self.ret_(Val("true", "bool"))
                self.place(fmiss)
            self.ret_(Val("false", "bool"))
            return
        want = Val(self.scalar_cast("ptrtoint", Val(dyn_refl(self, dunder), "%ptr"), "int"), "int")
        start = Val(self.dyn_typeof(o), "dyntype")
        entry = self.cur
        head = self.label()
        step = self.label()
        nxt = self.label()
        hit = self.label()
        miss = self.label()
        self.br(head)
        self.place(head)
        walk = Ins("phi", "dyntype", "")
        self.incoming(walk, start.v, entry)
        t = Val(self.phi(walk), "dyntype")
        self.cbr(self.ptr_cmp("==", t, Val("null", "dyntype")).v, miss, step)
        self.place(step)
        self.cbr(self.num_cmp("==", dyn_refl_word(self, t.v), want).v, hit, nxt)
        self.place(nxt)
        self.incoming(walk, self.mload("dyntype", self.maddr("dyntype", t.v, "4")), self.cur)
        self.br(head)
        self.place(hit)
        self.ret_(Val("true", "bool"))
        self.place(miss)
        self.ret_(Val("false", "bool"))
        return
    if key == "module" or key == "qualname":
        dyn_type_text(self, o, key)
        return
    if key.startswith("pairkey."):
        # Each raw key slot travels with its wide-int companion. The callback
        # receives the stored target key first, as dict equality does, and keeps
        # a source key alive if a user comparison clears its dictionary.
        ts = dunder.split("|")
        a = self.big(ps[0], self.scalar_cast("inttoptr", ps[1], "%ptr")) if ts[0] == "int" and int_lists() else self.from_slot(ps[0].v, held(ts[0]))
        b = self.big(ps[2], self.scalar_cast("inttoptr", ps[3], "%ptr")) if ts[1] == "int" and int_lists() else self.from_slot(ps[2].v, held(ts[1]))
        identity = self.label()
        compare = self.label()
        self.cbr(self.num_cmp("==", ps[4], Val("0", "int")).v, identity, compare)
        self.place(identity)
        # Dictionary lookups find the identical key before comparing hashes.
        # A dynamic box and a native slot can name the same Python object.
        same = self.cmp2("is", a, b) if DYN in [a.t, b.t] else self.ptr_cmp("==", a, b) if self.isref(a.t) and self.isref(b.t) else Val("false", "bool")
        self.ret_(self.as_int(same))
        self.place(compare)
        hit = self.label()
        self.pair_item_eq(a, b, hit)
        self.ret_(Val("0", "int"))
        self.place(hit)
        self.ret_(Val("1", "int"))
        return
    if key == "seqread":
        # (no class's own operation: false for each boxed class that a sequence pattern takes as
        # no sequence (dyn_seq_irregular), whose own DynType a subclass's does not share; true else)
        for c in [x for x in self.dynclasses if dyn_seq_irregular(self, x)]:
            hit = self.label()
            nxt = self.label()
            self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(o), "dyntype"), Val(self.dyntypes[c], "dyntype")).v, hit, nxt)
            self.place(hit)
            self.ret_(Val("false", "bool"))
            self.place(nxt)
        self.ret_(Val("true", "bool"))
        return
    if key.startswith("ntunpack."):
        # (no class's own operation: CPython's ValueError where a sequence pattern of the key's
        # items besides any star (".star") unpacks the fields of an object whose class's __len__
        # let it match (nt_unpack_misfits); true else)
        spec = key[len("ntunpack.") :]
        star = spec.endswith(".star")
        n = int(spec[: -len(".star")] if star else spec)
        for c in nt_unpack_misfits(self, self.dynclasses, n, star):
            hit = self.label()
            nxt = self.label()
            self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(o), "dyntype"), Val(self.dyntypes[c], "dyntype")).v, hit, nxt)
            self.place(hit)
            k = len(self.classes[c].fields)
            more = f"at least {n}" if star else f"{n}"
            self.raise_("ValueError", self.sconst(f"too many values to unpack (expected {n})" if k > n else f"not enough values to unpack (expected {more}, got {k})"))
            self.place(nxt)
        self.ret_(Val("true", "bool"))
        return
    if key == "ntfields":
        # (no class's own operation: each NamedTuple class's case, then any other value itself)
        for c in [x for x in self.dynclasses if x in self.nts]:
            hit = self.label()
            nxt = self.label()
            self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(o), "dyntype"), Val(self.dyntypes[c], "dyntype")).v, hit, nxt)
            self.place(hit)
            dyn_nt_fields_arm(self, f, c, self.dyn_payload(o, c))
            self.place(nxt)
        self.ret_(o)
        return
    own = nt_operand(self, key)
    # + and * of a NamedTuple: its operands reach the classes' methods and reflected methods as
    # themselves, and tuple's own operation after them (dyn_nt_operands)
    ntarith = own != "" and (key.startswith("op") or key.startswith("iop"))
    if own != "" and not ntarith:
        # A NamedTuple's object is the tuple of its fields to the sequence operations its class
        # does not define, as CPython's tuple methods give them: such an operand runs as that tuple
        o = dyn_nt_tuple(self, o, own)
        ps[0] = o
    if key == "reversed":
        dyn_nt_len_reversed(self, f, o)
    t = Val(self.dyn_typeof(o), "dyntype")
    if key in ["get.__name__", "get.__qualname__", "get.__module__"]:
        hit = self.label()
        miss = self.label()
        self.cbr(self.ptr_cmp("==", t, Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, hit, miss)
        self.place(hit)
        # This metatype's payload is an internal record pointer, not a native
        # Python value type for dyn.payload. Read its proven pointer slot with
        # the ordinary typed-memory operation instead.
        rec = Val(boxed_class_record(self, o), "%ptr")
        word = "0" if key == "get.__name__" else "1" if key == "get.__qualname__" else "2"
        self.ret_(self.dyn_box(Val(self.mload("str", self.maddr("%ptr", rec.v, word)), "str")))
        self.place(miss)
        dyn_function_names(self, key, o)
        dyn_enum_class_names(self, key, t)
    if (key.startswith("get.") or key.startswith("has.") or key.startswith("call.")) and key not in ["get.__name__", "get.__qualname__", "get.__module__"]:
        dyn_class_members(self, f, key, o, ps[1:])
        dyn_enum_class_members(self, key, o)
    arith = (key.startswith("op") or key.startswith("iop")) and dunder != ""
    r = "__r" + dunder[2:] if arith else ""
    # the case of the receiver's class, by one switch on its DynType's class id (field 3: a class's
    # dense O<id>, which its DynType holds, or -1 for a builtin or function DynType, which takes
    # the rest), which LLVM can make a jump table, rather than a comparison with each class's
    # DynType in turn (#799). A subclass has a DynType of its own, so its case is exact too
    own_classes = dyn_own_classes(self)
    arms = [x for x in own_classes if self.dyn_supports(x, key, dunder, len(ps) - 1)]
    labels = [self.label() for x in arms]
    rest = self.label()
    if len(arms) > 0:
        cid = Val(self.mload("int", self.maddr("dyntype", t.v, "3")), "int")
        self.switch(cid, [str(self.ocls[x]) for x in arms], labels, rest)
    for j in range(len(arms)):
        c = arms[j]
        hit = labels[j]
        self.place(hit)
        if arith and not (key.startswith("iop") and ("__i" + dunder[2:]) in self.classes[c].methods):
            # (CPython's binary_op1 runs first the reflected method of a right operand of a strict
            # subclass, where it is that subclass's own and not c's)
            cm = self.classes[c].methods
            for s in [x for x in own_classes if x != c and self.derives(x, c) and r in self.classes[x].methods and (r not in cm or self.classes[x].methods[r] is not cm[r])]:
                self.dyn_reflected(f, s, r, o, ps[1], "true")
            if c == COMPLEXC:
                # (lib's complex takes numbers only: CPython's returns NotImplemented for an object of
                # another class, whose reflected method then runs)
                for s in [x for x in self.dynclasses if x != c and r in self.classes[x].methods]:
                    self.dyn_reflected(f, s, r, o, ps[1], "true")
        if arith and c == BYTEARRAYC and dunder == "__mul__":
            # (CPython's bytearray has no number methods: a right operand's __rmul__ runs first, for
            # *= too, before the bytearray repeats by its count: bytearray_arm)
            for s in [x for x in self.dynclasses if x != c and not self.derives(x, c) and r in self.classes[x].methods]:
                self.dyn_reflected(f, s, r, o, ps[1], "true")
        if arith and dunder == "__add__" and bytearray_yields(self, c, key.startswith("iop")):
            # (nor has it a number method for +: a right operand's __radd__ runs first, before the
            # bytearray concatenates or raises its TypeError. A strict subclass's own was tried above
            # for +; += tried none, as the class has __iadd__)
            for s in [x for x in self.dynclasses if x != c and r in self.classes[x].methods and (key.startswith("iop") or not self.derives(x, c))]:
                self.dyn_reflected(f, s, r, o, ps[1], "true")
        self.dyn_arm(f, key, dunder, self.dyn_payload(o, c), ps[1:])
        if not self.term:
            self.br(rest)
    self.place(rest)
    if arith:
        # the reflected operation of the right operand's class (b.__radd__(a)), where a's has
        # none and is of another type (not of the same class, nor str for %, which formats b)
        for c in own_classes:
            if r not in self.classes[c].methods:
                continue
            ok = "true"
            for s in [x for x in self.dynclasses if x == c or (self.tmpl_of(c) != "" and self.tmpl_of(x) == self.tmpl_of(c))]:
                ok = self.scalar("and", [Val(ok, "bool"), self.ptr_cmp("!=", t, Val(self.dyntypes[s], "dyntype"))])
            if dunder == "__mod__":
                ok = self.scalar("and", [Val(ok, "bool"), self.ptr_cmp("!=", t, Val(self.dyn_type("str"), "dyntype"))])
            if key == "iop10" or key == "iop10.promote":
                # dict.__ior__ updates or raises: it never declines to the right's __ror__.
                ok = self.scalar("and", [Val(ok, "bool"), self.ptr_cmp("!=", t, Val(self.dyn_type("dict[dyn,dyn]"), "dyntype"))])
            self.dyn_reflected(f, c, r, o, ps[1], ok)
    if key.split(".")[0] in ["op5", "iop5"] and PERCENT + "$percent_format" in self.funcs:
        # a str's % of any right operand: its formatting, as CPython's str.__mod__ formats it
        # (another class's __rmod__ is not tried, above), of a format only the run time knows
        hit = self.label()
        rest = self.label()
        self.cbr(self.dyn_test(o, ["str"]), hit, rest)
        self.place(hit)
        self.dyn_return(f, self.dyn_percent(self.dyn_payload(o, "str"), ps[1]))
        self.place(rest)
    if key.startswith("call.") or key.startswith("has."):
        self.dyn_builtin_methods(f, key, o, ps[1:])
    if key.startswith("get."):
        dyn_builtin_method_values(self, key, o)
    if key.startswith("callv."):
        self.dyn_fn_arms(f, key, o, ps[1:])
    dyn_generator_arms(self, key, o, ps[1:])
    if ntarith:
        ps = dyn_nt_operands(self, key, own, ps)
    self.dyn_fallback(f, key, ps)


def dyn_own_classes(self) -> list[str]:
    # the boxed classes that a box's object may be an object of itself: not an enum class without
    # members (lib's Enum and Flag among them), whose DynType is boxed only as the base of its
    # members' classes', as neither CPython nor Pystachy makes an object of it. Its methods, which
    # may read what only a class with members has (a flag's _flag_type_), are no case (#1939)
    if "enum$Enum" not in self.classes:
        return self.dynclasses
    out: list[str] = []
    for c in self.dynclasses:
        g = c[: c.rfind("$") + 1] + "_pys_enum_" + c[c.rfind("$") + 1 :]
        if not self.derives(c, "enum$Enum") or g in self.gtypes or g in self.mvars:
            out.append(c)
    return out


def nt_operand(self, key: str) -> str:
    # where dispatcher key takes a boxed NamedTuple's object as the tuple of its fields (gen_dyn_body):
    # the methods, "|"-separated, whose definition by its class keeps it itself, as CPython runs
    # tuple's method without one of them; else ""
    if len([c for c in self.dynclasses if c in self.nts]) == 0:
        return ""
    k = key[:-8] if key.endswith(".promote") else key
    seq = {"len": "__len__", "getitem": "__getitem__", "slice": "__getitem__", "contains": "__contains__",
           "iter": "__iter__", "reversed": "__reversed__|__len__|__getitem__", "truth": "__bool__|__len__",
           "op0": "__add__|__radd__", "op2": "__mul__|__rmul__", "iop0": "__iadd__|__add__|__radd__",
           "iop2": "__imul__|__mul__|__rmul__"}
    if k in seq:
        return seq[k]
    if k.startswith("call.count.") or k.startswith("call.index."):
        return k[5 : k.rfind(".")]  # (tuple's count() and index())
    return ""


def dyn_nt_operands(self, key: str, own: str, ps: list[Val]) -> list[Val]:
    # The operands of tuple's own + or * (dyn_fallback), which runs once no class's method or
    # reflected method has taken them: a NamedTuple on the left whose class defines none of own's
    # methods runs as the tuple of its fields, and any NamedTuple on the right runs so where tuple's
    # operation takes it, as CPython's: concatenation after a tuple, repetition after a value
    # that is not a sequence. Elsewhere it stays itself, as errors name it and list += iterates it
    a = dyn_nt_tuple(self, ps[0], own)
    k = key[:-8] if key.endswith(".promote") else key
    if k == "op0" or k == "iop0":
        takes = self.dyn_test(a, ["vtuple[dyn]"])
    else:
        seq = self.dyn_test(a, ["list[dyn]", "list[int]", "vtuple[dyn]", "str"])
        takes = self.scalar("xor", [Val(seq, "bool"), Val("true", "bool")])
    hit = self.label()
    rest = self.label()
    end = self.label()
    self.cbr(takes, hit, rest)
    self.place(hit)
    b = dyn_nt_tuple(self, ps[1], "")
    got = self.cur
    self.br(end)
    self.place(rest)
    kept = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", DYN, "")
    self.incoming(ph, b.v, got)
    self.incoming(ph, ps[1].v, kept)
    return [a, Val(self.phi(ph), DYN)] + ps[2:]


def dyn_nt_tuple(self, v: Val, own: str) -> Val:
    # v, or the tuple of its fields (ntfields) where v holds an object of a NamedTuple class that
    # defines none of the methods own names ("|"-separated; all NamedTuple classes for ""): tuple's
    # operation then runs on that tuple, as CPython's NamedTuple inherits it
    classes = [c for c in self.dynclasses if c in self.nts and len([m for m in own.split("|") if m != "" and m in self.classes[c].methods]) == 0]
    if len(classes) == 0:
        return v
    hit = self.label()
    rest = self.label()
    end = self.label()
    self.cbr(self.dyn_test(v, classes), hit, rest)
    self.place(hit)
    fields = self.dyn_call(self.dyn_dispatcher("ntfields", [DYN], DYN, ""), [v])
    got = self.cur
    self.br(end)
    self.place(rest)
    kept = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", DYN, "")
    self.incoming(ph, fields.v, got)
    self.incoming(ph, v.v, kept)
    return Val(self.phi(ph), DYN)


def dyn_nt_len_reversed(self, f: FnInfo, o: Val) -> None:
    # reversed() of a boxed NamedTuple whose class defines __len__ but not __reversed__ (nor
    # __getitem__, which a NamedTuple may not define here): CPython's sequence protocol, as tuple
    # has no __reversed__. It takes that __len__ once (len()'s checks: a negative one raises), then
    # reads the tuple's items from n - 1 down; where n is past the fields, the first read raises
    # the IndexError that ends it, so it yields none
    for c in [x for x in self.dynclasses if x in self.nts and "__len__" in self.classes[x].methods and "__reversed__" not in self.classes[x].methods and "__getitem__" not in self.classes[x].methods]:
        hit = self.label()
        nxt = self.label()
        self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(o), "dyntype"), Val(self.dyntypes[c], "dyntype")).v, hit, nxt)
        self.place(hit)
        n = self.dyn_len(o)
        fields = self.dyn_call(self.dyn_dispatcher("ntfields", [DYN], DYN, ""), [o])
        within = self.num_cmp("<=", n, Val(str(len(self.classes[c].fields)), "int"))
        m = Val(self.select(within.v, n, Val("0", "int")), "int")
        line = self.line
        head = self.expr(mk("slice", "", line, [self.vnode(fields), mk("int", "0", line, []), self.vnode(m)]), "")
        self.dyn_return(f, self.dyn_call(self.dyn_dispatcher("reversed", [DYN], DYN, "__reversed__"), [head]))
        self.place(nxt)


def dyn_nt_fields_arm(self, f: FnInfo, c: str, x: Val) -> None:
    # ntfields' case of x, an object of NamedTuple class c: the tuple of its fields, as an Any value.
    # Optional, as an iteration protocol's case is: a class whose fields no Any value holds raises
    # where its object runs as a tuple, instead of failing the program
    attempt = f"protocol:{c}.fields"
    if self.is_declined(attempt):
        self.raise_("TypeError", self.sconst(f"a {short(c)} held as an Any value is not supported as a tuple: its fields have no layout as Any values"))
        return
    xouter = self.xtry
    self.xtry = attempt
    self.dyn_return(f, self.ntup(x, True))
    dyn_xtry_end(self, xouter)



def dyn_xtry_end(self, outer: str) -> None:
    # end an attempt of dynamic Any's that began where xtry was outer: in a program that opts in to
    # dynamic Any, back to a class tuple's narrowing attempt it was made in, which lasts to its
    # function's end (narrows); else to none, as these attempts end in a program that does not
    self.xtry = outer if dynamic_program() and outer.startswith("narrow:") else ""


def dyn_builtin_method_values(self, key: str, o: Val) -> None:
    # o.m read as a value, for a boxed builtin value whose type has method m: the method bound to
    # it, as CPython's o.m is (not an AttributeError, which getattr()'s default would take), boxed
    # as a function value of type fn[d:m:T], which call_value and callv.<shape> call as o.m(...)
    # (dyn_bound_call). Its payload is o's object (a str, list, dict or tuple), so that == and
    # hash() compare the method and its object's identity, as CPython's do; a number's, whose
    # payload is no object, is o's box
    m = key[4:]
    t = Val(self.dyn_typeof(o), "dyntype")
    for bt in ["list[dyn]", "list[int]", "dict[dyn,dyn]", "str", "vtuple[dyn]", "int", "bool", "float"]:
        if not self.dyn_builtin_takes(bt, m, -1):
            continue
        hit = self.label()
        nxt = self.label()
        test = self.dyn_test(o, ["int"]) if bt == "int" and int_program() else self.ptr_cmp("==", t, Val(self.dyn_type(bt), "dyntype")).v
        self.cbr(test, hit, nxt)
        self.place(hit)
        held = o.v if bt in ["int", "bool", "float"] else self.dyn_payload(o, bt).v
        self.ret_(self.dyn_fn_box(Val(held, f"fn[d:{m}:{bt}]")))
        self.place(nxt)


def dyn_class_method_value(self, c: str, m: str) -> Val:
    # static or class method m of class c read as a value through an object of c: a static
    # method's function, one constant box for the class that defines it (o.sm is C.sm), or the
    # method bound to c, a new box at each read that holds c's class box (o.cm == C.cm)
    fm = self.classes[c].methods[m]
    if fm.deco == "staticmethod":
        own = fm.cls if fm.cls in self.classes else c
        return self.dyn_fn_box(Val("null", f"fn[s:{own}.{m}]"))
    return self.dyn_fn_box(Val(self.refl_class_value(c).v, f"fn[k:{c}.{m}]"))


def dyn_builtin_fn_call(self, f: FnInfo, key: str, ft: str, args: list[Val], want: str = "") -> None:
    # a call of the box of builtin function value type ft = fn[b:name] (len, sorted, math.sqrt):
    # the builtin's own call of the arguments, as typed code compiles name(...) of Any values.
    # Optional, as a protocol method's case is: a call shape the builtin does not compile raises
    # where it is made, instead of failing the program (the function as a value is no error)
    name = ft[5:-1]
    attempt = f"protocol:builtin:{name}:{key[len('callv.') :]}"
    if self.is_declined(attempt):
        self.raise_("TypeError", self.sconst(f"{name}() of these arguments through an Any value is not supported"))
        return
    previous = self.xtry
    self.xtry = attempt
    try:
        r = self.obj_call(Val("null", ft), self.dyn_call_args(key, args), want)
        if not self.term:
            self.dyn_return(f, r)
    finally:
        self.xtry = previous


def dyn_bound_call(self, f: FnInfo, key: str, ft: str, o: Val, args: list[Val]) -> None:
    # a call of box o of builtin method value type ft = fn[d:m:T] (dyn_builtin_method_values):
    # its object's m called with the arguments, through call.<m>.<shape>, as the call of o.m(...)
    # of that object held as an Any value is, binding and errors included
    m = ft[5 : ft.find(":", 5)]
    bt = ft[ft.find(":", 5) + 1 : -1]
    unboxed = builtin_result_unboxed(bt, m)
    if unboxed != "":
        # (str.encode: a call through Any would box its bytes, which no Any value holds; this case
        # of every call through Any raises where it runs, as the call of o.m(...) itself is rejected)
        self.raise_("NotImplementedError", self.sconst(f"calling {tname(bt)}.{m} through an Any value is not supported: its {unboxed} result cannot become an Any value"))
        return
    if bt in ["int", "bool", "float"]:
        # (a number's box, which the payload slot holds: read as one, as a class box's record is)
        recv = Val(boxed_class_record(self, o, DYN), DYN)
    else:
        # (the object's box again, of the DynType its value was read from: as a list[int]'s, too)
        held = self.dyn_payload(o, ft)
        recv = Val(self.rt("pys_dyn_ref", "ptr", [f"ptr {self.dyn_type(bt)}", f"ptr {held.v}"]), DYN)
    shape = key[len("callv.") :]
    call = self.dyn_dispatcher(f"call.{m}.{shape}", [DYN] * (len(args) + 1), DYN, m)
    self.dyn_return(f, self.dyn_call(call, [recv] + args))


def dyn_enum_class_issub(self, key: str, o: Val, ps: list[Val]) -> None:
    # An enum class held as an Any value is its EnumType object (a _FlagType's, of a flag class),
    # one specialization's for each enum class (#1927). enumclass: whether box o holds one;
    # enumbox: its enum class's class box, as isinstance()'s second argument reads it, else o
    # itself (#1940); enumsub.<c>: whether its enum class derives from class c (builtins.<b>: builtin class b,
    # a name no class of the program has); enumsubv:
    # from the class object box a1 holds, a class's record or an enum class's EnumType object,
    # where another value is no class (CPython's TypeError)
    t = Val(self.dyn_typeof(o), "dyntype")
    views = [c for c in self.dynclasses if self.enum_view_class(c) != ""]
    for x in views:
        e = self.enum_view_class(x)
        hit = self.label()
        rest = self.label()
        self.cbr(self.ptr_cmp("==", t, Val(self.dyntypes[x], "dyntype")).v, hit, rest)
        self.place(hit)
        if key == "enumclass":
            self.ret_(Val("true", "bool"))
        elif key == "enumbox":
            self.ret_(self.refl_class_value(e))
        elif key == "enumsubv":
            dyn_enum_class_issub_value(self, e, views, o, ps[1])
        else:
            self.ret_(Val("true" if enum_class_derives(self, e, key[len("enumsub."):]) else "false", "bool"))
        self.place(rest)
    self.ret_(o if key == "enumbox" else Val("false", "bool"))


def enum_class_derives(self, e: str, target: str) -> bool:
    # does enum class e derive from class target (builtins.<b>: builtin class b), as CPython's
    # does: an IntEnum's or IntFlag's from int, a StrEnum's from str (class_value_chain's records),
    # and an enum class of int or str and Enum from neither IntEnum, StrEnum nor ReprEnum
    if target == "builtins.object":
        return True
    if target == "builtins.int" or target == "builtins.str":
        kinds = ["enum$IntEnum", "enum$IntFlag"] if target == "builtins.int" else ["enum$StrEnum"]
        return any(k in self.classes and self.derives(e, k) for k in kinds)
    return not target.startswith("builtins.") and self.derives(e, target) and target not in enum_mixin_hidden(self, e)


def enum_mixin_hidden(self, e: str) -> list[str]:
    # the classes that the compiler puts between an enum class of int or str and Enum (class
    # C(int, Enum) or C(str, Enum), which the loader derives from lib/enum.py's _IntMixin or
    # _StrMixin): the mixin, IntEnum or StrEnum, and ReprEnum, none of which CPython's C derives
    # from (typed isinstance() of a member and one of them is a compile-time error, expressions.py)
    for m in ["enum$_IntMixin", "enum$_StrMixin"]:
        if m in self.classes and self.derives(e, m):
            return [k for k in self.classes if self.derives(m, k) and not self.derives("enum$Enum", k)]
    return []


def dyn_enum_class_issub_value(self, e: str, views: list[str], o: Val, a: Val) -> None:
    # issubclass() of enum class e, whose EnumType object box o holds, and the class object box
    # a holds: a class's record (of e's builtin bases', int's, str's and object's), or an enum
    # class's EnumType object (e's own: an enum class with members has no subclass)
    at = Val(self.dyn_typeof(a), "dyntype")
    rec = self.label()
    other = self.label()
    self.cbr(self.ptr_cmp("==", at, Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, rec, other)
    self.place(rec)
    k = Val(boxed_class_record(self, a, "type[object]"), "type[object]")
    out = Val("false", "bool")
    # (and the records of the enum classes without members that e derives from, Enum's among
    # them, whose class objects are records: not those an enum class of int or str and Enum
    # derives from only here, enum_mixin_hidden)
    hidden = enum_mixin_hidden(self, e)
    bases = [self.refl_record(b) for b in self.class_value_bases(e, "enum$Enum") if b != e and b not in hidden]
    for r in self.class_value_chain(e, "object") + bases:
        same = self.ptr_cmp("==", k, Val(r, k.t))
        out = same if out.v == "false" else Val(self.scalar("or", [out, same]), "bool")
    self.ret_(out)
    self.place(other)
    for y in views:
        hit = self.label()
        rest = self.label()
        self.cbr(self.ptr_cmp("==", at, Val(self.dyntypes[y], "dyntype")).v, hit, rest)
        self.place(hit)
        self.ret_(self.cmp2("is", o, a))
        self.place(rest)
    self.raise_("TypeError", self.sconst("issubclass() arg 2 must be a class, a tuple of classes, or a union"))


def dyn_enum_class_members(self, key: str, o: Val) -> None:
    # C.<name> (key get.<name>) of an enum class C held as an Any value, its EnumType object: a
    # member or alias of C, as C.<name> reads it in typed code (#1927), where the member can become
    # an Any value: an IntEnum's, IntFlag's or StrEnum's cannot (dyn_boxable), nor here a flag
    # class's, and reading one raises NotImplementedError, as boxing it here would reject programs
    views = [c for c in self.dynclasses if self.enum_view_class(c) != ""]
    if not key.startswith("get.") or len(views) == 0:
        return  # (no code: a program without boxed enum classes keeps its dispatchers)
    name = key[4:]
    t = Val(self.dyn_typeof(o), "dyntype")
    for x in views:
        e = self.enum_view_class(x)
        if name == "__members__":
            # (C.__members__: the mappingproxy of C's members by name that C.__members__ gives in
            # typed code, an object of lib's class; an operation of it whose result cannot become an
            # Any value, a member of an IntEnum among them, raises where it runs (#1945))
            hit = self.label()
            rest = self.label()
            self.cbr(self.ptr_cmp("==", t, Val(self.dyntypes[x], "dyntype")).v, hit, rest)
            self.place(hit)
            self.ret_(self.dyn_box(self.expr(mk("attr", "__members__", self.line, [mk("name", e, self.line, [])]), "")))
            self.place(rest)
            continue
        d = self.classes[e].fdefault.get(name)
        member = d is not None and d.kind in ["enummember", "enumalias"]
        # (a name neither C nor its EnumType object has: CPython's AttributeError of the class)
        missing = d is None and name not in self.classes[e].methods and name not in self.classes[x].ftypes and name not in self.classes[x].methods
        if not member and not missing:
            continue
        hit = self.label()
        rest = self.label()
        self.cbr(self.ptr_cmp("==", t, Val(self.dyntypes[x], "dyntype")).v, hit, rest)
        self.place(hit)
        why = self.dyn_boxable(e) if member else ""
        if member and why == "" and "enum$Flag" in self.classes and self.derives(e, "enum$Flag"):
            # (a flag member as an Any value would compile Flag's operators for an Any operand,
            # which they do not take: every | of Any values of the program would be rejected)
            why = "a flag class's members are not supported as Any values"
        if member and why == "":
            self.ret_(self.dyn_box(self.class_attr(mk("name", e, self.line, []), name)))
        elif member:
            # (no AttributeError, which getattr()'s default would take for a missing name)
            self.raise_("NotImplementedError", self.sconst(f"reading {own_name(e)}.{name} through an Any value is not supported: {why}"))
        else:
            self.raise_("AttributeError", self.sconst(f"type object '{own_name(e)}' has no attribute '{name}'"))
        self.place(rest)


def dyn_enum_class_names(self, key: str, t: Val) -> None:
    # C.__name__, C.__qualname__ or C.__module__ (key get.<that>) of an enum class C held as an
    # Any value, its EnumType object (a _FlagType's, of a flag class), whose box's DynType is that
    # specialization's: C's own names, as C.<that> reads them in typed code (#1927)
    for x in [c for c in self.dynclasses if self.enum_view_class(c) != ""]:
        e = self.enum_view_class(x)
        name = own_name(e) if key == "get.__name__" else self.refl_type_name(e, key[4:])
        hit = self.label()
        rest = self.label()
        self.cbr(self.ptr_cmp("==", t, Val(self.dyntypes[x], "dyntype")).v, hit, rest)
        self.place(hit)
        self.ret_(self.dyn_box(Val(self.sconst(name), "str")))
        self.place(rest)


def dyn_function_names(self, key: str, o: Val) -> None:
    # f.__name__, f.__qualname__ or f.__module__ (key get.<that>) of a function value held as an
    # Any value, which its box's DynType fixes: its def's, closure's or bound method's, as
    # CPython's function and method objects give them, or a builtin method's (whose __module__ is
    # None). A Callable's, whose function the type does not name, is not among these
    typ = Val(self.dyn_typeof(o), "dyntype")
    which = 0 if key == "get.__name__" else 1 if key == "get.__qualname__" else 2
    for ft in [x for x in self.dynfuncs]:
        if ft.startswith("fn[d:"):
            m = ft[5 : ft.find(":", 5)]
            bt = ft[ft.find(":", 5) + 1 : -1]
            names = [m, tname(bt) + "." + m, ""]  # (CPython names the type of its object: bool.bit_length)
        elif ft.startswith("fn[s:") or ft.startswith("fn[k:"):
            # (the names of the function the class that defines it has: a class's own copy of an
            # inherited class method is the same definition, named by that class)
            dot = ft.rfind(".")
            m = ft[dot + 1 : -1]
            owner = ft[5:dot]
            fm = self.classes[owner].methods[m]
            while self.classes[owner].base in self.classes and m in self.classes[self.classes[owner].base].methods and self.classes[self.classes[owner].base].methods[m].node.line == fm.node.line:
                owner = self.classes[owner].base
            fm = self.classes[owner].methods[m]
            q = self.qualname(fm)
            names = [q[q.rfind(".") + 1 :], q, fm.mod if fm.mod != "" else "__main__"]
        elif ft.startswith("fn[b:"):
            path = ft[5:-1]
            short_name = path[path.rfind(".") + 1 :]
            names = [short_name, short_name, path[: path.rfind(".")] if "." in path else "builtins"]
        else:
            fm = dyn_packed_function(self, ft)
            if fm is None:
                continue
            q = self.qualname(fm)
            names = [q[q.rfind(".") + 1 :], q, fm.mod if fm.mod != "" else "__main__"]
        hit = self.label()
        rest = self.label()
        self.cbr(self.ptr_cmp("==", typ, Val(self.dynfnt[ft], "dyntype")).v, hit, rest)
        self.place(hit)
        self.ret_(Val(self.rtdata("pys_dyn_none_box"), DYN) if names[which] == "" else self.dyn_box(Val(self.sconst(names[which]), "str")))
        self.place(rest)


def gen_dyn_percent(self, fmt: Val, args: Val) -> Val:
    # fmt % args, of a str fmt, by lib's printf-style formatting (PERCENT's percent_format), which
    # takes args as an Any value: what CPython's str.__mod__ gives of a format known only at run
    # time, its errors included (the loader adds the module where a module that compiles Any as
    # dynamic values has a %)
    self.add(Ins("init", "", PERCENT))  # (its module's code, as an import runs it: nothing may import it)
    return self.call_fn(self.funcs[PERCENT + "$percent_format"], [], [self.vnode(fmt), self.vnode(args)], "str")


def dyn_generator_arms(self, key: str, o: Val, args: list[Val]) -> None:
    # Iteration of boxed coroutine handles. The internal next dispatcher uses
    # null only for exhaustion; a yielded None is its ordinary non-null box.
    # All generator state, errors and cleanup stay in the existing resume path,
    # as for send() and close(), which a method call's dispatchers find too.
    method = key[key.find(".") + 1 : key.rfind(".")] if key.startswith("call.") or key.startswith("has.") else ""
    value = key == "nextvalue" and stop_kept(self)  # (next(g), as typed code's raises its StopIteration)
    if key != "iter" and key != "next" and method != "send" and method != "close" and not value:
        return
    typ = Val(self.dyn_typeof(o), "dyntype")
    for t in [x for x in self.dyntypes if is_gen(x)]:
        hit = self.label()
        miss = self.label()
        self.cbr(self.ptr_cmp("==", typ, Val(self.dyntypes[t], "dyntype")).v, hit, miss)
        self.place(hit)
        if key == "iter":
            self.ret_(o)
        elif value:
            self.ret_(self.dyn_box(self.gen_next_value(self.dyn_payload(o, t), Val("", ""))))
        elif key == "next":
            done = self.label()
            handle = self.dyn_payload(o, t)
            promise = self.gen_next(handle, done)
            self.ret_(self.dyn_box(self.gen_value(promise, gelem(t))))
            self.place(done)
            self.ret_(Val("null", DYN))
        elif key.startswith("has."):
            self.ret_(Val("null", DYN))  # (a method, which call.<m>.<shape> calls)
        else:
            dyn_generator_call(self, key, method, self.dyn_payload(o, t), args)
        self.place(miss)


def dyn_generator_call(self, key: str, method: str, handle: Val, args: list[Val]) -> None:
    # g.send(v) or g.close() of a generator held in Any, as typed code compiles them (gen_send,
    # gen_close), with CPython's TypeError for other arguments, once they are evaluated. A
    # generator whose send type is None takes None: send(None) is next(g), and another value
    # raises CPython's TypeError where g has not started. A started one resumes so too where no
    # generator function of its type uses a yield's value (or yields from another, which CPython
    # sends it on to): its value is unread, as in CPython. Else another value raises the
    # TypeError that typed code's send() of it reports at compile time (genreads)
    n = shape_npos(key)
    named = len(shape_kws(key))
    if named > 0:
        self.raise_("TypeError", self.sconst(f"generator.{method}() takes no keyword arguments"))
        return
    if method == "close":
        if n != 0:
            self.raise_("TypeError", self.sconst(f"generator.close() takes no arguments ({n} given)"))
            return
        dyn_generator_close(self, handle)
        return
    if n != 1:
        self.raise_("TypeError", self.sconst(f"generator.send() takes exactly one argument ({n} given)"))
        return
    if gsend(handle.t) != "None":
        self.ret_(self.dyn_box(self.gen_send(handle, [self.vnode(args[0])])))
        return
    p = self.gen_promise(handle)
    fresh = self.num_cmp("==", Val(self.mload("int", self.maddr("int", p, str(GENSTATE))), "int"), Val(str(GENNEW), "int")).v
    some = self.scalar("xor", [Val(self.dyn_test(args[0], ["None"]), "bool"), Val("true", "bool")])
    self.guard(self.scalar("and", [Val(fresh, "bool"), Val(some, "bool")]), "TypeError: can't send non-None value to a just-started generator")
    if handle.t in self.genreads or "" in self.genreads:
        self.guard(some, "TypeError: cannot send a value other than None to a generator whose send type is None: annotate its generator function -> Generator[Y, S, R]")
    self.ret_(self.dyn_box(self.gen_next_value(handle, Val("", ""))))


def dyn_standin_index(self, o: Val) -> None:
    # (body of @dyn.standin: reflection's refl_standin_of) the STANDIN_TYPES index of the
    # generator that Any value o holds (gen_standin_index), 0 where o is no stand-in's generator
    typ = Val(self.dyn_typeof(o), "dyntype")
    for t in [x for x in self.dyntypes if is_gen(x)]:
        hit = self.label()
        miss = self.label()
        self.cbr(self.ptr_cmp("==", typ, Val(self.dyntypes[t], "dyntype")).v, hit, miss)
        self.place(hit)
        self.ret_(self.gen_standin_index(self.dyn_payload(o, t)))
        self.place(miss)
    self.ret_(Val("0", "int"))


def dyn_generator_close(self, handle: Val) -> None:
    # g.close() of a generator held in Any: typed code's close (gen_close), and its value, which
    # typed code does not take: as CPython 3.13 gives it, what the generator returns where close()
    # resumed it in a try (GENCLEAN) and it returned (its command still close's: an exception that
    # ends it clears it), else None. The value's type is the return type of the generator function
    # that made g, told by g's name (GENNAME) among those of handle's type; None where none of them
    # returns a value, or functions of one name return different types
    p = self.gen_promise(handle)
    s0 = self.mload("int", self.maddr("int", p, str(GENSTATE)))
    rets: dict[str, str] = {}
    mixed: list[str] = []
    for x in [fn for fn in self.fns if fn.coro and fn.f.ret == handle.t]:
        nm = self.gen_name_ref(x.f)  # (the constant whose object GENNAME holds: gen_gen_begin)
        if nm in rets and rets[nm] != x.f.gret:
            mixed.append(nm)
        rets[nm] = x.f.gret
    names = [nm for nm in rets if nm not in mixed and rets[nm] != "None" and rets[nm] != ""]
    returned = len(names) > 0 and self.eh  # (read below, which forgets it, else forgotten there)
    self.gen_close(handle, returned)
    if len(names) == 0 or not self.eh:
        self.ret_(self.dyn_box(Val("null", "None")))
        return
    cmd = self.mload("int", self.maddr("int", p, str(GENCMD)))
    closed = self.scalar("and", [self.num_cmp("==", Val(s0, "int"), Val(str(GENCLEAN), "int")), self.num_cmp("==", Val(cmd, "int"), Val(str(GENCLOSEC), "int"))])
    hit = self.label()
    none = self.label()
    self.cbr(closed, hit, none)
    self.place(hit)
    name = Val(self.mload("str", self.maddr("int", p, str(GENNAME))), "str")
    for nm in names:
        arm = self.label()
        nxt = self.label()
        self.cbr(self.ptr_cmp("==", name, Val(nm, "str")).v, arm, nxt)
        self.place(arm)
        self.ret_(self.dyn_box(self.gen_returned(handle, rets[nm])))
        self.place(nxt)
    self.br(none)
    self.place(none)
    self.gen_forget(p)
    self.ret_(self.dyn_box(Val("null", "None")))


def gen_dyn_reflected(self, f: FnInfo, c: str, r: str, a: Val, b: Val, ok: str) -> None:
    # dispatcher f's case for a right operand b of class c, where ok holds too: b.r(a), the
    # reflected method r of b's class
    hit = self.label()
    nxt = self.label()
    tb = self.ptr_cmp("==", Val(self.dyn_typeof(b), "dyntype"), Val(self.dyntypes[c], "dyntype"))
    if c == COMPLEXC:
        # (lib's complex takes a number only, CPython's returning NotImplemented for another value,
        # whose TypeError the fallback raises: "a" + 1j concatenates no str)
        ok = self.scalar("and", [Val(ok, "bool"), Val(self.dyn_test(a, ["int", "bool", "float"]), "bool")])
    if c == BYTEARRAYC and r == "__rmul__":
        # (a str, a list or a tuple on the left repeats by its own count, which a bytearray is not:
        # the fallback's TypeError)
        ok = self.scalar("and", [Val(ok, "bool"), Val(self.scalar("xor", [Val(dyn_sequence(self, a), "bool"), Val("true", "bool")]), "bool")])
    self.cbr(tb.v if ok == "true" else self.scalar("and", [tb, Val(ok, "bool")]), hit, nxt)
    self.place(hit)
    x = self.dyn_payload(b, c)
    # (a complex number takes the number's float, as TO_COMPLEX converts it, also a promoting int
    # too wide for the int its reflected method's parameter holds: lib/_pystachy_complex.py; a
    # bytearray takes its count as CPython's sequence_repeat converts it: bytearray_count)
    arg = self.dyn_float(a) if c == COMPLEXC else bytearray_count(self, a) if c == BYTEARRAYC and r == "__rmul__" else a
    self.dyn_return(f, self.expr(mk("call", "", self.line, [mk("attr", r, self.line, [self.vnode(x)]), self.vnode(arg)]), ""))
    self.place(nxt)


def gen_dyn_fn_arms(self, f: FnInfo, key: str, o: Val, args: list[Val]) -> None:
    # the cases of dispatcher callv.<shape> for the function values boxed: each called as its own
    # type calls it (defaults, a closure's env, a bound method's object), or the TypeError of a
    # call whose arguments do not fit its parameters
    t = Val(self.dyn_typeof(o), "dyntype")
    for ft in [x for x in self.dynfuncs]:
        hit = self.label()
        nxt = self.label()
        self.cbr(self.ptr_cmp("==", t, Val(self.dynfnt[ft], "dyntype")).v, hit, nxt)
        self.place(hit)
        if ft.startswith("fn[d:"):
            dyn_bound_call(self, f, key, ft, o, args)
            self.place(nxt)
            continue
        if ft.startswith("fn[b:"):
            dyn_builtin_fn_call(self, f, key, ft, args)
            self.place(nxt)
            continue
        if ft.startswith("fn[s:") or ft.startswith("fn[k:"):
            # (a static method: its class's call of it; a class method: the call of the class it is
            # bound to, which its box holds; as the class object's call.<m>.<shape> calls them)
            dot = ft.rfind(".")
            cls = Val(self.refl_class_value(ft[5:dot]).v if ft.startswith("fn[s:") else boxed_class_record(self, o, DYN), DYN)
            call = self.dyn_dispatcher(f"call.{ft[dot + 1 : -1]}.{key[len('callv.') :]}", [DYN] * (len(args) + 1), DYN, ft[dot + 1 : -1])
            self.dyn_return(f, self.dyn_call(call, [cls] + args))
            self.place(nxt)
            continue
        if ft == f"fn[m:{COMPLEXC}.__init__]":
            # (object.__init__ of a complex number, bound, m = x.__init__: it takes any arguments,
            # which the caller evaluated, and returns None, as the call.__init__ arm does)
            self.dyn_return(f, Val("null", "None"))
            self.place(nxt)
            continue
        an = self.dyn_call_args(key, args)
        bad = self.dyn_fn_takes(ft, key, an)
        if bad != "":
            i = bad.find(": ")
            self.raise_(bad[:i], self.sconst(bad[i + 2 :]))
        else:
            x = Val("null", ft) if ft.startswith("fn[f:") else self.dyn_payload(o, ft)
            self.dyn_return(f, self.obj_call(x, an, ""))
        self.place(nxt)


def gen_dyn_supports(self, c: str, key: str, dunder: str, nargs: int) -> bool:
    # does class c have a case in dispatcher key: it defines the dunder (or the attribute, or the
    # method, whatever the arguments: a call that does not fit raises its TypeError) the
    # operation runs
    if key.endswith(".promote"):
        key = key[:-8]
    ci = self.classes[c]
    if key.startswith("cmp."):
        own = self.dynfns[key].ptypes[1]
        # Same-hierarchy comparisons already use the typed helper, not @o.x.
        if self.derives(c, own) or self.derives(own, c):
            return False
        if dyn_xkind(self, own, dunder):
            return dyn_xpeer(self, own, c, dunder)
        method = self.classes[own].methods[dunder]
        canonical = method.ptypes[1] if method.ptypes[1] in self.classes else own
        expected = comparison_layout(self.classes[canonical])
        actual = comparison_layout(ci)
        fields: list[str] = []
        proof = comparison_project(method.node.kids[2], method.params[0], method.params[1], self.funcs, self.gtypes)
        if not comparison_fields(proof, method.params[1], fields):
            return False
        for field in fields:
            if field not in expected:
                inferred = comparison_property_type(self, self.classes[canonical], field)
                if inferred != "":
                    expected[field] = inferred
            if field not in actual:
                inferred = comparison_property_type(self, ci, field)
                if inferred != "":
                    actual[field] = inferred
        # Retry proven builtin field operations with their actual layouts.
        # Filter other differing-field uses before attempting a specialization,
        # so incompatible operations do not add a failed restart per class.
        compatible = [a for a in fields if a in actual and a in expected and
                      (actual[a] == expected[a] or
                       (self.ueq_type(actual[a]) and self.ueq_type(expected[a])) or
                       (comparison_walkable(actual[a], self.classes) and comparison_walkable(expected[a], self.classes)) or
                       comparison_sets(actual[a], expected[a]))]
        # Small and promoting integer fields have the same Python operations.
        # Their concrete adapter still reads and writes each original layout,
        # using normal coercion and field widening where an operation needs it.
        different = [a for a in compatible if actual[a] != expected[a] and not (actual[a] in ["int", BIG] and expected[a] in ["int", BIG])]
        if len(different) > 0:
            receiver = comparison_layout(self.classes[own])
            for field in fields:
                if field not in receiver:
                    inferred = comparison_property_type(self, self.classes[own], field)
                    if inferred != "":
                        receiver[field] = inferred
            own_fields = {a: receiver[a] for a in receiver if self.ueq_type(receiver[a]) or comparison_walkable(receiver[a], self.classes) or (is_set(receiver[a]) and builtin_key(selem(receiver[a])))}
            peer_fields = {a: actual[a] for a in actual if self.ueq_type(actual[a]) or comparison_walkable(actual[a], self.classes) or (is_set(actual[a]) and builtin_key(selem(actual[a])))}
            if not comparison_equalities(proof, method.params[0], method.params[1], different, own_fields, peer_fields, self.classes, "len" not in method.params and not self.bound("len"), self.nts):
                return False
        if len(compatible) == len(fields):
            return True
        # Missing-read provenance is attached to the proven source accesses,
        # including stable aliases and captured operands, before specialization.
        missing = [a for a in fields if a not in ci.ftypes and a not in ci.methods]
        return len(missing) > 0 and all(a in expected for a in missing) and "__getattr__" not in ci.methods and "__getattribute__" not in ci.methods and all(a in missing or a in compatible for a in fields) and (ci.slotlimit or "frozen" in ci.dcopts or comparison_reads(proof, method.params[1], missing))
    if key.startswith("get."):
        a = key[4:]
        return a in ci.ftypes or (a in ci.methods and (ci.methods[a].prop or (ci.methods[a].deco in ["", "staticmethod", "classmethod"] and ci.methods[a].bad == "")))  # (a method's: the bound method; a static method's function, a class method's bound to the class)
    if key.startswith("set."):
        a = key[4:]
        return a in ci.ftypes or (a in ci.methods and ci.methods[a].prop)  # (a property's setter, or CPython's error without one)
    if key.startswith("call.") or key.startswith("has."):
        m = key[key.find(".") + 1 : key.rfind(".")]
        if m in ci.ftypes and m not in ci.methods:
            return True  # (a field, whose value the call calls as a function value: dyn_arm)
        if m not in ci.methods or ci.methods[m].prop:
            return False
        return ci.methods[m].bad == "" and len(ci.methods[m].defaults) >= len(ci.methods[m].params)  # (has.: CPython's lookup finds it)
    if key.startswith("callv."):
        return "__call__" in ci.methods and ci.methods["__call__"].bad == ""
    if key == "reversed" and c == RANGEC:
        return True
    if key == "callable":
        return "__call__" in ci.methods
    if key == "number":
        return c == COMPLEXC or any(m in ci.methods for m in NUMBER_SLOTS)
    if key == "truth":
        return "__bool__" in ci.methods or "__len__" in ci.methods
    if key == "lengthhint":
        return "__len__" in ci.methods or "__length_hint__" in ci.methods
    if key == "str":
        return "__str__" in ci.methods or "__repr__" in ci.methods
    if key == "int" or key == "float" or key == "real":
        return dunder in ci.methods or "__index__" in ci.methods
    if key.split(".")[0] == "floor" or key.split(".")[0] == "ceil":
        return dunder in ci.methods or "__float__" in ci.methods or "__index__" in ci.methods
    if key.startswith("iop"):
        return ("__i" + dunder[2:]) in ci.methods or dunder in ci.methods
    if key.startswith("hasattr."):
        return True  # (every class answers, also where its objects lack the attribute)
    return dunder in ci.methods


def gen_dyn_takes(self, fm: FnInfo, own: int, nargs: int) -> bool:
    # can function fm be called with own values (its object) and nargs positional arguments, as
    # arity finds them: no case calls a method with arguments it would reject when compiled
    if fm.bad != "" or len(fm.defaults) < len(fm.params):
        return False
    np = len(fm.params)
    last = fm.vararg if fm.vararg >= 0 else fm.npos if fm.npos >= 0 else np
    last = min(last, fm.kwarg) if fm.kwarg >= 0 else last
    required = len([j for j in range(last) if fm.defaults[j].kind == "noann"])
    kwreq = [j for j in range(last, np) if j != fm.vararg and j != fm.kwarg and fm.defaults[j].kind == "noann"]
    given = own + nargs
    return len(kwreq) == 0 and given >= required and (fm.vararg >= 0 or given <= last)


def gen_dyn_arity(self, fm: FnInfo, own: int, nargs: int) -> str:
    # CPython's TypeError message for a call of fm with own values (its object) and nargs
    # positional arguments that dyn_takes rejects, as arity words it for a typed call: too many
    # positional arguments, else the missing positional, then keyword-only, parameters
    np = len(fm.params)
    last = fm.vararg if fm.vararg >= 0 else fm.npos if fm.npos >= 0 else np
    last = min(last, fm.kwarg) if fm.kwarg >= 0 else last
    given = own + nargs
    off = 1 if fm.deco == "classmethod" else 0  # (cls, which CPython counts and fm.params leaves out)
    if fm.vararg < 0 and given > last:
        dflt = len([j for j in range(last) if fm.defaults[j].kind != "noann"])
        takes = f"from {last + off - dflt} to {last + off}" if dflt > 0 else str(last + off)
        plural = "s" if dflt > 0 or last + off != 1 else ""
        return f"{self.fname(fm)}() takes {takes} positional argument{plural} but {given + off} {'was' if given + off == 1 else 'were'} given"
    for kind in ["positional", "keyword-only"]:
        miss = [fm.params[j] for j in range(np) if ((given <= j and j < last) if kind == "positional" else j >= last) and j != fm.vararg and j != fm.kwarg and fm.defaults[j].kind == "noann"]
        if len(miss) > 0:
            names = "'" + "', '".join(miss) + "'"
            if len(miss) == 2:
                names = f"'{miss[0]}' and '{miss[1]}'"
            elif len(miss) > 2:
                names = "'" + "', '".join(miss[:-1]) + f"', and '{miss[-1]}'"
            return f"{self.fname(fm)}() missing {len(miss)} required {kind} argument{'s' if len(miss) != 1 else ''}: {names}"
    return f"{self.fname(fm)}() cannot take {nargs} positional argument{'s' if nargs != 1 else ''}"


def gen_dyn_bind(self, fm: FnInfo, own: int, key: str, an: list[Node]) -> str:
    # CPython's TypeError for call dispatcher key's case of method fm, with own values (its
    # object) and the arguments an, or "" where they fit its parameters: positional arguments as
    # dyn_takes counts them, keyword arguments as a typed call binds them (arity_error), and a
    # keyword argument named twice as CPython merges them first (dup_kw)
    dup = dup_kw(key)
    if dup >= 0:
        return f"{fm.mod if fm.mod != '' else '__main__'}.{self.qualname(fm)}() got multiple values for keyword argument '{shape_kws(key)[dup]}'"
    if len(shape_kws(key)) == 0 or fm.bad != "" or len(fm.defaults) < len(fm.params):
        return "" if self.dyn_takes(fm, own, len(an)) else self.dyn_arity(fm, own, len(an))
    return self.arity_error(fm, own, an)


def gen_dyn_call_args(self, key: str, args: list[Val]) -> list[Node]:
    # the boxed arguments args of call dispatcher key's case, as the arguments of the call it
    # compiles: the positional ones, then each keyword argument by its name (call_shape)
    n = shape_npos(key)
    ks = shape_kws(key)
    return [self.vnode(a) for a in args[:n]] + [mk("kw", ks[j], self.line, [self.vnode(args[n + j])]) for j in range(len(ks))]


def gen_dyn_arm(self, f: FnInfo, key: str, dunder: str, x: Val, args: list[Val]) -> None:
    # class x.t's case of dispatcher key: its own operation on the object x, then return
    if key.endswith(".promote"):
        key = key[:-8]
    if key == "round" or key == "roundn":
        # round(x, None) calls x.__round__() too, as CPython's builtin_round_impl does
        fm = self.classes[x.t].methods[dunder]
        if key == "roundn":
            given = self.label()
            nodigits = self.label()
            self.cbr(self.dyn_test(args[0], ["None"]), nodigits, given)
            self.place(given)
            dyn_round_arm(self, f, fm, x, args)
            self.place(nodigits)
        dyn_round_arm(self, f, fm, x, [])
        return
    if key.startswith("hasattr."):
        # (as hasattr() of a typed object of the class answers, which may run a property's getter or
        # its __getattr__; optional, as update's case is)
        attempt = f"protocol:{x.t}.hasattr.{dunder}"
        if self.is_declined(attempt):
            self.raise_("NotImplementedError", self.sconst(f"hasattr() of '{dunder}' on a {short(x.t)} through Any is not supported: it cannot be compiled for its class"))
            return
        xouter = self.xtry
        self.xtry = attempt
        self.dyn_return(f, self.refl_hasattr_lit(x, dunder, True))
        dyn_xtry_end(self, xouter)
        return
    if key == "update":
        # (optional, as an iteration protocol's case is: a class whose keys() and [] do not compile
        # for this makes no program fail to compile, and raises where it is merged)
        attempt = f"protocol:{x.t}.keys"
        if self.is_declined(attempt):
            self.raise_("TypeError", self.sconst(f"dict.update() of a {short(x.t)} through Any is not supported: its keys() and [] cannot be compiled for it"))
            return
        xouter = self.xtry
        self.xtry = attempt
        dyn_merge_arm(self, f, x, args[0])
        dyn_xtry_end(self, xouter)
        return
    if key in ["iter", "next", "nextvalue", "reversed"]:
        protocol_method = "__iter__" if key == "iter" else "__reversed__" if key == "reversed" else "__next__"
        attempt = f"protocol:{x.t}.{protocol_method}"
        if self.is_declined(attempt):
            self.raise_("TypeError", self.sconst(f"{short(x.t)}.{protocol_method} through Any is not supported: its body cannot be compiled"))
            return
        xouter = self.xtry
        self.xtry = attempt
        dyn_iteration_arm(self, f, key, x)
        dyn_xtry_end(self, xouter)
        return
    if x.t == BYTEARRAYC and (key in ["getitem", "setitem", "delitem"] or key in ["op" + str(BINOPS["*"]), "iop" + str(BINOPS["*"])]):
        bytearray_arm(self, f, key, dunder, x, args)
        return
    line = self.line
    xn = self.vnode(x)
    # (a call's dispatcher, by its shape: "callable" is callable()'s, which passes no arguments)
    an = self.dyn_call_args(key, args) if key.startswith("call.") or key.startswith("callv.") else [self.vnode(a) for a in args]
    if key == "hintindex":
        fm = self.classes[x.t].methods["__index__"]
        own = 0 if fm.deco != "" else 1
        if fm.bad == "" and len(fm.defaults) >= len(fm.params) and not self.dyn_takes(fm, own, 0):
            # An unrelated boxed class must not invalidate another object's
            # length hint. An active bad signature raises inside the hint's try.
            self.raise_("TypeError", self.sconst(self.dyn_arity(fm, own, 0)))
            return
        r = self.expr(mk("call", "", line, [mk("attr", "__index__", line, [xn])]), "")
        self.ret_(dyn_hint_result(self, r, False))
        return
    if key.startswith("cmp."):
        receiver = args[0]
        attempt = f"{receiver.t}.{dunder}:concrete:{x.t}"
        if self.is_declined(attempt):
            self.ret_(Val("3", "int"))
            return
        xouter = self.xtry
        self.xtry = attempt
        if dyn_xkind(self, receiver.t, dunder):
            # (lib's deque or mapping and another of its kind, dyn_xpeer: their items. CPython asks
            # a subclass on the right first, its reflected method: for lib's deque and a program's
            # subclass of it that takes that method from lib, x's items come first, with the
            # reflected operator; one that defines it answers first (dyn_xreflect), and where it
            # declines, the deque's own method compares its items with x's)
            first = receiver
            second = x
            m = dunder
            if dyn_xdeque(self, receiver.t) and not dyn_xdeque(self, x.t):
                reflected = XREFLECT[dunder]
                if dyn_xdeque_lib(self, x.t, reflected):
                    first = x
                    second = receiver
                    m = reflected
                elif x.t in self.xobj and dyn_xdefers(self, x.t, reflected):
                    dyn_xreflect(self, x, receiver, reflected)
                else:
                    dyn_xtry_end(self, xouter)
                    self.ret_(Val("2", "int"))
                    return
            same = dyn_xwalk(self, first, second, m) if dyn_xdeque_base(self, first.t) else dyn_xequal(self, first, second)
            dyn_xtry_end(self, xouter)
            self.ret_(Val(self.select(same.v, Val("1", "int"), Val("0", "int")), "int"))
            return
        # Preserve typed storage and aliasing; no field is copied or reboxed. Keep
        # each failed arm separate from the generic and annotated typed attempts.
        original = self.classes[receiver.t].methods[dunder]
        canonical = original.ptypes[1] if original.ptypes[1] in self.classes else receiver.t
        fields: list[str] = []
        comparison_fields(original.node.kids[2], original.params[1], fields)
        method = self.instance(original, [receiver.t, x.t], [], cmpfields=canonical)
        condition = self.truth(self.call_fn(method, [receiver, x], [], direct=True))
        dyn_xtry_end(self, xouter)
        self.ret_(Val(self.select(condition, Val("1", "int"), Val("0", "int")), "int"))
        return
    if key.split(".")[0] in ["floor", "ceil", "trunc"]:
        dyn_rounding_arm(self, f, key, dunder, x, xn, line)
        return
    if key == "int" or key == "float" or key == "real":
        if dunder not in self.classes[x.t].methods:
            dunder = "__index__"
    if key in ["un3", "int", "float", "real", "index"]:
        fm = self.classes[x.t].methods[dunder]
        own = 0 if fm.deco != "" else 1
        if fm.bad == "" and len(fm.defaults) >= len(fm.params) and not self.dyn_takes(fm, own, len(an)):
            # A boxed class's protocol signature fails only if this arm is selected,
            # after the operand has been evaluated, as an ordinary dynamic call does.
            self.raise_("TypeError", self.sconst(self.dyn_arity(fm, own, len(an))))
            return
    if key in ["int", "float", "real", "index"]:
        r = numeric_result(self, self.expr(mk("call", "", line, [mk("attr", dunder, line, [xn])]), ""), dunder, x.t)
        if not self.term:
            self.dyn_return(f, self.as_float(r) if key == "float" or key == "real" else r)
        return
    if key.startswith("get.") and key[4:] not in self.classes[x.t].ftypes and key[4:] in self.classes[x.t].methods and self.classes[x.t].methods[key[4:]].deco in ["staticmethod", "classmethod"]:
        self.dyn_return(f, dyn_class_method_value(self, x.t, key[4:]))
        return
    if key.startswith("get."):
        r = self.expr(mk("attr", key[4:], line, [xn]), "")
    elif key.startswith("set.") and x.t == COMPLEXC:
        # (CPython's complex has real and imag read-only, whose typed stores are compile errors:
        # at run time here, as this dispatcher serves the objects of other classes too)
        self.raise_("AttributeError", self.sconst("readonly attribute"))
        return
    elif key.startswith("set."):
        self.assign(mk("attr", key[4:], line, [xn]), args[0])
        r = Val("null", "None")
    elif key.startswith("has.") and key[4 : key.rfind(".")] not in self.classes[x.t].methods and self.dyn_boxable(self.rec_type(self.classes[x.t].ftypes[key[4 : key.rfind(".")]])) == "":
        r = self.dyn_box(self.expr(mk("attr", key[4 : key.rfind(".")], line, [xn]), ""))  # (a field's value, which the call calls)
    elif key.startswith("has."):
        r = Val("null", DYN)  # (a method, which call.<m>.<n> calls, or a field no box holds, whose call raises there)
    elif key.startswith("call.__init__.") and x.t == COMPLEXC:
        # (object.__init__ of a complex number, which complex_new made, as calls.py compiles a typed
        # one: it takes any arguments, which its caller evaluated, and returns None)
        r = Val("null", "None")
    elif key.startswith("call.") and key[5 : key.rfind(".")] not in self.classes[x.t].methods:
        # a field's value, called as a function value is (callv.<shape>), or CPython's TypeError
        # for one that no box holds, which is not callable either
        v = self.expr(mk("attr", key[5 : key.rfind(".")], line, [xn]), "")
        if self.dyn_boxable(self.rec_type(v.t)) != "":
            self.raise_("TypeError", self.sconst(f"'{tname(self.rec_type(v.t))}' object is not callable"))
            return
        r = self.dyn_call(self.dyn_dispatcher(f"callv.{key[key.rfind('.') + 1 :]}", [DYN] * (len(args) + 1), DYN, "__call__"), [v] + args)
    elif key.startswith("call."):
        fm = self.classes[x.t].methods[key[5 : key.rfind(".")]]
        own = 0 if fm.deco != "" else 1
        bad = self.dyn_bind(fm, own, key, an)
        if bad != "":
            # (arguments that do not fit its parameters: CPython's TypeError, once they are evaluated)
            self.raise_("TypeError", self.sconst(bad))
            return
        if dyn_exact_method(self, x.t, fm):
            # (a static or class method that a class deriving from x.t overrides, or one whose
            # cls a deriving class's objects would bind anew: a typed o.m() is not dispatched on
            # the object's class and is rejected, but this case's class is the object's own)
            r = self.class_call(mk("name", x.t, line, []), key[5 : key.rfind(".")], an, "")
        else:
            r = self.expr(mk("call", "", line, [mk("attr", key[5 : key.rfind(".")], line, [xn])] + an), "")
    elif key == "callable" or key == "number":
        r = Val("true", "bool")
    elif key == "slice" and x.t == BYTEARRAYC:
        # a bytearray's slice: lib/_pystachy_bytearray.py's _getslice, of its bounds converted as
        # CPython's PySlice_Unpack converts them: the step first (a zero step's ValueError before
        # either bound), then start and stop, None where one was left out
        st = written_bound(self, args[2], False)
        lo = written_bound(self, args[0], True)
        hi = written_bound(self, args[1], True)
        r = self.protocol(x, "_getslice", [lo, hi, st])
    elif key == "slice":
        self.raise_("TypeError", self.sconst(f"slicing an object is not supported: {short(x.t)}.__getitem__ would take a slice object, which Pystachy does not have"))
        return
    elif key.startswith("callv.") and dup_kw(key) >= 0:
        # The keyword merge fails before __call__ binds: CPython names the instance with str().
        msg = self.concat([self.to_str(x), Val(self.sconst(f" got multiple values for keyword argument '{shape_kws(key)[dup_kw(key)]}'"), "str")])
        self.raise_("TypeError", msg.v)
        return
    elif key.startswith("callv.") and self.dyn_bind(self.classes[x.t].methods["__call__"], 1, key, an) != "":
        # (arguments that do not fit __call__'s parameters: CPython's TypeError)
        self.raise_("TypeError", self.sconst(self.dyn_bind(self.classes[x.t].methods["__call__"], 1, key, an)))
        return
    elif key == "truth":
        r = Val(self.truth(x), "bool")
    elif key == "str":
        r = self.to_str(x)
    elif key == "lengthhint":
        dyn_length_hint(self, x)
        return
    elif key == "len":
        attempt = f"protocol:{x.t}.__len__"
        if self.is_declined(attempt):
            self.raise_("TypeError", self.sconst(f"{short(x.t)}.__len__ through Any is not supported: its body cannot be compiled"))
            return
        xouter = self.xtry
        self.xtry = attempt
        r = self.objlen(x)
        dyn_xtry_end(self, xouter)
    elif key.startswith("iop") and ("__i" + dunder[2:]) in self.classes[x.t].methods:
        r = self.expr(mk("call", "", line, [mk("attr", "__i" + dunder[2:], line, [xn])] + an), "")
    elif key == "contains":
        r = Val(self.truth(self.expr(mk("call", "", line, [mk("attr", dunder, line, [xn])] + an), "")), "bool")
    else:
        r = self.expr(mk("call", "", line, [mk("attr", dunder, line, [xn])] + an), "")
    e = self.enum_view_class(x.t)
    if e != "" and f.ret == DYN and not self.term and self.dyn_boxable(self.rec_type(r.t)) != "":
        # (a member that an IntEnum's, StrEnum's or IntFlag's EnumType object gives by a call or a
        # subscript, which cannot become an Any value: NotImplementedError at run time, as reading
        # one is (dyn_enum_class_members), not a compile-time error, which would reject every
        # program that holds the class in Any and calls or subscripts any Any value (#1940))
        self.raise_("NotImplementedError", self.sconst(f"{dunder} of enum class {own_name(e)} through an Any value is not supported: {self.dyn_boxable(self.rec_type(r.t))}"))
        return
    if f.ret == DYN and not self.term and key.startswith("call.") and self.dyn_boxable(self.rec_type(r.t)) != "" and lib_fresh_method(self, x.t, dunder):
        # (a new list or dict that a lib container's method makes, as its keys() and items() do:
        # the boxes of its items, as a builtin's fresh result gives them; one whose items the
        # container still holds, typed containers, remains a NotImplementedError here)
        r = self.dyn_fresh_items(r)
    self.dyn_return(f, r)


def bytearray_arm(self, f: FnInfo, key: str, dunder: str, x: Val, args: list[Val]) -> None:
    # a bytearray's item or repetition through Any: its index, a stored byte and a repeat count
    # converted as CPython's bytearray converts them (an object's by its __index__(), the index
    # before the byte; where ints promote, an index past 64 bits CPython's IndexError and a byte
    # past them its ValueError, before either is narrowed), then the class's own method of the
    # int (lib/_pystachy_bytearray.py)
    if key in ["getitem", "setitem", "delitem"]:
        an = [self.vnode(bytearray_index(self, args[0]))]
        if key == "setitem":
            an.append(self.vnode(bytearray_byte(self, self.dyn_index(args[1], "TypeError: 'NoneType' object cannot be interpreted as an integer", True))))
        method = dunder
    else:
        an = [self.vnode(bytearray_count(self, args[0]))]
        method = "__imul__" if key.startswith("iop") else "__mul__"
    self.dyn_return(f, self.expr(mk("call", "", self.line, [mk("attr", method, self.line, [self.vnode(x)])] + an), ""))


def bytearray_yields(self, c: str, inplace: bool) -> bool:
    # does + (+= where inplace) of an object of class c on the left ask the right operand's
    # __radd__ before c's own method: a bytearray's does, as CPython's bytearray concatenates by
    # its sequence slots and has no number slot for + or +=, which binary_op1 asks first. So does +
    # of a subclass that defines neither __add__ nor __radd__ (either gives its class the number
    # slot, whose __add__, bytearray's, raises for another operand rather than declines). A
    # subclass's += does not: its class takes bytearray's __iadd__ as its number slot
    if c == BYTEARRAYC:
        return True
    if inplace or BYTEARRAYC not in self.classes or not self.derives(c, BYTEARRAYC):
        return False
    ms = self.classes[c].methods
    return "__radd__" not in ms and ms["__add__"] is self.classes[BYTEARRAYC].methods["__add__"]


NUMBER_SLOTS = ["__index__", "__int__", "__float__"]


def number_type(self, t: str) -> bool:
    # is a value of static type t a number as CPython's PyNumber_Check takes one: an int, a bool, a
    # float or a complex number, or an object of a class with __index__, __int__ or __float__
    return t in ["int", "bool", "float", BIG, COMPLEXC] or (t in self.classes and any(m in self.classes[t].methods for m in NUMBER_SLOTS))


def dyn_number(self, v: Val) -> str:
    # i1: is Any value v a number as CPython's PyNumber_Check takes one (number_type), by its box:
    # a class's object by its class, also one boxed after this test is compiled (the dispatcher's)
    return self.dyn_call(self.dyn_dispatcher("number", [DYN], "bool", ""), [v]).v


def bytearray_index(self, v: Val) -> Val:
    # Any value v as a bytearray's item index, as CPython's PyNumber_AsSsize_t(v, IndexError)
    # converts it: an int's value or an object's __index__() (dyn_index), one past 64 bits (where
    # ints promote) its IndexError, which names v's type
    i = self.dyn_index(v, "TypeError: bytearray indices must be integers or slices, not NoneType", True)
    if i.t == BIG:
        fits = self.label()
        wide = self.label()
        self.cbr(self.big_fits([i]), fits, wide)
        self.place(wide)
        self.raise_("IndexError", self.concat([Val(self.sconst("cannot fit '"), "str"), self.dyn_type_name(v), Val(self.sconst("' into an index-sized integer"), "str")]).v)
        self.place(fits)
        i = self.big_lo(i)
    return i


def bytearray_byte(self, x: Val) -> Val:
    # int x checked to be a byte (ValueError), as CPython's _getbytevalue checks it: a promoting
    # int (where the program's ints promote) before it is narrowed, so that one past 64 bits is
    # out of range too rather than an OverflowError
    if x.t == BIG:
        self.guard(self.scalar("xor", [Val(self.big_fits([x]), "bool"), Val("true", "bool")]), "ValueError: byte must be in range(0, 256)")
        x = self.big_lo(x)
    low = self.num_cmp("<", x, Val("0", "int")).v
    high = self.num_cmp(">", x, Val("255", "int")).v
    self.guard(self.scalar("or", [Val(low, "bool"), Val(high, "bool")]), "ValueError: byte must be in range(0, 256)")
    return x


def bytearray_count(self, v: Val) -> Val:
    # Any value v as a bytearray's repeat count, as CPython's sequence_repeat takes it: an int's
    # value, a bool's 0 or 1, an object's __index__() (repeat_count), else its TypeError
    # (a bool's payload read as a bool, an int unboxed as dyn_index unboxes it: where a module
    # promotes ints, the int test also takes a promoting int, which repeat_count has refused)
    c = repeat_count(self, v)
    isint = self.label()
    other = self.label()
    isbool = self.label()
    bad = self.label()
    end = self.label()
    self.cbr(self.dyn_test(c, ["int"]), isint, other)
    self.place(other)
    self.cbr(self.dyn_test(c, ["bool"]), isbool, bad)
    self.place(bad)
    msg = self.concat([Val(self.sconst("can't multiply sequence by non-int of type '"), "str"), self.dyn_type_name(v), Val(self.sconst("'"), "str")])
    self.raise_("TypeError", msg.v)
    self.place(isbool)
    flag = self.as_int(self.dyn_payload(c, "bool"))
    flagged = self.cur
    self.br(end)
    self.place(isint)
    number = self.dyn_unbox(c, "int")
    numbered = self.cur
    self.br(end)
    self.place(end)
    count = Ins("phi", "int", "")
    self.incoming(count, flag.v, flagged)
    self.incoming(count, number.v, numbered)
    return Val(self.phi(count), "int")


def dyn_round_arm(self, f: FnInfo, fm: FnInfo, x: Val, args: list[Val]) -> None:
    # the object x's __round__ (fm) called with args, or CPython's TypeError where it takes no
    # such arguments, once round()'s are evaluated, as an ordinary dynamic call raises it
    own = 0 if fm.deco != "" else 1
    if fm.bad == "" and len(fm.defaults) >= len(fm.params) and not self.dyn_takes(fm, own, len(args)):
        self.raise_("TypeError", self.sconst(self.dyn_arity(fm, own, len(args))))
        return
    an = [self.vnode(a) for a in args]
    self.dyn_return(f, self.expr(mk("call", "", self.line, [mk("attr", "__round__", self.line, [self.vnode(x)])] + an), ""))


def dyn_iteration_arm(self, f: FnInfo, key: str, x: Val) -> None:
    # Preserve the original iterator object. Only the internal next callback
    # catches exhaustion; explicit next(it) retains user StopIteration details.
    method = "__iter__" if key == "iter" else "__reversed__" if key == "reversed" else "__next__"
    if x.t == RANGEC and key in ["iter", "reversed"]:
        rf = self.range_fields(x)
        raw = self.rt("pys_dyn_range_iter", "ptr", [f"i64 {rf[0]}", f"i64 {rf[1]}", f"i64 {rf[2]}", "i64 " + ("1" if key == "reversed" else "0")])
        self.ret_(Val(raw, DYN))
        return
    fm = self.classes[x.t].methods[method]
    own = 0 if fm.deco != "" else 1
    if not self.dyn_takes(fm, own, 0):
        self.raise_("TypeError", self.sconst(self.dyn_arity(fm, own, 0)))
        return
    if key == "next":
        caught = self.stop_catch()
        r = self.next_in(x, caught)
        self.place(self.label())
    elif fm.iters and own:
        # (an Iterator[T] method returns the list it steps through: call it as a for loop does,
        # since calling it as a value is rejected, see iter_ret)
        r = self.protocol(x, method, [])
    else:
        r = self.expr(mk("call", "", self.line, [mk("attr", method, self.line, [self.vnode(x)])]), "")
    if key in ["iter", "reversed"] and fm.iters:
        # Iterator[T] methods may use the existing list-backed lowering. Wrap
        # that very list, with its native item layout and mutation visibility.
        r = self.iter_obj("list_iterator", [r])
    problem = self.dyn_boxable(self.rec_type(r.t))
    if problem != "":
        self.raise_("TypeError", self.sconst(f"{short(x.t)}.{method} through Any is not supported: {problem}"))
    else:
        r = self.dyn_box(r)
        if key == "iter":
            r = Val(self.rt("pys_dyn_iter_check", "ptr", [f"ptr {r.v}"]), DYN)
        self.ret_(r)
    if key == "next":
        stop = self.label()
        self.stop_landing(caught, stop)
        self.place(stop)
        self.ret_(Val("null", DYN))


def dyn_length_hint(self, x: Val) -> None:
    # A declined __len__ falls back to __length_hint__. TypeError from either
    # call is ignored, but __length_hint__'s result is validated OUTSIDE its
    # handler. A negative length or another user exception always propagates.
    for method in ["__len__", "__length_hint__"]:
        if method not in self.classes[x.t].methods:
            continue
        attempt = f"protocol-hint:{x.t}.{method}"
        if self.is_declined(attempt):
            self.raise_("TypeError", self.sconst(f"{short(x.t)}.{method} through Any is not supported: its body cannot be compiled"))
            return
        xouter = self.xtry
        self.xtry = attempt
        caught = self.stop_catch()
        outer = self.handler
        self.handler = caught.landing
        caught.tr.body = self.label()
        self.place(caught.tr.body)
        fm = self.classes[x.t].methods[method]
        own = 0 if fm.deco != "" else 1
        if fm.bad == "" and len(fm.defaults) >= len(fm.params) and not self.dyn_takes(fm, own, 0):
            self.raise_("TypeError", self.sconst(self.dyn_arity(fm, own, 0)))
        else:
            value = self.call_fn(fm, [x] if own else [], [], direct=True)
            if method == "__length_hint__" and not self.term:
                # A block takes its handler when placed (gen_place): validate
                # in a block of its own, outside the region that declines.
                self.handler = outer
                self.place(self.label())
            if not self.term:
                r = dyn_hint_result(self, value, method == "__len__", method == "__length_hint__")
                self.ret_(r)
        self.handler = outer
        e = self.landing(caught.landing, caught.slot, caught.mark)
        yes = self.label()
        no = self.label()
        kinds = ["TypeError"] + [c for c in self.classes if self.classes[c].exc != "" and self.derives(c, "TypeError")]
        self.cbr(self.exc_match(e, "\x01" + "\x01".join(kinds) + "\x01"), yes, no)
        self.place(no)
        self.throw(e)
        self.place(yes)
        self.rt("pys_exc_restore", "void", [f"ptr {caught.old}"])
        caught.tr.exit = yes
        dyn_xtry_end(self, xouter)
    self.ret_(Val("-1", "int"))


def dyn_hint_result(self, value: Val, index: bool, hint: bool = False) -> Val:
    # Execute the method before validating its result. Invalid length results
    # are TypeErrors, which the hint caller declines without losing effects.
    value = self.unwrap(value, "TypeError: __length_hint__ must be an integer, not NoneType" if hint else "TypeError: length is not an integer")
    if is_union(value.t):
        end = self.label()
        ph = Ins("phi", "int", "")
        members = umembers(value.t)
        if len([m for m in members if m in self.classes]) > 0:
            # Native reference unions admit None without an opt[] wrapper.
            # Reject it before reading a tag or calling any __index__ method.
            self.guard(self.ptr_cmp("==", value, Val("null", "None")).v, "TypeError: __length_hint__ must be an integer, not NoneType" if hint else "TypeError: length is not an integer")
        for j in range(len(members)):
            hit = self.label()
            miss = self.label() if j + 1 < len(members) else ""
            if miss == "":
                self.br(hit)
            else:
                self.cbr(self.utest(value, [members[j]], False), hit, miss)
            self.place(hit)
            r = dyn_hint_result(self, self.uget(value, members[j]), index, hint)
            if not self.term:
                self.incoming(ph, r.v, self.cur)
                self.br(end)
            if miss != "":
                self.place(miss)
        if len(ph.a) == 0:
            return Val("undef", "int")
        self.place(end)
        return Val(self.phi(ph), "int")
    if value.t == DYN and index:
        return self.dyn_call(self.dyn_dispatcher("hintindex", [DYN], "int", "__index__"), [value])
    if value.t == DYN:
        if hint:
            good = self.label()
            bad = self.label()
            self.cbr(self.dyn_test(value, ["int", "bool"]), good, bad)
            self.place(bad)
            self.raise_("TypeError", self.concat([Val(self.sconst("__length_hint__ must be an integer, not "), "str"), self.dyn_type_name(value)]).v)
            self.place(good)
        else:
            self.guard(self.scalar("xor", [Val(self.dyn_test(value, ["int", "bool"]), "bool"), Val("true", "bool")]), "TypeError: length is not an integer")
        value = Val(self.rt("pys_dyn_big_of", BIGLL, [f"ptr {value.v}"]), BIG) if int_program() else self.dyn_payload(value, "int")
    if index and value.t in self.classes and "__index__" in self.classes[value.t].methods:
        self.notnone(value, "TypeError: length is not an integer")
        fm = self.classes[value.t].methods["__index__"]
        own = 0 if fm.deco != "" else 1
        if fm.bad == "" and len(fm.defaults) >= len(fm.params) and not self.dyn_takes(fm, own, 0):
            self.raise_("TypeError", self.sconst(self.dyn_arity(fm, own, 0)))
            return Val("0", "int")
        return dyn_hint_result(self, self.protocol(value, "__index__", []), False)
    if value.t == BIG:
        if not hint:
            return self.big_len(value)
        self.guard(self.scalar("xor", [Val(self.big_fits([value]), "bool"), Val("true", "bool")]), "OverflowError: Python int too large to convert to C ssize_t")
        value = self.big_lo(value)
    if value.t not in ["int", "bool"]:
        self.raise_("TypeError", self.sconst(f"__length_hint__ must be an integer, not {tname(value.t)}" if hint else "length is not an integer"))
        return Val("0", "int")
    r = self.as_int(value)
    self.guard(self.num_cmp("<", r, Val("0", "int")).v, "ValueError: __length_hint__() should return >= 0" if hint else "ValueError: __len__() should return >= 0")
    return r

def gen_dyn_return(self, f: FnInfo, r: Val) -> None:
    # return r from dispatcher f: boxed where it returns dyn (a fresh typed container a builtin
    # method makes is made one of boxes)
    if self.term:
        return
    if f.ret == "None":
        self.ret_(Val("null", "None"))
        return
    if f.ret == DYN and self.dyn_boxable(self.rec_type(r.t)) != "":
        # (a result that cannot become an Any value, of one case of a dispatcher that every Any
        # value's operation of its kind calls: NotImplementedError where the case runs, rather than
        # a compile-time error, which would reject the operation on lists, dicts and every other
        # class's objects too (#1945))
        why = self.dyn_boxable(r.t) if self.dyn_boxable(r.t) != "" else self.dyn_boxable(self.rec_type(r.t))
        self.raise_("NotImplementedError", self.sconst(f"{dyn_op_name(self, f.name[4:])} through an Any value is not supported here: {why}"))
        return
    self.ret_(self.dyn_box(r) if f.ret == DYN else self.coerce(r, f.ret))


def dyn_op_name(self, key: str) -> str:
    # the operation of dispatcher key, as NotImplementedError names it: an attribute read, a method
    # call, or the special method or builtin it calls
    if key.startswith("get."):
        return f"reading .{key[4:]}"
    if key.startswith("call."):
        rest = key[5:]
        return f"calling .{rest[: rest.find('.')] if '.' in rest else rest}()"
    d = self.dynkeys[key] if key in self.dynkeys else ""
    return d if d != "" else key


def gen_dyn_builtin_methods(self, f: FnInfo, key: str, o: Val, args: list[Val]) -> None:
    # the cases of a method call's dispatcher (call.<m>.<shape>, and has.<m>.<shape>, which only finds it)
    # for the builtin types that box: list[Any], dict[Any, Any], set[Any] and frozenset[Any]'s
    # methods, which keep their boxes (a set's take another Any value as typed code's set of Any
    # values takes one: siter), and str's, tuple's and the numbers', whose arguments unbox
    # (dyn_unbox) and whose fresh results box (a bool's are int's, of its payload, 0 or 1)
    m = key[key.find(".") + 1 : key.rfind(".")]
    n = shape_npos(key)
    ks = shape_kws(key)
    dup = dup_kw(key)
    t = Val(self.dyn_typeof(o), "dyntype")
    line = self.line
    for bt in ["list[dyn]", "list[int]", "dict[dyn,dyn]", "str", "vtuple[dyn]", "int", "bool", "float", "set[dyn]", "frozenset[dyn]"]:
        # Attribute lookup finds a supported method independently of its call shape. Binding
        # fails only in call., after every argument has run (including for positional arity).
        if not self.dyn_builtin_takes(bt, m, -1):
            continue
        hit = self.label()
        nxt = self.label()
        test = self.dyn_test(o, ["int"]) if bt == "int" and int_program() else self.ptr_cmp("==", t, Val(self.dyn_type(bt), "dyntype")).v
        self.cbr(test, hit, nxt)
        self.place(hit)
        if key.startswith("has."):
            self.ret_(Val("null", DYN))  # (a method, which call.<m>.<shape> calls)
        elif dup >= 0:
            self.raise_("TypeError", self.sconst(f"{tname('int' if bt == 'bool' else bt)}.{m}() got multiple values for keyword argument '{ks[dup]}'"))
        elif len(ks) > 0 and is_set(bt):
            self.raise_("TypeError", self.sconst(f"{tname(bt)}.{m}() takes no keyword arguments"))  # (CPython's: a set's methods take none)
        elif len(ks) > 0 and is_list(bt) and m == "sort" and n > 0:
            self.raise_("TypeError", self.sconst("sort() takes no positional arguments"))  # (CPython's, before the keywords)
        elif len(ks) > 0 and bt == "dict[dyn,dyn]" and m == "update" and n > 1:
            self.raise_("TypeError", self.sconst(f"update expected at most 1 argument, got {n}"))
        elif len(ks) > 0 and is_list(bt) and m == "sort" and len([k for k in ks if k != "key" and k != "reverse"]) > 0:
            kx = [k for k in ks if k != "key" and k != "reverse"][0]
            self.raise_("TypeError", self.sconst(f"sort() got an unexpected keyword argument '{kx}'"))  # (CPython's, as typed code's)
        elif len(ks) > 0 and not (is_list(bt) and m == "sort") and not (bt == "dict[dyn,dyn]" and m == "update"):
            # (keyword arguments, which typed code takes only for these two: its error, raised here)
            self.raise_("TypeError", self.sconst(f"keyword arguments to {tname(bt)}.{m}() are not supported; pass them by position"))
        elif len(ks) > 0 and m == "update":
            # (d.update(other, k=v): other's items, then each keyword argument's, as d[k] = v stores them)
            x = self.dyn_payload(o, bt)
            if n > 0:
                self.expr(mk("call", "", line, [mk("attr", m, line, [self.vnode(x)]), self.vnode(args[0])]), "")
            for j in range(len(ks)):
                self.assign(mk("index", "", line, [self.vnode(x), mk("str", ks[j], line, [])]), args[n + j])
            self.dyn_return(f, Val("null", "None"))
        elif not self.dyn_builtin_takes(bt, m, n):
            self.raise_("TypeError", self.sconst(builtin_arity(bt, m, n)))
        elif is_list(bt) and m != "sort":
            self.dyn_return(f, dynamic_list_method(self, o, m, args))
        else:
            x = self.dyn_payload(o, BIG if bt == "int" and int_program() else "int" if bt == "bool" else bt)
            an = self.dyn_call_args(key, args)
            if is_dict(bt) and m == "setdefault" and n == 1:
                an.append(mk("None", "", line, []))  # (CPython's default, which typed code takes given)
            if bt == "str" and n > 0 and m in ["split", "rsplit", "strip", "lstrip", "rstrip"]:
                # (None as the separator or the characters to strip: whitespace, as typed code takes
                # None where it is given so)
                given = self.label()
                other = self.label()
                self.cbr(self.dyn_test(args[0], ["None"]), given, other)
                self.place(given)
                r = self.expr(mk("call", "", line, [mk("attr", m, line, [self.vnode(x)]), mk("None", "", line, [])] + an[1:]), "")
                self.dyn_return(f, self.dyn_fresh(r))
                self.place(other)
            if bt == "str" and n > 0 and len(ks) == 0 and (m == "startswith" or m == "endswith"):
                # (a tuple of prefixes or suffixes: dyn_affix_any)
                tup = self.label()
                other = self.label()
                self.cbr(self.dyn_test(args[0], ["vtuple[dyn]"]), tup, other)
                self.place(tup)
                self.dyn_return(f, dyn_affix_any(self, x, m, args[0], args[1:n]))
                self.place(other)
            r = self.expr(mk("call", "", line, [mk("attr", m, line, [self.vnode(x)])] + an), "")
            self.dyn_return(f, self.dyn_fresh(r))
        self.place(nxt)


def dyn_affix_any(self, x: Val, m: str, tup: Val, bounds: list[Val]) -> Val:
    # x.m(t, ...) of a str x and a tuple t held in Any, m startswith or endswith: whether one of
    # t's items is such an affix, tried in turn, as CPython's tailmatch loop answers, with its
    # TypeError for an item that is no str where the loop reaches it (an earlier match answers
    # first). Each try is typed code's m of x and the item, with the call's bounds, which are
    # converted and checked once first, as CPython's stringlib_parse_args_finds does before it
    # reads t: each __index__() runs once, and an empty t still rejects a bound that is no index
    rest: list[Node] = []
    for b in bounds:
        c = index_value(self, b)
        ok = self.scalar("or", [Val(self.dyn_test(c, ["None"]), "bool"), Val(self.dyn_test(c, ["int", "bool"]), "bool")])
        self.guard(self.scalar("xor", [Val(ok, "bool"), Val("true", "bool")]), "TypeError: slice indices must be integers or None or have an __index__ method")
        rest.append(self.vnode(c))
    tv = self.dyn_payload(tup, "vtuple[dyn]")
    count = Val(self.mload("int", tv.v), "int")
    entry = self.cur
    head = self.label()
    body = self.label()
    check = self.label()
    bad = self.label()
    hit = self.label()
    miss = self.label()
    end = self.label()
    self.br(head)
    self.place(head)
    index = Ins("phi", "int", "")
    self.incoming(index, "0", entry)
    i = Val(self.phi(index), "int")
    self.cbr(self.num_cmp("<", i, count).v, body, miss)
    self.place(body)
    item = self.from_slot(self.rt("pys_vtuple_get", "i64", [f"ptr {tv.v}", f"i64 {i.v}"]), DYN)
    self.cbr(self.dyn_test(item, ["str"]), check, bad)
    self.place(bad)
    self.raise_("TypeError", self.concat([Val(self.sconst(f"tuple for {m} must only contain str, not "), "str"), self.dyn_type_name(item)]).v)
    self.place(check)
    affix = self.dyn_payload(item, "str")
    found = self.truth(self.expr(mk("call", "", self.line, [mk("attr", m, self.line, [self.vnode(x)]), self.vnode(affix)] + rest), ""))
    self.incoming(index, self.scalar("add", [i, Val("1", "int")]), self.cur)
    self.cbr(found, hit, head)
    self.place(hit)
    self.br(end)
    self.place(miss)
    self.br(end)
    self.place(end)
    ph = Ins("phi", "bool", "")
    self.incoming(ph, "true", hit)
    self.incoming(ph, "false", miss)
    return Val(self.phi(ph), "bool")


def dynamic_list_method(self, o: Val, method: str, args: list[Val]) -> Val:
    # Arity/keywords were checked by the shared builtin binder. Keep values boxed until
    # the runtime validates each store; extend must not materialize before appending.
    # Index protocols run after argument evaluation and before the operation's checks.
    ops = {"append": 0, "insert": 1, "pop": 2, "extend": 3, "count": 4,
           "index": 5, "remove": 6, "copy": 7, "clear": 8, "reverse": 9}
    values: list[str] = []
    for j in range(len(args)):
        v = args[j]
        if (method in ["insert", "pop"] and j == 0) or (method == "index" and j > 0):
            v = index_value(self, v)
            if method == "index":
                # Argument Clinic validates start before asking stop for __index__.
                # None is an invalid explicit index bound, unlike a slice's omission.
                valid = self.dyn_test(v, ["int", "bool"])
                self.guard(self.scalar("xor", [Val(valid, "bool"), Val("true", "bool")]),
                           "TypeError: slice indices must be integers or have an __index__ method")
        values.append(f"ptr {v.v}")
    while len(values) < 3:
        values.append("ptr null")
    return Val(self.rt("pys_dyn_list_method", "ptr", [f"ptr {o.v}", f"i64 {ops[method]}"] + values), DYN)


def builtin_result_unboxed(bt: str, m: str) -> str:
    # the type of the result of boxed builtin method m of bt that no Any value holds (bytes), else ""
    base = "list" if is_list(bt) else "dict" if is_dict(bt) else "vtuple" if is_vtuple(bt) else "int" if bt == "bool" else bt
    e = METHODS.get(base + "." + m, ":")
    ret = e[: e.find(":")]
    return ret if ret in ["bytes", "bytearray"] else ""


def builtin_limits(bt: str, m: str) -> list[int]:
    # Positional bounds of a supported boxed builtin method; -1 marks a missing method.
    if is_set(bt):
        # (a set's and a frozenset's methods, those that change nothing a frozenset's, take no
        # argument, exactly one, or any number of iterables: containers.py's smethod)
        if m not in (FSETMETHODS if is_fset(bt) else SETMETHODS):
            return [-1, -1]
        if m in ["pop", "clear", "copy"]:
            return [0, 0]
        return [0, 2147483647] if m in ["update", "union", "intersection", "intersection_update", "difference", "difference_update"] else [1, 1]
    base = "list" if is_list(bt) else "dict" if is_dict(bt) else "vtuple" if is_vtuple(bt) else "int" if bt == "bool" else bt
    special = {"list.sort": "0 0", "dict.update": "0 1", "dict.pop": "1 2", "dict.setdefault": "1 2", "str.join": "1 1", "str.replace": "2 3"}
    k = base + "." + m
    if k in special:
        return [int(special[k].split(" ")[0]), int(special[k].split(" ")[1])]
    if k not in METHODS:
        return [-1, -1]
    e = METHODS[k]
    ps = [p for p in e[e.find(":") + 1 :].split(",") if p != "" and p != "#"]
    return [len([p for p in ps if "=" not in p]), len(ps)]


def gen_dyn_builtin_takes(self, bt: str, m: str, n: int) -> bool:
    # n < 0 asks whether lookup finds the method, without binding any arguments.
    bounds = builtin_limits(bt, m)
    return bounds[0] >= 0 and (n < 0 or bounds[0] <= n <= bounds[1])


def builtin_arity(bt: str, m: str, n: int) -> str:
    # CPython's positional binding error
    bounds = builtin_limits(bt, m)
    lo = bounds[0]
    hi = bounds[1]
    base = tname("int" if bt == "bool" else bt)
    if is_list(bt) and m == "sort":
        return "sort() takes no positional arguments"
    if bt == "str" and m == "replace":
        return f"replace() takes {'at least 2 positional' if n < 2 else 'at most 3'} arguments ({n} given)"
    if hi == 0:
        return f"{base}.{m}() takes no arguments ({n} given)"
    if lo == hi and hi == 1:
        return f"{base}.{m}() takes exactly one argument ({n} given)"
    if bt == "str" and m in ["split", "rsplit", "splitlines", "expandtabs", "encode"]:
        return f"{m}() takes at most {hi} argument{'s' if hi != 1 else ''} ({n} given)"
    count = lo if n < lo else hi
    bound = "" if lo == hi else "at least " if n < lo else "at most "
    return f"{m} expected {bound}{count} argument{'s' if count != 1 else ''}, got {n}"


def boxed_list_items(self, sources: list[Val]) -> Val:
    # A fresh outer list holds boxes of the original items. Read native
    # layouts with their identity/wide companions, even in a checked caller.
    result = Val(self.rt("pys_list_new", "ptr", ["i64 0"], t="list[dyn]"), "list[dyn]")
    for source in sources:
        ctr = self.alloca("int", "")
        self.mstore("int", "0", ctr)
        head = self.label()
        body = self.label()
        end = self.label()
        self.br(head)
        self.place(head)
        i = self.mload("int", ctr)
        self.cbr(self.num_cmp("<", Val(i, "int"), Val(self.mload("int", source.v), "int")).v, body, end)
        self.place(body)
        self.list_store(result, self.dyn_box(self.list_item(source, Val(i, "int"), True)), "append")
        self.mstore("int", self.scalar("add", [Val(i, "int"), Val("1", "int")]), ctr)
        self.br(head)
        self.place(end)
    return result


def gen_dyn_fresh(self, v: Val) -> Val:
    # v, which a builtin method made just now, as a value a box can hold: a list of typed items a
    # list of their boxes (nothing else refers to it yet: pys_dyn_list_of), anything else as it is
    t = self.rec_type(v.t)
    if not is_list(t) or elem(t) == DYN:
        return v
    bfamily_unboxed(self, elem(t))
    d = self.desc(elem(t), "repr")
    return Val(self.rt("pys_dyn_list_of", "ptr", [f"ptr {v.v}", f"ptr {self.sconst(d)}"]), "list[dyn]")


def rehash_free(t: str) -> bool:
    # whether a key of static type t hashes and compares without the program's code (a str, a
    # number, None, or a tuple of them), so that inserting it into another dict again is unseen
    if t in ["str", "int", "float", "bool", BIG, "None"]:
        return True
    if is_opt(t):
        return rehash_free(unopt(t))
    return is_tuple(t) and all(rehash_free(x) for x in targs(t))


def gen_dyn_fresh_items(self, v: Val) -> Val:
    # v, a list or dict that a builtin made just now (nothing else refers to it yet), where it flows
    # into Any storage: as a display that does holds Any items from the start, a list of the boxes
    # of its items, a dict of its keys' and values' boxes (inserted in its order, where a key's hash
    # runs none of the program's code); else v as it is, which crosses as it would (list[int], a
    # container of Any items) or is rejected there (an item that is itself an aliased container)
    t = self.rec_type(v.t)
    if self.dyn_boxable(t) == "":
        return v
    if is_list(t) and self.dyn_boxable(self.rec_type(elem(t))) == "":
        return Val(v.v, "list[dyn]") if self.drying > 0 else boxed_list_items(self, [Val(v.v, t)])
    if dyn_items_dict(self, t):
        return boxed_dict_items(self, Val(v.v, t))
    return v


def dyn_items_dict(self, t: str) -> bool:
    # is t a dict whose items an Any value's dict can hold, inserted again in its order: keys that
    # hash and compare without the program's code (rehash_free), values that box
    return is_dict(t) and rehash_free(targs(t)[0]) and self.dyn_boxable(self.rec_type(targs(t)[1])) == ""


def lib_fresh_method(self, c: str, m: str) -> bool:
    # does method m of class c, one of lib's own, return a new list or dict at each call, which
    # nothing else refers to: so that its result can become an Any value as a builtin's fresh
    # result does (dyn_fresh_items), as CPython's dict views and copies are new objects too. Every
    # return of its body gives one (lib_fresh_made), and nothing in it rebinds its object or the
    # builtins those take; a method of the program's own classes is not read so
    if c not in self.classes or m not in self.classes[c].methods:
        return False
    fm = self.classes[c].methods[m]
    if not lib_file(fm.node.line, self.libdir) or fm.gen or fm.deco != "" or fm.prop or len(fm.params) == 0 or len(fm.node.kids) < 3:
        return False
    body = fm.node.kids[2]
    me = fm.params[0]
    # (the names of the module that defines the method, where its body looks the builtins up)
    home = fm.cls if fm.cls in self.classes else c
    home = self.classes[home].origin if self.classes[home].origin != "" else home
    q = home[: home.rfind("$") + 1]
    for name in [me, "list", "sorted", "dict"]:
        if bind_count(body.kids, name) > 0 or (name != me and (q + name in self.funcs or q + name in self.classes or q + name in self.mvars or q + name in self.gtypes)):
            return False
    if any(has_kind(body, kind) for kind in ["yield", "global", "nonlocal", "walrus"]):
        return False
    return lib_fresh_returns(self, body, self.classes[c], me) and has_kind(body, "return")


def lib_fresh_returns(self, n: Node, ci: ClassInfo, me: str) -> bool:
    # does every return in n (not in a nested def, lambda or class) give a new list or dict
    if n.kind in ["def", "lambda", "class", "subclass"]:
        return True
    if n.kind == "return":
        return len(n.kids) == 1 and lib_fresh_made(self, n.kids[0], ci, me)
    return all(lib_fresh_returns(self, k, ci, me) for k in n.kids)


def lib_fresh_made(self, n: Node, ci: ClassInfo, me: str) -> bool:
    # is expression n a new list or dict that nothing else refers to: a list or dict display or
    # comprehension, list(), sorted() or dict() of anything, + or a slice of such, or copy(), keys(),
    # values() or items() of a list or dict field of the object (me)
    k = n.kind
    if k in ["list", "dict", "dictcomp"] or (k == "listcomp" and n.s != "gen"):
        return True
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s in ["list", "sorted", "dict"]:
        return True
    if k == "binop" and n.s == "+":
        return lib_fresh_made(self, n.kids[0], ci, me) and lib_fresh_made(self, n.kids[1], ci, me)
    if k == "slice":
        return lib_fresh_made(self, n.kids[0], ci, me)
    if k == "call" and len(n.kids) == 1 and n.kids[0].kind == "attr" and n.kids[0].s in ["copy", "keys", "values", "items"]:
        o = n.kids[0].kids[0]
        if o.kind == "attr" and o.kids[0].kind == "name" and o.kids[0].s == me and o.s in ci.ftypes and o.s not in ci.methods:
            t = self.rec_type(ci.ftypes[o.s])
            return is_list(t) or is_dict(t)
    return False


def boxed_dict_items(self, v: Val) -> Val:
    # a new dict of the boxes of dict v's keys and values, in its order (dyn_items_dict)
    if self.drying > 0:
        return Val(v.v, "dict[dyn,dyn]")
    key = made_var("__pys_fresh_key", self.line)
    val = made_var("__pys_fresh_value", self.line)
    pair = mk("tuple", "", self.line, [key, val])
    items = mk("call", "", self.line, [mk("attr", "items", self.line, [self.vnode(v)])])
    comp = mk("listcomp", "", self.line, [pair, pair, items])
    return self.expr(mk("dictcomp", "", self.line, [comp]), "dict[dyn,dyn]")


def dyn_class_initializer(self, c: str) -> FnInfo | None:
    # Inheritance makes self a template parameter even with fully annotated
    # arguments. Reuse an existing concrete instance; never infer another one.
    if "__init__" not in self.classes[c].methods:
        return None
    f = self.classes[c].methods["__init__"]
    if not f.generic:
        return f if f.ll in self.compiled else None
    ts = [c] + f.ptypes[1:]
    for g in f.insts.values():
        if g.ptypes == ts and g.ll in self.compiled and not g.cmpops and g.cmpfields == "" and len(g.cmptypes) == 0 and all(p == g.params[0] for p in g.nnp):
            return g
    return None


def dyn_class_argument(self, t: str) -> bool:
    # Unboxing must not introduce a previously unused class's repr/hash helpers
    # or dynamic attribute arms. Check nominal leaves before requesting DynTypes.
    if not self.dyn_unboxable(t):
        return False
    if is_opt(t):
        return dyn_class_argument(self, unopt(t))
    if is_union(t):
        return all(dyn_class_argument(self, m) for m in umembers(t))
    if is_tuple(t):
        return all(dyn_class_argument(self, m) for m in targs(t))
    return t not in self.classes or t in self.dynclasses


def dyn_class_defaults(self, f: FnInfo, supplied: list[int], first: int = 1) -> bool:
    # A compiled body does not prove that an omitted default can bind: an unused
    # int parameter may have a str literal default. Inspect existing globals or
    # inert literals without dry compilation, diagnostics or inference effects.
    df = self.dflt_fn(f)
    for j in range(first, len(f.params)):
        if j in supplied:
            continue
        if df.dglob[j].startswith("!") or df.dglob[j] == "()" or df.dglob[j].startswith("&"):
            return False
        if df.dglob[j] != "" and df.dglob[j] != "=None":
            continue
        e = f.defaults[j]
        literal = int_lit(e)
        if literal != "" and not self.int_policy(e.line) and not int_fits(literal):
            return False
        if e.kind == "unary" and e.s == "-":
            e = e.kids[0]
        t = "bool" if e.kind in ["True", "False"] else e.kind
        if t not in ["None", "int", "float", "str", "bool"]:
            return False
        if not (self.widens(t, f.ptypes[j]) or self.boxes(t, f.ptypes[j]) or (t == "int" and f.ptypes[j] == BIG)):
            return False
    return True


def dyn_factory_candidate(self, c: str) -> bool:
    # An annotation-backed layout needs no exemplar instance. Initially prepare
    # only isolated ordinary classes: adding a DynType must not wake user protocol
    # methods, inherited dispatch or new nominal field adapters on later passes.
    ci = self.classes[c]
    if c in self.tmpl or ci.origin != "" or ci.bad != "" or ci.hook != "" or ci.exc != "" or ci.mod in GLUE or ci.node.line in ENUMCLASSES or c in self.nts or self.is_dc(c):
        return False
    if ci.base != "" or len(ci.roles) > 0 or ci.isrole or ci.tag != 0 or any(m != "__init__" for m in ci.methods):
        return False
    if any(a.startswith("__") and a.endswith("__") and a != "__slots__" for a in ci.ftypes):
        return False
    if "__init__" not in ci.methods:
        return False
    f = ci.methods["__init__"]
    if f.bad != "" or f.generic or f.prop or f.deco != "" or f.vararg >= 0 or f.kwarg >= 0 or f.pyexport or f.gen or f.ret not in ["", "None"]:
        return False
    if len(f.ptypes) == 0 or f.ptypes[0] != c or len(f.defaults) != len(f.params):
        return False
    # Existing get.__init__/call.__init__ dispatchers can expose this method
    # after the adapter is registered. Every omitted default must bind safely,
    # even when the constructor call that first needs the class supplies it.
    required = [j for j in range(len(f.params)) if f.defaults[j].kind == "noann"]
    return all(t != "" and dyn_class_argument(self, t) for t in f.ptypes[1:]) and all(dyn_class_argument(self, ci.ftypes[a]) for a in ci.ftypes) and dyn_class_defaults(self, f, required)


def dyn_factory_work(self) -> list[list[str]]:
    # These append-only worklists can activate user bodies after function()
    # returns. Ordinary runtime scalar helpers do not; dynamic iteration's
    # implicit callbacks do, even before dyn_dispatchers has made their arms.
    callbacks = [k for k in self.rtfns if k in ["dyn.iter", "dyn.list", "dyn.strs", "dyn.unpack", "dyn.update", "dyn.inplace", "dyn.inplace_promote", "dyn.contains", "dyn.list_method", "dyn.list_set_slice", "dyn.star_extend"] + set_dyn_rts()]
    return [list(self.dynclasses), list(self.dynfuncs), list(self.dynfns), list(self.ocls), list(self.ocmp), list(self.one), list(self.xobj), list(self.hcls), list(self.xcls), list(self.xctors), callbacks]


def dyn_prepare_factory(self, c: str) -> None:
    # A failed candidate restarts the entire compilation through xtry/xnot.
    # save/restore alone is not a transaction for inference, helper registries
    # or lazy function calls. No failure may leave a half-prepared adapter.
    if (c in self.dynclasses and dyn_class_initializer(self, c) is not None) or not dyn_factory_candidate(self, c):
        return
    attempt = "protocol:constructor:" + c
    if self.is_declined(attempt):
        return
    start = self.tried()
    previous = self.xtry
    self.xtry = attempt
    fr = self.save()
    f = self.classes[c].methods["__init__"]
    called = dict(self.called)
    work = dyn_factory_work(self)
    hints = dict(self.newhints)
    declined = dict(self.newx)
    try:
        self.modlevel = False
        self.lenient = False
        if f.ll not in self.compiled:
            self.function(f, f.node.kids[2].kids)
        while True:
            # Generic instances/closures compile synchronously. Ordinary imported
            # callees are lazy: keep every newly reached one inside this attempt,
            # but leave independently required calls to the normal program worklist.
            pending = [g for g in self.lazy.values() if g.ll in self.called and g.ll not in called and g.ll not in self.compiled and not g.generic]
            if len(pending) == 0:
                break
            for g in pending:
                if g.ll not in self.compiled:
                    self.function(g, g.node.kids[2].kids)
        if self.newhints != hints or dyn_factory_work(self) != work or not dyn_factory_candidate(self, c):
            self.err("factory-only class preparation needs additional inference or dynamic helpers")
        self.restore(fr)
        self.dyn_class_type(c)
    except Rejoin as retry:
        # The driver normally retains newhints across retries. An optional
        # constructor must not widen unrelated storage before being declined,
        # including a first inference-only retry before a later body error.
        self.newhints = hints
        self.newx = declined
        self.newx[attempt] = True
        if self.declined_at(start, attempt, retry):
            return  # (declined where it was made: the class stays unprepared, as the attempt found it)
        raise
    self.xtry = previous


# the builtin classes that a call of their class value held in Any makes as typed code calls
# them (dyn_builtin_fn_call): CPython's conversions and container constructors, and type()
CALLABLE_BUILTIN_CLASSES = ["bool", "int", "float", "str", "list", "dict", "tuple", "type"]


def dyn_class_calls(self, f: FnInfo, key: str, o: Val, args: list[Val]) -> None:
    # A class box identifies its canonical record, not one instance layout.
    # Reuse the program's adapters/initializers, including the annotation-backed
    # factories prepared separately under the whole-compilation retry contract.
    rec = Val(boxed_class_record(self, o), "%ptr")
    an = self.dyn_call_args(key, args)
    classes = [c for c in self.classes if "@pys.refl.c." + c in self.reflrecs and self.classes[c].origin == "" and "__init__" in self.classes[c].methods]
    for c in classes:
        hit = self.label()
        rest = self.label()
        self.cbr(self.scalar_cmp("eq", rec, Val(self.refl_record(c), "%ptr")), hit, rest)
        self.place(hit)
        ci = self.classes[c]
        declaration = ci.methods["__init__"]
        fm = dyn_class_initializer(self, c)
        dup = dup_kw(key)
        if dup >= 0:
            name = self.refl_type_name(c, "__module__") + "." + self.refl_type_name(c, "__qualname__")
            self.raise_("TypeError", self.sconst(f"{name}() got multiple values for keyword argument '{shape_kws(key)[dup]}'"))
        elif c in self.tmpl or ci.bad != "" or ci.mod in GLUE or ci.node.line in ENUMCLASSES or c in self.nts or self.is_dc(c) or "__init__" in ci.ftypes or "__init__" in ci.fdefault or declaration.prop or declaration.deco != "" or declaration.vararg >= 0 or declaration.kwarg >= 0:
            self.raise_("NotImplementedError", self.sconst(f"{short(c)}() through Any requires an ordinary class with a fixed initializer"))
        elif fm is None:
            self.raise_("NotImplementedError", self.sconst(f"{short(c)}() through Any requires a statically compiled initializer"))
        elif c not in self.dynclasses:
            self.raise_("NotImplementedError", self.sconst(f"{short(c)}() through Any requires an existing boxed instance layout"))
        else:
            abstract = self.abstract_of(c)
            bad = self.arity_error(fm, 1, an)
            if len(abstract) > 0:
                names = ", ".join([f"'{n}'" for n in abstract])
                self.raise_("TypeError", self.sconst(f"Can't instantiate abstract class {own_name(c)} without an implementation for abstract method{'s' if len(abstract) > 1 else ''} {names}"))
            elif bad != "":
                self.raise_("TypeError", self.sconst(bad))
            else:
                # Defaults stay in the ordinary binder. Only supplied values
                # cross from Any; never copy/reinterpret a typed container.
                supplied = list(range(1, 1 + shape_npos(key))) + [fm.params.index(a.s) for a in an if a.kind == "kw"]
                if any(not dyn_class_argument(self, fm.ptypes[j]) for j in supplied):
                    self.raise_("NotImplementedError", self.sconst(f"{short(c)}() through Any cannot receive this parameter layout"))
                elif not dyn_class_defaults(self, fm, supplied):
                    self.raise_("NotImplementedError", self.sconst(f"{short(c)}() through Any cannot bind this default value"))
                else:
                    value = self.new_obj(c)
                    self.init_result(self.call_fn(fm, [value], an, direct=True))
                    if not self.term:
                        self.ret_(self.dyn_box(value))
        self.place(rest)
    for b in CALLABLE_BUILTIN_CLASSES:
        # (a builtin class's value, type(x) of a value or the name itself: the builtin's call of
        # the arguments, as typed code compiles int(x) of an Any x)
        if "@pys.refl.b." + b in self.reflrecs:
            hit = self.label()
            rest = self.label()
            self.cbr(self.scalar_cmp("eq", rec, Val("@pys.refl.b." + b, "%ptr")), hit, rest)
            self.place(hit)
            dyn_builtin_fn_call(self, f, key, f"fn[b:{b}]", args, DYN)  # (list() is a list of Any values, as a: Any = list() is)
            self.place(rest)
    for c in [k for k in self.classes if k.startswith(ITERS + "$") and self.classes[k].origin == ""]:
        # (an iterator's class, type(iter(x)) of a list, a range, a dict's view...: CPython's has
        # no constructor, so calling it raises TypeError, whatever the arguments)
        r = "@pys.refl." + refl_record_key(self, c)
        if r in self.reflrecs:
            hit = self.label()
            rest = self.label()
            self.cbr(self.scalar_cmp("eq", rec, Val(r, "%ptr")), hit, rest)
            self.place(hit)
            self.raise_("TypeError", self.sconst(f"cannot create '{self.refl_type_name(c, '__name__')}' instances"))
            self.place(rest)
    self.raise_("NotImplementedError", self.sconst("calling a class held as an Any value is not supported"))


def dyn_exact_method(self, c: str, fm: FnInfo) -> bool:
    # is fm a static or class method that a typed call on an object of static type c rejects
    # only because the object may be of a class deriving from c (cls_bound: a deriving class
    # overrides it, or it uses cls): a boxed object's case knows its class, and calls it through
    # that class
    if fm.deco == "" or not dyn_class_plain(self, c):
        return False
    for x in self.classes.values():
        if x.name != c and not x.excluded and self.derives(x.name, c) and fm.name in x.methods and x.methods[fm.name].orig is not fm.orig:
            return True
    if fm.deco != "classmethod" or not fm.clsuse or fm.cls != c:
        return False
    return len([x for x in self.classes.values() if x.name != c and self.derives(x.name, c)]) > 0


def dyn_class_plain(self, c: str) -> bool:
    # is c an ordinary class, whose class box's cases read its class attributes and call its
    # static and class methods (dyn_class_members): no template, exception, enum or NamedTuple
    # class, whose class objects give other things for a name
    ci = self.classes[c]
    return ci.origin == "" and c not in self.tmpl and ci.bad == "" and ci.exc == "" and ci.mod not in GLUE and ci.node.line not in ENUMCLASSES and c not in self.nts


def dyn_class_member(self, c: str, name: str) -> str:
    # what the class object of class c gives for name, as a class box's case reads it: "attr" (a
    # name the class body binds: a class attribute), "method" (a static method or a class
    # method), "" (nothing: CPython's AttributeError), "type" (a name every class object has of
    # type or of object, which is not compiled), or why reading it through Any is not supported
    ci = self.classes[c]
    if name in ci.methods:
        fm = ci.methods[name]
        if fm.prop:
            return "it is a property, which an object of the class reads"
        if fm.deco != "staticmethod" and fm.deco != "classmethod":
            return "it is a method of the class's objects"
        if fm.bad != "" or len(fm.defaults) < len(fm.params):
            return "the method is not supported"
        if fm.deco == "classmethod" and fm.clsuse and fm.cls != c:
            return f"it is a class method that uses cls, compiled only for {short(fm.cls)}, which defines it"
        return "method"
    if name in ci.fdefault and name in ci.ftypes:
        return "attr"
    if (name.startswith("__") and name.endswith("__")) or name == "mro":
        return "type"
    return ""


def dyn_class_boxes(self, t: str) -> bool:
    # can a value of static type t become an Any value where no new object helper may be made
    # (dyn_packed_work): a layout a box holds, of classes whose objects the program boxes already
    t = self.rec_type(t)
    if self.dyn_boxable(t) != "":
        return False
    if is_opt(t):
        return dyn_class_boxes(self, unopt(t))
    if is_union(t):
        return all(dyn_class_boxes(self, m) for m in umembers(t))
    if is_tuple(t):
        return all(dyn_class_boxes(self, m) for m in targs(t))
    return t not in self.classes or t in self.dynclasses


def dyn_class_takes(self, fm: FnInfo, key: str) -> bool:
    # can the static or class method fm be called by call dispatcher key's case of a class box,
    # as far as its annotations tell: the parameters that the call supplies take Any values,
    # and a declared result becomes one (dyn_class_boxes). What they do not tell, the case's
    # attempt finds (dyn_class_arm); this keeps the common refusals from costing a restart
    supplied = list(range(shape_npos(key))) + [fm.params.index(k) for k in shape_kws(key) if k in fm.params]
    for j in supplied:
        if j < len(fm.ptypes) and fm.ptypes[j] != "" and not dyn_class_argument(self, fm.ptypes[j]):
            return False
    return fm.generic or fm.ret == "" or fm.ret == "None" or dyn_class_boxes(self, fm.ret)


def dyn_class_arm(self, f: FnInfo, key: str, c: str, name: str, kind: str, args: list[Val]) -> None:
    # class c's case of dispatcher key (get.<a>, has.<m>.<shape>, call.<m>.<shape>) for a class
    # box: the class attribute name of c (kind "attr"), read as C.name reads it, or its static or
    # class method (kind "method"), called as C.name(args) calls it with the boxed arguments.
    # The case is optional, as a runtime adapter is (dyn_packed_invoke): a class named as a value
    # must not make a program that compiles without the case fail, so one that cannot be
    # compiled raises NotImplementedError where it runs
    cn = mk("name", c, self.line, [])
    attempt = f"protocol:classbox:{c}.{name}:{key}"
    if self.is_declined(attempt):
        self.raise_("NotImplementedError", self.sconst(f"{short(c)}.{name} of a class held as an Any value is not supported: this use of it cannot be compiled"))
        return
    previous = self.xtry
    self.xtry = attempt
    hints = dict(self.newhints)
    declined = dict(self.newx)
    called = dict(self.called)
    dispatchers = list(self.dynfns)
    work = dyn_packed_work(self)
    try:
        if kind == "attr":
            v = self.class_attr(cn, name)
            if key.startswith("get."):
                self.dyn_return(f, v)
            elif self.dyn_boxable(self.rec_type(v.t)) != "":
                # (a value that no box holds, which is not callable either: the call raises)
                if key.startswith("has."):
                    self.ret_(Val("null", DYN))
                else:
                    self.raise_("TypeError", self.sconst(f"'{tname(self.rec_type(v.t))}' object is not callable"))
            elif key.startswith("has."):
                self.ret_(self.dyn_box(v))  # (its value, which callv.<shape> calls)
            else:
                self.dyn_return(f, self.dyn_call(self.dyn_dispatcher(f"callv.{key[key.rfind('.') + 1 :]}", [DYN] * (len(args) + 1), DYN, "__call__"), [v] + args))
        elif key.startswith("has."):
            self.ret_(Val("null", DYN))  # (a method, which call.<m>.<shape> calls)
        else:
            fm = self.classes[c].methods[name]
            an = self.dyn_call_args(key, args)
            bad = self.dyn_bind(fm, 0, key, an)
            if bad != "":
                # (arguments that do not fit its parameters: CPython's TypeError, once they are evaluated)
                self.raise_("TypeError", self.sconst(bad))
            else:
                self.dyn_return(f, self.class_call(cn, name, an, ""))
        # Generic bodies compile synchronously; imported fixed callees and new dispatchers are
        # deferred. Keep the work this case reaches inside the attempt (see dyn_packed_invoke).
        fr = self.save()
        self.modlevel = False
        self.lenient = False
        while True:
            self.xtry = attempt
            dyn_iteration_hooks(self)
            if dyn_packed_work(self) != work:
                self.err("a class member through Any requires additional object helpers")
            pending = [g for g in self.lazy.values() if g.ll in self.called and g.ll not in called and g.ll not in self.compiled and not g.generic]
            dynamic = [k for k in self.dynfns if k not in dispatchers and self.dynfns[k].ll not in self.compiled and self.dynfns[k].ll not in self.building]
            if len(pending) == 0 and len(dynamic) == 0:
                break
            for g in pending:
                if g.ll not in self.compiled:
                    self.xtry = attempt
                    self.function(g, g.node.kids[2].kids)
            for other in dynamic:
                self.xtry = attempt
                g = self.dynfns[other]
                self.function(g, [mk("dynbody", other, self.dynlines[other], [])])
        self.restore(fr)
        if self.newhints != hints:
            self.err("a class member through Any requires additional inference")
    except Rejoin:
        # (a failed optional case exports no speculative hints: dyn_packed_invoke)
        nested = [k for k in self.newx if k not in declined and k != attempt]
        self.newhints = hints
        failed = attempt in self.newx
        self.newx = declined
        if len(nested) > 0 and not failed:
            for k in nested:
                self.newx[k] = True
        else:
            self.newx[attempt] = True
        raise
    finally:
        self.xtry = previous


def dyn_class_members(self, f: FnInfo, key: str, o: Val, args: list[Val]) -> None:
    # the cases of dispatcher key (get.<a>, has.<m>.<shape>, call.<m>.<shape>) for a class box,
    # whose payload is its class's record: what the class object of each ordinary class named as
    # a value gives for the name. A class attribute's value, a static or class method's call,
    # or CPython's AttributeError where the class has no such name; a name whose value is not
    # compiled (a method of its objects, a property) raises NotImplementedError rather than the
    # AttributeError of the rest, which getattr()'s default would take for a missing name. Other
    # class boxes (a builtin class's, an enum's) and the names every class object has go on to
    # the cases after these
    name = key[4:] if key.startswith("get.") else key[key.find(".") + 1 : key.rfind(".")]
    kinds: dict[str, str] = {}
    for c in self.classes:
        if "@pys.refl.c." + c in self.reflrecs and dyn_class_plain(self, c):
            kind = dyn_class_member(self, c, name)
            if kind != "type":
                kinds[c] = kind
    if len(kinds) == 0:
        return
    box = self.label()
    other = self.label()
    self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(o), "dyntype"), Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, box, other)
    self.place(box)
    rec = Val(boxed_class_record(self, o), "%ptr")
    lacking = self.label()
    for c in kinds:
        kind = kinds[c]
        hit = lacking if kind == "" else self.label()
        rest = self.label()
        self.cbr(self.scalar_cmp("eq", rec, Val(self.refl_record(c), "%ptr")), hit, rest)
        if kind == "":
            self.place(rest)
            continue  # (the classes without the name share one case, below)
        self.place(hit)
        shown = self.refl_type_name(c, "__name__")
        if kind == "method" and key.startswith("get.") and self.classes[c].methods[name].deco in ["staticmethod", "classmethod"]:
            self.ret_(dyn_class_method_value(self, c, name))  # (C.sm is o.sm; C.cm is bound to C)
        elif kind == "method" and key.startswith("get."):
            self.raise_("NotImplementedError", self.sconst(f"{shown}.{name} of a class held as an Any value is not supported as a value: it is a method (call it)"))
        elif kind == "attr" and not dyn_class_boxes(self, self.classes[c].ftypes[name]):
            # (a value whose layout no Any value holds: no read, and it is not callable either)
            held_as = self.rec_type(self.classes[c].ftypes[name])
            if key.startswith("get."):
                self.raise_("NotImplementedError", self.sconst(f"{shown}.{name} of a class held as an Any value is not supported: its value, {typestr(held_as)}, has no layout as an Any value here"))
            elif key.startswith("has."):
                self.ret_(Val("null", DYN))
            else:
                self.raise_("TypeError", self.sconst(f"'{tname(held_as)}' object is not callable"))
        elif kind == "method" and key.startswith("call.") and self.dyn_bind(self.classes[c].methods[name], 0, key, self.dyn_call_args(key, args)) == "" and not dyn_class_takes(self, self.classes[c].methods[name], key):
            self.raise_("NotImplementedError", self.sconst(f"{shown}.{name}() of a class held as an Any value is not supported: a parameter or its result has no layout as an Any value here"))
        elif kind == "attr" or kind == "method":
            dyn_class_arm(self, f, key, c, name, kind, args)
        else:
            self.raise_("NotImplementedError", self.sconst(f"{shown}.{name} of a class held as an Any value is not supported: {kind}"))
        if not self.term:
            self.br(other)
        self.place(rest)
    self.br(other)
    if "" in kinds.values():
        self.place(lacking)
        # (CPython's AttributeError, with the name of the class, which its record holds)
        cname = Val(self.mload("str", self.maddr("%ptr", rec.v, "0")), "str")
        self.raise_("AttributeError", self.concat([Val(self.sconst("type object '"), "str"), cname, Val(self.sconst(f"' has no attribute '{name}'"), "str")]).v)
    self.place(other)


def gen_dyn_fallback(self, f: FnInfo, key: str, ps: list[Val]) -> None:
    # what dispatcher key does for the builtin types: runtime.c's helper, or an AttributeError
    if self.term:
        return
    promote = key.endswith(".promote")
    if promote:
        key = key[:-8]
    if key.startswith("cmp."):
        if dyn_xkind(self, ps[1].t, self.dynkeys[key]):
            dyn_xdict(self, ps[1], ps[0])
        self.ret_(Val("3", "int"))
        return
    o = ps[0]
    if key.startswith("hasattr."):
        # a builtin type's answer, by its attributes in CPython 3.13 (builtin_has); a function's, a
        # class's, an iterator's or a generator's NotImplementedError: Pystachy does not list theirs
        a = key[8:]
        kinds = BUILTIN_BOXES
        known = self.label()
        other = self.label()
        self.cbr(self.dyn_test(o, kinds), known, other)
        self.place(known)
        self.ret_(Val(self.dyn_test(o, [bt for bt in kinds if builtin_has(bt, a)]), "bool"))
        self.place(other)
        msg = self.concat([Val(self.sconst(f"hasattr() of '{a}' on a "), "str"), self.dyn_type_name(o), Val(self.sconst(" through Any is not supported"), "str")])
        self.raise_("NotImplementedError", msg.v)
        return
    if key == "update":
        # (another dict's items, or pairs, by the box's type: runtime.py's pys_dyn_update)
        self.rt("pys_dyn_update", "void", [f"ptr {ps[1].v}", f"ptr {o.v}"])
        self.ret_(Val("null", "None"))
        return
    if key == "iop10":
        # A dict's |= is its update(), which takes a mapping object by its keys() (gen_dyn_update)
        merge = self.label()
        other = self.label()
        self.cbr(self.dyn_test(o, ["dict[dyn,dyn]"]), merge, other)
        self.place(merge)
        self.dyn_update(self.dyn_payload(o, "dict[dyn,dyn]"), ps[1])
        self.ret_(o)
        self.place(other)
    if key.startswith("op") or key.startswith("iop"):
        n = key[2:] if key.startswith("op") else key[3:]
        fn = "pys_dyn_binop" if key.startswith("op") else "pys_dyn_inplace"
        if promote:
            fn = "pys_dyn_binop_promote" if key.startswith("op") else "pys_dyn_inplace_promote"
        operands = [o, ps[1]]
        if n == str(BINOPS["*"]) and any("__index__" in self.classes[c].methods for c in self.dynclasses):
            operands = repeat_counts(self, o, ps[1], key.startswith("iop"))
        self.ret_(Val(self.rt(fn, "ptr", [f"ptr {operands[0].v}", f"ptr {operands[1].v}", f"i64 {n}"]), DYN))
    elif key.startswith("un"):
        self.ret_(Val(self.rt("pys_dyn_unary_promote" if promote else "pys_dyn_unary", "ptr", [f"ptr {o.v}", f"i64 {key[2:]}"]), DYN))
    elif key == "round" or key == "roundn":
        # A number's __round__ takes n by its __index__(), and None as no n. Another value's
        # TypeError comes first, from pys_dyn_round without n, before n is converted
        fn = "pys_dyn_round_promote" if promote else "pys_dyn_round"
        if key == "roundn":
            number = self.label()
            other = self.label()
            self.cbr(self.dyn_test(o, ["int", "bool", "float"]), number, other)
            self.place(number)
            given = self.label()
            self.cbr(self.dyn_test(ps[1], ["None"]), other, given)
            self.place(given)
            digits = index_value(self, ps[1])
            self.ret_(Val(self.rt(fn, "ptr", [f"ptr {o.v}", f"ptr {digits.v}"]), DYN))
            self.place(other)
        self.ret_(Val(self.rt(fn, "ptr", [f"ptr {o.v}", "ptr null"]), DYN))
    elif key == "iter":
        self.ret_(Val(self.rt("pys_dyn_iter_box", "ptr", [f"ptr {o.v}"]), DYN))
    elif key == "slice_source":
        # Builtin sources need no exception region. Only the first __iter__ of
        # a boxed user object can raise a TypeError requiring replacement.
        if not any(self.classes[c].mod not in [ITERS, RANGES] and "__iter__" in self.classes[c].methods for c in self.dynclasses):
            self.ret_(Val(self.rt("pys_dyn_slice_source", "ptr", [f"ptr {o.v}"]), DYN))
            return
        if not self.eh:
            self.err("internal error: exception handling is off, which Gen.program decides from the program before it compiles any code")
        caught = self.stop_catch()
        outer = self.handler
        self.handler = caught.landing
        caught.tr.body = self.label()
        self.place(caught.tr.body)
        it = Val(self.rt("pys_dyn_slice_source", "ptr", [f"ptr {o.v}"]), DYN)
        self.handler = outer
        self.ret_(it)
        e = self.landing(caught.landing, caught.slot, caught.mark)
        replace = self.label()
        other = self.label()
        self.cbr(self.exc_match(e, self.builtin_catch("TypeError")), replace, other)
        self.place(other)
        self.throw(e)
        self.place(replace)
        self.rt("pys_exc_restore", "void", [f"ptr {caught.old}"])
        caught.tr.exit = replace
        self.raise_("TypeError", self.sconst("must assign iterable to extended slice"))
    elif key == "reversed":
        self.ret_(Val(self.rt("pys_dyn_reversed", "ptr", [f"ptr {o.v}"]), DYN))
    elif key == "next" or key == "nextvalue":
        r = Val(self.rt("pys_dyn_next_box", "ptr", [f"ptr {o.v}"]), DYN)
        if key == "nextvalue":
            stop = self.label()
            more = self.label()
            self.cbr(self.ptr_cmp("==", r, Val("null", DYN)).v, stop, more)
            self.place(stop)
            self.gen_stop()
            self.place(more)
        self.ret_(r)
    elif key == "truth":
        self.ret_(self.num_cmp("!=", Val(self.rt("pys_dyn_truth", "i64", [f"ptr {o.v}"]), "int"), Val("0", "int")))
    elif key == "str":
        self.ret_(Val(self.rt("pys_dyn_str", "ptr", [f"ptr {o.v}"]), "str"))
    elif key == "len":
        self.ret_(Val(self.rt("pys_dyn_len", "i64", [f"ptr {o.v}"]), "int"))
    elif key == "hintindex":
        self.ret_(dyn_hint_result(self, o, False))
    elif key == "lengthhint":
        self.ret_(Val("-1", "int"))
    elif key == "int":
        self.ret_(Val(self.rt("pys_dyn_int_box_of", "ptr", [f"ptr {o.v}"]), DYN) if promote else Val(self.rt("pys_dyn_int_of", "i64", [f"ptr {o.v}"]), "int"))
    elif key == "float":
        self.ret_(Val(self.rt("pys_dyn_float_of", "double", [f"ptr {o.v}"]), "float"))
    elif key == "real":
        self.ret_(Val(self.rt("pys_dyn_real_of", "double", [f"ptr {o.v}"]), "float"))
    elif key.split(".")[0] in ROUNDINGS:
        self.ret_(dyn_rounding(self, o, key, promote))
    elif key == "index":
        self.ret_(o)
    elif key == "number":
        # (a builtin value's PyNumber_Check: an int's, a bool's or a float's; an object of a class
        # with __index__, __int__ or __float__, or a complex number, answers in its class's arm)
        self.ret_(Val(self.dyn_test(o, ["int", "bool", "float"]), "bool"))
    elif key == "callable":
        kind = Val(self.mload("int", self.dyn_typeof(o)), "int")
        self.ret_(Val(self.scalar("or", [self.num_cmp("==", kind, Val(str(DK_FUNC), "int")),
                                        self.num_cmp("==", kind, Val(str(DK_TYPE), "int"))]), "bool"))
    elif key == "get.__class__":
        # Declared fields and properties have already run in the user-class
        # arms. Only an unshadowed object.__class__ falls back to type(o).
        self.ret_(self.refl_type_value(o))
    elif key == "slice":
        hit = self.label()
        rest = self.label()
        self.cbr(self.dyn_test(o, ["list[dyn]", "list[int]", "vtuple[dyn]", "str"]), hit, rest)
        self.place(hit)
        # All expressions were evaluated by the caller. Convert the step first,
        # reject zero before either bound, then convert start and stop in order.
        step = index_value(self, ps[3])
        st = Val(index_bound(self, step, False), "int")
        self.guard(self.num_cmp("==", st, Val("0", "int")).v, "ValueError: slice step cannot be zero")
        lo = index_value(self, ps[1])
        index_bound(self, lo, True)
        hi = index_value(self, ps[2])
        index_bound(self, hi, True)
        self.ret_(Val(self.rt("pys_dyn_slice", "ptr", [f"ptr {o.v}", f"ptr {lo.v}", f"ptr {hi.v}", f"ptr {step.v}"]), DYN))
        self.place(rest)
        self.ret_(Val(self.rt("pys_dyn_slice", "ptr", [f"ptr {o.v}", f"ptr {ps[1].v}", f"ptr {ps[2].v}", f"ptr {ps[3].v}"]), DYN))
    elif key == "format":
        # str() for an empty spec, as object.__format__ and the builtin types' give; else a number's
        # or a str's own formatting, or the TypeError that names the value's type
        empty = self.label()
        some = self.label()
        self.cbr(self.num_cmp("==", Val(self.mload("int", ps[1].v), "int"), Val("0", "int")).v, empty, some)
        self.place(empty)
        self.ret_(self.dyn_str(o))
        self.place(some)
        self.ret_(Val(self.rt("pys_format", "ptr", ["i64 " + self.to_slot(o), f"ptr {self.sconst('A')}", f"ptr {ps[1].v}"]), "str"))
    elif key == "getitem":
        k = sequence_index(self, o, ps[1])
        self.ret_(Val(self.rt("pys_dyn_getitem", "ptr", [f"ptr {o.v}", f"ptr {k.v}"]), DYN))
    elif key == "setitem":
        k = sequence_index(self, o, ps[1])
        self.rt("pys_dyn_setitem", "void", [f"ptr {o.v}", f"ptr {k.v}", f"ptr {ps[2].v}"])
        self.ret_(Val("null", "None"))
    elif key == "delitem":
        k = sequence_index(self, o, ps[1])
        self.rt("pys_dyn_delitem", "void", [f"ptr {o.v}", f"ptr {k.v}"])
        self.ret_(Val("null", "None"))
    elif key == "contains":
        self.ret_(self.num_cmp("!=", Val(self.rt("pys_dyn_contains", "i64", [f"ptr {o.v}", f"ptr {ps[1].v}"]), "int"), Val("0", "int")))
    elif key.startswith("callv."):
        unsupported = self.label()
        other = self.label()
        self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(o), "dyntype"), Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, unsupported, other)
        self.place(unsupported)
        dyn_class_calls(self, f, key, o, ps[1:])
        self.place(other)
        dup = dup_kw(key)
        if dup >= 0:
            # Duplicate keywords fail during the merge, before checking whether o is callable.
            msg = self.concat([self.dyn_str(o), Val(self.sconst(f" got multiple values for keyword argument '{shape_kws(key)[dup]}'"), "str")])
        else:
            msg = self.concat([Val(self.sconst("'"), "str"), self.dyn_type_name(o), Val(self.sconst("' object is not callable"), "str")])
        self.raise_("TypeError", msg.v)
    else:
        # an attribute or method no boxed value of this type has: AttributeError, naming its type
        a = key[4:] if key.startswith("get.") or key.startswith("set.") else key[key.find(".") + 1 : key.rfind(".")]
        if key.startswith("get."):
            dyn_builtin_attr(self, o, a)
        if not key.startswith("set."):
            dyn_builtin_unsupported(self, o, a)
        msg = self.concat([Val(self.sconst("'"), "str"), self.dyn_type_name(o), Val(self.sconst(f"' object has no attribute '{a}'"), "str")])
        self.raise_("AttributeError", msg.v)


def set_dyn_rts() -> list[str]:
    # runtime.c's methods of a set of Any values that take another Any value (containers.py's
    # sitems), which take the items of one that is no set or dict as dyn.list does (pys_dyn_list:
    # its class's __iter__ and __next__, and __len__ for the list's size)
    return ["set.update_dyn", "set.union_more_dyn", "set.isub_dyn", "set.ixor_dyn", "set.and_dyn", "set.sub_dyn",
            "set.xor_dyn", "set.le_dyn", "set.ge_dyn", "set.isdisjoint_dyn", "set.frozen_dyn"]


def gen_dyn_hasattr(self, v: Val, a: str) -> Val:
    # hasattr(v, "a") of an Any value v: its class's answer, as hasattr() of a typed object of that
    # class gives it (a field's flag, a property's getter, its __getattr__: dyn_arm), and a builtin
    # type's by CPython 3.13's attributes (builtin_has); a value of another kind, a function's or a
    # class's, raises NotImplementedError (dyn_fallback). A name that is no identifier's stays
    # unsupported, as before
    if not attr_name(a):
        self.err(f"hasattr() of '{a}' on a {tname(v.t)} is not supported")
    return self.dyn_call(self.dyn_dispatcher("hasattr." + a, [DYN], "bool", a), [v])


# the builtin types whose attributes (HASATTR) an Any value's object may have, besides the program's
# classes, and the names the dispatchers give of functions and class objects (dyn_runtime_names)
RUNTIME_ATTR_TYPES = ["any", "obj", "int", "float", "str", "list", "tuple", "dict", "generator"]
RUNTIME_ATTR_EXTRA = ["__class__", "__dict__", "__doc__", "__module__", "__name__", "__qualname__"]


def dyn_runtime_names(self) -> list[str]:
    # every attribute name the object of an Any value may have: those of the builtin types, and
    # each method and field of a class whose objects or class values are boxed (the dispatchers are
    # compiled again when another class is: dyn_dispatchers)
    names: dict[str, bool] = {}
    for b in RUNTIME_ATTR_TYPES:
        for n in HASATTR[b].split():
            names[n] = True
    for n in RUNTIME_ATTR_EXTRA:
        names[n] = True
    for c in self.classes:
        ci = self.classes[c]
        if ci.exc == "" and (c in self.dynclasses or "@pys.refl.c." + c in self.reflrecs):
            for m in ci.methods:
                if "." not in m:
                    names[m] = True
            for fl in ci.ftypes:
                if not fl.startswith(" "):
                    names[fl] = True
            for fl in ci.slots:
                names[fl] = True
    return sorted(names.keys())


def gen_dyn_attr_runtime(self, op: str, o: Val, name: Val, v: Val) -> Val:
    # hasattr(o, name) (op "has"), getattr(o, name) ("get") or setattr(o, name, v) ("set") of an Any
    # o, where str name is known only at run time: as the attribute of that name is, through Any
    # (dyn_runtime_attr)
    if op == "has":
        return self.dyn_call(self.dyn_dispatcher("rtattr.has", [DYN, "str"], "bool", ""), [o, name])
    if op == "get":
        return self.dyn_call(self.dyn_dispatcher("rtattr.get", [DYN, "str"], DYN, ""), [o, name])
    self.dyn_call(self.dyn_dispatcher("rtattr.set", [DYN, "str", DYN], "None", ""), [o, name, self.dyn_box(v)])
    return Val("null", "None")


def dyn_runtime_attr(self, key: str, o: Val, ps: list[Val]) -> None:
    # the body of @dyn.rtattr.<op> (dyn_attr_runtime): for each name the object may have
    # (dyn_runtime_names), where ps[1] is that name, its attribute as that literal name gives it
    # (get.<a>, hasattr.<a>, set.<a>). Another name, which no such object has, is CPython's
    # AttributeError (hasattr()'s False), as the literal name's dispatcher, which trusts the same
    # names, gives it
    op = key[len("rtattr.") :]
    name = ps[1]
    for a in dyn_runtime_names(self):
        hit = self.label()
        miss = self.label()
        self.cbr(self.cmp2("==", name, Val(self.sconst(a), "str")).v, hit, miss)
        self.place(hit)
        if op == "get":
            self.ret_(self.dyn_getattr(o, a))
        elif op == "has":
            self.ret_(self.dyn_call(self.dyn_dispatcher("hasattr." + a, [DYN], "bool", a), [o]))
        else:
            self.dyn_setattr(o, a, ps[2])
            if not self.term:
                self.ret_(Val("null", "None"))
        self.place(miss)
    if op == "has":
        # (False for an object of a boxed class or a builtin value, whose names those are; a class
        # object, a function or a generator has others, which the literal name's dispatcher does
        # not answer either)
        known = self.label()
        other = self.label()
        self.cbr(self.dyn_test(o, ["None", "bool", "int", "float", "str", "list[dyn]", "list[int]", "dict[dyn,dyn]", "vtuple[dyn]"] + [c for c in self.dynclasses]), known, other)
        self.place(known)
        self.ret_(Val("false", "bool"))
        self.place(other)
        self.raise_("NotImplementedError", self.concat([Val(self.sconst("hasattr() of '"), "str"), name, Val(self.sconst("' on a "), "str"), self.dyn_type_name(o), Val(self.sconst(" through Any is not supported"), "str")]).v)
        return
    instance = self.label()
    klass = self.label()
    self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(o), "dyntype"), Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, klass, instance)
    self.place(klass)
    # (a class object's: CPython's message names the class, which its record holds)
    cname = Val(self.mload("str", self.maddr("%ptr", boxed_class_record(self, o), "0")), "str")
    self.raise_("AttributeError", self.concat([Val(self.sconst("type object '"), "str"), cname, Val(self.sconst("' has no attribute '"), "str"), name, Val(self.sconst("'"), "str")]).v)
    self.place(instance)
    self.raise_("AttributeError", self.concat([Val(self.sconst("'"), "str"), self.dyn_type_name(o), Val(self.sconst("' object has no attribute '"), "str"), name, Val(self.sconst("'"), "str")]).v)


def gen_dyn_dir(self, o: Val) -> Val:
    gen_dyn_object_only(self, "dir()", [o])
    # dir(o) of an Any o: the list of the names of its exact class (dyn_dir_body)
    return self.dyn_call(self.dyn_dispatcher("dir", [DYN], "list[str]", ""), [o])


def dyn_dir_body(self, o: Val) -> None:
    # the body of @dyn.dir: for each exact class whose objects are boxed, and each builtin type,
    # dir() of the value as its typed code gives it (refl_dir_list); another value's, a class's or
    # a function's, raises NotImplementedError
    typ = Val(self.dyn_typeof(o), "dyntype")
    for t in ["None", "bool", "int", "float", "str", "list[dyn]", "list[int]", "dict[dyn,dyn]", "vtuple[dyn]", "set[dyn]", "frozenset[dyn]"] + [c for c in self.dynclasses]:
        hit = self.label()
        rest = self.label()
        if t in self.classes:
            self.cbr(self.ptr_cmp("==", typ, Val(self.dyn_type(t), "dyntype")).v, hit, rest)
        else:
            self.cbr(self.dyn_test(o, [t]), hit, rest)
        self.place(hit)
        if refl_dir_ok(self, t):
            # (a builtin type's names do not depend on the value, nor is its payload read: a box
            # the int test takes may hold a big int)
            self.ret_(refl_dir_list(self, t, self.dyn_payload(o, t) if t in self.classes else Val("null", "None")))
        else:
            self.raise_("NotImplementedError", self.sconst(f"dir() of a {short(t)} object through Any is not supported"))
        self.place(rest)
    self.raise_("NotImplementedError", self.concat([Val(self.sconst("dir() of a "), "str"), self.dyn_type_name(o), Val(self.sconst(" through Any is not supported"), "str")]).v)


def gen_dyn_vars(self, o: Val, attr: bool) -> Val:
    gen_dyn_object_only(self, "vars()", [o])
    # vars(o) of an Any o (o.__dict__ where attr): a new dict of its attributes now (dyn_vars_body)
    return self.dyn_call(self.dyn_dispatcher("vars.attr" if attr else "vars", [DYN], "dict[dyn,dyn]", ""), [o])


def dyn_vars_body(self, o: Val, attr: bool) -> None:
    # the body of @dyn.vars (@dyn.vars.attr, of o.__dict__): for each exact class whose objects
    # are boxed, a new dict of the object's attributes now, as a typed copy of vars() makes it
    # (refl_vars_into); a builtin value, which has no __dict__, raises CPython's error; another
    # value's (a class's, a function's) raises NotImplementedError, as does an object's whose
    # __dict__ typed vars() rejects (its order unknown, or its class Pystachy's own)
    typ = Val(self.dyn_typeof(o), "dyntype")
    for c in self.dynclasses:
        hit = self.label()
        rest = self.label()
        self.cbr(self.ptr_cmp("==", typ, Val(self.dyn_type(c), "dyntype")).v, hit, rest)
        self.place(hit)
        ci = self.classes[c]
        why = f"vars() of a {short(c)} object through Any is not supported"
        if refl_dir_ok(self, c) and ci.slotlimit:
            self.raise_("AttributeError" if attr else "TypeError", self.sconst(f"'{own_name(c)}' object has no attribute '__dict__'" if attr else "vars() argument must have __dict__ attribute"))
        elif refl_dir_ok(self, c):
            order, unknown = self.refl_order(c)
            why = f"vars() of {short(c)}{unknown}" if unknown != "" else ""
            for fl in order:
                ft = self.field_type(c, fl)
                if why == "" and refl_field_name(ci, fl, self.libdir) != "" and self.dyn_boxable(ft) != "":
                    # (a typed container it holds cannot become an Any value, nor a copy of it
                    # stand for it: the dict CPython gives holds the object itself)
                    why = f"vars() of a {short(c)} object through Any is not supported: its attribute {refl_field_name(ci, fl, self.libdir)} holds a {typestr(ft)}, which cannot become an Any value"
            if why == "":
                ov = Val(self.dyn_payload(o, c).v, c)
                comparison_dict_guard(self, ov, True)
                self.ret_(refl_vars_into(self, ov, "dict[dyn,dyn]"))
            else:
                self.raise_("NotImplementedError", self.sconst(why))
        else:
            self.raise_("NotImplementedError", self.sconst(why))
        self.place(rest)
    hit = self.label()
    rest = self.label()
    self.cbr(self.dyn_test(o, ["None", "bool", "int", "float", "str", "list[dyn]", "list[int]", "dict[dyn,dyn]", "vtuple[dyn]", "set[dyn]", "frozenset[dyn]"]), hit, rest)
    self.place(hit)
    if attr:
        self.raise_("AttributeError", self.concat([Val(self.sconst("'"), "str"), self.dyn_type_name(o), Val(self.sconst("' object has no attribute '__dict__'"), "str")]).v)
    else:
        self.raise_("TypeError", self.sconst("vars() argument must have __dict__ attribute"))
    self.place(rest)
    self.raise_("NotImplementedError", self.concat([Val(self.sconst("vars() of a "), "str"), self.dyn_type_name(o), Val(self.sconst(" through Any is not supported"), "str")]).v)


def gen_dyn_is_dataclass(self, o: Val) -> Val:
    # dataclasses.is_dataclass(o) of an Any o, as CPython's: True for an object of a dataclass (its
    # DynType's DF_DATACLASS) and for the class object of one (its record's RF_DATACLASS), False for
    # another value. Both are written once for the class (gen_dyn_class_type, refl_record), so a
    # class boxed after this call is answered alike; a builtin type's flags carry neither bit
    typ = Val(self.dyn_typeof(o), "dyntype")
    meta = self.label()
    end = self.label()
    ph = Ins("phi", "bool", "")
    self.incoming(ph, dyn_type_flag(self, typ, DF_DATACLASS), self.cur)
    self.cbr(self.ptr_cmp("==", typ, Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, meta, end)
    self.place(meta)
    rec = Val(boxed_class_record(self, o), "%ptr")
    flags = Val(self.mload("int", self.maddr("classrec", rec.v, "3")), "int")
    self.incoming(ph, self.num_cmp("!=", Val(self.scalar("and", [flags, Val(str(RF_DATACLASS), "int")]), "int"), Val("0", "int")).v, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), "bool")


def dyn_type_flag(self, typ: Val, flag: int) -> str:
    # i1: does DynType typ carry flag (DF_*), a fact of its class written when it was made
    flags = Val(self.mload("int", self.maddr("dyntype", typ.v, "5")), "int")
    return self.num_cmp("!=", Val(self.scalar("and", [flags, Val(str(flag), "int")]), "int"), Val("0", "int")).v


def attr_name(a: str) -> bool:
    # is a an identifier's name, as the key of a dispatcher holds one (hasattr.<a>)
    if a == "" or ("0" <= a[0] and a[0] <= "9"):
        return False
    for c in a:
        if not (c == "_" or ("a" <= c and c <= "z") or ("A" <= c and c <= "Z") or ("0" <= c and c <= "9")):
            return False
    return True


def builtin_has(bt: str, a: str) -> bool:
    # does a value of the builtin type whose box's static type is bt have attribute a, as CPython
    # 3.13's has it (HASATTR, as Gen.has answers hasattr() of a typed value)
    if a in HASATTR["any"].split():
        return True
    if bt == "None":
        return a == "__bool__"
    return a in HASATTR["list" if is_list(bt) else "dict" if is_dict(bt) else "tuple" if is_vtuple(bt) else "int" if bt == "bool" else bt].split()


# the static types of the boxes of builtin types whose attributes builtin_has lists
BUILTIN_BOXES = ["None", "bool", "int", "float", "str", "list[dyn]", "list[int]", "dict[dyn,dyn]", "vtuple[dyn]"]


def dyn_builtin_unsupported(self, o: Val, a: str) -> None:
    # o.a, or a call of it, for a box of a builtin type that has attribute a in CPython 3.13
    # (builtin_has) where no case before gives it: NotImplementedError, not the AttributeError of
    # a missing name, which getattr()'s default or an except AttributeError would take as CPython's
    # answer (#1807). hasattr() answers True for it, as CPython's does. A box of another type goes on
    has = [bt for bt in BUILTIN_BOXES if builtin_has(bt, a)]
    if len(has) == 0:
        return
    hit = self.label()
    nxt = self.label()
    self.cbr(self.dyn_test(o, has), hit, nxt)
    self.place(hit)
    msg = self.concat([self.dyn_type_name(o), Val(self.sconst(f".{a} through Any is not supported"), "str")])
    self.raise_("NotImplementedError", msg.v)
    self.place(nxt)


def dyn_builtin_attr(self, o: Val, a: str) -> None:
    # o.a for a box of a number: its real, imag, numerator and denominator, as CPython gives them
    # (an int's real and numerator, and a float's real, are the number itself), where getattr()'s
    # default would otherwise answer for a name CPython has. A box of another type goes on
    for bt in ["bool", "int", "float"]:
        if not (a in ["real", "imag"] or (bt != "float" and a in ["numerator", "denominator"])):
            continue
        hit = self.label()
        nxt = self.label()
        self.cbr(self.dyn_test(o, [bt]), hit, nxt)
        self.place(hit)
        if bt != "float" and (a == "imag" or a == "denominator"):
            self.ret_(self.dyn_box(Val("0" if a == "imag" else "1", "int")))
        elif bt == "int":
            self.ret_(o)
        elif bt == "bool":
            self.ret_(self.dyn_box(self.as_int(self.dyn_payload(o, "bool"))))
        else:
            self.ret_(o if a == "real" else self.dyn_box(Val(fbits("0.0"), "float")))
        self.place(nxt)


def dyn_iteration_hooks(self) -> None:
    # Runtime consumers need callbacks even without an explicit iter()/next().
    # Resolve these after the main walk, using only existing program registries.
    iterate = any(k in self.rtfns for k in ["dyn.iter", "dyn.list", "dyn.strs", "dyn.unpack", "dyn.update", "dyn.inplace", "dyn.inplace_promote", "dyn.contains", "dyn.list_method", "dyn.list_set_slice", "dyn.star_extend"] + set_dyn_rts()) or "iter" in self.dynfns
    advance = iterate or "next" in self.dynfns or "nextvalue" in self.dynfns
    length = any(k in self.rtfns for k in ["dyn.list", "dyn.strs", "dyn.update", "dyn.inplace", "dyn.inplace_promote", "dyn.list_method", "dyn.list_set_slice", "dyn.star_extend"] + set_dyn_rts())
    for c in self.dynclasses:
        ms = self.classes[c].methods
        for key in ["iter", "next", "lengthhint"]:
            needed = iterate if key == "iter" else advance if key == "next" else length
            method = "__len__" if key == "lengthhint" else "__" + key + "__"
            # (a NamedTuple's object iterates over its fields, as tuple's __iter__ does: the iter
            # dispatcher takes it as their tuple, see nt_operand)
            if needed and (method in ms or (key == "lengthhint" and "__length_hint__" in ms) or (key == "iter" and c in self.nts)):
                f = self.dyn_dispatcher(key, [DYN], "int" if key == "lengthhint" else DYN, method)
                self.called[f.ll] = True
                dt = [d for d in self.consts if d.name == self.dyntypes[c]][0]
                dyn_ops(self, dt).refs[0 if key == "iter" else 1 if key == "next" else 2] = f.ll


def dyn_ops(self, dt: Data) -> Data:
    # the DynOps that DynType dt's ops word points to (lower_module's dynops), made when a first
    # callback is attached, so that a class without any keeps a null ops word
    name = dt.name + ".ops"
    if dt.refs[3] == "null":
        ops = Data("dynops", name)
        ops.refs = ["null", "null", "null"]
        self.consts.append(ops)
        dt.refs[3] = name
        return ops
    return [d for d in self.consts if d.name == name][0]


def dyn_type_words(self) -> None:
    # Where a site reads type facts from a box's DynType (type(), __module__, __qualname__, type
    # identity, a class template's isinstance()), each boxed class's DynType holds its Python
    # class's names (refl: dyn_refl) and, for type(), its class object's constant box (type), which
    # a class whose metadata no record can hold (refl_class_problem) lacks. Filled after the main
    # walk from the program's registries, as dyn_iteration_hooks are. Only type() makes reflection
    # records, as its dispatcher's arms did: a record makes its class a class value to dispatch on
    typevalue = "typevalue" in self.dynfns
    if not typevalue and not any(k == "module" or k == "qualname" or k == "sametype" or k.startswith("isinstance.") for k in self.dynfns):
        return
    for c in self.dynclasses:
        dt = [d for d in self.consts if d.name == self.dyntypes[c]][0]
        if dt.refs[4] == "null":
            dt.refs[4] = dyn_refl(self, c)
        if typevalue and dt.refs[5] == "null" and self.refl_class_problem(c) == "":
            dt.refs[5] = self.refl_class_value(c).v


def dyn_refl(self, c: str) -> str:
    # the DynRefl of class c's boxes (lower_module's dynrefl): its Python class's __qualname__ and
    # __module__, made once, whose address is that class's identity, as its reflection record's is
    # (refl_record_key), without making the record. (Not in dynboxes, whose size numbers str boxes)
    name = "@dtr." + refl_record_key(self, c)
    if len([d for d in self.consts if d.name == name]) == 0:
        o = enum_type_of(self, self.classes[c].origin if c in self.classes and self.classes[c].origin != "" else c)
        d = Data("dynrefl", name)
        d.refs = [self.sconst(self.refl_type_name(o, "__qualname__")), self.sconst(self.refl_type_name(o, "__module__"))]
        self.consts.append(d)
    return name


def gen_dyn_dispatchers(self) -> bool:
    # Compile the dispatchers again when more classes/function values have boxed
    # or another dispatcher appeared. Program repeats until the registry settles.
    # Only a dynamic call needs instance adapters for class values. Capturing a
    # class or using it as a registry key alone does not prepare its constructor.
    if any(k.startswith("callv.") or k == "callpack" for k in self.dynfns):
        for c in [x for x in self.classes if "@pys.refl.c." + x in self.reflrecs]:
            dyn_prepare_factory(self, c)
    dyn_iteration_hooks(self)
    dyn_type_words(self)
    # Class values need no boxed instance. A later typevalue arm can expose a
    # record, and a later ordinary call can compile an imported initializer.
    # Revisit construction arms for both changes without retaining new state.
    constructors = len([c for c in self.classes if "@pys.refl.c." + c in self.reflrecs and dyn_class_initializer(self, c) is not None])
    sig = f"{len(self.dynclasses)} {len(self.dynfns)} {len(self.dynfuncs)} {len(self.dyntypes)} {len(self.reflrecs)} {constructors} {len(self.genreads)} {len([x for x in self.fns if x.coro])} {len(self.adapters)}"
    if sig == self.dynsig:
        return False
    self.dynsig = sig
    keys = list(self.dynfns)
    packed = [k for k in keys if k == "callpack" or k.startswith("callpackm.")]
    work = dyn_packed_work(self) if len(packed) > 0 else []
    for key in [k for k in keys if k not in packed]:
        f = self.dynfns[key]
        if f.ll in self.compiled:
            self.fns = [fn for fn in self.fns if fn.f.ll != f.ll]
            del self.compiled[f.ll]
        self.function(f, [mk("dynbody", key, self.dynlines[key], [])])
    if len(packed) > 0:
        # Ordinary dispatch may discover later boxed classes or lazy callees.
        # Settle that universe before optional packed adapters introduce more
        # operations; their proof must not become stale on a subsequent pass.
        ready = len([c for c in self.classes if "@pys.refl.c." + c in self.reflrecs and dyn_class_initializer(self, c) is not None])
        now = f"{len(self.dynclasses)} {len(self.dynfns)} {len(self.dynfuncs)} {len(self.dyntypes)} {len(self.reflrecs)} {ready} {len(self.genreads)} {len([x for x in self.fns if x.coro])} {len(self.adapters)}"
        if dyn_packed_work(self) != work or now != sig or any(g.ll in self.called and g.ll not in self.compiled and not g.generic for g in self.lazy.values()):
            self.dynsig = ""
            return True
        for key in packed:
            f = self.dynfns[key]
            if f.ll in self.compiled:
                self.fns = [fn for fn in self.fns if fn.f.ll != f.ll]
                del self.compiled[f.ll]
            self.function(f, [mk("dynbody", key, self.dynlines[key], [])])
    return True


def gen_dyn_tuple(self, v: Val) -> Val:
    gen_dyn_object_only(self, "tuple()", [v])
    # tuple(v) of an Any value v: the tuple v holds itself, as CPython's tuple() of a tuple is that
    # tuple, else a new tuple of the items list() takes from v (its errors too)
    same = self.label()
    other = self.label()
    end = self.label()
    self.cbr(self.dyn_test(v, ["vtuple[dyn]"]), same, other)
    self.place(same)
    held_tuple = self.dyn_payload(v, "vtuple[dyn]")
    kept = self.cur
    self.br(end)
    self.place(other)
    items = self.as_list(v, "tuple")
    made = Val(self.rt("pys_vtuple_new", "ptr", [f"ptr {items.v}"]), "vtuple[dyn]")
    built = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", "vtuple[dyn]", "")
    self.incoming(ph, held_tuple.v, kept)
    self.incoming(ph, made.v, built)
    return Val(self.phi(ph), "vtuple[dyn]")


def gen_dyn_update(self, d: Val, x: Val) -> None:
    gen_dyn_object_only(self, "dict update", [d, x])
    # d.update(x), d |= x and dict(x) of a dict of Any values d and an Any value x, as CPython's
    # dict_update_arg merges x: a dict's items; an object's whose class has keys, by its keys()
    # and its [] (dyn_merge_arm, PyDict_Merge's of a mapping); else the pairs its iteration gives
    # (dyn_fallback: runtime.py's pys_dyn_update)
    self.dyn_call(self.dyn_dispatcher("update", [DYN, "dict[dyn,dyn]"], "None", "keys"), [x, d])


def dyn_merge_arm(self, f: FnInfo, x: Val, d: Val) -> None:
    # update's case of the object x, whose class has keys: the keys() it gives, as a list (where
    # it is no list, its iteration's items, all taken before the first item is read), then
    # d[k] = x[k] for each in turn, as PyDict_Merge does for a mapping that is no dict; a class
    # without __getitem__ raises CPython's TypeError for the first key
    line = self.line
    keys = self.expr(mk("call", "", line, [mk("attr", "keys", line, [self.vnode(x)])]), "")
    if "__getitem__" not in self.classes[x.t].methods:
        if not is_list(keys.t):
            keys = self.as_list(keys, "dict.update")
        nonempty = self.num_cmp("!=", Val(self.list_len(keys), "int"), Val("0", "int")).v
        self.guard(nonempty, f"TypeError: '{self.refl_type_name(x.t, '__name__')}' object is not subscriptable")
        self.dyn_return(f, Val("null", "None"))
        return
    if keys.t == DYN:
        # (a list an Any value holds is iterated itself, as PyMapping_Keys returns an exact list,
        # so that x[k] changing it changes the keys still to come; another value's items, a
        # tuple's or a generator's, are taken first, boxed again for the loop)
        listed = self.label()
        other = self.label()
        end = self.label()
        self.cbr(self.dyn_test(keys, ["list[dyn]", "list[int]"]), listed, other)
        self.place(listed)
        held = self.cur
        self.br(end)
        self.place(other)
        made = self.dyn_box(self.as_list(keys, "dict.update"))
        built = self.cur
        self.br(end)
        self.place(end)
        ph = Ins("phi", DYN, "")
        self.incoming(ph, keys.v, held)
        self.incoming(ph, made.v, built)
        keys = Val(self.phi(ph), DYN)
    elif not is_list(keys.t):
        keys = self.as_list(keys, "dict.update")
    k = made_var("__key", line)
    body = [mk("assign", "", line, [mk("index", "", line, [self.vnode(d), k]), mk("index", "", line, [self.vnode(x), k])])]
    self.hidden_loop(mk("for", "", line, [k, self.vnode(keys), mk("block", "", line, body)]), ["__key"], ["__key"])
    self.dyn_return(f, Val("null", "None"))


def gen_dyn_builtin(self, name: str, vals: list[Val]) -> Val:
    # builtin name (len, str, repr, int, float, bool, id, abs, round) of the dyn value vals[0], or
    # divmod(a, b) and round(x, n) of vals where either is one: through the dunders of the boxed
    # values' classes (a's __divmod__, else b's __rdivmod__; x's __round__), else the numbers' own
    # (runtime.c's dyn_binop and dyn_round), each with CPython's TypeError for another value
    v = vals[0]
    suffix = ".promote" if self.int_policy(self.line) else ""
    if name == "divmod":
        return self.dyn_arith("divmod", v, vals[1])
    if name == "round":
        gen_dyn_object_only(self, "round()", vals)
        key = "round" if len(vals) == 1 else "roundn"
        return self.dyn_call(self.dyn_dispatcher(key + suffix, [DYN] * len(vals), DYN, "__round__"), vals)
    if name == "len":
        return self.dyn_len(v)
    if name == "str":
        return self.dyn_str(v)
    if name == "repr":
        return self.dyn_repr(v)
    if name == "int":
        return self.dyn_int(v)
    if name == "float":
        return self.dyn_float(v)
    if name == "id":
        gen_dyn_object_identity(self, v, v, "id()")
        if not lib_file(self.line, self.libdir):
            # (an object's address is observable: keep_bindings. lib/'s own id()s, threading's
            # reprs, only show one, which an object CPython has freed could also have shown)
            self.idseen["id"] = True
        return Val(self.rt("pys_dyn_id", "i64", [f"ptr {v.v}"]), "int")
    if name == "abs":
        gen_dyn_object_only(self, "abs()", [v])
        return self.dyn_call(self.dyn_dispatcher("un3" + suffix, [DYN], DYN, "__abs__"), [v])
    return Val(self.dyn_truth(v), "bool")


def gen_dyn_builtin_arg(self, name: str, v: Val, none: str) -> Val:
    # the value that builtin name's typed call takes for the dyn value v, as CPython's builtin
    # takes it: chr(), hex(), oct() and bin() an int by the index protocol (dyn_index, wide, as
    # they print an int past 64 bits), ord() a str; another value raises none ("Kind: text", the
    # one for None) with the value's type where that names NoneType
    if name != "ord":
        return gen_dyn_index(self, v, none, True)
    text = none[none.find(": ") + 2 :]
    cut = text.find("NoneType")
    hit = self.label()
    bad = self.label()
    self.cbr(self.dyn_test(v, ["str"]), hit, bad)
    self.place(bad)
    self.raise_(none[: none.find(":")], self.concat([Val(self.sconst(text[:cut]), "str"), self.dyn_type_name(v), Val(self.sconst(text[cut + 8 :]), "str")]).v)
    self.place(hit)
    return self.dyn_payload(v, "str")


def gen_dyn_getattr(self, o: Val, a: str) -> Val:
    gen_dyn_object_only(self, "an attribute", [o])
    # o.a for a dyn o: its class's attribute, boxed
    if self.xtry != "":
        # Dispatcher bodies are emitted after the comparison's retry scope has
        # ended. Detect a known unboxable field here, so an indexed/len read can
        # retry with concrete storage instead of leaking a late compilation error.
        for c in self.dynclasses:
            fields = comparison_layout(self.classes[c])
            if a not in fields:
                inferred = comparison_property_type(self, self.classes[c], a)
                if inferred != "":
                    fields[a] = inferred
            if a in fields:
                field = self.rec_type(fields[a])
                problem = self.dyn_boxable(field)
                if problem != "":
                    self.err(problem)
                if is_list(field) and field != "list[dyn]" and not self.xtry.startswith("protocol:") and not self.xtry.startswith("protocol-hint:"):
                    # Native-list crossings do not change comparison field
                    # specialization. Its guarded concrete body avoids typing
                    # unused branches against every possible Any operand, which
                    # could otherwise refine a shared inferred global first.
                    self.err("a native list comparison field requires concrete storage")
    return self.dyn_call(self.dyn_dispatcher("get." + a, [DYN], DYN, a), [o])


def gen_dyn_setattr(self, o: Val, a: str, v: Val) -> None:
    # o.a = v for a dyn o: a field of its class, which takes v as its type does
    gen_dyn_object_only(self, "an attribute assignment", [o])
    if self.drying == 0 and (self.xtry != "" or (self.curfn.cls != "" and self.curfn.name in XCMP and self.dyn_policy(self.curfn.node.line))):
        # The actual RHS has already been typed, including helper/computed
        # results. Record its layout before an unboxable typed value declines
        # this generic body; the next pass can reserve a native field even if
        # the canonical class never declared that literal attribute.
        comparison_record_write(self, a, v.t)
        if self.xtry != "" and not self.xtry.startswith("protocol:") and not self.xtry.startswith("protocol-hint:") and is_list(self.rec_type(v.t)) and self.rec_type(v.t) != "list[dyn]":
            # Keep the same native-field layout/shadow guards as concrete
            # comparison writes, even when this list can now cross Any directly.
            self.err("a native list comparison field requires concrete storage")
    self.dyn_call(self.dyn_dispatcher("set." + a, [DYN, DYN], "None", a), [o, self.dyn_box(v)])


def call_shape(args: list[Node]) -> str:
    # the arguments of a call as the key of its dispatcher ends with them (call.<m>.<shape>,
    # callv.<shape>): how many are positional, then each keyword argument's name, in order
    return shape_of(len([a for a in args if a.kind != "kw"]), [a.s for a in args if a.kind == "kw"])


def shape_of(npos: int, names: list[str]) -> str:
    # call_shape's key of npos positional arguments and keyword arguments names: -<name> for each,
    # or, for a name no ASCII identifier spells (a ** display's str key, "a-b"), -$ and its
    # characters' code points in six hex digits each, so that the key stays one IR symbol and
    # its names stay apart (shape_kws)
    out = str(npos)
    for s in names:
        plain = s != "" and not ("0" <= s[0] and s[0] <= "9")
        for c in s:
            plain = plain and (c == "_" or ("a" <= c and c <= "z") or ("A" <= c and c <= "Z") or ("0" <= c and c <= "9"))
        out += "-" + (s if plain else "$" + "".join([f"{ord(c):06x}" for c in s]))
    return out


def shape_npos(key: str) -> int:
    # how many positional arguments the calls of dispatcher key pass (see call_shape)
    s = key[key.rfind(".") + 1 :]
    return int(s[: s.find("-")]) if "-" in s else int(s)


def shape_kws(key: str) -> list[str]:
    # the names of the keyword arguments the calls of dispatcher key pass, in order (shape_of)
    out: list[str] = []
    for p in key[key.rfind(".") + 1 :].split("-")[1:]:
        out.append("".join([chr(int(p[i : i + 6], 16)) for i in range(1, len(p), 6)]) if p.startswith("$") else p)
    return out


def dup_kw(key: str) -> int:
    # the index of the first keyword argument that the calls of dispatcher key pass a second time
    # (** of a display or of **kwargs brings it), or -1: even the empty string is a legal name.
    # CPython raises TypeError for it as it merges the
    # keyword arguments, once they are evaluated and before the call binds them
    ks = shape_kws(key)
    for j in range(len(ks)):
        if ks[j] in ks[:j]:
            return j
    return -1


def gen_dyn_lookup(self, o: Val, m: str, npos: int, names: list[str]) -> Val:
    # o.m's lookup for a call of npos positional arguments and keyword arguments names, for a dyn
    # o, as CPython's LOAD_ATTR finds it before the arguments are evaluated: null for a method,
    # which call.<m>.<shape> then calls, or a field's value, which callv.<shape> calls
    return self.dyn_call(self.dyn_dispatcher(f"has.{m}.{shape_of(npos, names)}", [DYN], DYN, m), [o])


def gen_dyn_method(self, o: Val, m: str, args: list[Node]) -> Val:
    # o.m(args) for a dyn o: the method of its class (or of its builtin type) that m names, found
    # before the arguments are evaluated, as CPython's LOAD_ATTR finds it, then called with them
    # boxed, positional and keyword arguments, which each class's case binds to its method's
    # parameters (call.<m>.<shape>: call_shape)
    gen_dyn_object_only(self, f"the method call .{m}()", [o])
    for a in args:
        if a.kind == "starred" or a.kind == "dstar":
            self.err(f"a method call of an Any value takes no * or ** arguments here (o.{m}(...))")
    vs = [a.kids[0] if a.kind == "kw" else a for a in args]
    # (no lookup first where no argument can run code or raise: literals, and locals that flow
    # analysis found assigned, whose reads have no check)
    call = self.dyn_dispatcher(f"call.{m}.{call_shape(args)}", [DYN] * (len(args) + 1), DYN, m)
    if len([a for a in vs if a.kind not in ["int", "float", "str", "True", "False", "None"] and not (a.kind == "name" and a.s in self.ltype and not a.chk)]) == 0:
        vals = [self.dyn_box(self.expr(a, DYN)) for a in vs]
        return self.dyn_call(call, [o] + vals)
    # the lookup gives null for a method, which call.<m>.<shape> then calls, or a field's value,
    # read now as LOAD_ATTR reads it, which callv.<shape> calls although an argument assigns the
    # field anew
    h = self.dyn_lookup(o, m, len([a for a in args if a.kind != "kw"]), [a.s for a in args if a.kind == "kw"])
    return self.dyn_method_found(o, m, args, h)


def gen_dyn_method_found(self, o: Val, m: str, args: list[Node], h: Val) -> Val:
    # o.m(args) for a dyn o whose lookup (has.<m>.<shape>) gave h: null for a method, which
    # call.<m>.<shape> calls with the arguments, evaluated now, or a field's value, which
    # callv.<shape> calls (the lookup comes first, also where a star's items are the arguments:
    # star_call)
    vs = [a.kids[0] if a.kind == "kw" else a for a in args]
    call = self.dyn_dispatcher(f"call.{m}.{call_shape(args)}", [DYN] * (len(args) + 1), DYN, m)
    vals = [self.dyn_box(self.expr(a, DYN)) for a in vs]
    fld = self.label()
    meth = self.label()
    end = self.label()
    ph = Ins("phi", DYN, "")
    self.cbr(self.ptr_cmp("==", h, Val("null", "None")).v, meth, fld)
    self.place(fld)
    r = self.dyn_call(self.dyn_dispatcher(f"callv.{call_shape(args)}", [DYN] * (len(args) + 1), DYN, "__call__"), [h] + vals)
    self.incoming(ph, r.v, self.cur)
    self.br(end)
    self.place(meth)
    r = self.dyn_call(call, [o] + vals)
    self.incoming(ph, r.v, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), DYN)


def gen_dyn_mixed(self, es: list[Node], display: list[Node]) -> bool:
    # do the items es of a display (in a module that compiles Any so) have no one type, so that
    # it is a container of dynamic values, and the displays among the items are made so too: the
    # types of those that are not empty displays, which a dry run gives. An item that reads a
    # name that a := of the display binds (of its items, display, a dict's keys and values both)
    # is left out: the dry runs come before any item binds it, and do not bind it themselves, so
    # a run would reject the read of [z := x, z], which compiling the items in order accepts
    # (star_display leaves such expansions out too)
    rebound: dict[str, bool] = {}
    for e in display:
        for nm in dyn_walrus(self, e):
            rebound[nm] = True
    # (a name that already has a type where the display starts keeps it for the items that
    # read it before a := rebinds it: only names with no type yet are left out)
    rebound = {n: True for n in rebound if n not in self.ltype and not (self.is_global(n) and n in self.gtypes)}
    ts: list[str] = []
    for e in es:
        if len(rebound) > 0 and e.kind != "starred" and e.kind != "dstar" and mentions(e, list(rebound)):
            continue  # (before dyn_untyped_empty too, whose dry runs read the items of [y])
        if self.dyn_untyped_empty(e):
            continue  # (its type comes of the items before it, #782; a dry run alone would reject it)
        if e.kind == "starred" or e.kind == "dstar":
            return False
        ts.append(self.dyn_dry(e))
    if len(ts) < 2:
        return DYN in ts
    if self.dyn_callables(ts):
        return False
    j = ts[0]
    for t in ts[1:]:
        j = self.join(j, t) if j != "" else ""
    return j == "" or j == DYN


def gen_dyn_callables(self, ts: list[str]) -> bool:
    # are ts, the types of a display's items, a Callable's and functions' after it: Callables of
    # its type, as the display compiles them in modules that do not opt in, rather than Any
    # values, which no builtin function is yet (#782)
    return len(ts) > 0 and is_callable(unopt(ts[0])) and len([t for t in ts[1:] if t != ts[0] and not is_fn(t)]) == 0


def gen_dyn_untyped_empty(self, e: Node) -> bool:
    # does e hold an empty list or dict display that nothing in e types, which only the display
    # around e can (a dry run of e alone would reject it): one on its own or in a tuple display,
    # whose items each have their own type, or one in a display that no item before it types
    # (dyn_untyped_items); list(), dict() and set() are such displays too. An item that holds one
    # that its own items type, ([1], []), decides with the others whether a display's items have
    # one type (#782). Remembered for the statement (dyn_memo), as each level of a nested display
    # asks it of the levels inside again
    if e.kind != "tuple" and e.kind != "call" and e.kind != "list" and e.kind != "dict" and e.kind != "set":
        return False
    m = dyn_memo_of(self, e)
    if m is not None and m.empty >= 0:
        return m.empty == 1
    empty = dyn_untyped_empty_of(self, e)
    # (recorded after the answer: its dry runs may compile a statement, as a comprehension's
    # loop, which starts dmemo anew)
    dyn_memo(self, e).empty = 1 if empty else 0
    return empty


def dyn_untyped_empty_of(self, e: Node) -> bool:
    # dyn_untyped_empty's answer, worked out
    if e.kind == "tuple":
        return len([k for k in e.kids if self.dyn_untyped_empty(k)]) > 0
    if e.kind == "call":
        return len(e.kids) == 1 and self.empty_ctor(e) != ""
    if e.kind != "list" and e.kind != "dict" and e.kind != "set":
        return False
    if len(e.kids) == 0:
        return True
    if e.kind == "dict":
        return self.dyn_untyped_items([e.kids[i] for i in range(0, len(e.kids), 2)]) or self.dyn_untyped_items([e.kids[i] for i in range(1, len(e.kids), 2)])
    return self.dyn_untyped_items(e.kids)


def gen_empty_ctor(self, e: Node) -> str:
    # "list", "dict" or "set" where call e is list(), dict() or set() of the builtin, else ""
    f = e.kids[0]
    return f.s if len(e.kids) == 1 and f.kind == "name" and f.s in ["list", "dict", "set"] and not self.bound(f.s) else ""


def gen_dyn_untyped_items(self, ks: list[Node]) -> bool:
    # do the items ks of a display (a dict's keys, or its values) hold an empty display that no
    # item before it types: typed code types an empty item by the items before it, so where one of
    # them is a container of the same kind that holds none ([[1], []], [list([1]), []], not
    # [1.5, []]): a display by its kind, another expression by the type a dry run gives it (dyn_dry
    # remembers it, and compiling the display compiles the item anyway)
    typed: dict[str, bool] = {}  # (the kinds of the containers before the item that hold none)
    for k in ks:
        if self.dyn_untyped_empty(k):
            if (self.empty_ctor(k) if k.kind == "call" else k.kind) not in typed:
                return True
        elif k.kind == "list" or k.kind == "dict" or k.kind == "set" or k.kind == "tuple":
            typed[k.kind] = True
        elif k.kind != "starred" and k.kind != "dstar":
            t = unopt(self.dyn_dry(k))
            typed["list" if is_list(t) else "dict" if is_dict(t) else "set" if is_set(t) else "tuple" if is_tuple(t) or is_vtuple(t) else ""] = True
    return False


def gen_dyn_dry(self, e: Node) -> str:
    # dry(e) of an item of a display that dyn_mixed decides, or of an argument of a dict method
    # that big_dict_method decides (bigints.py), remembered for the statement being compiled
    # (gen_stmt forgets them): compiling the display or the call compiles e again, and each e
    # that holds a display or such a call decides it again, so that without this the work doubled
    # with each level of nesting (#781). A literal or a name costs no more to compile again
    if e.kind in ["int", "float", "str", "bytes", "True", "False", "None", "name"]:
        return self.dry(e, "")
    m = dyn_memo_of(self, e)
    if m is not None and m.dried:
        return m.dry
    narrowing = dyn_narrowing(self)
    t = self.dry(e, "")
    m = dyn_memo(self, e)  # (after the run, which may compile a statement that starts dmemo anew)
    m.dry = t
    m.dried = True
    m.narrowing = narrowing
    return t


def dyn_narrowing(self) -> str:
    # the narrowing in effect here, as text; a tab where it has a fact of an attribute path
    # (path_fact), which a call or a store that compiles before a read voids: dyn_mixed's dry run
    # of an item does not follow the items before it, as their compilation does
    out: list[str] = []
    for k in self.narrowed:
        v = self.narrowed[k]
        if "\t" in v:
            return "\t"
        out.append(k + " " + v)
    return "\n".join(out)


def dyn_dried(self, e: Node, want: str) -> str:
    # the type that dyn_dry gave expression e, where a dry run compiles it again (gen_expr) and
    # nothing else (or that type) is expected, with the narrowing of its dry run (dyn_narrowing)
    # and no attribute path's; else ""
    m = dyn_memo_of(self, e)
    if m is None or not m.dried or m.dry == "" or (want != "" and want != m.dry) or m.narrowing == "\t":
        return ""
    return m.dry if m.narrowing == dyn_narrowing(self) else ""


def dyn_memo_of(self, e: Node) -> DMemo | None:
    # what dmemo remembers of node e for the statement being compiled (dyn_memo), or None
    j = e.memo - 1
    if j >= 0 and j < len(self.dmemo) and self.dmemo[j].n is e:
        return self.dmemo[j]
    return None


def dyn_memo(self, e: Node) -> DMemo:
    # what dmemo remembers of node e for the statement being compiled (gen_stmt forgets it, and a
    # function's compilation starts its own), made the first time it is asked: Node.memo is its
    # index + 1, where the record still holds e (an earlier statement's index holds another or none)
    found = dyn_memo_of(self, e)
    if found is not None:
        return found
    m = DMemo(e)
    put_memo(e, len(self.dmemo) + 1)
    self.dmemo.append(m)
    return m


def dyn_walrus(self, e: Node) -> list[str]:
    # the names that the := expressions in e bind, as walrus_names finds them, remembered for the
    # statement (dyn_memo) at each node, so that each level of a nested display asks its items
    # once: a lambda's are those of its defaults
    if e.kind != "walrus" and len(e.kids) == 0:
        return []
    m = dyn_memo(self, e)
    if not m.walked:
        out: dict[str, bool] = {}
        if e.kind == "walrus":
            out[e.s] = True
        for k in [p.kids[1] for p in e.kids[0].kids] if e.kind == "lambda" else e.kids:
            for nm in dyn_walrus(self, k):
                out[nm] = True
        m.walrus = [nm for nm in out]
        m.walked = True
    return m.walrus



def gen_dyn_fn_type(self, ft: str) -> str:
    # @dtf.<n>: the DynType of the boxes of function values of type ft (a def's, a closure's, a
    # bound method's, a Callable's), made once: DK_FUNC, descriptor Z (runtime.c prints such a
    # value as <function>, and compares and hashes it by identity), the name of its type. Each is
    # a case of the dispatchers that call boxes (callv.<n>)
    if ft in self.dynfnt:
        return self.dynfnt[ft]
    name = f"@dtf.{len(self.dynfnt)}"
    self.dynfnt[ft] = name
    self.dynfuncs.append(ft)
    dt = Data("dyntype", name)
    tn = "method" if ft.startswith("fn[m:") or ft.startswith("fn[k:") else "builtin_function_or_method" if ft.startswith("fn[d:") or ft.startswith("fn[b:") else "function"
    dt.refs = [self.sconst("Z"), self.sconst(tn), "null"]
    # (a bound method's box is its identity, as each evaluation of o.m makes a new method object)
    dt.items = [Val(str(DK_FUNC), "int"), Val("-1", "int"), Val(str(DF_BOXID) if ft.startswith("fn[m:") or ft.startswith("fn[d:") or ft.startswith("fn[k:") else "0", "int")]
    self.consts.append(dt)
    return name


def gen_dyn_kind_type(self, name: str) -> str:
    # the DynType that a comparison of a Callable's type takes for a Callable made from a value of
    # Python type name (a CALLABLE_KINDS' other than a function's: refl_callable_dyntype): type's for a
    # class, else @dtk.<name>, which no box holds, DK_FUNC and named name, as pys_dyn_same_type
    # compares a function's type's
    if name == "type":
        return self.rtdata("pys_dyntype_type")
    g = "@dtk." + name
    if g not in self.dynboxes:
        self.dynboxes[g] = True
        dt = Data("dyntype", g)
        dt.refs = [self.sconst("Z"), self.sconst(name), "null"]
        dt.items = [Val(str(DK_FUNC), "int"), Val("-1", "int"), Val("0", "int")]
        self.consts.append(dt)
    return g


def gen_dyn_fn_box(self, v: Val) -> Val:
    # function value v boxed: a def of a module's top level has no value (null), so that its box
    # is a constant of its own, whose payload, the address of its DynType, tells it apart from
    # other functions; a closure's box holds its env, a bound method's its object, a Callable's
    # its {code, env} object
    if v.t.startswith("fn[m:"):
        dot = v.t.rfind(".")
        cls = v.t[5:dot]
        if self.classes[cls].tag > 0:
            # A method read through either base compares equal and takes the concrete
            # override's keywords/defaults. Keep the receiver as its box's payload.
            t = gen_dyn_tagged_type(self, Val(v.v, cls), v.t[dot + 1 : -1])
            return Val(self.rt("pys_dyn_ref", "ptr", [f"ptr {t}", f"ptr {v.v}"]), DYN)
    t = self.dyn_fn_type(v.t)
    if v.t.startswith("fn[f:") or v.t.startswith("fn[b:") or v.t.startswith("fn[s:"):
        g = "@dbx." + t[5:]
        if g not in self.dynboxes:
            self.dynboxes[g] = True
            d = Data("dynbox", g)
            d.refs = [t]
            self.consts.append(d)
        return Val(g, DYN)
    return Val(self.rt("pys_dyn_ref", "ptr", [f"ptr {t}", f"ptr {v.v}"]), DYN)


def gen_dyn_call_value(self, o: Val, args: list[Node]) -> Val:
    gen_dyn_object_only(self, "a call", [o])
    # o(args) for a dyn o: the function its box holds, called with the arguments boxed, positional
    # and keyword arguments, once they are evaluated, as CPython calls the value (callv.<shape>:
    # call_shape)
    for a in args:
        if a.kind == "starred" or a.kind == "dstar":
            self.err("a call of an Any value takes no * or ** arguments here")
    vals = [self.dyn_box(self.expr(a.kids[0] if a.kind == "kw" else a, DYN)) for a in args]
    return self.dyn_call(self.dyn_dispatcher(f"callv.{call_shape(args)}", [DYN] * (len(args) + 1), DYN, "__call__"), [o] + vals)


def dyn_star_source(self, value: Val) -> Val:
    # Star expansion copies the outer sequence, never its elements. Native
    # storage is read with its own layout before its items enter the call pack.
    if is_list(value.t) and self.dyn_boxable(value.t) != "":
        value = boxed_list_items(self, [value])
    elif is_vtuple(value.t) and value.t != "vtuple[dyn]":
        item = made_var("__pys_star_item", self.line)
        value = self.expr(mk("listcomp", "", self.line, [item, item, self.vnode(value)]), "list[dyn]")
    return self.dyn_box(value)


def dyn_keyword_source(self, value: Val) -> Val:
    # A ** mapping contributes a fresh set of entries to a call. Converting
    # these entries does not change the source dictionary or its aliases.
    if is_kw(value.t):
        entries: list[Node] = []
        for j in range(len(kw_names(value.t))):
            entries.extend([mk("str", kw_names(value.t)[j], self.line, []), self.vnode(self.tget(self.kw_tuple(value), j))])
        value = self.expr(mk("dict", "", self.line, entries), "dict[dyn,dyn]")
    elif is_dict(value.t) and value.t != "dict[dyn,dyn]":
        if targs(value.t)[0] != "str":
            self.err("runtime ** unpacking of a typed dict requires str keys; use dict[Any, Any] for other key types")
        key = made_var("__pys_keyword_key", self.line)
        val = made_var("__pys_keyword_value", self.line)
        pair = mk("tuple", "", self.line, [key, val])
        items = mk("call", "", self.line, [mk("attr", "items", self.line, [self.vnode(value)])])
        comp = mk("listcomp", "", self.line, [pair, pair, items])
        value = self.expr(mk("dictcomp", "", self.line, [comp]), "dict[dyn,dyn]")
    return self.dyn_box(value)


def gen_dyn_star_call(self, o: Val, args: list[Node], method: str = "", found: Val | None = None) -> Val:
    # The callable/receiver and attribute lookup were captured by star_call.
    # CPython consumes a sole * operand after all keyword groups, but consumes
    # each star of a multi-part positional list before the next operand runs.
    name = self.dyn_dispatcher("callname", [DYN], "str", "")
    stringify = self.dyn_dispatcher("str", [DYN], "str", "__str__")
    self.called[name.ll] = True
    self.called[stringify.ll] = True
    who = o
    namefn = name.ll
    if method != "" and found is not None:
        methodname = self.dyn_dispatcher("callnamem." + method, [DYN], "str", method)
        self.called[methodname.ll] = True
        ismethod = self.ptr_cmp("==", found, Val("null", DYN)).v
        who = Val(self.select(ismethod, o, found), DYN)
        namefn = self.select(ismethod, Val(methodname.ll, "%ptr"), Val(name.ll, "%ptr"))
    pos = Val(self.rt("pys_list_new", "ptr", ["i64 0"], t="list[dyn]"), "list[dyn]")
    kws = self.expr(mk("dict", "", self.line, []), "dict[dyn,dyn]")
    positional = [a for a in args if a.kind not in ["kw", "dstar"]]
    sole = len(positional) == 1 and positional[0].kind == "starred"
    held = Val("", "")
    for a in positional:
        value = self.expr(a.kids[0] if a.kind == "starred" else a, DYN)
        if sole:
            held = value
        elif a.kind == "starred":
            value = dyn_star_source(self, value)
            self.rt("pys_dyn_star_extend", "void", [f"ptr {pos.v}", f"ptr {value.v}", f"ptr {who.v}", "ptr null"])
        else:
            self.list_store(pos, self.dyn_box(value), "append")
    keywords = [a for a in args if a.kind in ["kw", "dstar"]]
    names: list[str] = []
    values: list[Val] = []
    for j in range(len(keywords)):
        a = keywords[j]
        if a.kind == "dstar":
            value = dyn_keyword_source(self, self.expr(a.kids[0], DYN))
            self.rt("pys_dyn_kw_merge", "void", [f"ptr {kws.v}", f"ptr {value.v}", f"ptr {who.v}", f"ptr {namefn}", f"ptr {stringify.ll}"])
        else:
            names.append(a.s)
            values.append(self.dyn_box(self.expr(a.kids[0], DYN)))
            # Explicit keywords between two ** operands form one dictionary:
            # all their value expressions run before that dictionary is merged.
            if j + 1 == len(keywords) or keywords[j + 1].kind == "dstar":
                entries: list[Node] = []
                for k in range(len(names)):
                    entries.extend([mk("str", names[k], self.line, []), self.vnode(values[k])])
                group = self.dyn_box(self.expr(mk("dict", "", self.line, entries), "dict[dyn,dyn]"))
                self.rt("pys_dyn_kw_merge", "void", [f"ptr {kws.v}", f"ptr {group.v}", f"ptr {who.v}", f"ptr {namefn}", f"ptr {stringify.ll}"])
                names = []
                values = []
    if sole:
        held = dyn_star_source(self, held)
        self.rt("pys_dyn_star_extend", "void", [f"ptr {pos.v}", f"ptr {held.v}", f"ptr {who.v}", f"ptr {namefn}"])
    call = self.dyn_dispatcher("callpack", [DYN, "list[dyn]", "dict[dyn,dyn]"], DYN, "")
    if method == "" or found is None:
        return self.dyn_call(call, [o, pos, kws])
    field = self.label()
    bound = self.label()
    end = self.label()
    ph = Ins("phi", DYN, "")
    self.cbr(self.ptr_cmp("==", found, Val("null", DYN)).v, bound, field)
    self.place(field)
    value = self.dyn_call(call, [found, pos, kws])
    self.incoming(ph, value.v, self.cur)
    self.br(end)
    self.place(bound)
    value = self.dyn_call(self.dyn_dispatcher("callpackm." + method, [DYN, "list[dyn]", "dict[dyn,dyn]"], DYN, method), [o, pos, kws])
    self.incoming(ph, value.v, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), DYN)


def dyn_packed_function(self, ft: str) -> FnInfo | None:
    if ft.startswith("fn[f:"):
        return self.funcs[ft[5:-1]]
    if ft.startswith("fn[c:"):
        return self.closures[int(ft[5:ft.find(":", 5)])].f
    if ft.startswith("fn[m:"):
        dot = ft.rfind(".")
        return self.classes[ft[5:dot]].methods[ft[dot + 1:-1]]
    return None


def dyn_packed_name(self, o: Val, method: str) -> None:
    # Runtime helpers invoke this only on an error. Function/method/class names
    # are static; callable objects use their __str__ at the actual error point.
    typ = Val(self.dyn_typeof(o), "dyntype")
    if method != "":
        for c in [x for x in self.dynclasses if method in self.classes[x].methods]:
            fm = self.classes[c].methods[method]
            hit = self.label()
            rest = self.label()
            self.cbr(self.ptr_cmp("==", typ, Val(self.dyntypes[c], "dyntype")).v, hit, rest)
            self.place(hit)
            self.ret_(Val(self.sconst((fm.mod if fm.mod != "" else "__main__") + "." + self.qualname(fm) + "()"), "str"))
            self.place(rest)
        self.ret_(self.concat([self.dyn_type_name(o), Val(self.sconst("." + method + "()"), "str")]))
        return
    for ft in [x for x in self.dynfuncs]:
        fm = dyn_packed_function(self, ft)
        if fm is None:
            continue
        hit = self.label()
        rest = self.label()
        self.cbr(self.ptr_cmp("==", typ, Val(self.dynfnt[ft], "dyntype")).v, hit, rest)
        self.place(hit)
        self.ret_(Val(self.sconst((fm.mod if fm.mod != "" else "__main__") + "." + self.qualname(fm) + "()"), "str"))
        self.place(rest)
    meta = self.label()
    rest = self.label()
    self.cbr(self.ptr_cmp("==", typ, Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, meta, rest)
    self.place(meta)
    rec = boxed_class_record(self, o)
    mod = Val(self.mload("str", self.maddr("%ptr", rec, "2")), "str")
    qual = Val(self.mload("str", self.maddr("%ptr", rec, "1")), "str")
    self.ret_(self.concat([mod, Val(self.sconst("."), "str"), qual, Val(self.sconst("()"), "str")]))
    self.place(rest)
    self.ret_(self.dyn_str(o))


def dyn_packed_default(self, f: FnInfo, pre: list[Val], j: int) -> Val:
    # Definition-time defaults use the same global/env slots as call_fn.
    # This helper runs only on the omitted-argument branch.
    df = self.dflt_fn(f)
    t = f.ptypes[j]
    check = f.name == "__init__" or (t != "" and df.dglob[j] in ["", "=None"] and is_const(f.defaults[j]))
    if check and not dyn_class_defaults(self, f, [i for i in range(len(f.params)) if i != j], 0):
        self.raise_("NotImplementedError", self.sconst(f"{self.fname(f)}() through runtime unpacking cannot bind this default value"))
        return Val("undef", t if t != "" else DYN)
    if df.dglob[j] == "" and (not is_const(f.defaults[j]) or (identity_default(f.defaults[j]) and self.fn_identity(df))):
        self.early_default(df, j)
    if df.dglob[j].startswith("!") or df.dglob[j] == "()":
        self.raise_("NotImplementedError", self.sconst(f"{self.fname(f)}() through runtime unpacking cannot bind this default value"))
        return Val("undef", t if t != "" else DYN)
    if df.dglob[j] == "=None":
        value = Val("null", "None")
    elif df.dglob[j].startswith("&"):
        t = t if t != "" else df.dtypes[j]
        if df.dtypes[j] != "" and bstorage_join(self, t, df.dtypes[j]) == df.dtypes[j]:
            t = df.dtypes[j]  # (the owner's proved slot layout, also in optional adapters)
        value = Val(self.mload(t, self.maddr("int", pre[0].v, df.dglob[j][1:], True)), t)
        if self.fn_identity(f) and numeric_identity(t):
            clo = self.closures[f.clo]
            offset = len(clo.caps) + closure_default_slots(clo) + len(clo.iflags) + clo.defs.index(j)
            value.idfrom = self.mload("dyn", self.maddr("int", pre[0].v, str(offset), True))
    elif df.dglob[j] != "":
        t = t if t != "" else df.dtypes[j]
        if df.dtypes[j] != "" and bstorage_join(self, t, df.dtypes[j]) == df.dtypes[j]:
            t = df.dtypes[j]
        value = Val(self.mload(t, df.dglob[j]), t)
        if self.fn_identity(df) and numeric_identity(t):
            value.idfrom = self.mload("dyn", df.dglob[j] + ".box")
    else:
        value = self.expr(f.defaults[j], t)
    return self.pcoerce(value, f.ptypes[j], f, j) if f.ptypes[j] != "" else self.dyn_box(value)


def dyn_packed_slots(self, fm: FnInfo, own: int, pos: Val, kws: Val) -> Val:
    # Binding validates the entire call before unboxing a single argument.
    # Missing defaults are null slots; a supplied Python None is a non-null box.
    last = fm.npos if fm.npos >= 0 else len(fm.params)
    required = "".join("1" if d.kind == "noann" else "0" for d in fm.defaults)
    off = 1 if fm.deco == "classmethod" else -1 if fm.clo >= 0 else 0
    return Val(self.rt("pys_dyn_bind", "ptr", [f"ptr {pos.v}", f"ptr {kws.v}", f"ptr {self.sconst(self.fname(fm))}",
                f"ptr {self.sconst(chr(1).join(fm.params))}", f"ptr {self.sconst(required)}", f"i64 {last}", f"i64 {fm.posonly}", f"i64 {own}", f"i64 {off}"]), "list[dyn]")


def dyn_packed_args(self, fm: FnInfo, pre: list[Val], slots: Val) -> list[Node]:
    own = len(pre)
    last = fm.npos if fm.npos >= 0 else len(fm.params)
    args: list[Node] = []
    for j in range(own, len(fm.params)):
        value = self.list_item(slots, Val(str(j), "int"))
        optional = fm.defaults[j].kind != "noann"
        missing = self.label() if optional else ""
        present = self.label() if optional else ""
        end = self.label() if optional else ""
        vals: list[Val] = []
        blocks: list[str] = []
        if optional:
            self.cbr(self.ptr_cmp("==", value, Val("null", DYN)).v, missing, present)
            self.place(missing)
            default = dyn_packed_default(self, fm, pre, j)
            if not self.term:
                vals.append(default)
                blocks.append(self.cur)
                self.br(end)
            self.place(present)
        t = fm.ptypes[j]
        if t != "" and not dyn_class_argument(self, t):
            self.raise_("NotImplementedError", self.sconst(f"{self.fname(fm)}() through runtime unpacking cannot receive parameter '{fm.params[j]}' with this layout"))
        else:
            value = self.pcoerce(value, t, fm, j) if t != "" else value
            if optional:
                vals.append(value)
                blocks.append(self.cur)
                self.br(end)
        if optional:
            value = self.refl_phi(vals, blocks, end, "runtime call default")
        if self.term:
            return []
        node = self.vnode(value)
        args.append(node if j < last else mk("kw", fm.params[j], self.line, [node]))
    return args


def dyn_packed_work(self) -> list[list[str]]:
    # New operation dispatchers can be compiled within an optional attempt.
    # New object/layout helpers would escape to program's later worklists.
    return [list(self.dynclasses), list(self.dynfuncs), list(self.ocls), list(self.ocmp), list(self.one), list(self.xobj), list(self.hcls), list(self.xcls), list(self.xctors)]


def dyn_packed_invoke(self, f: FnInfo, fm: FnInfo, pre: list[Val], pos: Val, kws: Val, constructed: Val | None = None) -> None:
    if constructed is None and fm.cls == COMPLEXC and fm.name == "__init__":
        # (object.__init__ of a complex number complex_new made, called again with unpacked
        # arguments, x.__init__(*args) or a bound method's m(*args): it takes any, which the caller
        # unpacked, and returns None, as the call.__init__ arm and a typed call do, leaving x as it is)
        self.dyn_return(f, Val("null", "None"))
        return
    if fm.bad != "" or fm.vararg >= 0 or fm.kwarg >= 0 or fm.pyexport or len(fm.defaults) != len(fm.params):
        self.raise_("NotImplementedError", self.sconst(f"{self.fname(fm)}() through runtime unpacking requires a supported fixed signature"))
        return
    if constructed is not None and fm.node.kids[0].kind == "noann":
        npos = self.builtin("len", [self.vnode(pos)], "")
        nkw = self.builtin("len", [self.vnode(kws)], "")
        self.guard(self.scalar("or", [self.num_cmp("!=", npos, Val("0", "int")), self.num_cmp("!=", nkw, Val("0", "int"))]), f"TypeError: {own_name(constructed.t)}() takes no arguments")
    slots = dyn_packed_slots(self, fm, len(pre), pos, kws)
    attempt = "protocol:callpack:" + fm.ll + ":" + ",".join(v.t for v in pre)
    if self.is_declined(attempt):
        self.raise_("NotImplementedError", self.sconst(f"{self.fname(fm)}() through runtime unpacking cannot compile this callable adapter"))
        return
    previous = self.xtry
    self.xtry = attempt
    hints = dict(self.newhints)
    declined = dict(self.newx)
    called = dict(self.called)
    dispatchers = list(self.dynfns)
    work = dyn_packed_work(self)
    try:
        args = dyn_packed_args(self, fm, pre, slots)
        if not self.term:
            result = self.call_fn(fm, pre, args, direct=True)
            if constructed is not None:
                self.init_result(result)
                if not self.term:
                    self.ret_(self.dyn_box(constructed))
            elif not self.term:
                self.dyn_return(f, result)
        # Generic bodies compile synchronously; imported fixed callees and new
        # dynamic operation dispatchers are deferred. Keep newly reached work
        # inside this attempt, leaving independent calls on program's worklist.
        fr = self.save()
        self.modlevel = False
        self.lenient = False
        while True:
            self.xtry = attempt
            dyn_iteration_hooks(self)
            if dyn_packed_work(self) != work:
                self.err("runtime callable adapter requires additional object helpers")
            pending = [g for g in self.lazy.values() if g.ll in self.called and g.ll not in called and g.ll not in self.compiled and not g.generic]
            dynamic = [k for k in self.dynfns if k not in dispatchers and self.dynfns[k].ll not in self.compiled and self.dynfns[k].ll not in self.building]
            if len(pending) == 0 and len(dynamic) == 0:
                break
            for g in pending:
                if g.ll not in self.compiled:
                    self.xtry = attempt
                    self.function(g, g.node.kids[2].kids)
            for key in dynamic:
                self.xtry = attempt
                g = self.dynfns[key]
                self.function(g, [mk("dynbody", key, self.dynlines[key], [])])
        self.restore(fr)
        if self.newhints != hints:
            self.err("runtime callable adapter requires additional inference")
    except Rejoin:
        # A failed optional adapter must not export speculative layout hints
        # into the compiler's otherwise global inference restart, including
        # an inference-only retry that precedes a later unsupported body.
        nested = [k for k in self.newx if k not in declined and k != attempt]
        self.newhints = hints
        failed = attempt in self.newx
        self.newx = declined
        if len(nested) > 0 and not failed:
            # A nested protocol may install its own unsupported arm and
            # leave this otherwise usable adapter intact on the next pass.
            for key in nested:
                self.newx[key] = True
        else:
            self.newx[attempt] = True
        raise
    finally:
        self.xtry = previous


def gen_dyn_packed_fixed(self, t: str) -> bool:
    # whether runtime unpacking binds the arguments of function value type t (dyn_packed_invoke):
    # a function with retained parameter names and a fixed signature, no *args or **kwargs
    fm = dyn_packed_function(self, t)
    return fm is not None and gen_dyn_packed_fixed_fn(self, fm)


def gen_dyn_packed_fixed_fn(self, fm: FnInfo) -> bool:
    return fm.bad == "" and fm.vararg < 0 and fm.kwarg < 0 and not fm.pyexport and len(fm.defaults) == len(fm.params)


def dyn_packed_body(self, f: FnInfo, o: Val, pos: Val, kws: Val, method: str) -> None:
    # One runtime binder per reachable fixed signature, independent of the
    # number of argument lengths or keyword combinations a program supplies.
    typ = Val(self.dyn_typeof(o), "dyntype")
    if method == "":
        for ft in [x for x in self.dynfuncs]:
            hit = self.label()
            rest = self.label()
            self.cbr(self.ptr_cmp("==", typ, Val(self.dynfnt[ft], "dyntype")).v, hit, rest)
            self.place(hit)
            fm = dyn_packed_function(self, ft)
            if fm is None:
                self.raise_("NotImplementedError", self.sconst("runtime unpacking requires a callable with retained parameter names"))
            else:
                pre: list[Val] = []
                if ft.startswith("fn[c:"):
                    pre = [Val(self.dyn_payload(o, ft).v, "env")]
                elif ft.startswith("fn[m:") and fm.deco == "":
                    pre = [Val(self.dyn_payload(o, ft).v, ft[5:ft.rfind(".")])]
                dyn_packed_invoke(self, f, fm, pre, pos, kws)
            self.place(rest)
    for c in [x for x in self.dynclasses]:
        name = method if method != "" else "__call__"
        if name not in self.classes[c].methods:
            continue
        fm = self.classes[c].methods[name]
        hit = self.label()
        rest = self.label()
        self.cbr(self.ptr_cmp("==", typ, Val(self.dyntypes[c], "dyntype")).v, hit, rest)
        self.place(hit)
        dyn_packed_invoke(self, f, fm, [self.dyn_payload(o, c)] if fm.deco == "" else [], pos, kws)
        self.place(rest)
    if method != "":
        # (a class held as an Any value: its static and class methods, called as C.m(*args) calls
        # them, which bind as the class box's fixed-argument cases do: dyn_class_member; what else
        # a class gives for the name is not unpacked)
        kinds: dict[str, str] = {}
        for c in self.classes:
            if "@pys.refl.c." + c in self.reflrecs and dyn_class_plain(self, c):
                kind = dyn_class_member(self, c, method)
                if kind != "type" and kind != "":
                    kinds[c] = kind
        if len(kinds) > 0:
            box = self.label()
            other = self.label()
            self.cbr(self.ptr_cmp("==", typ, Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, box, other)
            self.place(box)
            rec = Val(boxed_class_record(self, o), "%ptr")
            for c in kinds:
                hit = self.label()
                rest = self.label()
                self.cbr(self.scalar_cmp("eq", rec, Val(self.refl_record(c), "%ptr")), hit, rest)
                self.place(hit)
                if kinds[c] == "method":
                    dyn_packed_invoke(self, f, self.classes[c].methods[method], [], pos, kws)
                else:
                    self.raise_("NotImplementedError", self.sconst(f"{short(c)}.{method}() of a class held as an Any value is not supported through runtime unpacking: {kinds[c]}"))
                self.place(rest)
            self.raise_("NotImplementedError", self.sconst(f"runtime unpacking of {method}() of this class is not supported"))
            self.place(other)
        self.raise_("NotImplementedError", self.sconst(f"runtime unpacking of builtin method {method}() is not supported"))
        return
    meta = self.label()
    other = self.label()
    self.cbr(self.ptr_cmp("==", typ, Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, meta, other)
    self.place(meta)
    rec = Val(boxed_class_record(self, o), "%ptr")
    for c in [x for x in self.classes if "@pys.refl.c." + x in self.reflrecs and self.classes[x].origin == "" and "__init__" in self.classes[x].methods]:
        hit = self.label()
        rest = self.label()
        self.cbr(self.scalar_cmp("eq", rec, Val(self.refl_record(c), "%ptr")), hit, rest)
        self.place(hit)
        ci = self.classes[c]
        declaration = ci.methods["__init__"]
        fm = dyn_class_initializer(self, c)
        if c in self.tmpl or ci.bad != "" or ci.mod in GLUE or ci.node.line in ENUMCLASSES or c in self.nts or self.is_dc(c) or "__init__" in ci.ftypes or "__init__" in ci.fdefault or declaration.prop or declaration.deco != "" or declaration.vararg >= 0 or declaration.kwarg >= 0:
            self.raise_("NotImplementedError", self.sconst(f"{short(c)}() through Any requires an ordinary class with a fixed initializer"))
        elif fm is None or c not in self.dynclasses:
            self.raise_("NotImplementedError", self.sconst(f"{short(c)}() through Any requires a statically compiled initializer and boxed instance layout"))
        elif len(self.abstract_of(c)) > 0:
            abstract = self.abstract_of(c)
            names = ", ".join([f"'{n}'" for n in abstract])
            self.raise_("TypeError", self.sconst(f"Can't instantiate abstract class {own_name(c)} without an implementation for abstract method{'s' if len(abstract) > 1 else ''} {names}"))
        else:
            value = self.new_obj(c)
            dyn_packed_invoke(self, f, fm, [value], pos, kws, value)
        self.place(rest)
    self.raise_("NotImplementedError", self.sconst("calling this class through runtime unpacking is not supported"))
    self.place(other)
    message = self.concat([Val(self.sconst("'"), "str"), self.dyn_type_name(o), Val(self.sconst("' object is not callable"), "str")])
    self.raise_("TypeError", message.v)


def gen_dyn_fn_takes(self, ft: str, key: str, an: list[Node]) -> str:
    # "" if a function value of type ft takes the arguments an of call dispatcher key's case (see
    # call_shape), else CPython's TypeError: keyword arguments as a typed call binds them
    n = shape_npos(key)
    if is_callable(ft):
        if len(shape_kws(key)) > 0:
            return f"TypeError: a call of a {typestr(ft)} takes positional arguments only"  # (typed code's error: it has no names)
        k = len(targs(ft)) - 1
        return "" if k == n else f"TypeError: the function takes {k} positional argument{'s' if k != 1 else ''} but {n} {'were' if n != 1 else 'was'} given"
    k = ft[3:-1]
    f: FnInfo | None = None
    own = 0
    if k.startswith("f:"):
        f = self.funcs[k[2:]] if k[2:] in self.funcs else None
    elif k.startswith("c:"):
        f = self.closures[int(k[2 : k.find(":", 2)])].f
        own = 1  # (its env, which a call passes first)
    elif k.startswith("m:"):
        c = k[2 : k.rfind(".")]
        f = self.classes[c].methods[k[k.rfind(".") + 1 :]] if c in self.classes and k[k.rfind(".") + 1 :] in self.classes[c].methods else None
        own = 1 if f is not None and f.deco == "" else 0
    if f is None:
        return "TypeError: the function cannot be called with positional arguments only"
    dup = dup_kw(key)
    if dup >= 0:
        # (a keyword argument named twice: CPython's TypeError, as it merges them before the call)
        return f"TypeError: {f.mod if f.mod != '' else '__main__'}.{self.qualname(f)}() got multiple values for keyword argument '{shape_kws(key)[dup]}'"
    if f.bad == "" and len(f.defaults) >= len(f.params) and (len(shape_kws(key)) > 0 or k.startswith("c:")):
        # (keyword arguments as a typed call binds them, and a closure's by its qualified name, its
        # env not counted: arity_error)
        e = self.arity_error(f, own, an)
        return "" if e == "" else "TypeError: " + e
    if self.dyn_takes(f, own, n):
        return ""
    if f.bad == "" and not k.startswith("c:"):
        return "TypeError: " + self.dyn_arity(f, own, n)  # (by its qualified name, as a method call's)
    have = len(f.params) - own
    return f"TypeError: {short(f.name) if not k.startswith('c:') else k[k.find(':', 2) + 1 : k.find('@')]}() takes {have} positional argument{'s' if have != 1 else ''} but {n} {'were' if n != 1 else 'was'} given"



def gen_dyn_sum_slots(self, r: Reduce) -> None:
    # Shared by list/Any iteration and streaming generators. These are this reduction's
    # local slots, not speculative compiler state. The boxed accumulator keeps GC roots.
    r.acc = self.alloca(DYN, "")
    r.facc = self.alloca("float", "")
    r.comp = self.alloca("float", "")
    r.phase = self.alloca("int", "")


def gen_dyn_sum_start(self, r: Reduce, start: Val) -> None:
    # CPython 3.13 sums in three phases: small ints, compensated floats, then generic
    # addition. Leaving a phase is permanent, including overflow or a user callback.
    value = self.dyn_box(start)
    self.guard(self.dyn_test(value, ["str"]), "TypeError: sum() can't sum strings [use ''.join(seq) instead]")
    self.mem_store(Val(r.acc, "&dyn"), value)
    self.mstore("float", fbits("0.0"), r.facc)
    self.mstore("float", fbits("0.0"), r.comp)
    kind = Val(self.dyn_typeof(value), "dyntype")
    small = self.ptr_cmp("==", kind, Val(self.dyn_type("int"), "dyntype")).v
    self.mstore("int", self.select(small, Val("0", "int"), Val("2", "int")), r.phase)
    ints = self.label()
    nonint = self.label()
    floats = self.label()
    end = self.label()
    self.cbr(small, ints, nonint)
    self.place(ints)
    # CPython unboxes an integer start; a callback must see a new box when that
    # phase ends, even when it is the first item. Preserve other starts' identity.
    n = self.dyn_payload(value, "int")
    self.mem_store(Val(r.acc, "&dyn"), Val(self.rt("pys_dyn_int", "ptr", [f"i64 {n.v}"]), DYN))
    self.br(end)
    self.place(nonint)
    self.cbr(self.ptr_cmp("==", kind, Val(self.dyn_type("float"), "dyntype")).v, floats, end)
    self.place(floats)
    self.mstore("float", self.dyn_payload(value, "float").v, r.facc)
    self.mstore("int", "1", r.phase)
    self.br(end)
    self.place(end)


def gen_dyn_sum_item(self, r: Reduce, value: Val) -> None:
    item = self.dyn_box(value)
    kind = Val(self.dyn_typeof(item), "dyntype")
    small = self.ptr_cmp("==", kind, Val(self.dyn_type("int"), "dyntype")).v
    boolean = self.ptr_cmp("==", kind, Val(self.dyn_type("bool"), "dyntype")).v
    integer = self.scalar("or", [Val(small, "bool"), Val(boolean, "bool")])
    phase = Val(self.mload("int", r.phase), "int")
    floats = self.label()
    others = self.label()
    end = self.label()
    self.cbr(self.num_cmp("==", phase, Val("1", "int")).v, floats, others)
    self.place(others)
    total = self.dyn_arith("+", self.mem_load(Val(r.acc, "&dyn")), item)
    self.mem_store(Val(r.acc, "&dyn"), total)
    ints = self.label()
    self.cbr(self.num_cmp("==", phase, Val("0", "int")).v, ints, end)
    self.place(ints)
    resultkind = Val(self.dyn_typeof(total), "dyntype")
    stillsmall = self.ptr_cmp("==", resultkind, Val(self.dyn_type("int"), "dyntype")).v
    keep = self.scalar("and", [Val(integer, "bool"), Val(stillsmall, "bool")])
    self.mstore("int", self.select(keep, Val("0", "int"), Val("2", "int")), r.phase)
    enter = self.label()
    self.cbr(self.ptr_cmp("==", resultkind, Val(self.dyn_type("float"), "dyntype")).v, enter, end)
    self.place(enter)
    self.mstore("float", self.dyn_payload(total, "float").v, r.facc)
    self.mstore("int", "1", r.phase)
    self.br(end)
    self.place(floats)
    compensate = self.label()
    nonfloat = self.label()
    self.cbr(self.ptr_cmp("==", kind, Val(self.dyn_type("float"), "dyntype")).v, compensate, nonfloat)
    self.place(compensate)
    self.neumaier(r.facc, r.comp, self.dyn_payload(item, "float").v)
    self.br(end)
    self.place(nonfloat)
    plain = self.label()
    generic = self.label()
    self.cbr(integer, plain, generic)
    self.place(plain)
    # Bool and in-range int payloads share their numeric bits. Ints added during
    # the float phase are deliberately not compensated, as in the typed path.
    x = self.as_float(self.dyn_payload(item, "int"))
    self.mstore("float", self.scalar("fadd", [Val(self.mload("float", r.facc), "float"), x]), r.facc)
    self.br(end)
    self.place(generic)
    # Flush the compensation before calling user code; never re-enter the float
    # phase even if that callback returns a float. Wide ints also take this path.
    partial = Val(self.comp_end(r.facc, r.comp), "float")
    self.mem_store(Val(r.acc, "&dyn"), self.dyn_arith("+", partial, item))
    self.mstore("int", "2", r.phase)
    self.br(end)
    self.place(end)


def gen_dyn_sum_end(self, r: Reduce) -> Val:
    phase = Val(self.mload("int", r.phase), "int")
    floats = self.label()
    others = self.label()
    ints = self.label()
    end = self.label()
    self.cbr(self.num_cmp("==", phase, Val("1", "int")).v, floats, others)
    self.place(floats)
    self.mem_store(Val(r.acc, "&dyn"), self.dyn_box(Val(self.comp_end(r.facc, r.comp), "float")))
    self.br(end)
    self.place(others)
    self.cbr(self.num_cmp("==", phase, Val("0", "int")).v, ints, end)
    self.place(ints)
    # Even an empty small-int sum returns a freshly boxed result (subject to the
    # runtime's small-int cache); bool/wide/custom starts retain their identity.
    # The small-int phase keeps an int box, and testing its tag guards the read.
    acc = self.mem_load(Val(r.acc, "&dyn"))
    small = self.label()
    self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(acc), "dyntype"), Val(self.dyn_type("int"), "dyntype")).v, small, end)
    self.place(small)
    n = self.dyn_payload(acc, "int")
    self.mem_store(Val(r.acc, "&dyn"), Val(self.rt("pys_dyn_int", "ptr", [f"i64 {n.v}"]), DYN))
    self.br(end)
    self.place(end)
    return self.mem_load(Val(r.acc, "&dyn"))


def gen_dyn_sum(self, xs: Val, start: Val) -> Val:
    gen_dyn_object_only(self, "sum()", [xs, start])
    # The list's length is reread after each addition, including user callbacks.
    if xs.t != DYN and not is_list(xs.t):
        self.err(f"sum() of {typestr(xs.t)} is not supported")
    it = self.iterable(xs) if xs.t == DYN else xs
    r = Reduce("sum", start.t)
    self.dyn_sum_slots(r)
    ctr = self.alloca("int", "")
    self.dyn_sum_start(r, start)
    self.mstore("int", "0", ctr)
    head = self.label()
    body = self.label()
    end = self.label()
    self.br(head)
    self.place(head)
    i = self.mload("int", ctr)
    item = Val("", DYN)
    if xs.t == DYN:
        item = Val(self.rt("pys_dyn_next", "ptr", [f"ptr {it.v}"]), DYN)
        self.cbr(self.ptr_cmp("!=", item, Val("null", DYN)).v, body, end)
    else:
        self.cbr(self.num_cmp("<", Val(i, "int"), Val(self.mload("int", xs.v), "int")).v, body, end)
    self.place(body)
    if xs.t != DYN:
        item = self.list_item(xs, Val(i, "int"))
    self.dyn_sum_item(r, item)
    self.mstore("int", self.scalar("add", [Val(i, "int"), Val("1", "int")]), ctr)
    self.br(head)
    self.place(end)
    return self.dyn_sum_end(r)


def gen_json_any(self, name: str, args: list[Node], want: str, resultsoft: bool, policy: bool = True) -> Val | None:
    # json.loads(), json.dumps(), or the native _raw_decode adapter in an opt-in module:
    # dyn: lib's function of Any values (JSONANY, which the loader adds to a program that has such
    # a module and json) where the document is Any values, so that loads() decodes it into Any's
    # containers and dumps() encodes those as the objects they are, with no copy (#779); else
    # None, json's own function of JSONValue. _raw_decode explicitly requests Any storage;
    # loads() where its result becomes Any storage (want
    # holds Any values); dumps() where its argument does, or is a list, dict or tuple display or a
    # list or dict comprehension, which is then Any's. A module that does not opt in (policy
    # false) makes no Any value, but dumps() of one an opt-in module gave it is the same call:
    # json's own function would check it against JSONValue, whose containers Any's are not
    q = JSONANY + "$" + name[name.find("$") + 1 :]
    if q not in self.funcs:
        return None
    if not policy:
        objs = [x for x in args if x.kind == "kw" and x.s == "obj"]
        if len(args) == 0 or args[0].kind == "starred" or args[0].kind == "dstar" or (args[0].kind == "kw" and len(objs) != 1):
            return None
        first = args[0] if args[0].kind != "kw" else objs[0].kids[0]
        # (a variable, an attribute, an item or a call's result: typed as json's parameter
        # takes it, so that what is no Any value compiles as before, by json's own function)
        if first.kind not in ["name", "attr", "index", "call"] or not holds_dyn(self.dry(first, self.funcs[name].ptypes[0])):
            return None
        self.add(Ins("init", "", JSONANY))
        return self.call_fn(self.funcs[q], [], args, want, resultsoft=resultsoft)
    if name == "json$loads" or name == "json$_raw_decode":
        if name == "json$loads" and not holds_dyn(want):
            # (a result that nothing types: a JSONValue, or, where a fallback made this module's
            # such results Any values, as if it were annotated Any: diagnostics.FORCEJSON)
            if want != "" or not json_forced(self.line):
                if want == "" and self.drying == 0:
                    json_typed(self.line)
                return None
            want = DYN
        self.add(Ins("init", "", JSONANY))  # (its module's code, as an import runs it: nothing imports it)
        return self.call_fn(self.funcs[q], [], args, want, resultsoft=resultsoft)
    objkw = [x for x in args if x.kind == "kw" and x.s == "obj"]
    if len(args) == 0 or args[0].kind == "starred" or args[0].kind == "dstar" or (args[0].kind == "kw" and len(objkw) != 1):
        return None
    a = args[0] if args[0].kind != "kw" else objkw[0].kids[0]
    if a.kind == "list" or a.kind == "dict" or a.kind == "tuple" or a.kind == "dictcomp" or (a.kind == "listcomp" and a.s != "gen"):
        self.add(Ins("init", "", JSONANY))
        return self.call_fn(self.funcs[q], [], args, want, resultsoft=resultsoft)
    if args[0].kind == "kw":
        # (dumps(obj=...): the function its value's type chooses, which dry() finds without
        # evaluating it before the arguments ahead of it, called with the arguments as they are)
        if not holds_dyn(self.dry(a)):
            return None
        self.add(Ins("init", "", JSONANY))
        return self.call_fn(self.funcs[q], [], args, want, resultsoft=resultsoft)
    v = self.expr(a, "")
    if not holds_dyn(v.t):
        return self.call_fn(self.funcs[name], [], [self.vnode(v)] + args[1:], want, resultsoft=resultsoft)
    self.add(Ins("init", "", JSONANY))
    return self.call_fn(self.funcs[q], [], [self.vnode(v)] + args[1:], want, resultsoft=resultsoft)


# ---- optional attempts declined where they were made: a function body in which one fails is
# compiled again with it declined, from the state its compile started from, instead of the
# whole program (#1804). What compiling the body added to the program's registries is taken
# back (tried_back): the state is that of a pass that declined the attempt from its start
def gen_tried(self) -> Tried:
    # what a function body about to be compiled starts from
    t = Tried(self.xtry, self.save())
    t.building = dict(self.building)
    t.making = len(self.making)
    t.specing = dict(self.specing)
    t.declined = dict(self.newx)
    t.sizes = [len(self.called), len(self.compiled), len(self.dynfns), len(self.dynkeys), len(self.dynlines), len(self.clokeys), len(self.utags),
               len(self.dyntypes), len(self.retseen), len(self.ocls), len(self.rtfns), len(self.rtdatas), len(self.strs), len(self.bstrs), len(self.bconsts),
               len(self.tconsts), len(self.tconstdata), len(self.lconsts), len(self.closures), len(self.dynclasses), len(self.brks), len(self.fns),
               len(self.strvals), len(self.consts), len(self.globs), len(self.gcroots), len(self.holes), len(self.holeops), len(self.holefns), len(self.openfns),
               len(self.instfns), len(self.undo_names), len(self.undo_holes), len(self.dynboxes), len(self.cvars), len(self.cvos), len(self.cshadowed), len(self.impg), len(self.compiled_fns), len(WRITES), len(LIBS), len(LINKDL),
               len(self.classes), len(self.specdone), len(self.nts), len(self.lazy), len(self.funcs), len(self.gidbox), len(self.ncand),
               len(self.plogk), len(self.vnodes), len(self.reflrecs), len(self.dispatchers), len(self.materialized), len(self.aliases),
               len(self.dynfuncs), len(self.dynfnt), len(self.genreads), len(self.ocmp), len(self.one), len(self.xobj), len(self.hcls),
               len(self.xcls), len(self.xctors), len(self.xvals), len(self.xmods), len(self.xsigs), len(self.xtypes),
               len(self.bsub), len(self.adapters), len(self.wide), len(self.dynrets), len(self.dynrline), len(self.dynseen), len(self.dynwlog),
               len(self.reclog_f), len(self.clslog_ci), len(self.pendlog_key), len(self.scalog_f), len(self.ftlog_ci),
               len(self.lklog_f), len(self.rflog_d), len(self.hintread), len(self.hintscan), len(self.joinspans),
               len(self.nonereads), len(self.attrvals), len(self.itabs), len(self.fklog_key), len(self.latelog_ci)]
    t.counts = [self.template_instances, self.template_retained, self.pdry, self.ncasts, self.template_bytes, self.ngenexp, 1 if self.fieldnames else 0,
                self.pseq, self.pcall, self.ncv]
    t.soft = self.soft
    t.mcall = self.mcall
    t.anyopt = self.anyopt
    t.convedge = self.convedge
    t.exctree = self.exctree
    t.declflag = self.declflag
    t.ntdflts = len(self.ntdflts)
    t.hintmark = self.hintn
    t.joins = dict(self.newhints)
    return t


def trim_dict_bool(d: dict[str, bool], n: int) -> None:
    for k in list(d)[n:]:
        del d[k]


def trim_dict_str(d: dict[str, str], n: int) -> None:
    for k in list(d)[n:]:
        del d[k]


def trim_dict_int(d: dict[str, int], n: int) -> None:
    for k in list(d)[n:]:
        del d[k]


def gen_tried_back(self, t: Tried) -> None:
    # the program's registries as body t's compile found them (gen_tried): what it called,
    # compiled, specialized, boxed, dispatched, declared or decided is made again where code
    # asks for it
    z = t.sizes
    calls = list(self.called)[z[0] :]
    trim_dict_bool(self.called, z[0])
    gone: dict[int, bool] = {}
    for k in calls:
        if k in self.lazyat:
            gone[self.lazyat[k]] = True
    if len(gone) > 0:
        kept = [i for i in self.wake if i not in gone]
        self.wake = []
        for i in kept:
            hpush(self.wake, i)
    trim_dict_bool(self.compiled, z[1])
    for k in list(self.dynfns)[z[2] :]:
        del self.dynfns[k]
    trim_dict_str(self.dynkeys, z[3])
    trim_dict_int(self.dynlines, z[4])
    trim_dict_int(self.clokeys, z[5])
    trim_dict_int(self.utags, z[6])
    trim_dict_str(self.dyntypes, z[7])
    trim_dict_bool(self.retseen, z[8])
    trim_dict_int(self.ocls, z[9])
    for k in list(self.rtfns)[z[10] :]:
        del self.rtfns[k]
    trim_dict_bool(self.rtdatas, z[11])
    trim_dict_str(self.strs, z[12])
    trim_dict_str(self.bstrs, z[13])
    for k in list(self.bconsts)[z[14] :]:
        del self.bconsts[k]
    trim_dict_str(self.tconsts, z[15])
    for k in list(self.tconstdata)[z[16] :]:
        del self.tconstdata[k]
    trim_dict_str(self.lconsts, z[17])
    while len(self.closures) > z[18]:
        self.closures.pop()
    while len(self.dynclasses) > z[19]:
        self.dynclasses.pop()
    while len(self.brks) > z[20]:
        self.brks.pop()
    while len(self.fns) > z[21]:
        self.fns.pop()
    while len(self.strvals) > z[22]:
        self.strvals.pop()
    while len(self.consts) > z[23]:
        self.consts.pop()
    while len(self.globs) > z[24]:
        self.globs.pop()
    while len(self.gcroots) > z[25]:
        self.gcroots.pop()
    while len(self.holes) > z[26]:
        self.holes.pop()
    while len(self.holeops) > z[27]:
        self.holeops.pop()
    while len(self.holefns) > z[28]:
        self.holefns.pop()
    while len(self.openfns) > z[29]:
        self.openfns.pop().build.reopened = False
    while len(self.instfns) > z[30]:
        f = self.instfns.pop()
        key = self.instkeys.pop()
        who = self.instwho.pop()
        size = self.instsize.pop()
        if key in f.insts:
            del f.insts[key]
        left = self.retainers[who] - size
        if left == 0 and who not in self.instwho:
            del self.retainers[who]  # (the instance that made its entry: one of size 0 may keep it at 0)
        else:
            self.retainers[who] = left
    while len(self.undo_names) > z[31]:
        name = self.undo_names.pop()
        old = self.undo_types.pop()
        kinds = self.undo_kinds.pop()
        if old == "":
            if name in self.gtypes:
                del self.gtypes[name]  # (a global it made: made again, as is its declaration, above)
            continue
        now = self.gtypes[name]
        self.gtypes[name] = old
        for v in self.globs:
            if v.v == "@g." + name and v.t == now:
                v.t = old
        if kinds != "\x00":
            self.gkk[name] = kinds
    while len(self.undo_holes) > z[32]:
        hole = self.undo_holes.pop()
        held = self.undo_holetypes.pop()
        op = self.undo_holeops.pop()
        optype = self.undo_optypes.pop()
        closed = self.undo_closed.pop()
        if hole < len(self.holes):
            self.holes[hole] = held
            owner = self.holefns[hole]
            if op is not None:
                op.t = optype
                if closed != "" and owner is not None and closed in owner.build.closed:
                    del owner.build.closed[closed]
    trim_dict_bool(self.dynboxes, z[33])
    trim_dict_bool(self.cvars, z[34])
    trim_dict_bool(self.cvos, z[35])
    trim_dict_bool(self.cshadowed, z[36])
    trim_dict_bool(self.impg, z[37])
    while len(self.compiled_fns) > z[38]:
        f = self.compiled_fns.pop()
        f.ret = self.compiled_ret.pop()
        f.noret = self.compiled_noret.pop()
        f.node = self.compiled_node.pop()
        f.scalar_args = self.compiled_scalar.pop()
        f.scalar_only = self.compiled_only.pop()
    undo_writes_to(z[39])
    while len(LIBS) > z[40]:
        LIBS.pop()
    while len(LINKDL) > z[41]:
        LINKDL.pop()
    trim_dict_str(self.gidbox, z[47])
    trim_dict_bool(self.ncand, z[48])
    while len(self.plogk) > z[49]:
        # (the attribute paths' stamps, path_stamp, and their counters, below: what a fact read
        # after is compared with)
        k = self.plogk.pop()
        self.pstamps[k] = self.plogv.pop()
        if self.pstamps[k] == 0:
            del self.pstamps[k]
    while len(self.vnodes) > z[50]:
        self.vnodes.pop()
    for k in [k for k in self.vowned if int(k) >= z[50]]:
        del self.vowned[k]  # (a val node's, by its number: one made again may take the number)
    for k in list(self.reflrecs)[z[51] :]:
        del self.reflrecs[k]  # (its constant is in consts, trimmed above: made again where code asks)
    for k in list(self.dispatchers)[z[52] :]:
        del self.dispatchers[k]  # (its function is in fns, trimmed above)
    while len(self.materialized) > z[53]:
        # (its body was written into its declaration, which undo_writes_to took back above)
        self.materialized.pop().pending = True
    for k in list(self.aliases)[z[54] :]:
        del self.aliases[k]  # (the names a module's code imported from typing: declared again where it runs)
    # (the boxed function types, whose DynType constants consts trimmed above, and the work it
    # handed to code compiled at the program's end: generators' sends, object and exception
    # helpers, exception classes made, used as values or typed, and constructor signatures)
    while len(self.dynfuncs) > z[55]:
        self.dynfuncs.pop()
    trim_dict_str(self.dynfnt, z[56])
    trim_dict_bool(self.genreads, z[57])
    trim_dict_bool(self.ocmp, z[58])
    trim_dict_bool(self.one, z[59])
    trim_dict_bool(self.xobj, z[60])
    trim_dict_bool(self.hcls, z[61])
    trim_dict_bool(self.xcls, z[62])
    trim_dict_bool(self.xctors, z[63])
    trim_dict_bool(self.xvals, z[64])
    trim_dict_bool(self.xmods, z[65])
    trim_dict_int(self.xsigs, z[66])
    trim_dict_bool(self.xtypes, z[67])
    trim_dict_str(self.bsub, z[68])  # (the builtin subclasses' bases it typed)
    trim_dict_str(self.adapters, z[69])  # (and ncv, below: its function is in fns, trimmed above)
    trim_dict_bool(self.wide, z[70])
    # (the dynamic storage it asked for, dyn_widen: asked for again where the compile again stores)
    trim_dict_str(self.dynrets, z[71])
    trim_dict_int(self.dynrline, z[72])
    trim_dict_bool(self.dynseen, z[73])
    while len(self.dynwlog) > z[74]:
        at = self.dynwlog.pop().split("\x00")
        del self.dynwide[at[0]][at[1]]
        if len(self.dynwide[at[0]]) == 0:
            del self.dynwide[at[0]]
    # (the function and class records that def and class statements write: set_param)
    while len(self.reclog_f) > z[75]:
        f = self.reclog_f.pop()
        field = self.reclog_field.pop()
        j = self.reclog_j.pop()
        old = self.reclog_old.pop()
        if field == "ptypes":
            f.ptypes[j] = old
        elif field == "dtypes":
            f.dtypes[j] = old
        else:
            f.dglob[j] = old
    while len(self.clslog_ci) > z[76]:
        ci = self.clslog_ci.pop()
        fl = self.clslog_key.pop()
        was = self.clslog_old.pop()
        if was != "\x00":
            ci.fglob[fl] = was
        elif fl in ci.fglob:
            del ci.fglob[fl]
    while len(self.scalog_f) > z[78]:
        f = self.scalog_f.pop()
        flags = self.scalog_old.pop()
        f.scalar_only = flags % 2 == 1
        f.scalar_args = flags >= 2
    while len(self.ftlog_ci) > z[79]:
        ci = self.ftlog_ci.pop()
        ci.ftypes[self.ftlog_key.pop()] = self.ftlog_old.pop()
    while len(self.lklog_f) > z[80]:
        self.lklog_f.pop().lastikey = self.lklog_old.pop()
    while len(self.latelog_ci) > z[89]:
        self.latelog_ci.pop().flate[self.latelog_key.pop()] = self.latelog_old.pop()
    while len(self.fklog_key) > z[88]:
        key = self.fklog_key.pop()
        was = self.fklog_old.pop()
        if was != "\x00":
            self.fkk[key] = was
        elif key in self.fkk:
            del self.fkk[key]
    while len(self.rflog_d) > z[81]:
        # (a record made before, whose table, in consts, was trimmed above)
        d = self.rflog_d.pop()
        d.refs[self.rflog_ref.pop()] = self.rflog_was.pop()
        d.items[self.rflog_item.pop()] = self.rflog_count.pop()
    while len(self.pendlog_key) > z[77]:
        key = self.pendlog_key.pop()
        was = self.pendlog_old.pop()
        if was != "":
            self.pending[key] = was == "1"
        elif key in self.pending:
            del self.pending[key]
    trim_dict_int(self.hintread, z[82])
    trim_dict_int(self.hintscan, z[83])
    while len(self.joinspans) > z[84]:
        self.joinspans.pop()
    trim_dict_str(self.nonereads, z[85])
    if z[86] == 0:
        self.attrvals = {}  # (made once, from every module's code: made again where read)
        self.attrown = {}
    for k in list(self.itabs)[z[87] :]:
        del self.itabs[k]  # (an interface's table for a type: its constant, in consts, was trimmed above)
    self.template_instances = t.counts[0]
    self.template_retained = t.counts[1]
    self.pdry = t.counts[2]
    self.ncasts = t.counts[3]
    self.template_bytes = t.counts[4]
    self.ngenexp = t.counts[5]  # (generator expressions' names: made again in the same order)
    self.fieldnames = t.counts[6] == 1  # (its table is a constant, which consts gives back)
    self.pseq = t.counts[7]
    self.pcall = t.counts[8]
    self.ncv = t.counts[9]
    self.soft = t.soft
    self.mcall = t.mcall
    self.hintn = t.hintmark
    self.anyopt = t.anyopt
    self.convedge = t.convedge
    # (a constant or global made once: strs, consts and globs, above, took it back)
    self.exctree = t.exctree
    self.declflag = t.declflag
    trim_dict_str(self.ntdflts, t.ntdflts)
    # (what dyn_memo remembered of nodes for the statement: their Node.memo writes were taken
    # back with the tree's, and a record made in the body would hold types of a pass that is gone)
    self.dmemo = []


def gen_refine_global(self, name: str, t: str) -> None:
    # module global name holds a t from here on (gtypes), which compiling a function again
    # gives back (tried_back): what it held before and its keys' kinds are logged
    if self.gtypes.get(name, "") != t:
        self.undo_names.append(name)
        self.undo_types.append(self.gtypes.get(name, ""))
        self.undo_kinds.append(self.gkk.get(name, "\x00"))
    self.gtypes[name] = t


def gen_undo_hole(self, k: int) -> None:
    # hole k is about to be decided (decide_hole): what it held, its op's type and whether the
    # op's result was read closed are logged, for tried_back
    self.undo_holes.append(k)
    self.undo_holetypes.append(self.holes[k])
    i = self.holeops[k]
    fn = self.holefns[k]
    self.undo_holeops.append(i)
    self.undo_optypes.append(i.t if i is not None else "")
    closed = ""
    if i is not None and fn is not None and len(i.r) > 0 and tmpname(i.r[0]) not in fn.build.closed:
        closed = tmpname(i.r[0])
    self.undo_closed.append(closed)


def gen_set_param(self, f: FnInfo, field: str, j: int, t: str) -> None:
    # parameter j of function f has t as its type ("ptypes"), its default value's type ("dtypes")
    # or its default value's global ("dglob") from here on, which compiling a function again
    # gives back (tried_back): what it held is logged. Records that declarations build fresh are
    # written directly (tools/test_compiler_state_decline.py lists where)
    old = f.ptypes[j] if field == "ptypes" else (f.dtypes[j] if field == "dtypes" else f.dglob[j])
    self.reclog_f.append(f)
    self.reclog_field.append(field)
    self.reclog_j.append(j)
    self.reclog_old.append(old)
    if field == "ptypes":
        f.ptypes[j] = t
    elif field == "dtypes":
        f.dtypes[j] = t
    else:
        f.dglob[j] = t


def gen_set_fglob(self, ci: ClassInfo, fl: str, g: str) -> None:
    # class ci's attribute fl is read from global g from here on (logged, as set_param)
    self.clslog_ci.append(ci)
    self.clslog_key.append(fl)
    self.clslog_old.append(ci.fglob[fl] if fl in ci.fglob else "\x00")
    ci.fglob[fl] = g


def gen_set_pending(self, key: str, on: bool) -> None:
    # default value's global key is declared and not yet stored (on), or no longer (logged, as set_param)
    self.pendlog_key.append(key)
    self.pendlog_old.append(("1" if self.pending[key] else "0") if key in self.pending else "")
    if on:
        self.pending[key] = True
    elif key in self.pending:
        del self.pending[key]


def gen_set_lastikey(self, f: FnInfo, key: str) -> None:
    # template f's last call compiled to its instance key (logged, as set_param)
    self.lklog_f.append(f)
    self.lklog_old.append(f.lastikey)
    f.lastikey = key


def gen_set_refl(self, d: Data, ref: int, name: str, item: int, count: Val) -> None:
    # reflection record d holds table name in refs[ref] and its length in items[item] from here
    # on (logged, as set_param: the record may be older than the table)
    self.rflog_d.append(d)
    self.rflog_ref.append(ref)
    self.rflog_was.append(d.refs[ref])
    self.rflog_item.append(item)
    self.rflog_count.append(d.items[item])
    d.refs[ref] = name
    d.items[item] = count


def gen_set_ftype(self, ci: ClassInfo, name: str, t: str) -> None:
    # field name of class ci, typed by the first store to it (refine_field), holds a t from here
    # on (logged, as set_param)
    self.ftlog_ci.append(ci)
    self.ftlog_key.append(name)
    self.ftlog_old.append(ci.ftypes[name])
    ci.ftypes[name] = t


def gen_redeclined(self, t: Tried, retry: Rejoin) -> bool:
    # whether function body t, in which retry ended the one optional attempt it made that failed
    # (gen_err recorded it in newx; not t.previous, the attempt the function is compiled in), is
    # compiled again with that attempt declined (declined_at)
    new = [k for k in self.newx if k not in t.declined]
    if len(new) != 1 or new[0] == t.previous:
        return False
    return self.declined_at(t, new[0], retry)


REPLAYS = 8  # the function bodies a pass compiles again with the joins they found (joins_again)


def gen_joins_again(self, f: FnInfo, t: Tried, retry: Rejoin | None) -> list[str]:
    # the joins that compiling f from t found (newhints), where its compile made the first read
    # of each (Gen.hint, hint_first): then the program's next pass, which compiles with them,
    # compiles as this one did up to that read, inside f, so f is compiled again from t with them
    # instead (#1804). The state goes back to t and they join hints, as declined_at does for a
    # failed attempt; the keys installed are given back, which f's new compile must read again
    # (join_reads). [] where f is not compiled again: no join, one first read before f's compile
    # (in another function, or while declaring), a join that t's joins held already, a pass that
    # widens none or ends for another reason, a class or function that nothing takes back, a
    # module's code (as declined_at refuses it), or the pass's budget of these spent (the
    # program's next pass then compiles with them, as before)
    found = [k for k in self.newhints if k not in t.joins]
    if len(found) == 0 or len(self.replaying) > 0 or any(k not in self.newhints or self.newhints[k] != t.joins[k] for k in t.joins):
        return []
    if f.name == "<module>" or self.drying > 0 or self.last_pass() or self.newlate or self.joinreplays >= REPLAYS:
        return []
    if retry is not None and (isinstance(retry, NeedHierarchy) or isinstance(retry, ClassBoxes)):
        return []
    if len([k for k in self.newx if k not in t.declined]) > 0:
        return []  # (an attempt this compile declined, or that failed: declined_at's, or the program's)
    for k in found:
        first = self.hint_first(k)
        if first < t.hintmark:
            return []
    # Every pending join, not only this body's, must be a local's, a return's or a local first
    # assigned None of a function compiled in this span (whose join prefix it scanned: function_body):
    # joins are not independent (a location is typed by its first store), and one of another
    # location, found before or after, would see these installed earlier than the program's next
    # pass would install them. A parameter's, a callable's or a container's items are not
    # replayed: widening them changes which specializations calls make (#1804)
    own = [p for p in self.hintscan if self.hintscan[p] >= t.hintmark and p.endswith("|") and len(p) < LOGKEY and not p.startswith("none:")]
    for k in self.newhints:
        local = k[len("none:"):] if k.startswith("none:") else k
        if k not in t.joins and (local.startswith("global:") or local.startswith("container-items:global:")):
            continue  # (a module variable whose first read, its declaration, this span made)
        if not any(local.startswith(p) for p in own):
            return []
    z = t.sizes
    if len(self.classes) != z[42] or len(self.specdone) != z[43] or len(self.nts) != z[44] or len(self.lazy) != z[45] or len(self.funcs) != z[46]:
        return []
    joined: dict[str, str] = {}
    for k in found:
        joined[k] = self.newhints[k]
    self.restore(t.fr)
    for k in [k for k in self.building if k not in t.building]:
        del self.building[k]
    while len(self.making) > t.making:
        self.making.pop()
    for k in [k for k in self.specing if k not in t.specing]:
        del self.specing[k]
    gen_tried_back(self, t)
    self.newhints = dict(t.joins)
    for k in found:
        self.hints[k] = joined[k]
        # (and pending, until the body compiled again reads it: an error there is then the
        # program's Rejoin, as before, and not a diagnostic, gen_err; not in newhints, which
        # code reads as joins this pass found, and the program's next pass would not)
        self.replaying.append(k)
    self.joinreplays += 1
    self.xtry = t.previous
    return found


def gen_join_reads(self, keys: list[str]) -> None:
    # after a body compiled again with joins keys (joins_again): each must have been read again,
    # or the pass did not compile as the next one would, and the program is compiled again
    for k in keys:
        if self.hint_first(k) < 0:
            raise Rejoin()


def gen_joins_settled(self, keys: list[str]) -> None:
    # joins keys, which a body compiled again with (joins_again), are no longer pending
    self.replaying = [k for k in self.replaying if k not in keys]


def gen_declined_at(self, t: Tried, attempt: str, retry: Rejoin) -> bool:
    # whether optional attempt, which retry ended in what t started (a function body, or the
    # attempt itself), is declined there: the program's state goes back to t, and the attempt
    # joins xnot (Gen.declined_here), as a pass that declined it from its start would have it.
    # Not while drying, in a pass that may widen no join, or where the pass ends for another
    # reason (an identity crossing, a hierarchy, class boxes)
    self.fact_read("xnot")
    if self.is_declined(attempt) or self.drying > 0 or self.last_pass() or self.newlate:
        return False
    if isinstance(retry, NeedHierarchy) or isinstance(retry, ClassBoxes):
        return False
    z = t.sizes
    if len(self.classes) != z[42] or len(self.specdone) != z[43] or len(self.nts) != z[44] or len(self.lazy) != z[45] or len(self.funcs) != z[46]:
        return False  # (it made a class, or a function, that nothing here takes back: the program again)
    self.restore(t.fr)
    for k in [k for k in self.building if k not in t.building]:
        del self.building[k]
    while len(self.making) > t.making:
        self.making.pop()
    for k in [k for k in self.specing if k not in t.specing]:
        del self.specing[k]
    gen_tried_back(self, t)
    t.attempt = attempt
    self.xnot[t.attempt] = True
    self.declined_here += 1
    self.xtry = t.previous
    return True


def gen_wanted_at(self, t: Tried, retry: Rejoin) -> bool:
    # whether the function body t started, whose error retry asked for the narrowings of its
    # isinstance() tests of class tuples (gen_err: newwant), is compiled again with them: the
    # program's state goes back to t and they join xwant (Gen.wanted_here), as a pass that wanted
    # them from its start would have them. Only where this body's compile made the first read of
    # each (narrows notes in ncand, in order, each one it read and did not make), so that such a
    # pass compiles as this one did up to t, and not where declined_at would refuse
    self.fact_read("xwant")
    new = [k for k in self.newwant if not self.is_wanted(k)]
    if len(new) == 0 or self.drying > 0 or self.last_pass() or self.newlate:
        return False
    if isinstance(retry, NeedHierarchy) or isinstance(retry, ClassBoxes):
        return False
    if len(self.newhints) > 0 or len(self.replaying) > 0 or len([k for k in self.newx if k not in t.declined]) > 0:
        return False  # (a join, a replay or a decline pending: the program again, as gen_err asks)
    z = t.sizes
    if len(self.classes) != z[42] or len(self.specdone) != z[43] or len(self.nts) != z[44] or len(self.lazy) != z[45] or len(self.funcs) != z[46]:
        return False  # (it made a class, or a function, that nothing here takes back: the program again)
    read = list(self.ncand)
    for k in new:
        if k not in self.ncand or read.index(k) < z[48]:
            return False  # (read before the body: the program's next pass narrows there too)
    self.restore(t.fr)
    for k in [k for k in self.building if k not in t.building]:
        del self.building[k]
    while len(self.making) > t.making:
        self.making.pop()
    for k in [k for k in self.specing if k not in t.specing]:
        del self.specing[k]
    gen_tried_back(self, t)
    for k in new:
        self.xwant[k] = True
    self.wanted_here += 1
    self.xtry = t.previous
    return True
