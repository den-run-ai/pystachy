"""Class objects as values component of the self-hosting Pystachy compiler.

An ordinary class of the program is a value where a module uses one (#7): k = B, f(B), [A, B],
{"b": B}, self.kind = kind, type(x) kept in a variable. Its
type is type[C], the class object of C or of a class deriving from C, and the value is a pointer
to that class's reflection record (reflection.py's refl_record: name, qualified name, module),
the constant that type(x).__name__ and type(x) is C already read and compare. A record is the
one class object of its class, so identity compares and hashes class objects (runtime.c's
descriptor Y, which writes their repr too: <class 'module.Qualname'>); it is no collected object
and needs no root. type(x) of an x that is None is NoneType's record, which a type[C] value may
therefore be as well.

A call of a class object makes an object of the class it is. The source fixes the classes a
type[C] value may be, C and those deriving from it, so the call compares the record with each
class's and runs that class's constructor, as the call that names the class does (class_new).
Exception classes keep the class objects exceptions.py gives them (exctype), and an enum class
its EnumType object.

A module that opts in to dynamic Any made a class box of each class it used as a value, an Any
value (reflection.py's refl_class_value: the record, with type's DynType), before class objects
were typed. It reads its classes as typed class objects too, and a class object that an Any
location takes is that box (class_value_box), which a type[C] location takes back
(class_value_unbox). A program that such a module compiled before must compile as it did, with
all it could do with a box: where a program that names no type[C] does not compile with typed
class objects, or stores an Any value where a class object's type was inferred, the driver
compiles it again with the classes read as boxes in the opted-in modules that name no type[C]
themselves (ClassBoxes, class_value_static).
"""
from __future__ import annotations
from src.pystachy_compiler.diagnostics import LINES, ClassBoxes, dynamic_program, where
from src.pystachy_compiler.ir import Data, Ins, Val
from src.pystachy_compiler.names import ENUMCLASSES, MULTIRUN, short
from src.pystachy_compiler.reflection import RF_BUILTIN
from src.pystachy_compiler.specs import COMPLEXC, ITERS, OBJECTC, RANGEC
from src.pystachy_compiler.syntax import Node, mk
from src.pystachy_compiler.utils import clsof, is_callable, is_clsval, is_fn, is_gen, is_opt, is_union, pure_arg, typestr, umembers, unopt

NONETYPE_ARGS = "NoneType takes no arguments"


def builtin_backed(c: str) -> bool:
    # is c one of lib's classes whose objects are a builtin class's: object()'s, range's,
    # complex's and the builtin containers' iterators'. reflection.py's refl_type_name gives
    # them the builtin class's names, and refl_record its record where a module opts in to
    # dynamic Any: keep this list as theirs. (Not lib's bytearray, which reflection names so too:
    # left out, its class object stays a typed class value in a module that opts in to dynamic Any
    # too, which a call makes objects of (class_new), where a builtin record there is an Any value,
    # whose call raises NotImplementedError, as any class's held as an Any value does)
    return c == OBJECTC or c == RANGEC or c == COMPLEXC or c.startswith(ITERS + "$")


def gen_class_value_named(self, c: str) -> bool:
    # does type[c] name a class object of this module: c is an ordinary class of the program (an
    # exception class's class object is an exctype, an enum class's its EnumType object)
    return c in self.classes and self.classes[c].exc == "" and self.classes[c].node.line not in ENUMCLASSES


def gen_class_value_problem(self, c: str) -> str:
    # why class c of the program has no class object as a value, or ""
    if not self.class_value_named(c):
        return f"class '{short(c)}' cannot be used as a value"
    ci = self.classes[c]
    if ci.bad != "":
        return ci.bad
    if c in self.tparams:
        return f"generic class '{short(c)}' cannot be used as a value: its objects are its specializations'"
    if c in self.tmpl or ci.origin != "":
        return f"class '{short(c)}' cannot be used as a value: it is a class template (its __init__ has a parameter without an annotation), whose objects are its specializations'; annotate the parameters"
    if self.refl_type_name(c, "__name__") == "":
        return f"class '{short(c)}' cannot be used as a value"
    for a in ["__module__", "__qualname__"]:
        # (the record holds the names CPython gives the class, not ones its body assigns)
        if not dynamic_program() and a in ci.fdefault and self.default_home(ci, a) is ci:
            return f"class '{short(c)}' cannot be used as a value: its body assigns {a}"
    return self.refl_class_problem(c)


def gen_class_value(self, c: str) -> Val:
    # class c of the program as a value: its class object, the reflection record of the class
    if enum_meta(self, c):
        return Val(self.refl_record(c), "type[object]")  # (lib's EnumType named: enum_meta_value)
    problem = self.class_value_problem(c)
    if problem != "":
        self.err(problem)
    m = self.classes[c].mod
    if m != self.curfn.mod and m in self.comp and self.curfn.mod in self.comp and self.comp[m] == self.comp[self.curfn.mod]:
        # (CPython's read of M.C in a circular import depends on how far each module's code has
        # run: a submodule is its package's attribute only once its code has ended, and an alias
        # is bound where its statement runs, which "ready" does not check, #804)
        self.err(f"class '{c}' cannot be used as a value here: its module and this one import each other (a circular import), where the read depends on how far each module's code has run")
    return Val(self.refl_record(c), "type[" + c + "]")


def gen_class_value_builtin_record(self, name: str) -> str:
    # the reflection record of builtin class name (int, str, list, object, ...), its class
    # object: the record that type(x) of its values gives. object(), ranges, complex numbers
    # and the iterators are objects of lib's classes (builtin_backed), whose records stand for
    # the builtin classes' in a program without dynamic Any (with it, refl_record shares the
    # builtin's)
    if not dynamic_program():
        for c in self.classes:
            if builtin_backed(c) and short(c) == name:
                return self.refl_record(c)
    return self.refl_record("%class:" + name)


def gen_class_value_builtin(self, v: Val) -> Val:
    # the class object of the builtin class that v denotes, a builtin class's name read as a
    # value (int, str, list: a builtin function's type, which a call of it compiles by): any
    # class's class object (type[object]), as an ordinary class's is
    return Val(self.class_value_builtin_record(self.refl_builtin_class(v.t)[7:]), "type[object]")


def gen_class_value_static(self, c: str, mod: str, line: int) -> bool:
    # is class c's class object a typed value (type[c]) where code at source line line of module
    # mod ("": not known), which opts in to dynamic Any, reads it: where it is one in other
    # modules. Else the module keeps the class box it has always made of the class there
    # (reflection.py's refl_class_value), an Any value: as do all its reads once the program
    # does not compile with typed ones (ClassBoxes: the driver's clsany), so that the modules
    # compiled before class objects were typed are compiled as they were. A module that names
    # type[C] itself was not compiled then: its reads stay typed, and its errors are theirs
    self.fact_read("clsany")
    if line // LINES in self.clsany or not self.class_value_named(c) or self.class_value_problem(c) != "":
        return False
    if builtin_backed(c):
        # (lib's classes of object()'s objects, of ranges, of complex numbers and of iterators:
        # in a program with such a module their class values are the builtin classes', object,
        # range and complex, whose records they share: reflection.py's refl_record)
        return False
    m = self.classes[c].mod
    if mod != "" and m != mod and m in self.comp and mod in self.comp and self.comp[m] == self.comp[mod]:
        return False
    if not self.class_value_annotated(line // LINES):
        self.clsused[line // LINES] = True
    return True


def gen_class_value_annotated(self, file: int) -> bool:
    # does the module of source file file name type[C] of an ordinary class C (in an annotation:
    # nothing else subscripts type): it was not compiled before class objects were typed
    if self.clsann < 0:
        self.clsann = 0
        for body in self.clsbodies:
            if len(body.kids) > 0 and type_subscript(self, body.kids):
                self.clsannfiles[body.kids[0].line // LINES] = True
    return file in self.clsannfiles


def type_subscript(self, ns: list[Node]) -> bool:
    for n in ns:
        if n.kind == "index" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s == "type" and n.kids[1].kind == "name" and self.class_value_named(n.kids[1].s):
            return True
        if type_subscript(self, n.kids):
            return True
    return False


def gen_class_value_box(self, v: Val) -> Val:
    # class object v (or None) as an Any value: a class box of its record, the constant that a
    # module that opts in to dynamic Any has always made of a class it names where the record
    # is known (refl_class_value)
    if len(MULTIRUN) > 0:
        self.multirun_keep(v.t, "dyn")
    if v.v == "null":
        return Val(self.rtdata("pys_dyn_none_box"), "dyn")
    if v.v.startswith("@pys.refl."):
        name = "@dbc." + v.v[1:]
        if name not in self.dynboxes:
            self.dynboxes[name] = True
            box = Data("dynbox", name)
            box.refs = [self.rtdata("pys_dyntype_type"), v.v]
            self.consts.append(box)
        return Val(name, "dyn")
    if not is_opt(v.t):
        return Val(self.rt("pys_dyn_ref", "ptr", [f"ptr {self.rtdata('pys_dyntype_type')}", f"ptr {v.v}"]), "dyn")
    some = self.label()
    end = self.label()
    ph = Ins("phi", "dyn", "")
    self.incoming(ph, self.rtdata("pys_dyn_none_box"), self.cur)
    self.cbr(self.ptr_cmp("==", v, Val("null", "None")).v, end, some)
    self.place(some)
    made = self.rt("pys_dyn_ref", "ptr", [f"ptr {self.rtdata('pys_dyntype_type')}", f"ptr {v.v}"])
    self.incoming(ph, made, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), "dyn")


def boxed_class_record(self, box: Val, t: str = "%ptr") -> str:
    # A metatype box holds its record pointer in Dyn.v, the second i64 slot,
    # including on wasm32 where Dyn.t occupies only four bytes.
    return self.mload(t, self.maddr("int", box.v, "1"))


def gen_class_value_isa(self, v: Val, t: str) -> str:
    # i1: is Any value v the class box of a class that a value of type t (type[C]) may be
    end = self.label()
    box = self.label()
    ph = Ins("phi", "bool", "")
    self.incoming(ph, "false", self.cur)
    self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(v), "dyntype"), Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, box, end)
    self.place(box)
    rec = Val(boxed_class_record(self, v), "%ptr")
    r = "false"
    if clsof(t) == "object":
        # (any class's: a builtin class's record too, which its flags tell)
        flags = Val(self.mload("int", self.maddr("classrec", rec.v, "3")), "int")
        r = self.num_cmp("!=", Val(self.scalar("and", [flags, Val(str(RF_BUILTIN), "int")]), "int"), Val("0", "int")).v
    kinds = self.class_value_kinds(clsof(t)) + ["None"]
    if clsof(t) == "object" and "enum$EnumType" in self.classes and "enum$EnumType" not in kinds:
        kinds.append("enum$EnumType")  # (the class of every enum class, which type() of one gives: enum_meta_value)
    for k in kinds:
        # (NoneType's too, which type(x) of an x that is None gives a typed location)
        if k == "None" or k == "enum$EnumType" or self.class_value_problem(k) == "":
            x = self.scalar_cmp("eq", rec, Val(self.refl_record(k), "%ptr"))
            r = x if r == "false" else self.scalar("or", [Val(r, "bool"), Val(x, "bool")])
    self.incoming(ph, r, self.cur)
    self.br(end)
    self.place(end)
    return self.phi(ph)


def gen_class_value_unbox(self, v: Val, t: str) -> Val:
    # Any value v as a class object of type t (type[C]): its record where v is the class box of
    # C or of a class deriving from it, else TypeError (as a typed location takes an Any value)
    if len(self.clsused) > 0:
        raise ClassBoxes()  # (the type may be inferred of a class a module read: that module's class box)
    self.guard(self.scalar("xor", [Val(self.class_value_isa(v, t), "bool"), Val("true", "bool")]), f"TypeError: expected {typestr(t)}")
    return Val(boxed_class_record(self, v, t), t)


def gen_class_value_kinds(self, c: str) -> list[str]:
    # the classes whose class object a type[c] value may be: c and the classes deriving from it
    # that have objects (in the order of their class statements)
    if c == "object":
        # (type[object]: every class whose class object is a value)
        return [k.name for k in self.classes.values() if not k.excluded and self.class_value_problem(k.name) == ""]
    return [k.name for k in self.classes.values() if k.exc == "" and not k.excluded and k.bad == "" and k.origin == "" and k.name not in self.tmpl and self.derives(k.name, c)]


def gen_class_value_templates(self, top: str) -> list[str]:
    # the class templates (and generic classes) whose class object a type[top] value may hold
    # though no class value names them: an Any value's, type() of an object of one of their
    # specializations, whose record is the template's (refl_record). Only type[object] holds them
    if top != "object":
        return []
    return [k.name for k in self.classes.values() if k.exc == "" and not k.excluded and k.origin == "" and k.name in self.tmpl and k.node.line not in ENUMCLASSES]


def gen_class_value_bases(self, c: str, top: str) -> list[str]:
    # c and the classes it derives from that are top or derive from it: the classes that
    # isinstance() of an object of c, and issubclass() of c's class object, are true of
    return [k.name for k in self.classes.values() if k.exc == "" and self.derives(c, k.name) and (top == "object" or self.derives(k.name, top))]


def gen_class_value_holds(self, t: str) -> bool:
    # is t the type of a class object (which may be None)
    return is_clsval(unopt(t))


def gen_class_value_typed(self, v: Val, known: bool) -> bool:
    # is type(v) a typed class object (class_value_of) in a module that opts in to dynamic Any: v
    # is an object of an ordinary class, each class that it may be one with a class object
    if not self.class_value_named(unopt(v.t)):
        return False
    for leaf in self.refl_type_of(v, "__name__", known):
        if leaf.c != "None" and not self.class_value_static(leaf.c, self.curfn.mod, self.line):
            return False
    return True


def gen_class_value_of(self, v: Val, known: bool) -> Val:
    # type(v) (v.__class__) of an object v of an ordinary class as a value: the class object of
    # its class, by its class tag where classes derive from v's; NoneType's where v is None
    t = unopt(v.t)
    for leaf in self.refl_type_of(v, "__name__", known):
        if leaf.c != "None":
            problem = self.class_value_problem(leaf.c)
            if problem != "":
                self.err(problem)
    # (an object of one of several classes without a common base, a union's: any class's)
    return self.refl_class_of(v, known, "type[" + (t if t in self.classes else "object") + "]")


def gen_class_value_type(self, v: Val, known: bool) -> Val:
    # type(v) as a value, of a v that is no object of an ordinary class: the class object of its
    # builtin class (int's of an int, list's of a list), any class's (type[object]); by its tag
    # where v is a union's value, NoneType's where v is None, and type's of a class object
    t = unopt(v.t)
    if is_callable(t) or is_fn(t) and self.refl_builtin_class(t) == "":
        self.err(f"type(x) of {typestr(t)} as a value is not supported: a function's class is not a value here")
    if self.refl_builtin_class(t) != "" or is_clsval(t) or t == "exctype":
        k = Val(self.class_value_builtin_record("type"), "type[object]")
        if not self.refl_may_none(v) or known:
            return k
        return Val(self.select(self.ptr_cmp("==", v, Val("null", "None")).v, Val(self.refl_record("None"), "type[object]"), k), "type[object]")
    for leaf in self.refl_type_of(v, "__name__", known):
        if leaf.c in self.classes and self.class_value_problem(leaf.c) != "":
            self.err(self.class_value_problem(leaf.c))
    return self.refl_class_of(v, known, "type[object]")


def gen_class_value_objects(self, t: str) -> bool:
    # is t the type of objects whose type(x) is a typed class object: an ordinary class, or a
    # union of ordinary classes (which may hold None)
    u = unopt(t)
    if is_union(u):
        return all(self.class_value_named(unopt(m)) for m in umembers(u))
    return self.class_value_named(u)


def gen_class_value_name(self, v: Val, what: str) -> Val:
    # c.__name__, c.__qualname__ and c.__module__ of class object c: its record's first words
    v = self.unwrap(v, f"AttributeError: 'NoneType' object has no attribute '{what}'")
    word = 0 if what == "__name__" else 1 if what == "__qualname__" else 2
    a = self.maddr('%ptr', v.v, str(word)) if word > 0 else v.v
    return Val(self.mload('str', a), "str")


def gen_class_value_asks(self, op: str, a: Val, b: Val) -> bool:
    # is a == b or a != b, one of them a class object, decided by the other's class: an object
    # whose class, or a class deriving from it, defines __eq__ or __ne__, which CPython calls
    # with the class object (cmp2's comparison of objects compiles that call)
    o = b if is_clsval(unopt(a.t)) else a
    if (op != "==" and op != "!=") or o.t not in self.classes:
        return False
    for c in self.classes.values():
        if self.derives(c.name, o.t) and ("__eq__" in c.methods or "__ne__" in c.methods):
            return True
    return False


def gen_class_value_cmp(self, op: str, a: Val, b: Val) -> Val:
    # ==, !=, is and is not with a class object: by identity (each class has one). A class
    # object is no value of another type, so it equals one only where both are None (an object
    # whose class defines __eq__ or __ne__ is asked instead: class_value_asks)
    k = a if is_clsval(unopt(a.t)) else b
    o = b if is_clsval(unopt(a.t)) else a
    same = op == "==" or op == "is"
    if is_clsval(unopt(o.t)) or o.t == "None":
        return self.ptr_cmp("==" if same else "!=", a, b)
    if o.t == "dyn" or is_union(unopt(o.t)):
        self.err(f"comparing a class with {typestr(o.t)} is not supported")
    if is_opt(k.t) and (is_opt(o.t) or o.t in self.classes):
        # (both may be None, and None is None)
        both = Val(self.scalar('and', [self.ptr_cmp("==", k, Val("null", "None")), self.ptr_cmp("==", o, Val("null", "None"))]), "bool")
        return both if same else Val(self.scalar('xor', [both, Val("true", "bool")]), "bool")
    return Val("false" if same else "true", "bool")


def gen_class_value_is(self, k: Val, c: str) -> Val:
    # whether class object k is class c's
    return self.ptr_cmp("==", k, Val(self.refl_record(c), k.t))


def gen_class_value_chain(self, c: str, top: str) -> list[str]:
    # the records of the classes that a value of exact type c is an instance of, among those a
    # class object of type[top] may be: an ordinary class's own and its bases'. Any class's
    # class object (type[object]) may be a builtin class's as well: that of a value that is no
    # object of the program (int's of an int, bool's and int's of a bool, NoneType's of None),
    # tuple's of a named tuple, the builtin container's of a class deriving from one (list's of
    # C(list[int])), int's of an IntEnum or IntFlag member, str's of a StrEnum member, and
    # object's of every value
    recs: list[str] = []
    if self.class_value_named(c):
        recs = [self.refl_record(b) for b in self.class_value_bases(c, top)]
        if top == "object" and c in self.nts:
            recs.append(self.class_value_builtin_record("tuple"))
        if top == "object" and self.bkind(c) != "":
            recs.append(self.class_value_builtin_record(self.bkind(c)))  # (C(list[int]): a list's too)
    elif top == "object" and c in self.classes and self.classes[c].node.line in ENUMCLASSES:
        # (an enum class's class object is its EnumType object, which isinstance()'s second
        # argument, held as an Any value, reads as the class's own record (class_value_held,
        # #1940), as type() gives it while its members are made: no typed class object holds it.
        # CPython's IntEnum and IntFlag members are ints, a StrEnum's strs)
        recs = [self.refl_record(c)] if dynamic_program() else []
        for kind in ["enum$IntEnum", "enum$IntFlag", "enum$StrEnum"]:
            name = "str" if kind == "enum$StrEnum" else "int"
            if kind in self.classes and self.derives(c, kind) and self.class_value_builtin_record(name) not in recs:
                recs.append(self.class_value_builtin_record(name))
    elif c == "None":
        recs = [self.refl_record("None")]
    elif top == "object" and c not in self.classes:
        recs = [self.class_value_builtin_record(self.refl_type_name(c, "__name__"))]
        if c == "bool":
            recs.append(self.class_value_builtin_record("int"))
    if top == "object" and enum_meta(self, c):
        recs.append(self.class_value_builtin_record("type"))  # (CPython's EnumType derives from type)
    if top == "object" and self.class_value_builtin_record("object") not in recs:
        recs.append(self.class_value_builtin_record("object"))
    return recs


def enum_meta(self, c: str) -> bool:
    # is c lib's EnumType or _FlagType, or a specialization of one: the class of an enum class
    # as a value (its EnumType object, a flag class's _FlagType object), which type() of the
    # enum class gives and which CPython's EnumType, deriving from type, is a class of
    return c in self.classes and (self.classes[c].origin if self.classes[c].origin != "" else c) in ["enum$EnumType", "enum$_FlagType"]


def enum_meta_value(self, v: Val, known: bool) -> Val:
    # type(v) of an enum class v as a value, its EnumType object (a flag class's _FlagType object),
    # or lib's EnumType named: the class object of CPython's one EnumType, whose record they all
    # share (refl_record), as a value that may be any class's (type[object]), which holds a class
    # template's (class_value_templates) and which no call takes; NoneType's where v is None
    k = Val(self.refl_record(unopt(v.t)), "type[object]")
    if not self.refl_may_none(v) or known:
        return k
    return Val(self.select(self.ptr_cmp("==", v, Val("null", "None")).v, Val(self.refl_record("None"), "type[object]"), k), "type[object]")


def gen_class_value_sub(self, c: str, k: Val) -> Val:
    # whether class c is the class of class object k or derives from it: k is the class object
    # of c or of one of the classes c derives from (among those k's type lets it be)
    out = Val("false", "bool")
    for rec in self.class_value_chain(c, clsof(k.t)):
        hit = self.ptr_cmp("==", k, Val(rec, k.t))
        out = hit if out.v == "false" else Val(self.scalar('or', [out, hit]), "bool")
    return out


def gen_class_value_isinst(self, v: Val, k: Val, known: bool) -> Val:
    # isinstance(v, k) of an object v of an ordinary class and class object k: whether v's class
    # is k's or derives from it, by v's class tag; None is an instance of NoneType's alone
    k = self.unwrap(k, "TypeError: isinstance() arg 2 must be a type, a tuple of types, or a union")
    leaves = self.refl_split(v, known)
    end = self.label()
    ph = Ins("phi", "bool", "")
    for leaf in leaves:
        self.place(leaf.label)
        if clsof(k.t) == "object" and leaf.c != "None" and leaf.c not in self.classes and self.refl_type_name(leaf.c, "__name__") == "":
            self.err(f"isinstance() of {typestr(leaf.c)} and a class object is not supported")
        if is_gen(leaf.c) and clsof(k.t) == "object" and len(self.gen_standins()) > 0:
            # (a stand-in's generator is an object of the type CPython gives it, and object's:
            # refl_class_of)
            own = self.ptr_cmp("==", k, self.refl_class_of(leaf.v, True, k.t))
            r = Val(self.scalar("or", [own, self.ptr_cmp("==", k, Val(self.class_value_builtin_record("object"), k.t))]), "bool")
        else:
            r = self.class_value_sub(leaf.c, k)
        self.incoming(ph, r.v, self.cur)
        self.br(end)
    self.place(end)
    return Val(self.phi(ph), "bool")


def class_tuple_isinst(self, v: Val, t: Node, known: bool) -> Val:
    # isinstance(v, (k, C, ...)) with a local class object k. Build every entry
    # before testing any, but check an optional class for None only if reached.
    kinds = [self.expr(item, "") for item in t.kids]
    end = self.label()
    found = Ins("phi", "bool", "")
    for k in kinds:
        if self.refl_builtin_class(k.t) != "":
            k = self.class_value_builtin(k)
        if not self.class_value_holds(k.t):
            self.err("isinstance() is only supported with the builtin types and classes as its second argument")
        hit = self.class_value_isinst(v, k, known)
        rest = self.label()
        self.incoming(found, "true", self.cur)
        self.cbr(hit.v, end, rest)
        self.place(rest)
    self.incoming(found, "false", self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(found), "bool")


def gen_class_value_union_typeof(self, t: Node) -> bool:
    # is t type(x) (or x.__class__) of an object x of a union of ordinary classes
    x: Node | None = None
    if t.kind == "call" or (t.kind == "attr" and t.s == "__class__"):
        x = self.refl_typeof(t)
    if x is None:
        return False
    xt = self.dry(x)
    return is_union(unopt(xt)) and self.class_value_objects(xt)


def gen_class_value_held(self, v: Val) -> Val:
    # Any value v as isinstance()'s second argument: the class object it holds (type[object]),
    # else None, which raises CPython's TypeError where the test unwraps it. A tuple of classes
    # held as an Any value is not supported: it raises NotImplementedError rather than the
    # TypeError CPython would not raise
    tup = self.label()
    other = self.label()
    self.cbr(self.dyn_test(v, ["vtuple[dyn]"]), tup, other)
    self.place(tup)
    self.raise_("NotImplementedError", self.sconst("isinstance() of a tuple held as an Any value is not supported: pass the tuple of classes itself"))
    self.place(other)
    return held_class_object(self, v)


def held_class_object(self, v: Val) -> Val:
    # the class object (type[object]) that Any value v, isinstance()'s or issubclass()'s second
    # argument, holds, else None (dyn_class_object). An enum class held as an Any value is its
    # EnumType object (#1927): the class's own class box, whose record its members' classes are
    # tested against and which no other class derives from (#1940), in a program with one
    if any(self.enum_viewed(c) for c in self.classes):
        v = self.dyn_call(self.dyn_dispatcher("enumbox", ["dyn"], "dyn", ""), [v])
    return self.dyn_class_object(v)


def gen_dyn_class_object(self, v: Val) -> Val:
    # the class object (type[object], its record) that Any value v holds, else None: a value that
    # is no class, which issubclass() raises CPython's TypeError for where it checks it
    # (the record is read only from a class box: another kind's payload is no record)
    end = self.label()
    box = self.label()
    ph = Ins("phi", "type[object]", "")
    self.incoming(ph, "null", self.cur)
    self.cbr(self.ptr_cmp("==", Val(self.dyn_typeof(v), "dyntype"), Val(self.rtdata("pys_dyntype_type"), "dyntype")).v, box, end)
    self.place(box)
    self.incoming(ph, boxed_class_record(self, v, "type[object]"), self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), "opt[type[object]]")


def gen_dyn_class_issub(self, klass: Val, t: Node) -> Val:
    # issubclass(klass, t) of Any value klass: the class object it holds (class_value_issub), or
    # an enum class, its EnumType object (a _FlagType's), whose class derives from the classes
    # and builtin classes CPython's does (#1927). t is evaluated once, before klass is checked,
    # and a tuple's items are tested in order up to the first that klass derives from
    items: list[Node] = []
    for x in t.kids if t.kind == "tuple" else [t]:
        named = x.kind == "name" and x.s not in self.ltype and (x.s in self.classes or (x.s == "object" and not self.bound("object")))
        if t.kind == "tuple" and (x.kind == "tuple" or x.kind == "starred"):
            self.err("issubclass() with a tuple inside its tuple of classes is not supported: list the classes in one tuple")
        if named:
            self.isinst_reads(x)
        items.append(x if named else self.vnode(self.expr(x, "")))
    held = mk("tuple", "", t.line, items) if t.kind == "tuple" else items[0]
    end = self.label()
    enum = self.label()
    other = self.label()
    found = Ins("phi", "bool", "")
    self.cbr(self.dyn_call(self.dyn_dispatcher("enumclass", ["dyn"], "bool", ""), [klass]).v, enum, other)
    self.place(other)
    self.incoming(found, self.class_value_issub(self.dyn_class_object(klass), held).v, self.cur)
    self.br(end)
    self.place(enum)
    for x in items:
        if x.kind == "name":
            target = "builtins.object" if x.s not in self.classes else x.s
            one = self.dyn_call(self.dyn_dispatcher("enumsub." + target, ["dyn"], "bool", ""), [klass])
        else:
            o = self.expr(x, "")
            if o.t.startswith("fn[b:"):
                one = self.dyn_call(self.dyn_dispatcher("enumsub.builtins." + o.t[5:-1], ["dyn"], "bool", ""), [klass])
            elif self.enum_view_class(o.t) != "":
                one = self.dyn_call(self.dyn_dispatcher("enumsub." + self.enum_view_class(o.t), ["dyn"], "bool", ""), [klass])
            elif o.t == "dyn" or is_clsval(unopt(o.t)) or o.t == "None":
                one = self.dyn_call(self.dyn_dispatcher("enumsubv", ["dyn", "dyn"], "bool", ""), [klass, o])
            else:
                self.raise_("TypeError", self.sconst("issubclass() arg 2 must be a class, a tuple of classes, or a union"))
                break
        rest = self.label()
        self.incoming(found, "true", self.cur)
        self.cbr(one.v, end, rest)
        self.place(rest)
    else:
        self.incoming(found, "false", self.cur)
        self.br(end)
    self.place(end)
    return Val(self.phi(found), "bool")


ISSUB_ARG1 = "TypeError: issubclass() arg 1 must be a class"
ISSUB_ARG2 = "TypeError: issubclass() arg 2 must be a class, a tuple of classes, or a union"


def issub_nullable(self, n: Node, v: Val) -> bool:
    # may v, issubclass()'s argument n, be None though its type does not say so: an enum class's
    # EnumType object, which a variable or a field may hold None in place of (an enum class named
    # is never None)
    if v.t == "" or self.enum_view_class(v.t) == "" or v.v in self.nn:
        return False
    return not (n.kind == "name" and n.s in self.classes and n.s not in self.ltype)


def issub_nonnull(self, n: Node, v: Val, msg: str) -> None:
    # where v, issubclass()'s argument n, may be None (issub_nullable), None raises msg
    # (ISSUB_ARG1 or ISSUB_ARG2) here, where CPython's test reaches it
    if issub_nullable(self, n, v):
        self.guard(self.ptr_cmp("==", v, Val("null", "None")).v, msg)


def gen_class_value_issub(self, k: Val, t: Node) -> Val:
    # issubclass(k, t) of class object k: t names an ordinary class, or is a class object, or a
    # tuple of them, one of which k derives from (every item is read before k is checked)
    if self.refl_builtin_class(k.t) != "":
        k = self.class_value_builtin(k)  # (a builtin class named: its class object)
    if t.kind == "tuple":
        items: list[Node] = []
        for x in t.kids:
            xnamed = x.kind == "name" and x.s not in self.ltype and (x.s in self.classes or (x.s == "object" and not self.bound("object")))
            if x.kind == "tuple" or x.kind == "starred":
                self.err("issubclass() with a tuple inside its tuple of classes is not supported: list the classes in one tuple")
            if xnamed:
                self.isinst_reads(x)
            items.append(x if xnamed else self.vnode(self.expr(x, "")))
        k = self.unwrap(k, "TypeError: issubclass() arg 1 must be a class")
        self.nn[k.v] = True
        # (CPython tests the items in order and stops at the first that k derives from: a later
        # item that is no class, a variable that is None, raises only where it is reached)
        end = self.label()
        found = Ins("phi", "bool", "")
        for x in items:
            one = self.class_value_issub(k, x)
            if one.v == "false":
                continue
            self.incoming(found, "true", self.cur)
            if one.v == "true":
                self.br(end)
                self.place(end)
                return Val(self.phi(found), "bool")
            rest = self.label()
            self.cbr(one.v, end, rest)
            self.place(rest)
        self.incoming(found, "false", self.cur)
        self.br(end)
        self.place(end)
        return Val(self.phi(found), "bool")
    named = t.kind == "name" and t.s in self.classes and t.s not in self.ltype
    anyclass = t.kind == "name" and t.s == "object" and not self.bound("object")
    # CPython evaluates both arguments before it checks either: the second is read, or
    # evaluated, before a first that is None raises
    o = Val("", "")
    if named:
        self.isinst_reads(t)
    elif not anyclass:
        o = self.expr(t, "")
        if o.t == "dyn":
            o = held_class_object(self, o)  # (the class object an Any value holds, else None: TypeError)
        if o.t.startswith("fn[b:") and o.t[5:-1] not in "int float bool str bytes bytearray list dict set frozenset tuple object type range complex memoryview slice".split():
            # (a builtin function, such as len, is no class: CPython's TypeError)
            self.err("issubclass() arg 2 must be a class, a tuple of classes, or a union")
    k = self.unwrap(k, "TypeError: issubclass() arg 1 must be a class")
    base = clsof(k.t)
    kinds = self.class_value_kinds(base)
    if named:
        # (a class named: the classes k may be that derive from it)
        if not self.class_value_named(t.s):
            return Val("false", "bool")  # (no ordinary class derives from an exception or enum class)
        if self.derives(base, t.s):
            return self.ptr_cmp("!=", k, Val(self.refl_record("None"), k.t))  # (every class k may be, but NoneType)
        out = Val("false", "bool")
        for c in kinds + self.class_value_templates(base):
            # (a class deriving from a template's specialization derives from the template:
            # tmpl_derives, as isinstance() of its objects says)
            if self.derives(c, t.s) or self.tmpl_derives(c, t.s):
                isk = self.class_value_is(k, c)
                out = isk if out.v == "false" else Val(self.scalar('or', [out, isk]), "bool")
        return out
    if anyclass:
        return Val("true", "bool")  # (every class derives from object, NoneType too)
    if o.t == "fn[b:object]":
        return Val("true", "bool")  # (object, read through a variable: every class derives from it, as where it is named)
    if o.t.startswith("fn[b:") and base == "object":
        # (a builtin class named: k may be its class object, bool's for int, a named tuple's
        # for tuple)
        name = o.t[5:-1]
        subs = [self.class_value_builtin_record(name)] + ([self.class_value_builtin_record("bool")] if name == "int" else [])
        subs += [self.refl_record(c) for c in kinds if name == "tuple" and c in self.nts]
        subs += [self.refl_record(c) for c in kinds + self.class_value_templates(base) if name == "type" and enum_meta(self, c)]
        subs += [self.refl_record(c) for c in kinds if self.bkind(c) == name]  # (C(list[int]) for list: builtin_bases.py)
        out = Val("false", "bool")
        for rec in subs:
            isk = self.ptr_cmp("==", k, Val(rec, k.t))
            out = isk if out.v == "false" else Val(self.scalar('or', [out, isk]), "bool")
        return out
    if o.t.startswith("fn[b:") and any(self.bkind(c) == o.t[5:-1] for c in kinds):
        # (a builtin container that a class k may be derives from, as C(list[int]) derives from
        # list: builtin_bases.py)
        out = Val("false", "bool")
        for c in kinds:
            if self.bkind(c) == o.t[5:-1]:
                isk = self.class_value_is(k, c)
                out = isk if out.v == "false" else Val(self.scalar('or', [out, isk]), "bool")
        return out
    if o.t == "exctype" or o.t.startswith("fn[b:") or self.enum_view_class(o.t) != "":
        # (an exception class, a builtin type such as int, or an enum class with members, its
        # EnumType object, which no class object k holds: no class k may be derives from one)
        issub_nonnull(self, t, o, ISSUB_ARG2)
        return Val("false", "bool")
    if not is_clsval(unopt(o.t)):
        self.err(f"issubclass() of a class takes a class or a class object as its second argument, not {typestr(o.t)}")
    o = self.unwrap(o, "TypeError: issubclass() arg 2 must be a class, a tuple of classes, or a union")
    end = self.label()
    ph = Ins("phi", "bool", "")
    for c in kinds + self.class_value_templates(base):
        hit = self.label()
        miss = self.label()
        self.cbr(self.class_value_is(k, c).v, hit, miss)
        self.place(hit)
        self.incoming(ph, self.class_value_sub(c, o).v, self.cur)
        self.br(end)
        self.place(miss)
    # (NoneType's class object, which derives from no class of the program; a builtin class's
    # too where k is any class's: it derives from itself and from object, and bool from int)
    same = self.ptr_cmp("==", k, o)
    if base == "object" and clsof(unopt(o.t)) == "object":
        same = Val(self.scalar('or', [same, self.ptr_cmp("==", o, Val(self.class_value_builtin_record("object"), o.t))]), "bool")
        isbool = self.ptr_cmp("==", k, Val(self.class_value_builtin_record("bool"), k.t))
        isint = self.ptr_cmp("==", o, Val(self.class_value_builtin_record("int"), o.t))
        same = Val(self.scalar('or', [same, Val(self.scalar('and', [isbool, isint]), "bool")]), "bool")
    self.incoming(ph, same.v, self.cur)
    self.br(end)
    self.place(end)
    return Val(self.phi(ph), "bool")


def gen_class_value_dynamic(self, t: Node) -> bool:
    # is t, isinstance's or issubclass's second argument, an expression that gives a class
    # object of an ordinary class, as types tell without compiling t: a variable, a field of an
    # object a variable holds, type(x) of an object x, a conditional expression whose values
    # hold or name such classes, or another expression that is no type, as dry() types it
    # (kinds[0], pick(), a.b.c). Not a class named (the static test decides those), a tuple or
    # a union
    if t.kind == "name":
        if t.s not in self.ltype and (t.s in self.classes or t.s not in self.gtypes):
            return False
        # (or an Any value, in a module that opts in to dynamic Any: the class it may hold, see
        # class_value_held; any other value raises CPython's TypeError there)
        st = unopt(self.static_type(t))
        return is_clsval(st) or (st == "dyn" and self.dyn_policy(self.line))
    if t.kind == "ifexp":
        for k in t.kids[1:]:
            named = k.kind == "name" and k.s not in self.ltype and self.class_value_named(k.s)
            if not named and not self.class_value_dynamic(k):
                return False
        return True
    x: Node | None = None
    if t.kind == "call" or (t.kind == "attr" and t.s == "__class__"):
        x = self.refl_typeof(t)
    if x is not None:
        xt = self.dry(x)
        if is_union(unopt(xt)) and self.class_value_objects(xt):
            # (an object of a union of ordinary classes: type(x) is the class object of one of
            # them, or its class value in a module that opts in to dynamic Any, which
            # isinstance() takes as that class object)
            return True
        cs = self.refl_concrete(xt) if self.enum_typed(xt) and self.dyn_policy(self.line) else []
        if (len(cs) == 1 and self.enum_viewed(cs[0])) or (len(cs) > 0 and self.dyn_boxable(xt) == ""):
            # (type(x) of an enum class's member, where a module opts in to dynamic Any: the
            # class's EnumType object as an Any value (refl_type_value), which class_value_held
            # reads as the class's record (#1940))
            return True
        if not self.class_value_named(unopt(xt)):
            # (type(x) of another value: its builtin class's class object, class_value_type;
            # type(None) names NoneType, which the static test decides)
            return xt != "None" and xt != "dyn" and xt != "exc" and unopt(xt) != "exctype" and unopt(xt) not in self.classes
        # (where a module opts in to dynamic Any, type(x) may be a class box: class_value_typed,
        # whose class class_value_held reads)
        return not self.dyn_policy(self.line) or is_clsval(unopt(self.dry(t))) or self.dry(t) == "dyn"
    if t.kind == "attr" and t.kids[0].kind == "name" and self.dotted(t) == "":
        o = unopt(self.static_type(t.kids[0]))
        return o in self.classes and t.s not in self.classes[o].methods and is_clsval(unopt(self.classes[o].ftypes.get(t.s, "")))
    if (t.kind == "call" or t.kind == "index" or (t.kind == "attr" and t.s != "__class__")) and self.dotted(t) == "" and not self.puretype(t, False):
        # (an Any value too, kinds[0] of a list[Any], where a module opts in to dynamic Any)
        dt = unopt(self.dry(t))
        return is_clsval(dt) or (dt == "dyn" and self.dyn_policy(self.line))
    return False


def gen_class_value_call(self, c: Val, args: list[Node]) -> Val:
    # c(args) of class object c: an object of the class it is. CPython evaluates c, then the
    # arguments, then calls: a c that is None raises its TypeError then, and each class c may be
    # runs its own constructor with the values. NoneType's class object, which type(x) gives of
    # an x that is None, makes None of no arguments, as CPython's does
    base = clsof(unopt(c.t))
    if base == "object":
        self.err("calling a class object that may be any class's (type[object]) is not supported: hold it as type[C] of a class C whose constructors take the arguments")
    nodes: list[Node] = []
    for a in args:
        if a.kind == "starred" or a.kind == "dstar":
            self.err("a call of a class held as a value is not supported with * or ** arguments: pass them one by one")
        x = a.kids[0] if a.kind == "kw" else a
        y = x if pure_arg(x) else self.vnode(self.expr(x, ""))
        nodes.append(mk("kw", a.s, a.line, [y]) if a.kind == "kw" else y)
    c = self.unwrap(c, "TypeError: 'NoneType' object is not callable")
    kinds = self.class_value_kinds(base)
    for k in kinds:
        if c.v == self.refl_record(k):
            return Val(self.class_new(k, nodes, "").v, base)  # (the class a constant names)
    end = self.label()
    ph = Ins("phi", base, "")
    made = 0
    for k in kinds:
        hit = self.label()
        miss = self.label()
        self.cbr(self.class_value_is(c, k).v, hit, miss)
        self.place(hit)
        # (an error in a class's constructor call names the class object it is one of)
        self.making.append(f"making an object of {short(k)}, a class that the {typestr(c.t)} called at {where(self.line)} may be")
        o = self.class_new(k, nodes, "")
        self.making.pop()
        if not self.term:
            self.incoming(ph, o.v, self.cur)
            made += 1
            self.br(end)
        self.place(miss)
    self.guard(self.ptr_cmp("!=", c, Val(self.refl_record("None"), c.t)).v, "TypeError: cannot create an object of this class through its class object")
    if len(nodes) > 0:
        self.raise_("TypeError", self.sconst(NONETYPE_ARGS))
    else:
        self.incoming(ph, "null", self.cur)
        made += 1
        self.br(end)
    if made == 0:
        return Val("null", base)
    self.place(end)
    return Val(self.phi(ph), base)


def template_constructor(self, n: Node, args: list[Node], want: str, resultsoft: bool) -> Val | None:
    # An immediate x.__class__(...) or type(x)(...) call need not store the generic
    # class as a value. type(x) ignores an ordinary attribute named __class__.
    # Dispatch on x's exact class, then specialize that class's constructor normally.
    # In particular an inherited collections.copy() must make the subclass, not its base.
    operand = self.refl_typeof(n)
    if operand is None:
        return None
    t = unopt(self.dry(operand))
    if t not in self.classes or self.classes[t].origin == "":
        return None
    if n.kind == "attr" and any("__class__" in self.classes[c].ftypes or "__class__" in self.classes[c].methods for c in self.refl_concrete(t)):
        return None
    v = self.expr(operand, "")
    nodes: list[Node] = []
    for a in args:
        x = a.kids[0] if a.kind == "kw" else a
        y = x if pure_arg(x) else self.vnode(self.expr(x, ""))
        nodes.append(mk("kw", a.s, a.line, [y]) if a.kind == "kw" else y)
    leaves = self.refl_split(v)
    end = self.label()
    vals: list[Val] = []
    blocks: list[str] = []
    for leaf in leaves:
        self.place(leaf.label)
        out = Val("null", "None")
        if leaf.c == "None":
            if len(nodes) > 0:
                self.raise_("TypeError", self.sconst(NONETYPE_ARGS))
        else:
            c = self.classes[leaf.c].origin
            out = self.class_new(c if c != "" else leaf.c, nodes, want, resultsoft)
        if not self.term:
            vals.append(out)
            blocks.append(self.cur)
            self.br(end)
    return self.refl_phi(vals, blocks, end, "construction through a template's class")


# the names NoneType's class object has itself (dir(type(None))): a class attribute of such a
# name is not read through a class object, which may be NoneType's (but __doc__, a str)
NONETYPE_NAMES = "__bool__ __class__ __delattr__ __dir__ __doc__ __eq__ __format__ __ge__ __getattribute__ __getstate__ __gt__ __hash__ __init__ __init_subclass__ __le__ __lt__ __ne__ __new__ __reduce__ __reduce_ex__ __repr__ __setattr__ __sizeof__ __str__ __subclasshook__"


# the names that the builtin classes' class objects have (dir() of each class of
# reflection.py's CLASS_BUILTINS and of NoneType, CPython 3.13: object's and type's among them).
# Any class's class object may be a builtin class's, which gives its own value for such a name
BUILTIN_CLASS_NAMES = (
    "__abs__ __abstractmethods__ __add__ __alloc__ __and__ __annotations__ __base__ __bases__ __basicsize__ __bool__ __buffer__ __bytes__ __call__ "
    "__ceil__ __class__ __class_getitem__ __complex__ __contains__ __delattr__ __delete__ __delitem__ __dict__ __dictoffset__ __dir__ __divmod__ __doc__ "
    "__enter__ __eq__ __exit__ __flags__ __float__ __floor__ __floordiv__ __format__ __func__ __ge__ __get__ __getattribute__ __getformat__ __getitem__ "
    "__getnewargs__ __getstate__ __gt__ __hash__ __iadd__ __iand__ __imul__ __index__ __init__ __init_subclass__ __instancecheck__ __int__ __invert__ "
    "__ior__ __isabstractmethod__ __isub__ __itemsize__ __iter__ __ixor__ __le__ __len__ __length_hint__ __lshift__ __lt__ __mod__ __module__ __mro__ "
    "__mul__ __name__ __ne__ __neg__ __new__ __next__ __or__ __pos__ __pow__ __prepare__ __qualname__ __radd__ __rand__ __rdivmod__ __reduce__ "
    "__reduce_ex__ __release_buffer__ __repr__ __reversed__ __rfloordiv__ __rlshift__ __rmod__ __rmul__ __ror__ __round__ __rpow__ __rrshift__ __rshift__ "
    "__rsub__ __rtruediv__ __rxor__ __self__ __self_class__ __set__ __set_name__ __setattr__ __setitem__ __setstate__ __sizeof__ __str__ __sub__ "
    "__subclasscheck__ __subclasses__ __subclasshook__ __text_signature__ __thisclass__ __truediv__ __trunc__ __type_params__ __weakrefoffset__ "
    "__wrapped__ __xor__ _from_flags add append as_integer_ratio bit_count bit_length c_contiguous capitalize casefold cast center clear conjugate "
    "contiguous copy count decode deleter denominator difference difference_update discard encode endswith expandtabs extend f_contiguous fdel fget find "
    "format format_map from_bytes fromhex fromkeys fset get getter hex imag index indices insert intersection intersection_update is_integer isalnum "
    "isalpha isascii isdecimal isdigit isdisjoint isidentifier islower isnumeric isprintable isspace issubset issuperset istitle isupper items itemsize "
    "join keys ljust lower lstrip maketrans mro nbytes ndim numerator obj partition pop popitem readonly real release remove removeprefix removesuffix "
    "replace reverse rfind rindex rjust rpartition rsplit rstrip setdefault setter shape sort split splitlines start startswith step stop strides strip "
    "suboffsets swapcase symmetric_difference symmetric_difference_update title to_bytes tobytes tolist toreadonly translate union update upper values "
    "zfill "
)


def gen_class_value_having(self, name: str, method: bool) -> list[str]:
    # the classes that any class's class object (type[object]) may be whose class object has
    # name: a class attribute (a name the class body binds), or with method a class method or
    # a static method. A class in which the name is something else, an instance method or a
    # property, is an error: what its class object gives for the name is not supported
    out: list[str] = []
    for c in self.class_value_kinds("object"):
        ci = self.classes[c]
        if name in ci.methods:
            if not method or (ci.methods[name].deco != "classmethod" and ci.methods[name].deco != "staticmethod"):
                self.err(f"{name} through a class object that may be any class's (type[object]) is not supported: in class {short(c)} it is {'a method' if not method else 'no class method or static method'}; hold a type[C] of a base class")
            out.append(c)
        elif not method and c not in self.nts and name in ci.fdefault and name in ci.ftypes:
            out.append(c)
        elif method and name in ci.fdefault:
            self.err(f"{name}() through a class object that may be any class's (type[object]) is not supported: in class {short(c)} it is a class attribute; hold a type[C] of a base class")
    if len(out) > 0 and name in BUILTIN_CLASS_NAMES.split():
        # (int.from_bytes, str.join, type.mro: what a builtin class's class object gives is not
        # compiled, and it is no missing attribute)
        self.err(f"{name} through a class object that may be any class's (type[object]) is not supported: a builtin class, which the value may be, has its own {name}; hold a type[C] of a base class")
    return out


def gen_class_value_lacks(self, k: Val, name: str) -> None:
    # CPython's AttributeError of class object k, whose class has no attribute name
    self.raise_("AttributeError", self.concat([Val(self.sconst("type object '"), "str"), self.class_value_name(k, "__name__"), Val(self.sconst(f"' has no attribute '{name}'"), "str")]).v)


def gen_class_value_attr(self, k: Val, name: str) -> Val:
    # k.name of class object k, a class attribute (a name the class body binds): that of the
    # class k is, which is C's unless a class deriving from C binds the name anew. NoneType's
    # class object (type(x) of an x that is None) has none: CPython's AttributeError
    base = clsof(unopt(k.t))
    k = self.unwrap(k, f"AttributeError: 'NoneType' object has no attribute '{name}'")
    if base == "object":
        # (any class's: the classes that bind the name, whose values share one type; another
        # class's class object, a builtin class's too, raises CPython's AttributeError)
        kinds = self.class_value_having(name, False)
        t = self.classes[kinds[0]].ftypes[name]
        for c in kinds[1:]:
            j = self.join(t, self.classes[c].ftypes[name])
            if j == "":
                self.err(f"{name} is {typestr(t)} in class {short(kinds[0])} and {typestr(self.classes[c].ftypes[name])} in class {short(c)}: a class attribute read through a class object that may be any class's (type[object]) has one type")
            t = j
    else:
        t = self.classes[base].ftypes[name]
        kinds = self.class_value_kinds(base)
    for c in kinds:
        if k.v == self.refl_record(c):
            return self.coerce(self.class_attr(mk("name", c, self.line, []), name), t)  # (the class a constant names)
    if name in NONETYPE_NAMES.split() and not (name == "__doc__" and t == "str" and base != "object"):
        self.err(f"reading {name} through a class object ({typestr(k.t)}) is not supported: the value may be NoneType's class object, which has its own {name}")
    end = self.label()
    ph = Ins("phi", t, "")
    vals: list[Val] = []
    edges: list[str] = []
    for c in kinds:
        hit = self.label()
        miss = self.label()
        self.cbr(self.class_value_is(k, c).v, hit, miss)
        self.place(hit)
        v = self.coerce(self.class_attr(mk("name", c, self.line, []), name), t)
        self.incoming(ph, v.v, self.cur)
        vals.append(v)
        edges.append(self.cur)
        self.br(end)
        self.place(miss)
    if base == "object":
        self.class_value_lacks(k, name)
    elif name == "__doc__":
        # (NoneType's own, which CPython reads of the class object of None)
        v = Val(self.sconst("The type of the None singleton."), "str")
        self.incoming(ph, v.v, self.cur)
        vals.append(v)
        edges.append(self.cur)
        self.br(end)
    else:
        self.raise_("AttributeError", self.sconst(f"type object 'NoneType' has no attribute '{name}'"))
        if len(kinds) == 0:
            return Val("undef", t)
    self.place(end)
    # (a number keeps the identity of the class attribute it is, as a read through the class does)
    return self.numeric_phi(Val(self.phi(ph), t), vals, edges)


def gen_class_value_method(self, k: Val, name: str, args: list[Node], want: str, resultsoft: bool) -> Val:
    # k.name(args) of class object k, a method of its class: the call that names the class k is
    # (C.name(args): a static method, or a class method, whose cls is that class). CPython reads
    # k.name first, which None and NoneType's class object do not have, then evaluates the
    # arguments, then calls; the result has the type that the calls through each class k may
    # be share
    base = clsof(unopt(k.t))
    for a in args:
        if a.kind == "starred" or a.kind == "dstar":
            self.err("a method call through a class held as a value is not supported with * or ** arguments: pass them one by one")
    k = self.unwrap(k, f"AttributeError: 'NoneType' object has no attribute '{name}'")
    # (any class's: the classes with such a method; another class's class object has none)
    kinds = self.class_value_having(name, True) if base == "object" else self.class_value_kinds(base)
    if base == "object" and k.v not in [self.refl_record(c) for c in kinds]:
        # (CPython reads k.name before it evaluates the arguments: of a class object that the
        # source names too, type(1)'s, which is no class with the method)
        has = Val("false", "bool")
        for c in kinds:
            isc = self.class_value_is(k, c)
            has = isc if has.v == "false" else Val(self.scalar('or', [has, isc]), "bool")
        l1 = self.label()
        l2 = self.label()
        self.cbr(has.v, l2, l1)
        self.place(l1)
        self.class_value_lacks(k, name)
        self.place(l2)
    elif not k.v.startswith("@"):
        self.guard(self.ptr_cmp("==", k, Val(self.refl_record("None"), k.t)).v, f"AttributeError: type object 'NoneType' has no attribute '{name}'")
    nodes: list[Node] = []
    for a in args:
        x = a.kids[0] if a.kind == "kw" else a
        y = x if pure_arg(x) else self.vnode(self.expr(x, ""))
        nodes.append(mk("kw", a.s, a.line, [y]) if a.kind == "kw" else y)
    for c in kinds:
        if k.v == self.refl_record(c):
            return self.class_call(mk("name", c, self.line, []), name, nodes, want, resultsoft)  # (the class a constant names)
    t = ""
    for c in kinds:
        self.making.append(f"calling {short(c)}.{name}(), of a class that the {typestr(k.t)} at {where(self.line)} may be")
        rt = self.dry(mk("call", "", self.line, [mk("attr", name, self.line, [mk("name", c, self.line, [])])] + nodes), want)
        self.making.pop()
        j = rt if t == "" or t == rt else self.join(t, rt)
        if j == "" and base == "object":
            self.err(f"{name}() returns {typestr(t)} in one class and {typestr(rt)} in class {short(c)}: a call through a class object that may be any class's (type[object]) has one type")
        if j == "":
            self.err(f"{short(base)}.{name}() returns {typestr(t)}, and {short(c)}.{name}() of a class deriving from it {typestr(rt)}: a call through a class object has one type")
        t = j
    valued = t != "" and t != "None"
    end = self.label()
    ph = Ins("phi", t if valued else "int", "")
    vals: list[Val] = []
    edges: list[str] = []
    for c in kinds:
        hit = self.label()
        miss = self.label()
        self.cbr(self.class_value_is(k, c).v, hit, miss)
        self.place(hit)
        self.making.append(f"calling {short(c)}.{name}(), of a class that the {typestr(k.t)} at {where(self.line)} may be")
        r = self.class_call(mk("name", c, self.line, []), name, nodes, want, resultsoft)
        self.making.pop()
        if not self.term:
            if valued:
                r = self.coerce(r, t)
                self.incoming(ph, r.v, self.cur)
                vals.append(r)
                edges.append(self.cur)
            self.br(end)
        self.place(miss)
    self.raise_("AttributeError", self.sconst(f"type object 'NoneType' has no attribute '{name}'"))
    self.place(end)
    # (a number that a call returns keeps its identity, as the call through the class does)
    return self.numeric_phi(Val(self.phi(ph), t), vals, edges) if valued else Val("null", "None")
