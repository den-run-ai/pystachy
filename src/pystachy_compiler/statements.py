"""Statements component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.builtin_bases import BDEL, BITEM, BITER, BREV, BSTORE, bborrow, bfamily, boverrides, bparameter_type, bset, bstorage_join
from src.pystachy_compiler.bigints import narrows
from src.pystachy_compiler.utils import identity_abi, identity_default, is_union, safepoint, umembers
from src.pystachy_compiler.analysis import appends_to, body_leaves, builtin_has, local_names, literal_truth, none_display, reads_before, short_modulus, walrus_names
from src.pystachy_compiler.diagnostics import NONEUSES, STRICT, Rejoin, shown, stub_key
from src.pystachy_compiler.frames import Exit, IterArg, SeqStart, StopCatch
from src.pystachy_compiler.interfaces import iface_lenhint_entry, iface_member_entry, iface_read
from src.pystachy_compiler.ir import Blk, Ins, Loop, Val, tmpname
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.names import ENUMCLASSES, LOCALWHY, local_class, owner, short
from src.pystachy_compiler.specs import (
    STR_HEADER_SIZE,
    ARITH_OPS,
    ABCS,
    BIG,
    BIGOPT,
    BYTEARRAYC,
    EMPTYFS,
    ABCSMORE,
    ABCSOTHER,
    DUNDER,
    FUTURE,
    FXBIT,
    GLUE,
    MODULES,
    NONE_ITEM,
    HELD,
    NONEVAR,
    OPTTYPES,
    ORDOP,
    PYBUILTINS,
    COMPLEXC,
    RANGEC,
    RTPTR,
    SPECIAL,
    TYPESMOD,
    IOMOD,
    TYPING,
    UNSUPPORTED,
    is_excname,
)
from src.pystachy_compiler.patterns import unsupported_match, unsupported_reason
from src.pystachy_compiler.syntax import Node, has_kind, mk, names_in, starred_target
from src.pystachy_compiler.unions import ANNTYPES, ann_returns, ann_site, ann_takes, match_subject
from src.pystachy_compiler.variables import inferred_builtin_alias, inferred_container_assignment, inferred_container_default_type, inferred_container_item, inferred_container_signature, items_join_extend, items_join_wanted, slice_iterator, slice_takes_iterator
from src.pystachy_compiler.utils import (
    clsof,
    is_clsval,
    bool_for_int,
    elem,
    empty_result_type,
    folds,
    gelem,
    is_callable,
    is_const,
    is_dict,
    is_aset,
    is_fset,
    is_gen,
    is_kw,
    is_list,
    is_opt,
    is_set,
    is_sopt,
    is_tuple,
    is_vtuple,
    none_key,
    lib_source,
    meet,
    meet_copies,
    numeric_identity,
    same_kind,
    selem,
    targs,
    tname,
    typestr,
    unopt,
)


def other_reference(n: Node, copies: dict[str, Node]) -> bool:
    # Skip only the exact assignments we checked. Any other reference, even
    # another assignment or a read in a nested scope, needs normal capture.
    if n.kind == "assign" and n.kids[0].s in copies and copies[n.kids[0].s] is n:
        return False
    if n.kind == "name" and n.s in copies:
        return True
    for kid in n.kids:
        if other_reference(kid, copies):
            return True
    return False


def discarded_method_reads(self, body: list[Node], first: Node) -> int:
    # Count a single lookup and consecutive, unobserved copies of its result
    # in this block. No control flow or other expression can intervene.
    if self.modlevel or self.curfn.node.kind != "def":
        return 0
    read = first.kids[-1]
    t = unopt(self.static_type(read.kids[0]))
    if t not in self.ifaces or read.s not in self.classes[t].methods or self.classes[t].methods[read.s].prop:
        return 0
    copies: dict[str, Node] = {}
    count = 0
    for st in body:
        if count == 0:
            if st is not first:
                continue
        elif st.kind != "assign" or st.kids[-1].kind != "name" or st.kids[-1].s not in copies:
            break
        if (st.s != "" and st.s != "local-retype") or st.kids[-1].chk or st.kids[-1].mchk != "":
            return 0
        for target in st.kids[:-1]:
            name = target.s
            if target.kind != "name" or name in copies or not self.unbound_local(name) or name in self.cells or name in self.nlw or name in self.compvars or name in self.nonevars:
                return 0
            copies[name] = st
        count += 1
    return 0 if other_reference(self.curfn.node.kids[2], copies) else count


def gen_stmts(self, body: list[Node]) -> None:
    skip = 0
    for s in body:
        if skip > 0:
            skip -= 1
            continue
        if self.term and self.curfn.inst:
            # after a return, raise, break or continue: in a template's function, where a
            # static test leaves code for other argument types behind one, it is not compiled
            return
        if s.kind == "assign" and s.kids[-1].kind == "attr" and len(self.ifaces) > 0:
            count = discarded_method_reads(self, body, s)
            if count > 0:
                self.stmt(mk("expr", "", s.line, [s.kids[-1]]))
                skip = count - 1
                continue
        self.stmt(s)

def gen_callable_guard(self, st: Node, f: FnInfo) -> str:
    # if not callable(p): ..., ending in raise or return, with no else, a statement of f's body
    # for its parameter p, which the body never assigns: p, which code after it knows is not
    # None (callable(None) is false); else ""
    if st.kind != "if" or len(st.kids[2].kids) > 0 or len(st.kids[1].kids) == 0 or st.kids[1].kids[-1].kind not in ["raise", "return"]:
        return ""
    t = st.kids[0]
    if t.kind != "unary" or t.s != "not" or t.kids[0].kind != "call" or len(t.kids[0].kids) != 2:
        return ""
    c = t.kids[0]
    if c.kids[0].kind != "name" or c.kids[0].s != "callable" or c.kids[1].kind != "name" or c.kids[1].s not in f.params:
        return ""
    body = f.node.kids[2].kids if f.node.kind == "def" else []
    asg: dict[str, bool] = {}
    local_names(body, asg)
    if len([x for x in body if x is st]) == 0 or c.kids[1].s in asg or "callable" in f.params or "callable" in asg or "callable" in self.funcs or "callable" in self.classes or "callable" in self.mvars:
        return ""
    return c.kids[1].s

def gen_obj_helpers(self, c: str, which: list[int]) -> None:
    # @o.eq/cmp/repr/ne.<class>: what the runtime's generic ==, ordering, repr and a dynamic
    # value's != do with objects of class c, those which picks (0 eq, 1 cmp, 2 repr, 3 ne): @o.eq
    # and @o.cmp only for a class that a descriptor compares (ocmp), so printing a container
    # compiles no comparison, and @o.ne for one whose != pys_dyn_ne runs (one). They are
    # compiled leniently: an operation the class does not support raises TypeError when it
    # runs rather than failing the compilation.
    node = self.classes[c].node if c in self.classes else self.classes[[m for m in umembers(c) if m in self.classes][0]].node
    line = node.line
    symbol = c if c in self.classes else "union." + str(self.ocls[c])
    a = mk("name", "a", line, [])
    b = mk("name", "b", line, [])
    op = mk("name", "op", line, [])
    cmp: list[Node] = []
    for o in ["<", "<=", ">"]:
        hit = mk("block", "", line, [mk("return", "", line, [mk("cmp", o, line, [a, b])])])
        cmp.append(mk("if", "", line, [mk("cmp", "==", line, [op, mk("int", str(ORDOP[o]), line, [])]), hit, mk("block", "", line, [])]))
    cmp.append(mk("return", "", line, [mk("cmp", ">=", line, [a, b])]))
    bodies = [[mk("return", "", line, [mk("cmp", "==", line, [a, b])])], cmp,
              [mk("return", "", line, [mk("call", "", line, [mk("name", "__pys_repr", line, []), a])])],
              [mk("return", "", line, [mk("cmp", "!=", line, [a, b])])]]
    if c not in self.classes:
        # A container's item comparison first tests the Python objects' identity. Separate
        # union boxes can hold the same object, so the runtime's box-pointer shortcut alone
        # cannot make that test. Direct union == still dispatches __eq__ without a shortcut.
        bodies[0] = [mk("return", "", line, [mk("boolop", "or", line, [mk("cmp", "is", line, [a, b]), mk("cmp", "==", line, [a, b])])])]
    ops = ["eq", "cmp", "repr", "ne"]
    self.lenient = True
    for i in which:
        f = FnInfo(ops[i], f"@o.{ops[i]}.{symbol}", node, "")
        f.params = ["op", "a", "b"] if i == 1 else ["a", "b"]
        f.ptypes = ["int", c, c] if i == 1 else [c, c]
        f.ret = "str" if i == 2 else "bool"
        self.function(f, bodies[i])
    self.lenient = False

def gen_hash_helper(self, c: str) -> None:
    # @o.hash.<class>: the hash of an object of class c, which runtime.c takes for a key whose
    # class hashes it (H<id>: obj_hash), through the program's pys_obj_eq(-1 - id, a, 0); compiled
    # leniently, as obj_helpers' are
    line = self.classes[c].node.line
    a = mk("name", "a", line, [])
    f = FnInfo("hash", f"@o.hash.{c}", self.classes[c].node, "")
    f.params = ["a"]
    f.ptypes = [c]
    f.ret = "int"
    self.lenient = True
    self.function(f, [mk("return", "", line, [mk("call", "", line, [mk("name", "__pys_hash", line, []), a])])])
    self.lenient = False

def gen_check_special(self, f: FnInfo, name: str) -> None:
    # the special methods Pystachy calls implicitly must have the shape it relies on; in an
    # imported module's class, a wrong one is an error where the method is called, as is a
    # method whose declaration failed (f.bad: its types are placeholders). name is the class's
    # methods key for f: its own name, x.setter for its property's accessor (as its own), or
    # another name, of name = m in the class body (method_alias), which asks the same of m as a
    # def name would (__len__ = size: size must return an int)
    name = f.name if "." in name else name
    alias = f" ({name} = {f.name})" if name != f.name else ""
    if (name == "__pow__" or name == "__ipow__") and f.bad == "" and f.npos < 1:
        # Power uses normal argument binding after its prebound receiver, including
        # *args exponents. A variadic receiver cannot take that prebound self.
        self.line = f.node.line
        f.bad = f"{name} must take self as a positional argument{alias}"
        if self.classes[f.cls].mod == "":
            self.err(f.bad)
    if name not in SPECIAL or f.bad != "":
        return
    self.line = f.node.line
    spec = SPECIAL[name]
    n = int(spec[: spec.find(":")])
    ret = spec[spec.find(":") + 1 :]
    if len(f.params) != n or f.vararg >= 0 or f.kwarg >= 0:
        # (an operator passes its operand by position: a template's *args would not take it)
        f.bad = f"{name} must take {n - 1} argument{'s' if n != 2 else ''} besides self"
    elif f.generic:
        pass  # (a template: each instance's return type is checked where it is compiled, see instance)
    elif name == "__bool__" and f.ret != "bool":
        f.bad = f"__bool__ should return bool, returned {tname(f.ret)}"  # (CPython's TypeError)
    elif ret != "" and f.ret != ret and not ((name == "__len__" or name == "__hash__") and f.ret == "bool") and not (ret == "int" and f.ret == BIG):
        # (a bool is an int to len() and hash(); a promoting int, of a module that opts in, is one
        # that they take as CPython does: big_len, big_hashed)
        f.bad = f"{name} must return {ret}"
    elif name == "__format__" and f.ptypes[1] != "str":
        f.bad = "__format__ takes the format spec as a str"
    f.bad += alias if f.bad != "" else ""
    if f.bad != "" and self.classes[f.cls].mod == "":
        self.err(f.bad)

def gen_scan_imports(self, body: list[Node]) -> None:
    # every import anywhere in the program, checked up front; the alias table that code
    # generation uses is still filled statement by statement
    for st in body:
        self.line = st.line
        if st.kind == "import":
            for a in st.kids:
                self.check_import(a)
                self.imports[a.s] = a.kids[0].s
        for k in st.kids:
            if k.kind == "block":
                self.scan_imports(k.kids)
            elif k.kind == "except":
                self.scan_imports(k.kids[1].kids)
        if st.kind == "def" or st.kind == "class":
            # (a def's body, and a class's where it has no decorator, is a block, the last that
            # the loop above scanned: scanning it again here, as this did, checked the same
            # imports and set the same aliases and line, in time that doubled with each def or
            # class nested in another, #2267. A decorated class's last kid is a decorator, whose
            # kids hold no statement: scanning them sets the line, as it did)
            last = st.kids[-1] if st.kind == "class" else st.kids[2]
            if last.kind != "block":
                self.scan_imports(last.kids)

def gen_imported(self, name: str) -> str:
    # what an imported name (possibly dotted) refers to, or ""
    root = name[: name.find(".")] if "." in name else name
    return self.imports[root] + name[len(root) :] if root in self.imports else ""

def gen_check_import(self, a: Node) -> None:
    mod = a.kids[1].s
    tgt = a.kids[0].s
    if mod not in MODULES and mod != "collections.abc":
        self.err(f"module '{mod}' is not supported (available: {', '.join([k for k in MODULES.keys() if k != TYPESMOD and k != IOMOD])})")
    if tgt == mod or tgt == mod[: mod.find(".")] or (tgt + ".") == mod[: len(tgt) + 1]:
        return
    x = tgt[len(mod) + 1 :]
    if mod == "__future__":
        if x not in FUTURE:
            self.err(f"future feature {x} is not defined")
    elif mod == "collections.abc" and x in ABCSMORE:
        self.err(ABCSOTHER.replace("NAME", x))
    elif mod == "typing" or mod == "collections.abc":
        if x not in (TYPING if mod == "typing" else ABCS):
            self.err(f"cannot import name '{x}' from '{mod}'")
    elif mod == "dataclasses":
        if x not in ["dataclass", "field", "FrozenInstanceError", "KW_ONLY", "replace", "fields", "asdict", "astuple", "is_dataclass"]:
            self.err(f"dataclasses.{x} is not supported")
    elif not builtin_has(mod, x):
        self.err(f"cannot import name '{x}' from '{mod}': Pystachy's {mod} module has no '{x}'")

def gen_hidden(self, name: str, v: Val) -> str:
    # a compiler-made global, assigned here
    self.global_var(name, v.t)
    self.mstore(v.t, v.v, name)
    return name

def gen_dflt_fn(self, f: FnInfo) -> FnInfo:
    # the function whose def statement evaluates f's default values (hoist): f, but for a method
    # of a class template's specialization, the template's method, as each specialization's is
    # the same def, whose defaults CPython evaluates once, when the class statement runs (also
    # where its __init__ has a body of its own: factory_body, fresh_body)
    o = self.classes[f.cls].origin if f.cls in self.classes else ""
    if o != "" and f.name in self.classes[o].methods and (self.classes[o].methods[f.name].node is f.node or (f.name == "__init__" and ("<factory>(" in self.classes[f.cls].speckey or len(self.classes[f.cls].fresh) > 0))):
        return self.classes[o].methods[f.name]
    if f.clsuse and f.cls in self.classes:
        # a class method that names cls is a function of its own in each class that inherits it
        # (program.py's inherited methods), of the one def: that of the class that defines it,
        # whose def statement stores the default values (no statement stores the others')
        copy = f
        c = self.classes[f.cls].base
        while c in self.classes and f.name in self.classes[c].methods and self.classes[c].methods[f.name].orig is f.orig:
            f = self.classes[c].methods[f.name]
            c = self.classes[c].base
        if f is not copy:
            return self.dflt_fn(f)  # the defining specialization shares its template's def
    return f

def gen_early_default(self, f: FnInfo, j: int) -> None:
    # a call that leaves out parameter j of f, compiled before f's def statement (in a
    # template's function, or a function compiled early): the global that is to hold the
    # default value is declared now, and the def statement stores the value into it (hoist)
    inferred_container_signature(self, f)
    if f.cls != "" and f.name == "__init__" and f.node.kids[0].kind == "noann":
        # a dataclass's __init__: the class statement evaluates the field's default
        self.class_default(self.classes[f.cls], f.params[j])
        self.set_param(f, "dglob", j, self.classes[f.cls].fglob[f.params[j]])
        return
    t = f.ptypes[j]
    bad = self.default_problem(f.defaults[j], t) if f.mod != "" and not self.class_reads(f.defaults[j], FnInfo("", "", f.node, ""), t) else ""
    if bad != "":
        self.set_param(f, "dglob", j, "!" + bad)
        return
    if t in ANNTYPES and self.default_late(f, j, self.modtype(f.defaults[j], f.mod)):
        t = self.modtype(f.defaults[j], f.mod)  # (a default kept as it is: Gen.default_late)
    if t == "":
        t = self.modtype(f.defaults[j], f.mod)
        if t == "" or "?" in t:
            self.err(f"the default value of parameter '{f.params[j]}' of {f.name}() cannot be typed here, before its def statement runs; annotate the parameter")
    t = inferred_container_default_type(self, f, j, t)
    self.set_pending(f"{f.ll}.{j}", True)
    if t == "None":
        self.set_param(f, "dglob", j, "=None")
        return
    self.set_param(f, "dtypes", j, t)
    self.set_param(f, "dglob", j, f"@d.{f.ll[1:]}.{f.params[j]}")
    self.global_var(f.dglob[j], t)
    if self.fn_identity(f) and numeric_identity(t):
        self.global_var(f.dglob[j] + ".box", "dyn")

def gen_class_default(self, ci: ClassInfo, fl: str) -> None:
    # a class-body default read before the class statement runs (see early_default), or a
    # class variable's global: that of the class whose body binds it (default_home), which an
    # exception class deriving from it shares
    h = self.default_home(ci, fl)
    if fl not in h.fglob:
        self.set_fglob(h, fl, f"@d.c.{h.name}.{fl}")
        self.global_var(h.fglob[fl], h.ftypes[fl])
        if is_callable(unopt(h.ftypes[fl])) and h.name + "." + fl in self.cvars:
            self.global_var(h.fglob[fl] + ".bound", RTPTR)
        if numeric_identity(h.ftypes[fl]) and self.class_identity(h):
            self.global_var(h.fglob[fl] + ".box", "dyn")
        self.set_pending(h.fglob[fl], True)
    self.set_fglob(ci, fl, h.fglob[fl])

def gen_hoist(self, f: FnInfo) -> None:
    # Python evaluates default values once, when the def statement runs
    inferred_container_signature(self, f)
    for j in range(len(f.params)):
        d = f.defaults[j]
        early = f"{f.ll}.{j}" in self.pending
        if (f.dglob[j] == "" or early) and (not is_const(d) or (identity_default(d) and self.fn_identity(f))):
            t = inferred_container_default_type(self, f, j, f.ptypes[j]) if f.bad == "" else ""  # (an unsupported annotation is no type)
            self.line = d.line
            bad = self.default_problem(d, t) if f.mod != "" and not self.class_reads(d, FnInfo("", "", f.node, ""), t) else ""
            if bad != "":
                # a function of an imported module: the default is an error only where a call
                # needs it, if evaluating it when the def runs does nothing
                self.eager(self.partly(d, 0), bad, "evaluates this default value")
                self.set_param(f, "dglob", j, "!" + bad)
                continue
            v = self.expr(d, t)
            if t != "" and v.t != t and bstorage_join(self, v.t, t) == t:
                # A default may share a module allocation. Rebuild the origin
                # before declaring/storing the one default object all calls share.
                if inferred_container_item(self, d, v.t, elem(t) if is_list(t) else targs(t)[1]):
                    raise Rejoin()
            if t == COMPLEXC and (f.mod != "" or is_const(d)) and not early and v.t in ["int", "float", "bool", BIG]:
                # a function of an imported module whose complex parameter defaults to a real
                # number, which CPython keeps as it is: the default ran, and is an error only
                # where a call needs it, as it was while complex annotations were unsupported;
                # also the program's own constant default (z: complex = 0), which a program that
                # tracks numeric identity (dynamic Any) evaluates here only for its identity
                # (after claude/blissful-hawking-ve4fwg-complex, 8e338e03)
                self.set_param(f, "dglob", j, f"!expected complex, got {typestr(v.t)} as the default value of parameter '{f.params[j]}' of {short(f.name)}() (write a complex literal like 2+0j, or use complex())")
                continue
            if early:
                # a call compiled before this statement declared its global (early_default)
                self.set_pending(f"{f.ll}.{j}", False)
                if f.dglob[j] != "=None":
                    value = self.coerce(v, f.dtypes[j])
                    self.mstore(f.dtypes[j], value.v, f.dglob[j])
                    if self.fn_identity(f) and numeric_identity(f.dtypes[j]):
                        self.mstore("dyn", self.dyn_id_box(value).v, f.dglob[j] + ".box")
                continue
            if v.t == "None" and t == "":
                self.set_param(f, "dglob", j, "=None")  # a None value is no global: calls pass None
                continue
            self.set_param(f, "dtypes", j, v.t)
            # (a default that the parameter takes as it is, an enum member for an int or a str,
            # keeps its type: a call that leaves it out compiles the function for it, default_late)
            value = self.coerce(v, t) if t != "" and not self.default_late(f, j, v.t) else v
            self.set_param(f, "dglob", j, self.hidden(f"@d.{f.ll[1:]}.{f.params[j]}", value))
            if self.fn_identity(f) and numeric_identity(value.t):
                self.hidden(f.dglob[j] + ".box", self.dyn_id_box(value))

def gen_default_problem(self, e: Node, t: str) -> str:
    # why default value e of a parameter of type t ("": a template's) cannot be compiled, as far
    # as its form shows, or ""
    if e.kind == "name" and e.s in self.classes and self.classes[e.s].exc == "" and (self.class_value_problem(e.s) != "" or (self.dyn_policy(e.line) and not self.class_value_static(e.s, "", e.line))):
        return f"class '{short(e.s)}' cannot be used as a value (classes are not values: call it, or read an attribute, C.x)"
    if e.kind == "name" and e.s in PYBUILTINS and "$" not in e.s and not e.s[0].islower() and not is_excname(e.s):
        return f"the builtin '{e.s}' cannot be used as a value (not supported)"
    if t == "" and (e.kind == "list" or e.kind == "dict") and len(e.kids) == 0:
        return f"cannot infer the type of an empty {e.kind} as a default value; annotate the parameter"
    if e.kind == "badattr":
        return e.s
    if e.kind in UNSUPPORTED and not (e.kind == "complex" and COMPLEXC in self.classes):
        return UNSUPPORTED[e.kind]
    for k in e.kids:
        if e.kind == "call" and k is e.kids[0] and k.kind == "name":
            continue  # the function called
        r = self.default_problem(k, "?")
        if r != "":
            return r
    return ""

def nested_bound(self, c: str) -> None:
    # class c's statement has run: the classes its body nests (C.N, Loader's nested_classes),
    # which CPython binds as its attributes, are bound now for the reads of them written C.N
    # (Node.outer), whose flags their own statements, which run before c's, leave unset
    if "." in c[c.rfind("$") + 1 :] or local_class(c):
        return
    for x in self.gflag:
        if x.startswith(c + ".") and x in self.classes:
            self.mstore('bool', 'true', f'@g.{x}.def')


def base_bound(self, n: Node) -> None:
    # class statement n's, in a program where a class was admitted after the class that its
    # bases name (Gen.basereads, of prep_admit: an import cycle's, #2152): CPython reads the
    # bases where n runs, and finds a class unbound where the modules' code ran in another order
    # than the loader read their imports in (a function's import, an import in a branch not
    # taken). Each name of a compiled class, checked as a read of the class is (class_ready)
    for b in self.basereads.get(n.s, []):
        if b.s in self.classes:
            self.modchk(b)
            if (b.chk or self.foreign(b.s)) and b.s in self.gflag:
                self.guard(self.scalar('xor', [Val(self.mload('bool', f'@g.{b.s}.def'), 'bool'), Val('true', 'bool')]), self.unbound(b.s))


def gen_hoist_class(self, ci: ClassInfo) -> None:
    # class-body defaults are evaluated once, when the class statement runs, in body order,
    # and shared. Pystachy has no class scope: names bound earlier in the body are rejected.
    # (A class whose only problem is ci.hook still compiles here: CPython runs its body.)
    ci.bad = "" if ci.bad == ci.hook else ci.bad
    if "enum$Enum" in self.classes and self.derives(ci.name, "enum$Enum") and ci.node.line not in ENUMCLASSES and not lib_source(ci.node.line, self.libdir, "enum.py"):
        # (a class whose base is an enum class of another module, or lib/enum.py's own where the
        # loader did not see the class: it makes an enum class from a class statement of its
        # module's body whose base that body's import statements name, and its members from its body)
        if ci.base in self.classes and lib_source(self.classes[ci.base].node.line, self.libdir, "enum.py"):
            self.err(f"enum class {short(ci.name)} is not supported: the compiler makes enum classes from the class statements of a module's body (not of an if or try statement) whose base the body's import statements name (from enum import Enum, or import enum)")
        else:
            self.err(f"enum class {short(ci.name)} is not supported: it derives from {short(ci.base)}, an enum class of another module (an enum class derives from Enum, IntEnum, StrEnum, Flag, IntFlag, str or int and Enum, or an enum class of its own module)")
    for st in ci.node.kids[0].kids if ci.mod != "" and ci.bad == "" else []:
        if st.kind == "annassign" and len(st.kids) == 3 and st.kids[0].kind == "name":
            t = ci.ftypes[st.kids[0].s]
            why = self.default_problem(st.kids[2], t) if not self.class_reads(st.kids[2], FnInfo("", "", ci.node, ""), t) else ""
            if why != "":
                ci.bad = f"class {shown(ci.name)} is not supported: {why}"
    if ci.bad != "":
        # an imported module's class Pystachy cannot compile: an error only where used
        self.left_out(self.cnodes[ci.node.line], ci.bad)
        return
    for a in ci.fdefault:
        shadow = self.class_shadow(ci, a)
        if shadow != "":
            self.class_slot(ci, a)
            self.mstore("bool", "false", shadow + ".set")
    if ci.name in self.cnts and self.nt_dflt_type(ci.name) != "":
        # namedtuple()'s class: the dict of its defaults, its _field_defaults (nt_defaults)
        t = self.nt_dflt_type(ci.name)
        self.mstore(t, self.expr(self.nt_dflt_display(ci.name), t).v, f"@d.c.{ci.name}._field_defaults")
    bound: dict[str, bool] = {}
    syn = "__init__" in ci.methods and ci.methods["__init__"].node.kids[0].kind == "noann" and ci.methods["__init__"].cls == ci.name  # (a dataclass's)
    later = ""
    for st in ci.node.kids[0].kids:
        self.line = st.line
        if st.kind == "annassign" and len(st.kids) == 3 and st.kids[0].kind == "name":
            fl = st.kids[0].s
            self.no_class_names(st.kids[2], bound, ci)
            bound[fl] = True
            t = ci.ftypes[fl]
            u = unopt(t)  # (a default of a T | None field that is not None is a T)
            # (an AbstractSet field's default is a set unless frozenset(...) makes it)
            aset_set = is_aset(u) and not (st.kids[2].kind == "call" and st.kids[2].kids[0].kind == "name" and st.kids[2].kids[0].s == "frozenset")
            if self.is_dc(ci.name) and ci.name not in self.nts and not is_const(st.kids[2]) and (is_list(u) or is_dict(u) or (is_set(u) and (not is_fset(u) or aset_set)) or self.unhashable(u)):
                # (CPython's ValueError where it creates the class: the default's class has __hash__ = None)
                c = "set" if is_aset(u) else u[: u.find("[")] if "[" in u else f"{self.classes[u].mod if self.classes[u].mod != '' else '__main__'}.{short(u)}"
                self.err(f"mutable default <class '{c}'> for field {fl} is not allowed: use default_factory")
            for m in ["__set_name__", "__get__", "__set__", "__delete__"] if t in self.classes and not is_const(st.kids[2]) else []:
                # (__set_name__ runs when CPython creates the class, __get__ too with @dataclass)
                now = m == "__set_name__" or (m == "__get__" and self.is_dc(ci.name))
                why = f"a class attribute whose class defines {m} is not supported (CPython calls it {'when it creates the class' if now else 'where the attribute is used'})"
                if m in self.classes[t].methods and (now or ci.mod == ""):
                    self.err(why)
                later = later if later != "" or m not in self.classes[t].methods else f"class {shown(ci.name)} is not supported: {why}"
            # Numeric class defaults need their defining module's object too, including
            # literals read from another module. class_default owns the shared GC root.
            cv = fl == "__slots__" or ci.name + "." + fl in self.cvars or (numeric_identity(t) and self.class_identity(ci))
            # (a numeric literal for a dataclass's __init__ in a program with Any values, which a
            # call that leaves out its field reads from the global, whatever the field's type:
            # early_default, as calls.py decides from the default, int | C's too)
            cv = cv or (syn and identity_default(st.kids[2]))
            if (cv or not is_const(st.kids[2])) and (fl not in ci.fglob or ci.fglob[fl] in self.pending):
                value = self.class_function_value(ci, fl, st.kids[2], t)  # (self.expr, but for #2073's unbound functions)
                if self.hint_has("container-items:" + self.field_key(ci, fl)) and value.t != t and ((is_list(t) and is_list(value.t)) or (is_dict(t) and is_dict(value.t))):
                    # A shared default may alias a module allocation. Rebuild that
                    # origin and all its aliases before storing the final layout.
                    item = elem(t) if is_list(t) else targs(t)[1]
                    if inferred_container_item(self, st.kids[2], value.t, item):
                        raise Rejoin()
                self.class_store(ci, fl, value, True)
                self.set_pending(ci.fglob[fl], False)
            self.ann_reads(st.kids[1])  # (CPython evaluates the annotation after the value)
        elif st.kind == "annassign":
            self.ann_reads(st.kids[1])
        elif st.kind == "def":
            f = ci.methods[st.s]
            for k in [st.s + ".setter", st.s + ".deleter"]:
                f = ci.methods[k] if k in ci.methods and ci.methods[k].node is st else f  # (a property's setter or deleter)
            for d in f.defaults:
                self.no_class_names(d, bound, ci)
            bound[st.s] = True
            if f.name != "__init__" or not syn:
                self.hoist(f)
            self.def_ann_reads(st)  # (after its defaults)
    if syn:
        init = ci.methods["__init__"]
        for j in range(1, len(init.params)):
            h = self.default_home(ci, init.params[j])  # (a base dataclass's field: the global of its class's default)
            self.set_param(init, "dglob", j, h.fglob.get(init.params[j], "") if init.dglob[j] != "()" else "()")
    ci.bad = later if later != "" else ci.hook  # (an imported module's class: an error where the program uses it)

def gen_no_class_names(self, e: Node, bound: dict[str, bool], ci: ClassInfo) -> None:
    # (the loader leaves a class body's names unqualified where it reads them: qstmts)
    if e.kind == "name" and "$" not in e.s and e.s in bound:
        self.err(f"class attribute '{e.s}' of '{short(ci.name)}' used in a class-body default is not supported")
    for k in e.kids:
        self.no_class_names(k, bound, ci)

def gen_unhashable(self, t: str) -> bool:
    # a class that defines __eq__ without __hash__ has __hash__ = None in CPython (a NamedTuple
    # has a tuple's), as has a dataclass with eq=True but for frozen=True or unsafe_hash=True,
    # whose __hash__ @dataclass writes
    if t not in self.classes or t in self.nts:
        return False
    ci = self.classes[t]
    if self.is_dc(t) and ("unsafe_hash" in ci.dcopts or ("frozen" in ci.dcopts and "no-eq" not in ci.dcopts)):
        return False
    return "__eq__" in ci.methods and "__hash__" not in ci.methods

def gen_while_(self, n: Node) -> None:
    l1 = self.label()
    l2 = self.label()
    l3 = self.label()
    lp = Loop("while", l1, l2, l1, l3)
    self.fn.loops.append(lp)
    after = self.forget(n.kids[1].kids + [mk("expr", "", n.line, [n.kids[0]])], n.kids[1])  # (and what a := in its test binds)
    # the parameters whose argument is None (nonevars) that a := in the test may give a value:
    # a read of one before that is of the constant None, which is wrong from the second pass
    # on, where it holds what the first pass's := gave it. So those passes run a second copy of
    # the test (again), compiled where the parameter has its type, which the body and each
    # continue go on to. There is no second pass where the test's literals make it false, or
    # every pass of the body ends in a break, a return or a raise (body_leaves) and it has no
    # continue
    bound: dict[str, bool] = {}
    walrus_names(n.kids[0], bound)
    nones = [x for x in bound if x in self.nonevars and x not in self.ltype and x not in self.compvars]
    self.place(l1)
    self.cbr(self.cond(n.kids[0]), l2, l3)
    body = n.kids[1].kids
    once = literal_truth(n.kids[0]) == 0 or (body_leaves(body) and not has_kind(n.kids[1], "continue"))
    again = False
    for x in nones:
        again = again or (x in self.ltype and not once and reads_before(n.kids[0], x, True) == 1)
    if again:
        # the second copy is code of the loop, which starts at its body (the first test runs
        # once): it starts from what holds at each pass (after), without what the first copy
        # read or remembered of its nodes (stmt_main), and gives no other parameter that is
        # None its first value (branch). The body follows either copy, so it starts with what
        # both leave (meet_copies); only the first, where the static types make the second
        # false (static): its code never goes on to the body
        self.narrow_by(n.kids[0], True)
        first = self.narrowed
        lp.head = l2
        lp.step = self.label()
        self.place(lp.step)
        self.narrowed = dict(after)
        self.preadn = []
        self.preadv = []
        self.preads = []
        self.preadb = []
        self.dmemo = []
        self.branch += 1
        never = self.static(n.kids[0]) == 0
        self.cbr(self.cond(n.kids[0]), l2, l3)
        self.branch -= 1
        self.narrow_by(n.kids[0], True)
        self.narrowed = first if never else meet_copies(first, self.narrowed)
        self.place(l2)
    else:
        self.place(l2)
        self.narrow_by(n.kids[0], True)
    brks = self.loop(n.kids[1].kids, lp)
    self.br(lp.step)
    self.narrowed = after
    # after the loop: what holds where its test is false (never for while True) and at each
    # break that leaves it here (a loop with an else block breaks past it)
    self.narrow_by(n.kids[0], False)
    ends: list[dict[str, str]] = []
    if n.kids[0].kind != "True":
        ends.append(self.narrowed)
    if n.kids[1].kids is not self.elsekids:
        ends.extend(brks)
    self.narrowed = meet(ends) if len(ends) > 0 else after
    self.place(l3)

def gen_loop(self, body: list[Node], lp: Loop) -> list[dict[str, str]]:
    # the body of loop lp: continue jumps to lp.step, break to lp.exit; what narrowed holds at
    # its breaks is returned (see while_)
    if body is self.elsekids:
        lp.exit = self.elsebrk  # the loop of a for/while ... else: break skips the else block
    self.loops.append(lp)
    self.wdepth.append(len(self.exits))
    self.brks.append([])
    self.branch += 1
    header = self.line
    self.stmts(body)
    # (what the loop runs after its body, a for loop's step and its way back to the test, is the
    # loop statement's, as CPython numbers it: its header's line, not its body's last)
    self.line = header
    self.branch -= 1
    # (what follows the loop also follows its breaks, which may end branches whose stores of
    # an attribute the code after those branches does not follow: unions.py's path_undo)
    self.path_void()
    self.wdepth.pop()
    self.loops.pop()
    r = self.brks.pop()
    if body is self.elsekids:
        self.elsebrks = r
    return r

def gen_decline(self, n: Node) -> Node:
    # return NotImplemented of a comparison method (may_decline): the method declines its
    # operand, and CPython then asks the other operand's method, or compares identities, or
    # raises TypeError. It sets decl_flag's variable, which the comparison that called the
    # method reads as it returns (concrete_cmp), and returns False: the statement this gives
    # back, compiled in place of n. No code may run between the two, so a finally block that the
    # return would run is rejected; and so is a call that takes the method's result as it is
    # (call_fn), which would read False
    for x in self.exits:
        if x.kind == "finally":
            self.err("return NotImplemented inside a try statement with a finally block, or a with statement, is not supported")
    if self.curfn.plain != "":
        self.err(f"{short(self.curfn.cls)}.{self.curfn.name}() returns NotImplemented, which only a comparison of objects (==, <, ...) reads: the call at {self.curfn.plain}, which takes its result as it is, is not supported")
    self.curfn.declines = True
    self.mstore('bool', 'true', self.decl_flag())
    return mk("return", "", n.line, [mk("False", "", n.kids[0].line, [])])

def gen_leave(self, depth: int) -> bool:
    # leaving the code inside exits[depth:] (break, continue, return, the end of a with block):
    # what each exit requires, innermost first, each in a block that the landing block around
    # its construct covers. A with block's file closes (its unwind action forgotten first); an
    # except clause restores the exception being handled before it, and unbinds its name; a
    # finally block runs as where its try statement is: in its loops, within the exits
    # outside it (where its own break or return goes). True if one of those took the way out
    # over (its own return, break, continue or raise), so that the caller's is not compiled
    here = self.handler
    cv = self.carried
    if len(self.exits) > depth and identity_abi(self.curfn) and self.idhere() and numeric_identity(cv.t):
        captured = Val(cv.v, cv.t).identity(cv)
        captured.idfrom = self.dyn_id_box(cv).v
        cv = captured
    ended = False
    for i in range(len(self.exits) - 1, depth - 1, -1):
        if ended:
            break
        x = self.exits[i]
        self.handler = x.handler
        if self.blk.handler != x.handler:
            self.place(self.label())
        if x.kind == "with":
            if self.eh:
                self.rt("pys_unwind_pop", "void", [])
            self.rt("pys_file_close", "void", [f"ptr {x.v}"])
        elif x.kind == "handler":
            self.exc_back(x.v)
            self.unbind(x)
        elif x.entry != "":
            # a finally block compiled once (try_): it goes on here, by its index in conts; a
            # return's value is kept in a slot, as other ways out reach the code after it too
            sl = ""
            identity = ""
            if cv.v.startswith("%"):
                sl = self.alloca(cv.t, "")
                self.mstore(cv.t, cv.v, sl)
            # A constant payload can still have an SSA box (for example a cached
            # small integer). The shared finally join must preserve that identity
            # independently of whether the payload itself needs a spill.
            if cv.idfrom != "":
                identity = self.alloca("dyn", "")
                self.mstore("dyn", cv.idfrom, identity)
            self.mstore('int', f'{len(x.conts)}', x.sel)
            x.conts.append(self.label())
            self.br(x.entry)
            self.place(x.conts[-1])
            self.narrowed = self.unnarrowed([x.body])  # (what the block may bind on the way)
            if sl != "":
                cv = Val(self.mload(cv.t, sl), cv.t)
            if identity != "":
                cv.idfrom = self.mload("dyn", identity)
        else:
            exits = self.exits
            loops = self.loops
            wdepth = self.wdepth
            excs = self.excs
            self.exits = exits[:i]
            self.loops = loops[: x.nloops]
            self.wdepth = wdepth[: x.nloops]
            self.excs = excs[: x.nexcs]
            t0 = self.term
            self.branch += 1
            self.stmts(x.body)
            self.branch -= 1
            ended = self.term and not t0
            self.exits = exits
            self.loops = loops
            self.wdepth = wdepth
            self.excs = excs
    self.handler = here
    self.carried = cv
    return ended

def gen_cm_exits(self) -> bool:
    # does a class of the program define __exit__, so that a with statement may suppress an
    # exception (as its context manager's __exit__ returns a true value) and go on from anywhere
    # in its block (Gen.fl_stmts)
    if self.cmexit < 0:
        self.cmexit = 0
        for c in self.classes.values():
            for b in [c.node] + c.node.kids:
                for d in b.kids:
                    if d.kind == "def" and d.s == "__exit__":
                        self.cmexit = 1
    return self.cmexit == 1

def gen_suppress_item(self, e: Node) -> bool:
    # is e, a with statement's item, a call of contextlib.suppress (lib/contextlib.py) with
    # exception classes named, which the statement compiles as an except clause that catches
    # them (with other arguments, class objects, it is lib's class, as elsewhere)
    if e.kind != "call" or e.kids[0].kind != "name" or e.kids[0].s != "contextlib$suppress":
        return False
    for a in e.kids[1:]:
        if a.kind != "kw" and (a.kind == "starred" or self.exc_dynamic(a)):
            return False
        if a.kind == "kw" or not self.exc_classes(a):
            self.err("contextlib.suppress() is supported with exception classes, as a with statement's item")
    return True

def gen_with_cm(self, m: Val, it: Node, body: list[Node]) -> None:
    # with E as x: body, E an object m of a class of the program (PEP 343): its __enter__() gives
    # x, then body runs as the body of a try statement whose except clause takes every exception
    # e to __exit__(type(e), e, tb), which suppresses it if it returns a true value (else e goes
    # on); its else block, and a break, continue or return out of body (an exit like a finally
    # block's), call __exit__(None, None, None) instead. type(e) is its class's class object; tb is
    # None, or an object of TracebackType (lib/_pystachy_types.py) where __exit__ declares that type
    c = m.t
    ms = self.classes[c].methods
    if "__enter__" not in ms:
        self.err(f"'{tname(c)}' object does not support the context manager protocol")
    if "__exit__" not in ms:
        self.err(f"'{tname(c)}' object does not support the context manager protocol (missed __exit__ method)")
    f = ms["__exit__"]
    self.notnone(m, "TypeError: 'NoneType' object does not support the context manager protocol")
    v = self.protocol(m, "__enter__", [])
    line = self.line
    mv = self.vnode(m)
    tb = mk("None", "", line, [])
    tt = f.ptypes[3] if len(f.ptypes) > 3 else ""
    if tt in self.classes and shown(tt) == "_pystachy_types.TracebackType":
        tb = self.vnode(self.new_obj(tt))
    exc = mk("call", "", line, [mk("attr", "__exit__", line, [mv]), mk("excinfo", "type", line, []), mk("excinfo", "value", line, []), tb])
    ok = mk("expr", "", line, [mk("call", "", line, [mk("attr", "__exit__", line, [mv]), mk("None", "", line, []), mk("None", "", line, []), mk("None", "", line, [])])])
    # (break, continue and return in the body call __exit__(None, None, None) as they leave it,
    # under the landing block around the statement)
    fx = Exit("finally", "", self.handler)
    fx.body = [ok]
    fx.nloops = len(self.loops)
    fx.nexcs = len(self.excs)
    pre: list[Node] = []
    if len(it.kids) == 2:
        pre.append(mk("assign", "", line, [it.kids[1], self.vnode(v)]))
    raise_ = mk("if", "", line, [mk("unary", "not", line, [exc]), mk("block", "", line, [mk("raise", "", line, [])]), mk("block", "", line, [])])
    tn = mk("try", "", line, [mk("block", "", line, pre + body), mk("except", "", line, [mk("omit", "", line, []), mk("block", "", line, [raise_])]), mk("block", "else", line, [ok])])
    n0 = len(self.exits)
    self.exits.append(fx)
    self.try_(tn)
    self.exits = self.exits[:n0]

def gen_stmt(self, n: Node) -> None:
    safepoint()
    if len(self.fn.build.lazyobj) > 0 or len(self.fn.build.movebit) > 0:
        self.id_stmt(n)  # (lazy field locals and moves: dynamic.py)
    else:
        self.stmt_main(n)
    if n.kind == "assign" and n.kids[0].kind == "name" and n.kids[0].s.startswith("__pys_match_subject_"):
        match_subject(self, n)  # (a match statement's subject, which its class patterns may narrow: unions.py)


def gen_stmt_main(self, n: Node) -> None:
    self.line = n.line
    k = n.kind
    if len(self.preadn) > 0:
        # (the attribute paths the statement before read: a test narrows what its own statement reads, unions.py)
        self.preadn = []
        self.preadv = []
        self.preads = []
        self.preadb = []
    if len(self.dmemo) > 0:
        # (what dyn_memo remembered of the nodes of the statement before)
        self.dmemo = []
    if self.curfn.vararg >= 0 and self.stack_ok(self.curfn):
        self.keep_stack(n)
    if k == "expr":
        if n.kids[0].kind == "yield":
            self.yield_stmt(n.kids[0])  # (a generator's yield, or yield from)
        elif n.kids[0].kind == "call" and len(n.kids[0].kids) == 2 and n.kids[0].kids[0].kind == "attr" and n.kids[0].kids[0].s == "extend" and items_join_extend(self, n.kids[0].kids[0].kids[0], n.kids[0].kids[1]):
            return  # (xs.extend([2.5]) of a variable's own list of ints: a join drops it, items_join_extend)
        elif n.kids[0].kind != "str" and n.kids[0].kind != "ellipsis":
            self.stmtexpr = n.kids[0]  # (whose value is dropped: g.close() as a statement)
            self.expr(n.kids[0], "")  # (a string or ... alone does nothing)
            if self.blk.dead and len(self.blk.code) == 0:
                # (it raised, and nothing used its value: the statement ends as the raise does,
                # so code after it is code after a raise, Blk.dead)
                self.unreachable()
    elif k == "gendrop":
        self.gen_drop(self.expr(n.kids[0], ""))  # (a generator a loop owns: owned_loop)
    elif k == "iface_read":
        iface_read(self, n)
    elif k == "iface_member":
        iface_member_entry(self, n)  # (the body of an interface's entry for x in p: interfaces.py)
    elif k == "iface_lenhint":
        iface_lenhint_entry(self, n)  # (the body of an interface's entry for list(p)'s length hint: interfaces.py)
    elif k == "dynbody":
        self.dyn_body(n.s)  # (a dispatcher of dynamic values: dynamic.py)
    elif k == "dynx":
        self.dyn_xbody(n.s)  # (a class's comparisons with dynamic values of other types: dynamic.py)
    elif (k == "assign" or k == "annassign") and n.kids[-1].kind == "yield" and n.kids[-1].s == "from" and (k == "annassign" or len(n.kids) == 2):
        # r = yield from g(): what the generator g() makes returns
        v = self.yield_from(n.kids[-1].kids[0])
        if v.t == "":
            self.err("the value of yield from is supported where it delegates to a call of a generator function (r = yield from g()), whose return type gives its type")
        if k == "annassign":
            t = self.vtype(n.kids[1])
            if n.kids[0].kind == "name":
                self.declare(n.kids[0].s, t)
            v = self.coerce(v, t)
        self.assign(n.kids[0], v)
    elif k == "assign" and len(self.fn.build.lazyobj) + len(self.fn.build.lazyflag) > 0 and self.lazy_assign(n):
        pass  # (x = o.f, o.f = x of a lazy numeric field local: dynamic.py)
    elif k == "assign":
        val = n.kids[-1]
        t0 = n.kids[0]
        self.copying = n.s == "from" and self.foreign(val.s)
        ekind = self.empty_of(val)
        nonempty = len(n.kids) == 2 and t0.kind == "name" and ekind != "" and (self.ltype.get(t0.s, "") == NONEVAR if not self.is_global(t0.s) else self.gtypes.get(t0.s, "") == NONEVAR)
        net = self.empty_fill_type(t0.s, ekind) if nonempty else ""
        if net == "" and len(n.kids) == 2 and t0.kind == "attr" and ekind != "":
            net = self.none_field_empty(t0, ekind)
        if nonempty and net == "" and not self.is_global(t0.s):
            self.err(f"cannot infer the type of '{t0.s}' from None and an empty {ekind}; annotate it ({t0.s}: {ekind}[{'K, V' if ekind == 'dict' else 'T'}] | None = None)")
        ij = self.items_join(n)
        if ij != "":
            self.assign(t0, self.expr(val, ij))  # (a container an earlier pass gave ints and floats: of their union, items_join)
        elif net != "":
            # (x = None, then x = [], o.name = [] of a field given None: what the fill after it
            # shows types the container, which the variable or field holds as T | None from here
            # on, as if annotated so)
            self.assign(t0, self.expr(val, net))
        elif len(n.kids) == 2 and t0.kind == "name" and t0.s in self.curfn.rlocals and val.kind != "name":
            v = self.expr(val, self.curfn.rctx) if val.kind == "call" and ekind == "" else self.retval(val, self.target_type(t0))
            self.assign(t0, v)
        elif appends_to(n) and self.owns(t0.s):
            self.str_append(t0, val.kids[1], "")
        elif len(n.kids) == 2 and t0.kind == "name" and ekind != "" and (self.target_type(t0) == "" or "?" in self.target_type(t0)):
            self.assign(t0, self.empty(ekind, t0.s))
        elif len(n.kids) == 2 and t0.kind == "attr" and (ekind != "" or none_display(val) == "list" or (val.kind == "listcomp" and val.s == "" and val.kids[0].kind == "None")) and self.hole_field(t0) != "":
            self.assign(t0, self.field_empty(t0, val))  # (its first fill types it: refine_field_hole)
        elif len(n.kids) == 2 and t0.kind == "name" and none_display(val) != "" and self.target_type(t0) == "" and (t0.s not in self.gtypes and t0.s not in self.noneglobals if self.is_global(t0.s) else t0.s not in self.ltype):
            self.assign(t0, self.none_container(val))  # ([None] * n: its first fill types it)
        elif len(n.kids) == 2 and t0.kind == "name" and val.kind == "call" and len(val.kids) == 2 and val.kids[0].kind == "name" and val.kids[0].s == "dict" and not self.bound("dict") and val.kids[1].kind == "name" and self.static_type(val.kids[1]) == "kw[]" and (self.target_type(t0) == "" or "?" in self.target_type(t0)):
            self.assign(t0, self.empty("dict", t0.s))  # (d = dict(kwargs) of a call without extra keywords: d = {})
        elif len(n.kids) == 2 and t0.kind == "name" and val.kind == "name" and self.is_global(t0.s) and (t0.s not in self.gtypes or self.twin_of.get(t0.s, "-") == self.twin_of.get(val.s, "")) and t0.s not in self.noneglobals and not self.copying and self.globread(val.s) and "?" in self.gtypes.get(val.s, ""):
            # X = Y between module globals, Y an empty container without a type yet (from m
            # import Y copies it so): they are twins, which the first use of either types
            # (ahead may have made them so already)
            self.allowq = True
            self.assign(t0, self.read(val))
            self.allowq = False
            self.twin(t0.s, val.s)
        elif len(n.kids) == 2 and t0.kind == "tuple" and (val.kind == "tuple" or val.kind == "list") and len(t0.kids) == len(val.kids) and not starred_target(t0) and len([x for x in val.kids if x.kind == "starred"]) == 0:
            vs: list[Val] = []
            holes: list[int] = []
            for i in range(len(val.kids)):
                if self.tuple_hole(t0, i, val.kids[i]):
                    vs.append(Val("", ""))
                    holes.append(i)
                else:
                    vs.append(self.expr(val.kids[i], self.target_type(t0.kids[i])))
            for i in holes:
                # (a, b = [], []: an empty container for a variable without a type, as a = [] makes
                # it, after the other items, which may read the variables' old values; making a new
                # empty container reads nothing, so where it happens is not seen)
                vs[i] = self.empty(self.empty_of(val.kids[i]), t0.kids[i].s)
            for i in range(len(vs)):
                self.assign(t0.kids[i], vs[i])
        elif len(n.kids) == 2 and (t0.kind == "tuple" or t0.kind == "list") and not starred_target(t0) and val.kind == "call" and val.kids[0].kind == "name" and val.kids[0].s == "zip" and not self.bound("zip") and len(val.kids) == 2 and val.kids[1].kind == "starred":
            self.zip_unzip(t0, val)  # (a, b = zip(*rows): each name a column, calls.py)
        elif len(n.kids) == 2 and t0.kind == "slice" and (self.iterator_call(val) or self.is_mapcall(val) or (val.kind == "listcomp" and val.s == "gen")) and not slice_takes_iterator(self, t0.kids[0], val):
            # (xs[a:b] = range(n), = (f(x) for x in ys), ...: a bytearray's store, or an Any
            # value's that may be one, takes the iterator itself, below: slice_takes_iterator)
            self.slice_assign(t0, val)
        elif len(n.kids) == 2 and t0.kind == "slice" and val.kind == "list" and len(val.kids) == 0 and self.target_type(t0) == "":
            self.assign(t0, Val("null", "tuple[]"))  # (f()[a:b] = []: no item to type, as ())
        else:
            if t0.kind == "index" and t0.kids[0].kind == "name" and "?" in self.rtype(t0.kids[0].s) and self.empty_of(val) != "" and self.lookahead(t0.kids[0].s) == "":
                self.no_type(t0.kids[0].s)  # (d[k] = [] shows nothing of what d holds, unless a later fill of d[k] does: lookahead_items)
            if len(n.kids) == 2 and starred_target(t0) and (self.iterator_call(val) or self.is_mapcall(val) or (val.kind == "listcomp" and val.s == "gen")):
                v = self.consume(val, "")  # (a, *b = range(n): UNPACK_EX takes every item first)
            else:
                storage_want = self.target_type(t0)
                for target in n.kids[1:-1]:
                    target_want = self.target_type(target)
                    shared = bstorage_join(self, storage_want, target_want)
                    if storage_want == "" and bstorage_join(self, target_want, target_want) != "":
                        shared = target_want
                    if shared != "":
                        storage_want = shared
                if storage_want == "" and len(n.kids) == 2 and t0.kind == "name" and val.kind == "name" and val.chk and val.s in self.gflag:
                    storage_want = inferred_builtin_alias(self, t0, val)
                quiet = self.fn.build.scalar_reads
                if len(self.fn.build.idbit) > 0 and self.id_quiet_copy(n):
                    self.fn.build.scalar_reads = True  # (x = y, where x's object is never observed: id_live)
                try:
                    v = self.expr(slice_iterator(self, val) if t0.kind == "slice" and len(n.kids) == 2 else val, storage_want)
                finally:
                    self.fn.build.scalar_reads = quiet
            src = self.joinsrc
            moving = self.fn.build.idmove
            passing = self.fn.build.idpass
            self.fn.build.idmove = len(n.kids) == 2 and v.idexact and (t0.kind == "name" or t0.kind == "attr")
            self.fn.build.idpass = len(n.kids) == 2 and (t0.kind == "name" or t0.kind == "attr") and self.id_move(val)
            try:
                if n.s == "local-retype":
                    self.joinsrc = val if t0.kind == "name" or t0.kind == "attr" else self.nokey  # (a call's value: see join_hint)
                    self.store_name(t0.s, v, True)
                else:
                    if len(n.kids) > 2 and (v.t == "int" or v.t == BIG or v.t == "float") and v.idfrom == "" and v.idslot == "" and not v.lit and self.idhere():
                        # (x = y = f(): one object, whose box each target's binding holds: dyn_id_store)
                        v.idfrom = self.dyn_id_box(v).v
                    for i in range(len(n.kids) - 1):
                        tgt = n.kids[i]
                        self.joinsrc = val if tgt.kind == "name" or tgt.kind == "attr" else self.nokey  # (each target's: box[0] = u = f(u))
                        self.assign(tgt, v, i < len(n.kids) - 2)
            finally:
                self.fn.build.idmove = moving
                self.fn.build.idpass = passing
            self.joinsrc = src
        self.copying = False
    elif k == "annassign" and self.tmpl_ann(n.kids[1]):
        # an annotation that names a class template types nothing: x: Box = v is x = v
        if len(n.kids) == 3:
            self.stmt(mk("assign", "", n.line, [n.kids[0], n.kids[2]]))
        if self.modlevel:
            self.ann_reads(n.kids[1])  # (module code's, which CPython evaluates after the value)
    elif k == "annassign":
        if n.s != "" and self.ann_problem(n.kids[1], False) != "":
            self.err(n.s)  # (the declaration of a local that only dropped code binds: Loader.dropped_locals())
        t = self.vtype(n.kids[1])
        if len(n.kids) == 3:
            t = self.mapping_ann(t, n.kids[2])  # (x: dict[K, V] = defaultdict(...): the defaultdict's)
        if n.kids[0].kind == "name":
            if len(n.kids) == 3 and n.kids[2].kind in ["name", "attr"] and self.typed_now(n.kids[2]):
                # An alias uses its source's slots, including subclass tags. A base
                # container annotation must not reinterpret those existing slots.
                alias_type = self.dry(n.kids[2])
                if ((is_list(alias_type) and is_list(t)) or (is_dict(alias_type) and is_dict(t))) and bparameter_type(self, alias_type, t) == 1:
                    t = alias_type
            key = "global:" + n.kids[0].s if self.is_global(n.kids[0].s) else f"{self.fnkey(self.curfn)}|{n.kids[0].s}"
            if t in ANNTYPES or self.hint_has("container-items:" + key):
                # (a float variable that was given an int holds both, as an int or str one
                # given an enum member does; a fresh container may hold subclass items:
                # inferred_container_item. None reinterprets an existing allocation)
                t = self.hint(key, t)
            self.declare(n.kids[0].s, t)
        elif n.kids[0].kind == "attr":
            target = n.kids[0]
            cls = unopt(self.dry(target.kids[0]))
            cls = clsof(cls) if is_clsval(cls) else cls
            if cls in self.classes and target.s in self.classes[cls].ftypes:
                ci = self.classes[cls]
                if self.hint_has("container-items:" + self.field_key(ci, target.s)):
                    # Every writer uses this field's final item layout; an
                    # annotation must not first make an untagged container.
                    t = ci.ftypes[target.s]
        if len(n.kids) == 3:
            v = self.expr(n.kids[2], t)
            if inferred_container_assignment(self, n.kids[0], n.kids[2], t, v.t):
                return
            # (x: T | None = <a T> knows x holds a T, see narrowed. An int for a float variable or
            # field, an enum member for an int or str one, is the store's to take or reject: its
            # join, see join_hint)
            takes = t in ANNTYPES and ann_takes(self, t, v.t) and (n.kids[0].kind == "name" or n.kids[0].kind == "attr")
            # (and x: T = <an object of a class derived from T>, which a local x then holds: specs.py's HELD)
            held = n.kids[0].kind == "name" and not self.is_global(n.kids[0].s) and t in self.classes and v.t in self.classes and v.t != t and self.derives(v.t, t)
            self.assign(n.kids[0], v if takes or held or (n.kids[0].kind == "name" and ((is_opt(t) and self.widens(v.t, t)) or (is_union(unopt(t)) and (self.widens(v.t, t) or self.boxes(v.t, t))))) else self.coerce(v, t))
        if self.modlevel:
            self.ann_reads(n.kids[1])  # (module code's, which CPython evaluates after the value)
    elif k == "augassign":
        self.augassign(n)
    elif k == "if":
        st = self.static(n.kids[0])
        if st >= 0:
            # the static types decide the test (isinstance(x, str), x is None): only the branch
            # that runs is compiled
            self.static_reads(n.kids[0])
            self.stmts(n.kids[1].kids if st == 1 else n.kids[2].kids)
            return
        c = self.cond(n.kids[0])
        l1 = self.label()
        l2 = self.label()
        l3 = self.label()
        self.cbr(c, l1, l2)
        # the attribute paths the test narrows where it is false, made here, where it has just
        # read them; and what may change an attribute in one branch has not happened in the
        # other, but has after the if where that branch goes on (unions.py: path_undo)
        elsepaths: dict[str, str] = {}
        if len(self.preadn) > 0:
            self.narrows_paths(n.kids[0], False, elsepaths)
        pcall = self.pcall
        pmark = self.path_mark()
        self.branch += 1
        self.place(l1)
        pre = self.narrow_by(n.kids[0], True)
        self.stmts(n.kids[1].kids)
        yes = self.narrowed
        ygo = not self.term
        ykeys: list[str] = []
        yvals: list[int] = []
        self.path_undo(pmark, ykeys, yvals)
        ycall = self.pcall
        self.pcall = pcall
        self.br(l3)
        self.place(l2)
        self.narrowed = pre
        self.narrow_by(n.kids[0], False)
        for pk in elsepaths:
            self.narrowed[pk] = elsepaths[pk]
        self.stmts(n.kids[2].kids)
        ngo = not self.term
        self.branch -= 1
        self.place(l3)
        # after the if: what holds at the end of each branch that goes on
        if ygo and not ngo:
            self.narrowed = yes
            self.path_undo(pmark, [], [])
            self.pcall = ycall
        elif ygo and ngo and len(yes) + len(self.narrowed) > 0:
            self.narrowed = meet([yes, self.narrowed])
        if ygo:
            self.path_redo(ykeys, yvals)
            self.pcall = max(self.pcall, ycall)
        if not ygo and self.callable_guard(n, self.curfn) != "":
            self.curfn.nnp[self.callable_guard(n, self.curfn)] = True  # (its isinstance() tests are static)
    elif k == "while" and self.static(n.kids[0]) == 0:
        # a loop whose test is false from the start (while x: with x None): only its else block runs
        self.static_reads(n.kids[0])
        if n.kids[-1].s == "else":
            self.stmts(n.kids[-1].kids)
    elif (k == "while" or k == "for") and n.kids[-1].s == "else":
        # for/while ... else: break leaves the loop past the else block
        ek = self.elsekids
        eb = self.elsebrk
        self.elsekids = n.kids[2 if k == "for" else 1].kids
        self.elsebrk = self.label()
        self.elsebrks = []  # (a loop over () has no body to compile)
        lb = self.elsebrk
        if k == "for" and n.s == "async":
            self.async_for(n)  # (coroutines.py)
        elif k == "for":
            self.for_(n, [])
        else:
            self.lazy_while(n)
        self.elsekids = ek
        self.elsebrk = eb
        brks = self.elsebrks
        self.branch += 1
        self.stmts(n.kids[-1].kids)
        self.branch -= 1
        # after it: what holds at the end of the else block (if it goes on) and at each break
        if not self.term:
            brks.append(self.narrowed)
        if len(brks) > 0:
            self.narrowed = meet(brks)
        self.place(lb)
    elif k == "while":
        self.lazy_while(n)
    elif k == "for" and n.s == "async":
        self.async_for(n)  # (async for: coroutines.py)
    elif k == "for":
        self.for_(n, [])
    elif k == "return" and self.curfn.gen and not self.modlevel:
        self.gen_return(n)
    elif k == "return":
        if self.modlevel:
            self.err("'return' outside function")
        if len(n.kids) == 1 and n.kids[0].kind == "name" and n.kids[0].s == "NotImplemented" and not self.bound("NotImplemented") and self.may_decline(self.curfn):
            n = self.decline(n)
        if "?" in self.ret and self.qforward.get(self.curfn.ll, False) and len(n.kids) == 0:
            # Forwarding used to choose a concrete empty-result default at the
            # call. Preserve it when None needs a complete optional layout.
            self.adopt(empty_result_type(self.ret, self.curfn.rctx))
        if self.ret == "":
            # the first return of a template's function with a value decides what the function
            # returns; a return of None before it is lowered from what that decided
            v = self.retval(n.kids[0], "") if len(n.kids) > 0 else Val("null", "None")
            # (what a call of the function, made inside the value or before it, took it to return)
            used = self.curfn.ret if self.curfn.ll in self.retseen else ""
            if self.curfn.ret == "None" and v.t != "None":
                # Compiling the expression may have recursively called this
                # instance and fixed its old void ABI, including via another function.
                self.err(f"cannot infer what {short(self.curfn.name)}() returns: recursion already used None; annotate its return type")
            if self.curfn.ret == "bool" and v.t != "bool" and v.t != "None":
                # (a comparison method that calls itself before its first return: instance)
                self.err(f"cannot infer what {short(self.curfn.name)}() returns: recursion already used bool; annotate its return type")
            if "?" in v.t and self.qforward.get(self.curfn.ll, False) and self.returned_none():
                self.adopt(empty_result_type(v.t, self.curfn.rctx))
                v = Val(v.v, self.ret)
            if v.t != "None":
                t = v.t
                if self.optional(t) != t and self.optional(t) != "" and self.returned_none():
                    t = self.optional(t)  # after a return of None: T | None (before it calls itself)
                if used != "" and used != t and not self.rtmode and ("?" not in t or self.tv_self(self.curfn, self.curfn.ptypes) == used):
                    v = self.recursed(v, t, used)
                    t = used
                self.ret = t
                self.curfn.ret = t
                v = self.coerce(v, t)
            self.carried = v
            ended = self.leave(0)
            v = self.carried
            self.carried = Val("", "")
            if ended:
                pass  # (a finally block returned instead)
            elif v.t == "None":
                self.add(Ins("ret.none", "", ""))
            else:
                self.ret_(v)
        elif len(n.kids) == 0 and self.ret == "dyn":
            if not self.leave(0):
                self.ret_(Val(self.rtdata("pys_dyn_none_box"), "dyn"))  # (None, as a dynamic value: dynamic.py)
        elif len(n.kids) == 0 or (self.ret == "None" and n.kids[0].kind == "None"):
            if self.ret != "None" and self.curfn.infer and self.optional(self.ret) != self.ret and self.optional(self.ret) != "":
                self.reopt(self.optional(self.ret))  # a template's function returns T, and None: T | None
            if self.ret != "None" and not (self.curfn.infer and self.ret in self.classes) and not is_opt(self.ret):
                self.err(self.nonemix(self.curfn, self.ret) if self.curfn.infer else f"missing return value of type {self.ret}")
            if not self.leave(0):
                self.ret_(Val("null", self.ret))
        elif self.ret == "None":
            # return f() where f returns None
            v = self.expr(n.kids[0], "")
            if v.t != "None" and self.curfn.infer:
                self.err(self.nonemix(self.curfn, v.t))
            if v.t != "None":
                self.err(f"returning {v.t} from a function declared to return None" if self.retann else "returning a value from a function without a return annotation")
            if not self.leave(0):
                self.ret_(Val("null", "None"))
        else:
            # return x or o.x of a field, global or cell x: its reads make no snapshot of its object
            # where the caller only computes with the result (dyn_id_read). Not where a with block
            # or a finally block runs code between the read and the return (leave)
            returned = n.kids[0]
            self.fn.build.iddefer = not self.curfn.iters and (returned.kind == "name" or (returned.kind == "attr" and returned.kids[0].kind == "name")) and len(self.exits) == 0 and identity_abi(self.curfn) and numeric_identity(self.ret) and self.idhere()
            try:
                v = self.iter_ret(n.kids[0]) if self.curfn.iters else self.retval(n.kids[0], self.ret)
            finally:
                self.fn.build.iddefer = False
            if self.curfn.rguess != "" and v.t != self.curfn.rguess:
                # (a return of another type than an earlier pass guessed the function returns:
                # the guess declines, templates.py's instance, as an error would decline it)
                self.err(f"cannot infer what {short(self.curfn.name)}() returns: it calls itself before a return statement does; annotate its return type")
            if v.t == "None" and "?" in self.ret and self.qforward.get(self.curfn.ll, False):
                self.adopt(empty_result_type(self.ret, self.curfn.rctx))
            if "?" in self.ret and "?" not in v.t and same_kind(v.t, self.ret):
                self.adopt(v.t)  # (it returned an empty container without a type before)
            j = self.join(self.ret, v.t) if self.curfn.infer and v.t != self.ret else self.ret
            if j != self.ret and j != "" and is_opt(j):
                self.reopt(j)  # a template's function returns T and None (or T | None): T | None
            # (a promoting int, or an int | None, where it returns a union that holds a 64-bit int, as of
            # a bool and an int, is narrowed into it: coerce, bigints.py)
            if self.curfn.infer and v.t != self.ret and not (v.t == "None" and self.ret in self.classes) and not self.widens(v.t, self.ret) and not self.boxes(v.t, self.ret) and not (self.ret == "int+" and v.t == "int") and not ((v.t == "int+" or v.t == BIGOPT) and self.uboxes("int", self.ret)) and not (self.is_iface(self.ret) and self.iter_join(self.ret, v.t) == self.ret):
                if v.t == "None":
                    self.err(self.nonemix(self.curfn, self.ret))
                if v.t != "dyn" or not self.dyn_widen("", self.ret):  # (an Any value: compiled again returning Any)
                    was = self.join_at("return", f"{self.fnkey(self.curfn)}|return", self.ret)
                    src = self.joinsrc
                    self.joinsrc = n.kids[0]  # (a call's fresh result: see join_hint)
                    joined = self.join_hint(self.ret, v.t)  # (it returns both: their union, see join_hint)
                    self.joinsrc = src
                    self.join_at(was[0], was[1], was[2])
                    if not joined:
                        # (where literal arguments may choose which returns run: compiled again so,
                        # templates.py's selector_fail)
                        marks: dict[str, str] = {}
                        self.err(self.selector_fail(self.ret, v.t, marks), marks)
                    v = Val("undef", self.ret)
            if ann_site(self.ret) and ann_takes(self, self.ret, v.t) and ann_returns(self.curfn):
                # (-> float that returns an int, -> int or -> str that returns an enum member, as
                # CPython does: the return's join, see join_hint; a dataclass field's
                # default_factory returns what the field holds: the field's)
                if self.curfn.synthetic:
                    was = self.join_at("ann:field", self.field_key(self.classes[self.curfn.cls], self.curfn.name[:-8]), self.ret)
                else:
                    was = self.join_at("ann:return", f"return:{self.curfn.node.line}", self.ret)
                v = self.coerce(v, self.ret)
                self.join_at(was[0], was[1], was[2])
            else:
                v = self.coerce(v, self.ret, f"the value {short(self.curfn.name)}() returns ({typestr(self.ret)})" if is_opt(v.t) else "")
            self.carried = v  # (the value first: a finally block runs after it is computed)
            ended = self.leave(0)
            v = self.carried
            self.carried = Val("", "")
            if not ended:
                self.ret_(v)
        self.term = True
    elif k == "break" or k == "continue":
        if len(self.loops) == 0:
            self.err(f"'{k}' outside loop")
        self.leave(self.wdepth[-1])
        if k == "break" and not self.term:
            self.brks[-1].append(dict(self.narrowed))
        self.br(self.loops[-1].exit if k == "break" else self.loops[-1].step)
    elif k == "global":
        if self.rtmode:
            # module globals would be garbage collector roots that runtime mode does not register
            self.err("runtime.py's functions cannot use global variables")
        for nm in n.kids:
            self.gdecl[nm.s] = True
    elif k == "assert" and (self.static(n.kids[0]) == 0 or n.kids[0].kind == "False"):
        # an assertion that cannot hold (assert x is not None with x None, assert False): code
        # after it never runs
        self.static_reads(n.kids[0])
        self.assert_fails(n)
        self.term = True
    elif k == "assert" and self.static(n.kids[0]) == 1:
        self.static_reads(n.kids[0])
    elif k == "assert":
        l1 = self.label()
        l2 = self.label()
        self.cbr(self.cond(n.kids[0]), l2, l1)
        pcall = self.pcall  # (what its message does has not happened where the assertion holds: unions.py's path_undo)
        pmark = self.path_mark()
        self.place(l1)
        pre = self.narrowed
        self.narrowed = dict(pre)  # (what a := in the message binds is not bound where the assertion holds)
        self.branch += 1
        self.assert_fails(n)
        self.branch -= 1
        self.narrowed = pre
        self.path_undo(pmark, [], [])
        self.pcall = pcall
        self.place(l2)
        self.narrow_by(n.kids[0], True)
    elif k == "raise":
        self.raise_stmt(n)
    elif k == "try":
        self.try_(n)
    elif k == "del":
        for dt in n.kids:
            if dt.kind == "name":
                self.del_name(dt)
                continue
            if dt.kind == "attr" and self.dotted(dt) == "" and not (dt.kids[0].kind == "name" and dt.kids[0].s in self.classes and dt.kids[0].s not in self.ltype):
                o = self.expr(dt.kids[0], "")
                if self.is_prop(o.t, dt.s):
                    self.prop_store(o, dt.s, None)  # (del o.x of a property x: its deleter)
                    continue
                if o.t in self.classes and dt.s in self.classes[o.t].ftypes and self.frozen_store(o, dt.s, True):
                    continue
                self.err("del of an attribute is only supported for a property (which calls its deleter)")
            if dt.kind == "slice":
                bnd: list[str] = []
                gone: list[Val] = []
                o = self.slice_target(dt, bnd, "TypeError: 'NoneType' object does not support item deletion", None, None, gone)
                if len(gone) > 0:
                    self.slice_change(o, bnd, gone, None)  # (a bytearray's, or an Any value's by its box)
                    continue
                self.rt("pys_dyn_list_del_slice" if o.t == "dyn" else "pys_list_del_slice", "void", [f"ptr {o.v}", f"i64 {bnd[0]}", f"i64 {bnd[1]}", f"i64 {bnd[2]}"])
                continue
            if dt.kind == "index" and dt.kids[0].kind == "attr" and self.dotted(dt.kids[0]) == "os.environ":
                # del os.environ[name]: the variable unset, or KeyError
                name = self.coerce(self.expr(dt.kids[1], "str"), "str", "the name in del os.environ[...]")
                self.rt("pys_environ_del", "void", [f"ptr {name.v}"])
                continue
            o = self.bdecay(self.expr(dt.kids[0], ""), BDEL) if dt.kind == "index" else Val("", "")  # (builtin_bases.py)
            nodel = "TypeError: 'NoneType' object does not support item deletion"
            if o.t == "dyn":
                self.dyn_delitem(o, self.expr(dt.kids[1], "dyn"))  # (by its box's type: dynamic.py)
            elif is_list(unopt(o.t)):
                ix = self.ival(dt.kids[1], "", True, o, nodel, True)
                self.rt("pys_list_del", "void", [f"ptr {self.unwrap(o, nodel).v}", f"i64 {ix.v}"])
            elif is_dict(unopt(o.t)):
                # del d[k] looks k up as d[k] does (dkey): a key that may be None raises
                # KeyError: None (nonekey), and a bool deletes the int key it equals. A key
                # hashed by its class is hashed also where d is empty (pys_dict_del, as CPython's
                # del, unlike its d.pop(k)); other keys' hashes run no code. A dict of ints whose
                # values may be past 64 bits (dict_int) takes pys_dict_del too: it reads no value,
                # where pys_dict_pop reads a 64-bit one (NARROWED)
                kt = targs(unopt(o.t))[0]
                kval = self.expr(dt.kids[1], kt)
                if kt == "int" and kval.t == "dyn":
                    d = self.unwrap(o, nodel)
                    e = self.int_key_entry(d, kval, True)
                    self.rt("pys_dict_entry_del", "void", [f"ptr {d.v}", f"i64 {e}"])
                    continue
                if (kval.t == BIG or kval.t == BIGOPT) and self.dict_bigkey(unopt(o.t)):
                    # (a key past 64 bits: bigints.py)
                    d = self.unwrap(o, nodel)
                    kb = self.big_key(kval)
                    self.rt("pys_dict_big_del", "void", [f"ptr {d.v}", f"i64 {self.big_lo(kb).v}", f"ptr {self.big_hi(kb).v}"])
                    continue
                kx = self.dkey(kval, kt)
                key = self.to_slot(kx)
                o = self.unwrap(o, nodel)
                if bool_for_int(kval.t, kt):
                    self.bool_find(o.v, kval, key)
                fx = self.key_fx(kt)
                fn = "pys_dict_del" if "H" in fx or "A" in fx or self.dict_int(o.t) else "pys_dict_pop"
                self.nonekey(kx, "", fn, [f"ptr {o.v}", "i64 " + key], fx, kt)
            elif o.t in self.classes:
                # del o[k]: o.__delitem__(k)
                ik = self.expr(dt.kids[1], self.argtype(o.t, "__delitem__", 1, f"'{tname(o.t)}' object doesn't support item deletion"))
                self.notnone(o, nodel)
                if unopt(o.t) == BYTEARRAYC:
                    ik = self.big_index(ik, ik)  # (a bytearray's, as CPython's: bigints.py)
                self.protocol(o, "__delitem__", [ik])
            elif is_kw(o.t):
                self.err("changing **kwargs is not supported: copy it to a dict first (d = dict(kwargs))")
            else:
                self.err("only 'del list[i]' and 'del dict[key]' are supported")
    elif k == "with" and n.s == "async":
        self.async_with(n)  # (async with: coroutines.py)
    elif k == "with":
        # with open(p) as f: the file closes when the block is left, at its end or through
        # break, continue or return. An exception that leaves the block closes it too: it is
        # an unwind action while the block runs (a landing pad runs it, and so does an
        # exception that nothing catches), even in a program without a try statement
        n0 = len(self.exits)
        cm = False
        for i in range(len(n.kids) - 1):
            it = n.kids[i]
            if self.suppress_item(it.kids[0]):
                # with contextlib.suppress(A, B): ... is try: ... except (A, B): pass, as its
                # __exit__ returns True for an exception whose class derives from one of them
                if len(it.kids) == 2:
                    self.err("with suppress(...) as x: is not supported (x would be None, what its __enter__ returns)")
                rest = n.kids[i + 1 : -1]
                inner = [mk("with", "", n.line, rest + [n.kids[-1]])] if len(rest) > 0 else n.kids[-1].kids
                args = it.kids[0].kids[1:]
                if len(args) == 0:
                    self.stmts(inner)  # (suppress() suppresses nothing)
                else:
                    self.try_(mk("try", "", n.line, [mk("block", "", n.line, inner), mk("except", "", n.line, [mk("tuple", "", n.line, args) if len(args) > 1 else args[0], mk("block", "", n.line, [mk("pass", "", n.line, [])])])]))
                cm = True
                break
            v = self.expr(it.kids[0], "")
            if v.t in self.classes:
                # a context manager of a class of the program: the items after it, and the body,
                # are its block (with A() as a, B() as b: is with A() as a: with B() as b:)
                rest = n.kids[i + 1 : -1]
                self.with_cm(v, it, [mk("with", "", n.line, rest + [n.kids[-1]])] if len(rest) > 0 else n.kids[-1].kids)
                cm = True
                break
            if v.t != "file":
                self.err(f"'{tname(v.t)}' object does not support the context manager protocol ('with' takes files and objects of classes that define __enter__ and __exit__)")
            if not self.open_call(it.kids[0]):
                # (a file's __enter__ raises if it is closed)
                c = self.rt("pys_file_closed", "i64", [f"ptr {v.v}"])
                self.guard(self.num_cmp('!=', Val(c, "int"), Val('0', "int")).v, "ValueError: I/O operation on closed file.")
            if self.eh:
                self.rt("pys_unwind_file", "void", [f"ptr {v.v}"])
            if len(it.kids) == 2:
                self.assign(it.kids[1], v)
            self.exits.append(Exit("with", v.v, self.handler))
        if not cm:
            self.stmts(n.kids[-1].kids)
        if not self.term:
            self.line = n.line  # (closing its files is the with statement's, as CPython numbers its exit)
            self.leave(n0)
        self.exits = self.exits[:n0]
    elif k == "reduce":
        self.reduce_item(self.reds[n.s], n.kids[0])
    elif k == "anyall":
        hit = self.label()
        go = self.label()
        c = self.cond(n.kids[0])
        if n.s == "any":
            self.cbr(c, hit, go)
        else:
            self.cbr(c, go, hit)
        self.place(hit)
        self.mstore('bool', 'true' if n.s == 'any' else 'false', self.lcs[-1])
        self.br(self.loops[-1].exit)
        self.place(go)
    elif k == "compfor":
        # a comprehension's later for clause (gen_listcomp): a loop whose target is the
        # comprehension's. The names in kids[3] keep the variable an earlier clause binds them in
        # (and so its type: see store_name), the others are new ones. Where any() or all() (s) has
        # decided in it, the loop around it ends too
        own: list[str] = []
        names_in(n.kids[0], own)
        names: list[str] = []
        for tn in own:
            if tn not in n.kids[3].s.split() or tn not in self.ltype:
                names.append(tn)
        share = self.compshare
        self.compshare = {}
        for tn in share:
            if tn not in names:
                self.compshare[tn] = share[tn]
        for tn in own:
            if tn not in names:
                self.compshare[tn] = self.ltype[tn]
        if n.s == "async":
            self.async_for(n, names)  # (an async for clause: coroutines.py)
        else:
            self.for_(n, names)
        self.compshare = share
        if (n.s == "any" or n.s == "all") and not self.term:
            go = self.label()
            done = self.mload('bool', self.lcs[-1])
            if n.s == "any":
                self.cbr(done, self.loops[-1].exit, go)
            else:
                self.cbr(done, go, self.loops[-1].exit)
            self.place(go)
    elif k == "lcappend" and n.s == "dict":
        # {k: v for ...}: the key, then the value (as CPython evaluates them since 3.8), stored as
        # d[k] = v stores them; the first ones give the dict its type, unless one is expected
        kv = targs(self.lct[-1]) if self.lct[-1] != "" else ["", ""]
        kx = self.expr(n.kids[0].kids[0], kv[0], resultsoft=self.lcsoft[-1])
        vx = self.expr(n.kids[0].kids[1], kv[1], resultsoft=self.lcsoft[-1])
        if self.lct[-1] == "":
            kv = [self.none_items(kx.t) if is_tuple(kx.t) else kx.t, vx.t]
            if self.key_problem(kv[0]) != "":
                self.err(self.key_problem(kv[0]))
            self.lct[-1] = self.ctype("dict", kv)
            if self.lct[-1] == "dict[dyn,dyn]":
                kv = ["dyn", "dyn"]  # (where the values are Any values or containers: ctype)
            elif BIG in kv[0] or BIG in kv[1]:
                kv = targs(self.lct[-1])  # (a promoting int is an int there, ctype's, which dict_store keeps past 64 bits)
        kc = self.key_coerce(kx, kv[0])
        self.dict_put(Val(self.lcs[-1], self.ctype("dict", kv)), kc, self.key_slot(kc), self.list_hold(vx, kv[1]), kv)  # (a tuple of ints: held, bigints.py)
    elif k == "lcappend":
        et = self.lct[-1]
        v = self.expr(n.kids[0], et, resultsoft=self.lcsoft[-1])
        if et == "":
            self.lct[-1] = self.none_items(v.t) if n.s == "set" and is_tuple(v.t) else v.t
            if n.s != "set" and n.s != "discard" and self.ctype("list", [v.t]) == "list[dyn]":
                self.lct[-1] = "dyn"  # (where the items are Any values or containers: ctype)
            et = self.lct[-1]
            if n.s == "set" and self.elem_problem(et) != "":
                self.err(self.elem_problem(et))
        if n.s == "set":
            self.set_store(self.lcs[-1], self.set_coerce(v, et), et)
        elif n.s == "discard":
            self.sdiscard(f"ptr {self.lcs[-1]}", v, et)
        else:
            self.list_store(Val(self.lcs[-1], self.ctype("list", [et])), self.list_hold(v, et), "append")
    elif k == "newtype" or k == "aliasvalue":
        # (where program left out N = NewType("N", T), or an assigned type alias that reads a
        # module's attribute: CPython evaluates T, or the value, there)
        self.ann_reads(self.alias_value(n.s))
        if k == "newtype" and n.s in self.gflag:
            self.mstore('bool', 'true', f'@g.{n.s}.def')  # (N = NewType(...) has run: see call)
    elif k == "defaults" or k == "cdefaults":
        if k == "defaults":
            self.decorators(self.funcs[n.s].node, self.funcs[n.s].node.kids[3:] if self.curfn.mod != "" else [], {})
            self.hoist(self.funcs[n.s])
            self.def_ann_reads(self.funcs[n.s].node)  # (after its defaults, as CPython evaluates them)
            ef = self.funcs[n.s]
            if ef.extern and not self.rtmode and ef.mod not in GLUE:
                # @ffi.extern looks its C function up when the def runs, as ctypes.CDLL does (cextern)
                xs = ef.ll[1:]
                self.rt("pys_c_bind", "void", [f"ptr @ffi.fp.{xs}", f"ptr @ffi.lib.{xs}", f"ptr @ffi.sym.{xs}"])
        else:
            self.modchk(n)  # (CPython reads its identity decorators before its body runs: Loader.identity_decos)
            base_bound(self, n)
            self.hoist_class(self.classes[n.s])
        if n.s in self.gflag and (k != "cdefaults" or "." not in n.s[n.s.rfind("$") + 1 :] or local_class(n.s)):
            self.mstore('bool', 'true', f'@g.{n.s}.def')
        if k == "cdefaults":
            nested_bound(self, n.s)
    elif k == "lclass":
        self.left_out(self.cnodes[n.line], self.unsupported[n.s])
        nested_bound(self, n.s)
    elif k == "import":
        for a in n.kids:
            self.aliases[a.s] = a.kids[0].s
    elif k == "uimport":
        for x in n.kids:
            if x.kind == "guard":
                # an optional import of a module whose code raises ImportError: it returns there
                self.mstore('bool', 'true', f'@init.{x.s}$guard')
                self.add(Ins("init", "", x.s))
                self.mstore('bool', 'false', f'@init.{x.s}$guard')
            else:
                self.add(Ins("init", "", x.s))
    elif k == "ready":
        # name = m.C, an alias of class m.C (Loader.late_aliases): its read of m.C, as CPython's
        # assignment does, which raises AttributeError where m's code has not bound C yet
        self.class_ready(n.kids[-1])
    elif k == "bound":
        # An import or alias assignment binds these names only after its source read succeeds.
        self.modchk(n)
        for source in n.kids:
            self.stmt(source)
        for bn in n.s.split():
            self.mstore('bool', 'true', self.imp_flag(bn, self.modlevel))
    elif k == "def" and (n.s in self.decorated if self.modlevel else self.applies(n, False, self.scope_names())):
        self.store_name(n.s, self.decorate(n))  # (its name binds what its decorators give)
    elif k == "def" and not self.modlevel:
        self.store_name(n.s, self.closure(n))  # (a def inside a function: a closure)
    elif k == "nonlocal":
        # the variables a closure takes: its cells hold them (see closure)
        caps = self.closures[self.curfn.clo].caps if self.curfn.clo >= 0 else []
        for x in n.kids:
            if x.s not in caps:
                self.err(f"nonlocal '{x.s}' is not supported here: the function around it does not bind it where this function is defined")
    elif k == "def" or k == "class" or k == "subclass":
        if self.modlevel:
            self.err(f"a {'class' if k == 'subclass' else k} statement inside a block of a module's code (if, try, for, while, with) is not supported: only at its top level")
        why = LOCALWHY.get(n.line, "")
        self.err("a class inside a function is not supported" + (": " + why if why != "" else ""))
    elif k == "badimport":
        self.err(n.s)
    elif k == "match":
        # (one that patterns.lower_matches left as it is: its first pattern outside the
        # bounded lowering)
        bad = unsupported_match(n)
        if bad is not None:
            self.line = bad.line
            self.err(unsupported_reason(bad))
        self.err(UNSUPPORTED[k])
    elif k in UNSUPPORTED:
        self.err(UNSUPPORTED[k])
    elif k != "pass":
        self.err(f"unsupported statement '{k}'")

def gen_nonemix(self, f: FnInfo, t: str) -> str:
    # why template f, which returns None and a t, cannot return t | None
    if "?" in t:
        k = tname(t)
        return f"{short(f.name)}() returns None and an empty {k} whose items' type it does not show; annotate its return type (-> {k}[{'T' if k == 'list' else 'K, V'}] | None)"
    return f"{short(f.name)}() returns both None and {typestr(t)}, and None/Optional is only supported for {OPTTYPES}"

def gen_recursed(self, v: Val, t: str, used: str) -> Val:
    # the first return with a value of a template's function, v as a t, where a call of the
    # function made before that value was returned already took it to return used (templates.py's
    # instance: the annotation, in an instance whose argument is an int for a float parameter, a
    # member or a container subclass; or what the receiver's class binds its generic class's type
    # variable to, tv_self). The code of that call reads a used, so no return may give it
    # another type: v as a used where the class's binding takes it as it is or boxed, as an
    # annotation would; else the next pass compiles the function with t, as if annotated, before
    # any call reads what it returns (a join's hint: see join_hint), and this return is dropped
    if used == self.tv_self(self.curfn, self.curfn.ptypes) and (self.widens(t, used) or self.boxes(t, used) or ("?" in t and same_kind(t, used))):
        return self.coerce(v, used)
    if self.last_pass() or "?" in t or "?" in used:
        self.err(f"cannot infer what {short(self.curfn.name)}() returns: recursion already used {typestr(used)}, and it returns {typestr(t)}; annotate its return type")
    key = f"{self.fnkey(self.curfn)}|return"
    if key not in self.newhints:
        self.newhints[key] = t
    return Val("undef", used)

def gen_reopt(self, t: str) -> None:
    # the template's function being compiled, which returned a T, returns None too: T | None
    if self.curfn.ll in self.retseen:
        self.err(f"cannot infer what {short(self.curfn.name)}() returns: it calls itself before a return of None shows that it returns {typestr(t)}; annotate its return type")
    if is_sopt(t) or self.reboxes(self.ret, t) or narrows(self.ret, t):
        # its returns of an int so far return its box: each gets one before its ret. A tuple of a
        # promoting int is narrowed into the 64-bit T | None (gen_ctype), whose test raises
        # OverflowError (big_narrow) and adds blocks
        for b in list(self.fn.blocks):
            if len(b.code) > 0 and b.code[-1].op == "ret" and len(b.code[-1].a) == 1 and b.code[-1].a[0].t != t:
                r = b.code[-1]  # (which a narrowing's test moves to the block it ends in: convert_in)
                r.a = [self.convert_in(r.a[0], t, b)]
    self.ret = t
    self.curfn.ret = t

def gen_del_name(self, n: Node) -> None:
    # del x: x is unbound afterwards. Reads that may follow test its "is assigned" flag
    # (definite assignment marks them), so clearing the flag is all it takes.
    name = n.s
    if name in self.unsupported:
        return  # a class of an imported module that is never compiled
    if name not in self.ltype and (name in self.funcs or name in self.classes or name in self.aliases):
        # (a function's local hides the module's function, class or import of that name)
        self.err(f"del of '{name}' is not supported: only variables can be deleted")
    if not self.modlevel and self.is_global(name):
        self.err(f"del of the global '{name}' in a function is not supported")
    if owner(name) != self.curfn.mod:
        self.err(f"del of module {owner(name)}'s attribute '{short(name)}' is not supported")
    if name in self.constflags and self.is_global(name):
        lit = self.constflags[name]
        self.err(f"del of '{owner(name)}.{short(name)}' is not supported: its module assigns it {lit} once, so its tests of it are decided at compile time")
    self.nonecmp = True  # (a local only None was assigned to may be deleted)
    self.read(n)  # del of a name that is not bound raises as its read does
    self.nonecmp = False
    self.narrowed.pop(name, "")
    self.narrowed.pop(HELD + name, "")
    if name in self.ltype and self.lflag.get(name, "") == self.fn.build.delflags.get(name, "-"):
        self.mem_store(Val(self.lflag[name], "&bool"), Val("false", "bool"))  # (its cell's flag)
    elif name in self.ltype and name in self.lflag:
        self.mstore('bool', 'false', self.lflag[name])
    elif name not in self.ltype and name in self.gflag:
        self.mstore('bool', 'false', f'@g.{name}.def')
    self.unkept(name)

def gen_augassign(self, n: Node) -> None:
    t = n.kids[0]
    op = n.s
    if t.kind == "name" and op == "+" and is_list(self.rtype(t.s)) and "?" in self.qtype(t.s):
        # xs += [...] on an empty list without a type
        self.allowq = True
        cur = self.read(t)
        self.allowq = False
        v = self.expr(n.kids[1], "")
        if not is_list(v.t):
            self.err(f"cannot extend a list with {v.t}")
        nones = NONE_ITEM in cur.t
        self.refine(t.s, v.t)
        if nones:
            self.none_extend(t.s)
        self.rt("pys_list_extend", "void", [f"ptr {cur.v}", f"ptr {v.v}"])
        self.store_name(t.s, Val(cur.v, self.qtype(t.s)))  # (the right operand may have rebound the name; a list of None's items are optional)
    elif t.kind == "name" and op == "|" and is_set(self.rtype(t.s)) and "?" in self.qtype(t.s):
        # s |= t on an empty set without a type
        self.allowq = True
        cur = self.read(t)
        self.allowq = False
        v = self.expr(n.kids[1], "")
        if not is_set(v.t):
            self.err(f"unsupported operand type(s) for |=: 'set' and '{tname(v.t)}'")
        self.refine(t.s, self.ctype("set", [selem(v.t)]))
        self.rt("pys_set_update", "void", [f"ptr {cur.v}", f"ptr {v.v}"], self.key_fx(selem(self.qtype(t.s))))
        self.store_name(t.s, Val(cur.v, self.qtype(t.s)))
    elif t.kind == "name" and op == "+" and self.owns(t.s):
        self.str_append(t, n.kids[1], "+=")
    elif t.kind == "name" and op == "+" and items_join_extend(self, t, n.kids[1]):
        return  # (xs += [2.5] of a variable's own list of ints: a join drops it, items_join_extend)
    elif t.kind == "name":
        fn = self.fn
        held = fn.build.scalar_reads
        scalar = (len(self.gidbox) > 0 or len(self.idbox) > 0) and op in ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"] and self.scalar_read_value(t) and self.scalar_read_value(n.kids[1])
        if scalar and (op != "%" or short_modulus(n.kids[1])):
            fn.build.scalar_reads = True  # (x %= m may keep x's object: expressions.mod_identity)
        quiet = fn.build.idquiet
        try:
            cur = self.read(t)
            if scalar:
                fn.build.scalar_reads = True
            if self.idhere() and op in ARITH_OPS and n.kids[1].kind == "call" and self.scalar_read_value(t):
                fn.build.idquiet = n.kids[1]  # (x op= f() of a number x: only op reads f's number)
            value = self.inplace(op, cur, n.kids[1])
        finally:
            fn.build.scalar_reads = held
            fn.build.idquiet = quiet
        self.store_name(t.s, value)
    elif t.kind == "attr" and self.dotted(t) != "":
        self.err(f"assigning to {self.dotted(t)} is not supported; change its value in place")
    elif t.kind == "attr" and t.kids[0].kind == "name" and t.kids[0].s in self.classes and t.kids[0].s not in self.ltype:
        # C.x op= v: the class variable's value, then the new one stored back
        ci = self.cvar(t.kids[0], t.s)
        self.class_store(ci, t.s, self.inplace(op, self.class_attr(t.kids[0], t.s), n.kids[1]))
    elif t.kind == "attr":
        o = self.expr(t.kids[0], "")
        if self.reference_union(o.t) or (self.rolex != o.v and self.role_field(o.t, t.s)):
            target = mk("attr", t.s, t.line, [self.vnode(o)])
            self.assign(target, self.inplace(op, self.expr(target, ""), n.kids[1]))
            return
        if o.t == "dyn":
            self.dyn_setattr(o, t.s, self.inplace(op, self.dyn_getattr(o, t.s), n.kids[1]))  # (dynamic.py)
            return
        if self.is_prop(o.t, t.s):
            # o.x op= v of a property x: its getter, then its setter
            self.prop_store(o, t.s, self.inplace(op, self.method_value(o, t.s), n.kids[1]))
            return
        self.glue_field(o, t.s)
        p = self.field(o, t.s, False)
        self.frozen(o.t, t.s)
        fn = self.fn
        held = fn.build.scalar_reads
        scalar = not held and self.idhere() and op in ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"] and self.plain_field(t) in ["int", "float", "bool"] and self.scalar_read_value(n.kids[1])
        if scalar and (op != "%" or short_modulus(n.kids[1])):
            # o.f op= v of a plain numeric field: as for a local (above), the old object
            # is an arithmetic operand only, and the store keeps the result's provenance
            fn.build.scalar_reads = True
        quiet = fn.build.idquiet
        try:
            cur = self.getfield(o, p, t.s)
            if scalar:
                fn.build.scalar_reads = True
            ci = self.classes[o.t]
            if ci.slotlimit and t.s not in ci.slots:
                self.err(f"field '{t.s}' is outside __slots__ of '{short(ci.name)}'")
            if t.s == "__slots__" and t.s not in ci.fpos:
                self.err("rebinding __slots__ through an instance is not supported")
            if self.idhere() and op in ARITH_OPS and n.kids[1].kind == "call" and self.plain_field(t) in ["int", "float", "bool"]:
                fn.build.idquiet = n.kids[1]  # (o.f op= g() of a numeric field: as for a local, above)
            nv = self.inplace(op, cur, n.kids[1])
        finally:
            fn.build.scalar_reads = held
            fn.build.idquiet = quiet
        if not self.frozen_store(o, t.s):
            self.setfield(o, p, t.s, nv)
    elif t.kind == "slice":
        # xs[a:b] op= v: the slice (a new list, which += extends and *= repeats) stored back
        bnd: list[str] = []
        raw: list[str] = []
        values: list[Val] = []
        taken: list[Val] = []
        o = self.slice_target(t, bnd, "TypeError: 'NoneType' object is not subscriptable", raw, values, taken)
        if len(taken) > 0:
            # a bytearray's: the slice, a new bytearray that op changes, stored back by the same bounds
            self.protocol(o, "_setslice", taken + [self.inplace(op, self.protocol(o, "_getslice", taken), n.kids[1])])
            return
        if o.t == "dyn":
            cur = Val(self.rt("pys_dyn_list_slice", "ptr", [f"ptr {o.v}", f"i64 {bnd[0]}", f"i64 {bnd[1]}", f"i64 {bnd[2]}"]), "dyn")
            value = self.inplace(op, cur, n.kids[1])
            self.rt("pys_dyn_list_check", "void", [f"ptr {o.v}", "i64 1"])
            self.slice_dyn(raw, values)
            self.slice_store(o, raw, value)
            return
        av = [f"ptr {o.v}", f"i64 {bnd[0]}", f"i64 {bnd[1]}"]
        if bnd[2] != "1":
            av.append(f"i64 {bnd[2]}")
        cur = Val(self.rt("pys_list_slice" if bnd[2] == "1" else "pys_list_slice_step", "ptr", av), o.t)
        value = self.inplace(op, cur, n.kids[1])
        again = [raw[j] if raw[j].startswith("?") and values[int(raw[j][1:])].t != "dyn" else bnd[j] for j in range(3)]
        if again[0].startswith("?") or again[1].startswith("?") or again[2].startswith("?"):
            # (a bound that is an object: CPython's store asks it for its __index__() again,
            # after the right operand has run)
            self.slice_dyn(again, values)
        self.slice_store(o, again, value)
    elif t.kind == "index":
        o = self.expr(t.kids[0], "")
        o = bborrow(self, o, BITEM + BSTORE)
        sub = "TypeError: 'NoneType' object is not subscriptable"
        if self.bkind(o.t) == "dict" and "__missing__" in self.classes[o.t].methods and self.bdecays(o.t, BITEM + BSTORE):
            # o[k] op= v where o's class derives from dict and defines __missing__: o[k] as
            # bmissing reads it, k evaluated once, then dict's own store of k (builtin_bases.py)
            kn = self.vnode(self.expr(t.kids[1], targs(unopt(self.bview(o).t))[0]))
            cur = self.bmissing(o, kn)
            self.assign(mk("index", "", t.line, [self.vnode(o), kn]), self.inplace(op, cur, n.kids[1]))
            return
        if self.bdecays(o.t, BITEM + BSTORE):
            o = self.bview(o)  # (o[k] op= v of the builtin container its class derives from: builtin_bases.py)
        if o.t == "dyn":
            k = self.dyn_box(self.expr(t.kids[1], "dyn"))  # (o[k] op= v, k evaluated once: dynamic.py)
            self.dyn_setitem(o, k, self.inplace(op, self.dyn_getitem(o, k), n.kids[1]))
            return
        if self.value_union(self.rec_type(o.t)):
            # (o[k] op= v through a closed value union's value: o and k are evaluated once,
            # and the item is read and stored back by the member the tag names, unions.py)
            target = mk("index", "", t.line, [self.vnode(o), self.vnode(self.expr(t.kids[1], ""))])
            self.assign(target, self.inplace(op, self.expr(target, ""), n.kids[1]))
            return
        if is_list(unopt(o.t)):
            et = elem(unopt(o.t))
            ix = self.expr(t.kids[1], "int")
            indexed = ix.t == "dyn" or (ix.t in self.classes and "__index__" in self.classes[ix.t].methods)
            noindex = "TypeError: list indices must be integers or slices, not NoneType"
            if indexed or ix.t == BIG:
                o = self.unwrap(o, sub)
            # (past 64 bits, where ints promote, CPython's IndexError: big_index)
            got = self.dyn_index(ix, noindex, True) if ix.t == "dyn" else self.index_of(ix, noindex)
            i = self.coerce(self.as_int(self.big_index(got, ix)), "int")
            o = self.unwrap(o, sub)
            cur = self.list_item(o, i)
            nv = self.inplace(op, cur, n.kids[1])
            if items_join_wanted(self, t.kids[0], o.t, nv.t):
                return  # (xs[i] += 0.5 of a variable's own list of ints: a join drops the store)
            r = self.list_hold(nv, et)
            if indexed:
                # (an object: CPython's store asks it for its __index__() again)
                got = self.dyn_index(ix, noindex, True) if ix.t == "dyn" else self.index_of(ix, noindex)
                i = self.coerce(self.as_int(self.big_index(got, ix)), "int")
            self.list_store(o, r, "set", i.v)
        elif is_dict(unopt(o.t)):
            # d[k] op= v stores k where d[k] has found it: k is looked up as d[k] does (dkey),
            # so a key that may be None raises KeyError: None, past which it is a key of d's
            # type; a bool where the keys are ints finds the int key it equals (bool_find), whose
            # value it sets, unless the right operand may change a dict or run code of the
            # program: where it deletes k, CPython adds k as the bool it is (store_key rejects it)
            kv = targs(unopt(o.t))
            kval = self.expr(t.kids[1], kv[0])
            if kv[0] == "int" and kval.t == "dyn":
                kval = self.key_coerce(kval, "int")
            if (kval.t == BIG or kval.t == BIGOPT) and self.dict_bigkey(unopt(o.t)):
                # a key past 64 bits (bigints.py): its entry for d[k], and again for the store, which
                # the right operand may have moved or deleted
                o = self.unwrap(o, sub)
                kb = self.big_key(kval)
                cur = self.dict_value(o, self.big_key_entry(o, kb, "pys_dict_big_entry"))
                self.dict_put(o, kb, "", self.list_hold(self.inplace(op, cur, n.kids[1]), kv[1]), kv)
                return
            kx = self.dkey(kval, kv[0])
            nk = none_key(kv[0])  # (keys that may be None: None is looked up as any key)
            key = "" if is_opt(kx.t) and not nk else self.to_slot(kx)
            o = self.unwrap(o, sub)
            if bool_for_int(kval.t, kv[0]):
                e = self.bool_find(o.v, kval, key)
                cur = self.dict_value(o, e)  # (an int past 64 bits, a tuple of ints: bigints.py)
                b0 = self.blk
                x0 = len(b0.code)
                n0 = len(self.fn.blocks)
                r = self.list_hold(self.inplace(op, cur, n.kids[1]), kv[1])
                if self.may_change(b0, x0, n0):
                    self.store_key(kval, kv[0])  # (rejected)
                self.dict_store(o.v, "", r, kv, e)
                return
            if is_opt(kx.t) and not nk:
                self.guard(self.ptr_cmp('==', kx, Val('null', 'None')).v, "KeyError: None")
                key = self.to_slot(self.deref(kx))  # (a key of d's type, as its store takes it: an int key is the int its box holds)
            self.bytes_lookup(kx, kv[0], "pys_dict_has", [f"ptr {o.v}", f"i64 {key}"], self.key_fx(kv[0]))  # (a bytes key's KeyError: exceptions.py)
            if self.dict_int(o.t):
                cur = self.big_dict_value(o, self.rt("pys_dict_entry", "i64", [f"ptr {o.v}", f"i64 {key}"], self.key_fx(kv[0])))
            else:
                cur = self.held_value(self.from_slot(self.rt("pys_dict_getitem", "i64", [f"ptr {o.v}", f"i64 {key}"], self.key_fx(kv[0])), kv[1]))  # (a tuple of ints: bigints.held)
            nv = self.inplace(op, cur, n.kids[1])
            if items_join_wanted(self, t.kids[0], o.t, nv.t):
                return  # (d[k] += 0.5 of a variable's own dict of ints: a join drops the store)
            r = self.list_hold(nv, kv[1])
            self.dict_store(o.v, key, r, kv)
        elif o.t in self.classes:
            # o[k] op= v: o.__setitem__(k, o.__getitem__(k) op v), k evaluated once (a tuple
            # display k in the frame where both only read it: stack_key)
            keyt = self.argtype(o.t, "__getitem__", 1, f"'{tname(o.t)}' object is not subscriptable")
            if self.lookup_key(t.kids[1]) and self.stack_key(o.t, ["__getitem__", "__setitem__"]):
                self.stkkey = t.kids[1]
            ik = self.expr(t.kids[1], keyt)
            self.stkkey = self.nokey
            self.argtype(o.t, "__setitem__", 1, f"'{tname(o.t)}' object does not support item assignment")
            self.notnone(o, sub)
            if unopt(o.t) == BYTEARRAYC:
                ik = self.big_index(ik, ik)  # (a bytearray's, as CPython's: bigints.py)
            cur = self.protocol(o, "__getitem__", [ik])
            r = self.inplace(op, cur, n.kids[1])
            if unopt(o.t) == BYTEARRAYC and r.t == BIG:
                r = self.big_byte(r)
            self.protocol(o, "__setitem__", [ik, r])
        elif is_kw(o.t):
            self.err("changing **kwargs is not supported: copy it to a dict first (d = dict(kwargs))")
        else:
            self.err(f"'{o.t}' does not support item assignment")
    else:
        self.err("invalid target for augmented assignment")

def gen_owns(self, name: str) -> bool:
    # does str_append compile an append to name here: a str local with an owned flag
    return name in self.owned and self.ltype.get(name, "") == "str" and name not in self.compvars

def gen_str_append(self, t: Node, rhs: Node, shown: str) -> None:
    # t += rhs, or t = t + rhs (shown ""), of a str local t that has an owned flag (owns). The
    # flag is 1 where t holds a str that an append made and that nothing else holds, which
    # pys_str_iadd then writes in place while its memory has room: every other read of t clears
    # it before it loads t (load_name), as what reads t may keep its str (in a list, a field, a
    # variable), and so does every other store (store_name). The flag is loaded once rhs has
    # run, as rhs may read t (t += t copies t). A str is hashed only through a read, so an owned
    # one's dict_hash is still 0
    self.appending = True
    cur = self.read(t)
    self.appending = False
    b = self.expr(rhs, "str")
    own = Val(self.owned[t.s], "&int")
    if b.t != "str":
        self.mem_store(own, Val("0", "int"))  # (an optional str, or an error: arith's +, a read of cur as any other)
        self.store_name(t.s, self.arith("+", cur, b, shown))
        return
    r = self.rt("pys_str_iadd", "ptr", [f"ptr {cur.v}", f"ptr {b.v}", f"i64 {self.mem_load(own).v}"])
    self.store_name(t.s, Val(r, "str"))
    self.mem_store(own, Val("1", "int"))

def gen_may_change(self, b0: Blk, x0: int, n0: int) -> bool:
    # may an op built since position x0 of block b0, or in a block placed after the first n0
    # of the function, change a dict (wD, or wB as specs.OPTW takes it) or run code of the program
    # (U; every call, whose callee's effects are not known yet)
    bad = FXBIT["wD"] | FXBIT["wB"] | FXBIT["U"]
    for i in b0.code[x0:]:
        if self.opfx(i, self.fn.fa) & bad != 0:
            return True
    for b in self.fn.blocks[n0:]:
        for i in b.code:
            if self.opfx(i, self.fn.fa) & bad != 0:
                return True
    return False

def gen_inplace(self, op: str, cur: Val, rhs: Node) -> Val:
    # the new value of cur op= rhs: lists change in place (+= extends, *= repeats), objects
    # use __iadd__ & co when they define them, anything else is cur op rhs
    if cur.t == "dyn":
        return self.dyn_arith(op, cur, self.expr(rhs, "dyn"), True)  # (in place where its box's type is: dynamic.py)
    if is_list(self.bbase(cur.t)) and ((op == "+" and "__iadd__" not in self.classes[cur.t].methods) or (op == "*" and "__imul__" not in self.classes[cur.t].methods)):
        # o += xs, o *= n of a class deriving from list: list's own, in place, and o stays the
        # object it is (builtin_bases.py)
        if op == "+":
            self.bfill(cur.t, "extend", [rhs])
        gen_inplace(self, op, self.bview(cur), rhs)
        return cur
    if is_dict(self.bbase(cur.t)) and op == "|" and "__ior__" not in self.classes[cur.t].methods:
        # o |= m of a class deriving from dict: dict's own update, and o stays the object it is
        self.bfill(cur.t, "update", [rhs])
        gen_inplace(self, op, self.bview(cur), rhs)
        return cur
    kind = self.bkind(cur.t)
    if bset(kind) and op in ["|", "&", "-", "^"] and "__i" + DUNDER[op][2:] not in self.classes[cur.t].methods:
        if kind == "set":
            # o |= t, o &= t, o -= t, o ^= t of a class deriving from set: set's own, in place,
            # and o stays the object it is
            if op == "|":
                self.bfill(cur.t, "update", [rhs])
            gen_inplace(self, op, self.bview(cur), rhs)
            return cur
        if DUNDER[op] not in self.classes[cur.t].methods:
            # (frozenset has no in-place operators: CPython rebinds o to o op t, a new frozenset)
            self.err(f"{op}= on an object of {short(cur.t)}, which derives from frozenset, is not supported: CPython rebinds the variable to a new frozenset, which is no {short(cur.t)}; write y = x {op} t")
    family = bfamily(self, cur.t)
    if (is_list(family) and (op == "+" or op == "*")) or (is_dict(family) and op == "|"):
        # o += xs, o *= n, o |= m of a builtin family's union (a plain list or dict, or an object
        # of a class deriving from it): the payload they share changes in place, as list's and
        # dict's own in-place methods change it, and o stays the object it is (#2119, #2110).
        # A member that overrides the method keeps cur op rhs below (bborrow returns cur), and so
        # does a right operand that the payload's own method may not read as CPython's does (the
        # union's arms then take it: union_arithmetic.py). One of the same family, a union or an
        # object of a class deriving from the builtin type that leaves the iteration list.extend
        # or dict.update reads to it (o += o, m |= m), lends its payload too
        want = self.dry(rhs, family)
        rt = unopt(want)
        reads = ["__iter__", "__len__"] if is_list(family) else ["__iter__"]
        lends = op != "*" and (bfamily(self, rt) == family or (not is_opt(want) and self.bkind(rt) != "" and self.bbase(rt) == family)) and not boverrides(self, rt, reads)
        pairs = is_dict(family) and rt == "list[tuple[" + ",".join(targs(family)) + "]]"  # (update's other form)
        if lends or rt == family or pairs or (op == "*" and rt in ["int", "bool"]):
            payload = bborrow(self, cur, ["__i" + DUNDER[op][2:]])
            if payload is not cur:
                if lends:
                    b = self.expr(rhs, family)
                    rhs = self.vnode(bborrow(self, b, reads) if is_union(unopt(b.t)) else self.bview(b))
                gen_inplace(self, op, payload, rhs)
                return cur
    if is_list(unopt(cur.t)) and op == "+":
        b = self.expr(rhs, cur.t)
        if is_opt(cur.t) or is_opt(b.t):
            self.none_operands(op, cur, b, "+=")
            cur = Val(cur.v, unopt(cur.t))
            b = Val(b.v, unopt(b.t))
        if b.t == "dyn" and cur.t in ["list[int]", "list[dyn]"]:
            # Consume the iterable through the checked list boundary. Unboxing the
            # source as the receiver layout would reject a boxed list or tuple.
            return self.coerce(self.dyn_arith(op, cur, b, True), cur.t)
        if is_list(b.t) and b.t != cur.t and self.widens_items(b.t, cur.t):
            b = Val(b.v, cur.t)  # (as extend: the items are copied)
        self.rt("pys_list_extend", "void", [f"ptr {cur.v}", f"ptr {self.coerce(b, cur.t).v}"])
        return cur
    if is_list(unopt(cur.t)) and op == "*":
        b = self.as_int(self.expr(rhs, 'int'))
        if is_opt(cur.t):
            self.none_operands(op, cur, b, "*=")
            cur = Val(cur.v, unopt(cur.t))
        self.rt("pys_list_imul", "void", [f"ptr {cur.v}", f"i64 {self.coerce(b, 'int').v}"])
        return cur
    if is_aset(unopt(cur.t)) and (op == "|" or op == "&" or op == "-" or op == "^"):
        self.err(f"{op}= on an AbstractSet value is not supported: it changes a set in place and rebinds a frozenset, and the value is either; write x = x {op} y")
    if is_set(unopt(cur.t)) and not is_fset(unopt(cur.t)) and (op == "|" or op == "&" or op == "-" or op == "^"):
        # s |= t, s &= t, s -= t, s ^= t of a set t: s changes in place (a frozenset s is
        # rebound to s op t, as CPython's has no in-place operators)
        b = self.expr(rhs, unopt(cur.t))
        if bset(self.bkind(b.t)):
            b = self.bview(b)  # (an object of a class deriving from set or frozenset: its table, which CPython's set_ior reads)
        if b.t == "dyn" and cur.t == "set[dyn]":
            # (an Any value: the in-place operator of the set's box, which changes this set where b
            # holds a set or a frozenset, and raises CPython's TypeError for any other value)
            return self.coerce(self.dyn_arith(op, cur, b, True), cur.t)
        if b.t == EMPTYFS:
            b = self.coerce(b, self.ctype("frozenset", [selem(unopt(cur.t))]))  # (frozenset() that nothing typed)
        if is_opt(cur.t) or is_opt(b.t):
            self.none_operands(op, cur, b, op + "=")
            cur = Val(cur.v, unopt(cur.t))
            b = Val(b.v, unopt(b.t))
        if not is_set(b.t):
            self.err(f"unsupported operand type(s) for {op}=: '{tname(cur.t)}' and '{tname(b.t)}'")
        et = selem(cur.t)
        it = selem(b.t)
        if self.wider(it, et) != et:
            # s &= t and s -= t only look t's elements up in s, or discard them from it: t's may
            # also be None where those of s are not, and are then taken without it (set_some)
            if (op == "&" or op == "-") and none_key(it) and not none_key(et) and et not in self.classes and (it == "None" or (self.wider(it, et) == it and unopt(it) == et)):
                b = self.set_some(b)
            else:
                self.err(f"unsupported operand types for {op}=: {typestr(cur.t)} and {typestr(b.t)} (a set holds elements of one type)")
        elif it != et and (none_key(it) or none_key(et)):
            b = self.set_rekind(b, et)  # (a set[str] for a set[str | None]: a table of its kind)
        kx = self.key_fx(selem(cur.t)) + self.key_fx(selem(b.t))
        if op == "&":
            self.rt("pys_set_assign", "void", [f"ptr {cur.v}", f"ptr {self.rt('pys_set_and', 'ptr', [f'ptr {cur.v}', f'ptr {b.v}'], kx)}"])
        else:
            self.rt("pys_set_update" if op == "|" else "pys_set_isub" if op == "-" else "pys_set_ixor", "void", [f"ptr {cur.v}", f"ptr {b.v}"], kx)
        return cur
    if is_dict(unopt(cur.t)) and op == "|":
        # d |= x: d.update(x) (dict_ior), of a dict of d's type or a list of key/value pairs
        if is_opt(cur.t):
            # (None |= x: CPython's TypeError, once x is evaluated; x None is update()'s)
            b = self.expr(rhs, self.ctype("list", [self.ctype("tuple", targs(unopt(cur.t)))]) if rhs.kind == "list" or rhs.kind == "listcomp" else unopt(cur.t))
            self.none_operands(op, cur, b, "|=", False)
            cur = Val(cur.v, unopt(cur.t))
            rhs = self.vnode(b)
        self.update(cur, [rhs])
        return cur
    if op == "**" and cur.t in self.classes:
        if "__ipow__" in self.classes[cur.t].methods:
            b = self.expr(rhs, cur.t)
            if self.isnum(b.t) or b.t == BIG:
                self.none_operand("**=", cur, b)
                return self.call_fn(self.classes[cur.t].methods["__ipow__"], [cur], [self.vnode(b)])
            return self.arith(op, cur, b, "**=")  # (retain the object/reflected-power diagnostic)
        if self.classes[cur.t].tag > 0:
            # Falling back to __pow__ must not skip a subtype-only __ipow__.
            for c in self.classes.values():
                if c.tag > 0 and self.derives(c.name, cur.t) and "__ipow__" in c.methods:
                    self.err(f"**= through {tname(cur.t)} may call {tname(c.name)}.__ipow__; use the concrete receiver type")
    im = "__i" + DUNDER.get(op, "__?")[2:]
    if cur.t in self.classes and im in self.classes[cur.t].methods:
        b = self.expr(rhs, cur.t)  # (as for cur op rhs: c += Counter() types the empty Counter)
        if op == "+" and b.t == "dyn" and cur.t == BYTEARRAYC:
            # (a bytearray += an Any value: the operation of the bytearray's box, as cur + rhs is,
            # which asks the value's __radd__ before the bytearray's own method, as CPython does
            # (dynamic.py). The target holds a bytearray: the result is checked to be one)
            return self.coerce(self.dyn_arith(op, cur, b, True), cur.t)
        self.none_operand(op + "=", cur, b)
        return self.call_fn(self.classes[cur.t].methods[im], [cur, b], [])
    b = self.expr(rhs, cur.t)
    r = self.inplace_subclasses(op, cur, b)
    if r is not None:
        return r
    return self.arith(op, cur, b, op + "=")

def gen_inplace_subclasses(self, op: str, cur: Val, b: Val) -> Val | None:
    # cur op= b of an object whose class has no in-place method for op (__iadd__ & co) but
    # whose subclasses have one (#1538): CPython calls the in-place method of the object's own
    # class, so the class is selected by its tag, as virtual_call selects an override: a
    # subclass's in-place method where it has one, else cur op b. The results join (wider).
    # None where no subclass has one, or b is an Any, whose dynamic operation calls the method
    # of the object's class itself (dyn_arith): cur op b, as before
    im = "__i" + DUNDER[op][2:] if op in DUNDER else ""
    if im == "" or b.t == "dyn" or cur.t not in self.classes or self.classes[cur.t].tag == 0 or im in self.classes[cur.t].methods:
        return None
    cs = [c for c in self.classes.values() if c.tag > 0 and c.name != cur.t and self.derives(c.name, cur.t) and im in c.methods]
    if len(cs) == 0:
        return None
    self.none_operand(op + "=", cur, b)
    tag = self.mload('int', cur.v)
    end = self.label()
    other = self.label()
    arms: list[str] = []
    for i in range(len(cs)):
        arms.append(self.label())
        nxt = self.label() if i + 1 < len(cs) else other
        self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(cs[i].tag), "int")).v, arms[i], nxt)
        if i + 1 < len(cs):
            self.place(nxt)
    vals: list[Val] = []
    edges: list[str] = []
    narrow = dict(self.narrowed)
    for i in range(len(cs) + 1):
        self.narrowed = dict(narrow)
        if i < len(cs):
            self.place(arms[i])
            v = self.call_fn(cs[i].methods[im], [Val(cur.v, cs[i].name), b], [], direct=True)
        else:
            self.place(other)
            v = self.arith(op, cur, b, op + "=")
        if not self.term:
            if self.idhere() and numeric_identity(v.t):
                v.idfrom = self.dyn_id_box(v).v
            vals.append(v)
            edges.append(self.cur)
            self.br(end)
    self.narrowed = narrow
    t = vals[0].t if len(vals) > 0 else "None"
    for v in vals[1:]:
        w = self.wider(v.t, t)
        if w == "":
            self.err(f"{op}= on {short(cur.t)} calls the in-place method of the object's class where it has one, whose results ({', '.join([typestr(x.t) for x in vals])}) have no common type; give them one")
        t = w
    ph = Ins("phi", t, "")
    for i in range(len(vals)):
        r = self.convert_at(vals[i], t, edges[i])
        self.incoming(ph, r.v, self.convedge)
    self.place(end)
    if len(vals) == 0:
        self.unreachable()
    result = Val("null", "None") if t == "None" else Val(self.phi(ph), t)
    if self.idhere() and numeric_identity(t):
        identity = Ins("phi", "dyn", "")
        for i in range(len(vals)):
            self.incoming(identity, vals[i].idfrom if vals[i].idfrom != "" else "null", edges[i])
        held = self.phi(identity)
        result.idslot = self.alloca("dyn", "")
        self.mem_store(Val(result.idslot, "*dyn"), Val(held, "dyn"))
        result.idheld = held
        result.idcounter = self.alloca("int", "")
        result.idversion = "0"
    return result

def gen_objlen(self, v: Val) -> Val:
    r = self.call_fn(self.classes[v.t].methods["__len__"], [v], [])
    if r.t == BIG:
        return self.big_len(r)
    r = self.as_int(r)
    self.guard(self.num_cmp('<', Val(r.v, "int"), Val('0', "int")).v, "ValueError: __len__() should return >= 0")
    return r

def gen_none_operand(self, op: str, a: Val, b: Val) -> None:
    # a is None: TypeError naming b's run-time type, as CPython reports it
    if a.t not in self.classes or a.v in self.nn:
        return
    lerr = self.label()
    lok = self.label()
    self.cbr(self.ptr_cmp('==', a, Val('null', 'None')).v, lerr, lok)
    self.place(lerr)
    m1 = self.sconst(f"unsupported operand type(s) for {op}: 'NoneType' and 'NoneType'")
    m2 = self.sconst(f"unsupported operand type(s) for {op}: 'NoneType' and '{tname(unopt(b.t))}'")
    self.raise_("TypeError", self.select(self.isnull(b), Val(m1, "str"), Val(m2, "str")))
    self.place(lok)

def gen_none_operands(self, op: str, a: Val, b: Val, shown: str, right: bool = True) -> None:
    # a op b with an optional operand that is None: CPython's TypeError, which names the other
    # operand's run-time type, or for str + None and list + None its own message (not right:
    # only a is tested, as b None is what the operation itself raises for)
    sh = shown if shown != "" else "** or pow()" if op == "**" else op
    x = unopt(a.t)
    y = unopt(b.t)
    if is_opt(a.t):
        m1 = self.sconst(f"unsupported operand type(s) for {sh}: 'NoneType' and 'NoneType'")
        m2 = self.sconst(f"unsupported operand type(s) for {sh}: 'NoneType' and '{tname(y)}'")
        if op == "*" and is_sopt(a.t) and (y == "str" or is_list(y)):
            m2 = self.sconst("can't multiply sequence by non-int of type 'NoneType'")
        lerr = self.label()
        lok = self.label()
        self.cbr(self.ptr_cmp('==', a, Val('null', 'None')).v, lerr, lok)
        self.place(lerr)
        if STRICT[0]:
            # (check --strict: driver.strict_diags; "?" where the message is chosen as it runs)
            NONEUSES[stub_key(self.line, "TypeError: ?" if is_opt(b.t) else "TypeError: " + self.strvals[int(m2[3:])])] = True
        self.raise_("TypeError", self.select(self.ptr_cmp('==', b, Val('null', 'None')).v, Val(m1, "str"), Val(m2, "str")) if is_opt(b.t) else m2)
        self.place(lok)
    if is_opt(b.t) and right:
        msg = f"unsupported operand type(s) for {sh}: '{tname(x)}' and 'NoneType'"
        if op == "+" and x == y and (x == "str" or is_list(x)):
            msg = "'NoneType' object is not iterable" if sh == "+=" and is_list(x) else f'can only concatenate {tname(x)} (not "NoneType") to {tname(x)}'
        elif op == "*" and (x == "str" or is_list(x)):
            msg = "can't multiply sequence by non-int of type 'NoneType'"
        if STRICT[0]:
            NONEUSES[stub_key(self.line, "TypeError: " + msg)] = True
        self.guard(self.ptr_cmp('==', b, Val('null', 'None')).v, "TypeError: " + msg)

def gen_hide(self, names: list[str]) -> None:
    # comprehension variables shadow outer names once the iterable has been evaluated
    for nm in names:
        if nm in self.ltype:
            del self.ltype[nm]
        self.idbox.pop(nm, "")
        self.compvars[nm] = self.compvars.get(nm, 0) + 1

def gen_iterarg(self, arg: IterArg | None) -> None:
    if arg is not None and arg.split != "":
        # the iterator is made: what follows goes on at split, and the traversal compiled next
        # runs once a branch to trav starts it, after the consumer's other arguments
        arg.trav = self.label()
        self.br(arg.split)
        self.place(arg.trav)
    elif arg is not None:
        if arg.capture:
            arg.values = []
            for node in arg.node.kids:
                value = self.expr(node, "")
                if self.idhere() and numeric_identity(value.t):
                    # A later keyword or the traversal can rebind the numeric source. Capture
                    # its object now; the consumer's use keeps this pointer live through both.
                    value.idfrom = self.dyn_id_box(value).v
                arg.values.append(value)
        else:
            arg.value = self.expr(arg.node, "")

def enum_zip(self, args: list[Node]) -> bool:
    # whether args are those of enumerate(zip(a, ...)) or enumerate(zip(a, ...), start), which a
    # for loop compiles as zip's loop with a count (gen_for_). Any other nesting is rejected
    # there, and zip() of no argument, which that loop does not compile
    if len(args) == 0 or len(args) > 2 or not self.iterator_call(args[0]) or args[0].kids[0].s != "zip" or len(args[0].kids) < 2 or len([a for a in args[0].kids[1:] if a.kind == "starred"]) > 0:
        return False
    return len(args) == 1 or args[1].kind not in ["kw", "starred", "dstar"] or (args[1].kind == "kw" and args[1].s == "start")

def gen_for_(self, n: Node, hide: list[str], arg: IterArg | None = None) -> None:
    tgt = n.kids[0]
    it = n.kids[1]
    body = n.kids[2].kids
    if arg is None and len(hide) == 0 and self.refl_unroll_for(n):
        return  # (a loop over constant attribute names: reflection.py)
    packed = self.zip_pack(it)
    if packed is not None:
        it = packed  # (zip(*rows): lib's generator, or zip() of the items of a display or fixed tuple)
    names: list[str] = []
    names_in(tgt, names)
    for nm in names:
        if nm in self.nonevars and nm not in self.ltype and nm not in hide:
            self.err(f"'{nm}' is None here, and binding it as a for loop's target is not supported")
    if it.kind == "call" and it.kids[0].kind == "name" and not self.bound(it.kids[0].s):
        fn = it.kids[0].s
        args = it.kids[1:]
        if fn == "range":
            vs = self.range_args(args)
            self.for_range(tgt, vs[0], vs[1], vs[2], body, hide, arg)
            return
        if fn == "reversed" and len(args) == 1 and args[0].kind == "call" and args[0].kids[0].kind == "name" and args[0].kids[0].s == "range" and not self.bound("range"):
            self.for_rrange(tgt, self.range_args(args[0].kids[1:]), body, hide, arg)
            return
        # enumerate(zip(a, ...)) and enumerate(zip(a, ...), start): zip's loop, whose rounds
        # enumerate counts from start (for_seq's "enumerate+zip"). CPython evaluates start once
        # zip() has made its iterators, so it is evaluated below, after them
        counted = fn == "enumerate" and enum_zip(self, args)
        cstart: Node | None = None
        if counted:
            if len(args) == 2:
                cstart = args[1].kids[0] if args[1].kind == "kw" else args[1]
            fn = "zip"
            args = args[0].kids[1:]
        for a in args:
            if self.iterator_call(a) and (fn == "enumerate" or fn == "zip" or fn == "reversed") and not (a.kids[0].s == "range" and RANGEC in self.classes):
                self.err(f"{a.kids[0].s}() cannot be nested in {fn}() here; make it a list first, list({a.kids[0].s}(...))")
            if a.kind == "kw" and fn == "zip":
                self.err(f"zip({a.s}=...) is not supported")
        if ((fn == "enumerate" or fn == "reversed") and len(args) == 1) or (fn == "zip" and len(args) > 0):
            evs: list[Val] = []
            ownk: list[int] = []  # (whether the loop owns each argument's generator: owned_gen)
            for a in args:
                self.gencall = ""
                v = self.bdecay(self.expr(a, ""), BREV if fn == "reversed" else BITER)  # (builtin_bases.py)
                ownk.append(self.owned_gen(v, a))
                if fn == "reversed" and v.t == "dyn":
                    rev = self.dyn_call(self.dyn_dispatcher("reversed", ["dyn"], "dyn", "__reversed__"), [v])
                    self.for_seq(tgt, [self.iterable(rev)], "", body, "0", hide, arg)
                    return
                if fn == "reversed" and v.t == RANGEC:
                    # (a range object's numbers from the last, as reversed(range(...)) takes them)
                    self.notnone(v, "TypeError: 'NoneType' object is not reversible")
                    self.for_rrange(tgt, self.range_fields(v), body, hide, arg)
                    return
                if fn == "reversed" and v.t in self.nts and "__len__" in self.classes[v.t].methods and "__reversed__" not in self.classes[v.t].methods:
                    # (a NamedTuple whose class defines __len__: CPython's sequence protocol, as tuple
                    # has no __reversed__. It takes that __len__ once, then the fields from n - 1
                    # down; past the fields, the first IndexError ends it with none. The loop steps
                    # back through the list of the first n fields, which share a type, as the
                    # fields of a tuple it steps through must)
                    self.notnone(v, "TypeError: 'NoneType' object is not reversible")
                    size = self.objlen(Val(v.v, v.t))
                    fields = self.as_list(v, "reversed")
                    within = self.num_cmp("<=", size, Val(str(len(self.classes[v.t].fields)), "int"))
                    cut = Val(self.select(within.v, size, Val("0", "int")), "int")
                    v = self.expr(mk("slice", "", a.line, [self.vnode(fields), mk("int", "0", a.line, []), self.vnode(cut)]), "")
                if fn == "reversed" and v.t in self.classes and "__reversed__" in self.classes[v.t].methods:
                    # (CPython calls __reversed__, whose iterator the loop steps through forwards;
                    # a __reversed__ that yields makes a generator the loop owns; a NamedTuple's
                    # class's too, as CPython's reversed() takes it before tuple's sequence protocol)
                    self.gencall = ""
                    seq = self.obj_iter(v, "TypeError: 'NoneType' object is not reversible", "", "__reversed__")
                    own = self.owned_gen(seq, a)
                    if own > 0:
                        self.owned_loop([seq], own == 2, tgt, [seq], "", body, "0", hide, arg, None)
                    else:
                        self.for_seq(tgt, [seq], "", body, "0", hide, arg)
                    return
                if fn == "reversed" and v.t in self.classes and v.t not in self.nts:
                    # (CPython calls __reversed__, or __len__ and __getitem__, never __iter__)
                    self.err(f"'{tname(v.t)}' object is not reversible" if "__getitem__" not in self.classes[v.t].methods else f"reversed() of {short(v.t)} by its __len__ and __getitem__ is not supported")
                evs.append(v if is_opt(v.t) or v.t in self.classes else self.iterable(v))  # (None raises, and __iter__ runs, once all are evaluated)
            notit = "TypeError: 'NoneType' object is not reversible" if fn == "reversed" else "TypeError: 'NoneType' object is not iterable"
            seqs: list[Val] = []
            # (zip() makes its iterators in turn, and a dict's or a set's records its size then,
            # before a later operand's __iter__ runs, which may change it)
            made = SeqStart() if len(evs) > 1 or counted else None
            for k in range(len(evs)):
                self.gencall = ""
                seqs.append(self.iterable(evs[k], notit))
                if ownk[k] == 0 and (evs[k].t in self.classes or is_opt(evs[k].t)):
                    ownk[k] = self.owned_gen(seqs[k], args[k])  # (an __iter__ that yields: the generator it made)
                if made is not None:
                    self.seq_start(seqs[-1], fn, made)
            owned = [seqs[k] for k in range(len(seqs)) if ownk[k] > 0]
            first = "0"
            if cstart is not None:
                first = self.ival(cstart).v  # (CPython takes start's index too: a bool's, an object's __index__())
                self.gencall = ""
            mode = "enumerate+zip" if counted else fn
            if len(owned) > 0:
                self.owned_loop(owned, len([k for k in ownk if k == 2]) > 0, tgt, seqs, mode, body, first, hide, arg, made)
            else:
                self.for_seq(tgt, seqs, mode, body, first, hide, arg, made)
            for i in range(len(args)):
                self.close_temp(args[i], seqs[i])
            return
        if fn == "enumerate" and len(args) == 2 and (args[1].kind != "kw" or args[1].s == "start"):
            self.gencall = ""
            seq = self.bdecay(self.expr(args[0], ""), BITER)  # (builtin_bases.py)
            seq = seq if is_opt(seq.t) or seq.t in self.classes else self.iterable(seq)
            own = self.owned_gen(seq, args[0])
            obj = is_opt(seq.t) or seq.t in self.classes
            a1 = args[1].kids[0] if args[1].kind == "kw" else args[1]
            st = self.ival(a1).v  # (CPython takes start's index too: a bool's, an object's __index__())
            self.gencall = ""
            seq = self.iterable(seq)
            if own == 0 and obj:
                own = self.owned_gen(seq, args[0])  # (an __iter__ that yields: the generator it made)
            if own > 0:
                self.owned_loop([seq], own == 2, tgt, [seq], fn, body, st, hide, arg, None)
            else:
                self.for_seq(tgt, [seq], fn, body, st, hide, arg)
            self.close_temp(args[0], seq)
            return
    if it.kind == "call" and len(it.kids) == 1 and it.kids[0].kind == "attr":
        m = it.kids[0].s
        if m == "items" or m == "keys" or m == "values":
            o = self.expr(it.kids[0].kids[0], "")
            dicts = [x for x in umembers(unopt(self.rec_type(o.t))) if is_dict(x)] if self.value_union(self.rec_type(o.t)) else []
            if len(dicts) == 1:
                # (a closed value union's dict, as it is: another member has no such method)
                o = self.uonly(Val(o.v, self.rec_type(o.t)).identity(o), dicts[0], "AttributeError", f"'{{}}' object has no attribute '{m}'")
            else:
                o = self.unwrap(o, f"AttributeError: 'NoneType' object has no attribute '{m}'")
            if is_dict(o.t):
                self.for_seq(tgt, [o], m, body, "0", hide, arg)
            elif o.t == "kw[]" and m != "keys":
                # **kwargs of a call that passes no extra keyword arguments: no values, of the
                # type its annotation gives them (**kwargs: T), else of none. Only the parameter
                # itself is known to be this function's record: another name may hold one that
                # a call returned or passed in, from a function annotated otherwise
                f = self.curfn
                x = it.kids[0].kids[0]
                if f.kwarg >= 0 and f.kwelem != "" and x.kind == "name" and x.s == f.params[f.kwarg]:
                    et = f.kwelem if m == "values" else "tuple[str," + f.kwelem + "]"
                    self.for_seq(tgt, [self.expr(mk("list", "", it.line, []), "list[" + et + "]")], "", body, "0", hide, arg)
                    return
                self.iterarg(arg)
                self.hide(hide)
                return  # nothing to iterate: the body never runs (and its types are unknown), as for ()
            else:
                v = self.method(o, m, [])
                own = 0
                if v.t == "dyn":
                    v = self.iterable(v)  # (a dynamic value's method's result: dynamic.py)
                if v.t in self.classes:
                    # (an object it returns is iterated as any other: iter() calls its __iter__,
                    # a comprehension's iter() its iterator's again, as below; an __iter__ that
                    # yields makes a generator the loop owns)
                    self.gencall = ""
                    v = self.iterable(v)
                    own = self.owned_gen(v, it)
                    if (n.s == "comp" or n.kind == "compfor") and self.is_iterator(v.t):
                        v = self.obj_iterator(v, "", f"'{tname(v.t)}' object is not iterable")
                if own > 0:
                    self.owned_loop([v], own == 2, tgt, [v], "", body, "0", hide, arg, None)
                else:
                    self.for_seq(tgt, [v], "", body, "0", hide, arg)
            return
    self.gencall = ""
    loop = f"tuple-loop:{self.fnkey(self.curfn)}:{it.line}:{len(it.kids)}" if it.kind == "tuple" else ""
    if it.kind == "set" and folds(mk("tuple", "", it.line, it.kids)):
        # (CPython iterates the frozenset constant it makes of a display of constants)
        seq = self.set_display(it, "", True)
    elif it.kind == "tuple" and self.hint_has(loop) and not self.is_declined(loop):
        # a tuple display that the loop steps through where it is written, whose items an earlier
        # pass found of several types that iterable rejects (for obj in (Base(), Leap()), for v
        # in (1, 2.5)): nothing else sees the tuple, so the loop is compiled over a list display
        # of its items, which join (their base class, T | None, a scalar union), evaluated in the
        # same order. An error in that loop declines the attempt, and the next pass rejects the
        # tuple as before
        previous = self.xtry
        self.xtry = loop
        try:
            self.for_(mk(n.kind, n.s, n.line, [tgt, mk("list", "", it.line, it.kids)] + n.kids[2:]), hide, arg)
        finally:
            self.xtry = previous
        return
    else:
        ev = self.expr(it, "")
        if it.kind == "tuple" and self.mixed_items(ev.t) and not self.hint_has(loop) and not self.last_pass():
            self.newhints[loop] = "1"  # (the next pass compiles the loop over a list display, above)
            raise Rejoin()
        if it.kind == "tuple" and self.mixed_items(ev.t) and self.is_declined(loop) and self.hint_has("why:" + loop):
            # (rejected as iterable rejects it, naming why the list display's loop failed)
            self.err(f"cannot iterate over {typestr(ev.t)}: its items have different types; as a list display it fails with: {self.hint('why:' + loop)}")
        if ev.t == RANGEC:
            # a range object: its numbers, as for x in range(start, stop, step) takes them
            self.notnone(ev, "TypeError: 'NoneType' object is not iterable")
            rf = self.range_fields(ev)
            self.for_range(tgt, rf[0], rf[1], rf[2], body, hide, arg, False)
            return
        seq = self.iterable(ev)
    if (n.s == "comp" or n.kind == "compfor") and self.is_iterator(seq.t):
        # a comprehension's iterator object (of any of its for clauses): CPython 3.13 takes iter()
        # of it again, its __iter__
        seq = self.obj_iterator(seq, "", f"'{tname(seq.t)}' object is not iterable")
    if seq.t == "tuple[]":
        self.iterarg(arg)
        self.hide(hide)  # (a comprehension's variables, which it forgets after the loop)
        return  # nothing to iterate: the body never runs (and its types are unknown)
    own = self.owned_gen(seq, it)
    if own > 0:
        self.owned_loop([seq], own == 2, tgt, [seq], "", body, "0", hide, arg, None)
        return
    taken: SeqStart | None = None
    if it.kind == "name" and it.s == ".0" and ".n" in self.curfn.params and (is_set(seq.t) or is_dict(seq.t)):
        # (a generator expression's first iterable, a dict or a set: its size as the expression
        # made it, which CPython's iter() of it recorded then, gen_genexp_value)
        taken = SeqStart()
        self.seq_start(seq, "", taken)
        taken.used[0] = self.expr(mk("name", ".n", it.line, []), "int").v
    self.for_seq(tgt, [seq], "", body, "0", hide, arg, taken)
    self.close_temp(it, seq)

def gen_mixed_items(self, t: str) -> bool:
    # is t a tuple whose items' types iterable rejects in a loop: they differ, and are not class
    # objects of classes with a base in common, nor 64-bit and promoting ints
    if not is_tuple(t) or t == "tuple[]" or "..." in t:
        return False
    ts = targs(t)
    if all(x == ts[0] for x in ts) or (BIG in ts and all(x == "int" or x == BIG for x in ts)):
        return False
    if all(is_clsval(x) for x in ts):
        jt = ts[0]
        for x in ts[1:]:
            jt = self.join(jt, x) if jt != "" else ""
        return jt == ""
    return True

def gen_iterable(self, v: Val, msg: str = "TypeError: 'NoneType' object is not iterable") -> Val:
    # what a for loop steps through (for_seq): a tuple as it is, whose items must then share
    # one type (with PYSTACHY_OPT=-tupleiter, a list of them), an object the list its __iter__
    # steps through or the iterator object it returns (obj_iterator); None raises msg; a dynamic
    # value the runtime's iterator over it (dyniter: dynamic.py)
    if v.t == "dyn":
        self.dyn_object_only("iteration", [v])
        return Val(self.rt("pys_dyn_iter", "ptr", [f"ptr {v.v}"]), "dyniter")
    if self.value_union(self.rec_type(v.t)):
        # (a closed value union's: the list, dict or str its tag names, unions.py)
        return self.uiterable(Val(v.v, self.rec_type(v.t)).identity(v), msg)
    v = self.unwrap(self.bdecay(v, BITER), msg)  # (builtin_bases.py)
    if is_kw(v.t):
        return self.kw_list(v)  # (iterating **kwargs gives the names)
    if v.t in self.nts:
        self.notnone(v, msg)
        v = self.ntup(v, True)  # (the tuple of its fields)
    if v.t == RANGEC:
        self.notnone(v, msg)
        return v  # (for_seq steps through its numbers)
    if v.t in self.classes:
        return self.obj_iterator(v, msg, f"'{tname(v.t)}' object is not iterable")
    if is_tuple(v.t) and len(targs(v.t)) > 1 and all(is_clsval(x) for x in targs(v.t)) and not all(x == targs(v.t)[0] for x in targs(v.t)):
        # (class objects of several classes, for k in (A, B): of the base class they have in
        # common, the same pointers)
        jt = targs(v.t)[0]
        for x in targs(v.t)[1:]:
            jt = self.join(jt, x) if jt != "" else ""
        if jt != "":
            v = self.coerce(v, self.ctype("tuple", [jt for x in targs(v.t)]))
    if is_tuple(v.t) and BIG in targs(v.t) and all(x == "int" or x == BIG for x in targs(v.t)):
        # (64-bit and promoting ints, as the latter, read from its slots also without tupleiter: a
        # list holds 64-bit ints, bigints.py)
        return self.coerce(v, self.ctype("tuple", [BIG for x in targs(v.t)]))
    if is_tuple(v.t) and "tupleiter" in self.opts and all(x == targs(v.t)[0] for x in targs(v.t)):
        return v  # (no list: for_seq reads its slots, as many as its type has)
    if not is_tuple(v.t) or v.t == "tuple[]":
        return v
    ts = targs(v.t)
    for x in ts:
        if x != ts[0]:
            self.err(f"cannot iterate over {typestr(v.t)}: its items have different types")
    return self.as_list(v, "iter")

def gen_ival(self, n: Node, none: str = "", index: bool = True, recv: Val | None = None, recvnone: str = "", sub: bool = False) -> Val:
    # an index, slice bound or range() argument: an int, or a bool used as one (as CPython does);
    # an int | None that is None raises none ("Kind: text"). With index, an object gives its
    # __index__() (enumerate()'s start too), which the sequence recv asks for: one that is None
    # raises recvnone before the call. sub: the index of a builtin sequence's subscript, which
    # past 64 bits (where ints promote) raises CPython's IndexError (big_index), after recv's
    v = self.expr(n, "int")
    if is_sopt(v.t) and none != "":
        v = self.unwrap(v, none)
    given = v
    checked = False
    if index and (v.t == "dyn" or (v.t in self.classes and "__index__" in self.classes[v.t].methods)):
        if recv is not None and is_opt(recv.t):
            self.guard(self.ptr_cmp("==", recv, Val("null", "None")).v, recvnone)
            checked = True
        # (an Any value that is no index raises the sequence's TypeError, which names its type)
        listed = v.t == "dyn" and recv is not None and is_list(unopt(recv.t))
        msg = none if none != "" else "TypeError: list indices must be integers or slices, not NoneType" if listed else "TypeError: 'NoneType' object cannot be interpreted as an integer"
        v = self.dyn_index(v, msg, True) if sub and v.t == "dyn" else self.index_of(v, msg)
    if sub and v.t == BIG:
        if recv is not None and is_opt(recv.t) and not checked:
            self.guard(self.ptr_cmp("==", recv, Val("null", "None")).v, recvnone)
        v = self.big_index(v, given)
    return self.coerce(self.as_int(v), "int")

def gen_range_args(self, args: list[Node]) -> list[str]:
    return [v.v for v in self.range_vals(args)]


def gen_range_vals(self, args: list[Node]) -> list[Val]:
    # start, stop and step of range(*args), as ints. A call evaluates every argument before
    # checking their index types. An int argument keeps its object, which a range object holds
    # (range(x).stop is x, as PyNumber_Index gives an exact int itself)
    vals = [self.expr(a, "int") for a in args]
    vs: list[Val] = []
    for v in vals:
        if is_sopt(v.t):
            v = self.unwrap(v, "TypeError: 'NoneType' object cannot be interpreted as an integer")
        if v.t == "dyn":
            v = self.dyn_index(v, "TypeError: 'NoneType' object cannot be interpreted as an integer", keep=True)
        else:
            v = self.index_of(v, "TypeError: 'NoneType' object cannot be interpreted as an integer")
        vs.append(self.coerce(self.as_int(v), "int"))
    if len(vs) == 1:
        vs.insert(0, Val("0", "int"))
    if len(vs) == 2:
        vs.append(Val("1", "int"))
    if len(vs) != 3:
        self.err("range() takes 1 to 3 arguments")
    return vs

def gen_for_range(self, tgt: Node, start: str, stop: str, step: str, body: list[Node], hide: list[str], arg: IterArg | None = None, check: bool = True) -> None:
    # check: whether step may be 0 (not a range object's)
    if check and (step.startswith("%") or int(step) == 0):
        self.guard(self.num_cmp('==', Val(step, "int"), Val('0', "int")).v, "ValueError: range() arg 3 must not be zero")
    self.iterarg(arg)
    self.hide(hide)
    after = self.forget(body, tgt)
    ctr = self.alloca("int", "")
    self.mstore('int', start, ctr)
    lc = self.label()
    lb = self.label()
    ls = self.label()
    le = self.label()
    lp = Loop("range", lc, lb, ls, le)
    lp.ctr = ctr
    lp.stop = Val(stop, "int")
    lp.nonnegative = not start.startswith("%") and int(start) >= 0 and not step.startswith("%") and int(step) > 0
    self.fn.loops.append(lp)
    self.place(lc)
    i = self.mload('int', ctr)
    lp.idx = [i]
    if not step.startswith("%"):
        c = self.num_cmp('<' if int(step) > 0 else '>', Val(i, "int"), Val(stop, "int")).v
    else:
        up = self.num_cmp('<', Val(i, "int"), Val(stop, "int")).v
        dn = self.num_cmp('>', Val(i, "int"), Val(stop, "int")).v
        pos = self.num_cmp('>', Val(step, "int"), Val('0', "int")).v
        c = self.select(pos, Val(up, "bool"), Val(dn, "bool"))
    self.cbr(c, lb, le)
    self.place(lb)
    self.assign(tgt, Val(i, "int"))
    self.loop(body, lp)
    self.place(ls)
    if self.rtmode and (step == "1" or step == "-1"):
        # i < stop (or i > stop), so i + 1 (i - 1) fits: an nsw add, which lets LLVM bound i
        # and drop the index checks that compare it with a length. (This would hold for every
        # program, but it changes their IR: see docs/runtime-in-subset.md.)
        self.mstore('int', f"{self.scalar('add', [Val(i, 'int'), Val(step, 'int')], 'nsw')}", ctr)
        self.br(lc)
        self.place(le)
        return
    # a step that overflows 64 bits has passed any stop value: the loop is over
    r = self.checked("+", i, step)
    self.mstore('int', r[0], ctr)
    self.cbr(r[1], le, lc)
    self.place(le)
    self.narrowed = after

def gen_for_rrange(self, tgt: Node, vs: list[str], body: list[Node], hide: list[str], arg: IterArg | None = None) -> None:
    # reversed(range(a, b, s)): the range's items from the last, a + k*s for k = len-1 .. 0
    # (the length is unsigned, and the arithmetic wraps: every result is an item of the range)
    n = self.rt("pys_range_len", "i64", [f"i64 {vs[0]}", f"i64 {vs[1]}", f"i64 {vs[2]}"])
    self.iterarg(arg)
    self.hide(hide)
    after = self.forget(body, tgt)
    ctr = self.alloca("int", "")
    self.mstore('int', n, ctr)
    lc = self.label()
    lb = self.label()
    ls = self.label()
    le = self.label()
    lp = Loop("rrange", lc, lb, ls, le)
    lp.ctr = ctr
    self.fn.loops.append(lp)
    self.place(lc)
    c = self.mload('int', ctr)
    self.cbr(self.num_cmp('!=', Val(c, "int"), Val('0', "int")).v, lb, le)
    self.place(lb)
    k = self.scalar('sub', [Val(c, 'int'), Val('1', 'int')])
    self.mstore('int', k, ctr)
    self.assign(tgt, Val(self.scalar('add', [Val(vs[0], 'int'), Val(self.scalar('mul', [Val(k, 'int'), Val(vs[2], 'int')]), 'int')]), "int"))
    self.loop(body, lp)
    self.place(ls)
    self.br(lc)
    self.place(le)
    self.narrowed = after

def gen_for_seq(self, tgt: Node, seqs: list[Val], mode: str, body: list[Node], start: str, hide: list[str], arg: IterArg | None = None, made: SeqStart | None = None) -> None:
    # One loop serves lists, strings, tuples, dicts, sets, iterator objects, enumerate, zip and
    # reversed. Each round takes the next item of every sequence, in order, the way its CPython
    # iterator would: lists and strings by index, checked against their current length
    # (reversed: counting down from the length at the start), tuples by index below the length
    # their type gives; dicts by entry position, skipping deleted entries and failing if the
    # dict changed size; sets by slot, failing if the set changed size; an iterator object by
    # its __next__, whose StopIteration ends the loop (stop_catch). The loop ends at the first
    # exhausted sequence. made: the state of each iterator, taken as it was made (seq_start),
    # else taken now. Mode "enumerate+zip" is zip's, whose target takes the pair of the round's
    # count from start and zip's tuple, as enumerate(zip(...), start) gives it
    counted = mode == "enumerate+zip"
    if counted:
        mode = "zip"
    ctr = self.alloca("int", "")
    self.mstore('int', '0', ctr)
    if made is None:
        made = SeqStart()
        for s in seqs:
            self.seq_start(s, mode, made)
    st = made.st
    used = made.used
    self.iterarg(arg)
    self.hide(hide)
    after = self.forget(body, tgt)
    # with an iterator object, each sequence's item is taken where its test passes, before
    # the next sequence's __next__ runs (which may change it), as zip() takes them
    nexts = len([s for s in seqs if self.is_iterator(s.t)]) > 0
    c = self.stop_catch() if nexts else None
    # (so is a generator's, before another resumes it: zip(g, g) takes two of its items; and so
    # is every sequence's in a zip() with a dynamic value, whose next item may come from user
    # code, a __next__ or a generator, that changes an earlier sequence: #1164)
    now = nexts or len([s for s in seqs if is_gen(s.t)]) > 0 or (len(seqs) > 1 and len([s for s in seqs if s.t == "dyniter"]) > 0)
    # (and a closed value union's, whose item its member's own test gives: useq_next)
    now = now or len([s for s in seqs if self.value_union(s.t)]) > 0
    lc = self.label()
    ls = self.label()
    le = self.label()
    lp = Loop("seq", lc, "", ls, le)
    lp.mode = mode
    lp.seqs = seqs
    lp.ctr = ctr
    self.fn.loops.append(lp)
    self.place(lc)
    i = self.mload('int', ctr)
    at: list[str] = []
    vals: list[Val] = []
    if mode == "enumerate" and now:
        vals.append(Val(i if start == "0" else self.iop("+", i, start), "int"))
    for k in range(len(seqs)):
        s = seqs[k]
        if c is not None and self.is_iterator(s.t):
            vals.append(self.next_in(s, c))
            go = self.label()
            self.place(go)
            lp.body = go
            lp.tests.append(go)
            lp.idx.append("")
            at.append("")
            continue
        if self.value_union(s.t):
            vals.append(self.useq_next(s, st[k], used[k], i, le))
            go = self.label()
            self.place(go)
            lp.body = go
            lp.tests.append(go)
            lp.idx.append("")
            at.append("")
            continue
        if s.t == "file":
            j = self.rt("pys_file_next", "ptr", [f"ptr {s.v}"])  # (readline(), which disables tell() until the end)
            ok = self.num_cmp('!=', Val(self.mload('int', j), "int"), Val('0', "int")).v
            nx = ""
        elif s.t == "dyniter":
            # a dynamic value's next item, null at its end (dynamic.py)
            j = self.rt("pys_dyn_next", "ptr", [f"ptr {s.v}"])
            ok = self.ptr_cmp('!=', Val(j, "dyn"), Val('null', 'None')).v
            nx = ""
        elif is_gen(s.t):
            # a generator runs to its next yield (the address of its promise, which holds the value)
            j = self.gen_next(s, le)
            ok = "true"
            nx = ""
        elif is_set(s.t):
            # the slot of the next element, as CPython's set iterator finds it
            j = self.rt("pys_set_next", "i64", [f"ptr {s.v}", f"i64 {self.mload('int', st[k])}", f"i64 {used[k]}"])
            nx = self.scalar('add', [Val(j, 'int'), Val('1', 'int')])
            ok = self.num_cmp('>=', Val(j, "int"), Val('0', "int")).v
        elif is_dict(s.t):
            p = self.mload('int', st[k])
            if mode == "reversed":
                j = self.rt("pys_dict_prev", "i64", [f"ptr {s.v}", f"i64 {p}", f"i64 {used[k]}", f"i64 {i}"])
                nx = self.scalar('sub', [Val(j, 'int'), Val('1', 'int')])
            else:
                j = self.rt("pys_dict_next", "i64", [f"ptr {s.v}", f"i64 {p}", f"i64 {used[k]}", f"i64 {i}"])
                nx = self.scalar('add', [Val(j, 'int'), Val('1', 'int')])
            ok = self.num_cmp('>=', Val(j, "int"), Val('0', "int")).v
        elif s.t == RANGEC:
            # (item i of a range object, while i is below its count, which is unsigned)
            j = i
            ok = self.int_ucmp('<', Val(i, "int"), Val(st[k], "int")).v
        elif s.t == "str" and not self.rtmode:
            # The loop counter counts characters (enumerate/zip), while each string owns a
            # byte cursor. Decode each character once instead of rescanning from its start.
            j = self.mload('int', st[k])
            if mode == "reversed":
                j = self.rt("pys_text_prev", "i64", [f"ptr {s.v}", f"i64 {j}"])
            ok = self.int_ucmp('<', Val(j, "int"), Val(used[k], "int")).v
        elif mode == "reversed":
            j = self.scalar('sub', [Val(self.scalar('sub', [Val(st[k], 'int'), Val('1', 'int')]), 'int'), Val(i, 'int')])
            # 0 <= j < the current length, as CPython's reversed iterator checks
            ok = self.int_ucmp('<', Val(j, "int"), Val(self.list_len(s) if is_list(s.t) else st[k], "int")).v
        else:
            j = i
            ok = self.num_cmp('<', Val(i, "int"), Val(self.list_len(s) if is_list(s.t) else self.mload('int', s.v) if not is_tuple(s.t) else st[k], "int")).v
        go = self.label()
        self.cbr(ok, go, le)
        self.place(go)
        lp.body = go
        lp.tests.append(go)
        lp.idx.append(j)
        if is_dict(s.t) or is_set(s.t):
            self.mstore('int', nx, st[k])
        elif s.t == "str" and not self.rtmode:
            nx = j if mode == "reversed" else self.rt("pys_text_next", "i64", [f"ptr {s.v}", f"i64 {j}"])
            self.mstore('int', nx, st[k])
        at.append(j)
        if now:
            vals.extend(self.seq_item(s, j, mode))
    if mode == "enumerate" and not now:
        vals.append(Val(i if start == "0" else self.iop("+", i, start), "int"))
    for k in range(len(seqs) if not now else 0):
        vals.extend(self.seq_item(seqs[k], at[k], mode))
    if counted:
        # (CPython assigns the count, then zip's items, as it unpacks the pair)
        count = Val(i if start == "0" else self.iop("+", i, start), "int")
        if (tgt.kind == "tuple" or tgt.kind == "list") and len(tgt.kids) == 2 and not starred_target(tgt):
            self.assign(tgt.kids[0], count)
            sub = tgt.kids[1]
            if (sub.kind == "tuple" or sub.kind == "list") and len(sub.kids) == len(vals) and not starred_target(sub):
                for k3 in range(len(vals)):
                    self.assign(sub.kids[k3], vals[k3])
            else:
                self.assign(sub, self.tuple_(vals))
        else:
            self.assign(tgt, self.tuple_([count, self.tuple_(vals)]))
    elif len(vals) == 1 and mode != "zip":
        moving = self.fn.build.idmove
        # A single generator result owns this private nullable companion.
        # Transfer it to one loop local as an ordinary lone assignment does.
        self.fn.build.idmove = len(seqs) == 1 and is_gen(seqs[0].t) and vals[0].idexact and tgt.kind == "name"
        try:
            self.assign(tgt, vals[0])
        finally:
            self.fn.build.idmove = moving
    elif (tgt.kind == "tuple" or tgt.kind == "list") and len(tgt.kids) == len(vals) and not starred_target(tgt):
        for k2 in range(len(vals)):
            self.assign(tgt.kids[k2], vals[k2])
    else:
        self.assign(tgt, self.tuple_(vals))
    self.loop(body, lp)
    self.place(ls)
    nx2 = self.scalar('add', [Val(i, 'int'), Val('1', 'int')])
    self.mstore('int', nx2, ctr)
    self.br(lc)
    if c is not None:
        self.stop_landing(c, le)
    self.place(le)
    self.narrowed = after

def gen_seq_item(self, s: Val, j: str, mode: str) -> list[Val]:
    # the item of sequence s at index (or slot, entry) j, which a for loop (for_seq) takes; a
    # dict's items() give its key and value
    if is_list(s.t):
        return [self.list_item(s, Val(j, "int"))]
    if is_vtuple(s.t):
        et = targs(s.t)[0]
        if self.list_id_kind(self.ctype("list", [et])) != 0 and not self.fn.build.scalar_reads:
            return [self.vtuple_item(s, Val(j, "int"))]
        # for_seq has checked the immutable length. Keep its unboxed/reference
        # fast path: the raw slots follow the length and companion pointer.
        off = self.scalar("add", [Val(j, "int"), Val("2", "int")])
        return [self.from_word(self.mload("int", self.maddr("int", s.v, off)), et)]
    if is_tuple(s.t) and targs(s.t)[0] == BIG:
        # (promoting ints: one's slot at j, and where it says so its Mpz word, past the items: bigints.py)
        return [self.big_item(s, Val(self.mload('int', self.maddr('int', f'{s.v}', f'{j}')), "int"), 0, j)]
    if is_tuple(s.t):
        return [self.from_word(self.mload('int', self.maddr('int', f'{s.v}', f'{j}')), targs(s.t)[0])]
    if s.t == "str":
        return [Val(self.rt("pys_str_get" if self.rtmode else "pys_text_at", "ptr", [f"ptr {s.v}", f"i64 {j}"]), "str")]
    if s.t == "bytes":
        if "listget" not in self.opts:
            return [Val(self.rt("pys_bytes_get", "i64", [f"ptr {s.v}", f"i64 {j}"]), "int")]
        # (for_seq has tested j against the length, which a bytes never changes: an inline load)
        p = self.maddr('%byte', s.v, self.scalar('add', [Val(j, 'int'), Val(str(STR_HEADER_SIZE), 'int')]))
        return [Val(self.scalar_cast('zext', Val(self.mload('%byte', p), '%byte'), 'int'), "int")]
    if s.t == "file":
        return [Val(j, "str")]
    if s.t == "dyniter":
        return [Val(j, "dyn")]
    if is_gen(s.t):
        return [self.gen_value(j, gelem(s.t))]  # (j: its promise, gen_next)
    if is_set(s.t):
        return [self.set_value(s, j)]  # (elements past 64 bits, tuples of ints: bigints.py)
    if s.t == RANGEC:
        # (start + j * step, which wraps: an item of the range fits)
        rf = self.range_fields(s)
        return [Val(self.scalar('add', [Val(rf[0], 'int'), Val(self.scalar('mul', [Val(j, 'int'), Val(rf[2], 'int')]), 'int')]), "int")]
    out: list[Val] = []
    if mode != "values":
        out.append(self.dict_key(s, j))  # (an int past 64 bits, a tuple of ints: bigints.py)
    if mode == "values" or mode == "items":
        out.append(self.dict_value(s, j))  # (an int past 64 bits, a tuple of ints: bigints.py)
    return out

def gen_seq_start(self, s: Val, mode: str, made: SeqStart) -> None:
    # the state of an iterator over sequence s (for_seq, in mode), as CPython's takes it when it
    # is made: a dict's or a set's size, and the slot it reads first; a list's or a str's
    # length, from which reversed() counts down (an iterator object keeps its own)
    if is_set(s.t) and mode == "reversed":
        self.err(f"'{tname(s.t)}' object is not reversible")
    if is_gen(s.t) and mode == "reversed":
        self.err("'generator' object is not reversible")
    if (self.is_iterator(s.t) or s.t == "dyniter") and mode != "reversed":
        made.st.append("")
        made.used.append("")
        return
    if s.t == RANGEC and mode != "reversed":
        # (a range object's count of numbers, unsigned: item i is start + i * step)
        rf = self.range_fields(s)
        made.st.append(self.rt("pys_range_len", "i64", [f"i64 {rf[0]}", f"i64 {rf[1]}", f"i64 {rf[2]}"]))
        made.used.append("")
        return
    if self.value_union(s.t) and not is_opt(s.t):
        # (a closed value union's, which uiterable has checked: one cursor serves the dict or
        # the str it may hold, and its size or length then is the member's: unions.py)
        if mode == "reversed":
            self.err(f"reversed() of a closed union value ({typestr(s.t)}) is not supported: narrow it with isinstance() first")
        pos = self.alloca("int", "")
        self.mstore('int', '0', pos)
        made.st.append(pos)
        made.used.append(self.useq_used(s))
        return
    if not (s.t == "str" or s.t == "bytes" or is_list(s.t) or is_vtuple(s.t) or is_dict(s.t) or is_set(s.t) or (s.t == "file" and mode != "reversed") or (is_tuple(s.t) and s.t != "tuple[]") or is_gen(s.t)):
        self.err(f"cannot iterate over {s.t}" if s.t != "file" else "a file is not reversible")
    if s.t == "file" or is_gen(s.t):
        made.st.append("")
        made.used.append("")
        return
    n0 = self.list_len(s) if is_list(s.t) else self.mload('int', s.v) if not is_tuple(s.t) else str(len(targs(s.t)))
    made.used.append(n0)
    if s.t == "str" and not self.rtmode:
        pos = self.alloca("int", "")
        self.mstore('int', n0 if mode == "reversed" else "0", pos)
        made.st.append(pos)
    elif is_dict(s.t) or is_set(s.t):
        pos = self.alloca("int", "")
        p0 = "0"
        if mode == "reversed":
            p0 = self.scalar('sub', [Val(self.rt('pys_dict_end', 'i64', [f'ptr {s.v}']), 'int'), Val('1', 'int')])
        self.mstore('int', p0, pos)
        made.st.append(pos)
    else:
        made.st.append(n0)

def gen_stop_catch(self) -> StopCatch:
    # a handler for the StopIteration that ends the items of the iterator objects a loop (or
    # next(it, default)) takes: the try's mark and the exception being handled are taken now,
    # before the first __next__ call (next_in); stop_landing places its landing block
    if not self.eh:
        self.err("internal error: an iterator's __next__ needs exception handling (needs_eh)")
    mark = Val(self.rt("pys_try_mark", "i64", []), "int")
    if self.fn.gbase != "":
        mark = Val(self.scalar('sub', [mark, Val(self.mload('int', self.fn.gbase), 'int')]), "int")  # (see landing)
    c = StopCatch(mark, self.rt("pys_exc_handled", "ptr", []), self.alloca("exc", ""), self.label())
    c.tr.landing = c.landing
    self.fn.tries.append(c.tr)
    return c

def gen_next_in(self, it: Val, c: StopCatch) -> Val:
    # it.__next__(), of an iterator object known not to be None, in a block of its own that the
    # landing block of c covers; the caller places the block the call goes on to
    outer = self.handler
    self.handler = c.landing
    l = self.label()
    if c.tr.body == "":
        c.tr.body = l
    self.place(l)
    v = self.protocol(it, "__next__", [])
    self.handler = outer
    return v

def gen_stop_landing(self, c: StopCatch, stop: str) -> None:
    # the landing block of c, placed where no code falls through to it: a StopIteration (or an
    # exception of a class derived from it) goes on at stop, once the exception being handled
    # is again the one before; any other is raised again
    e = self.landing(c.landing, c.slot, c.mark)
    yes = self.label()
    no = self.label()
    self.cbr(self.exc_match(e, self.stop_classes()), yes, no)
    self.place(no)
    self.throw(e)
    self.place(yes)
    self.rt("pys_exc_restore", "void", [f"ptr {c.old}"])
    self.br(stop)
    c.tr.exit = stop

def gen_stop_classes(self) -> str:
    # the exception classes a loop over an iterator object catches (pys_exc_in): StopIteration
    # and the program's classes derived from it
    out = ["StopIteration"]
    for k in self.classes:
        if self.classes[k].exc != "" and self.derives(k, "StopIteration"):
            out.append(k)
    return "\x01" + "\x01".join(out) + "\x01"

def gen_drain(self, it: Val) -> Val:
    # a new list of the items of iterator object it, which list(it) takes at once: its __next__
    # until StopIteration (the list's type is decided by the first item's, see listcomp)
    h = self.hole("list")
    res = tmpname(h.r[0])
    c = self.stop_catch()
    lc = self.label()
    le = self.label()
    self.fn.loops.append(Loop("while", lc, lc, lc, le))
    self.place(lc)
    v = self.next_in(it, c)
    if v.t == "None" or "?" in v.t:
        self.err(f"the items of {short(it.t)}'s __next__ ({typestr(v.t)}) cannot be a list's")
    self.place(self.label())
    lt = self.ctype("list", [v.t])
    if lt == "list[dyn]":
        v = self.coerce(v, "dyn")  # (an Any container's box, which a list of them holds: ctype)
    self.list_store(Val(res, lt), self.list_hold(v, v.t), "append")  # (a tuple of ints: held, bigints.py)
    self.br(lc)
    self.stop_landing(c, le)
    self.place(le)
    self.decide_hole(h.k, lt, False)
    return Val(res, lt)

def gen_drain_into(self, it: Val, o: Val, kind: str) -> None:
    # the items of iterator object it, as drain takes them, each appended to list o (kind "list"),
    # added to set o ("set") or discarded from it ("discard") as __next__ returns it, as CPython's
    # list.extend(), set.update() and set.difference_update() take them: those before a raise
    # stay (#1841). They are what o holds, or T | None of them (obj_into)
    c = self.stop_catch()
    lc = self.label()
    le = self.label()
    self.fn.loops.append(Loop("while", lc, lc, lc, le))
    self.place(lc)
    v = self.next_in(it, c)
    self.place(self.label())
    if kind == "list":
        lt = self.ctype("list", [v.t])
        if lt != o.t and (not is_opt(elem(o.t)) or self.ctype("list", [unopt(elem(o.t))]) != lt):
            self.err(f"expected {typestr(o.t)}, got {typestr(lt)}")  # (as the list of them would be: obj_into)
        if lt != o.t:
            v = self.coerce(v, elem(o.t))  # (into a list of None so far, of T | None: obj_into)
        elif lt == "list[dyn]":
            v = self.coerce(v, "dyn")  # (an Any container's box, which a list of them holds: ctype)
        self.list_store(o, self.list_hold(v, v.t), "append")  # (a tuple of ints: held, bigints.py)
    elif kind == "set":
        self.set_store(o.v, self.set_coerce(v, selem(o.t)), selem(o.t))
    else:
        self.sdiscard(f"ptr {o.v}", v, selem(o.t))
    self.br(lc)
    self.stop_landing(c, le)
    self.place(le)

# ---- narrowing: optional locals known not to be None
